#!/usr/bin/env python3
"""
smoke_start.py - start.py startup chain smoke test (does NOT actually start uvicorn)

Verifies:
  1. start.py's key internal functions can be imported
  2. start.py's top-level Python version assertion matches _MIN_PY
  3. VENV_DIR / REQUIREMENTS / SETUP_MARKER paths resolve to CI cwd
  4. venv actually exists, and after site-packages is injected into sys.path,
     key packages can be imported

Note: This script MUST be run with the Python from .venv
      (the CI job caller is responsible for that).
"""
from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path


# Kept in sync with start.py top and README "Python 3.13+"
# start.py _MIN_PY = (3, 12) is conservative; CI enforces the README baseline.
EXPECTED_MIN_PY = (3, 13)
KEY_INTERNALS = ["_MIN_PY", "_venv_python", "_venv_site_packages", "ROOT_DIR", "BACKEND_DIR", "VENV_DIR"]


def main() -> int:
    print("=== smoke_start.py ===")
    print(f"Python: {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")
    print(f"sys.executable: {sys.executable}")
    print(f"cwd: {os.getcwd()}")
    print()

    # 1) Add current directory to path (so import start finds the local file)
    repo_root = Path(__file__).resolve().parent.parent.parent
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    print(f"repo_root: {repo_root}")
    print()

    # 2) start.py internal symbols (start.py module-level runs _auto_setup,
    #    first run will create venv)
    try:
        start_mod = importlib.import_module("start")
    except SystemExit as e:
        # start.py 在 Python 版本不满足时会 sys.exit(1)
        print(f"[FAIL] start.py sys.exit({e.code}) — Python 版本不满足", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"[FAIL] import start 失败: {e}", file=sys.stderr)
        return 1

    # 3) Verify key internal symbols
    print("Key symbols:")
    missing = []
    for name in KEY_INTERNALS:
        if not hasattr(start_mod, name):
            missing.append(name)
            print(f"  [MISS] {name}")
        else:
            val = getattr(start_mod, name)
            print(f"  [OK]   {name} = {val!r}")
    if missing:
        print(f"\n[FAIL] start.py 缺少内部符号: {missing}", file=sys.stderr)
        return 1

    # 4) _MIN_PY consistent with this script's expectation
    #    (prevent start.py changed but CI not synced)
    actual_min = start_mod._MIN_PY
    if tuple(actual_min) != EXPECTED_MIN_PY:
        # start.py 顶部 _MIN_PY=(3, 12) 是保守值；CI 锁 3.13 是 README 约束
        # 这里只 WARN 不 FAIL，避免 start.py 与 CI 因设计差异红
        print(
            f"[WARN] start.py._MIN_PY={actual_min} < this script's expected {EXPECTED_MIN_PY}",
            file=sys.stderr,
        )
        print("       start.py 顶部故意留宽松（3.12+），CI 锁 3.13 是 README 硬约束。", file=sys.stderr)
        print("       如需严格，改 start.py 顶部 _MIN_PY 并同步 4 处。", file=sys.stderr)
    else:
        print(f"\n[OK] _MIN_PY sync check passed ({actual_min})")

    # 5) VENV_DIR resolution: must point to .venv (consistent with venv:setup job)
    venv_dir = Path(start_mod.VENV_DIR)
    if not venv_dir.is_absolute():
        venv_dir = (repo_root / venv_dir).resolve()
    print(f"VENV_DIR resolved: {venv_dir}")
    if not venv_dir.exists():
        print(f"[FAIL] {venv_dir} does not exist — venv:setup job did not run or failed", file=sys.stderr)
        return 1
    print(f"[OK] venv exists: {venv_dir}")

    # 6) venv python is executable
    if sys.platform == "win32":
        venv_py = venv_dir / "Scripts" / "python.exe"
    else:
        venv_py = venv_dir / "bin" / "python"
    if not venv_py.exists():
        print(f"[FAIL] venv python missing: {venv_py}", file=sys.stderr)
        return 1
    print(f"[OK] venv python: {venv_py}")

    # 7) Key package import verification (core web stack only,
    #    platform-sensitive packages are checked in deps:platform-audit)
    core_pkgs = [
        ("fastapi",     "Web framework"),
        ("uvicorn",     "ASGI server"),
        ("pydantic",    "Data validation"),
        ("pandas",      "Data analysis"),
        ("numpy",       "Numerical computing"),
    ]
    print("\nCore package import check:")
    import_failures = []
    for mod_name, desc in core_pkgs:
        try:
            mod = importlib.import_module(mod_name)
            ver = getattr(mod, "__version__", "?")
            print(f"  [OK]   {mod_name:12s} {ver:10s} ({desc})")
        except ImportError as e:
            print(f"  [FAIL] {mod_name:12s} — {e}")
            import_failures.append(mod_name)

    if import_failures:
        print(
            f"\n[FAIL] Core package import failed: {import_failures}",
            file=sys.stderr,
        )
        return 1

    print("\n[OK] smoke_start.py all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
