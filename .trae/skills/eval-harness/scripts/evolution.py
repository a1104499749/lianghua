"""evolution.py — self-evolution tracker（v1.1 · 2026-06-21）

设计原则（OpenAI / MLflow / Trae 三方参考）：
- 增量（append-only）：所有版本变更都 append 到 JSON 历史
- 回溯（rollback）：只更新 current 指针，不删除 history
- 不中断：运行时 eval-harness 跑一次，失败才触发 bump
- 增量学习：refine_log.jsonl 记录每次尝试 + rationale
- 安全边界：protected-skills.txt 中的 skill 需人工 review
- KPI 趋势：5 次循环成功率、版本演进轨迹可追溯

用法：
    # Skill 版本管理
    python evolution.py bump <skill> --reason "x"
    python evolution.py show <skill>
    python evolution.py rollback <skill> --to 1.0
    python evolution.py diff <skill> 1.0 1.1

    # Rule 版本管理（v1.1 新增）
    python evolution.py bump-rule <rule_id> --reason "x"

    # 增量变更追踪（v1.1 新增）
    python evolution.py delta <skill>            # 对比 SKILL.md vs 上次 hash
    python evolution.py snapshot <skill>         # 保存当前 SKILL.md hash

    # Refine 闭环日志（v1.1 新增）
    python evolution.py log-refine <skill> --attempt N --status pass|fail --rationale "x"

    # KPI 报告（v1.1 新增）
    python evolution.py kpi                       # 整体 KPI 报告
    python evolution.py kpi --skill <name>        # 单个 skill 趋势
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

# 强制 UTF-8 输出
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass

EVOLUTION_DIR = Path(__file__).parent.parent / "evolution"
SKILL_VERSIONS = EVOLUTION_DIR / "skill_versions.json"
RULE_VERSIONS = EVOLUTION_DIR / "rule_versions.json"
PROTECTED_FILE = EVOLUTION_DIR / "protected-skills.txt"
REFINE_LOG = EVOLUTION_DIR / "refine_log.jsonl"
SNAPSHOT_FILE = EVOLUTION_DIR / "skill_snapshots.json"
RULES_DIR = Path(__file__).parent.parent.parent.parent / "rules"
SKILLS_DIR = Path(__file__).parent.parent.parent


# ────────────────────────────────────────────────────────────────────
# 基础工具
# ────────────────────────────────────────────────────────────────────

def _now() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat()


def _ensure_dirs() -> None:
    EVOLUTION_DIR.mkdir(parents=True, exist_ok=True)


def _read_json(path: Path, default: dict) -> dict:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# ────────────────────────────────────────────────────────────────────
# 加载 / 保存
# ────────────────────────────────────────────────────────────────────

def load_versions(kind: str) -> dict[str, Any]:
    """加载 skill_versions.json 或 rule_versions.json。"""
    _ensure_dirs()
    f = SKILL_VERSIONS if kind == "skill" else RULE_VERSIONS
    return _read_json(f, {"_schema": "v1.0", "items": {}})


def save_versions(kind: str, data: dict[str, Any]) -> None:
    _ensure_dirs()
    f = SKILL_VERSIONS if kind == "skill" else RULE_VERSIONS
    _write_json(f, data)


def is_protected(name: str) -> bool:
    """关键 skill 需人工 review。

    解析 protected-skills.txt：
    - 跳过空行和以 # 开头的注释
    - 接受格式：`skill_name` 或 `- skill_name : 说明`
    """
    if not PROTECTED_FILE.exists():
        return False
    for line in PROTECTED_FILE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        # 去除 `- ` 前缀和 `: 说明` 后缀
        if s.startswith("-"):
            s = s[1:].strip()
        if ":" in s:
            s = s.split(":", 1)[0].strip()
        if s == name:
            return True
    return False


def _file_hash(path: Path) -> str:
    """SHA256 短哈希（前 12 位）。"""
    if not path.exists():
        return ""
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()[:12]


# ────────────────────────────────────────────────────────────────────
# Skill 版本管理
# ────────────────────────────────────────────────────────────────────

def bump(skill: str, reason: str) -> dict[str, Any]:
    """Bump skill 版本号（minor +1）。

    增量语义：append 一条 history 记录，current 指向新版本。
    不删除旧版本 → 永远可回滚。
    """
    if is_protected(skill):
        print(f"[WARN] {skill} 在 protected-skills.txt 中，需人工 review 后 bump")
        return {"skipped": True, "reason": "protected"}

    data = load_versions("skill")
    items = data.setdefault("items", {})
    current = items.get(skill, {"current": "1.0", "history": []})

    major, minor = map(int, current["current"].split("."))
    new_version = f"{major}.{minor + 1}"

    history = current.get("history", [])
    history.append({
        "version": current["current"],
        "ts": _now(),
        "reason": "initial" if not history else reason,
    })
    items[skill] = {
        "current": new_version,
        "history": history,
        "updated_at": _now(),
    }
    save_versions("skill", data)
    return {"skill": skill, "from": current["current"], "to": new_version, "reason": reason}


def rollback(skill: str, to: str) -> dict[str, Any]:
    """回滚到指定版本（不改 history）。"""
    data = load_versions("skill")
    items = data.setdefault("items", {})
    current = items.get(skill)
    if not current:
        return {"error": f"skill 不存在: {skill}"}
    if to not in [h["version"] for h in current.get("history", [])] and to != "1.0":
        return {"error": f"版本不存在: {to}"}
    old_current = current["current"]
    current["current"] = to
    current["rolled_back_at"] = _now()
    save_versions("skill", data)
    return {"skill": skill, "from": old_current, "to": to}


def show(skill: str) -> dict[str, Any]:
    """查看版本历史。"""
    data = load_versions("skill")
    item = data.get("items", {}).get(skill)
    if not item:
        return {"skill": skill, "current": "1.0", "history": []}
    return {"skill": skill, **item}


def diff(skill: str, v1: str, v2: str) -> dict[str, Any]:
    """对比 2 个版本（当前实现：返回 metadata 对比，未来加 SKILL.md 文本 diff）。"""
    data = load_versions("skill")
    item = data.get("items", {}).get(skill)
    if not item:
        return {"error": f"skill 不存在: {skill}"}
    return {
        "skill": skill,
        "from": v1,
        "to": v2,
        "current": item["current"],
        "note": "未来增强: 文本 diff 需 git history",
    }


def list_skills() -> list[dict[str, Any]]:
    """列出所有已注册 skill 的版本信息。"""
    data = load_versions("skill")
    items = data.get("items", {})
    return [
        {
            "skill": name,
            "current": info["current"],
            "history_count": len(info.get("history", [])),
            "updated_at": info.get("updated_at", ""),
            "protected": is_protected(name),
        }
        for name, info in sorted(items.items())
    ]


# ────────────────────────────────────────────────────────────────────
# Rule 版本管理（v1.1 新增）
# ────────────────────────────────────────────────────────────────────

def bump_rule(rule_id: str, reason: str) -> dict[str, Any]:
    """Bump rule 版本号（patch +1，因为 rule 改动通常较小）。

    规则名格式：NN-rule-name.md（如 01-backend.md）
    """
    data = load_versions("rule")
    items = data.setdefault("items", {})
    current = items.get(rule_id, {"current": "1.0.0", "history": []})

    parts = current["current"].split(".")
    while len(parts) < 3:
        parts.append("0")
    major, minor, patch = int(parts[0]), int(parts[1]), int(parts[2])
    new_version = f"{major}.{minor}.{patch + 1}"

    history = current.get("history", [])
    history.append({
        "version": current["current"],
        "ts": _now(),
        "reason": "initial" if not history else reason,
    })
    items[rule_id] = {
        "current": new_version,
        "history": history,
        "updated_at": _now(),
    }
    save_versions("rule", data)
    return {"rule": rule_id, "from": current["current"], "to": new_version, "reason": reason}


def list_rules() -> list[dict[str, Any]]:
    """列出所有已注册 rule 的版本信息。"""
    data = load_versions("rule")
    items = data.get("items", {})
    return [
        {
            "rule": name,
            "current": info["current"],
            "history_count": len(info.get("history", [])),
            "updated_at": info.get("updated_at", ""),
        }
        for name, info in sorted(items.items())
    ]


# ────────────────────────────────────────────────────────────────────
# 增量变更追踪（v1.1 新增）
# ────────────────────────────────────────────────────────────────────

def _skill_md_path(skill: str) -> Path:
    return SKILLS_DIR / skill / "SKILL.md"


def snapshot(skill: str) -> dict[str, Any]:
    """保存当前 SKILL.md 的内容哈希，用于下次 delta 对比。"""
    path = _skill_md_path(skill)
    if not path.exists():
        return {"error": f"SKILL.md 不存在: {path}"}

    data = _read_json(SNAPSHOT_FILE, {"_schema": "v1.0", "items": {}})
    items = data.setdefault("items", {})
    items[skill] = {
        "hash": _file_hash(path),
        "ts": _now(),
        "size": path.stat().st_size,
    }
    _write_json(SNAPSHOT_FILE, data)
    return {"skill": skill, **items[skill]}


def delta(skill: str) -> dict[str, Any]:
    """对比当前 SKILL.md 与上次 snapshot 的哈希。"""
    path = _skill_md_path(skill)
    if not path.exists():
        return {"error": f"SKILL.md 不存在: {path}"}

    data = _read_json(SNAPSHOT_FILE, {"_schema": "v1.0", "items": {}})
    items = data.setdefault("items", {})
    prev = items.get(skill)
    cur_hash = _file_hash(path)
    cur_size = path.stat().st_size

    if not prev:
        return {
            "skill": skill,
            "status": "no_baseline",
            "current_hash": cur_hash,
            "current_size": cur_size,
            "note": "首次查询，已自动 snapshot",
        }

    changed = prev["hash"] != cur_hash
    size_delta = cur_size - prev.get("size", 0)
    return {
        "skill": skill,
        "status": "changed" if changed else "unchanged",
        "prev_hash": prev["hash"],
        "prev_ts": prev["ts"],
        "current_hash": cur_hash,
        "current_size": cur_size,
        "size_delta": size_delta,
    }


# ────────────────────────────────────────────────────────────────────
# Refine 闭环日志（v1.1 新增）
# ────────────────────────────────────────────────────────────────────

def log_refine(skill: str, attempt: int, status: str, rationale: str) -> dict[str, Any]:
    """追加一条 refine 尝试记录到 refine_log.jsonl。

    这是 Trace-Judge-Refine 闭环的关键存档：
    - 每次 AI 修改 SKILL.md 后调用 → 记录尝试 N
    - judge 跑完调用 → 记录 pass/fail + rationale
    - 5 次仍 fail → 触发 escalate human
    """
    _ensure_dirs()
    entry = {
        "ts": _now(),
        "skill": skill,
        "attempt": attempt,
        "status": status,  # pass | fail | escalate
        "rationale": rationale,
    }
    with REFINE_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def tail_refine(limit: int = 20, skill: str | None = None) -> list[dict[str, Any]]:
    """读取最近 N 条 refine 记录（按时间倒序）。"""
    if not REFINE_LOG.exists():
        return []
    lines = REFINE_LOG.read_text(encoding="utf-8").splitlines()
    entries: list[dict[str, Any]] = []
    for line in lines:
        try:
            entry = json.loads(line)
            if skill and entry.get("skill") != skill:
                continue
            entries.append(entry)
        except json.JSONDecodeError:
            continue
    return list(reversed(entries))[:limit]


def refine_stats(skill: str | None = None) -> dict[str, Any]:
    """统计 refine 成功率。"""
    entries = tail_refine(limit=10_000, skill=skill)
    if not entries:
        return {"total": 0, "pass": 0, "fail": 0, "escalate": 0, "pass_rate": 0.0}
    pass_n = sum(1 for e in entries if e["status"] == "pass")
    fail_n = sum(1 for e in entries if e["status"] == "fail")
    esc_n = sum(1 for e in entries if e["status"] == "escalate")
    return {
        "total": len(entries),
        "pass": pass_n,
        "fail": fail_n,
        "escalate": esc_n,
        "pass_rate": pass_n / len(entries) if entries else 0.0,
    }


# ────────────────────────────────────────────────────────────────────
# KPI 报告（v1.1 新增）
# ────────────────────────────────────────────────────────────────────

def kpi_report(skill: str | None = None) -> dict[str, Any]:
    """生成 self-evolution KPI 报告。

    关键指标：
    - 已注册 skill 数 / protected 数
    - 已注册 rule 数
    - total history entries（append-only log 体积）
    - refine 总尝试数 / pass rate / escalate 次数
    - 当前 snapshot 覆盖率（有 hash baseline 的 skill 数）
    """
    skills = list_skills()
    rules = list_rules()
    refine = refine_stats(skill)

    snap_data = _read_json(SNAPSHOT_FILE, {"_schema": "v1.0", "items": {}})
    snap_count = len(snap_data.get("items", {}))

    total_history = sum(s["history_count"] for s in skills) + sum(
        r["history_count"] for r in rules
    )
    protected_count = sum(1 for s in skills if s["protected"])

    # 最近 5 次 bump（跨所有 skill）
    skill_data = load_versions("skill")
    recent_bumps: list[dict[str, Any]] = []
    for name, info in skill_data.get("items", {}).items():
        for h in info.get("history", []):
            recent_bumps.append({"skill": name, **h})
    recent_bumps.sort(key=lambda x: x.get("ts", ""), reverse=True)
    recent_bumps = recent_bumps[:5]

    return {
        "skills_total": len(skills),
        "skills_protected": protected_count,
        "rules_total": len(rules),
        "snapshots_total": snap_count,
        "history_entries": total_history,
        "refine": refine,
        "recent_bumps": recent_bumps,
        "kpi_status": (
            "✅" if (len(skills) > 0 and refine.get("pass_rate", 0) >= 0.7)
            else "⚠️" if len(skills) > 0
            else "❌"
        ),
    }


# ────────────────────────────────────────────────────────────────────
# CLI
# ────────────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="evolution", description="self-evolution tracker")
    sub = parser.add_subparsers(dest="cmd")

    # 旧：show / bump / rollback / diff
    p_show = sub.add_parser("show", help="查看 skill 版本历史")
    p_show.add_argument("skill")

    p_bump = sub.add_parser("bump", help="bump skill 版本号")
    p_bump.add_argument("skill")
    p_bump.add_argument("--reason", required=True)

    p_rb = sub.add_parser("rollback", help="回滚 skill 版本")
    p_rb.add_argument("skill")
    p_rb.add_argument("--to", required=True)

    p_diff = sub.add_parser("diff", help="对比 2 个 skill 版本")
    p_diff.add_argument("skill")
    p_diff.add_argument("v1")
    p_diff.add_argument("v2")

    p_ls = sub.add_parser("list", help="列出所有 skill/rule")
    p_ls.add_argument("--kind", choices=["skill", "rule", "all"], default="all")

    # v1.1 新增
    p_br = sub.add_parser("bump-rule", help="bump rule 版本号")
    p_br.add_argument("rule_id")
    p_br.add_argument("--reason", required=True)

    p_snap = sub.add_parser("snapshot", help="保存 SKILL.md 哈希 baseline")
    p_snap.add_argument("skill")

    p_delta = sub.add_parser("delta", help="对比 SKILL.md 与上次 snapshot")
    p_delta.add_argument("skill")

    p_lr = sub.add_parser("log-refine", help="追加 refine 尝试记录")
    p_lr.add_argument("skill")
    p_lr.add_argument("--attempt", type=int, required=True)
    p_lr.add_argument("--status", choices=["pass", "fail", "escalate"], required=True)
    p_lr.add_argument("--rationale", required=True)

    p_tr = sub.add_parser("tail-refine", help="查看最近 refine 记录")
    p_tr.add_argument("--limit", type=int, default=20)
    p_tr.add_argument("--skill", default=None)

    p_kpi = sub.add_parser("kpi", help="self-evolution KPI 报告")
    p_kpi.add_argument("--skill", default=None)

    args = parser.parse_args(argv)

    if args.cmd == "show":
        print(json.dumps(show(args.skill), ensure_ascii=False, indent=2))
    elif args.cmd == "bump":
        print(json.dumps(bump(args.skill, args.reason), ensure_ascii=False, indent=2))
    elif args.cmd == "rollback":
        print(json.dumps(rollback(args.skill, args.to), ensure_ascii=False, indent=2))
    elif args.cmd == "diff":
        print(json.dumps(diff(args.skill, args.v1, args.v2), ensure_ascii=False, indent=2))
    elif args.cmd == "list":
        if args.kind in ("skill", "all"):
            print(json.dumps(list_skills(), ensure_ascii=False, indent=2))
        if args.kind in ("rule", "all"):
            print(json.dumps(list_rules(), ensure_ascii=False, indent=2))
    elif args.cmd == "bump-rule":
        print(json.dumps(bump_rule(args.rule_id, args.reason), ensure_ascii=False, indent=2))
    elif args.cmd == "snapshot":
        print(json.dumps(snapshot(args.skill), ensure_ascii=False, indent=2))
    elif args.cmd == "delta":
        print(json.dumps(delta(args.skill), ensure_ascii=False, indent=2))
    elif args.cmd == "log-refine":
        print(json.dumps(log_refine(args.skill, args.attempt, args.status, args.rationale),
                         ensure_ascii=False, indent=2))
    elif args.cmd == "tail-refine":
        print(json.dumps(tail_refine(args.limit, args.skill), ensure_ascii=False, indent=2))
    elif args.cmd == "kpi":
        print(json.dumps(kpi_report(args.skill), ensure_ascii=False, indent=2))
    else:
        parser.print_help()
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
