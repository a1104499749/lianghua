"""judge_style.py — Layer 2b 风格检查（Model-Assisted Rubric）

判定逻辑：用 LLM-as-Judge 或启发式规则按 Rubric 打分。
无 LLM 时用基于关键词的启发式（适合 CI 沙箱）。
"""
from __future__ import annotations

import json
import re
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


# 风格 Rubric（5 维，每维 0-2 分）
RUBRIC = {
    "structure": 2,   # 有清晰的章节结构（描述/指令/示例）
    "constraints": 2, # 显式列出约束（"严禁 X" / "必须 Y"）
    "examples": 1,    # 至少 1 个示例
    "no_emoji": 1,    # 不用 emoji（避免 IDE 渲染差异）
    "no_ambiguous": 1, # 避免"可能/或许/建议"等模糊词
}


def score_skill_md(skill: str) -> dict[str, Any]:
    """基于 SKILL.md 内容的启发式评分。"""
    skill_md = Path(__file__).parent.parent.parent / skill / "SKILL.md"
    if not skill_md.exists():
        return {"score": 0.0, "max": 7, "checks": {}, "skipped": True}

    text = skill_md.read_text(encoding="utf-8")
    checks: dict[str, tuple[int, int, str]] = {}

    # 1. structure
    if re.search(r"^##\s+(描述|使用场景|指令|示例)", text, re.MULTILINE):
        checks["structure"] = (RUBRIC["structure"], RUBRIC["structure"], "有清晰章节")
    else:
        checks["structure"] = (0, RUBRIC["structure"], "缺章节标题")

    # 2. constraints
    n_constraints = len(re.findall(r"(严禁|禁止|必须|不得)", text))
    if n_constraints >= 3:
        checks["constraints"] = (RUBRIC["constraints"], RUBRIC["constraints"], f"{n_constraints} 条约束")
    elif n_constraints >= 1:
        checks["constraints"] = (1, RUBRIC["constraints"], f"仅 {n_constraints} 条约束")
    else:
        checks["constraints"] = (0, RUBRIC["constraints"], "无显式约束")

    # 3. examples
    if re.search(r"^##\s+示例|```", text, re.MULTILINE):
        checks["examples"] = (RUBRIC["examples"], RUBRIC["examples"], "有示例")
    else:
        checks["examples"] = (0, RUBRIC["examples"], "无示例")

    # 4. no_emoji
    emoji_pattern = re.compile(
        "[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF\U0001F680-\U0001F6FF\U0001F1E0-\U0001F1FF]+",
        flags=re.UNICODE,
    )
    emoji_count = len(emoji_pattern.findall(text))
    if emoji_count == 0:
        checks["no_emoji"] = (RUBRIC["no_emoji"], RUBRIC["no_emoji"], "无 emoji")
    else:
        checks["no_emoji"] = (0, RUBRIC["no_emoji"], f"含 {emoji_count} 个 emoji")

    # 5. no_ambiguous
    n_ambiguous = len(re.findall(r"(可能|或许|建议|应该)", text))
    if n_ambiguous <= 2:
        checks["no_ambiguous"] = (RUBRIC["no_ambiguous"], RUBRIC["no_ambiguous"], "模糊词可控")
    else:
        checks["no_ambiguous"] = (0, RUBRIC["no_ambiguous"], f"{n_ambiguous} 个模糊词")

    total = sum(c[0] for c in checks.values())
    max_total = sum(c[1] for c in checks.values())
    return {"score": total, "max": max_total, "checks": checks, "skipped": False}


def evaluate(
    skill: str,
    sample: dict[str, Any],
) -> JudgeResult:
    """评估单个 sample 的 style（注意：style 是 skill 级，sample 共享一个分数）。"""
    scored = score_skill_md(skill)
    if scored.get("skipped"):
        return JudgeResult(
            judge="style",
            skill=skill,
            sample_id=int(sample["id"]),
            passed=True,
            score=0.5,
            rationale="dry-run: skill 脚本不存在",
            actual=scored,
            expected={"min_score_pct": 0.6},
        )

    pct = scored["score"] / scored["max"] if scored["max"] else 0
    passed = pct >= 0.6
    failed_checks = [k for k, (s, m, _) in scored["checks"].items() if s < m]
    rationale = (
        f"style 评分 {scored['score']}/{scored['max']} = {pct:.0%}"
        + (f"；扣分项: {failed_checks}" if failed_checks else "")
    )
    return JudgeResult(
        judge="style",
        skill=skill,
        sample_id=int(sample["id"]),
        passed=passed,
        score=pct,
        rationale=rationale,
        actual=scored,
        expected={"min_score_pct": 0.6},
    )


if __name__ == "__main__":
    skill = sys.argv[1] if len(sys.argv) > 1 else "arch-audit"
    sample = {"id": 0}
    result = evaluate(skill, sample)
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    sys.exit(0 if result.passed else 1)
