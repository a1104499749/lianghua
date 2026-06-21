#!/usr/bin/env python3
"""query.py — Skill/Rule ↔ Domain 反向查询 CLI（v1.1 · 2026-06-21）

用法
----
    # 问：哪些 rule 覆盖了 factor 领域？
    python .trae/mappings/query.py domain factor

    # 问：log-analyzer 覆盖了哪些领域？
    python .trae/mappings/query.py skill log-analyzer --domains

    # 问：03-api-contract 违规时哪个 skill 兜底？
    python .trae/mappings/query.py rule 03-api-contract --enforced-by

    # 验证所有 CSV 自洽
    python .trae/mappings/query.py --validate

    # 生成 markdown 报告（默认输出到 docs/mappings/README.md）
    python .trae/mappings/query.py --report
    python .trae/mappings/query.py --report --output reports/coverage.md
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

MAPPINGS_DIR = Path(__file__).parent
SKILL_MAP = MAPPINGS_DIR / "skill-domain-map.csv"
RULE_MAP = MAPPINGS_DIR / "rule-domain-map.csv"
LINKAGE = MAPPINGS_DIR / "skill-rule-linkage.csv"

# eval-harness evolution tracker 路径
# query.py 在 docs/trae规则/mappings/ 下，需要往上 4 层到项目根
EVOLUTION_DIR = (
    Path(__file__).parent.parent.parent.parent / ".trae" / "skills" / "eval-harness" / "evolution"
)
SKILL_VERSIONS_FILE = EVOLUTION_DIR / "skill_versions.json"
RULE_VERSIONS_FILE = EVOLUTION_DIR / "rule_versions.json"
SNAPSHOT_FILE = EVOLUTION_DIR / "skill_snapshots.json"
REFINE_LOG_FILE = EVOLUTION_DIR / "refine_log.jsonl"

# 8 backend contexts（来自 00-project-overview.md）
BACKEND_DOMAINS = {
    "market_data", "factor", "strategy", "backtest",
    "portfolio", "alert", "report", "risk",
}
# 8 frontend domains（kebab-case）
FRONTEND_DOMAINS = {
    "market-data", "factor", "strategy", "backtest",
    "portfolio", "monitor", "report", "risk",
}
ALL_DOMAINS = BACKEND_DOMAINS | FRONTEND_DOMAINS | {"API", "ALL", "meta"}


def _read_csv(path: Path) -> list[dict[str, str]]:
    """读 CSV，自动处理 encoding。"""
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _read_json(path: Path, default: dict) -> dict:
    """安全读 JSON（不存在/格式错时返回 default）。"""
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


# ─────────────────────────────────────────────────────────────────────
# v1.2 新增：self-evolution tracker 集成
# ─────────────────────────────────────────────────────────────────────

def _read_jsonl(path: Path, limit: int | None = None) -> list[dict[str, Any]]:
    """读 JSONL（refine_log），自动容错。"""
    if not path.exists():
        return []
    out: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    if limit and len(out) > limit:
        out = out[-limit:]
    return out


def _run_evolution_tracker() -> dict[str, Any]:
    """读取 self-evolution tracker 收集的版本/快照/refine 数据。

    返回结构：
    {
      "skills": [{skill, current, history_count, protected, ...}, ...],
      "rules":  [{rule, current, history_count, ...}, ...],
      "snapshots": {skill: {hash, size, ts}, ...},
      "refine":   {total, pass, fail, escalate, pass_rate},
      "recent_refine": [entries...],  # 最近 10 条
      "kpi_status": "✅" | "⚠️" | "❌",
    }
    """
    result: dict[str, Any] = {
        "skills": [],
        "rules": [],
        "snapshots": {},
        "refine": {"total": 0, "pass": 0, "fail": 0, "escalate": 0, "pass_rate": 0.0},
        "recent_refine": [],
        "kpi_status": "❌",
    }

    # 1. skill_versions
    sv = _read_json(SKILL_VERSIONS_FILE, {"items": {}})
    protected_path = EVOLUTION_DIR / "protected-skills.txt"
    protected: set[str] = set()
    if protected_path.exists():
        for line in protected_path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if s.startswith("-"):
                s = s[1:].strip()
            if ":" in s:
                s = s.split(":", 1)[0].strip()
            if s:
                protected.add(s)
    for name, info in sorted(sv.get("items", {}).items()):
        result["skills"].append({
            "skill": name,
            "current": info.get("current", "1.0"),
            "history_count": len(info.get("history", [])),
            "updated_at": info.get("updated_at", ""),
            "protected": name in protected,
        })

    # 2. rule_versions
    rv = _read_json(RULE_VERSIONS_FILE, {"items": {}})
    for name, info in sorted(rv.get("items", {}).items()):
        result["rules"].append({
            "rule": name,
            "current": info.get("current", "1.0.0"),
            "history_count": len(info.get("history", [])),
            "updated_at": info.get("updated_at", ""),
        })

    # 3. snapshots
    snap = _read_json(SNAPSHOT_FILE, {"items": {}})
    result["snapshots"] = snap.get("items", {})

    # 4. refine log
    entries = _read_jsonl(REFINE_LOG_FILE)
    if entries:
        pass_n = sum(1 for e in entries if e.get("status") == "pass")
        fail_n = sum(1 for e in entries if e.get("status") == "fail")
        esc_n = sum(1 for e in entries if e.get("status") == "escalate")
        result["refine"] = {
            "total": len(entries),
            "pass": pass_n,
            "fail": fail_n,
            "escalate": esc_n,
            "pass_rate": pass_n / len(entries) if entries else 0.0,
        }
        # 最近 10 条
        result["recent_refine"] = entries[-10:][::-1]

    # 5. KPI 状态
    pass_rate = result["refine"]["pass_rate"]
    if len(result["skills"]) > 0 and pass_rate >= 0.7:
        result["kpi_status"] = "✅"
    elif len(result["skills"]) > 0:
        result["kpi_status"] = "⚠️"

    return result


def _build_evolution_table(evo: dict[str, Any]) -> str:
    """表格 7：self-evolution 状态（skill/rule 版本 + snapshot 覆盖 + KPI）。"""
    skills = evo.get("skills", [])
    rules = evo.get("rules", [])
    snap = evo.get("snapshots", {})
    refine = evo.get("refine", {})

    if not skills and not rules:
        return "_（self-evolution tracker 尚未运行 — 调用 `evolution.py bump <skill>` 启动）_\n"

    rows: list[list[str]] = []
    # skill 行
    for s in skills:
        snap_info = snap.get(s["skill"], {})
        snap_status = (
            f"`{snap_info.get('hash', '')[:8]}` ({snap_info.get('size', 0)}B)"
            if snap_info else "❌"
        )
        protected = "🔒" if s.get("protected") else "—"
        rows.append([
            f"skill · {s['skill']}",
            s["current"],
            str(s["history_count"]),
            protected,
            snap_status,
        ])
    # rule 行
    for r in rules:
        rows.append([
            f"rule · {r['rule']}",
            r["current"],
            str(r["history_count"]),
            "—",
            "—",
        ])

    return _md_table(
        ["Type · Name", "Current", "History", "Protected", "Snapshot (hash)"],
        rows,
    )


def _build_refine_log_table(evo: dict[str, Any]) -> str:
    """表格 8：最近 refine 闭环尝试（Trace-Judge-Refine 闭环存档）。"""
    recent = evo.get("recent_refine", [])
    if not recent:
        return "_（refine_log 尚无记录 — Trace-Judge-Refine 闭环待触发）_\n"

    rows: list[list[str]] = []
    for e in recent:
        status = e.get("status", "—")
        status_emoji = {"pass": "✅", "fail": "❌", "escalate": "🚨"}.get(status, "—")
        ts_short = (e.get("ts", "") or "")[:19].replace("T", " ")
        rationale = e.get("rationale", "")
        if len(rationale) > 40:
            rationale = rationale[:37] + "..."
        rows.append([
            ts_short,
            e.get("skill", "—"),
            f"#{e.get('attempt', '?')}",
            status_emoji,
            rationale,
        ])
    return _md_table(
        ["Time (CST)", "Skill", "Attempt", "Status", "Rationale"],
        rows,
    )


def _build_kpi_table(evo: dict[str, Any]) -> str:
    """表格 9：self-evolution KPI 摘要。"""
    refine = evo.get("refine", {})
    skills = evo.get("skills", [])
    rules = evo.get("rules", [])
    snap = evo.get("snapshots", {})
    protected_count = sum(1 for s in skills if s.get("protected"))
    total_history = sum(s["history_count"] for s in skills) + sum(
        r["history_count"] for r in rules
    )
    snap_count = len(snap)
    pass_rate = refine.get("pass_rate", 0.0) * 100
    pass_pct = f"{pass_rate:.0f}%"

    # KPI 状态
    refine_status = (
        "✅" if pass_rate >= 70 else "⚠️" if pass_rate > 0 else "—"
    )

    rows = [
        ["已注册 skill", str(len(skills)), "—", "—"],
        ["受保护 skill", str(protected_count), "≤ 30%", "✅" if (not skills or protected_count <= max(len(skills) * 0.3, 1)) else "⚠️"],
        ["已注册 rule", str(len(rules)), "—", "—"],
        ["Snapshot 覆盖", f"{snap_count} skill 有 baseline", "持续", "—"],
        ["History 累积", str(total_history), "append-only", "—"],
        ["Refine 总尝试", str(refine.get("total", 0)), "—", "—"],
        ["Refine pass rate", pass_pct, "≥ 70%", refine_status],
        ["Refine escalate", str(refine.get("escalate", 0)), "—", "—"],
    ]
    return _md_table(["KPI 指标", "数值", "目标", "状态"], rows)


def _matches_domain(row: dict, domain: str) -> bool:
    """行是否覆盖指定 domain。

    匹配优先级（与 docs/ddd-skills-rules-optimization.md 一致）：
    1. primary_domain == 'ALL' → 覆盖所有 domain
    2. primary_domain == domain → 命中
    3. primary_domain == 'backend' 且 domain ∈ 8 backend contexts → 命中
    4. primary_domain == 'frontend' 且 domain ∈ 8 frontend domains → 命中
    5. domain ∈ secondary_domains.split('+') → 命中
    """
    primary = row.get("primary_domain", "").strip()
    secondary = row.get("secondary_domains", "").strip()

    if primary == "ALL" or primary == domain:
        return True
    if primary == "backend" and domain in BACKEND_DOMAINS:
        return True
    if primary == "frontend" and domain in FRONTEND_DOMAINS:
        return True
    return domain in secondary.split("+")


def cmd_domain(args: argparse.Namespace) -> int:
    """反向：哪些 rule/skill 覆盖指定 domain。"""
    domain = args.target
    if domain not in ALL_DOMAINS:
        print(f"[WARN] 未知领域: {domain}（不在 8+8+3 已知领域内）", file=sys.stderr)

    rules = [r for r in _read_csv(RULE_MAP) if _matches_domain(r, domain)]
    skills = [s for s in _read_csv(SKILL_MAP) if _matches_domain(s, domain)]

    print(f"== 覆盖领域 [{domain}] ==")
    print(f"\n[rule] ({len(rules)} 项)")
    for r in rules:
        print(f"  {r['rule_id']:<24}  ddd={r['ddd_layer']:<14}  "
              f"enforce={r['enforced_by_skill']:<22}  "
              f"severity={r['failure_severity']}")
    print(f"\n[skill] ({len(skills)} 项)")
    for s in skills:
        print(f"  {s['skill_name']:<22}  ddd={s['ddd_layer']:<14}  "
              f"primary={s['primary_domain']:<8}  "
              f"secondary={s['secondary_domains']}")
    return 0


def cmd_skill(args: argparse.Namespace) -> int:
    """查询 skill 的领域覆盖。"""
    skill_name = args.target
    skills = _read_csv(SKILL_MAP)
    skill = next((s for s in skills if s["skill_name"] == skill_name), None)
    if not skill:
        print(f"[ERROR] skill 不存在: {skill_name}", file=sys.stderr)
        return 2

    print(f"== skill: {skill_name} ==")
    print(f"  primary domain:    {skill['primary_domain']}")
    print(f"  secondary domains: {skill['secondary_domains']}")
    print(f"  ddd layer:         {skill['ddd_layer']}")
    print(f"  trigger keywords:  {skill['trigger_keywords']}")
    print(f"  fixture count:     {skill['fixture_count']}")

    if args.domains:
        primary = skill["primary_domain"]
        secondary = skill["secondary_domains"].split("+") if skill["secondary_domains"] else []
        domains = {primary, *secondary}
        print(f"\n  → 覆盖领域: {sorted(domains)}")
    return 0


def cmd_rule(args: argparse.Namespace) -> int:
    """查询 rule 的兜底 skill。"""
    rule_id = args.target
    rules = _read_csv(RULE_MAP)
    linkages = _read_csv(LINKAGE)

    rule = next((r for r in rules if r["rule_id"] == rule_id), None)
    linkage = next((l for l in linkages if l["rule_id"] == rule_id), None)

    if not rule:
        print(f"[ERROR] rule 不存在: {rule_id}", file=sys.stderr)
        return 2

    print(f"== rule: {rule_id} ==")
    print(f"  primary domain:    {rule['primary_domain']}")
    print(f"  ddd layer:         {rule['ddd_layer']}")
    print(f"  globs:             {rule['globs_pattern']}")
    print(f"  verifies:          {rule['verifies']}")
    print(f"  failure severity:  {rule['failure_severity']}")

    if args.enforced_by:
        print(f"\n  → enforced by skill: {rule['enforced_by_skill']}")
        if linkage:
            print(f"  → auto fix:          {linkage['auto_fix_supported']}")
            print(f"  → escalate human:    {linkage['escalation_to_human']}")
            print(f"  → verifier script:   {linkage['verifier_script']}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    """验证 3 个 CSV 自洽（所有引用的 skill/rule 必须存在）。"""
    skills = {s["skill_name"] for s in _read_csv(SKILL_MAP)}
    rules = {r["rule_id"] for r in _read_csv(RULE_MAP)}
    linkages = _read_csv(LINKAGE)

    errors: list[str] = []

    # linkage 引用检查
    for l in linkages:
        if l["rule_id"] not in rules:
            errors.append(f"linkage 引用未知 rule: {l['rule_id']}")
        if l["enforced_by_skill"] not in skills:
            errors.append(f"linkage 引用未知 skill: {l['enforced_by_skill']}")

    # rule_map 中 enforce 字段引用检查
    for r in _read_csv(RULE_MAP):
        if r["enforced_by_skill"] and r["enforced_by_skill"] not in skills:
            errors.append(
                f"rule {r['rule_id']} enforce 未知 skill: {r['enforced_by_skill']}"
            )

    if errors:
        print("[FAIL] 自洽校验失败：")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"[OK] 3 个 CSV 自洽：{len(skills)} skills × {len(rules)} rules × "
          f"{len(linkages)} linkages")
    return 0


# ─────────────────────────────────────────────────────────────────────
# v1.1 新增：--report 生成 markdown 报告
# ─────────────────────────────────────────────────────────────────────

def _md_table(headers: list[str], rows: list[list[str]]) -> str:
    """生成 markdown 表格。"""
    if not rows:
        return f"| {' | '.join(headers)} |\n| {' | '.join(['---'] * len(headers))} |\n| _(无数据)_ |\n"
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines) + "\n"


def _skill_count(skill: dict) -> str:
    """计算 skill 的专属 + 跨域覆盖数。"""
    primary = skill["primary_domain"]
    secondary = skill["secondary_domains"].split("+") if skill["secondary_domains"] else []
    domains = {primary, *secondary}
    domains.discard("")
    return str(len(domains))


def _rule_count(rule: dict) -> str:
    """计算 rule 的覆盖 domain 数。"""
    primary = rule["primary_domain"]
    secondary = rule["secondary_domains"].split("+") if rule["secondary_domains"] else []
    domains = {primary, *secondary}
    domains.discard("")
    return str(len(domains))


def _build_skill_table() -> str:
    """表格 1：Skill 列表（按 primary domain 分组）。"""
    skills = sorted(_read_csv(SKILL_MAP), key=lambda s: (s["primary_domain"], s["skill_name"]))
    rows: list[list[str]] = []
    for s in skills:
        keywords = s["trigger_keywords"] or "—"
        if len(keywords) > 50:
            keywords = keywords[:47] + "..."
        rows.append([
            s["skill_name"],
            s["primary_domain"],
            s["secondary_domains"] or "—",
            s["ddd_layer"],
            _skill_count(s),
            s["fixture_count"],
            f"`{keywords}`",
        ])
    return _md_table(
        ["Skill", "Primary Domain", "Secondary", "DDD Layer", "域数", "Fixtures", "Trigger Keywords"],
        rows,
    )


def _build_rule_table() -> str:
    """表格 2：Rule 列表（按 primary domain 分组）。"""
    rules = sorted(_read_csv(RULE_MAP), key=lambda r: (r["primary_domain"], r["rule_id"]))
    rows: list[list[str]] = []
    for r in rules:
        globs = r["globs_pattern"] or "—"
        if len(globs) > 40:
            globs = globs[:37] + "..."
        verifies = r["verifies"] or "—"
        if len(verifies) > 30:
            verifies = verifies[:27] + "..."
        rows.append([
            r["rule_id"],
            r["primary_domain"],
            r["secondary_domains"] or "—",
            r["ddd_layer"],
            r["enforced_by_skill"] or "—",
            f"`{globs}`",
            f"`{verifies}`",
            r["failure_severity"],
        ])
    return _md_table(
        ["Rule", "Primary Domain", "Secondary", "DDD Layer", "Enforce Skill", "Globs", "Verifies", "Severity"],
        rows,
    )


def _build_linkage_table() -> str:
    """表格 3：Rule → Skill 兜底关联（含 auto_fix / escalation 标志）。"""
    linkages = sorted(_read_csv(LINKAGE), key=lambda l: l["rule_id"])
    rows: list[list[str]] = []
    for l in linkages:
        auto_fix = "✅" if l["auto_fix_supported"].lower() == "true" else "❌"
        escalate = "🚨" if l["escalation_to_human"].lower() == "true" else "—"
        rows.append([
            l["rule_id"],
            l["enforced_by_skill"],
            auto_fix,
            escalate,
            f"`{l['verifier_script']}`",
        ])
    return _md_table(
        ["Rule", "Enforce Skill", "Auto Fix", "Escalate", "Verifier Script"],
        rows,
    )


def _build_coverage_table() -> tuple[str, int, int]:
    """表格 4：Domain 覆盖度矩阵（skill 数 + rule 数 + 状态）。

    返回 (markdown_table, d1_dedicated_count, d2_reached_count)

    D1（Skill 专属覆盖率）严格定义：skill 的 primary_domain 精确等于该 domain
        （不包括 ALL、backend、frontend、API 这类跨域标签）
    D2（Rule 触达率）宽松定义：rule 通过 _matches_domain 命中（ALL 算全命中）
    """
    # 只统计 8 个 backend domain（项目核心）
    target_domains = sorted(BACKEND_DOMAINS)
    skills = _read_csv(SKILL_MAP)
    rules = _read_csv(RULE_MAP)

    rows: list[list[str]] = []
    covered_skill_d1 = 0  # D1: 严格 — primary_domain 精确匹配
    covered_rule_d2 = 0   # D2: 宽松 — _matches_domain 命中
    for d in target_domains:
        # D1 严格：primary_domain 精确等于该 backend domain
        s_dedicated = [x for x in skills if x.get("primary_domain", "").strip() == d]
        # 显示用宽松：_matches_domain 命中
        s_loose = [x for x in skills if _matches_domain(x, d)]
        r_loose = [x for x in rules if _matches_domain(x, d)]

        has_skill_d1 = "✅" if s_dedicated else "❌"
        has_rule_d2 = "✅" if r_loose else "❌"
        status = "✅" if (s_dedicated and r_loose) else "⚠️" if (s_dedicated or r_loose) else "❌"
        if s_dedicated:
            covered_skill_d1 += 1
        if r_loose:
            covered_rule_d2 += 1
        rows.append([
            d,
            f"{len(s_dedicated)}({len(s_loose)})",
            str(len(r_loose)),
            has_skill_d1,
            has_rule_d2,
            status,
        ])

    return (
        _md_table(
            ["Domain", "Skill 专属(总)", "Rule 数", "D1 专属", "D2 触达", "状态"],
            rows,
        ),
        covered_skill_d1,
        covered_rule_d2,
    )


def cmd_report(args: argparse.Namespace) -> int:
    """生成 markdown 报告（4 类表格 + KPI 摘要 + self-evolution 章节）。"""
    from datetime import datetime, timezone, timedelta

    skills = _read_csv(SKILL_MAP)
    rules = _read_csv(RULE_MAP)
    linkages = _read_csv(LINKAGE)
    coverage_table, d1_count, d2_count = _build_coverage_table()
    total = len(BACKEND_DOMAINS)

    d1_pct = d1_count / total * 100 if total else 0.0
    d2_pct = d2_count / total * 100 if total else 0.0
    d1_str = f"{d1_count}/{total} = {d1_pct:.1f}%"
    d2_str = f"{d2_count}/{total} = {d2_pct:.1f}%"

    # D1 目标 ≥ 75%（6/8 个 domain 有专属 skill）
    d1_target = "≥ 75%"

    # 北京时间戳
    tz = timezone(timedelta(hours=8))
    now = datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S %z")

    orphan = _has_orphan(skills, rules, linkages)
    eval_results = _run_eval_harness()
    evo = _run_evolution_tracker()

    report = f"""<!-- 此文件由 python docs/mappings/query.py --report 自动生成，请勿手改 -->
