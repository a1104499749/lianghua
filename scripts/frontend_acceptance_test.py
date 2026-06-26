#!/usr/bin/env python3
"""
前端全面验收测试脚本
测试 http://localhost:3000/react/ 的所有8个领域导航和交互功能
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
    {"key": "market-data", "name": "行情数据", "nav_index": 0},
    {"key": "factor", "name": "因子库", "nav_index": 1},
    {"key": "strategy", "name": "策略", "nav_index": 2},
    {"key": "backtest", "name": "回测", "nav_index": 3},
    {"key": "portfolio", "name": "投资组合", "nav_index": 4},
    {"key": "monitor", "name": "监控", "nav_index": 5},
    {"key": "report", "name": "报告", "nav_index": 6},
    {"key": "risk", "name": "风险", "nav_index": 7},
]

class TestResult:
    def __init__(self):
        self.bugs = []
        self.domain_status = {}
        self.console_errors = []
        self.page_load_times = {}
        self.screenshots = []
    
    def add_bug(self, domain, severity, title, steps, screenshot=None):
        self.bugs.append({
            "domain": domain,
            "severity": severity,
            "title": title,
            "steps": steps,
            "screenshot": screenshot,
            "timestamp": datetime.now().isoformat()
        })
    
    def add_console_error(self, msg):
        self.console_errors.append(msg)

async def run_tests():
    result = TestResult()
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            executable_path="/usr/bin/google-chrome-stable",
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--disable-software-rasterizer"]
        )
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            locale="zh-CN"
        )
        
        page = await context.new_page()
        
        # 收集控制台错误
        page.on("console", lambda msg: 
            result.add_console_error(f"[{msg.type}] {msg.text}") if msg.type in ["error", "warning"] else None
        )
        page.on("pageerror", lambda err: 
            result.add_bug("global", "critical", f"页面JavaScript错误: {err}", ["页面加载时发生"], None)
        )
        
        print("=" * 80)
        print("前端全面验收测试开始")
        print("=" * 80)
        
        # 1. 访问首页/首屏
        print("\n[1/9] 访问首屏...")
        start_time = time.time()
        try:
            await page.goto("http://localhost:3000/react/", wait_until="networkidle", timeout=30000)
            load_time = time.time() - start_time
            result.page_load_times["first_screen"] = load_time
            
            # 等待骨架屏消失，主内容出现
            await page.wait_for_timeout(3000)
            
            # 截图首屏
            screenshot_path = f"{SCREENSHOT_DIR}/00_first_screen.png"
            await page.screenshot(path=screenshot_path, full_page=False)
            result.screenshots.append(("首屏", screenshot_path))
            
            # 检查页面是否白屏
            body_content = await page.locator("body").inner_text()
            body_html = await page.locator("body").inner_html()
            
            if len(body_content.strip()) < 50:
                result.add_bug("global", "critical", "首屏白屏/内容过少", ["访问 http://localhost:3000/react/"], screenshot_path)
            elif "error" in body_html.lower() or "Error" in body_content[:200]:
                if "ErrorBoundary" not in body_content:
                    pass  # 可能是正常错误提示
            
            print(f"  首屏加载时间: {load_time:.2f}s")
            print(f"  首屏截图已保存: {screenshot_path}")
            
        except PlaywrightTimeoutError:
            result.add_bug("global", "critical", "首屏加载超时(30s)", ["访问 http://localhost:3000/react/"], None)
            print("  ❌ 首屏加载超时")
        except Exception as e:
            result.add_bug("global", "critical", f"首屏访问异常: {str(e)}", ["访问 http://localhost:3000/react/"], None)
            print(f"  ❌ 首屏访问异常: {e}")
        
        # 检查左侧导航是否存在
        print("\n  检查左侧导航...")
        nav_items = page.locator("[data-domain], nav button, [role='navigation'] button")
        nav_count = await nav_items.count()
        print(f"  找到 {nav_count} 个导航项")
        
        # 逐个测试8个领域
        for idx, domain in enumerate(DOMAINS):
            domain_key = domain["key"]
            domain_name = domain["name"]
            print(f"\n[{idx+2}/9] 测试领域: {domain_name} ({domain_key})...")
            
            try:
                # 尝试点击导航
                clicked = False
                
                # 策略1: 通过data-domain属性
                domain_btn = page.locator(f"[data-domain='{domain_key}']")
                if await domain_btn.count() > 0:
                    await domain_btn.first.click()
                    clicked = True
                else:
                    # 策略2: 通过文本查找导航按钮
                    nav_texts = ["行情", "因子", "策略", "回测", "组合", "监控", "报告", "风险"]
                    search_text = nav_texts[idx] if idx < len(nav_texts) else domain_name
                    
                    nav_btn = page.get_by_role("button", name=search_text, exact=False)
                    if await nav_btn.count() > 0:
                        await nav_btn.first.click()
                        clicked = True
                    else:
                        # 策略3: 点击左侧第N个按钮
                        all_buttons = page.locator("aside button, nav button")
                        if await all_buttons.count() > idx:
                            await all_buttons.nth(idx).click()
                            clicked = True
                
                if not clicked:
                    result.add_bug(domain_key, "high", f"无法找到/点击{domain_name}导航", ["左侧导航栏"], None)
                    print(f"  ❌ 无法点击{domain_name}导航")
                    result.domain_status[domain_key] = "navigation_failed"
                    continue
                
                # 等待页面加载
                start_time = time.time()
                await page.wait_for_timeout(2000)
                
                # 检查骨架屏是否消失（如果存在）
                skeleton = page.locator(".skeleton, [data-skeleton], .animate-pulse")
                skeleton_count = await skeleton.count()
                
                # 再等待一下让数据加载
                await page.wait_for_timeout(2000)
                
                load_time = time.time() - start_time
                result.page_load_times[domain_key] = load_time
                
                # 截图
                screenshot_path = f"{SCREENSHOT_DIR}/{idx+1:02d}_{domain_key}.png"
                await page.screenshot(path=screenshot_path, full_page=False)
                result.screenshots.append((f"{domain_name}页面", screenshot_path))
                
                # 检查页面内容
                body_text = await page.locator("body").inner_text()
                body_html = await page.locator("body").inner_html()
                
                # 检测白屏
                visible_text = body_text.strip()
                if len(visible_text) < 100:
                    result.add_bug(domain_key, "critical", f"{domain_name}页面白屏", [f"点击{domain_name}导航"], screenshot_path)
                    result.domain_status[domain_key] = "white_screen"
                    print(f"  ❌ {domain_name}页面白屏")
                elif "404" in visible_text[:200] or "Not Found" in visible_text[:200]:
                    result.add_bug(domain_key, "critical", f"{domain_name}页面404", [f"点击{domain_name}导航"], screenshot_path)
                    result.domain_status[domain_key] = "404"
                    print(f"  ❌ {domain_name}页面404")
                elif "Error" in visible_text[:500] or "错误" in visible_text[:500]:
                    if "ErrorBoundary" in visible_text or "Unhandled" in visible_text:
                        result.add_bug(domain_key, "critical", f"{domain_name}页面报错", [f"点击{domain_name}导航"], screenshot_path)
                        result.domain_status[domain_key] = "error"
                        print(f"  ❌ {domain_name}页面报错")
                    else:
                        result.domain_status[domain_key] = "loaded_with_warnings"
                        print(f"  ⚠️  {domain_name}页面加载但有错误提示")
                else:
                    result.domain_status[domain_key] = "loaded"
                    print(f"  ✅ {domain_name}页面加载成功 ({load_time:.2f}s)")
                
                # 点击所有可见按钮/Tab
                print(f"  测试页面内交互元素...")
                interacted_count = 0
                
                # 查找Tab按钮
                tabs = page.locator("[role='tab'], [data-tab], button:has-text('Tab'), .tabs button")
                tab_count = await tabs.count()
                if tab_count > 0:
                    print(f"    发现 {tab_count} 个Tab")
                    for t in range(min(tab_count, 5)):
                        try:
                            await tabs.nth(t).click(timeout=2000)
                            await page.wait_for_timeout(500)
                            interacted_count += 1
                        except:
                            pass
                
                # 查找普通按钮
                buttons = page.locator("button:visible")
                btn_count = await buttons.count()
                clicked_btns = 0
                for b in range(min(btn_count, 15)):
                    try:
                        btn = buttons.nth(b)
                        is_visible = await btn.is_visible()
                        btn_text = await btn.inner_text() if is_visible else ""
                        if is_visible and btn_text and len(btn_text) < 20:
                            await btn.click(timeout=1500)
                            await page.wait_for_timeout(300)
                            clicked_btns += 1
                            # 如果弹出对话框，关闭它
                            await page.keyboard.press("Escape")
                            await page.wait_for_timeout(200)
                    except:
                        pass
                
                print(f"    点击了 {clicked_btns} 个按钮")
                
                # 截图交互后状态
                after_interact_path = f"{SCREENSHOT_DIR}/{idx+1:02d}_{domain_key}_after_interact.png"
                await page.screenshot(path=after_interact_path, full_page=False)
                
                # K线面板特殊测试 (market-data)
                if domain_key == "market-data":
                    print("  测试K线面板...")
                    
                    # 尝试切换周期
                    periods = ["1分", "5分", "15分", "30分", "60分", "日", "周", "月", "1m", "5m", "15m", "30m", "60m", "1d", "1w", "1M"]
                    for period in periods[:4]:
                        try:
                            period_btn = page.get_by_text(period, exact=True)
                            if await period_btn.count() > 0:
                                await period_btn.first.click()
                                await page.wait_for_timeout(800)
                                print(f"    切换周期: {period}")
                                break
                        except:
                            pass
                    
                    await page.wait_for_timeout(1000)
                    kline_path = f"{SCREENSHOT_DIR}/{idx+1:02d}_{domain_key}_kline.png"
                    await page.screenshot(path=kline_path)
                
                # 投资组合特殊测试
                if domain_key == "portfolio":
                    print("  测试投资组合...")
                    # 点击持仓股
                    holdings = page.locator("tr:visible, [data-holding], .holding-item")
                    holding_count = await holdings.count()
                    if holding_count > 0:
                        try:
                            await holdings.first.click(timeout=2000)
                            await page.wait_for_timeout(500)
                            print(f"    点击了持仓项")
                        except:
                            pass
                    
                    await page.wait_for_timeout(500)
                    portfolio_path = f"{SCREENSHOT_DIR}/{idx+1:02d}_{domain_key}_detail.png"
                    await page.screenshot(path=portfolio_path)
                
                # 数据健康/DAG面板测试
                if domain_key in ["market-data", "monitor"]:
                    print("  检查数据健康/DAG面板...")
                    health_panels = page.locator("[data-health], .data-health, .dag-panel, .health-dashboard")
                    health_count = await health_panels.count()
                    if health_count > 0:
                        print(f"    发现 {health_count} 个数据健康面板")
                
            except Exception as e:
                result.add_bug(domain_key, "high", f"{domain_name}测试异常: {str(e)}", [f"测试{domain_name}页面"], None)
                result.domain_status[domain_key] = "exception"
                print(f"  ❌ {domain_name}测试异常: {e}")
        
        # 测试顶部状态栏
        print(f"\n[9/9] 测试顶部状态栏...")
        try:
            top_bar = page.locator("header, [data-topbar], .top-bar, nav").first
            if await top_bar.count() > 0:
                print("  检查顶部状态栏元素...")
                top_buttons = top_bar.locator("button:visible")
                top_btn_count = await top_buttons.count()
                print(f"  顶部栏有 {top_btn_count} 个按钮")
                
                # 点击通知按钮
                for btn_text in ["通知", "铃铛", "bell", "告警"]:
                    notif_btn = page.get_by_role("button", name=btn_text, exact=False)
                    if await notif_btn.count() > 0:
                        await notif_btn.first.click()
                        await page.wait_for_timeout(1000)
                        print(f"  点击了通知按钮")
                        notif_path = f"{SCREENSHOT_DIR}/99_notifications.png"
                        await page.screenshot(path=notif_path)
                        await page.keyboard.press("Escape")
                        break
        except Exception as e:
            print(f"  顶部栏测试异常: {e}")
        
        await browser.close()
        
        # 生成报告
        print("\n" + "=" * 80)
        print("测试完成 - 生成报告")
        print("=" * 80)
        
        report = generate_report(result)
        
        report_path = f"{SCREENSHOT_DIR}/test_report.md"
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report)
        
        with open(f"{SCREENSHOT_DIR}/test_results.json", "w", encoding="utf-8") as f:
            json.dump({
                "domain_status": result.domain_status,
                "page_load_times": result.page_load_times,
                "console_errors": result.console_errors,
                "bugs": result.bugs,
                "screenshots": [{"desc": s[0], "path": s[1]} for s in result.screenshots]
            }, f, ensure_ascii=False, indent=2)
        
        print(report)
        print(f"\n报告已保存: {report_path}")
        return result

def generate_report(result):
    report = []
    report.append("# 前端全面验收测试报告")
    report.append(f"\n测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append(f"测试地址: http://localhost:3000/react/")
    
    report.append("\n## 一、各领域功能状态概览\n")
    report.append("| 领域 | 状态 | 加载时间 |")
    report.append("|------|------|----------|")
    for domain in DOMAINS:
        key = domain["key"]
        status = result.domain_status.get(key, "not_tested")
        load_time = result.page_load_times.get(key, 0)
        
        status_icon = {
            "loaded": "✅ 正常",
            "loaded_with_warnings": "⚠️ 加载但有警告",
            "white_screen": "❌ 白屏",
            "404": "❌ 404",
            "error": "❌ 报错",
            "navigation_failed": "❌ 导航失败",
            "exception": "❌ 异常"
        }.get(status, f"❓ {status}")
        
        report.append(f"| {domain['name']} ({key}) | {status_icon} | {load_time:.2f}s |")
    
    report.append(f"\n首屏加载时间: {result.page_load_times.get('first_screen', 0):.2f}s")
    
    report.append("\n## 二、发现的Bug列表\n")
    if not result.bugs:
        report.append("🎉 未发现Bug！")
    else:
        for i, bug in enumerate(result.bugs, 1):
            severity_icon = {
                "critical": "🔴 严重",
                "high": "🟠 高",
                "medium": "🟡 中",
                "low": "🟢 低"
            }.get(bug["severity"], "⚪ 未知")
            
            report.append(f"### Bug #{i}: {bug['title']}")
            report.append(f"- **严重程度**: {severity_icon}")
            report.append(f"- **所属领域**: {bug['domain']}")
            report.append(f"- **复现步骤**:")
            for step in bug["steps"]:
                report.append(f"  1. {step}")
            if bug.get("screenshot"):
                report.append(f"- **截图**: `{bug['screenshot']}`")
            report.append("")
    
    report.append("\n## 三、控制台错误/警告\n")
    if result.console_errors:
        for err in result.console_errors[:30]:
            report.append(f"- {err[:200]}")
        if len(result.console_errors) > 30:
            report.append(f"\n... 还有 {len(result.console_errors) - 30} 条错误/警告")
    else:
        report.append("无控制台错误")
    
    report.append("\n## 四、截图清单\n")
    for desc, path in result.screenshots:
        report.append(f"- {desc}: `{path}`")
    
    report.append("\n## 五、总结\n")
    total_domains = len(DOMAINS)
    loaded = sum(1 for s in result.domain_status.values() if s in ["loaded", "loaded_with_warnings"])
    failed = total_domains - loaded
    critical_bugs = sum(1 for b in result.bugs if b["severity"] == "critical")
    high_bugs = sum(1 for b in result.bugs if b["severity"] == "high")
    
    report.append(f"- 测试领域总数: {total_domains}")
    report.append(f"- 正常加载: {loaded}")
    report.append(f"- 加载失败: {failed}")
    report.append(f"- 严重Bug: {critical_bugs}")
    report.append(f"- 高优先级Bug: {high_bugs}")
    report.append(f"- 控制台错误/警告: {len(result.console_errors)}")
    
    return "\n".join(report)

if __name__ == "__main__":
    asyncio.run(run_tests())
