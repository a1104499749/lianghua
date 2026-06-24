#!/usr/bin/env python3
"""data-quality-check: 扫描数据基础设施层质量引擎 8 项合规性。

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

# Windows 下强制 stdout/stderr 使用 UTF-8，避免中文乱码
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
RESET = "\033[0m"

# 8 类校验器期望文件名
EXPECTED_VALIDATORS = {
    "kline_validator.py",
    "factor_validator.py",
    "signal_validator.py",
    "portfolio_validator.py",
    "risk_validator.py",
    "alert_validator.py",
    "backtest_validator.py",
    "realtime_validator.py",
}

# 8 类 asset_type
EXPECTED_ASSET_TYPES = {
    "kline", "factor", "signal", "portfolio",
    "risk", "alert", "backtest", "realtime_quote",
}


def _read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def check(root: Path) -> list[dict]:
    """执行 8 项检查。"""
    results: list[dict] = []
    di_dir = root / "backend" / "data_infrastructure"
    validators_dir = di_dir / "quality" / "validators"
    engine_path = di_dir / "quality" / "engine.py"
    providers_dir = di_dir / "dag" / "providers"
    container_path = di_dir / "container.py"

    # 1. 8 类校验器文件存在
    existing_validators: set[str] = set()
    if validators_dir.exists():
        existing_validators = {p.name for p in validators_dir.glob("*_validator.py")}
    missing_validators = EXPECTED_VALIDATORS - existing_validators
    results.append({
        "id": 1, "name": "8 类校验器文件存在",
        "pass": len(missing_validators) == 0,
        "detail": f"{len(existing_validators)}/8: {', '.join(sorted(existing_validators))}" if existing_validators else "0/8",
        "fix": f"缺失: {', '.join(sorted(missing_validators))}" if missing_validators else "",
    })

    # 2. 校验器已注册到引擎（在 container.py 或 provider 中注册）
    registered_types: set[str] = set()
    if container_path.exists():
        txt = _read_text(container_path)
        # 匹配 register_validator("kline", ...) 或 register_validator(asset_type="kline", ...)
        for m in re.finditer(r'register_validator\s*\(\s*["\']([a-z_]+)["\']', txt):
            registered_types.add(m.group(1))
    # 也检查 providers 目录中的注册
    if providers_dir.exists():
        for p in providers_dir.glob("*_provider.py"):
            txt = _read_text(p)
            for m in re.finditer(r'register_validator\s*\(\s*["\']([a-z_]+)["\']', txt):
                registered_types.add(m.group(1))
    missing_types = EXPECTED_ASSET_TYPES - registered_types
    results.append({
        "id": 2, "name": "校验器已注册到引擎",
        "pass": len(missing_types) == 0,
        "detail": f"{len(registered_types)}/8 registered: {', '.join(sorted(registered_types))}" if registered_types else "0/8",
        "fix": f"缺失注册: {', '.join(sorted(missing_types))}" if missing_types else "",
    })

    # 3. 六层校验完整（K 线必须有 5 层：完整性/格式/逻辑/时序/异常值）
    kline_validator_path = validators_dir / "kline_validator.py"
    kline_layers: list[str] = []
    if kline_validator_path.exists():
        txt = _read_text(kline_validator_path)
        for layer in ["completeness", "format", "logic", "timeseries", "outliers"]:
            if f"validate_{layer}" in txt:
                kline_layers.append(layer)
    kline_pass = len(kline_layers) >= 5
    results.append({
        "id": 3, "name": "六层校验完整（K 线 5 层）",
        "pass": kline_pass,
        "detail": f"kline: {len(kline_layers)}层 ({', '.join(kline_layers)})",
        "fix": "K 线校验器需实现 validate_completeness/format/logic/timeseries/outliers" if not kline_pass else "",
    })

    # 4. 评分公式一致
    engine_txt = _read_text(engine_path) if engine_path.exists() else ""
    formula_pass = "100.0 - error_count * 20.0 - warning_count * 5.0" in engine_txt
    results.append({
        "id": 4, "name": "评分公式一致",
        "pass": formula_pass,
        "detail": "100 - error*20 - warning*5" if formula_pass else "公式不匹配",
        "fix": "engine.py 评分公式应为: max(0.0, 100.0 - error_count * 20.0 - warning_count * 5.0)" if not formula_pass else "",
    })

    # 5. Provider 调用质量校验
    provider_files = list(providers_dir.glob("*_provider.py")) if providers_dir.exists() else []
    providers_with_validate: list[str] = []
    providers_without_validate: list[str] = []
    for p in provider_files:
        txt = _read_text(p)
        if re.search(r"quality[_engine]?\.validate\s*\(|\.validate\s*\(\s*asset_id", txt):
            providers_with_validate.append(p.name)
        else:
            providers_without_validate.append(p.name)
    # kline_provider 可能不直接调用（原始数据），其他应该调用
    required_validate_providers = {
        "factor_provider.py", "signal_provider.py", "portfolio_provider.py",
        "risk_provider.py", "alert_provider.py", "backtest_provider.py",
        "realtime_provider.py",
    }
    missing_validate = required_validate_providers - set(providers_with_validate)
    results.append({
        "id": 5, "name": "Provider 调用质量校验",
        "pass": len(missing_validate) == 0,
        "detail": f"{len(providers_with_validate)}/{len(required_validate_providers)}: {', '.join(sorted(providers_with_validate))}",
        "fix": f"缺失: {', '.join(sorted(missing_validate))} 需在 load_asset() 后调用 quality_engine.validate()" if missing_validate else "",
    })

    # 6. 异常隔离（try/except 包裹校验器执行）
    isolation_pass = "except Exception" in engine_txt and "校验器" in engine_txt and "执行失败" in engine_txt
    results.append({
        "id": 6, "name": "异常隔离",
        "pass": isolation_pass,
        "detail": "try/except 已实现" if isolation_pass else "未实现异常隔离",
        "fix": "engine.py validate() 中校验器执行需 try/except，单个失败不影响其他" if not isolation_pass else "",
    })

    # 7. 质量事件记录
    events_pass = "_quality_events" in engine_txt and "deque" in engine_txt
    results.append({
        "id": 7, "name": "质量事件记录",
        "pass": events_pass,
        "detail": "deque maxlen=200" if events_pass else "未实现",
        "fix": "engine.py 需用 deque(maxlen=200) 记录质量事件" if not events_pass else "",
    })

    # 8. 评分阈值可查询
    query_pass = "get_quality_score" in engine_txt and "get_quality_coverage" in engine_txt
    results.append({
        "id": 8, "name": "评分阈值可查询",
        "pass": query_pass,
        "detail": "get_quality_score + get_quality_coverage" if query_pass else "未实现",
        "fix": "engine.py 需实现 get_quality_score() 和 get_quality_coverage()" if not query_pass else "",
    })

    return results


def print_report(results: list[dict]) -> int:
    """打印报告，返回退出码。"""
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    print(f"[data-quality-check] {now}")
    print("━" * 35)

    pass_count = 0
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
    parser = argparse.ArgumentParser(description="data-quality-check scanner")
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
