#!/usr/bin/env python3
"""check_coverage.py — Domain 覆盖度检查（v1.0 · 2026-06-21）

读 `docs/mappings/skill-domain-map.csv` 与 `rule-domain-map.csv`，
计算 DDD 8 contexts 的 skill 覆盖度 / rule 触达率 / 跨域污染率。

用法
----
    python check_coverage.py
    python check_coverage.py --format json
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

MAPPINGS_DIR = Path(__file__).parents[4] / "docs" / "mappings"
SKILL_MAP = MAPPINGS_DIR / "skill-domain-map.csv"
RULE_MAP = MAPPINGS_DIR / "rule-domain-map.csv"

BACKEND_DOMAINS = {
    "market_data", "factor", "strategy", "backtest",
    "portfolio", "alert", "report", "risk",
}
FRONTEND_DOMAINS = {
    "market-data", "factor", "strategy", "backtest",
    "portfolio", "monitor", "report", "risk",
}


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _domain_in_row(row: dict, domain: str) -> bool:
    """匹配规则（与 query.py 一致）：
    1. primary_domain == 'ALL' → 覆盖所有
    2. primary_domain == domain → 命中
    3. primary_domain == 'backend' 且 domain ∈ 8 backend contexts → 命中
    4. primary_domain == 'frontend' 且 domain ∈ 8 frontend domains → 命中
    5. domain ∈ secondary_domains.split('+') → 命中
    """
    primary = row.get("primary_domain", "").strip()
    secondary = row.get("secondary_domains", "").strip()
    if primary == "ALL" or primary == domain:
        return True
    if primary == "backend" and domain in BACKEND_DOMAINS:
        return True
    if primary == "frontend" and domain in FRONTEND_DOMAINS:
        return True
    return domain in secondary.split("+")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="check_coverage", description="domain 覆盖度检查")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    args = parser.parse_args(argv)

    skills = _read_csv(SKILL_MAP)
    rules = _read_csv(RULE_MAP)

    report: dict[str, dict] = {}
    for domain in sorted(BACKEND_DOMAINS):
        skill_hits = [s["skill_name"] for s in skills if _domain_in_row(s, domain)]
        rule_hits = [r["rule_id"] for r in rules if _domain_in_row(r, domain)]
        report[domain] = {
            "skill_count": len(skill_hits),
            "rule_count": len(rule_hits),
            "skills": skill_hits,
            "rules": rule_hits,
        }

    # D1: skill 覆盖度（不含 ALL — 因为 ALL 算"通用"不专属）
    dedicated_skill_coverage = sum(
        1 for d in BACKEND_DOMAINS
        if any(
            s["primary_domain"] == d
            for s in skills
        )
    )
    d1_pct = dedicated_skill_coverage / len(BACKEND_DOMAINS) * 100

    # D2: rule 触达率（含 secondary）
    rule_coverage = sum(
        1 for d in BACKEND_DOMAINS if any(_domain_in_row(r, d) for r in rules)
    )
    d2_pct = rule_coverage / len(BACKEND_DOMAINS) * 100

    if args.format == "json":
        out = {
            "domains": report,
            "D1_skill_dedicated_coverage_pct": d1_pct,
            "D1_target": 75.0,
            "D2_rule_reach_pct": d2_pct,
            "D2_target": 100.0,
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if d2_pct == 100.0 else 1

    # text format
    print(f"=== Domain 覆盖度报告（v1.0 · 2026-06-21）===\n")
    print(f"{'Domain':<14}  {'Skill数':>8}  {'Rule数':>7}  状态")
    print("─" * 50)
    for domain, r in report.items():
        status = "✅" if r["skill_count"] >= 1 else "❌"
        print(f"{domain:<14}  {r['skill_count']:>8}  {r['rule_count']:>7}  {status}")
    print("─" * 50)
    print(f"\n[D1] skill 专属覆盖率: {dedicated_skill_coverage}/{len(BACKEND_DOMAINS)} "
          f"= {d1_pct:.1f}%  (目标 ≥ 75%)")
    print(f"[D2] rule 触达率:     {rule_coverage}/{len(BACKEND_DOMAINS)} "
          f"= {d2_pct:.1f}%  (目标 100%)")

    return 0 if d2_pct == 100.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
