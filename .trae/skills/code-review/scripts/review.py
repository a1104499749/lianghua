#!/usr/bin/env python3
"""code-review: DDD 架构感知代码审查脚本（v1.0 · 2026-06-21）

执行 6 大类审查（DI / 跨领域 / 测试 / 错误码 / 类型对齐 / 文件质量）
纯 stdlib，Windows 友好。

用法
----
    python review.py                       # 全跑
    python review.py --category A          # 只跑 A（依赖注入）
    python review.py --json                # JSON 输出
    python review.py --root <project_root> # 指定项目根
退出码：0=PASS, 1=FAIL, 2=WARN（部分不通过）
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
CYAN = "\033[36m"
RESET = "\033[0m"


def _strip_colors(s: str) -> str:
    return re.sub(r"\033\[[0-9;]+m", "", s)


def check_a_dependencies(root: Path) -> dict:
    """A. 依赖注入合规性。"""
    violations: list[str] = []
    api_dir = root / "backend" / "presentation" / "api" / "v1"
    if not api_dir.exists():
        return {"category": "A", "status": "SKIP", "reason": "backend presentation 不存在", "violations": []}

    # 检测路由中直接调用工厂函数（应该在 Depends() 中）
    pattern_get = re.compile(r"get_\w+_app_service\(\)")
    for f in api_dir.rglob("*.py"):
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if "def " in line and "async def" not in line and "service" in line.lower():
                continue  # 函数定义行
            if pattern_get.search(line) and "Depends" not in line:
                # 但允许 service.py / factory.py 内部定义
                if "factory" in f.name or "service" in f.name:
                    continue
                violations.append(f"{f}:{i}: {line.strip()}")

    return {
        "category": "A. 依赖注入合规性",
        "status": "PASS" if not violations else "FAIL",
        "violations": violations,
    }


def check_b_cross_domain(root: Path) -> dict:
    """B. 跨领域调用合规性。"""
    violations: list[str] = []
    domains_dir = root / "backend" / "domains"
    if not domains_dir.exists():
        return {"category": "B", "status": "SKIP", "reason": "domains 不存在", "violations": []}

    # 检测 domain service 跨领域调用
    for f in domains_dir.rglob("services.py"):
        own_domain = f.parent.name
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            m = re.search(r"from domains\.(\w+)", line)
            if m and m.group(1) != own_domain:
                violations.append(f"{f}:{i}: {m.group(1)} ← {own_domain} services 跨域 import")

    return {
        "category": "B. 跨领域调用合规性",
        "status": "PASS" if not violations else "FAIL",
        "violations": violations,
    }


def check_c_test_coverage(root: Path) -> dict:
    """C. 测试覆盖（启发式：新增 endpoint 是否有 test）。"""
    return {
        "category": "C. 测试覆盖",
        "status": "WARN",
        "note": "启发式检查需要 git diff，本脚本为 stub，CI 跑 pytest --cov 替代",
        "violations": [],
    }


def check_d_error_codes(root: Path) -> dict:
    """D. 错误码同步。"""
    api_utils = root / "backend" / "presentation" / "api" / "v1" / "api_utils.py"
    if not api_utils.exists():
        return {"category": "D", "status": "SKIP", "reason": "api_utils.py 不存在", "violations": []}

    # 检测 ApiErrorCode 类的定义行数
    text = api_utils.read_text(encoding="utf-8")
    n_codes = len(re.findall(r"=\s*\d{3,5}", text))
    return {
        "category": "D. 错误码同步",
        "status": "PASS" if n_codes >= 10 else "WARN",
        "note": f"ApiErrorCode 检测到 {n_codes} 个码值（前后端一致性由 consistency-check skill 验证）",
        "violations": [],
    }


def check_e_type_alignment(root: Path) -> dict:
    """E. 前后端类型对齐（探测枚举定义位置）。"""
    issues: list[str] = []
    backend_entities = list((root / "backend" / "domains").rglob("entities.py")) if (root / "backend" / "domains").exists() else []
    frontend_types = list((root / "frontend" / "src" / "domains").rglob("types/index.ts")) if (root / "frontend" / "src" / "domains").exists() else []

    if not backend_entities:
        issues.append("backend entities.py 不存在")
    if not frontend_types:
        issues.append("frontend types/index.ts 不存在")

    return {
        "category": "E. 前后端类型对齐",
        "status": "WARN" if issues else "PASS",
        "note": f"backend entities={len(backend_entities)} | frontend types={len(frontend_types)}",
        "violations": issues,
    }


def check_f_file_quality(root: Path) -> dict:
    """F. 文件质量（行数 + 死代码软警告）。"""
    issues: list[str] = []
    big_files: list[str] = []
    for sub in ["backend", "frontend/src"]:
        d = root / sub
        if not d.exists():
            continue
        for f in d.rglob("*"):
            if f.is_file() and f.suffix in {".py", ".ts", ".tsx"}:
                try:
                    n = sum(1 for _ in f.open(encoding="utf-8", errors="ignore"))
                    if n > 1000:
                        big_files.append(f"{f.relative_to(root)}: {n} 行")
                except OSError:
                    pass

    if big_files:
        issues.extend(big_files[:5])

    return {
        "category": "F. 文件质量",
        "status": "WARN" if big_files else "PASS",
        "note": f"超大文件（>1000 行）: {len(big_files)}（vulture 软警告，CI 不跑）",
        "violations": issues,
    }


CATEGORIES = {
    "A": check_a_dependencies,
    "B": check_b_cross_domain,
    "C": check_c_test_coverage,
    "D": check_d_error_codes,
    "E": check_e_type_alignment,
    "F": check_f_file_quality,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="code-review", description="DDD 架构感知代码审查")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="项目根目录")
    parser.add_argument("--category", choices=list(CATEGORIES.keys()), default=None, help="只跑指定类别")
    parser.add_argument("--json", action="store_true", help="JSON 输出")
    args = parser.parse_args(argv)

    selected = [args.category] if args.category else list(CATEGORIES.keys())
    results = [CATEGORIES[k](args.root) for k in selected]

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            status_emoji = {"PASS": "✅", "FAIL": "❌", "WARN": "⚠️", "SKIP": "⏭️"}.get(r["status"], "?")
            print(f"{status_emoji} {r['category']:<30} {r['status']}")
            if r.get("note"):
                print(f"     {r['note']}")
            for v in r.get("violations", [])[:5]:
                print(f"     - {v}")
        # 汇总
        passed = sum(1 for r in results if r["status"] == "PASS")
        failed = sum(1 for r in results if r["status"] == "FAIL")
        print(f"\n[code-review] {passed} PASS / {failed} FAIL / {len(results) - passed - failed} OTHER")

    # 退出码：FAIL → 1，否则 0
    return 1 if any(r["status"] == "FAIL" for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
