#!/usr/bin/env python3
"""collect.py — Skill/Rule/Domain 指标采集（v1.0 · 2026-06-21）

采集 3 类数据：
1. skill trace：每次执行（exit code + duration + 错误数）
2. rule 违规：每次 CI 跑出的违规（rule_id + file + line）
3. domain 引用：跨域引用检测（source_domain → target_domain）

输出 JSONL 到 `.trae/metrics/{skill|rule|domain}/{YYYY-MM-DD}.jsonl`

用法
----
    # 采集当日
    python collect.py --output .trae/metrics/

    # 指定日期
    python collect.py --date 2026-06-21 --output .trae/metrics/
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Final

# 8 backend contexts + 8 frontend domains
BACKEND_DOMAINS: Final[set[str]] = {
    "market_data", "factor", "strategy", "backtest",
    "portfolio", "alert", "report", "risk",
}
FRONTEND_DOMAINS: Final[set[str]] = {
    "market-data", "factor", "strategy", "backtest",
    "portfolio", "monitor", "report", "risk",
}


def collect_skill_traces(date: str, project_root: Path) -> list[dict[str, Any]]:
    """采集当日 skill 执行 trace（v1 简化版：从日志文件解析）。

    v1 阶段 skill trace 由开发者手动调用 `emit_skill_trace()` 写入。
    v2 阶段将自动注入。
    """
    trace_dir = project_root / ".trae" / "metrics" / "skill"
    trace_file = trace_dir / f"{date}.jsonl"
    if not trace_file.exists():
        return []
    with trace_file.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def collect_rule_violations(date: str, project_root: Path) -> list[dict[str, Any]]:
    """采集当日 rule 违规（从 arch-audit / consistency-check 报告解析）。"""
    violation_file = (
        project_root / ".trae" / "metrics" / "rule" / f"{date}.jsonl"
    )
    if not violation_file.exists():
        return []
    with violation_file.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def collect_domain_refs(project_root: Path) -> list[dict[str, Any]]:
    """扫描代码检测跨域引用。

    简化版 v1：用 grep 模式匹配 `from domains/{x}/` 和 `import {x} from @domains/{x}/`。
    """
    refs: list[dict[str, Any]] = []
    cross_pattern = re.compile(
        r"(?:from\s+domains\.([a-z_]+)|from\s+@domains/([a-z-]+))"
    )
    for py_file in (project_root / "backend" / "domains").rglob("*.py"):
        for match in cross_pattern.finditer(py_file.read_text(encoding="utf-8")):
            target = match.group(1) or match.group(2)
            if target in BACKEND_DOMAINS or target in FRONTEND_DOMAINS:
                refs.append({
                    "source_file": str(py_file.relative_to(project_root)),
                    "target_domain": target,
                    "ref_type": "python_import",
                })
    return refs


def emit_skill_trace(
    project_root: Path,
    skill_name: str,
    exit_code: int,
    duration_ms: int,
    log_error_count: int = 0,
    extra: dict[str, Any] | None = None,
) -> None:
    """手动发射一条 skill trace（开发者在脚本中调用）。"""
    date = datetime.now().strftime("%Y-%m-%d")
    trace_dir = project_root / ".trae" / "metrics" / "skill"
    trace_dir.mkdir(parents=True, exist_ok=True)
    record = {
        "skill_name": skill_name,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "exit_code": exit_code,
        "duration_ms": duration_ms,
        "log_error_count": log_error_count,
    }
    if extra:
        record.update(extra)
    with (trace_dir / f"{date}.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="collect", description="采集 skill/rule/domain 指标")
    parser.add_argument("--output", default=".trae/metrics/", help="输出根目录")
    parser.add_argument("--date", default=None, help="日期（YYYY-MM-DD，默认今天）")
    parser.add_argument("--project-root", default=".", help="项目根目录")
    args = parser.parse_args(argv)

    date = args.date or datetime.now().strftime("%Y-%m-%d")
    project_root = Path(args.project_root).resolve()

    print(f"[collect] date={date} project={project_root}")

    skill_traces = collect_skill_traces(date, project_root)
    rule_violations = collect_rule_violations(date, project_root)
    domain_refs = collect_domain_refs(project_root)

    print(f"  skill traces:   {len(skill_traces)}")
    print(f"  rule violations: {len(rule_violations)}")
    print(f"  domain refs:    {len(domain_refs)}")

    # 6 维 KPI 计算
    if skill_traces:
        total = len(skill_traces)
        success = sum(1 for t in skill_traces if t["exit_code"] == 0)
        durations = sorted(t["duration_ms"] for t in skill_traces)
        p50 = durations[total // 2]
        p95 = durations[min(total - 1, int(total * 0.95))]
        p99 = durations[min(total - 1, int(total * 0.99))]

        print(f"\n[KPI K5 退出码分布] success={success}/{total} "
              f"({success / total * 100:.1f}%)")
        print(f"[KPI K4 执行时长] p50={p50}ms p95={p95}ms p99={p99}ms")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
