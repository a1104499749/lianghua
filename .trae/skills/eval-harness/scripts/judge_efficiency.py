"""judge_efficiency.py — Layer 1 效率预算检查（token / 步数 / 时长）

判定逻辑：对比实际 vs 阈值，超阈值 WARN/FAIL。
特性：纯统计，无 LLM。
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


@dataclass
class JudgeResult:
    judge: str
    skill: str
    sample_id: int
    passed: bool
    score: float
    rationale: str
    actual: dict[str, Any]
    expected: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# 效率阈值（与 SKILL.md 第七节对齐）
THRESHOLDS = {
    "max_tokens": {"pass": 1.0, "warn": 1.5},  # 倍数：实际/期望
    "max_steps": {"pass": 5, "warn": 8},       # 绝对值
    "max_duration_ms": {"pass": 30000, "warn": 60000},
}


def load_actual(skill: str, sample_id: int) -> dict[str, int]:
    """从 trace 加载实际效率数据。"""
    trace_dir = Path(__file__).parent.parent / "traces" / skill
    trace_file = trace_dir / f"sample-{sample_id}.jsonl"
    if not trace_file.exists():
        return {"tokens": 0, "steps": 0, "duration_ms": 0, "skipped": True}
    total_tokens = 0
    steps = 0
    duration = 0
    for line in trace_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "tool_call":
            steps += 1
        if "tokens" in ev:
            total_tokens += int(ev["tokens"])
        if "duration_ms" in ev:
            duration = max(duration, int(ev["duration_ms"]))
    return {"tokens": total_tokens, "steps": steps, "duration_ms": duration, "skipped": False}


def evaluate(
    skill: str,
    sample: dict[str, Any],
) -> JudgeResult:
    """评估单个 sample 的 efficiency。"""
    actual = load_actual(skill, int(sample["id"]))
    if actual.get("skipped"):
        return JudgeResult(
            judge="efficiency",
            skill=skill,
            sample_id=int(sample["id"]),
            passed=True,
            score=0.5,
            rationale="dry-run: 无 trace 数据",
            actual=actual,
            expected={"max_tokens": int(sample.get("max_tokens", 5000))},
        )

    expected_tokens = int(sample.get("max_tokens", 5000))
    expected_steps = THRESHOLDS["max_steps"]["pass"]
    expected_duration = THRESHOLDS["max_duration_ms"]["pass"]

    failures: list[str] = []

    # tokens 倍数
    token_ratio = actual["tokens"] / expected_tokens if expected_tokens else 0
    if token_ratio > THRESHOLDS["max_tokens"]["warn"]:
        failures.append(f"token 超 1.5x: {actual['tokens']}/{expected_tokens} = {token_ratio:.2f}x")
    elif token_ratio > THRESHOLDS["max_tokens"]["pass"]:
        failures.append(f"token 超 1.0x: {actual['tokens']}/{expected_tokens} = {token_ratio:.2f}x")

    # steps 绝对
    if actual["steps"] > THRESHOLDS["max_steps"]["warn"]:
        failures.append(f"步骤超 8: {actual['steps']} 步")
    elif actual["steps"] > THRESHOLDS["max_steps"]["pass"]:
        failures.append(f"步骤超 5: {actual['steps']} 步")

    # duration 绝对
    if actual["duration_ms"] > THRESHOLDS["max_duration_ms"]["warn"]:
        failures.append(f"耗时超 60s: {actual['duration_ms']}ms")
    elif actual["duration_ms"] > THRESHOLDS["max_duration_ms"]["pass"]:
        failures.append(f"耗时超 30s: {actual['duration_ms']}ms")

    passed = not failures
    return JudgeResult(
        judge="efficiency",
        skill=skill,
        sample_id=int(sample["id"]),
        passed=passed,
        score=1.0 if passed else 0.5 if not failures or len(failures) == 1 else 0.0,
        rationale="; ".join(failures) if failures else f"efficiency OK: {actual['steps']} 步 / {actual['tokens']} token",
        actual=actual,
        expected={"max_tokens": expected_tokens, "max_steps": expected_steps, "max_duration_ms": expected_duration},
    )


if __name__ == "__main__":
    skill = sys.argv[1] if len(sys.argv) > 1 else "arch-audit"
    sample = {"id": 0, "max_tokens": 5000}
    result = evaluate(skill, sample)
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    sys.exit(0 if result.passed else 1)
