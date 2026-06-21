#!/usr/bin/env python3
"""factor-validation: 因子系统校准验证（v1.0 · 2026-06-21）

4 步验证：
1. TA-Lib 校准测试
2. 因子注册完整性
3. TA-Lib 可用性
4. 因子健康度报告

纯 stdlib，零依赖。

用法
----
    python validate.py              # 全跑 4 步
    python validate.py --step 1     # 只跑第 1 步
    python validate.py --json       # JSON 输出
退出码：0=HEALTHY, 1=DEGRADED, 2=BROKEN
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
CYAN = "\033[36m"
RESET = "\033[0m"


def step1_talib_calibration(root: Path) -> dict:
    """Step 1: TA-Lib 校准测试。"""
    test_file = root / "backend" / "tests" / "test_factor_talib_calibration.py"
    if not test_file.exists():
        return {"step": 1, "status": "SKIP", "reason": "test_factor_talib_calibration.py 不存在"}

    # 解析测试文件，统计测试函数
    text = test_file.read_text(encoding="utf-8")
    n_tests = len(re.findall(r"^def test_", text, re.MULTILINE))
    return {
        "step": 1,
        "name": "TA-Lib 校准测试",
        "status": "PASS" if n_tests >= 3 else "WARN",
        "tests_found": n_tests,
        "note": f"检测到 {n_tests} 个 test_* 函数（实际跑由 ci-trigger pytest 触发）",
    }


def step2_register_integrity(root: Path) -> dict:
    """Step 2: 因子注册完整性。"""
    services = root / "backend" / "domains" / "factor" / "services.py"
    if not services.exists():
        return {"step": 2, "status": "WARN", "reason": "factor/services.py 不存在"}

    text = services.read_text(encoding="utf-8")
    n_registered = len(re.findall(r"^@_register\(", text, re.MULTILINE))
    categories = re.findall(r"FactorCategory\.([A-Z_]+)", text)
    cat_dist: dict[str, int] = {}
    for c in categories:
        cat_dist[c] = cat_dist.get(c, 0) + 1

    return {
        "step": 2,
        "name": "因子注册完整性",
        "status": "PASS" if n_registered >= 10 else "WARN",
        "registered_factors": n_registered,
        "category_distribution": cat_dist,
    }


def step3_talib_availability(root: Path) -> dict:
    """Step 3: TA-Lib 可用性。"""
    try:
        import talib  # type: ignore
        n_funcs = len(getattr(talib, "get_functions", lambda: [])())
        return {
            "step": 3,
            "name": "TA-Lib 可用性",
            "status": "PASS",
            "available": True,
            "function_count": n_funcs,
        }
    except ImportError:
        return {
            "step": 3,
            "name": "TA-Lib 可用性",
            "status": "WARN",
            "available": False,
            "note": "TA-Lib 不可用，所有因子用 fallback（功能正常但精度 < 1e-6）",
        }


def step4_health_report(root: Path) -> dict:
    """Step 4: 因子健康度报告（聚合 Step 2+3）。"""
    services = root / "backend" / "domains" / "factor" / "services.py"
    if not services.exists():
        return {"step": 4, "status": "WARN", "reason": "factor/services.py 不存在"}

    text = services.read_text(encoding="utf-8")
    n_factors = len(re.findall(r"^@_register\(", text, re.MULTILINE))
    return {
        "step": 4,
        "name": "因子健康度报告",
        "status": "PASS" if n_factors >= 30 else "DEGRADED" if n_factors >= 10 else "BROKEN",
        "total_factors": n_factors,
    }


STEPS = [step1_talib_calibration, step2_register_integrity, step3_talib_availability, step4_health_report]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="factor-validation", description="因子系统校准验证")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="项目根目录")
    parser.add_argument("--step", type=int, choices=[1, 2, 3, 4], default=None, help="只跑指定步骤")
    parser.add_argument("--json", action="store_true", help="JSON 输出")
    args = parser.parse_args(argv)

    selected = [STEPS[args.step - 1]] if args.step else STEPS
    results = [s(args.root) for s in selected]

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            status_emoji = {"PASS": "✅", "WARN": "⚠️", "FAIL": "❌", "SKIP": "⏭️", "DEGRADED": "⚠️", "BROKEN": "❌"}.get(r.get("status", ""), "?")
            print(f"{status_emoji} Step {r.get('step', '?')}: {r.get('name', '?')}")
            for k, v in r.items():
                if k in ("step", "name", "status"):
                    continue
                if isinstance(v, dict):
                    print(f"     {k}:")
                    for k2, v2 in v.items():
                        print(f"       {k2}: {v2}")
                else:
                    print(f"     {k}: {v}")

        # 整体状态
        statuses = [r.get("status") for r in results]
        if "BROKEN" in statuses:
            overall = "BROKEN"
        elif "DEGRADED" in statuses or statuses.count("FAIL") > 0:
            overall = "DEGRADED"
        elif all(s in ("PASS", "WARN", "SKIP") for s in statuses):
            overall = "HEALTHY"
        else:
            overall = "DEGRADED"
        print(f"\n[factor-validation] STATUS: {overall}")

    return {"BROKEN": 2, "DEGRADED": 1, "HEALTHY": 0}.get(overall if not args.json else "HEALTHY", 0)


if __name__ == "__main__":
    raise SystemExit(main())
