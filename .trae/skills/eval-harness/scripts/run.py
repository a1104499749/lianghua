"""run.py — eval-harness 主入口（跑测试集 + 聚合 4 类 judge 结果）

用法：
    python run.py <skill_name>          # 跑单个 skill
    python run.py <skill_name> --quick  # 只跑 outcome（快速路径）
    python run.py --all                 # 跑所有 skill
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

# 强制 UTF-8 输出（PowerShell 默认 GBK 会让 ✅ ❌ 等 emoji 报错）
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass

THIS_DIR = Path(__file__).parent
EVAL_DIR = THIS_DIR.parent
FIXTURES_DIR = EVAL_DIR / "fixtures"
REPORTS_DIR = EVAL_DIR / "reports"

# 4 个 judge 模块（按 OpenAI 1.1.4 顺序：先 Layer 1 确定性，再 Layer 2 语义）
sys.path.insert(0, str(THIS_DIR))
from judge_outcome import evaluate as judge_outcome  # noqa: E402
from judge_process import evaluate as judge_process  # noqa: E402
from judge_style import evaluate as judge_style  # noqa: E402
from judge_efficiency import evaluate as judge_efficiency  # noqa: E402


JUDGES = {
    "outcome": judge_outcome,
    "process": judge_process,
    "style": judge_style,
    "efficiency": judge_efficiency,
}


def load_fixtures(skill: str) -> list[dict[str, Any]]:
    """加载指定 skill 的 fixtures CSV。"""
    fixture_file = FIXTURES_DIR / f"{skill}.csv"
    if not fixture_file.exists():
        return []
    with fixture_file.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def list_all_skills() -> list[str]:
    """列出所有有 fixtures 的 skill。"""
    return sorted(p.stem for p in FIXTURES_DIR.glob("*.csv") if p.stem != "_template")


def run_skill(skill: str, quick: bool = False) -> dict[str, Any]:
    """跑单个 skill 的全套 judge。"""
    samples = load_fixtures(skill)
    if not samples:
        return {"skill": skill, "error": f"无 fixtures: {FIXTURES_DIR / f'{skill}.csv'}"}

    selected_judges = {"outcome": JUDGES["outcome"]} if quick else JUDGES

    results: list[dict[str, Any]] = []
    for sample in samples:
        for judge_name, judge_fn in selected_judges.items():
            r = judge_fn(skill, sample)
            results.append(r.to_dict())

    # 聚合
    n_samples = len(samples)
    by_judge: dict[str, dict[str, Any]] = {}
    for jn in selected_judges:
        judge_results = [r for r in results if r["judge"] == jn]
        n_pass = sum(1 for r in judge_results if r["passed"])
        by_judge[jn] = {
            "total": len(judge_results),
            "passed": n_pass,
            "failed": len(judge_results) - n_pass,
            "pass_rate": n_pass / len(judge_results) if judge_results else 0,
        }

    # 触发 KPI（OpenAI 1.1.3 4 类样本）
    trigger_results: dict[str, dict[str, Any]] = {}
    for sample in samples:
        st = sample["sample_type"]
        if st not in trigger_results:
            trigger_results[st] = {"total": 0, "correct": 0}
        trigger_results[st]["total"] += 1
        # 简化：实际触发 = outcome judge 通过
        outcome_for_sample = next(
            (r for r in results if r["judge"] == "outcome" and r["sample_id"] == int(sample["id"])),
            None,
        )
        actual_triggered = outcome_for_sample["passed"] if outcome_for_sample else False
        expected_triggered = sample["expected_trigger"].lower() == "true"
        if actual_triggered == expected_triggered:
            trigger_results[st]["correct"] += 1

    false_triggers = sum(
        1
        for s in samples
        if s["sample_type"] == "negative"
        and next((r for r in results if r["judge"] == "outcome" and r["sample_id"] == int(s["id"])), {}).get("passed")
    )
    missed_triggers = sum(
        1
        for s in samples
        if s["sample_type"] in {"explicit", "implicit", "context"}
        and s["expected_trigger"].lower() == "true"
        and not next((r for r in results if r["judge"] == "outcome" and r["sample_id"] == int(s["id"])), {}).get("passed")
    )

    overall_pass = all(by_judge[j]["pass_rate"] >= 0.8 for j in selected_judges)
    return {
        "skill": skill,
        "samples": n_samples,
        "judges": by_judge,
        "triggers": trigger_results,
        "false_trigger_count": false_triggers,
        "missed_trigger_count": missed_triggers,
        "overall_pass": overall_pass,
        "results": results,
    }


def write_report(report: dict[str, Any]) -> Path:
    """写 JSON 报告到 reports/。"""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    tz = timezone(timedelta(hours=8))
    ts = datetime.now(tz).strftime("%Y%m%d-%H%M%S")
    out = REPORTS_DIR / f"{report['skill']}-{ts}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def print_report(report: dict[str, Any]) -> None:
    """人类可读报告。"""
    if "error" in report:
        print(f"[ERROR] {report['error']}")
        return

    print(f"\n== eval-harness: {report['skill']} ==")
    print(f"  samples: {report['samples']}")
    print(f"  overall: {'✅ PASS' if report['overall_pass'] else '❌ FAIL'}")
    print(f"\n  [judges]")
    for jn, st in report["judges"].items():
        rate_pct = st["pass_rate"] * 100
        flag = "✅" if st["pass_rate"] >= 0.8 else "⚠️" if st["pass_rate"] >= 0.6 else "❌"
        print(f"    {flag} {jn:<12} {st['passed']}/{st['total']} = {rate_pct:.0f}%")
    print(f"\n  [triggers]")
    for st, st_data in report["triggers"].items():
        pct = st_data["correct"] / st_data["total"] * 100 if st_data["total"] else 0
        print(f"    {st:<10} {st_data['correct']}/{st_data['total']} = {pct:.0f}%")
    print(f"  [KPI] false_trigger={report['false_trigger_count']} | missed_trigger={report['missed_trigger_count']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="eval-harness", description="跑 skill 测试集（4 类 judge）")
    parser.add_argument("skill", nargs="?", help="skill 名（arch-audit / conversation-diary / ...）")
    parser.add_argument("--all", action="store_true", help="跑所有有 fixtures 的 skill")
    parser.add_argument("--quick", action="store_true", help="只跑 outcome judge（快速路径）")
    args = parser.parse_args(argv)

    if not args.skill and not args.all:
        parser.print_help()
        return 2

    skills = list_all_skills() if args.all else [args.skill]
    if args.all:
        skills = list_all_skills()

    overall_pass = True
    for skill in skills:
        if not args.all and not (FIXTURES_DIR / f"{skill}.csv").exists():
            print(f"[ERROR] 无 fixtures: {skill}")
            return 1
        report = run_skill(skill, quick=args.quick)
        print_report(report)
        write_report(report)
        if not report.get("overall_pass"):
            overall_pass = False

    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
