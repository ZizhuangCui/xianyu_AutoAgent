from pathlib import Path
from playwright.sync_api import sync_playwright
from dotenv import set_key
import time


def cookies_to_cookie_string(cookies: list[dict]) -> str:
    """
    将 Playwright 的 cookies 列表转换为标准 Cookie 请求头字符串
    """
    return "; ".join(f"{c['name']}={c['value']}" for c in cookies if "name" in c and "value" in c)


def save_cookie_to_env(cookie_string: str, env_path: str = ".env", key_name: str = "COOKIE") -> None:
    """
    将 cookie 字符串写入 .env 文件
    如果 .env 不存在则自动创建
    """
    env_file = Path(env_path)
    if not env_file.exists():
        env_file.touch()

    set_key(str(env_file), key_name, cookie_string)


def main():
    target_url = "https://www.goofish.com/"
    env_path = ".env"
    key_name = "COOKIES_STR"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        page.goto(target_url, wait_until="networkidle")

        print("页面已打开。")
        print("如果网站需要登录、滑块、人机验证，请现在手动完成。")
        input("完成后按回车继续抓取 cookie...")

        cookies = context.cookies()
        if not cookies:
            print("没有获取到任何 cookie。")
            browser.close()
            return

        cookie_string = cookies_to_cookie_string(cookies)

        print("\n获取到的 Cookie 字符串：")
        print(cookie_string)

        save_cookie_to_env(cookie_string, env_path=env_path, key_name=key_name)

        print(f"\n已写入 {env_path}")
        print(f"变量名：{key_name}")

        browser.close()


if __name__ == "__main__":
    main()