"""
临时脚本：打开闲鱼发布页，让你查看分类选项
看完截图告诉我分类路径，例如：游戏 > 游戏服务 > 陪玩
"""
import os
import time
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()
cookies_str = os.getenv("COOKIES_STR", "")

def parse_cookies(s):
    result = []
    for item in s.split(";"):
        item = item.strip()
        if "=" in item:
            name, value = item.split("=", 1)
            if name.strip():
                result.append({"name": name.strip(), "value": value.strip(),
                                "domain": ".goofish.com", "path": "/"})
    return result

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    context = browser.new_context(viewport={"width": 1280, "height": 800})
    context.add_cookies(parse_cookies(cookies_str))
    page = context.new_page()
    page.goto("https://www.goofish.com/publish", wait_until="domcontentloaded", timeout=30000)
    time.sleep(2)
    print(f"当前页面：{page.url}")

    # 尝试找到并点击发布按钮
    publish_selectors = [
        "text=发布",
        "a:has-text('发布')",
        "button:has-text('发布')",
        "[href*='publish']",
        "[href*='post']",
        ".publish",
        "[data-testid*='publish']",
    ]
    clicked = False
    for sel in publish_selectors:
        try:
            loc = page.locator(sel).first
            loc.wait_for(state="visible", timeout=3000)
            href = loc.get_attribute("href") or ""
            print(f"找到发布入口：{sel}  href={href}")
            loc.click()
            time.sleep(2)
            print(f"点击后页面：{page.url}")
            clicked = True
            break
        except Exception:
            continue

    if not clicked:
        print("未自动找到发布按钮，请手动点击页面上的「发布」")

    print("\n请在浏览器中点击分类选择框，查看所有分类选项")
    print("截图后告诉我分类路径，按回车关闭")
    input()
    browser.close()
