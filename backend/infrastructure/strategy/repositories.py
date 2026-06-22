"""
策略仓储实现（v2.7 DDD infrastructure/strategy/repositories.py）

实现 domains/strategy/repositories.py 的 StrategyRepository 协议。
持久化信号与持仓（SQLite）。

v2.9（2026-06-22）：ABC → Protocol 迁移，移除显式继承（Protocol 结构子类型）。
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import List, Optional

from domains.strategy.entities import Signal, SignalType, Position


class InMemoryStrategyRepository:
    """内存策略仓储（DDD 纯净，用于测试）

    实现 domains.strategy.repositories.StrategyRepository 协议。
    """

    def __init__(self):
        self._signals: List[Signal] = []
        self._positions: List[Position] = []

    def save_signal(self, signal: Signal) -> int:
        self._signals.append(signal)
        return len(self._signals)

    def list_signals(self, code: Optional[str] = None, limit: int = 100) -> List[Signal]:
        if code is None:
            return self._signals[-limit:]
        return [s for s in self._signals if s.code == code][-limit:]

    def save_position(self, position: Position) -> int:
        self._positions.append(position)
        return len(self._positions)

    def list_positions(self) -> List[Position]:
        return list(self._positions)


class SQLiteStrategyRepository:
    """SQLite 策略仓储（DDD 纯净）

    实现 domains.strategy.repositories.StrategyRepository 协议。
    """

    def __init__(self, db_path: str = "data/strategy.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS signals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code TEXT NOT NULL,
                    signal_type TEXT NOT NULL,
                    price REAL NOT NULL,
                    time_key TEXT NOT NULL,
                    strength REAL DEFAULT 1.0,
                    reason TEXT,
                    metadata TEXT
                );
                CREATE TABLE IF NOT EXISTS positions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code TEXT NOT NULL UNIQUE,
                    name TEXT,
                    shares INTEGER NOT NULL,
                    entry_price REAL NOT NULL,
                    entry_date TEXT NOT NULL
                );
            """)
            conn.commit()

    def save_signal(self, signal: Signal) -> int:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                "INSERT INTO signals (code, signal_type, price, time_key, strength, reason, metadata) "
                "VALUES (?,?,?,?,?,?,?)",
                (
                    signal.code, signal.signal_type.value, signal.price,
                    signal.time_key, signal.strength, signal.reason,
                    json.dumps(signal.metadata, ensure_ascii=False, default=str),
                ),
            )
            conn.commit()
            return cur.lastrowid

    def list_signals(self, code: Optional[str] = None, limit: int = 100) -> List[Signal]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            if code is None:
                rows = conn.execute(
                    "SELECT * FROM signals ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM signals WHERE code=? ORDER BY id DESC LIMIT ?",
                    (code, limit),
                ).fetchall()
        return [
            Signal(
                code=r["code"],
                signal_type=SignalType(r["signal_type"]),
                price=r["price"],
                time_key=r["time_key"],
                strength=r["strength"],
                reason=r["reason"] or "",
                metadata=json.loads(r["metadata"] or "{}"),
            )
            for r in rows
        ]

    def save_position(self, position: Position) -> int:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                "INSERT OR REPLACE INTO positions (code, name, shares, entry_price, entry_date) "
                "VALUES (?,?,?,?,?)",
                (
                    position.code, position.name, position.shares,
                    position.entry_price, position.entry_date,
                ),
            )
            conn.commit()
            return cur.lastrowid

    def list_positions(self) -> List[Position]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM positions").fetchall()
        return [
            Position(
                code=r["code"], name=r["name"] or "",
                shares=r["shares"], entry_price=r["entry_price"],
                entry_date=r["entry_date"],
            )
            for r in rows
        ]
