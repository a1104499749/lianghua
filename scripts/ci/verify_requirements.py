#!/usr/bin/env python3
"""
verify_requirements.py - requirements.txt integrity pre-check

Does NOT parse version constraints (that's pip's job).
Only does "before pip install can run" fast-fail checks:
  1. File exists and non-empty
  2. No duplicate lines
  3. No empty package names (e.g. bare '-' or missing space after comment)
  4. Reasonable line count (20~200, too many = likely mis-paste)
  5. Known "pitfall" packages hint (non-blocking, just WARNING)

Usage:
    python scripts/ci/verify_requirements.py --file requirements.txt

Exit codes:
    0 - pass
    1 - fatal issue
    2 - file cannot be read
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path


# These packages are prone to issues on cross-platform / network-restricted envs; WARNING only
KNOWN_PITFALLS = {
    "futu-api": "Futu SDK officially only publishes Windows wheels; pip install will fail on Linux/macOS",
    "TA-Lib":  "Requires system-level C library (apt: libta-lib-dev / brew: ta-lib); pure pip install will fail",
    "pandas-ta": "0.3.14b is beta; cp313 wheels may be incomplete",
    "vectorbt":  "Heavy dependency tree; requirements.txt doesn't pin version may introduce breaking upgrades",
    "quantstats": "Depends on matplotlib/yfinance; installation is slow",
}


def main() -> int:
    parser = argparse.ArgumentParser(description="requirements.txt integrity pre-check")
    parser.add_argument("--file", required=True, help="Path to requirements.txt")
    args = parser.parse_args()

    path = Path(args.file)
    if not path.is_file():
        print(f"[FAIL] File does not exist: {path}", file=sys.stderr)
        return 2

    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        print(f"[FAIL] Cannot read: {e}", file=sys.stderr)
        return 2

    lines = text.splitlines()
    print(f"File: {path}")
    print(f"Total lines: {len(lines)}")

    # Extract package names (strip comments / extras / version spec / env markers)
    pkg_names: list[str] = []
    errors: list[str] = []

    for lineno, raw in enumerate(lines, start=1):
        line = raw.strip()
        # Skip empty lines, pure comment lines
        if not line or line.startswith("#"):
            continue
        # Strip inline comments
        if "#" in line:
            line = line.split("#", 1)[0].strip()
        # Skip -r / -e etc. (these are legal pip options, not errors)
        if line.startswith("-"):
            continue
        # Extract package name (until first [ > = < ! ; @ ~ + . space)
        name = line
        for sep in ("[", ">", "<", "=", "!", ";", "@", "~", " ", "+"):
            if sep in name:
                name = name.split(sep, 1)[0]
        name = name.strip().lower()
        # Validate package name (lowercase letters/digits/._-)
        if not name or not all(c.isalnum() or c in "._-" for c in name):
            errors.append(
                f"  L{lineno}: Unparseable package name: {raw!r}"
            )
            continue
        pkg_names.append(name)

    # 1) Duplicate check
    counter = Counter(pkg_names)
    duplicates = {k: v for k, v in counter.items() if v > 1}
    if duplicates:
        for name, count in sorted(duplicates.items()):
            errors.append(f"  Duplicate package: {name} appears {count} times")

    # 2) Reasonable line count
    if len(pkg_names) == 0:
        errors.append("  No package declarations found")
    elif len(pkg_names) > 200:
        errors.append(f"  Too many packages ({len(pkg_names)}), possible mis-paste")

    # 3) Pitfall package hints
    warnings: list[str] = []
    for pkg in pkg_names:
        if pkg in KNOWN_PITFALLS:
            warnings.append(f"  [WARN] {pkg}: {KNOWN_PITFALLS[pkg]}")

    # Output (ASCII only, no emoji, Windows GBK safe)
    print(f"Valid packages: {len(pkg_names)}")
    if pkg_names:
        print("\nPackage list:")
        for name in pkg_names:
            marker = "  *" if name in KNOWN_PITFALLS else "   "
            print(f"  {marker} {name}")

    if errors:
        print("\n[FAIL] Fatal issues:", file=sys.stderr)
        for e in errors:
            print(e, file=sys.stderr)
        return 1

    if warnings:
        print("\n[WARN] Known pitfall packages (non-blocking, just hints):")
        for w in warnings:
            print(w)

    print("\n[OK] requirements.txt basic check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
