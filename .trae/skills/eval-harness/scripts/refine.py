"""refine.py — Trace-Judge-Refine 闭环（MLflow 模式）

把失败的 trace + rationale 喂回 agent 改 SKILL.md。

用法：
    python refine.py <skill>            # 跑 run.py → 收集失败 → 生成 refine prompt
    python refine.py <skill> --auto     # 自动调用 agent 迭代（需配环境）
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

# 强制 UTF-8 输出
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass

THIS_DIR = Path(__file__).parent
EVAL_DIR = THIS_DIR.parent
EVOLUTION_DIR = EVAL_DIR / "evolution"
REFINE_LOG = EVOLUTION_DIR / "refine_log.jsonl"

sys.path.insert(0, str(THIS_DIR))
from run import run_skill  # noqa: E402


def append_log(entry: dict) -> None:
    """append-only 写入 refine_log.jsonl（不删除历史）。"""
    EVOLUTION_DIR.mkdir(parents=True, exist_ok=True)
    if not REFINE_LOG.exists():
        REFINE_LOG.write_text("", encoding="utf-8")
    with REFINE_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def build_refine_prompt(skill: str, report: dict) -> str:
    """构造喂回 agent 的 prompt（Trace + Rationale + 修复建议）。"""
    failures = []
    for r in report.get("results", []):
        if not r["passed"]:
            failures.append(
                f"- sample#{r['sample_id']} [{r['judge']}]: {r['rationale']}"
            )

    if not failures:
        return f"== {skill} 全部 judge 通过，无需 refine =="

    tz = timezone(timedelta(hours=8))
    now = datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S")

    prompt = f"""# Refine Prompt · {skill}（{now}）

## 失败的 Judge（Trace + Rationale）
{chr(10).join(failures)}

## 修复方向（按 OpenAI 1.1.5 3 类根因诊断）
1. **Prompt 模糊**：skill 触发了但步骤走偏 → 优化 SKILL.md 指令部分
2. **Schema 误导**：调错工具 / 参数错 → 检查 tool schema 定义
3. **上下文溢出**：后半段退化 → 拆分 skill / 精简上下文

## 操作要求
1. 读取 `.trae/skills/{skill}/SKILL.md`
2. 根据失败根因修改
3. 重新跑 `python .trae/skills/eval-harness/scripts/run.py {skill}` 验证
4. 全 PASS 后 bump 版本号：
   ```bash
   python .trae/skills/eval-harness/scripts/evolution.py bump {skill} --reason "refine: <fix description>"
   ```

## 安全边界
- 5 次连续 refine 仍 FAIL → escalate human
- 关键 skill（arch-audit / ci-trigger）需人工 review
"""
    return prompt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="refine", description="Trace-Judge-Refine 闭环")
    parser.add_argument("skill", help="skill 名")
    parser.add_argument("--auto", action="store_true", help="自动调用 agent（未实现，dry-run）")
    parser.add_argument("--max-iterations", type=int, default=5, help="最大迭代次数（防失控）")
    args = parser.parse_args(argv)

    print(f"[*] 跑 eval-harness 检查 {args.skill} ...")
    report = run_skill(args.skill)

    if report.get("overall_pass"):
        print(f"[OK] {args.skill} 全部 judge 通过，无需 refine")
        return 0

    prompt = build_refine_prompt(args.skill, report)
    print(f"\n{prompt}\n")

    # 写入 refine log
    append_log({
        "ts": datetime.now(timezone(timedelta(hours=8))).isoformat(),
        "skill": args.skill,
        "passed": False,
        "failure_count": sum(1 for r in report.get("results", []) if not r["passed"]),
        "prompt_path": "stdout",
    })

    if args.auto:
        print("[WARN] --auto 模式未实现（需配 agent API），已生成 prompt 到 stdout")
        return 0

    print("[*] 复制上面 prompt 喂回 agent；refine 后重新跑 run.py 验证")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
