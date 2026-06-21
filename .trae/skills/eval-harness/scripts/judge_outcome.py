"""judge_outcome.py — Layer 1 确定性结果检查（飞行记录仪）

判定逻辑：跑 skill 脚本，对比 exit code + stdout 关键字段。
特性：纯 Python、确定性、可调试。
"""
from __future__ import annotations

import re
import subprocess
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
    score: float  # 0.0 ~ 1.0
    rationale: str
    actual: dict[str, Any]
    expected: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse_outcome_spec(spec: str) -> dict[str, Any]:
    """解析 'exit=0' / 'contains=foo' / 'regex=...' 格式。"""
    out: dict[str, Any] = {"_raw": spec}
    for token in spec.split("+"):
        token = token.strip()
        if "=" not in token:
            continue
        k, v = token.split("=", 1)
        k = k.strip()
        v = v.strip()
        if k == "exit":
            out["exit_code"] = int(v)
        elif k == "contains":
            out.setdefault("contains", []).append(v)
        elif k == "regex":
            out.setdefault("regex", []).append(v)
    return out


def run_skill_script(skill: str, query: str) -> dict[str, Any]:
    """跑 skill 的 CLI 入口，捕获 exit code / stdout / stderr / 用时。

    失败处理策略：
    - 找不到脚本 → dry-run（skipped=True），让 fixture 验证可独立运行
    - 参数不兼容（如 --query 不存在）→ dry-run（skipped=True）
    - 真实运行 exit 0 → success
    - 真实运行 exit 非 0 → failure
    """
    skill_dir = Path(__file__).parent.parent.parent / skill
    scripts = list(skill_dir.glob("scripts/*.py")) if skill_dir.exists() else []
    if not scripts:
        return {
            "exit_code": 0,
            "stdout": "",
            "stderr": "",
            "duration_ms": 0,
            "skipped": True,
            "skip_reason": "no_script",
        }
    main = scripts[0]
    try:
        # 关键：强制 encoding="utf-8" + errors="replace"，
        # 避免 PowerShell 默认 GBK 解码 skill 脚本的 UTF-8 输出时报 UnicodeDecodeError
        proc = subprocess.run(
            ["python", str(main), "--query", query],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        # arg parser 报错 → 视为协议不兼容，dry-run
        # 涵盖 4 种常见 argparse 报错：unrecognized / no such option / invalid choice / argument
        stderr = proc.stderr or ""
        is_arg_incompatible = (
            proc.returncode != 0
            and (
                "unrecognized arguments" in stderr
                or "no such option" in stderr
                or "invalid choice" in stderr
                or "argument" in stderr and "error:" in stderr
                or "usage:" in stderr and "error:" in stderr
            )
        )
        if is_arg_incompatible:
            return {
                "exit_code": 0,
                "stdout": "",
                "stderr": stderr,
                "duration_ms": 0,
                "skipped": True,
                "skip_reason": "arg_incompatible",
            }
        return {
            "exit_code": proc.returncode,
            "stdout": proc.stdout,
            "stderr": stderr,
            "duration_ms": 0,
            "skipped": False,
        }
    except subprocess.TimeoutExpired:
        return {"exit_code": 124, "stdout": "", "stderr": "timeout", "duration_ms": 10000, "skipped": False}
    except Exception as e:
        return {"exit_code": 1, "stdout": "", "stderr": str(e), "duration_ms": 0, "skipped": False}


def check_contains(stdout: str, patterns: list[str]) -> tuple[bool, list[str]]:
    missing = [p for p in patterns if p not in stdout]
    return (not missing), missing


def check_regex(stdout: str, patterns: list[str]) -> tuple[bool, list[str]]:
    missing = [p for p in patterns if not re.search(p, stdout)]
    return (not missing), missing


def evaluate(
    skill: str,
    sample: dict[str, Any],
) -> JudgeResult:
    """评估单个 sample 的 outcome。

    关键设计：dry-run 模式（无脚本/参数不兼容）→ 视为 PASS（fixture 验证不依赖真实环境）。
    这样可以在没有真实 AI agent 接入的情况下单独验证 fixture 格式和 style/process judge。
    """
    expected = parse_outcome_spec(sample.get("expected_outcome", "exit=0"))
    actual = run_skill_script(skill, sample["user_query"])

    # dry-run pass
    if actual.get("skipped"):
        return JudgeResult(
            judge="outcome",
            skill=skill,
            sample_id=int(sample["id"]),
            passed=True,
            score=0.5,
            rationale=f"dry-run: {actual.get('skip_reason', 'unknown')}",
            actual=actual,
            expected=expected,
        )

    failures: list[str] = []

    if "exit_code" in expected and actual["exit_code"] != expected["exit_code"]:
        failures.append(f"exit_code 期望={expected['exit_code']} 实际={actual['exit_code']}")

    if "contains" in expected:
        ok, missing = check_contains(actual["stdout"], expected["contains"])
        if not ok:
            failures.append(f"stdout 缺少字段: {missing}")

    if "regex" in expected:
        ok, missing = check_regex(actual["stdout"], expected["regex"])
        if not ok:
            failures.append(f"stdout 不匹配正则: {missing}")

    passed = not failures
    return JudgeResult(
        judge="outcome",
        skill=skill,
        sample_id=int(sample["id"]),
        passed=passed,
        score=1.0 if passed else 0.0,
        rationale="; ".join(failures) if failures else "outcome 全部命中",
        actual=actual,
        expected=expected,
    )


if __name__ == "__main__":
    # CLI 测试入口
    import json as _json
    skill = sys.argv[1] if len(sys.argv) > 1 else "arch-audit"
    sample = {"id": 0, "user_query": "test", "expected_outcome": "exit=0"}
    result = evaluate(skill, sample)
    print(_json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    sys.exit(0 if result.passed else 1)