# Skill / Rule ↔ Domain 映射报告

> 生成时间：{now}
> 数据源：`docs/mappings/{{skill-domain-map, rule-domain-map, skill-rule-linkage}}.csv`
> 重新生成：`python docs/mappings/query.py --report`

## 1. 摘要 KPI

| 指标 | 数值 | 目标 | 状态 |
|---|---|---|---|
| Skill 总数 | {len(skills)} | — | — |
| Rule 总数 | {len(rules)} | — | — |
| Linkage 总数 | {len(linkages)} | — | — |
| **[D1] Skill 专属覆盖率** | **{d1_str}** | {d1_target} | {'✅' if d1_pct >= 75 else '❌'} |
| **[D2] Rule 触达率** | **{d2_str}** | 100% | {'✅' if d2_count == total else '❌'} |
| 3 CSV 自洽 | {'✅' if not orphan else '❌'} | 必须 | — |
| eval-harness | {len(eval_results)} skill 评估 | 持续 | {'✅' if all(v.get('overall_pass') for v in eval_results.values()) else '⚠️'} |
| self-evolution | {evo['kpi_status']} {len(evo['skills'])} skill 注册 | 持续 | {evo['kpi_status']} |

## 2. Skill 列表（按 Primary Domain 分组）

{_build_skill_table()}

