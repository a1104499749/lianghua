#!/usr/bin/env python3
"""
check_python_version.py - Verify current Python meets start.py's hard constraint

start.py top:
    _MIN_PY = (3, 12)
    if sys.version_info < _MIN_PY:
        sys.exit(1)

CI must use the same version, otherwise it will conflict with start.py's
runtime assertion.

Usage:
    python scripts/ci/check_python_version.py --min 3.13

Exit codes:
    0 - pass
    1 - below minimum
    2 - parse error
"""
from __future__ import annotations

import argparse
import sys


def parse_min_version(spec: str) -> tuple[int, int]:
    """Parse '3.13' -> (3, 13)"""
    parts = spec.strip().split(".")
    if len(parts) != 2:
        raise ValueError(f"--min format should be X.Y, got '{spec}'")
    try:
        return int(parts[0]), int(parts[1])
    except ValueError as e:
        raise ValueError(f"--min must be integers, got '{spec}': {e}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify Python version meets project minimum (synced with start.py)"
    )
    parser.add_argument(
        "--min",
        required=True,
        help="Minimum Python version, format X.Y (e.g. 3.13)",
    )
    args = parser.parse_args()

    try:
        min_ver = parse_min_version(args.min)
    except ValueError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 2

    current = (sys.version_info.major, sys.version_info.minor)
    print(f"Current Python: {current[0]}.{current[1]}.{sys.version_info.micro}")
    print(f"Project minimum: {min_ver[0]}.{min_ver[1]}+")

    if current < min_ver:
        print(
            f"\n[FAIL] Python {current[0]}.{current[1]} < {min_ver[0]}.{min_ver[1]}\n"
            f"       start.py will sys.exit(1) at import, CI will always fail.\n"
            f"       Please upgrade Python or install the required version on Runner.",
            file=sys.stderr,
        )
        return 1

    print(f"[OK] Python {current[0]}.{current[1]} meets the requirement")
    return 0


if __name__ == "__main__":
    sys.exit(main())
