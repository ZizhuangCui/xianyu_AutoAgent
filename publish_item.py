#!/usr/bin/env python3
"""
闲鱼商品自动发布脚本
运行后自动生成营销文案、随机价格、随机地区，一键发布

使用方法：
    python publish_item.py

图片说明：
    将商品图片放入 publish_images/ 目录即可自动上传
"""

import os
import sys
import time
import random
from pathlib import Path
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

load_dotenv()

PUBLISH_URL = "https://www.goofish.com/publish"

# ── 随机价格池 ──────────────────────────────
PRICE_POOL = ["10", "28", "38"]

# ── 商品描述从外部文件读取，修改直接编辑 prompts/publish_prompt.txt ──
def _load_description() -> str:
    path = Path("prompts/publish_prompt.txt")
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    return "三角洲行动烽火地带护航陪玩服务，详情咨询。"

DESCRIPTION = _load_description()

# ── 标题随机池 ────────────────────────────
TITLES = [
    "三角洲行动护航 首单保底588万 纯绿手搓不卡保底",
    "三角洲烽火地带护航 机密绝密均可 保底不卡全程陪同",
    "三角洲行动陪练护航 大神带飞 保底哈夫币稳稳到手",
    "三角洲行动双护 欧美清图打法 单局保底588万起",
    "三角洲护航陪玩 专业工作室 机密绝密地图保底不虚",
]


def generate_content() -> dict:
    """生成本次发布内容"""
    return {
        "title": random.choice(TITLES),
        "description": DESCRIPTION,
        "price": random.choice(PRICE_POOL),
    }


def parse_cookies(cookies_str: str) -> list:
    result = []
    for item in cookies_str.split(";"):
        item = item.strip()
        if "=" in item:
            name, value = item.split("=", 1)
            if name.strip():
                result.append({
                    "name": name.strip(),
                    "value": value.strip(),
                    "domain": ".goofish.com",
                    "path": "/",
                })
    return result


def try_fill(page, selectors: list, value: str, timeout=6000) -> bool:
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            loc.wait_for(state="visible", timeout=timeout)
            loc.click()
            time.sleep(0.3)
            loc.fill(value)
            time.sleep(random.uniform(0.2, 0.5))
            return True
        except PlaywrightTimeoutError:
            continue
    return False


