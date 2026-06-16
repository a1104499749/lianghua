#!/usr/bin/env python3
"""
frontend_probe.py - Frontend project existence & tech stack verifier

Per the project layout for lianghua, the React 18 + TypeScript 5.5 frontend
lives at the repo root: ./frontend/  (not backend/web/frontend/ as in V2).
This script:

  1. Checks if frontend/ exists and has the expected structure
  2. If missing: returns exit 0 with a clear WARN (graceful degradation)
  3. If present: validates package.json declares the locked stack
     (Node 18+, pnpm 9+, React 18, TypeScript 5.5, Vite 6, orval 7.10, Biome 2.5)
     and exits 0 on match / 1 on mismatch.
  4. V3 (Quant Terminal Pro 视觉栈): validates the optional Tailwind CSS +
     shadcn/ui (Radix UI primitives) layer; a missing tailwind is informational
     only (legacy MUI 5 仍可共存) — see docs/ui/06_UI设计方案_Quant_Terminal_Pro.md
     和 docs/API架构升级/前端DDD架构与各领域设计-v1.md.
  5. **Vite 6 + orval 7.10 基线** (2026-06-16 升级): 唯一与 esbuild 0.25.x 对齐
     的稳定组合，禁止 override。详见 docs/技术栈升级-2026-06-16.md
  6. **BrowserRouter basename="/react/" 指纹检查**: 防止漏加 basename 导致 404

Why this script exists:
  - Today the frontend may be mid-migration; CI shouldn't fail red forever
  - When the frontend lands, CI auto-validates the tech stack matches README
    (no React 19 sneaking in, no Vite 5/8 sneaking in, no orval 8 sneaking in, etc.)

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


# Locked baseline from README "前端" section + docs/技术栈升级-2026-06-16.md
# Format: "VERSION_SPEC" for required, "VERSION_SPEC | optional" for optional
EXPECTED_STACK = {
    # required
    "react": "^18.0.0 || ~18.0.0 || 18.x",
    "react-dom": "^18.0.0 || ~18.0.0 || 18.x",
    "vite": "^6.0.0 || ~6.0.0 || 6.x",   # 2026-06-16 升级：5.x 与 orval 不兼容
    "typescript": "~5.5.0 || 5.5.x",
    "@vitejs/plugin-react": "any (required for React)",
    "orval": "~7.10.0 || 7.10.x",         # 2026-06-16 降级：8.x esbuild 0.28 与 Vite 6 不兼容
    # V3 SmartWorkspace 必填（无向后兼容，V2 MUI 5 已废除）
    "zustand": "^5.0.0",                   # 客户端状态（必填，V3 不再 optional）
    "@tanstack/react-query": "^5.0.0",     # 服务端状态（必填）
    # V3 SmartWorkspace 视觉栈（必填，V2 MUI 5 已废除）
    "tailwindcss": "^3.4.0",               # V3 视觉栈基础
    "@radix-ui/react-slot": "^1.0.0",      # V3 shadcn/ui 基础
    "lucide-react": "^0.460.0",            # V3 图标（替代 MUI Icons）
    "class-variance-authority": "^0.7.0",  # V3 shadcn/ui 必备
    "clsx": "^2.0.0",                      # V3 shadcn/ui 必备
    "tailwind-merge": "^2.0.0",            # V3 shadcn/ui 必备
    "framer-motion": "^11.0.0",            # V3 动效
    # V3 SmartWorkspace 新增必填（K 线 + 面板分栏）
    "lightweight-charts": "^5.0.0",        # K 线 Canvas 渲染核心（v5 API）
    "react-resizable-panels": "^4.11.2",   # 三栏布局 + K 线左右分栏（v4 API）
    # V3 可选工具
    "@monaco-editor/react": "^4.0.0 | optional (V3 策略编辑器)",
    "comlink": "^4.0.0 | optional (V3 QuantumBackground WebWorker)",
    "nuqs": "^2.0.0 | optional (V3 URL 状态)",
    "react-hook-form": "^7.0.0 | optional (V3 表单)",
    "zod": "^3.0.0 | optional (V3 schema 校验)",
    # V3 工具链
    "@biomejs/biome": "^2.5.0",
}

# V2 已废除的依赖（V3 SmartWorkspace 不再使用，发现即 WARNING）
DEPRECATED_V2_DEPS = {
    "@mui/material": "V3 已废除 MUI 5，改用 shadcn/ui + Tailwind",
    "@mui/icons-material": "V3 已废除 MUI Icons，改用 lucide-react",
    "@emotion/react": "V3 已废除 Emotion，改用 Tailwind CSS",
    "@emotion/styled": "V3 已废除 Emotion，改用 Tailwind CSS",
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

    # 4.5) V3 SmartWorkspace 视觉栈指纹检查（无向后兼容）
    #     tailwind.config.ts / postcss.config.js / src/shared/styles/theme.css
    #     + featureContentRegistry / smartContextRegistry 是 V3 落地的最低要求。
    v3_markers = [
        fe_dir / "tailwind.config.ts",
        fe_dir / "postcss.config.js",
        fe_dir / "src" / "shared" / "styles" / "theme.css",
        fe_dir / "src" / "shared" / "config" / "featureContentRegistry.ts",
        fe_dir / "src" / "shared" / "config" / "smartContextRegistry.ts",
        fe_dir / "src" / "app" / "AppLayout.tsx",
    ]
    has_v3 = all(p.exists() for p in v3_markers)
    if has_v3:
        print("[OK] V3 SmartWorkspace 视觉栈指纹识别成功")
        print("      (tailwind + postcss + theme.css + registries + AppLayout)")
    else:
        missing = [p.name for p in v3_markers if not p.exists()]
        errors.append(
            f"  V3 SmartWorkspace 视觉栈指纹缺失：{', '.join(missing)}；"
            "详见 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md"
        )

    # 4.5.1) V2 已废除依赖检查（V3 SmartWorkspace 无向后兼容）
    for v2_dep, reason in DEPRECATED_V2_DEPS.items():
        if v2_dep in deps:
            errors.append(f"  发现 V2 已废除依赖 {v2_dep}：{reason}")

    # 4.5.2) V3 react-resizable-panels v4 API 指纹检查
    #     v4 API: Group / Separator / orientation（禁止 v2/v3 的 PanelGroup / PanelResizeHandle / direction）
    src_dir = fe_dir / "src"
    if src_dir.is_dir():
        v4_api_files = list(src_dir.rglob("*.tsx"))
        v2_api_usage: list[str] = []
        for f in v4_api_files:
            try:
                content = f.read_text(encoding="utf-8")
                if "PanelGroup" in content or "PanelResizeHandle" in content:
                    v2_api_usage.append(str(f.relative_to(fe_dir)))
            except Exception:
                pass
        if v2_api_usage:
            errors.append(
                f"  发现 react-resizable-panels v2/v3 API（PanelGroup/PanelResizeHandle）："
                f"{', '.join(v2_api_usage[:3])}；V3 必须用 v4 API（Group/Separator/orientation）"
            )

    # 4.6) DDD 8 领域目录检查（V3 SmartWorkspace：每领域必须有 FeatureContent + SmartContextPanel）
    #     V3 不再有 pages/*.tsx（URL 直接驱动 currentDomain，无 Page 协调器）
    domains_dir = fe_dir / "src" / "domains"
    if domains_dir.is_dir():
        expected_domains = [
            "market-data", "factor", "strategy", "backtest",
            "portfolio", "monitor", "report", "risk",
        ]
        missing_domains = [d for d in expected_domains if not (domains_dir / d).is_dir()]
        if missing_domains:
            errors.append(f"  DDD 领域目录缺失：{', '.join(missing_domains)}")
        else:
            print("[OK] 8 领域目录全部就位 (market-data/factor/strategy/backtest/portfolio/monitor/report/risk)")
            # V3 检查：每领域必须有 components/FeatureContent.tsx + components/SmartContextPanel.tsx
            for d in expected_domains:
                fc = domains_dir / d / "components" / "FeatureContent.tsx"
                sc = domains_dir / d / "components" / "SmartContextPanel.tsx"
                if not fc.exists():
                    errors.append(f"  {d}/components/FeatureContent.tsx 缺失（V3 注册表约定）")
                if not sc.exists():
                    errors.append(f"  {d}/components/SmartContextPanel.tsx 缺失（V3 注册表约定）")
            # V3 禁止：domains/{x}/pages/*.tsx（V3 不用 Page 协调器）
            pages_dirs = list(domains_dir.rglob("pages"))
            if pages_dirs:
                errors.append(
                    f"  发现 domains/*/pages/ 目录（V3 已废除 Page 协调器）："
                    f"{', '.join(str(p.relative_to(fe_dir)) for p in pages_dirs[:3])}"
                )

    # 4.7) BrowserRouter basename="/react/" 指纹检查 (2026-06-16 新增)
    #     不加 basename 时，<Link to="/market-data"> 会被推到 /market-data，
    #     Vite 在 base=/react/ 之外找不到文件 → 404。详见 docs/技术栈升级-2026-06-16.md §4
    main_tsx = fe_dir / "src" / "main.tsx"
    if main_tsx.is_file():
        main_content = main_tsx.read_text(encoding="utf-8")
        if 'basename="/react/"' in main_content:
            print("[OK] BrowserRouter basename=\"/react/\" 已配置 (修 404 必须)")
        elif "BrowserRouter" in main_content:
            errors.append(
                "  BrowserRouter 缺少 basename=\"/react/\" 属性："
                "不加会导致 <Link to=\"/market-data\"> 推到 /market-data 触发 404"
            )
        else:
            print("[INFO] 未找到 BrowserRouter（可能使用 HashRouter 或自定义 Router）")

    # 4.8) esbuild override 禁止检查 (2026-06-16 新增)
    #     pnpm 9 已废弃 package.json#pnpm；如发现任何形式的 override，CI 必须 fail
    if "pnpm" in pkg and isinstance(pkg["pnpm"], dict):
        pnpm_cfg = pkg["pnpm"]
        if "overrides" in pnpm_cfg or "peerDependencyRules" in pnpm_cfg:
            errors.append(
                "  package.json#pnpm 含 overrides/peerDependencyRules: "
                "pnpm 9 已废弃此字段，请改用 pnpm-workspace.yaml；"
                "但本项目不需要任何 esbuild override（Vite 6 + orval 7 自然对齐 0.25.x）"
            )

    # 5) Report
    if errors:
        print("\n[FAIL] Tech stack does not match README baseline:")
        for e in errors:
            print(e, file=sys.stderr)
        print(
            "\nHint: README front-end section pins React 18, TypeScript 5.5, Vite 6, orval 7.10, Biome 2.5, pnpm 9+.",
            file=sys.stderr,
        )
        return 1

    print("\n[OK] frontend probe passed: stack matches README baseline")
    print("      (When Node/pnpm is installed on the Runner, add the build step)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
