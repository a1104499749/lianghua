"""
告警 SQLite 仓储实现（v2.5 DDD infrastructure/alert/repositories.py）

v2.9（2026-06-22）：ABC → Protocol 迁移，移除显式继承（Protocol 结构子类型）。
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import List, Optional

from domains.alert.entities import AlertRule, AlertEvent, AlertSeverity


class InMemoryAlertRepository:
    """内存告警仓储（DDD 纯净）

    实现 domains.alert.repositories.AlertRepository 协议。
    """

    def __init__(self):
        self._rules: List[AlertRule] = []
        self._events: List[AlertEvent] = []
        self._next_rule_id = 1
        self._next_event_id = 1

    def save_rule(self, rule: AlertRule) -> int:
        if rule.rule_id is None:
            rule.rule_id = self._next_rule_id
            self._next_rule_id += 1
        self._rules.append(rule)
        return rule.rule_id

    def get_rules(self, code: Optional[str] = None) -> List[AlertRule]:
        if code is None:
            return list(self._rules)
        return [r for r in self._rules if r.code == code]

    def save_event(self, event: AlertEvent) -> int:
        eid = self._next_event_id
        self._next_event_id += 1
        self._events.append(event)
        return eid

    def list_events(self, code: Optional[str] = None, limit: int = 100) -> List[AlertEvent]:
        if code is None:
            return self._events[-limit:]
        return [e for e in self._events if e.code == code][-limit:]


class SQLiteAlertRepository:
    """SQLite 告警仓储（DDD 纯净）

    实现 domains.alert.repositories.AlertRepository 协议。
    """

    def __init__(self, db_path: str = "data/alerts.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self):
        conn = sqlite3.connect(self.db_path)
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS alert_rules (
                    rule_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code TEXT NOT NULL,
                    name TEXT NOT NULL,
                    conditions TEXT,
                    logic TEXT DEFAULT 'AND',
                    severity TEXT DEFAULT 'warning',
                    enabled INTEGER DEFAULT 1,
                    period TEXT DEFAULT 'day',
                    description TEXT,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS alert_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rule_id INTEGER NOT NULL,
                    code TEXT NOT NULL,
                    trigger_data TEXT,
                    severity TEXT DEFAULT 'warning',
                    triggered_at TEXT
                );
            """)
            conn.commit()
        finally:
            conn.close()

    def save_rule(self, rule: AlertRule) -> int:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                "INSERT INTO alert_rules (code, name, conditions, logic, severity, enabled, period, description, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    rule.code, rule.name,
                    json.dumps(rule.conditions, ensure_ascii=False),
                    rule.logic, rule.severity.value,
                    int(rule.enabled), rule.period, rule.description, rule.created_at,
                ),
            )
            conn.commit()
            return cur.lastrowid

    def get_rules(self, code: Optional[str] = None) -> List[AlertRule]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            if code is None:
                rows = conn.execute("SELECT * FROM alert_rules").fetchall()
            else:
                rows = conn.execute("SELECT * FROM alert_rules WHERE code=?", (code,)).fetchall()
        return [
            AlertRule(
                name=r["name"], code=r["code"],
                conditions=json.loads(r["conditions"] or "[]"),
                logic=r["logic"], severity=AlertSeverity(r["severity"]),
                enabled=bool(r["enabled"]), period=r["period"],
                description=r["description"] or "",
                rule_id=r["rule_id"], created_at=r["created_at"],
            )
            for r in rows
        ]

    def save_event(self, event: AlertEvent) -> int:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                "INSERT INTO alert_events (rule_id, code, trigger_data, severity, triggered_at) VALUES (?,?,?,?,?)",
                (
                    event.rule_id, event.code,
                    json.dumps(event.trigger_data, ensure_ascii=False, default=str),
                    event.severity.value, event.triggered_at,
                ),
            )
            conn.commit()
            return cur.lastrowid

    def list_events(self, code: Optional[str] = None, limit: int = 100) -> List[AlertEvent]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            if code is None:
                rows = conn.execute(
                    "SELECT * FROM alert_events ORDER BY event_id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM alert_events WHERE code=? ORDER BY event_id DESC LIMIT ?",
                    (code, limit),
                ).fetchall()
        return [
            AlertEvent(
                rule_id=r["rule_id"], rule_name="", code=r["code"],
                trigger_data=json.loads(r["trigger_data"] or "{}"),
                severity=AlertSeverity(r["severity"]),
                triggered_at=r["triggered_at"],
            )
            for r in rows
        ]
