#!/usr/bin/env python3
"""skill-metrics report: 周/月度 skill KPI 报告（v1.0 · 2026-06-21）

纯 stdlib。从 collect.py 输出的 .trae/metrics/skill/{date}.jsonl 生成报告。

用法
----
    python report.py --period week      # 周报
    python report.py --period month     # 月报
    python report.py --json             # JSON 输出
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
CYAN = "\033[36m"
RESET = "\033[0m"


def load_metrics(root: Path, period: str) -> list[dict]:
    """读 .trae/metrics/skill/{date}.jsonl（按 period 过滤）。"""
    metrics_dir = root / ".trae" / "metrics" / "skill"
    if not metrics_dir.exists():
        return []

    days = 7 if period == "week" else 30
    cutoff = (datetime.now() - timedelta(days=days)).date()

    entries: list[dict] = []
    for f in sorted(metrics_dir.glob("*.jsonl")):
        try:
            d = datetime.strptime(f.stem, "%Y-%m-%d").date()
        except ValueError:
            continue
        if d < cutoff:
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return entries


def compute_kpis(entries: list[dict]) -> dict:
    """6 维 KPI 计算。"""
    if not entries:
        return {"total": 0, "kpis": {}}

    # K1 触发率
    explicit = [e for e in entries if e.get("sample_type") == "explicit"]
    triggered = sum(1 for e in explicit if e.get("triggered"))
    k1 = triggered / len(explicit) if explicit else 0.0

    # K2 误触发率
    negative = [e for e in entries if e.get("sample_type") == "negative"]
    false_trigger = sum(1 for e in negative if e.get("triggered"))
    k2 = false_trigger / len(negative) if negative else 0.0

    # K3 漏触发率
    expected_trigger = [e for e in entries if e.get("expected_trigger")]
    missed = sum(1 for e in expected_trigger if not e.get("triggered"))
    k3 = missed / len(expected_trigger) if expected_trigger else 0.0

    # K4 执行时长
    durations = [e.get("duration_ms", 0) for e in entries if e.get("duration_ms")]
    durations.sort()
    p50 = durations[len(durations) // 2] if durations else 0
    p95 = durations[int(len(durations) * 0.95)] if durations else 0
    p99 = durations[int(len(durations) * 0.99)] if durations else 0

    # K5 退出码分布
    exit_codes = Counter(e.get("exit_code", 0) for e in entries)
    k5 = exit_codes.get(0, 0) / len(entries) if entries else 0.0

    # K6 日志错误率
    error_logs = sum(1 for e in entries if any("ERROR" in str(l) for l in e.get("logs", [])))
    k6 = error_logs / len(entries) if entries else 0.0

    return {
        "total": len(entries),
        "kpis": {
            "K1_trigger_rate": round(k1 * 100, 1),
            "K2_false_trigger_rate": round(k2 * 100, 1),
            "K3_missed_trigger_rate": round(k3 * 100, 1),
            "K4_p50_ms": p50,
            "K4_p95_ms": p95,
            "K4_p99_ms": p99,
            "K5_exit_0_rate": round(k5 * 100, 1),
            "K6_error_log_rate": round(k6 * 100, 1),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="skill-metrics-report", description="周/月度 skill KPI 报告")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="项目根目录")
    parser.add_argument("--period", choices=["week", "month"], default="week")
    parser.add_argument("--json", action="store_true", help="JSON 输出")
    args = parser.parse_args(argv)

    entries = load_metrics(args.root, args.period)
    report = compute_kpis(entries)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    period_cn = {"week": "周", "month": "月"}[args.period]
    print(f"\n[skill-metrics] {period_cn}度报告（{report['total']} 条样本）")
    print("━" * 50)
    k = report["kpis"]
    print(f"K1 触发率        : {k.get('K1_trigger_rate', 'N/A')}%   (目标 ≥ 90%)")
    print(f"K2 误触发率      : {k.get('K2_false_trigger_rate', 'N/A')}%   (目标 ≤ 5%)")
    print(f"K3 漏触发率      : {k.get('K3_missed_trigger_rate', 'N/A')}%   (目标 ≤ 10%)")
    print(f"K4 p50 执行时长  : {k.get('K4_p50_ms', 'N/A')} ms")
    print(f"   p95           : {k.get('K4_p95_ms', 'N/A')} ms  (目标 ≤ 30000)")
    print(f"   p99           : {k.get('K4_p99_ms', 'N/A')} ms")
    print(f"K5 exit=0 比例   : {k.get('K5_exit_0_rate', 'N/A')}%   (目标 ≥ 95%)")
    print(f"K6 日志错误率    : {k.get('K6_error_log_rate', 'N/A')}%   (目标 ≤ 1%)")
    print("━" * 50)

    if report["total"] == 0:
        print("[WARN] 无 metrics 数据，请先跑 collect.py")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
