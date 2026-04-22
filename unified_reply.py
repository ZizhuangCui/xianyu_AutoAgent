# path: XianyuAgent.py
import os
import re
from typing import List, Dict

from openai import OpenAI
from loguru import logger


class XianyuReplyBot:
    def __init__(self):
        self.client = OpenAI(
            api_key=os.getenv("API_KEY"),
            base_url=os.getenv(
                "MODEL_BASE_URL",
                "https://dashscope.aliyuncs.com/compatible-mode/v1",
            ),
        )
        self.unified_reply_enabled = (
            os.getenv("UNIFIED_REPLY_ENABLED", "False").strip().lower() == "true"
        )
        self.unified_reply_text = os.getenv("UNIFIED_REPLY_TEXT", "").strip()
        self._init_system_prompts()
        self._init_agents()
        self.router = IntentRouter(self.agents["classify"])
        self.last_intent = None

    def _init_agents(self):
        self.agents = {
            "classify": ClassifyAgent(self.client, self.classify_prompt, self._safe_filter),
            "price": PriceAgent(self.client, self.price_prompt, self._safe_filter),
            "tech": TechAgent(self.client, self.tech_prompt, self._safe_filter),
            "default": DefaultAgent(self.client, self.default_prompt, self._safe_filter),
        }

    def _init_system_prompts(self):
        prompt_dir = "prompts"

        def load_prompt_content(name: str) -> str:
            target_path = os.path.join(prompt_dir, f"{name}.txt")
            if os.path.exists(target_path):
                file_path = target_path
            else:
                file_path = os.path.join(prompt_dir, f"{name}_example.txt")

            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()

            logger.debug(
                f"已加载 {name} 提示词，路径: {file_path}, 长度: {len(content)} 字符"
            )
            return content

        try:
            self.classify_prompt = load_prompt_content("classify_prompt")
            self.price_prompt = load_prompt_content("price_prompt")
            self.tech_prompt = load_prompt_content("tech_prompt")
            self.default_prompt = load_prompt_content("default_prompt")
            logger.info("成功加载所有提示词")
        except Exception as e:
            logger.error(f"加载提示词时出错: {e}")
            raise

    def _safe_filter(self, text: str) -> str:
        blocked_phrases = ["微信", "QQ", "支付宝", "银行卡", "线下"]
        return "[安全提醒]请通过平台沟通" if any(p in text for p in blocked_phrases) else text

    def format_history(self, context: List[Dict]) -> str:
        user_assistant_msgs = [
            msg for msg in context if msg["role"] in ["user", "assistant"]
        ]
        return "\n".join(
            [f'{msg["role"]}: {msg["content"]}' for msg in user_assistant_msgs]
        )

    def _generate_unified_reply(self) -> str:
        if not self.unified_reply_text:
            logger.warning("已开启统一回复，但 UNIFIED_REPLY_TEXT 为空")
            return "您好，消息已收到，我会尽快回复您。"
        return self._safe_filter(self.unified_reply_text)

    def generate_reply(self, user_msg: str, item_desc: str, context: List[Dict]) -> str:
        formatted_context = self.format_history(context)

        if self.unified_reply_enabled:
            self.last_intent = "unified_reply"
            logger.info("统一回复模式已开启，跳过意图识别与大模型生成")
            return self._generate_unified_reply()

        detected_intent = self.router.detect(user_msg, item_desc, formatted_context)

        internal_intents = {"classify"}
        if detected_intent == "no_reply":
            logger.info("意图识别完成: no_reply - 无需回复")
            self.last_intent = "no_reply"
            return "-"
        if detected_intent in self.agents and detected_intent not in internal_intents:
            agent = self.agents[detected_intent]
            logger.info(f"意图识别完成: {detected_intent}")
            self.last_intent = detected_intent
        else:
            agent = self.agents["default"]
            logger.info("意图识别完成: default")
            self.last_intent = "default"

        bargain_count = self._extract_bargain_count(context)
        logger.info(f"议价次数: {bargain_count}")

        return agent.generate(
            user_msg=user_msg,
            item_desc=item_desc,
            context=formatted_context,
            bargain_count=bargain_count,
        )

    def _extract_bargain_count(self, context: List[Dict]) -> int:
        for msg in context:
            if msg["role"] == "system" and "议价次数" in msg["content"]:
                try:
                    match = re.search(r"议价次数[:：]\s*(\d+)", msg["content"])
                    if match:
                        return int(match.group(1))
                except Exception:
                    pass
        return 0

    def reload_prompts(self):
        logger.info("正在重新加载提示词...")
        self._init_system_prompts()
        self._init_agents()
        logger.info("提示词重新加载完成")


