#!/usr/bin/env python3
"""
check_architecture.py - DDD 分层依赖方向静态检查（vulture 风格）

依据 v2 §2.2 ADR-004 + §6.4：启动时静态扫描所有 import 语句，
违反分层依赖规则直接 fail。

分层规则（v2 §2.2 ADR-004）：
  domains/         → 仅依赖 shared/、标准库、第三方
  applications/    → 可依赖 domains/、shared/、event_bus/
  infrastructure/  → 可依赖 domains/、shared/（实现 Protocol）
  presentation/    → 可依赖 applications/、domains/、shared/、infrastructure/

禁止方向：
  - domains/ 不可 import applications/ / presentation/ / infrastructure/
  - shared/  不可 import domains/ / applications/ / presentation/ / infrastructure/
  - infrastructure/ 不可 import applications/ / presentation/
  - event_bus/ 不可 import domains/ / applications/ / presentation/ / infrastructure/

例外白名单（v2 §严禁事项）：
  - 严禁 `from core.xxx import` / `from web.app import` / `from web.api import`
  - 严禁 `from strategies.` / `from factors.` / `from risk.`（v1 顶层模块）

Usage:
    python scripts/ci/check_architecture.py [--backend-dir backend]

Exit codes:
    0 - 通过
    1 - 发现违规
    2 - 参数/路径错误
"""
from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path
from typing import Iterable


# ===== 分层规则 =====

# 每个目录允许依赖的前缀（自身前缀总是允许）
# 注：config 是配置层，允许所有层依赖（读取配置）
LAYER_ALLOWED_IMPORTS: dict[str, set[str]] = {
    "domains": {"shared", "event_bus", "config"},
    "applications": {"domains", "shared", "event_bus", "config"},
    "infrastructure": {"domains", "shared", "config"},
    "presentation": {"applications", "domains", "shared", "infrastructure", "event_bus", "config"},
    "shared": {"config"},  # shared 仅可依赖 config（配置层）
    "event_bus": {"shared", "config"},  # event_bus 仅可依赖 shared
    "config": set(),  # config 不可依赖任何业务层
}

# 严禁的 v1 顶层模块前缀（v2 §严禁事项）
FORBIDDEN_TOP_LEVEL: dict[str, str] = {
    "core": "v2 已废除 core/ 业务模块，禁止 from core.xxx import",
    "web.app": "v2 禁止 Flask 兼容层 from backend.web.app import",
    "web.api": "v2 禁止 from web.api import",
    "strategies": "v2 业务逻辑落 domains/strategy/，禁止 from strategies.",
    "factors": "v2 业务逻辑落 domains/factor/，禁止 from factors.",
    "risk": "v2 业务逻辑落 domains/risk/，禁止 from risk.（顶层 risk 模块）",
    "alerts": "v2 业务逻辑落 domains/alert/，禁止 from alerts.",
    "detectors": "v2 已废除 detectors/",
    "research": "v2 已废除 research/（回测落 domains/backtest/）",
}


def _classify_layer(file_path: Path, backend_dir: Path) -> str | None:
    """根据文件相对路径判断所属分层"""
    try:
        rel = file_path.relative_to(backend_dir)
    except ValueError:
        return None
    parts = rel.parts
    if not parts:
        return None
    top = parts[0]
    if top in LAYER_ALLOWED_IMPORTS:
        return top
    return None


def _extract_imports(tree: ast.AST) -> Iterable[tuple[str, int, str, int]]:
    """从 AST 提取所有 import 的顶层模块名（含行号和 level）

    Yields: (top_module, lineno, full_module, level)
        - level=0: 绝对导入 (from foo.bar import x)
        - level>0: 相对导入 (from .foo import x) — 不检查 FORBIDDEN_TOP_LEVEL
    """
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                yield top, node.lineno, alias.name, 0
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                top = node.module.split(".")[0]
                yield top, node.lineno, node.module, node.level or 0
            elif node.level and node.level > 0:
                # 纯相对导入 from . import x
                yield "", node.lineno, "", node.level


def _is_internal_module(top: str) -> bool:
    """判断是否为项目内部模块（非标准库/第三方）"""
    return top in LAYER_ALLOWED_IMPORTS or top in FORBIDDEN_TOP_LEVEL


def check_file(file_path: Path, backend_dir: Path, violations: list[str]) -> None:
    """检查单个 Python 文件的 import 合规性"""
    layer = _classify_layer(file_path, backend_dir)
    if layer is None:
        return  # 不在已知分层目录（如 tests/、scripts/）

    try:
        source = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return

    try:
        tree = ast.parse(source, filename=str(file_path))
    except SyntaxError as e:
        violations.append(f"[SYNTAX] {file_path}:{e.lineno} - {e.msg}")
        return

    allowed = LAYER_ALLOWED_IMPORTS[layer]
    rel_file = file_path.relative_to(backend_dir.parent)

    for top, lineno, full_module, level in _extract_imports(tree):
        # 相对导入（level > 0）不检查 FORBIDDEN_TOP_LEVEL 和跨层
        # （相对导入总是在同包内，如 from .strategies.base import 是 domains/strategy/ 内部）
        if level > 0:
            continue

        # 1. 严禁的 v1 顶层模块
        for forbidden, reason in FORBIDDEN_TOP_LEVEL.items():
            if full_module == forbidden or full_module.startswith(forbidden + "."):
                violations.append(
                    f"[FORBIDDEN] {rel_file}:{lineno} - import {full_module} — {reason}"
                )
                break
        else:
            # 2. 内部模块跨层依赖检查
            if _is_internal_module(top) and top != layer and top not in allowed:
                violations.append(
                    f"[LAYER] {rel_file}:{lineno} - {layer}/ 不可 import {top}/ "
                    f"(found: from {full_module})"
                )


def check_backend(backend_dir: Path) -> list[str]:
    """扫描整个 backend/ 目录"""
    violations: list[str] = []
    for py_file in backend_dir.rglob("*.py"):
        # 跳过 __pycache__、tests、scripts
        parts = py_file.parts
        if "__pycache__" in parts:
            continue
        if "tests" in parts or "test" in py_file.name:
            continue
        check_file(py_file, backend_dir, violations)
    return violations


def main() -> int:
    parser = argparse.ArgumentParser(description="DDD 分层依赖方向静态检查")
    parser.add_argument(
        "--backend-dir",
        default="backend",
        help="backend 目录路径（默认: backend）",
    )
    args = parser.parse_args()

    backend_dir = Path(args.backend_dir).resolve()
    if not backend_dir.is_dir():
        print(f"[FATAL] backend 目录不存在: {backend_dir}", file=sys.stderr)
        return 2

    print(f"[INFO] 扫描 {backend_dir} ...")
    violations = check_backend(backend_dir)

    if not violations:
        print("[PASS] 架构依赖方向检查通过，无违规")
        return 0

    print(f"\n[FAIL] 发现 {len(violations)} 处违规：\n", file=sys.stderr)
    for v in violations:
        print(f"  {v}", file=sys.stderr)
    print("\n依据: v2 §2.2 ADR-004 + §6.4 + §严禁事项", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