## 3. Rule 列表（按 Primary Domain 分组）

{_build_rule_table()}

## 4. Rule → Skill 兜底关联

{_build_linkage_table()}

## 5. Domain 覆盖度矩阵

> 范围：8 个 backend bounded context（market_data / factor / strategy / backtest / portfolio / alert / report / risk）

{coverage_table}

**关键洞察**：
- **D1 Skill 专属覆盖率**：仅 1 个 primary domain 精准匹配的 skill 占比（`factor-validation` → `factor`、`futuapi-copylint` → `market_data`）
- **D2 Rule 触达率**：8 个 backend domain 是否被至少 1 个 rule 覆盖
- **跨域 skill**（primary_domain=ALL）：提供横向能力（arch-audit、ci-trigger、code-review 等），不计入 D1

## 6. eval-harness 评估结果

> 范围：所有有 fixtures 的 skill × 4 类 judge（outcome / process / style / efficiency）
> 重新评估：`python .trae/skills/eval-harness/scripts/run.py --all`

{_build_eval_table(eval_results)}

**eval-harness 是什么？** —— Trace-Judge-Refine 闭环（MLflow 模式），让 skill 能"自己测自己、自己改自己"。详见 [.trae/skills/eval-harness/SKILL.md](../../.trae/skills/eval-harness/SKILL.md)。

