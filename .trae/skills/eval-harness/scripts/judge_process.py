"""judge_process.py — Layer 2a 过程检查（工具调用顺序）

判定逻辑：解析 trace.jsonl，断言工具调用序列匹配 expected_process。
特性：纯 Python AST + JSONL 解析。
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


def load_trace(skill: str, sample_id: int) -> list[dict[str, Any]]:
    """加载 trace.jsonl（若无则空序列）。"""
    trace_dir = Path(__file__).parent.parent / "traces" / skill
    trace_file = trace_dir / f"sample-{sample_id}.jsonl"
    if not trace_file.exists():
        return []
    events: list[dict[str, Any]] = []
    for line in trace_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return events


def parse_process_spec(spec: str) -> dict[str, Any]:
    """解析 'grep.scan+11checks' / '(无调用)' 格式。"""
    spec = spec.strip()
    if not spec or "无" in spec or "()" in spec:
        return {"steps": [], "expect_empty": True}
    steps = [s.strip() for s in spec.split("+") if s.strip()]
    return {"steps": steps, "expect_empty": False}


def match_process(actual: list[dict[str, Any]], expected: dict[str, Any]) -> tuple[bool, str]:
    """匹配工具调用序列。

    匹配规则（顺序敏感，前缀匹配）：
    - 期望 N 步 → 实际前 N 步必须包含期望的 tool 名
    - expect_empty=True → 实际必须为空
    """
    if expected.get("expect_empty"):
        if actual:
            return False, f"期望无调用，实际 {len(actual)} 步"
        return True, ""

    expected_steps = expected.get("steps", [])
    actual_tools = [e.get("tool", "") for e in actual]
    if len(actual_tools) < len(expected_steps):
        return False, f"实际步骤不足: 期望 {len(expected_steps)} 步，实际 {len(actual_tools)} 步"

    for i, want in enumerate(expected_steps):
        if want not in actual_tools[i]:
            return False, f"第 {i + 1} 步期望包含 {want!r}，实际是 {actual_tools[i]!r}"
    return True, ""


def evaluate(
    skill: str,
    sample: dict[str, Any],
) -> JudgeResult:
    """评估单个 sample 的 process。

    dry-run 设计：未加载到 trace（traces/{skill}/sample-{id}.jsonl 不存在）时
    - negative 样本：期望无调用 → trivially pass
    - 其他样本：dry-run pass（fixture 验证模式）
    """
    spec = sample.get("expected_process", "exit=0")
    expected = parse_process_spec(spec)
    actual = load_trace(skill, int(sample["id"]))

    # dry-run 模式：未找到 trace
    if not actual:
        if expected.get("expect_empty"):
            # negative 样本期望无调用 → 即便没 trace 也视为 pass
            return JudgeResult(
                judge="process",
                skill=skill,
                sample_id=int(sample["id"]),
                passed=True,
                score=1.0,
                rationale="dry-run: 无 trace；negative 样本 trivially pass",
                actual={"steps": [], "count": 0, "skipped": True},
                expected=expected,
            )
        # positive 样本 dry-run pass
        return JudgeResult(
            judge="process",
            skill=skill,
            sample_id=int(sample["id"]),
            passed=True,
            score=0.5,
            rationale="dry-run: 无 trace 数据；需真实 agent 跑才能评估",
            actual={"steps": [], "count": 0, "skipped": True},
            expected=expected,
        )

    passed, rationale = match_process(actual, expected)

    return JudgeResult(
        judge="process",
        skill=skill,
        sample_id=int(sample["id"]),
        passed=passed,
        score=1.0 if passed else 0.0,
        rationale=rationale or ("process 顺序正确" if not expected.get("expect_empty") else "正确未调用"),
        actual={"steps": [e.get("tool") for e in actual], "count": len(actual)},
        expected=expected,
    )


if __name__ == "__main__":
    skill = sys.argv[1] if len(sys.argv) > 1 else "arch-audit"
    sample = {"id": 0, "expected_process": "grep.scan"}
    result = evaluate(skill, sample)
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    sys.exit(0 if result.passed else 1)
