"""
信号规则与信号日志仓储实现（v3.0 DDD infrastructure/signal/repositories.py）

持久化 signal_rule（信号规则定义）和 signal_log（信号触发记录）。
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional

from domains.strategy.signal_combination import (
    FactorCondition,
    ISignalRuleRepository,
    SignalDirection,
    SignalResult,
    SignalRule,
    SignalTemplate,
    BUILTIN_TEMPLATES,
)


class SQLiteSignalRuleRepository(ISignalRuleRepository):
    """SQLite 信号规则仓储"""

    def __init__(self, db_path: str = "data/signals.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS signal_rule (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    template TEXT,
                    conditions TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    cooldown_days INTEGER DEFAULT 3,
                    enabled INTEGER DEFAULT 1,
                    is_builtin INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.commit()

        # 确保内置模板存在
        self._ensure_builtin_templates()

    def _ensure_builtin_templates(self) -> None:
        """初始化内置模板（幂等）"""
        existing = {r.id for r in self.list_rules()}
        for tmpl in BUILTIN_TEMPLATES:
            if tmpl.id not in existing:
                self.save_rule(tmpl)

    def list_rules(self) -> List[SignalRule]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM signal_rule ORDER BY created_at"
            ).fetchall()

        return [self._row_to_rule(r) for r in rows]

    def get_rule(self, rule_id: str) -> Optional[SignalRule]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM signal_rule WHERE id=?", (rule_id,)
            ).fetchone()

        return self._row_to_rule(row) if row else None

    def save_rule(self, rule: SignalRule) -> None:
        conditions_json = json.dumps(
            [
                {
                    "factor_id": c.factor_id,
                    "operator": c.operator,
                    "value": c.value,
                    "params": c.params,
                }
                for c in rule.conditions
            ],
            ensure_ascii=False,
        )

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO signal_rule
                   (id, name, template, conditions, direction, cooldown_days, enabled, is_builtin, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)""",
                (
                    rule.id,
                    rule.name,
                    rule.template.value if isinstance(rule.template, SignalTemplate) else str(rule.template),
                    conditions_json,
                    rule.direction.value if isinstance(rule.direction, SignalDirection) else str(rule.direction),
                    rule.cooldown_days,
                    1 if rule.enabled else 0,
                    1 if rule.is_builtin else 0,
                ),
            )
            conn.commit()

    def delete_rule(self, rule_id: str) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM signal_rule WHERE id=?", (rule_id,))
            conn.commit()

    def _row_to_rule(self, row) -> SignalRule:
        conditions_data = json.loads(row["conditions"])
        conditions = [
            FactorCondition(
                factor_id=c["factor_id"],
                operator=c["operator"],
                value=c["value"],
                params=c.get("params", {}),
            )
            for c in conditions_data
        ]

        return SignalRule(
            id=row["id"],
            name=row["name"],
            template=SignalTemplate(row["template"]) if row["template"] else SignalTemplate.CUSTOM,
            conditions=conditions,
            direction=SignalDirection(row["direction"]),
            cooldown_days=row["cooldown_days"],
            enabled=bool(row["enabled"]),
            is_builtin=bool(row["is_builtin"]),
        )


class SQLiteSignalLogRepository:
    """SQLite 信号日志仓储"""

    def __init__(self, db_path: str = "data/signals.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS signal_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rule_id TEXT NOT NULL,
                    code TEXT NOT NULL,
                    kline_type TEXT NOT NULL,
                    time_key TEXT NOT NULL,
                    trigger_price REAL NOT NULL,
                    direction TEXT NOT NULL,
                    factor_values TEXT,
                    filtered INTEGER DEFAULT 0,
                    filter_reasons TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(rule_id, code, time_key)
                );
                CREATE INDEX IF NOT EXISTS idx_signal_log_code ON signal_log(code);
                CREATE INDEX IF NOT EXISTS idx_signal_log_time ON signal_log(time_key);
            """)
            conn.commit()

    def save_signal(self, signal: SignalResult) -> int:
        with sqlite3.connect(self.db_path) as conn:
            try:
                cur = conn.execute(
                    """INSERT OR IGNORE INTO signal_log
                       (rule_id, code, kline_type, time_key, trigger_price, direction,
                        factor_values, filtered, filter_reasons)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (
                        signal.rule_id,
                        signal.code,
                        signal.kline_type,
                        signal.time_key,
                        signal.trigger_price,
                        signal.direction.value if isinstance(signal.direction, SignalDirection) else str(signal.direction),
                        json.dumps(signal.factor_values, ensure_ascii=False),
                        1 if signal.filtered else 0,
                        json.dumps(signal.filter_reasons, ensure_ascii=False),
                    ),
                )
                conn.commit()
                return cur.lastrowid or 0
            except sqlite3.IntegrityError:
                return 0

    def list_signals(
        self,
        code: Optional[str] = None,
        rule_id: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            query = "SELECT * FROM signal_log WHERE 1=1"
            params: list = []

            if code:
                query += " AND code=?"
                params.append(code)
            if rule_id:
                query += " AND rule_id=?"
                params.append(rule_id)

            query += " ORDER BY created_at DESC LIMIT ?"
            params.append(limit)

            rows = conn.execute(query, params).fetchall()

        return [
            {
                "id": r["id"],
                "rule_id": r["rule_id"],
                "code": r["code"],
                "kline_type": r["kline_type"],
                "time_key": r["time_key"],
                "trigger_price": r["trigger_price"],
                "direction": r["direction"],
                "factor_values": json.loads(r["factor_values"] or "{}"),
                "filtered": bool(r["filtered"]),
                "filter_reasons": json.loads(r["filter_reasons"] or "[]"),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def get_stats(self) -> Dict:
        """信号统计"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            total = conn.execute("SELECT COUNT(*) as cnt FROM signal_log").fetchone()["cnt"]
            filtered = conn.execute(
                "SELECT COUNT(*) as cnt FROM signal_log WHERE filtered=1"
            ).fetchone()["cnt"]
            by_rule = conn.execute(
                "SELECT rule_id, COUNT(*) as cnt FROM signal_log GROUP BY rule_id"
            ).fetchall()
            by_direction = conn.execute(
                "SELECT direction, COUNT(*) as cnt FROM signal_log GROUP BY direction"
            ).fetchall()

        return {
            "total": total,
            "filtered": filtered,
            "passed": total - filtered,
            "by_rule": {r["rule_id"]: r["cnt"] for r in by_rule},
            "by_direction": {r["direction"]: r["cnt"] for r in by_direction},
        }