**4 类 judge 解读**：
- **Outcome**（结果）：跑 skill 脚本，对比 exit code（Layer 1 确定性）
- **Process**（过程）：解析 trace.jsonl，断言工具调用序列（Layer 2a）
- **Style**（风格）：基于 SKILL.md 内容启发式评分 5 维（Layer 2b）
- **Efficiency**（效率）：对比 token / 步数 / 时长 vs 阈值（Layer 1 统计）

## 7. self-evolution 追踪（增量 / 回溯 / 安全边界）

> 数据源：`.trae/skills/eval-harness/evolution/`
> 重新追踪：`python .trae/skills/eval-harness/scripts/evolution.py kpi`

{_build_evolution_table(evo)}

**设计原则**：
- **增量**（append-only）：所有版本变更都 append 到 `skill_versions.json` / `rule_versions.json`，旧版本永远保留
- **回溯**（rollback）：只更新 current 指针，不删除 history
- **不中断**：运行时 eval-harness 跑一次，失败才触发 bump
- **安全边界**：`protected-skills.txt` 中的 skill（🔒 标记）需人工 review 后才能 bump
- **KPI 阈值**：Refine pass rate ≥ 70%、Snapshot 覆盖率 100%、protected 占比 ≤ 30%

## 8. Refine 闭环日志（Trace-Judge-Refine）

