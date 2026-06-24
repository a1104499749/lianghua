#!/usr/bin/env python3
"""skeleton-lint: 扫描前端骨架屏规范 8 项合规性。

Usage: python scan.py [--root <project_root>] [--json]
Exit:  0 = 全 PASS, 1 = 有 FAIL
Stdlib only, zero dependency, < 2s on Windows.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
RESET = "\033[0m"


def _read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _scan_tsx_files(root: Path, subdir: str) -> list[Path]:
    """扫描 frontend/src/{subdir} 下的 .tsx 文件。"""
    base = root / "frontend" / "src" / subdir
    if not base.exists():
        return []
    return list(base.rglob("*.tsx"))


def check(root: Path) -> list[dict]:
    """执行 8 项检查。"""
    results: list[dict] = []
    frontend_src = root / "frontend" / "src"
    domains_dir = frontend_src / "domains"
    shared_dir = frontend_src / "shared"

    # 1. 无白屏加载（return null / return <div> 在 load 场景）
    # 排除三种合法模式：
    #   a) 文件已使用 Skeleton/LoadingStateBus/useAssetLoadStatus（有骨架屏保护）
    #   b) return null 在 useMemo/useCallback 内（数据转换，非渲染白屏）
    #   c) return null 在 if 块内（条件渲染，如"无共振不显示横幅"）
    whitelist_hits: list[str] = []
    if domains_dir.exists():
        for p in domains_dir.rglob("*.tsx"):
            txt = _read_text(p)
            has_skeleton = "Skeleton" in txt or "LoadingStateBus" in txt or "useAssetLoadStatus" in txt
            # 查找 return null 或 return <div> 且附近有 load 关键字
            for m in re.finditer(r"return\s+(null|<div[^>]*>\s*(加载|loading|load)[^<]*</div>)", txt, re.IGNORECASE):
                # a) 文件已使用骨架屏
                if has_skeleton:
                    continue
                # b) return null 在 useMemo/useCallback 内（检查前 500 字符是否有未闭合的 useMemo/useCallback）
                before = txt[:m.start()]
                last_hook = max(before.rfind("useMemo("), before.rfind("useCallback("))
                last_close = before.rfind(");")
                if last_hook > last_close:
                    continue
                # c) return null 在 if 块内（同行或前一行有 if）
                line_start = before.rfind("\n") + 1
                line_and_prev = txt[line_start : m.start() + 20]
                prev_line_start = before.rfind("\n", 0, line_start - 1) + 1
                prev_line = txt[prev_line_start:line_start]
                if re.search(r"\bif\s*\(", line_and_prev) or re.search(r"\bif\s*\(", prev_line):
                    continue
                rel = p.relative_to(root)
                whitelist_hits.append(f"{rel}:{txt[:m.start()].count(chr(10)) + 1}")
    results.append({
        "id": 1, "name": "无白屏加载",
        "pass": len(whitelist_hits) == 0,
        "detail": f"{len(whitelist_hits)} hits" if whitelist_hits else "0 hits",
        "fix": f"白屏位置: {', '.join(whitelist_hits[:3])} — 用骨架屏替代" if whitelist_hits else "",
    })

    # 2. LoadingStateBus 使用（不手动管理 loading）
    manual_loading_hits: list[str] = []
    if domains_dir.exists():
        for p in domains_dir.rglob("*.tsx"):
            txt = _read_text(p)
            if re.search(r"useState\s*\(\s*(false|true)\s*\).*loading|setLoading", txt, re.IGNORECASE):
                # 排除骨架屏组件自身
                if "Skeleton" not in p.name:
                    rel = p.relative_to(root)
                    manual_loading_hits.append(str(rel))
    results.append({
        "id": 2, "name": "LoadingStateBus 使用",
        "pass": len(manual_loading_hits) == 0,
        "detail": f"{len(manual_loading_hits)} hits" if manual_loading_hits else "0 hits (全部用 useAssetLoadStatus)",
        "fix": f"手动 loading: {', '.join(manual_loading_hits[:3])} — 用 useAssetLoadStatus 替代" if manual_loading_hits else "",
    })

    # 3. 确定性伪随机（骨架屏不用 Math.random）
    random_hits: list[str] = []
    for sub in (domains_dir, shared_dir):
        if not sub.exists():
            continue
        for p in sub.rglob("*Skeleton*.tsx"):
            txt = _read_text(p)
            if "Math.random()" in txt:
                rel = p.relative_to(root)
                random_hits.append(str(rel))
    results.append({
        "id": 3, "name": "确定性伪随机",
        "pass": len(random_hits) == 0,
        "detail": "seeded random" if not random_hits else f"{len(random_hits)} hits",
        "fix": f"Math.random 位置: {', '.join(random_hits)} — 用 createSeededRandom 替代" if random_hits else "",
    })

    # 4. 三级骨架体系（KLineSkeleton + FactorSkeleton + Skeleton）
    kline_sk = frontend_src / "domains" / "market-data" / "components" / "KLineSkeleton.tsx"
    factor_sk = frontend_src / "domains" / "factor" / "components" / "FactorSkeleton.tsx"
    base_sk = frontend_src / "shared" / "components" / "ui" / "Skeleton.tsx"
    missing_sk: list[str] = []
    if not kline_sk.exists():
        missing_sk.append("KLineSkeleton.tsx (页面级)")
    if not factor_sk.exists():
        missing_sk.append("FactorSkeleton.tsx (区域级)")
    if not base_sk.exists():
        missing_sk.append("Skeleton.tsx (元素级)")
    results.append({
        "id": 4, "name": "三级骨架体系",
        "pass": len(missing_sk) == 0,
        "detail": "KLineSkeleton + FactorSkeleton + Skeleton" if not missing_sk else f"缺失: {', '.join(missing_sk)}",
        "fix": f"需创建: {', '.join(missing_sk)}" if missing_sk else "",
    })

    # 5. 骨架屏模拟真实结构（animate-pulse + 结构化布局）
    structure_pass = True
    structure_detail = "animate-pulse + 结构化"
    if kline_sk.exists():
        txt = _read_text(kline_sk)
        if "animate-pulse" not in txt:
            structure_pass = False
            structure_detail = "KLineSkeleton 缺少 animate-pulse"
    else:
        structure_pass = False
        structure_detail = "KLineSkeleton 不存在"
    results.append({
        "id": 5, "name": "骨架屏模拟真实结构",
        "pass": structure_pass,
        "detail": structure_detail,
        "fix": "骨架屏需用 animate-pulse + 模拟真实内容结构" if not structure_pass else "",
    })

    # 6. orval hooks 使用（不手写 fetch）
    fetch_hits: list[str] = []
    if domains_dir.exists():
        for p in domains_dir.rglob("*.tsx"):
            txt = _read_text(p)
            # 排除 generated 目录
            if "generated" in str(p):
                continue
            if re.search(r"\bfetch\s*\(", txt):
                rel = p.relative_to(root)
                fetch_hits.append(str(rel))
    results.append({
        "id": 6, "name": "orval hooks 使用",
        "pass": len(fetch_hits) == 0,
        "detail": f"{len(fetch_hits)} hits" if fetch_hits else "0 hits (全部用 orval hooks)",
        "fix": f"手写 fetch: {', '.join(fetch_hits[:3])} — 用 orval generated hooks 替代" if fetch_hits else "",
    })

    # 7. data-health API 不手写（只匹配 fetch() 调用且 URL 含 data-health，不匹配变量名 refetchKline）
    data_health_hits: list[str] = []
    if domains_dir.exists():
        for p in domains_dir.rglob("*.tsx"):
            txt = _read_text(p)
            # 仅匹配 fetch('...data-health...') / fetch("...data-health...") / fetch(`...data-health...`)
            # 不匹配 refetchKline / useRefetchKline 等变量名
            if re.search(r"fetch\s*\(\s*['\"`][^'\"]*data-health", txt):
                rel = p.relative_to(root)
                data_health_hits.append(str(rel))
    results.append({
        "id": 7, "name": "data-health API 不手写",
        "pass": len(data_health_hits) == 0,
        "detail": f"{len(data_health_hits)} hits" if data_health_hits else "0 hits",
        "fix": f"手写 data-health: {', '.join(data_health_hits)} — 用 orval hooks 替代" if data_health_hits else "",
    })

    # 8. 进度浮层实现（骨架屏组件有 message/progress props）
    progress_pass = False
    progress_detail = "message + progress props"
    if kline_sk.exists():
        txt = _read_text(kline_sk)
        if "message" in txt and "progress" in txt:
            progress_pass = True
        else:
            progress_detail = "KLineSkeleton 缺少 message/progress props"
    else:
        progress_detail = "KLineSkeleton 不存在"
    results.append({
        "id": 8, "name": "进度浮层实现",
        "pass": progress_pass,
        "detail": progress_detail,
        "fix": "骨架屏需支持 message + progress props（加载消息 + 进度条）" if not progress_pass else "",
    })

    return results


def print_report(results: list[dict]) -> int:
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    print(f"[skeleton-lint] {now}")
    print("━" * 35)

    for r in results:
        status = f"{GREEN}✅{RESET}" if r["pass"] else f"{RED}❌{RESET}"
        print(f"{status} {r['id']}. {r['name']:<28} ({r['detail']})")
        if not r["pass"] and r["fix"]:
            print(f"       {YELLOW}修复: {r['fix']}{RESET}")

    print("━" * 35)
    fail_count = sum(1 for r in results if not r["pass"])
    pass_count = len(results) - fail_count
    print(f"PASS: {pass_count}/{len(results)}  FAIL: {fail_count}/{len(results)}")
    return 0 if fail_count == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="skeleton-lint scanner")
    parser.add_argument("--root", default=".", help="项目根目录")
    parser.add_argument("--json", action="store_true", help="JSON 输出")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    results = check(root)

    if args.json:
        print(json.dumps({"results": results, "pass": all(r["pass"] for r in results)}, ensure_ascii=False, indent=2))
    else:
        return print_report(results)
    return 0 if all(r["pass"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
