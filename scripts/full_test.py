#!/usr/bin/env python3
"""
完整前端验收测试 - 8个领域导航测试
"""
import asyncio
import json
import os
import time
from datetime import datetime
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

SCREENSHOT_DIR = "/workspace/test_screenshots"
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

DOMAINS = [
    {"key": "market-data", "name": "行情数据", "icon_index": 2},
    {"key": "factor", "name": "因子库", "icon_index": 3},
    {"key": "strategy", "name": "策略", "icon_index": 4},
    {"key": "backtest", "name": "回测", "icon_index": 5},
    {"key": "portfolio", "name": "投资组合", "icon_index": 6},
    {"key": "monitor", "name": "监控", "icon_index": 7},
    {"key": "report", "name": "报告", "icon_index": 8},
    {"key": "risk", "name": "风险", "icon_index": 9},
]

class Bug:
    def __init__(self, domain, severity, title, steps, screenshot=None):
        self.domain = domain
        self.severity = severity
        self.title = title
        self.steps = steps
        self.screenshot = screenshot
    
    def to_dict(self):
        return {
            "domain": self.domain,
            "severity": self.severity,
            "title": self.title,
            "steps": self.steps,
            "screenshot": self.screenshot
        }

async def main():
    bugs = []
    domain_results = {}
    all_console_errors = []
    screenshots = []
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            executable_path="/usr/bin/google-chrome-stable",
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--font-render-hinting=none"]
        )
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            locale="zh-CN",
            timezone_id="Asia/Shanghai"
        )
        
        page = await context.new_page()
        
        console_errors = []
        page.on("console", lambda msg: console_errors.append(f"[{msg.type}] {msg.text}") if msg.type in ["error", "warning"] else None)
        page.on("pageerror", lambda err: bugs.append(Bug("global", "critical", f"JS错误: {err}", ["页面加载"], None)))
        
        print("=" * 70)
        print("前端全面验收测试开始")
        print("=" * 70)
        
        # 1. 首屏测试
        print("\n[1] 首屏加载...")
        start = time.time()
        try:
            await page.goto("http://localhost:3000/react/", wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(8000)
            
            load_time = time.time() - start
            title = await page.title()
            body_text = await page.locator("body").inner_text()
            body_html = await page.locator("body").inner_html()
            
            ss_path = f"{SCREENSHOT_DIR}/01_first_screen.png"
            await page.screenshot(path=ss_path)
            screenshots.append(("首屏", ss_path))
            
            print(f"  标题: {title}")
            print(f"  加载时间: {load_time:.2f}s")
            print(f"  文本长度: {len(body_text)}")
            
            # 检查白屏
            if len(body_text.strip()) < 100:
                bugs.append(Bug("global", "critical", "首屏白屏", ["访问/react/"], ss_path))
                print("  ❌ 首屏白屏!")
            else:
                print("  ✅ 首屏加载")
                
            # 检查中文是否正常显示（方块乱码检测）
            if "\u25a1" in body_text or "\u25a0" in body_text or "\ufffd" in body_text:
                bugs.append(Bug("global", "high", "字体显示异常/中文乱码(方块)", ["访问首屏"], ss_path))
                print("  ⚠️  检测到可能的字体显示问题")
            
            # 检查ErrorBoundary
            if "ErrorBoundary" in body_text or "Something went wrong" in body_text:
                bugs.append(Bug("global", "critical", "触发ErrorBoundary错误边界", ["首屏加载"], ss_path))
                print("  ❌ ErrorBoundary错误!")
                
        except Exception as e:
            bugs.append(Bug("global", "critical", f"首屏访问失败: {e}", ["访问/react/"], None))
            print(f"  ❌ 异常: {e}")
        
        # 2. 分析左侧导航栏 - 查找所有可点击的图标/按钮
        print("\n[2] 分析左侧导航...")
        
        # 先获取左侧栏所有按钮
        left_nav = page.locator("aside, [data-sidebar], .left-sidebar, nav").first
        nav_buttons = page.locator("aside button, nav button, [role='navigation'] button")
        btn_count = await nav_buttons.count()
        print(f"  找到 {btn_count} 个导航按钮")
        
        # 获取按钮信息用于调试
        for i in range(min(btn_count, 15)):
            try:
                btn = nav_buttons.nth(i)
                text = await btn.inner_text()
                aria = await btn.get_attribute("aria-label") or ""
                classes = await btn.get_attribute("class") or ""
                print(f"    按钮{i}: '{text[:30]}' aria='{aria[:30]}' class='{classes[:50]}'")
            except:
                pass
        
        # 3. 逐个测试8个领域（使用URL直接导航 + 点击验证）
        domain_urls = [
            ("market-data", "行情"),
            ("factor", "因子"),
            ("strategy", "策略"),
            ("backtest", "回测"),
            ("portfolio", "组合"),
            ("monitor", "监控"),
            ("report", "报告"),
            ("risk", "风险"),
        ]
        
        for idx, (domain_key, domain_name_cn) in enumerate(domain_urls):
            print(f"\n[{idx+3}/10] 测试: {domain_name_cn} ({domain_key})...")
            
            # 策略1: 通过URL导航
            try:
                target_url = f"http://localhost:3000/react/{domain_key}"
                await page.goto(target_url, wait_until="domcontentloaded", timeout=15000)
                await page.wait_for_timeout(3000)
            except Exception as e:
                print(f"  URL导航失败: {e}")
            
            # 等待内容加载
            await page.wait_for_timeout(2000)
            
            # 检查URL是否变化
            current_url = page.url
            print(f"  当前URL: {current_url}")
            
            # 截图
            ss_path = f"{SCREENSHOT_DIR}/{idx+2:02d}_{domain_key}.png"
            await page.screenshot(path=ss_path)
            screenshots.append((domain_name_cn, ss_path))
            
            # 获取页面内容
            try:
                body_text = await page.locator("body").inner_text(timeout=5000)
                body_html = await page.locator("body").inner_html(timeout=5000)
                
                text_len = len(body_text.strip())
                
                # 检查白屏
                if text_len < 100:
                    bugs.append(Bug(domain_key, "critical", f"{domain_name_cn}页面白屏", [f"访问 /react/{domain_key}"], ss_path))
                    domain_results[domain_key] = "white_screen"
                    print(f"  ❌ 白屏! (文本长度:{text_len})")
                elif "404" in body_text[:300] or "Not Found" in body_text[:300]:
                    bugs.append(Bug(domain_key, "critical", f"{domain_name_cn}页面404", [f"访问 /react/{domain_key}"], ss_path))
                    domain_results[domain_key] = "404"
                    print(f"  ❌ 404!")
                elif "ErrorBoundary" in body_text or "Unhandled" in body_text[:500]:
                    bugs.append(Bug(domain_key, "critical", f"{domain_name_cn}触发ErrorBoundary", [f"访问 /react/{domain_key}"], ss_path))
                    domain_results[domain_key] = "error_boundary"
                    print(f"  ❌ ErrorBoundary!")
                else:
                    domain_results[domain_key] = "loaded"
                    print(f"  ✅ 页面加载 (文本:{text_len}字符)")
                    
                    # 输出一些关键文本
                    preview = body_text[:300].replace('\n', ' | ')
                    print(f"  预览: {preview}...")
                
                # 检测明显的错误文字
                error_keywords = ["加载失败", "请求失败", "错误", "Error", "Failed"]
                for kw in error_keywords:
                    if kw in body_text[:1000]:
                        print(f"  ⚠️  发现关键词: {kw}")
                        break
                        
            except Exception as e:
                bugs.append(Bug(domain_key, "high", f"{domain_name_cn}获取内容失败: {e}", [f"访问 /react/{domain_key}"], ss_path))
                domain_results[domain_key] = "exception"
                print(f"  ❌ 获取内容异常: {e}")
            
            # 尝试点击页面内的可见按钮和Tab
            print(f"  测试页面交互...")
            clicked = 0
            
            # Tab按钮
            try:
                tabs = page.locator("[role='tab']")
                tab_count = await tabs.count()
                if tab_count > 0:
                    print(f"    发现 {tab_count} 个Tab")
                    for t in range(min(tab_count, 3)):
                        try:
                            await tabs.nth(t).click(timeout=2000)
                            await page.wait_for_timeout(500)
                            clicked += 1
                        except:
                            pass
            except:
                pass
            
            # 通用按钮
            try:
                buttons = page.locator("button:visible")
                b_count = await buttons.count()
                for b in range(min(b_count, 10)):
                    try:
                        btn = buttons.nth(b)
                        txt = await btn.inner_text()
                        if txt and len(txt) < 15:
                            await btn.click(timeout=1000)
                            await page.wait_for_timeout(300)
                            clicked += 1
                            await page.keyboard.press("Escape")
                            await page.wait_for_timeout(200)
                    except:
                        pass
            except:
                pass
            
            print(f"    点击了 {clicked} 个交互元素")
            
            # K线特殊测试
            if domain_key == "market-data":
                print(f"  K线面板测试...")
                # 尝试点击周期按钮
                for period in ["日", "周", "月", "60分", "1分"]:
                    try:
                        p_btn = page.get_by_text(period, exact=True)
                        if await p_btn.count() > 0:
                            await p_btn.first.click(timeout=2000)
                            await page.wait_for_timeout(1000)
                            print(f"    切换周期: {period}")
                            break
                    except:
                        pass
                
                # 尝试点击自选股
                try:
                    watchlist_items = page.locator("[data-stock], .stock-item, tr")
                    wl_count = await watchlist_items.count()
                    if wl_count > 2:
                        await watchlist_items.nth(1).click(timeout=2000)
                        await page.wait_for_timeout(1000)
                        print(f"    点击了自选股")
                except Exception as e:
                    print(f"    自选股点击失败: {e}")
                
                kline_ss = f"{SCREENSHOT_DIR}/{idx+2:02d}_{domain_key}_kline.png"
                await page.screenshot(path=kline_ss)
            
            # Portfolio特殊测试
            if domain_key == "portfolio":
                print(f"  投资组合测试...")
                try:
                    # 点击Tab
                    for tab_name in ["持仓", "交易", "分析"]:
                        tab = page.get_by_text(tab_name, exact=True)
                        if await tab.count() > 0:
                            await tab.first.click()
                            await page.wait_for_timeout(800)
                            print(f"    切换Tab: {tab_name}")
                except:
                    pass
                
                port_ss = f"{SCREENSHOT_DIR}/{idx+2:02d}_{domain_key}_detail.png"
                await page.screenshot(path=port_ss)
            
            # 截图交互后状态
            after_ss = f"{SCREENSHOT_DIR}/{idx+2:02d}_{domain_key}_after.png"
            await page.screenshot(path=after_ss)
        
        # 4. 测试顶部状态栏和通知
        print(f"\n[10] 测试顶部状态栏...")
        try:
            # 点击通知按钮
            notif_btn = page.locator("button").filter(has_text="1").first
            if await notif_btn.count() > 0:
                await notif_btn.click(timeout=2000)
                await page.wait_for_timeout(1000)
                notif_ss = f"{SCREENSHOT_DIR}/10_notifications.png"
                await page.screenshot(path=notif_ss)
                screenshots.append(("通知面板", notif_ss))
                print("  ✅ 点击通知按钮")
                await page.keyboard.press("Escape")
        except Exception as e:
            print(f"  通知测试异常: {e}")
        
        # 收集控制台错误
        all_console_errors.extend(console_errors)
        
        await browser.close()
        
        # 生成报告
        print("\n" + "=" * 70)
        print("测试完成 - 生成报告")
        print("=" * 70)
        
        report = []
        report.append("# 前端全面验收测试报告\n")
        report.append(f"**测试时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append(f"**测试地址**: http://localhost:3000/react/")
        report.append(f"**浏览器**: Chrome headless (1920x1080)\n")
        
        report.append("## 一、各领域加载状态\n")
        report.append("| # | 领域 | Key | 状态 |")
        report.append("|---|------|-----|------|")
        for i, (key, name) in enumerate(domain_urls):
            status = domain_results.get(key, "未测试")
            icon = {
                "loaded": "✅ 正常加载",
                "white_screen": "❌ 白屏",
                "404": "❌ 404",
                "error_boundary": "❌ 错误边界",
                "exception": "❌ 异常"
            }.get(status, f"⚠️ {status}")
            report.append(f"| {i+1} | {name} | {key} | {icon} |")
        
        report.append("\n## 二、发现的Bug列表\n")
        if not bugs:
            report.append("🎉 未发现Bug！\n")
        else:
            for i, bug in enumerate(bugs, 1):
                sev = {
                    "critical": "🔴 严重",
                    "high": "🟠 高",
                    "medium": "🟡 中",
                    "low": "🟢 低"
                }.get(bug.severity, "⚪ 未知")
                report.append(f"### Bug #{i}: {bug.title}")
                report.append(f"- **严重程度**: {sev}")
                report.append(f"- **所属领域**: `{bug.domain}`")
                report.append(f"- **复现步骤**:")
                for s in bug.steps:
                    report.append(f"  1. {s}")
                if bug.screenshot:
                    report.append(f"- **截图**: `{os.path.basename(bug.screenshot)}`")
                report.append("")
        
        report.append("## 三、控制台错误/警告\n")
        if all_console_errors:
            # 去重
            unique_errors = list(set(all_console_errors))
            for err in unique_errors[:20]:
                short = err[:250].replace('\n', ' ')
                report.append(f"- `{short}`")
            if len(unique_errors) > 20:
                report.append(f"- ... 还有 {len(unique_errors)-20} 条")
        else:
            report.append("无控制台错误\n")
        
        report.append("\n## 四、截图清单\n")
        for desc, path in screenshots:
            report.append(f"- {desc}: `{os.path.basename(path)}`")
        
        report.append("\n## 五、测试总结\n")
        total = len(domain_urls)
        ok = sum(1 for s in domain_results.values() if s == "loaded")
        fail = total - ok
        crit = sum(1 for b in bugs if b.severity == "critical")
        high = sum(1 for b in bugs if b.severity == "high")
        
        report.append(f"- 测试页面总数: **{total}**")
        report.append(f"- 正常加载: **{ok}**")
        report.append(f"- 加载失败: **{fail}**")
        report.append(f"- 严重Bug: **{crit}**")
        report.append(f"- 高优先级Bug: **{high}**")
        report.append(f"- 控制台消息: **{len(all_console_errors)}**")
        
        # 保存报告
        report_text = "\n".join(report)
        report_path = f"{SCREENSHOT_DIR}/TEST_REPORT.md"
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report_text)
        
        # 保存JSON结果
        results_json = {
            "timestamp": datetime.now().isoformat(),
            "domain_results": domain_results,
            "bugs": [b.to_dict() for b in bugs],
            "console_errors": all_console_errors,
            "screenshots": [{"name": n, "path": p} for n, p in screenshots]
        }
        with open(f"{SCREENSHOT_DIR}/results.json", "w", encoding="utf-8") as f:
            json.dump(results_json, f, ensure_ascii=False, indent=2)
        
        print(report_text)
        print(f"\n报告已保存: {report_path}")
        
        return results_json

if __name__ == "__main__":
    asyncio.run(main())
