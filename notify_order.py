"""
订单邮件通知模块
当买家填写完订单信息后，自动发送订单卡片到指定邮箱。

配置（在 .env 中添加）：
    EMAIL_SENDER=你的发件邮箱（推荐 QQ 邮箱）
    EMAIL_PASSWORD=QQ邮箱授权码（不是登录密码，在QQ邮箱设置-账户-开启SMTP服务后获取）
    EMAIL_RECIPIENT=1966886147@qq.com（默认值，可覆盖）
"""

import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.header import Header
from loguru import logger
from dotenv import load_dotenv

load_dotenv()

RECIPIENT = os.getenv("EMAIL_RECIPIENT", "1966886147@qq.com")
SENDER = os.getenv("EMAIL_SENDER", "")
PASSWORD = os.getenv("EMAIL_PASSWORD", "")
SMTP_HOST = "smtp.qq.com"
SMTP_PORT = 587


def send_order_email(order_card: str, buyer_name: str = "买家") -> bool:
    """
    发送订单通知邮件。
    order_card: generate_order_card() 生成的文本
    返回 True 表示发送成功。
    """
    if not SENDER or not PASSWORD:
        logger.warning("EMAIL_SENDER 或 EMAIL_PASSWORD 未配置，跳过邮件通知")
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = Header(f"闲鱼客服机器人 <{SENDER}>")
        msg["To"] = RECIPIENT
        msg["Subject"] = Header(f"新订单通知 - {buyer_name}", "utf-8")

        # 纯文本正文
        body = f"您有一笔新订单，详情如下：\n\n{order_card}"
        msg.attach(MIMEText(body, "plain", "utf-8"))

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(SENDER, PASSWORD)
            server.sendmail(SENDER, RECIPIENT, msg.as_string())

        logger.info(f"订单邮件已发送至 {RECIPIENT}")
        return True

    except Exception as e:
        logger.error(f"订单邮件发送失败: {e}")
        return False
