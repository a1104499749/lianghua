#!/usr/bin/env python3
"""openapi-sync check_drift: 对比后端 OpenAPI schema 与 orval generated 产物。

Usage: python check_drift.py [--root <project_root>] [--openapi <path>] [--json]
Exit:  0 = 无 BLOCK, 1 = 有 BLOCK
Stdlib only.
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
RESET = "\033[0m"


def check(root: Path, openapi_path: Path) -> dict:
    """返回 {A: {...}, B: [...], C: [...], D: [...]}"""
    openapi: dict = {}
    if openapi_path.exists():
        try:
            openapi = json.loads(openapi_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            return {"error": f"openapi.json 解析失败: {e}"}

    gen_dir = root / "frontend" / "src" / "infrastructure" / "api" / "generated"
    # 兼容 V2 早期 layout: backend/web/frontend/src/infrastructure/api/generated
    if not gen_dir.exists():
        alt = root / "backend" / "web" / "frontend" / "src" / "infrastructure" / "api" / "generated"
        if alt.exists():
            gen_dir = alt
    gen_files = list(gen_dir.rglob("*.ts")) if gen_dir.exists() else []

    # A. schema 一致性
    # v2.8 修复：兼容多种 orval 输出命名（schema.ts / *.schemas.ts / lianghuaQuantAPI.ts）
    schema_candidates = [
        gen_dir / "schema.ts",
        gen_dir / "schemas.ts",
    ]
    has_schema = any(p.exists() for p in schema_candidates)
    # orval 7.x 默认输出 *.schemas.ts (复数) + *.ts
    has_schemas_suffix = any(p.name.endswith(".schemas.ts") for p in gen_files)
    has_main_api = any(p.name in {"lianghuaQuantAPI.ts", "api.ts", "index.ts"} for p in gen_files)
    a_pass = (has_schema or has_schemas_suffix) and (len(gen_files) > 0) and (has_schemas_suffix or has_main_api)
    a_detail = "schema + api.ts 存在" if a_pass else "generated/ 缺失或空"

    # B. 后端有 endpoint，generated 没生成
    missing_hooks: list[str] = []
    if openapi.get("paths"):
        paths = openapi["paths"]
        for path, methods in paths.items():
            for method in ("get", "post", "put", "delete", "patch"):
                if method in methods:
                    op_id = methods[method].get("operationId") or f"{method}_{path}"
                    op_id_clean = re.sub(r"[^A-Za-z0-9_]", "", op_id)
                    expected_hook = f"use{op_id_clean[:1].upper()}{op_id_clean[1:]}"
                    found = any(expected_hook.lower() in f.name.lower() for f in gen_files)
                    if not found:
                        missing_hooks.append(f"{method.upper()} {path} → {expected_hook}")

    # C. generated 有 hook，前端没引用
    unused_hooks: list[str] = []
    if gen_files:
        fe_root = root / "frontend" / "src" / "domains"
        fe_text = ""
        if fe_root.exists():
            for p in fe_root.rglob("*.ts*"):
                try:
                    fe_text += p.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    pass
        for gf in gen_files:
            txt = gf.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r"export\s+(?:const|function)\s+(use\w+)", txt):
                hook = m.group(1)
                if hook not in fe_text:
                    unused_hooks.append(f"{hook} ({gf.relative_to(root)})")

    # D. 前端 fetch/axios 调了不存在的 endpoint
    bad_calls: list[str] = []
    if openapi.get("paths"):
        fe_root = root / "frontend" / "src" / "domains"
        if fe_root.exists():
            valid_paths = set(openapi["paths"].keys())
            for p in fe_root.rglob("*.ts*"):
                if "generated" in str(p):
                    continue
                try:
                    txt = p.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                for m in re.finditer(r"[\"\'](/api/v\d+/[^\"\']+)[\"\']", txt):
                    called = m.group(1)
                    called_clean = called.split("?")[0].split("{")[0]
                    if not any(called_clean.startswith(vp.split("{")[0]) for vp in valid_paths):
                        bad_calls.append(f"{p.relative_to(root)}: {called}")

    return {
        "A": {"pass": a_pass, "detail": a_detail},
        "B": missing_hooks,
        "C": unused_hooks[:20],
        "D": bad_calls[:20],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--openapi", default="backend/openapi.json")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    openapi_path = root / args.openapi
    result = check(root, openapi_path)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        from datetime import datetime
        print(f"[openapi-sync] {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        print("━" * 40)

        a = result.get("A", {})
        mark_a = f"{GREEN}[OK]{RESET}" if a.get("pass") else f"{RED}[FAIL]{RESET}"
        print(f"{mark_a} A. schema ↔ generated 一致       ({a.get('detail', 'N/A')})")

        missing = result.get("B", [])
        if missing:
            print(f"{RED}[FAIL]{RESET} B. 后端 {len(missing)} endpoint 未生成 hooks")
            for h in missing[:10]:
                print(f"       缺失: {h}")
        else:
            print(f"{GREEN}[OK]{RESET} B. 所有 endpoint 都有对应 hook")

        unused = result.get("C", [])
        if unused:
            print(f"{YELLOW}[WARN]{RESET} C. {len(unused)} hooks 未被引用（保留）")
            for h in unused[:5]:
                print(f"       - {h}")
        else:
            print(f"{GREEN}[OK]{RESET} C. 所有 hook 都被引用")

        bad = result.get("D", [])
        if bad:
            print(f"{RED}[FAIL]{RESET} D. 前端调了 {len(bad)} 不存在 endpoint")
            for b in bad[:5]:
                print(f"       - {b}")
        else:
            print(f"{GREEN}[OK]{RESET} D. 前端无对不存在 endpoint 的调用")

        print("━" * 40)
        block = (not a.get("pass")) or len(missing) > 0 or len(bad) > 0
        warn = len(unused) > 0
        print(f"BLOCK: {int(block)}  WARN: {int(warn)}")

    block = (not result.get("A", {}).get("pass")) or len(result.get("B", [])) > 0 or len(result.get("D", [])) > 0
    return 1 if block else 0


if __name__ == "__main__":
    sys.exit(main())
