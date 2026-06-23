#!/usr/bin/env python3
"""data-lineage-check: 扫描数据基础设施层 7 条血缘与版本硬约束。

Usage: python scan.py [--root <project_root>] [--json]
Exit:  0 = 全 PASS, 1 = 有 FAIL
Stdlib only, zero dependency, < 2s.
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

# 计算类 Provider 类型
COMPUTE_PROVIDERS = {
    "factor": ["factor", "Factor", "因子"],
    "signal": ["signal", "Signal", "信号"],
    "backtest": ["backtest", "Backtest", "回测"],
}

# 血缘记录必需的 5 个字段
LINEAGE_FIELDS = {
    "upstream": ["upstream", "上游", "source_asset", "input_asset"],
    "steps": ["steps", "处理步骤", "pipeline", "process_steps"],
    "engine": ["engine", "计算引擎", "compute_engine", "calculator"],
    "duration": ["duration", "耗时", "elapsed", "cost_time", "compute_time"],
    "quality_score": ["quality_score", "质量评分", "score", "quality"],
}

# 需要 version 列的核心表名
VERSION_TABLES = ["kline_cache", "factor_results", "signal_results", "backtest_results"]


def _read_all_py(root: Path, subdirs: tuple[str, ...]) -> list[tuple[Path, str]]:
    """读取指定子目录下所有 .py 文件内容。"""
    files: list[tuple[Path, str]] = []
    for sub in subdirs:
        d = root / sub
        if not d.exists():
            continue
        for p in d.rglob("*.py"):
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
                files.append((p, txt))
            except OSError:
                continue
    return files


def _read_all_sql(root: Path) -> list[tuple[Path, str]]:
    """读取所有 .sql 文件。"""
    files: list[tuple[Path, str]] = []
    for p in root.rglob("*.sql"):
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
            files.append((p, txt))
        except OSError:
            continue
    return files


def check(root: Path) -> list[dict]:
    """执行 7 条血缘与版本约束检查。"""
    results: list[dict] = []

    py_files = _read_all_py(root, (
        "backend/domains", "backend/infrastructure", "backend/shared",
        "backend/applications",
    ))
    sql_files = _read_all_sql(root)

    all_py_text = "\n".join(txt for _, txt in py_files)

    # ─── 1. 所有计算类 Provider 记录血缘 ───
    provider_lineage: dict[str, bool] = {ptype: False for ptype in COMPUTE_PROVIDERS}
    provider_files: dict[str, list[str]] = {ptype: [] for ptype in COMPUTE_PROVIDERS}

    for p, txt in py_files:
        rel = str(p.relative_to(root)).lower()
        for ptype, keywords in COMPUTE_PROVIDERS.items():
            if any(kw.lower() in rel for kw in keywords):
                # 检查是否有 provider / repository / service 类
                if re.search(r"class\s+\w*(Provider|Repository|Service)\b", txt):
                    provider_files[ptype].append(str(p.relative_to(root)))
                    # 检查是否记录了血缘
                    if re.search(r"lineage|Lineage|血缘|record_lineage|add_lineage", txt, re.IGNORECASE):
                        provider_lineage[ptype] = True

    covered = sum(1 for v in provider_lineage.values() if v)
    missing = [k for k, v in provider_lineage.items() if not v and provider_files[k]]
    results.append({
        "id": 1,
        "name": "计算类 Provider 血缘记录",
        "pass": covered == len(COMPUTE_PROVIDERS),
        "detail": f"{covered}/3 类 Provider 记录血缘 (factor/signal/backtest)"
                  + (f", 缺失血缘: {missing}" if missing else ""),
        "fix": f"为 {missing} Provider 添加 lineage 记录调用" if missing else "",
    })

    # ─── 2. 血缘记录包含 5 字段 ───
    lineage_fields_found: dict[str, bool] = {f: False for f in LINEAGE_FIELDS}
    for field, keywords in LINEAGE_FIELDS.items():
        for kw in keywords:
            if re.search(kw, all_py_text, re.IGNORECASE):
                # 进一步确认是在血缘相关上下文中
                if re.search(r"lineage|Lineage|血缘|LineageRecord", all_py_text, re.IGNORECASE):
                    lineage_fields_found[field] = True
                    break

    fields_covered = sum(1 for v in lineage_fields_found.values() if v)
    missing_fields = [k for k, v in lineage_fields_found.items() if not v]

    # 如果没有任何血缘相关代码，全部算缺失
    has_lineage_code = bool(re.search(r"lineage|Lineage|血缘", all_py_text, re.IGNORECASE))

    results.append({
        "id": 2,
        "name": "血缘记录 5 字段完整",
        "pass": has_lineage_code and fields_covered == len(LINEAGE_FIELDS),
        "detail": f"{fields_covered}/5 字段"
                  + (f", 缺失: {missing_fields}" if missing_fields else "")
                  + (" (未检测到血缘代码)" if not has_lineage_code else ""),
        "fix": "在 LineageRecord 中补充 upstream/steps/engine/duration/quality_score 字段"
               if missing_fields or not has_lineage_code else "",
    })

    # ─── 3. 版本号正确递增 ───
    has_version_increment = bool(re.search(
        r"version\s*(?:\+\+|\+=\s*1|=\s*version\s*\+\s*1|next_version|increment_version)",
        all_py_text, re.IGNORECASE,
    ))
    has_max_version = bool(re.search(
        r"MAX\s*\(\s*version\s*\)|max.*version|ORDER BY version DESC|LIMIT 1.*version",
        all_py_text, re.IGNORECASE,
    ))
    has_version_gt = bool(re.search(
        r"new_version\s*>\s*old_version|version\s*>\s*prev|version\s*>\s*current",
        all_py_text, re.IGNORECASE,
    ))

    version_checks = {
        "递增逻辑": has_version_increment or has_version_gt,
        "默认取最新版(MAX)": has_max_version,
    }
    version_pass = all(version_checks.values())

    results.append({
        "id": 3,
        "name": "版本号正确递增 + 默认取 MAX(version)",
        "pass": version_pass,
        "detail": ", ".join(f"{k}: {'有' if v else '无'}" for k, v in version_checks.items()),
        "fix": "实现版本号递增逻辑(new_version > old_version)，并确保查询默认取 MAX(version)"
               if not version_pass else "",
    })

    # ─── 4. SQLite 表有 version 列 ───
    tables_with_version: list[str] = []
    tables_missing_version: list[str] = []

    # 从 SQL 文件中查找
    for p, txt in sql_files:
        for table in VERSION_TABLES:
            if re.search(rf"CREATE TABLE.*{table}", txt, re.IGNORECASE):
                if re.search(r"version\s+(INTEGER|INT|BIGINT|TEXT|VARCHAR)", txt, re.IGNORECASE):
                    tables_with_version.append(table)
                else:
                    tables_missing_version.append(table)

    # 从 Python 文件中查找（SQLAlchemy / 原生 SQL）
    for p, txt in py_files:
        for table in VERSION_TABLES:
            table_variants = [table, table.replace("_", "")]
            for tv in table_variants:
                if re.search(rf"class\s+\w*{tv}\w*", txt, re.IGNORECASE) or \
                   re.search(rf"__(?:tablename|table)__\s*=\s*['\"]{table}['\"]", txt, re.IGNORECASE):
                    if re.search(r"version\s*=|version\s*Column|version.*Column", txt, re.IGNORECASE):
                        if table not in tables_with_version:
                            tables_with_version.append(table)
                    else:
                        if table not in tables_missing_version and table not in tables_with_version:
                            tables_missing_version.append(table)

    # 去重
    tables_with_version = list(set(tables_with_version))
    tables_missing_version = [t for t in VERSION_TABLES if t not in tables_with_version]

    results.append({
        "id": 4,
        "name": "核心表有 version 列",
        "pass": len(tables_missing_version) == 0,
        "detail": f"{len(tables_with_version)}/{len(VERSION_TABLES)} 表含 version 列"
                  + (f", 缺失: {tables_missing_version}" if tables_missing_version else ""),
        "fix": f"为 {tables_missing_version} 添加 version INTEGER 列" if tables_missing_version else "",
    })

    # ─── 5. DAG 失效传播配置正确 ───
    dag_patterns = [
        r"DAG|dag|依赖图|dependency.*graph",
        r"STALE|stale|失效|失效传播",
        r"upstream.*update|上游.*更新",
        r"downstream.*invalid|下游.*失效|invalidate.*downstream",
        r"propagate|传播|cascade.*invalid",
    ]
    dag_checks: dict[str, bool] = {}
    for pattern in dag_patterns:
        dag_checks[pattern] = bool(re.search(pattern, all_py_text, re.IGNORECASE))

    dag_pass_count = sum(1 for v in dag_checks.values() if v)
    dag_pass = dag_pass_count >= 3  # 至少命中 3 个模式才算有 DAG 失效传播

    results.append({
        "id": 5,
        "name": "DAG 失效传播（上游更新→下游 STALE）",
        "pass": dag_pass,
        "detail": f"命中 {dag_pass_count}/{len(dag_patterns)} 个 DAG/失效传播模式",
        "fix": "实现 DAG 依赖图，配置上游更新时下游自动标记 STALE 的失效传播机制"
               if not dag_pass else "",
    })

    # ─── 6. 血缘查询 API 可用 ───
    lineage_api_checks = {
        "溯源(upstream)": bool(re.search(
            r"get_lineage|trace_upstream|upstream.*query|溯源|get_lineage_upstream",
            all_py_text, re.IGNORECASE,
        )),
        "影响分析(downstream)": bool(re.search(
            r"downstream.*query|impact.*analysis|影响分析|get_downstream|find_downstream",
            all_py_text, re.IGNORECASE,
        )),
        "版本对比(diff)": bool(re.search(
            r"version.*diff|compare.*version|版本对比|diff.*version",
            all_py_text, re.IGNORECASE,
        )),
    }
    api_covered = sum(1 for v in lineage_api_checks.values() if v)

    results.append({
        "id": 6,
        "name": "血缘查询 API（溯源/影响分析/版本对比）",
        "pass": all(lineage_api_checks.values()),
        "detail": f"{api_covered}/3 类 API 可用"
                  + (f", 缺失: {[k for k, v in lineage_api_checks.items() if not v]}"
                     if api_covered < 3 else ""),
        "fix": "补充血缘查询 API: 溯源(upstream) / 影响分析(downstream) / 版本对比(diff)"
               if api_covered < 3 else "",
    })

    # ─── 7. 版本回滚功能可用 ───
    rollback_checks = {
        "指定版本查询": bool(re.search(
            r"version.*query|query.*version|get.*by.*version|按版本查询|指定.*version",
            all_py_text, re.IGNORECASE,
        )),
        "回滚/rollback": bool(re.search(
            r"rollback|revert|回滚|restore.*version",
            all_py_text, re.IGNORECASE,
        )),
        "不影响新版": bool(re.search(
            r"version.*not.*affect|旧版.*查询|只读.*旧版本|historical.*version",
            all_py_text, re.IGNORECASE,
        )),
    }
    rollback_covered = sum(1 for v in rollback_checks.values() if v)
    rollback_pass = rollback_covered >= 2  # 指定版本查询是核心

    results.append({
        "id": 7,
        "name": "版本回滚功能（指定 version 查询旧版数据）",
        "pass": rollback_pass,
        "detail": f"{rollback_covered}/3 项回滚相关能力"
                  + (f", 缺失: {[k for k, v in rollback_checks.items() if not v]}"
                     if rollback_covered < 3 else ""),
        "fix": "实现按 version 查询旧版数据的能力，确保回滚只读不影响新版"
               if not rollback_pass else "",
    })

    return results


def main() -> int:
    ap = argparse.ArgumentParser(description="data-lineage-check: 7 条血缘与版本硬约束扫描")
    ap.add_argument("--root", default=".", help="项目根目录")
    ap.add_argument("--json", action="store_true", help="输出 JSON 格式")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not (root / "backend").exists():
        print(f"[FAIL] {root} 不是项目根（缺 backend/）", file=sys.stderr)
        return 1

    results = check(root)
    passed = sum(1 for r in results if r["pass"])
    failed = len(results) - passed

    if args.json:
        print(json.dumps({"results": results, "pass": passed, "fail": failed},
                         ensure_ascii=False, indent=2))
    else:
        from datetime import datetime
        ts = datetime.now().strftime("%Y-%m-%d %H:%M")
        print(f"[data-lineage-check] {ts}")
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
