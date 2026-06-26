import asyncio
from playwright.async_api import async_playwright

async def main():
    print("启动测试...")
    async with async_playwright() as p:
        print("Playwright启动成功")
        try:
            browser = await p.chromium.launch(
                headless=True,
                executable_path="/usr/bin/google-chrome-stable",
                args=["--no-sandbox", "--disable-dev-shm-usage"]
            )
            print("浏览器启动成功")
            page = await browser.new_page()
            print("新页面创建成功")
            
            # 收集控制台错误
            errors = []
            page.on("console", lambda msg: errors.append(f"[{msg.type}] {msg.text}") if msg.type in ["error"] else None)
            page.on("pageerror", lambda err: errors.append(f"PAGE_ERROR: {err}"))
            
            print("访问页面...")
            await page.goto("http://localhost:3000/react/", wait_until="domcontentloaded", timeout=30000)
            print(f"页面标题: {await page.title()}")
            print(f"URL: {page.url}")
            
            await page.wait_for_timeout(5000)
            
            content = await page.locator("body").inner_text()
            print(f"页面文本长度: {len(content)}")
            print(f"页面文本前500字符:\n{content[:500]}")
            
            print("\n控制台错误:")
            for e in errors:
                print(f"  - {e[:200]}")
            
            screenshot_path = "/workspace/test_screenshots/simple_test.png"
            import os
            os.makedirs("/workspace/test_screenshots", exist_ok=True)
            await page.screenshot(path=screenshot_path)
            print(f"截图保存: {screenshot_path}")
            
            await browser.close()
            print("测试完成!")
        except Exception as e:
            import traceback
            print(f"错误: {e}")
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
