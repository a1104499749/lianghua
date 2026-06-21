"""RFC-0001 静态验收脚本（v2 — 改进版）

改进点（v1 -> v2）：
- 排除 .venv 目录
- 排除注释行（# 开头）和 docstring
- 用更精确的 regex 避免假阳性
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path


# 顶层需要排除的目录（含 .venv 等非项目代码）
EXCLUDE_DIRS = ("__pycache__", ".git", ".venv", "node_modules", "dist", "build")


def is_comment_or_docstring(line: str, in_docstring: bool) -> tuple[bool, bool]:
    """判断是否是注释/docstring 行，返回 (是否注释/docstring, 是否进入/退出 docstring)"""
    stripped = line.strip()
    if in_docstring:
        # 已在 docstring 中
        if '"""' in stripped or "'''" in stripped:
            return True, False
        return True, True
    if stripped.startswith("#"):
        return True, False
    if stripped.startswith('"""') or stripped.startswith("'''"):
        # 进入 docstring
        if stripped.count('"""') >= 2 or stripped.count("'''") >= 2:
            # 单行 docstring
            return True, False
        return True, True
    return False, False


def scan_code_lines(root: str, pattern: str) -> list:
    """递归扫描 root 下所有 .py 文件，返回匹配 pattern 的代码行（排除注释/docstring）"""
    matches = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full).replace("\\", "/")
            try:
                with open(full, encoding="utf-8") as f:
                    in_docstring = False
                    for i, line in enumerate(f, 1):
                        is_comment, in_docstring = is_comment_or_docstring(line, in_docstring)
                        if is_comment:
                            continue
                        if re.search(pattern, line):
                            matches.append((rel, i, line.rstrip()))
            except (UnicodeDecodeError, OSError):
                pass
    return matches


def main() -> int:
    results: list[tuple[str, bool, str]] = []

    # AC-1: 旧 'from presentation import ws' / 'import presentation.ws' 代码行已消失
    m = scan_code_lines("backend", r"from\s+presentation\s+import\s+ws\b|^\s*import\s+presentation\.ws\b")
    results.append((
        "AC-1: 旧 'import presentation.ws' 代码行已消失（注释/docstring 除外）",
        len(m) == 0,
        "✓ no code match" if not m else f"✗ {m[0]}",
    ))

    # AC-2: async_service.py 顶部无 presentation
    content = Path("backend/applications/factor/async_service.py").read_text(encoding="utf-8")
    top = "\n".join(content.splitlines()[:50])
    has_pres = "presentation" in top
    results.append((
        "AC-2: async_service.py 顶部无 presentation 引用",
        not has_pres,
        "✓" if not has_pres else f"✗ 仍含 presentation: {[l for l in top.splitlines() if 'presentation' in l]}",
    ))

    # AC-3: presentation/ws.py 已删除
    results.append((
        "AC-3: presentation/ws.py 已删除",
        not Path("backend/presentation/ws.py").exists(),
        "✓" if not Path("backend/presentation/ws.py").exists() else "✗ 仍存在",
    ))

    # AC-4/5/6: 目录与文件存在
    results.append((
        "AC-4: infrastructure/realtime/ 存在",
        Path("backend/infrastructure/realtime").is_dir(), "✓",
    ))
    results.append((
        "AC-5: applications/realtime/ 存在",
        Path("backend/applications/realtime").is_dir(), "✓",
    ))
    results.append((
        "AC-6: presentation/api/ws_router.py 存在",
        Path("backend/presentation/api/ws_router.py").is_file(), "✓",
    ))

    # AC-7: protocols.py 含 6 个 Protocol
    proto_content = Path("backend/infrastructure/realtime/protocols.py").read_text(encoding="utf-8")
    expected = ["ProgressBroadcaster", "AnomalyBroadcaster", "BacktestResultBroadcaster",
                "AlertBroadcaster", "SignalAlertBroadcaster", "EventDetectedBroadcaster"]
    missing = [n for n in expected if f"class {n}" not in proto_content]
    results.append((
        "AC-7: protocols.py 含 6 个 Protocol",
        not missing,
        "✓" if not missing else f"✗ 缺失: {missing}",
    ))

    # AC-18: 旧 'ws_broadcast.broadcast' 代码行已消失
    m = scan_code_lines("backend", r"ws_broadcast\.broadcast")
    results.append((
        "AC-18: 旧 ws_broadcast.broadcast 代码行已消失",
        len(m) == 0,
        "✓ no code match" if not m else f"✗ {m[0]}",
    ))

    # AC-19: applications 层代码无 from presentation import
    m = scan_code_lines("backend/applications", r"from\s+presentation\s+import\b")
    results.append((
        "AC-19: applications/ 代码无 from presentation import",
        len(m) == 0,
        "✓ no code match" if not m else f"✗ {m[0]}",
    ))

    # AC-20: domains 层代码无 from presentation import
    m = scan_code_lines("backend/domains", r"from\s+presentation\s+import\b")
    results.append((
        "AC-20: domains/ 代码无 from presentation import",
        len(m) == 0,
        "✓ no code match" if not m else f"✗ {m[0]}",
    ))

    # AC-21: tests/ 代码无 presentation.ws 引用
    m = scan_code_lines("backend/tests", r"presentation\.ws")
    results.append((
        "AC-21: tests/ 代码无 presentation.ws 引用",
        len(m) == 0,
        "✓ no code match" if not m else f"✗ {m[0]}",
    ))

    # AC-22: 依赖方向
    m = scan_code_lines("backend/infrastructure", r"from\s+presentation\s+import|from\s+applications\s+import")
    results.append((
        "AC-22a: infrastructure/ 代码不依赖 presentation/applications",
        len(m) == 0,
        "✓" if not m else f"✗ {m[0]}",
    ))
    m = scan_code_lines("backend/applications", r"from\s+presentation\s+import")
    results.append((
        "AC-22b: applications/ 代码不依赖 presentation",
        len(m) == 0,
        "✓" if not m else f"✗ {m[0]}",
    ))
    m = scan_code_lines("backend/domains", r"from\s+presentation\s+import")
    results.append((
        "AC-22c: domains/ 代码不依赖 presentation",
        len(m) == 0,
        "✓" if not m else f"✗ {m[0] if m else ''}",
    ))

    # AC-25: 项目代码无 compat/shim/转发层（排除 .venv）
    compat_files = []
    for path in Path("backend").rglob("*.py"):
        if any(ex in path.parts for ex in EXCLUDE_DIRS):
            continue
        if "compat" in path.stem.lower() or "shim" in path.stem.lower():
            compat_files.append(path)
    # 例外：market_data/kline_compat.py 是历史项目遗留的非 WS compat，需手动检查
    # 暂时保留它（不在本 RFC 范围内）
    compat_files = [p for p in compat_files if "kline_compat" not in str(p)]
    results.append((
        "AC-25: 项目代码无 compat/shim/转发层（kline_compat 排除，.venv 排除）",
        len(compat_files) == 0,
        "✓" if not compat_files else f"✗ 存在: {compat_files}",
    ))

    # ========== 打印结果 ==========
    print("=" * 70)
    print("RFC-0001 静态验收 v2（改进版：排除 .venv + 排除注释/docstring）")
    print("=" * 70)
    all_pass = True
    for name, passed, detail in results:
        status = "[PASS]" if passed else "[FAIL]"
        print(f"{status}  {name}")
        if not passed:
            all_pass = False
            print(f"         {detail}")
    print("=" * 70)
    print("OVERALL:", "[ALL PASS]" if all_pass else "[SOME FAILED]")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
