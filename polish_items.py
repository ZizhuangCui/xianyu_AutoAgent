#!/usr/bin/env python3
"""
闲鱼商品自动擦亮脚本
每天运行一次，给所有在售商品点擦亮，提升曝光度

使用方法：
    python polish_items.py          # 手动运行
    每天定时运行（见下方 cron 配置说明）

定时任务（Mac crontab）：
    crontab -e
    添加一行：0 9 * * * cd /path/to/XianyuAutoAgent && python polish_items.py >> logs/polish.log 2>&1
"""

import os
import sys
import time
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

load_dotenv()

MY_ITEMS_URL = "https://www.goofish.com/my/sell"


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


def run():
    cookies_str = os.getenv("COOKIES_STR", "")
    if not cookies_str:
        print("[错误] 未找到 COOKIES_STR，请先运行 get_cookie.py")
        sys.exit(1)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            slow_mo=300,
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
        print(f"打开我的在售商品页：{MY_ITEMS_URL}")
        try:
            page.goto(MY_ITEMS_URL, wait_until="domcontentloaded", timeout=30000)
        except Exception:
            pass
        time.sleep(3)

        # 检查登录状态
        if "login" in page.url or "passport" in page.url:
            print("[提示] Cookie 已过期，请在浏览器中重新登录")
            input("登录完成后按回车继续...")
            page.goto(MY_ITEMS_URL, wait_until="domcontentloaded", timeout=30000)
            time.sleep(3)

        print("\n开始擦亮所有在售商品...\n")
        total_polished = 0
        page_num = 1

        while True:
            print(f"--- 第 {page_num} 页 ---")

            # 等待商品列表加载
            time.sleep(2)

            # 找所有擦亮按钮（各平台可能用不同文字）
            polish_selectors = [
                "button:has-text('擦亮')",
                "span:has-text('擦亮')",
                "a:has-text('擦亮')",
                "[class*='polish']:has-text('擦亮')",
                "text=擦亮",
            ]

            buttons_found = []
            for sel in polish_selectors:
                try:
                    btns = page.locator(sel).all()
                    if btns:
                        buttons_found = btns
                        print(f"  找到 {len(btns)} 个擦亮按钮（选择器：{sel}）")
                        break
                except Exception:
                    continue

            if not buttons_found:
                print("  当前页未找到擦亮按钮，可能：")
                print("  1. 今日擦亮次数已用完")
                print("  2. 页面结构已变更")
                print("  3. 没有在售商品")
                break

            # 逐个点击擦亮
            for i, btn in enumerate(buttons_found):
                try:
                    btn.scroll_into_view_if_needed()
                    time.sleep(0.5)
                    btn.click()
                    time.sleep(1.5)

                    # 处理可能出现的确认弹窗
                    for confirm_sel in [
                        "button:has-text('确认')",
                        "button:has-text('确定')",
                        "button:has-text('好的')",
                    ]:
                        try:
                            confirm = page.locator(confirm_sel).first
                            confirm.wait_for(state="visible", timeout=1500)
                            confirm.click()
                            time.sleep(1)
                            break
                        except PlaywrightTimeoutError:
                            continue

                    total_polished += 1
                    print(f"  第 {total_polished} 件 擦亮成功")
                    time.sleep(1)

                except Exception as e:
                    print(f"  第 {i+1} 个按钮点击失败：{e}")
                    continue

            # 检查是否有下一页
            next_page_found = False
            for next_sel in [
                "button:has-text('下一页')",
                "a:has-text('下一页')",
                "[aria-label='Next Page']",
                ".ant-pagination-next:not(.ant-pagination-disabled)",
            ]:
                try:
                    next_btn = page.locator(next_sel).first
                    next_btn.wait_for(state="visible", timeout=2000)
                    next_btn.click()
                    page_num += 1
                    next_page_found = True
                    time.sleep(2)
                    break
                except PlaywrightTimeoutError:
                    continue

            if not next_page_found:
                break

        print(f"\n擦亮完成！本次共擦亮 {total_polished} 件商品")

        input("\n按回车关闭浏览器...")
        browser.close()


if __name__ == "__main__":
    run()
