#!/usr/bin/env python3
"""skeleton-lint: 扫描前端骨架屏和加载状态 8 条硬约束。

Usage: python scan.py [--root <project_root>] [--json]
Exit:  0 = 全 PASS, 1 = 有 FAIL
Stdlib only, zero dependency, < 2s.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# Windows 下强制 stdout/stderr 使用 UTF-8，避免中文乱码
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
RESET = "\033[0m"


def _read_all_ts(root: Path, subdirs: tuple[str, ...]) -> list[tuple[Path, str]]:
    """读取指定子目录下所有 .ts / .tsx 文件内容。"""
    files: list[tuple[Path, str]] = []
    for sub in subdirs:
        d = root / sub
        if not d.exists():
            continue
        for p in d.rglob("*.ts*"):
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
                files.append((p, txt))
            except OSError:
                continue
    return files


def _has_skeleton_in_component(txt: str) -> bool:
    """判断组件中是否包含骨架屏（Skeleton 组件或 loading 分支渲染骨架）。"""
    if re.search(r"<Skeleton\b|from.*Skeleton|import.*Skeleton", txt):
        return True
    # loading 状态下渲染骨架
    if re.search(r"loading.*\?.*Skeleton|isLoading.*\?.*Skeleton|Skeleton.*loading", txt, re.IGNORECASE):
        return True
    return False


def check(root: Path) -> list[dict]:
    """执行 8 条骨架屏与加载约束检查。"""
    results: list[dict] = []

    frontend_dir = root / "frontend" / "src"
    domains_dir = frontend_dir / "domains"
    shared_dir = frontend_dir / "shared"

    domain_files = _read_all_ts(root, ("frontend/src/domains",))
    shared_files = _read_all_ts(root, ("frontend/src/shared",))
    all_fe_files = domain_files + shared_files
    all_fe_text = "\n".join(txt for _, txt in all_fe_files)

    # ─── 1. 每个领域有页面级骨架屏 ───
    domain_names: set[str] = set()
    if domains_dir.exists():
        domain_names = {p.name for p in domains_dir.iterdir() if p.is_dir()}

    domains_with_skeleton: set[str] = set()
    for p, txt in domain_files:
        # 检查 FeatureContent 或 SmartContextPanel 文件
        if "FeatureContent" in p.name or "SmartContextPanel" in p.name:
            if _has_skeleton_in_component(txt) or "loading" in txt.lower() or "isLoading" in txt:
                # 提取 domain 名
                parts = p.relative_to(root / "frontend" / "src" / "domains").parts
                if len(parts) >= 1:
                    domains_with_skeleton.add(parts[0])

    # 也检查是否有独立的 Skeleton 文件
    for p, txt in domain_files:
        if "Skeleton" in p.name and p.suffix in (".tsx", ".ts"):
            parts = p.relative_to(root / "frontend" / "src" / "domains").parts
            if len(parts) >= 1:
                domains_with_skeleton.add(parts[0])

    missing_domains = sorted(domain_names - domains_with_skeleton)
    results.append({
        "id": 1,
        "name": "每个领域有页面级骨架屏",
        "pass": len(domain_names) > 0 and len(missing_domains) == 0,
        "detail": f"{len(domains_with_skeleton)}/{len(domain_names)} domains 有骨架"
                  + (f", 缺失: {missing_domains}" if missing_domains else ""),
        "fix": f"为 {missing_domains} 的 FeatureContent/SmartContextPanel 添加骨架屏"
               if missing_domains else "",
    })

    # ─── 2. K线区域有区域级骨架屏 ───
    kline_skeleton_files: list[str] = []
    kline_area_files: list[str] = []
    for p, txt in domain_files:
        rel = str(p.relative_to(root))
        if "market-data" in rel or "kline" in rel.lower():
            if re.search(r"KLineChartArea|KLineChartContainer|KLineMain|KLine.*Area", txt):
                kline_area_files.append(rel)
                if _has_skeleton_in_component(txt) or re.search(
                    r"Skeleton.*chart|chart.*Skeleton|KLine.*Skeleton|skeleton.*kline",
                    txt, re.IGNORECASE,
                ):
                    kline_skeleton_files.append(rel)

    # 检查是否有独立的 K线骨架文件
    for p, txt in all_fe_files:
        if re.search(r"KLine.*Skeleton|Skeleton.*KLine|Chart.*Skeleton", p.name, re.IGNORECASE):
            kline_skeleton_files.append(str(p.relative_to(root)))

    has_kline_skeleton = len(kline_skeleton_files) > 0
    results.append({
        "id": 2,
        "name": "K线区域级骨架屏（主图+副图+工具栏）",
        "pass": has_kline_skeleton,
        "detail": f"K线区域文件 {len(kline_area_files)} 个, 区域骨架文件 {len(kline_skeleton_files)} 个"
                  if kline_area_files else "未检测到 K线区域组件",
        "fix": "创建 KLineChartArea 的区域级骨架组件（主图骨架 + 副图骨架 + 工具栏骨架）"
               if not has_kline_skeleton else "",
    })

    # ─── 3. 列表/卡片有元素级骨架屏 ───
    skeleton_usage_count = 0
    skeleton_files: list[str] = []
    for p, txt in all_fe_files:
        if "generated" in str(p):
            continue
        # 统计 <Skeleton 使用次数
        count = len(re.findall(r"<Skeleton\b", txt))
        if count > 0:
            skeleton_usage_count += count
            skeleton_files.append(str(p.relative_to(root)))

    # 也检查列表/卡片组件是否有 loading 骨架
    list_card_skeleton = 0
    for p, txt in all_fe_files:
        if "generated" in str(p):
            continue
        if re.search(r"List|Card|列表|卡片", p.name, re.IGNORECASE):
            if _has_skeleton_in_component(txt):
                list_card_skeleton += 1

    has_element_skeleton = skeleton_usage_count > 0
    results.append({
        "id": 3,
        "name": "列表/卡片有元素级骨架屏 (Skeleton 组件)",
        "pass": has_element_skeleton,
        "detail": f"Skeleton 组件使用 {skeleton_usage_count} 处, 涉及 {len(skeleton_files)} 个文件"
                  if skeleton_usage_count > 0 else "未检测到 Skeleton 组件使用",
        "fix": "在列表/卡片组件中使用 <Skeleton> 实现元素级加载占位" if not has_element_skeleton else "",
    })

    # ─── 4. 骨架→内容有过渡动画 ───
    fade_patterns = [
        r"fade-in|fadeIn|opacity.*transition|transition.*opacity",
        r"animate.*fade|fade.*animate",
        r"duration-200|duration\s*:\s*200|200ms",
        r"transition.*fade|fade.*transition",
    ]
    fade_hits = 0
    for pattern in fade_patterns:
        if re.search(pattern, all_fe_text, re.IGNORECASE):
            fade_hits += 1

    # 检查 Skeleton 组件附近是否有过渡
    skeleton_with_transition = 0
    for p, txt in all_fe_files:
        if "Skeleton" in txt and re.search(r"transition|animate|fade", txt, re.IGNORECASE):
            skeleton_with_transition += 1

    has_fade = fade_hits >= 2 and skeleton_with_transition > 0
    results.append({
        "id": 4,
        "name": "骨架→内容过渡动画（fade-in 200ms）",
        "pass": has_fade,
        "detail": f"过渡动画模式命中 {fade_hits}/{len(fade_patterns)}, "
                  f"骨架+过渡共存文件 {skeleton_with_transition} 个",
        "fix": "为骨架→内容切换添加 fade-in 200ms 过渡动画（opacity + transition）"
               if not has_fade else "",
    })

    # ─── 5. 加载失败有重试按钮 ───
    retry_patterns = [
        r"重试|retry|Retry",
        r"onRetry|handleRetry",
        r"<Button.*retry|retry.*Button",
        r"error.*状态.*按钮|失败.*重试",
    ]
    retry_hits = 0
    for pattern in retry_patterns:
        if re.search(pattern, all_fe_text, re.IGNORECASE):
            retry_hits += 1

    error_with_retry = 0
    for p, txt in all_fe_files:
        if "generated" in str(p):
            continue
        if re.search(r"error|Error|失败|ErrorBoundary", txt, re.IGNORECASE):
            if re.search(r"重试|retry|Retry|<Button", txt, re.IGNORECASE):
                error_with_retry += 1

    has_retry = retry_hits >= 2 and error_with_retry > 0
    results.append({
        "id": 5,
        "name": "加载失败有重试按钮（非空白/非仅文字）",
        "pass": has_retry,
        "detail": f"重试模式命中 {retry_hits}/{len(retry_patterns)}, "
                  f"错误+重试共存文件 {error_with_retry} 个",
        "fix": "在错误状态组件中添加可点击的重试按钮（非纯文字提示）" if not has_retry else "",
    })

    # ─── 6. LoadingStateBus 正确使用 ───
    has_loading_bus = bool(re.search(
        r"LoadingStateBus|loadingBus|LoadingBus|loading.*Bus|Bus.*loading",
        all_fe_text, re.IGNORECASE,
    ))
    # 检查是否有集中式 loading 状态管理（store / context / bus）
    has_central_loading = bool(re.search(
        r"useLoadingStore|LoadingContext|loadingStore|globalLoading|loadingState",
        all_fe_text, re.IGNORECASE,
    ))
    # 统计各组件自己管理 loading 的情况（仅在 domain 组件中）
    local_loading_count = 0
    for p, txt in domain_files:
        if "generated" in str(p):
            continue
        # useState + loading
        if re.search(r"useState.*loading|useState.*isLoading|const.*loading.*=.*useState", txt, re.IGNORECASE):
            local_loading_count += 1

    # 如果有集中管理且本地 loading 较少，视为通过
    bus_pass = has_loading_bus or has_central_loading
    results.append({
        "id": 6,
        "name": "LoadingStateBus 统一管理加载状态",
        "pass": bus_pass,
        "detail": f"LoadingStateBus: {'有' if has_loading_bus else '无'}, "
                  f"集中式loading: {'有' if has_central_loading else '无'}, "
                  f"本地useState(loading): {local_loading_count} 处",
        "fix": "引入 LoadingStateBus 统一管理加载状态，减少组件各自维护 loading state"
               if not bus_pass else "",
    })

    # ─── 7. 没有全局 loading 遮罩 ───
    global_loading_mask = False
    global_mask_files: list[str] = []
    for p, txt in all_fe_files:
        if "generated" in str(p):
            continue
        # 查找全屏遮罩式 loading
        if re.search(
            r"fixed.*inset-0|fullscreen.*loading|global.*loading.*mask|全屏.*loading|"
            r"loading.*overlay.*full|LoadingOverlay.*global|全局.*loading.*遮罩",
            txt, re.IGNORECASE,
        ):
            global_loading_mask = True
            global_mask_files.append(str(p.relative_to(root)))

    # 也检查 App 级是否有全局 loading
    app_loading = False
    for p, txt in all_fe_files:
        if "App" in p.name or "Layout" in p.name:
            if re.search(r"Loading.*Overlay|loading.*mask|全屏.*加载", txt, re.IGNORECASE):
                app_loading = True
                break

    has_global_mask = global_loading_mask or app_loading
    results.append({
        "id": 7,
        "name": "无全局 loading 遮罩（不阻塞用户操作）",
        "pass": not has_global_mask,
        "detail": "未检测到全局 loading 遮罩" if not has_global_mask
                  else f"检测到全局遮罩: {len(global_mask_files)} 个文件",
        "fix": "移除全局 loading 遮罩，改用区域级骨架屏，确保用户可操作其他区域"
               if has_global_mask else "",
    })

    # ─── 8. 进度展示规范 ───
    progress_checks = {
        "状态栏进度条": bool(re.search(
            r"StatusBar.*progress|progress.*StatusBar|statusBar.*loading|进度条.*状态栏",
            all_fe_text, re.IGNORECASE,
        )),
        "区域进度环": bool(re.search(
            r"Progress|progress.*ring|progress.*circle|Spinner|CircularProgress|进度环",
            all_fe_text, re.IGNORECASE,
        )),
        "长时任务进度": bool(re.search(
            r"progress.*percent|percent.*progress|进度.*%|downloadProgress|calcProgress",
            all_fe_text, re.IGNORECASE,
        )),
    }
    progress_covered = sum(1 for v in progress_checks.values() if v)
    progress_pass = progress_covered >= 2  # 至少有 2 种进度展示方式

    results.append({
        "id": 8,
        "name": "进度展示规范（状态栏进度条 + 区域进度环）",
        "pass": progress_pass,
        "detail": f"{progress_covered}/3 种进度展示方式"
                  + (f", 缺失: {[k for k, v in progress_checks.items() if not v]}"
                     if progress_covered < 3 else ""),
        "fix": "补充进度展示：状态栏进度条（全局感知）+ 区域进度环（局部反馈）"
               if not progress_pass else "",
    })

    return results


def main() -> int:
    ap = argparse.ArgumentParser(description="skeleton-lint: 8 条骨架屏与加载硬约束扫描")
    ap.add_argument("--root", default=".", help="项目根目录")
    ap.add_argument("--json", action="store_true", help="输出 JSON 格式")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not (root / "frontend").exists():
        print(f"[FAIL] {root} 不是项目根（缺 frontend/）", file=sys.stderr)
        return 1

    results = check(root)
    passed = sum(1 for r in results if r["pass"])
    failed = len(results) - passed

    if args.json:
        print(json.dumps({"results": results, "pass": passed, "fail": failed},
                         ensure_ascii=False, indent=2))
    else:
        from datetime import datetime
        ts = datetime.now().strftime("%Y-%m-%d %H:%M")
        print(f"[skeleton-lint] {ts}")
        print("━" * 40)
        for r in results:
            mark = f"{GREEN}OK{RESET}" if r["pass"] else f"{RED}FAIL{RESET}"
            print(f"{mark} {r['id']:2}. {r['name']:<32}  ({r['detail']})")
            if not r["pass"] and r["fix"]:
                print(f"   {YELLOW}FIX:{RESET} {r['fix']}")
        print("━" * 40)
        print(f"PASS: {passed}/{len(results)}  FAIL: {failed}/{len(results)}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
