#!/usr/bin/env python3
"""gitignore-check: .gitignore 完整性扫描。

Usage: python check.py [--root <project_root>] [--json]
Exit:  0 = PASS, 1 = 有 FAIL, 2 = 有 WARN
Stdlib only, zero dependency.

检查 5 类:
  A. 路径正确性(.gitignore 中显式路径 vs 实际目录)
  B. 构建产物覆盖(Vite / dist / node_modules / pycache / OpenAPI spec)
  C. 敏感文件防泄漏(.env / .db / .codebuddy/)
  D. 不应被忽略(requirements.txt / .env.example / postcss.config.js)
  E. 规则冲突检测(*.txt 过于激进)
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


# 必须被忽略的构建产物
BUILD_ARTIFACTS = [
    ("backend/presentation/static/react/", "Vite 构建输出"),
    ("frontend/dist/", "前端 dist"),
    ("frontend/node_modules/", "node_modules"),
    ("backend/__pycache__/", "Python 字节码"),
    ("frontend/openapi-spec.json", "OpenAPI spec"),
    ("scripts/build/", "build 脚本产物"),
]

# 必须被忽略的敏感文件
SENSITIVE = [
    (".env.local", "本地环境变量"),
    ("data/quant_cache.db", "SQLite 主库"),
    (".codebuddy/config.json", "AI 工具配置"),
]

# 不应被忽略的关键文件
MUST_TRACK = [
    ("requirements.txt", "Python 依赖清单"),
    (".env.example", "环境变量模板"),
    ("frontend/postcss.config.js", "PostCSS 配置"),
    ("README.md", "项目说明"),
    (".gitignore", "gitignore 自身"),
]


def git_check_ignore(root: Path, path: str) -> tuple[bool, str]:
    """调用 git check-ignore 检查 path 是否被忽略。返回 (is_ignored, source_rule)。"""
    try:
        result = subprocess.run(
            ["git", "check-ignore", "-v", path],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            # 输出: .gitignore:LINE:COL:PATTERN\tPATH
            parts = result.stdout.strip().split("\t")
            rule = parts[0].split(":", 3)[-1] if parts else ""
            return True, rule
        return False, ""
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return False, "git 不可用"


def check_paths(root: Path) -> tuple[bool, list[dict]]:
    """A. 路径正确性:.gitignore 中显式路径 vs 实际目录。"""
    results = []
    consistent = True
    for path, desc in BUILD_ARTIFACTS:
        full = root / path
        if not full.exists():
            # 路径不存在时检查是否被忽略
            ignored, rule = git_check_ignore(root, path)
            if ignored:
                results.append({
                    "path": path, "desc": desc,
                    "status": "OK_STALE",  # 目录不存在但 gitignore 已有规则
                    "rule": rule,
                })
            else:
                results.append({
                    "path": path, "desc": desc,
                    "status": "MISSING_RULE",
                    "fix": f"在 .gitignore 添加 {path}",
                })
                consistent = False
        else:
            ignored, rule = git_check_ignore(root, path)
            if ignored:
                results.append({
                    "path": path, "desc": desc,
                    "status": "OK", "rule": rule,
                })
            else:
                results.append({
                    "path": path, "desc": desc,
                    "status": "NOT_IGNORED",
                    "fix": f"在 .gitignore 添加 {path}",
                })
                consistent = False
    return consistent, results


def check_sensitive(root: Path) -> tuple[bool, list[dict]]:
    """C. 敏感文件防泄漏。"""
    results = []
    consistent = True
    for path, desc in SENSITIVE:
        ignored, rule = git_check_ignore(root, path)
        results.append({
            "path": path, "desc": desc,
            "status": "OK" if ignored else "LEAK_RISK",
            "rule": rule,
            "fix": f"在 .gitignore 添加 {path}" if not ignored else "",
        })
        if not ignored:
            consistent = False
    return consistent, results


def check_must_track(root: Path) -> tuple[bool, list[dict]]:
    """D. 不应被忽略的关键文件。"""
    results = []
    consistent = True
    for path, desc in MUST_TRACK:
        full = root / path
        if not full.exists():
            results.append({
                "path": path, "desc": desc,
                "status": "SKIP", "reason": "文件不存在",
            })
            continue
        ignored, rule = git_check_ignore(root, path)
        if ignored:
            results.append({
                "path": path, "desc": desc,
                "status": "WRONGLY_IGNORED",
                "rule": rule,
                "fix": f"在 .gitignore 加 !{path} 例外",
            })
            consistent = False
        else:
            results.append({
                "path": path, "desc": desc,
                "status": "OK",
            })
    return consistent, results


def check_txt_rule(root: Path) -> tuple[bool, str]:
    """E. 规则冲突:*.txt 规则是否过于激进(影响 docs/ 子目录)。"""
    gitignore = root / ".gitignore"
    if not gitignore.exists():
        return True, ""
    try:
        txt = gitignore.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return True, ""
    has_txt_rule = bool(re.search(r"^\*\.txt\s*$", txt, re.MULTILINE))
    has_requirement_exception = bool(re.search(r"^!requirements\.txt\s*$", txt, re.MULTILINE))
    if not has_txt_rule:
        return True, ""
    # 测试 docs/ 下 txt 文件是否被忽略
    docs_txt = "docs/some-doc.txt"
    full = root / docs_txt
    if full.exists():
        ignored, _ = git_check_ignore(root, docs_txt)
        if ignored:
            return False, "*.txt 规则过于激进,docs/*.txt 被忽略(应改为 /*.txt)"
    return True, "" if has_requirement_exception else "* 缺少 !requirements.txt 例外"


def main() -> int:
    ap = argparse.ArgumentParser(description="gitignore-check: .gitignore 完整性扫描")
    ap.add_argument("--root", default=".")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    root = Path(args.root).resolve()

    a_ok, a = check_paths(root)
    c_ok, c = check_sensitive(root)
    d_ok, d = check_must_track(root)
    e_ok, e_msg = check_txt_rule(root)

    overall = a_ok and c_ok and d_ok and e_ok
    warn_only = not overall and not (False in (a_ok, c_ok, d_ok, e_ok))

    result = {
        "pass": overall,
        "A_paths": a_ok,
        "C_sensitive": c_ok,
        "D_must_track": d_ok,
        "E_txt_rule": e_ok,
        "details": {
            "A_paths": a,
            "C_sensitive": c,
            "D_must_track": d,
            "E_txt_rule": e_msg,
        },
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        from datetime import date
        print(f"[gitignore-check] {date.today().isoformat()}")
        print("-" * 50)
        for label, ok in [("A. Path accuracy", a_ok), ("C. Sensitive", c_ok),
                          ("D. Must-track", d_ok), ("E. Txt rule", e_ok)]:
            print(f"{label:<22}  {'[OK]' if ok else '[FAIL]'}")
        print("-" * 50)
        if not e_ok and e_msg:
            print(f"[E] {e_msg}")
        print(f"\nSTATUS: {'PASS' if overall else ('WARN' if warn_only else 'FAIL')}")

    if overall:
        return 0
    return 2 if warn_only else 1


if __name__ == "__main__":
    sys.exit(main())