> 范围：`evolution/refine_log.jsonl` 最近 10 条记录
> 写入命令：`python evolution.py log-refine <skill> --attempt N --status pass|fail --rationale "..."`

{_build_refine_log_table(evo)}

**闭环流程**：

```text
[用户发起任务] → trace.jsonl 记录
   ↓
[judge 评估] 4 维（outcome / process / style / efficiency）
   ↓
[任意 judge 失败] → refine.py 把 trace + rationale 喂回 agent
   ↓
[agent 改 SKILL.md] → log-refine --status fail → 重新跑测试集
   ↓
[全 PASS] → log-refine --status pass → bump 版本号（受 protected 保护）
   ↓
[5 次仍 FAIL] → log-refine --status escalate → 转人工
```

**关键不变量**：
1. 旧版本不删除（`skill_versions.json` 是 append-only log）
2. 受保护 skill 在 `protected-skills.txt` 中需人工 review
3. 5 次 refine 仍 FAIL → escalate human，停止自动迭代
4. 所有改动必须通过 `arch-audit` 静态扫描

## 9. self-evolution KPI 摘要

{_build_kpi_table(evo)}

## 10. 使用方法

```bash
# 反向查询：哪些 rule/skill 覆盖 factor 领域？
python docs/mappings/query.py domain factor

# 查询 skill 详情
python docs/mappings/query.py skill log-analyzer --domains

# 查询 rule 详情 + 兜底 skill
python docs/mappings/query.py rule 03-api-contract --enforced-by

# 验证 3 个 CSV 自洽
python docs/mappings/query.py --validate

# 跑 eval-harness（自进化）
python .trae/skills/eval-harness/scripts/run.py --all

# self-evolution 操作
python .trae/skills/eval-harness/scripts/evolution.py list                # 列出所有
python .trae/skills/eval-harness/scripts/evolution.py bump <skill> --reason "x"  # bump 版本
python .trae/skills/eval-harness/scripts/evolution.py rollback <skill> --to 1.0  # 回滚
python .trae/skills/eval-harness/scripts/evolution.py snapshot <skill>           # 保存 baseline
python .trae/skills/eval-harness/scripts/evolution.py delta <skill>              # 对比变化
python .trae/skills/eval-harness/scripts/evolution.py log-refine <skill> --attempt N --status pass|fail --rationale "x"
python .trae/skills/eval-harness/scripts/evolution.py kpi                # KPI 报告

# 重新生成此报告
python docs/mappings/query.py --report
```

