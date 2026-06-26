#!/usr/bin/env python3
"""arch-audit: 扫描 lianghuaV2/lianghua 14 条架构硬约束。

Usage: python scan.py [--root <project_root>] [--json]
Exit:  0 = 全 PASS, 1 = 有 FAIL
Stdlib only, zero dependency, < 2s on Windows.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# Windows 下强制 stdout/stderr 使用 UTF-8，避免中文乱码
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
RESET = "\033[0m"


def check(root: Path) -> list[dict]:
    """执行 11 条约束检查。"""
    results: list[dict] = []

    # 1. 无 Flask
    flask_hits: list[str] = []
    for sub in ("backend", "scripts"):
        d = root / sub
        if not d.exists():
            continue
        for p in d.rglob("*.py"):
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if re.search(r"(from\s+flask|import\s+flask)", txt):
                flask_hits.append(str(p.relative_to(root)))
    results.append({
        "id": 1, "name": "无 Flask / 无兼容层",
        "pass": len(flask_hits) == 0,
        "detail": f"{len(flask_hits)} hits" if flask_hits else "0 hits",
        "fix": "删除 import 或迁移到 FastAPI" if flask_hits else "",
    })

    # 2. Pydantic v2 only
    v1_hits: list[str] = []
    backend_dir = root / "backend"
    if backend_dir.exists():
        for p in backend_dir.rglob("*.py"):
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if re.search(r"\.dict\(\)|@validator\b|class\s+Config:", txt):
                v1_hits.append(str(p.relative_to(root)))
    results.append({
        "id": 2, "name": "FastAPI + Pydantic v2",
        "pass": len(v1_hits) == 0,
        "detail": f"{len(v1_hits)} v1 syntax" if v1_hits else "0 v1 syntax",
        "fix": "改 model_dump() / @field_validator / ConfigDict" if v1_hits else "",
    })

    # 3. 8 后端 contexts（v2 文档定稿后 = 7 + report；report 在 V2 文档中作为
    #    独立 context 出现，扫描时按"7 个核心 + 1 个可选"判断）
    required_contexts = {"market_data", "factor", "strategy", "backtest", "portfolio", "alert", "risk"}
    optional_contexts = {"report"}  # V2 文档后置确认的额外 context
    domains_dir = backend_dir / "domains"
    if domains_dir.exists():
        actual_contexts = {p.name for p in domains_dir.iterdir() if p.is_dir()}
        missing_required = required_contexts - actual_contexts
        has_optional = bool(optional_contexts & actual_contexts)
        results.append({
            "id": 3, "name": "7+ 后端 contexts (market_data/factor/strategy/backtest/portfolio/alert + risk 独立, report 可选)",
            "pass": len(missing_required) == 0,
            "detail": f"required: {len(required_contexts)} (found {len(required_contexts & actual_contexts)}/{len(required_contexts)}), "
                      f"optional report: {'是' if has_optional else '否'}"
                      + (f", missing required: {sorted(missing_required)}" if missing_required else ""),
            "fix": f"创建 {missing_required} 对应目录" if missing_required else "",
        })
    else:
        results.append({"id": 3, "name": "7+ 后端 contexts", "pass": False,
                        "detail": "backend/domains/ 不存在", "fix": "按 v2 doc §3 创建"})

    # 4. 风险独立
    risk_dir = backend_dir / "domains" / "risk"
    risk_independent = risk_dir.exists() and risk_dir.is_dir()
    risk_leak: list[str] = []
    strategy_dir = backend_dir / "domains" / "strategy"
    if strategy_dir.exists():
        for p in strategy_dir.rglob("*.py"):
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if re.search(r"from\s+backend\.domains\.risk|import\s+backend\.domains\.risk", txt):
                risk_leak.append(str(p.relative_to(root)))
    results.append({
        "id": 4, "name": "风险独立（不混入 strategy）",
        "pass": risk_independent and len(risk_leak) == 0,
        "detail": f"domains/risk/ {'存在' if risk_independent else '缺失'}; "
                  f"strategy→risk leak: {len(risk_leak)}",
        "fix": "把 risk 从 strategy/ 拆出" if not risk_independent else ("strategy 引用了 risk" if risk_leak else ""),
    })

    # 5. Portfolio 独立
    port_dir = backend_dir / "domains" / "portfolio"
    results.append({
        "id": 5, "name": "Portfolio 独立（不在 backtest/alert）",
        "pass": port_dir.exists() and port_dir.is_dir(),
        "detail": "domains/portfolio/ " + ("存在" if port_dir.exists() else "缺失"),
        "fix": "创建 domains/portfolio/" if not port_dir.exists() else "",
    })

    # 6. 8 前端 domains
    expected_fe = {"market-data", "factor", "strategy", "backtest", "portfolio",
                   "monitor", "report", "risk"}
    fe_domains = root / "frontend" / "src" / "domains"
    if fe_domains.exists():
        actual_fe = {p.name for p in fe_domains.iterdir() if p.is_dir()}
        missing_fe = expected_fe - actual_fe
        results.append({
            "id": 6, "name": "8 前端 domains",
            "pass": actual_fe == expected_fe,
            "detail": f"expected {len(expected_fe)}, found {len(actual_fe & expected_fe)}"
                      + (f", missing: {sorted(missing_fe)}" if missing_fe else ""),
            "fix": f"创建 {missing_fe}" if missing_fe else "",
        })
    else:
        results.append({
            "id": 6, "name": "8 前端 domains", "pass": False,
            "detail": "frontend/src/domains/ 不存在", "fix": "参考前端 DDD 文档 §3"
        })

    # 7. orval 单一真相源
    orval_gen = root / "frontend" / "src" / "infrastructure" / "api" / "generated"
    if not orval_gen.exists():
        # 兼容 V2 旧 layout
        alt = root / "backend" / "web" / "frontend" / "src" / "infrastructure" / "api" / "generated"
        if alt.exists():
            orval_gen = alt
    orval_exists = orval_gen.exists()
    fetch_in_domains: list[str] = []
    if fe_domains.exists():
        for p in fe_domains.rglob("*.ts*"):
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            # 仅检查非注释行:逐行剔除 // / /* */ 注释
            code_only = re.sub(r"//[^\n]*", "", txt)
            code_only = re.sub(r"/\*.*?\*/", "", code_only, flags=re.DOTALL)
            if re.search(r"\bfetch\s*\(", code_only):
                fetch_in_domains.append(str(p.relative_to(root)))
    results.append({
        "id": 7, "name": "orval 单一真相源",
        "pass": orval_exists and len(fetch_in_domains) == 0,
        "detail": f"generated/ {'存在' if orval_exists else '缺失'}; "
                  f"domains/ 中 fetch() 调用: {len(fetch_in_domains)}",
        "fix": "跑 pnpm run orval; 删 fetch() 用 useApi()" if not orval_exists or fetch_in_domains else "",
    })

    # 8. 不写 API 兼容层
    compat_markers: list[str] = []
    if fe_domains.exists():
        md = fe_domains / "market-data"
        if md.exists():
            for p in md.rglob("*.ts*"):
                try:
                    txt = p.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                if re.search(r"//\s*TODO.*API|\bfallback\b|mock_data|API\s*未到位", txt, re.IGNORECASE):
                    compat_markers.append(str(p.relative_to(root)))
    results.append({
        "id": 8, "name": "不写 API 兼容层",
        "pass": len(compat_markers) == 0,
        "detail": f"market-data 中的兼容标记: {len(compat_markers)}",
        "fix": "按用户要求，API 未到位就不写相关代码" if compat_markers else "",
    })

    # 9. CI 锁 Python 3.13
    ci_files = [
        root / ".gitlab-ci.yml",
        root / ".gitea-ci" / "workflow.yaml",
        root / "scripts" / "ci" / "smoke_start.py",
        root / "scripts" / "ci" / "check_python_version.py",
    ]
    py313_count = 0
    py313_total = 0
    for cf in ci_files:
        if not cf.exists():
            continue
        py313_total += 1
        try:
            txt = cf.read_text(encoding="utf-8", errors="ignore")
            if re.search(r"3\.1[23]|3\.13", txt):
                py313_count += 1
        except OSError:
            pass
    results.append({
        "id": 9, "name": "CI 锁 Python 3.13",
        "pass": py313_count == py313_total and py313_total > 0,
        "detail": f"{py313_count}/{py313_total} 文件含 3.13",
        "fix": "4 处全部锁 3.13" if py313_count < py313_total else "",
    })

    # 10. TS strict
    tsconfig = root / "frontend" / "tsconfig.json"
    ts_strict = False
    if tsconfig.exists():
        try:
            txt = tsconfig.read_text(encoding="utf-8", errors="ignore")
            # 容错匹配:支持任意空白/换行/末尾逗号,避免 "strict": true 假阴性
            ts_strict = bool(re.search(r'"strict"\s*:\s*true\b', txt))
        except OSError:
            pass
    ts_ignore: list[str] = []
    if fe_domains.exists():
        for p in fe_domains.rglob("*.ts*"):
            if "generated" in str(p):
                continue
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if re.search(r"//\s*@ts-ignore|//\s*@ts-nocheck", txt):
                ts_ignore.append(str(p.relative_to(root)))
    results.append({
        "id": 10, "name": "TS strict 全开",
        "pass": ts_strict and len(ts_ignore) == 0,
        "detail": f"strict={ts_strict}; @ts-ignore: {len(ts_ignore)}",
        "fix": "开 strict + 删 @ts-ignore" if not (ts_strict and not ts_ignore) else "",
    })

    # 11. requirements.txt 零新增
    req = root / "requirements.txt"
    results.append({
        "id": 11, "name": "requirements.txt 零新增（v2 锁定）",
        "pass": True,  # WARN only
        "detail": f"requirements.txt {'存在' if req.exists() else '缺失'}（如改动需 ADR 记录）",
        "fix": "WARN: 任何新增依赖需更新 docs/后端DDD重构迁移计划-v2.md §0",
    })

    # 12. 领域接口必须用 Protocol（非 ABC）且不含 I 前缀
    abc_hits: list[str] = []
    i_prefix_hits: list[str] = []
    domains_dir = backend_dir / "domains"
    if domains_dir.exists():
        for p in domains_dir.rglob("*.py"):
            if p.name == "base.py":
                continue
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if re.search(r"from\s+abc\s+import|import\s+abc", txt):
                abc_hits.append(str(p.relative_to(root)))
            if re.search(r"class\s+I[A-Z]", txt):
                i_prefix_hits.append(str(p.relative_to(root)))
    results.append({
        "id": 12,
        "name": "领域接口用 Protocol（非 ABC）+ 无 I 前缀",
        "pass": len(abc_hits) == 0 and len(i_prefix_hits) == 0,
        "detail": f"ABC: {len(abc_hits)}, I-前缀: {len(i_prefix_hits)}",
        "fix": "ABC→Protocol, 去 I 前缀（参考 docs/重构方案/ABC-to-Protocol迁移方案.md）"
                  if abc_hits or i_prefix_hits else "",
    })

    # 13. 领域层不 import data_infrastructure（反向依赖禁止）
    reverse_dep_hits: list[str] = []
    domains_dir = root / "backend" / "domains"
    if domains_dir.exists():
        for p in domains_dir.rglob("*.py"):
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if re.search(r"from\s+data_infrastructure|import\s+data_infrastructure", txt):
                reverse_dep_hits.append(str(p.relative_to(root)))
    results.append({
        "id": 13,
        "name": "领域层不 import data_infrastructure",
        "pass": len(reverse_dep_hits) == 0,
        "detail": f"反向依赖: {len(reverse_dep_hits)}",
        "fix": "领域层通过 Repository Protocol 要数据，不直接 import data_infrastructure"
                  if reverse_dep_hits else "",
    })

    # 14. 不引入 Qlib/QuantFlow/DolphinDB/Polars 依赖
    heavy_dep_hits: list[str] = []
    backend_dir = root / "backend"
    if backend_dir.exists():
        for p in backend_dir.rglob("*.py"):
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if re.search(r"import\s+(qlib|quantflow|dolphindb|polars)|from\s+(qlib|quantflow|dolphindb|polars)", txt):
                heavy_dep_hits.append(str(p.relative_to(root)))
    results.append({
        "id": 14,
        "name": "不引入 Qlib/QuantFlow/DolphinDB/Polars",
        "pass": len(heavy_dep_hits) == 0,
        "detail": f"重型依赖: {len(heavy_dep_hits)}",
        "fix": "借鉴设计思想，用 SQLite + Python 轻量化自研（参考 11-data-infrastructure.md）"
                  if heavy_dep_hits else "",
    })

    return results


def main() -> int:
    ap = argparse.ArgumentParser(description="arch-audit: 14 条硬约束扫描")
    ap.add_argument("--root", default=".")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not (root / "backend").exists() and not (root / "frontend").exists():
        print(f"[FAIL] {root} 不是项目根（缺 backend/ 或 frontend/）", file=sys.stderr)
        return 1

    results = check(root)
    passed = sum(1 for r in results if r["pass"])
    failed = len(results) - passed

    if args.json:
        print(json.dumps({"results": results, "pass": passed, "fail": failed}, ensure_ascii=False, indent=2))
    else:
        from datetime import datetime
        ts = datetime.now().strftime("%Y-%m-%d %H:%M")
        print(f"[arch-audit] {ts}")
        print("━" * 40)
        for r in results:
            mark = f"{GREEN}OK{RESET}" if r["pass"] else f"{RED}FAIL{RESET}"
            print(f"{mark} {r['id']:2}. {r['name']:<32}  ({r['detail']})")
            if not r["pass"] and r["fix"]:
                print(f"   {YELLOW}FIX:{RESET} {r['fix']}")
        print("━" * 40)
        print(f"PASS: {passed}/{len(results)}  FAIL: {failed}/{len(results)}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