def upload_images(page):
    """上传 publish_images/ 目录下的所有图片"""
    img_dir = Path("publish_images")
    if not img_dir.exists():
        return
    valid = [str(f.resolve()) for f in img_dir.iterdir()
             if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")]
    if not valid:
        return
    for sel in ["input[type='file'][accept*='image']", "input[type='file']"]:
        try:
            page.locator(sel).first.set_input_files(valid)
            time.sleep(2)
            print(f"  已上传 {len(valid)} 张图片")
            return
        except Exception:
            continue
    print("  [跳过] 未找到图片上传控件")


def set_location(page, city: str):
    """设置宝贝所在地"""
    for sel in [
        "[placeholder*='所在地']",
        "[placeholder*='地区']",
        "[placeholder*='城市']",
        "input[class*='location']",
        "//label[contains(text(),'所在地')]/..//input",
        "//span[contains(text(),'所在地')]/..//input",
    ]:
        try:
            loc = page.locator(sel).first
            loc.wait_for(state="visible", timeout=4000)
            loc.click()
            time.sleep(0.4)
            loc.fill(city)
            time.sleep(1)
            # 点击下拉第一项
            for opt_sel in [
                f"li:has-text('{city}')",
                f"[role='option']:has-text('{city}')",
                "[role='listbox'] li:first-child",
                "[class*='suggest'] li:first-child",
                "[class*='dropdown'] li:first-child",
            ]:
                try:
                    opt = page.locator(opt_sel).first
                    opt.wait_for(state="visible", timeout=2000)
                    opt.click()
                    print(f"  所在地：{city}")
                    return
                except PlaywrightTimeoutError:
                    continue
            loc.press("Enter")
            print(f"  所在地：{city}")
            return
        except PlaywrightTimeoutError:
            continue
    print("  [跳过] 未找到所在地输入框，请手动设置")


def run():
    cookies_str = os.getenv("COOKIES_STR", "")
    if not cookies_str:
        print("[错误] 未找到 COOKIES_STR，请先运行 get_cookie.py")
        sys.exit(1)

    content = generate_content()

    print("\n=== 本次发布内容预览 ===")
    print(f"标题：{content['title']}")
    print(f"价格：¥{content['price']}")
    print(f"描述前50字：{content['description'][:50]}...")
    print("=" * 40)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            slow_mo=200,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/133.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
        )
        context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        context.add_cookies(parse_cookies(cookies_str))

        page = context.new_page()
        print(f"\n打开发布页：{PUBLISH_URL}")
        try:
            page.goto(PUBLISH_URL, wait_until="domcontentloaded", timeout=30000)
        except Exception:
            pass
        time.sleep(2)

        if "login" in page.url or "passport" in page.url:
            print("[提示] Cookie 已过期，请在浏览器中重新登录")
            input("登录完成后按回车继续...")
            page.goto(PUBLISH_URL, wait_until="domcontentloaded", timeout=30000)
            time.sleep(2)

        print("\n开始自动填写...\n")

        # 1. 上传图片
        print("[1/5] 上传图片")
        upload_images(page)

        # 2. 填写描述
        print("[2/5] 填写描述")
        desc_filled = False
        # 优先用 textarea
        for sel in [
            "textarea[placeholder*='品牌型号']",
            "textarea[placeholder*='描述']",
            "textarea",
        ]:
            try:
                box = page.locator(sel).first
                box.wait_for(state="visible", timeout=4000)
                box.click()
                time.sleep(0.3)
                box.fill(content["description"])
                desc_filled = True
                break
            except Exception:
                continue
        # 备用 contenteditable
        if not desc_filled:
            try:
                editable = page.locator("[contenteditable='true']").first
                editable.wait_for(state="visible", timeout=4000)
                editable.click()
                time.sleep(0.3)
                editable.press("Control+a")
                editable.press("Delete")
                editable.type(content["description"], delay=20)
                desc_filled = True
            except Exception:
                pass
        if desc_filled:
            page.locator("body").click(position={"x": 640, "y": 10})
            time.sleep(0.5)
        print(f"  {'完成' if desc_filled else '请手动输入描述'}")

        # 3. 选择分类「游戏陪练」
        print("[3/5] 选择分类：游戏陪练")
        try:
            page.get_by_text("游戏装备").first.click()
            time.sleep(1)
            page.get_by_text("游戏陪练").first.click()
            time.sleep(1)
            print("  完成")
        except Exception:
            print("  请手动选择分类「游戏陪练」")
        # 滚动让游戏名称和价格字段进入视口
        page.mouse.wheel(0, 400)
        time.sleep(1)

        # 4. 填写游戏名称（rc-select 搜索框）
        print("[4/5] 填写游戏名称：三角洲行动")
        game_filled = False
        for sel in ["#rc_select_0", "#rc_select_1", "input[type='search']"]:
            try:
                game_input = page.locator(sel).first
                game_input.wait_for(state="visible", timeout=4000)
                game_input.scroll_into_view_if_needed()
                game_input.click()
                time.sleep(0.5)
                game_input.type("三角洲", delay=150)
                time.sleep(2)
                # 在下拉弹层容器内查找选项
                option_found = False
                for opt_sel in [
                    ".rc-select-dropdown .rc-select-item-option-content",
                    ".rc-select-dropdown .rc-select-item",
                    "[class*='select-dropdown'] [class*='option']",
                    "[class*='select-dropdown'] div",
                ]:
                    try:
                        opt = page.locator(opt_sel).first
                        opt.wait_for(state="visible", timeout=2000)
                        opt.click()
                        option_found = True
                        break
                    except Exception:
                        continue
                if option_found:
                    time.sleep(0.5)
                    game_filled = True
                    break
            except Exception:
                continue
        print(f"  {'完成' if game_filled else '请手动填写游戏名称「三角洲行动」'}")

        # 5. 填写价格（参考原方案，优先用 ant-input 类名定位）
        print("[5/5] 填写价格")
        price_filled = False
        for sel in [
            "input.ant-input[placeholder='0.00']:nth-of-type(1)",
            "input.ant-input[placeholder='0.00']",
            "input[placeholder='0.00']:first-of-type",
            "input[type='text'][placeholder='0.00']",
            "input[placeholder='0.00']",
            "input[name='price']",
        ]:
            try:
                price_input = page.locator(sel).first
                price_input.wait_for(state="visible", timeout=4000)
                price_input.scroll_into_view_if_needed()
                price_input.click()
                time.sleep(0.3)
                price_input.fill("")
                price_input.fill(str(content["price"]))
                price_filled = True
                break
            except Exception:
                continue
        print(f"  {'完成，价格：¥' + content['price'] if price_filled else '请手动填写价格'}")

        # 6. 宝贝所在地 → 弹出模态框 → 点击常用地址「北京大兴国际机场」
        print("[+] 设置宝贝所在地：北京大兴国际机场")
        try:
            # 点击「请选择」打开地址弹窗
            page.get_by_placeholder("请选择").first.click()
            time.sleep(1.5)
            # 直接点击常用地址中的「北京大兴国际机场」
            target = page.get_by_text("北京大兴国际机场").first
            target.wait_for(state="visible", timeout=5000)
            target.click()
            time.sleep(0.5)
            print("  完成")
        except Exception:
            print("  请手动选择宝贝所在地「北京大兴国际机场」")

        print("\n自动填写完毕！请在浏览器中确认内容无误。")
        print()
        confirm = input("确认无误输入 y 自动点击发布：").strip().lower()

        if confirm == "y":
            for sel in [
                "button:has-text('发布')",
                "button:has-text('发布闲置')",
                "button[type='submit']",
                "[data-testid='publish-btn']",
            ]:
                try:
                    btn = page.locator(sel).first
                    btn.wait_for(state="visible", timeout=4000)
                    btn.click()
                    print("已点击发布...")
                    break
                except PlaywrightTimeoutError:
                    continue

            time.sleep(5)
            if PUBLISH_URL not in page.url:
                print("发布成功！")
            else:
                print("请在浏览器中确认发布结果")

        input("\n按回车关闭浏览器...")
        browser.close()


if __name__ == "__main__":
    run()