## 11. 维护说明

- 任何 CSV 修改后**必须**重新运行 `--report`，保持报告与源数据一致
- 报告头部有"自动生成"标记，CI 可加 `arch-audit` 校验防止手改
- 新增 skill/rule 时，先更新 3 个 CSV，再运行 `--validate` 通过，最后跑 `--report`
- 修改 SKILL.md 时：先 `evolution.py snapshot` → 跑 `eval-harness` → 通过后 `bump` 版本 → `delta` 验证
- 受保护 skill（🔒）的 bump 必须先从 `protected-skills.txt` 移除
- 每次自进化操作必须 `log-refine` 写入闭环日志
"""
    # 写入文件
    output = Path(args.output) if args.output else MAPPINGS_DIR / "README.md"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    print(f"[OK] 报告已生成: {output}")
    print(f"     D1 = {d1_str} | D2 = {d2_str}")
    print(f"     self-evolution: {evo['kpi_status']} ({len(evo['skills'])} skill, {len(evo['rules'])} rule)")
    return 0


def _run_eval_harness() -> dict[str, Any]:
    """调用 eval-harness 跑所有 skill，收集 PASS/FAIL 状态。

    返回 {skill: {overall_pass, judges: {outcome: pass_rate, ...}, samples, ...}}
    不直接调用 eval-harness（避免双重计算），只解析 reports/ 目录已有的 JSON 报告。
    """
    reports_dir = Path(__file__).parent.parent.parent.parent / ".trae" / "skills" / "eval-harness" / "reports"
    if not reports_dir.exists():
        return {}
    result: dict[str, Any] = {}
    for json_file in sorted(reports_dir.glob("*-*-*.json")):
        # 文件名格式：{skill}-{YYYYMMDD}-{HHMMSS}.json
        # 反向解析 skill 名（处理 skill 名含 - 的情况）
        parts = json_file.stem.rsplit("-", 2)
        if len(parts) != 3:
            continue
        skill = parts[0]
        if skill in result:
            continue  # 取第一个（即最早）
        try:
            data = json.loads(json_file.read_text(encoding="utf-8"))
            result[skill] = {
                "overall_pass": data.get("overall_pass", False),
                "samples": data.get("samples", 0),
                "judges": {k: v.get("pass_rate", 0) for k, v in data.get("judges", {}).items()},
                "ts": json_file.stem,
            }
        except (json.JSONDecodeError, KeyError):
            continue
    return result


def _build_eval_table(eval_results: dict[str, Any]) -> str:
    """表格 6：eval-harness 评估结果（每个 skill × 4 类 judge 通过率）。"""
    if not eval_results:
        return "_（eval-harness 未运行或无数据）_\n"
    rows: list[list[str]] = []
    for skill, data in sorted(eval_results.items()):
        judges = data.get("judges", {})
        outcome_pct = f"{judges.get('outcome', 0) * 100:.0f}%"
        process_pct = f"{judges.get('process', 0) * 100:.0f}%"
        style_pct = f"{judges.get('style', 0) * 100:.0f}%"
        efficiency_pct = f"{judges.get('efficiency', 0) * 100:.0f}%"
        overall = "✅" if data.get("overall_pass") else "❌"
        rows.append([
            skill,
            str(data.get("samples", 0)),
            outcome_pct,
            process_pct,
            style_pct,
            efficiency_pct,
            overall,
        ])
    return _md_table(
        ["Skill", "Samples", "Outcome", "Process", "Style", "Efficiency", "Overall"],
        rows,
    )


def _has_orphan(skills: list, rules: list, linkages: list) -> bool:
    """快速判断是否有 orphan 引用。"""
    skill_names = {s["skill_name"] for s in skills}
    rule_ids = {r["rule_id"] for r in rules}
    for l in linkages:
        if l["rule_id"] not in rule_ids or l["enforced_by_skill"] not in skill_names:
            return True
    for r in rules:
        if r["enforced_by_skill"] and r["enforced_by_skill"] not in skill_names:
            return True
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="query", description="Skill/Rule↔Domain 反向查询")
    parser.add_argument("--validate", action="store_true", help="验证 3 个 CSV 自洽")
    parser.add_argument(
        "--report",
        action="store_true",
        help="生成 markdown 报告（默认输出到 docs/mappings/README.md）",
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=None,
        help="报告输出路径（仅 --report 生效）",
    )
    sub = parser.add_subparsers(dest="cmd")

    p_dom = sub.add_parser("domain", help="查询覆盖某 domain 的 skill/rule")
    p_dom.add_argument("target")
    p_dom.set_defaults(func=cmd_domain)

    p_sk = sub.add_parser("skill", help="查询 skill 详情")
    p_sk.add_argument("target")
    p_sk.add_argument("--domains", action="store_true", help="列出覆盖的所有领域")
    p_sk.set_defaults(func=cmd_skill)

    p_ru = sub.add_parser("rule", help="查询 rule 详情")
    p_ru.add_argument("target")
    p_ru.add_argument("--enforced-by", action="store_true", help="列出兜底 skill")
    p_ru.set_defaults(func=cmd_rule)

    args = parser.parse_args(argv)
    if args.validate:
        return cmd_validate(args)
    if args.report:
        return cmd_report(args)
    if args.cmd is None:
        return cmd_validate(args)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
