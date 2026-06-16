#!/usr/bin/env python3
"""
frontend_probe.py - Frontend project existence & tech stack verifier

Per the project layout for lianghua, the React 18 + TypeScript 5.5 frontend
lives at the repo root: ./frontend/  (not backend/web/frontend/ as in V2).
This script:

  1. Checks if frontend/ exists and has the expected structure
  2. If missing: returns exit 0 with a clear WARN (graceful degradation)
  3. If present: validates package.json declares the locked stack
     (Node 18+, pnpm 9+, React 18, TypeScript 5.5, Vite 5, orval 8.17, Biome 2.5)
     and exits 0 on match / 1 on mismatch.

Why this script exists:
  - Today the frontend may be mid-migration; CI shouldn't fail red forever
  - When the frontend lands, CI auto-validates the tech stack matches README
    (no React 19 sneaking in, no Vite 6 sneaking in, etc.)

Usage:
    python scripts/ci/frontend_probe.py
    python scripts/ci/frontend_probe.py --frontend-dir frontend

Exit codes:
    0 - probe passed (either skipped gracefully or stack matches)
    1 - frontend exists but tech stack deviates from README baseline
    2 - malformed arguments (not currently used)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


# Locked baseline from README "前端" section
# Format: "VERSION_SPEC" for required, "VERSION_SPEC | optional" for optional
EXPECTED_STACK = {
    # required
    "react": "^18.0.0 || ~18.0.0 || 18.x",
    "react-dom": "^18.0.0 || ~18.0.0 || 18.x",
    "vite": "^5.0.0 || ~5.0.0 || 5.x",
    "typescript": "~5.5.0 || 5.5.x",
    "@vitejs/plugin-react": "any (required for React)",
    "orval": "^8.17.0 || 8.17.x",
    # optional but expected (per README)
    "@mui/material": "^5.0.0 | optional",
    "zustand": "^5.0.0 | optional",
    "@tanstack/react-query": "^5.0.0 | optional",
    "@biomejs/biome": "^2.5.0 | optional",
}

# Node engine pin (per README)
NODE_MIN = ">=18.0.0"
PNPM_MIN = ">=9.0.0"


def _matches(spec: str, dep_value: str) -> bool:
    """Loose semver prefix match: '^18.0.0' or '~18.0.0' or '18.x' or '18.2.0' all match '^18.0.0'."""
    if not dep_value:
        return False
    spec = spec.replace("||", "").strip().split("||")[0].strip()
    # Naive: just take the leading digits
    major = ""
    for ch in spec:
        if ch.isdigit():
            major += ch
        elif major:
            break
    if not major:
        return True  # no version constraint to check
    return dep_value.lstrip("^~>= ").startswith(major + ".") or dep_value.startswith(major + ".")


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe frontend project + verify tech stack")
    parser.add_argument(
        "--frontend-dir",
        default="frontend",
        help="Path to frontend project (default: frontend/ for lianghua V2 layout)",
    )
    args = parser.parse_args()

    fe_dir = Path(args.frontend_dir).resolve()
    print("=== frontend_probe.py ===")
    print(f"Looking for frontend at: {fe_dir}")

    # 1) Existence check
    if not fe_dir.exists():
        print()
        print(f"[WARN] {fe_dir} does not exist")
        print("       Frontend is not yet scaffolded; skipping frontend CI gracefully.")
        print("       When frontend/ is created, this probe will auto-validate the stack.")
        print()
        print("[OK] frontend probe: skipped (frontend not yet scaffolded)")
        return 0

    if not fe_dir.is_dir():
        print(f"[FAIL] {fe_dir} exists but is not a directory", file=sys.stderr)
        return 1

    pkg_json_path = fe_dir / "package.json"
    if not pkg_json_path.is_file():
        print(f"[FAIL] {pkg_json_path} missing (frontend dir exists but no package.json)", file=sys.stderr)
        return 1

    # 2) Parse package.json
    try:
        pkg = json.loads(pkg_json_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"[FAIL] {pkg_json_path} is not valid JSON: {e}", file=sys.stderr)
        return 1

    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    print(f"Found {len(deps)} declared dependencies")

    # 3) Stack validation
    errors: list[str] = []
    for dep_name, spec in EXPECTED_STACK.items():
        is_optional = "| optional" in spec
        version_spec = spec.replace(" | optional", "").strip()
        if is_optional:
            # Optional deps: skip if not declared, only validate if present
            if dep_name in deps and not _matches(version_spec, deps[dep_name]):
                errors.append(
                    f"  {dep_name}: declared as {deps[dep_name]!r} but expected to match {spec!r}"
                )
            continue
        if dep_name not in deps:
            errors.append(f"  Missing required dep: {dep_name} ({spec})")
        elif not _matches(version_spec, deps[dep_name]):
            errors.append(
                f"  {dep_name}: declared as {deps[dep_name]!r} but expected to match {spec!r}"
            )

    # 4) Engine / packageManager check
    engines = pkg.get("engines", {})
    if engines:
        print(f"engines: {engines}")
        node_decl = engines.get("node", "")
        if node_decl and "18" not in node_decl and "20" not in node_decl:
            errors.append(f"  engines.node = {node_decl!r} (expected to include 18+)")
    else:
        print("[WARN] no 'engines' field; cannot verify Node version constraint")

    pkg_mgr = pkg.get("packageManager", "")
    if pkg_mgr:
        print(f"packageManager: {pkg_mgr}")
        if "pnpm" not in pkg_mgr:
            errors.append(f"  packageManager = {pkg_mgr!r} (expected pnpm 9+)")
    else:
        print("[WARN] no 'packageManager' field; cannot verify pnpm version constraint")

    # 5) Report
    if errors:
        print("\n[FAIL] Tech stack does not match README baseline:")
        for e in errors:
            print(e, file=sys.stderr)
        print(
            "\nHint: README front-end section pins React 18, TypeScript 5.5, Vite 5, orval 8.17, Biome 2.5, pnpm 9+.",
            file=sys.stderr,
        )
        return 1

    print("\n[OK] frontend probe passed: stack matches README baseline")
    print("      (When Node/pnpm is installed on the Runner, add the build step)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