class IntentRouter:
    def __init__(self, classify_agent):
        self.rules = {
            "tech": {
                "keywords": ["参数", "规格", "型号", "连接", "对比"],
                "patterns": [r"和.+比"],
            },
            "price": {
                "keywords": ["便宜", "价", "砍价", "少点"],
                "patterns": [r"\d+元", r"能少\d+"],
            },
        }
        self.classify_agent = classify_agent

    def detect(self, user_msg: str, item_desc, context) -> str:
        text_clean = re.sub(r"[^\w\u4e00-\u9fa5]", "", user_msg)

        if any(kw in text_clean for kw in self.rules["tech"]["keywords"]):
            return "tech"

        for pattern in self.rules["tech"]["patterns"]:
            if re.search(pattern, text_clean):
                return "tech"

        for intent in ["price"]:
            if any(kw in text_clean for kw in self.rules[intent]["keywords"]):
                return intent
            for pattern in self.rules[intent]["patterns"]:
                if re.search(pattern, text_clean):
                    return intent

        return self.classify_agent.generate(
            user_msg=user_msg,
            item_desc=item_desc,
            context=context,
        )


class BaseAgent:
    def __init__(self, client, system_prompt, safety_filter):
        self.client = client
        self.system_prompt = system_prompt
        self.safety_filter = safety_filter

    def generate(
        self,
        user_msg: str,
        item_desc: str,
        context: str,
        bargain_count: int = 0,
    ) -> str:
        messages = self._build_messages(user_msg, item_desc, context)
        response = self._call_llm(messages)
        return self.safety_filter(response)

    def _build_messages(self, user_msg: str, item_desc: str, context: str) -> List[Dict]:
        return [
            {
                "role": "system",
                "content": f"〖商品信息〗{item_desc}\n〖你与客户对话历史〗{context}\n{self.system_prompt}",
            },
            {"role": "user", "content": user_msg},
        ]

    def _call_llm(self, messages: List[Dict], temperature: float = 0.4) -> str:
        response = self.client.chat.completions.create(
            model=os.getenv("MODEL_NAME", "qwen-max"),
            messages=messages,
            temperature=temperature,
            max_tokens=500,
            top_p=0.8,
        )
        return response.choices[0].message.content


class PriceAgent(BaseAgent):
    def generate(
        self,
        user_msg: str,
        item_desc: str,
        context: str,
        bargain_count: int = 0,
    ) -> str:
        dynamic_temp = self._calc_temperature(bargain_count)
        messages = self._build_messages(user_msg, item_desc, context)
        messages[0]["content"] += f"\n▲当前议价轮次：{bargain_count}"
        response = self.client.chat.completions.create(
            model=os.getenv("MODEL_NAME", "qwen-max"),
            messages=messages,
            temperature=dynamic_temp,
            max_tokens=500,
            top_p=0.8,
        )
        return self.safety_filter(response.choices[0].message.content)

    def _calc_temperature(self, bargain_count: int) -> float:
        return min(0.3 + bargain_count * 0.15, 0.9)


class TechAgent(BaseAgent):
    def generate(
        self,
        user_msg: str,
        item_desc: str,
        context: str,
        bargain_count: int = 0,
    ) -> str:
        messages = self._build_messages(user_msg, item_desc, context)
        response = self.client.chat.completions.create(
            model=os.getenv("MODEL_NAME", "qwen-max"),
            messages=messages,
            temperature=0.4,
            max_tokens=500,
            top_p=0.8,
            extra_body={"enable_search": True},
        )
        return self.safety_filter(response.choices[0].message.content)


class ClassifyAgent(BaseAgent):
    def generate(self, **args) -> str:
        return super().generate(**args)


class DefaultAgent(BaseAgent):
    def _call_llm(self, messages: List[Dict], *args) -> str:
        return super()._call_llm(messages, temperature=0.7)


# path: .env
"""API_KEY=你的key
COOKIES_STR=你的cookie
MODEL_BASE_URL=你的模型地址
MODEL_NAME=你的模型名

UNIFIED_REPLY_ENABLED=True
UNIFIED_REPLY_TEXT=您好，商品还在的，看到消息后会尽快回复您。"""


# path: main.py
# 原主流程基本不用改；如果你想让日志更清晰，只改这一个判断即可。
# 把原来的：
# if bot.last_intent == "price":
#     self.context_manager.increment_bargain_count_by_chat(chat_id)
#     bargain_count = self.context_manager.get_bargain_count_by_chat(chat_id)
#     logger.info(f"用户 {send_user_name} 对商品 {item_id} 的议价次数: {bargain_count}")

# 改成：
if bot.last_intent == "price":
    self.context_manager.increment_bargain_count_by_chat(chat_id)
    bargain_count = self.context_manager.get_bargain_count_by_chat(chat_id)
    logger.info(f"用户 {send_user_name} 对商品 {item_id} 的议价次数: {bargain_count}")
elif bot.last_intent == "unified_reply":
    logger.info("当前消息使用统一回复模式")