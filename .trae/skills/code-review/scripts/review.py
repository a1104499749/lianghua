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
    """B. 跨领域调用合规性。

    v2.8 增强：扫描域下所有 .py 文件（不仅 services.py），覆盖 research.py 等
    可能含跨域 import 的辅助模块。详见 docs/trae规则/reports/fix-report-2026-06-22.md。
    """
    violations: list[str] = []
    domains_dir = root / "backend" / "domains"
    if not domains_dir.exists():
        return {"category": "B", "status": "SKIP", "reason": "domains 不存在", "violations": []}

    # v2.8: 扫描域下所有 .py 模块（不仅是 services.py）
    EXCLUDE_PATTERNS = {"__pycache__", ".venv", "node_modules"}
    cross_domain_pattern = re.compile(r"from\s+domains\.(\w+)")

    def _strip_docstrings_and_comments(lines: list[str]) -> list[tuple[int, str]]:
        """v2.8: 去除 docstring 和注释行，返回 (行号, 真实代码行) 列表。
        docstring/注释里的 from domains.X 是示例，不算违规。
        """
        result = []
        in_docstring = False
        docstring_delim = None
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            # 进入 docstring
            if not in_docstring and (stripped.startswith('"""') or stripped.startswith("'''")):
                delim = stripped[:3]
                # 单行 docstring
                if stripped.count(delim) >= 2:
                    continue  # 单行 docstring 整行跳过
                in_docstring = True
                docstring_delim = delim
                continue
            # 退出 docstring
            if in_docstring:
                if docstring_delim in line:
                    in_docstring = False
                    docstring_delim = None
                continue
            # 跳过纯注释行
            if stripped.startswith("#"):
                continue
            result.append((i, line))
        return result

    for f in domains_dir.rglob("*.py"):
        if any(part in f.parts for part in EXCLUDE_PATTERNS):
            continue
        own_domain = f.parent.name
        # 顶层 __init__.py 用文件名归属
        if f.name == "__init__.py":
            # 跳过 __init__.py 的 re-export 场景（如 domains.market_data 重导出 MarketRules）
            # v2.8: 仍扫，但 violations 中标 [RE-EXPORT] 让 reviewer 判断
            own_domain = own_domain  # 保持自身域
        try:
            content = f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue

        # v2.8: 去除 docstring + 注释行，只扫真实代码
        code_lines = _strip_docstrings_and_comments(content.splitlines())
        for i, line in code_lines:
            m = cross_domain_pattern.search(line)
            if m and m.group(1) != own_domain:
                tag = ""
                if f.name == "__init__.py" and "import" in line and "MarketRules" in line:
                    tag = " [RE-EXPORT BACKWARD-COMPAT]"
                violations.append(f"{f}:{i}: {m.group(1)} → {own_domain} 跨域 import{tag}")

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
    # v2.8: 排除 .venv / __pycache__ / node_modules / tests stubs / 自动生成文件
    EXCLUDE_DIRS = {".venv", "__pycache__", "node_modules", ".git", "dist", "build"}
    EXCLUDE_PATH_FRAGMENTS = ("/generated/", "\\generated\\", "openapi-spec.json")
    for sub in ["backend", "frontend/src"]:
        d = root / sub
        if not d.exists():
            continue
        for f in d.rglob("*"):
            if any(part in EXCLUDE_DIRS for part in f.parts):
                continue
            f_str = str(f)
            if any(frag in f_str for frag in EXCLUDE_PATH_FRAGMENTS):
                continue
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
        "note": f"超大文件（>1000 行）: {len(big_files)}（已排除 .venv/__pycache__/node_modules/orval generated）",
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
            status_mark = {"PASS": "[OK]", "FAIL": "[FAIL]", "WARN": "[WARN]", "SKIP": "[SKIP]"}.get(r["status"], "?")
            print(f"{status_mark} {r['category']:<30} {r['status']}")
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
