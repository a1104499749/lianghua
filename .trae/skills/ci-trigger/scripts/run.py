#!/usr/bin/env python3
"""ci-trigger: 本地一键复跑 GitLab CI 5 job + 3 个本地增强步骤。

Usage: python run.py [--root <project_root>] [--skip <step_id,step_id>] [--json]
Exit:  0 = 全过, 1 = 有失败
Stdlib only. Windows 友好（纯 ASCII 输出）。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
CYAN = "\033[36m"
RESET = "\033[0m"

STEPS = [
    # (id, name, cmd, optional, category)
    ("1", "lint:startup",         "python scripts/ci/check_python_version.py --min 3.13", False, "ci"),
    ("2", "deps:platform-audit",  "python scripts/ci/verify_requirements.py --file requirements.txt", False, "ci"),
    ("3", "smoke:startup",        "python scripts/ci/smoke_start.py",                    True,  "ci"),
    ("4", "frontend:probe",       "python scripts/ci/frontend_probe.py",                True,  "ci"),
    ("5", "arch:audit",           "python .trae/skills/arch-audit/scripts/scan.py",     True,  "ci"),
    ("6", "vitest",               "cd frontend && pnpm exec vitest run",                 True,  "local"),
    ("7", "tsc",                  "cd frontend && pnpm exec tsc --noEmit",               True,  "local"),
    ("8", "vite build",           "cd frontend && pnpm exec vite build",                 True,  "local"),
]


def run_step(step_id: str, name: str, cmd: str, root: Path) -> tuple[str, str]:
    """执行一个 step，返回 (status, message)。status ∈ {ok, fail, skip}。"""
    full_cmd = f"cd /d \"{root}\" && {cmd}" if sys.platform == "win32" else f"cd '{root}' && {cmd}"

    # 前置检测
    if "frontend" in cmd and not (root / "frontend").exists():
        return "skip", "frontend/ 缺失"
    if "backend" in cmd and not (root / "backend").exists():
        return "skip", "backend/ 缺失"
    parts = cmd.split()
    binary = parts[0] if parts else ""
    if binary == "python" and len(parts) > 1:
        target = parts[1]
        if target.endswith(".py") and not (root / target).exists():
            return "skip", f"脚本缺失: {target}"

    try:
        result = subprocess.run(
            full_cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=300,
            encoding="utf-8",
            errors="ignore",
        )
        if result.returncode == 0:
            return "ok", "OK"
        return "fail", (result.stderr or result.stdout).strip()[:200]
    except subprocess.TimeoutExpired:
        return "fail", "timeout (300s)"
    except Exception as e:
        return "fail", f"exec error: {e}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--skip", default="", help="逗号分隔的 step id 列表")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    skip_ids = set(s.strip() for s in args.skip.split(",") if s.strip())

    results: list[dict] = []
    abort = False
    abort_step = None

    for step_id, name, cmd, optional, cat in STEPS:
        if abort:
            results.append({"id": step_id, "name": name, "status": "skip", "msg": "前置失败跳过"})
            continue
        if step_id in skip_ids:
            results.append({"id": step_id, "name": name, "status": "skip", "msg": "用户跳过"})
            continue

        status, msg = run_step(step_id, name, cmd, root)
        results.append({"id": step_id, "name": name, "status": status, "msg": msg})

        if status == "fail" and not optional:
            abort = True
            abort_step = name
        elif status == "fail" and name == "arch:audit":
            abort = True
            abort_step = name

    if args.json:
        print(json.dumps({"results": results, "abort": abort, "abort_step": abort_step}, ensure_ascii=False, indent=2))
    else:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M")
        print(f"[ci-trigger] {ts}")
        print("━" * 40)
        for r in results:
            mark_map = {
                "ok": f"{GREEN}✅{RESET}",
                "skip": f"{CYAN}⏭️{RESET}",
                "fail": f"{RED}❌{RESET}",
            }
            mark = mark_map.get(r["status"], "?")
            print(f"[{r['id']}/8] {r['name']:<24} {mark}  {r['msg']}")
        print("━" * 40)
        if abort:
            print(f"{RED}ABORT at step {abort_step}{RESET}")
        else:
            print(f"{GREEN}ALL PASS{RESET}")

    return 1 if abort else 0


if __name__ == "__main__":
    sys.exit(main())
