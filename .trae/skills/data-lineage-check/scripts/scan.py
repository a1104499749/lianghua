#!/usr/bin/env python3
"""data-lineage-check: 扫描数据血缘追踪与版本管理 7 项合规性。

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

# 8 类 Provider 期望的依赖关系（文档基线）
EXPECTED_DEPENDENCIES = {
    "kline_provider.py": [],  # 原始数据
    "factor_provider.py": ["KLINE"],
    "signal_provider.py": ["FACTOR", "KLINE"],
    "portfolio_provider.py": [],  # append-only
    "risk_provider.py": ["POSITION", "KLINE", "FACTOR"],
    "alert_provider.py": ["SIGNAL", "REALTIME_QUOTE"],
    "backtest_provider.py": ["KLINE", "FACTOR"],
    "realtime_provider.py": [],  # 原始数据流
}

REQUIRED_PROVIDERS = {
    "kline_provider.py", "factor_provider.py", "signal_provider.py",
    "portfolio_provider.py", "risk_provider.py", "alert_provider.py",
    "backtest_provider.py", "realtime_provider.py",
}


def _read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def check(root: Path) -> list[dict]:
    """执行 7 项检查。"""
    results: list[dict] = []
    di_dir = root / "backend" / "data_infrastructure"
    lineage_path = di_dir / "lineage" / "tracker.py"
    versioning_path = di_dir / "versioning" / "manager.py"
    providers_dir = di_dir / "dag" / "providers"
    engine_path = di_dir / "dag" / "engine.py"

    lineage_txt = _read_text(lineage_path)
    versioning_txt = _read_text(versioning_path)
    engine_txt = _read_text(engine_path)

    # 1. 血缘追踪器接口完整
    required_methods = ["record_lineage", "get_lineage", "get_downstream_impact", "compare_versions"]
    missing_methods = [m for m in required_methods if m not in lineage_txt]
    results.append({
        "id": 1, "name": "血缘追踪器接口完整",
        "pass": len(missing_methods) == 0,
        "detail": "/".join(required_methods) if not missing_methods else f"缺失: {','.join(missing_methods)}",
        "fix": f"tracker.py 需实现: {', '.join(missing_methods)}" if missing_methods else "",
    })

    # 2. 8 类 Provider 记录血缘
    provider_files = list(providers_dir.glob("*_provider.py")) if providers_dir.exists() else []
    providers_with_lineage: list[str] = []
    providers_without_lineage: list[str] = []
    for p in provider_files:
        txt = _read_text(p)
        if "record_lineage" in txt or "lineage_tracker" in txt or "LineageRecord" in txt:
            providers_with_lineage.append(p.name)
        else:
            providers_without_lineage.append(p.name)
    # kline_provider 可能不记录血缘（原始数据），其他应该记录
    required_lineage_providers = REQUIRED_PROVIDERS - {"kline_provider.py", "realtime_provider.py"}
    missing_lineage = required_lineage_providers - set(providers_with_lineage)
    results.append({
        "id": 2, "name": "Provider 记录血缘",
        "pass": len(missing_lineage) == 0,
        "detail": f"{len(providers_with_lineage)}/{len(required_lineage_providers)}: {', '.join(sorted(providers_with_lineage))}",
        "fix": f"缺失: {', '.join(sorted(missing_lineage))} 需在 load_asset() 后调用 record_lineage()" if missing_lineage else "",
    })

    # 3. asset_id 格式一致（检查 Provider 中是否有 asset_id 构造）
    asset_id_pass = True
    asset_id_details: list[str] = []
    for p in provider_files:
        txt = _read_text(p)
        if "asset_id" not in txt and "f\"kline:" not in txt and "f'kline:" not in txt:
            # 原始数据 provider 可能用其他方式
            if p.name not in ("kline_provider.py", "realtime_provider.py"):
                asset_id_pass = False
                asset_id_details.append(f"{p.name} 缺少 asset_id 构造")
    results.append({
        "id": 3, "name": "asset_id 格式一致",
        "pass": asset_id_pass,
        "detail": "{type}:{symbol}:{period}[:{extra}]" if asset_id_pass else "; ".join(asset_id_details),
        "fix": "Provider 需按 {type}:{symbol}:{period}[:{extra}] 格式构造 asset_id" if not asset_id_pass else "",
    })

    # 4. 版本管理器接入
    required_vm_methods = ["record_version", "rollback", "cleanup_old_versions"]
    missing_vm = [m for m in required_vm_methods if m not in versioning_txt]
    results.append({
        "id": 4, "name": "版本管理器接入",
        "pass": len(missing_vm) == 0,
        "detail": "/".join(required_vm_methods) if not missing_vm else f"缺失: {','.join(missing_vm)}",
        "fix": f"manager.py 需实现: {', '.join(missing_vm)}" if missing_vm else "",
    })

    # 5. 线程安全
    thread_safe = "threading.Lock" in lineage_txt and "with self._lock" in lineage_txt
    results.append({
        "id": 5, "name": "线程安全",
        "pass": thread_safe,
        "detail": "threading.Lock 已实现" if thread_safe else "未实现锁保护",
        "fix": "tracker.py 需用 threading.Lock 保护 _records 读写" if not thread_safe else "",
    })

    # 6. 上游依赖声明正确（检查 _DEPENDENCY_RULES）
    dep_pass = "_DEPENDENCY_RULES" in engine_txt
    dep_details: list[str] = []
    if dep_pass:
        # 检查关键依赖是否声明
        for provider_name, expected_deps in EXPECTED_DEPENDENCIES.items():
            if not expected_deps:
                continue
            # 简化检查：在 engine.py 中查找 provider 对应的依赖声明
            for dep in expected_deps:
                # 检查 AssetType 枚举值是否出现
                if dep not in engine_txt and dep.lower() not in engine_txt:
                    dep_details.append(f"{provider_name} 缺少 {dep} 依赖")
    if dep_details:
        dep_pass = False
    results.append({
        "id": 6, "name": "上游依赖声明正确",
        "pass": dep_pass,
        "detail": "_DEPENDENCY_RULES 已声明" if dep_pass and not dep_details else f"问题: {'; '.join(dep_details[:3])}",
        "fix": f"engine.py _DEPENDENCY_RULES 需声明: {'; '.join(dep_details[:3])}" if dep_details else "",
    })

    # 7. 版本对比功能
    compare_pass = "compare_versions" in lineage_txt and "compute_engine" in lineage_txt
    results.append({
        "id": 7, "name": "版本对比功能",
        "pass": compare_pass,
        "detail": "compute_engine/duration/quality/upstream" if compare_pass else "未实现完整对比",
        "fix": "compare_versions 需返回 compute_engine/duration/quality/upstream 字段" if not compare_pass else "",
    })

    return results


def print_report(results: list[dict]) -> int:
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    print(f"[data-lineage-check] {now}")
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
    parser = argparse.ArgumentParser(description="data-lineage-check scanner")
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
