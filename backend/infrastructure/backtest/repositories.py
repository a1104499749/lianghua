"""
回测仓储实现（v2.7 DDD infrastructure/backtest/repositories.py）

实现 domains/backtest/repositories.py 的 BacktestRepository 接口。
持久化回测结果（SQLite + JSON 序列化）。
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import List, Optional

from domains.backtest.entities import Backtest, EquityCurve, Trade
from domains.backtest.repositories import BacktestRepository


def _backtest_to_dict(bt: Backtest) -> dict:
    """序列化 Backtest 为 dict（含 trades + equity_curve）"""
    return {
        "strategy_name": bt.strategy_name,
        "code": bt.code,
        "kline_type": bt.kline_type,
        "start_date": bt.start_date,
        "end_date": bt.end_date,
        "initial_capital": bt.initial_capital,
        "final_capital": bt.final_capital,
        "total_return": bt.total_return,
        "annual_return": bt.annual_return,
        "max_drawdown": bt.max_drawdown,
        "sharpe_ratio": bt.sharpe_ratio,
        "sortino_ratio": bt.sortino_ratio,
        "calmar_ratio": bt.calmar_ratio,
        "win_rate": bt.win_rate,
        "total_trades": bt.total_trades,
        "win_trades": bt.win_trades,
        "trades": [t.__dict__ for t in bt.trades],
        "equity_curve": bt.equity_curve.__dict__ if bt.equity_curve else None,
        "metrics": bt.metrics,
    }


def _dict_to_backtest(d: dict) -> Backtest:
    """反序列化 dict 为 Backtest"""
    trades = [Trade(**t) for t in d.get("trades", [])]
    ec = d.get("equity_curve")
    equity_curve = EquityCurve(**ec) if ec else None
    return Backtest(
        strategy_name=d["strategy_name"],
        code=d["code"],
        kline_type=d["kline_type"],
        start_date=d["start_date"],
        end_date=d["end_date"],
        initial_capital=d["initial_capital"],
        final_capital=d["final_capital"],
        total_return=d.get("total_return", 0.0),
        annual_return=d.get("annual_return", 0.0),
        max_drawdown=d.get("max_drawdown", 0.0),
        sharpe_ratio=d.get("sharpe_ratio", 0.0),
        sortino_ratio=d.get("sortino_ratio", 0.0),
        calmar_ratio=d.get("calmar_ratio", 0.0),
        win_rate=d.get("win_rate", 0.0),
        total_trades=d.get("total_trades", 0),
        win_trades=d.get("win_trades", 0),
        trades=trades,
        equity_curve=equity_curve,
        metrics=d.get("metrics", {}),
    )


class SQLiteBacktestRepository:
    """SQLite 回测结果仓储（DDD 纯净）"""

    def __init__(self, db_path: str = "data/backtests.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS backtests (
                    backtest_id TEXT PRIMARY KEY,
                    code TEXT NOT NULL,
                    strategy_name TEXT NOT NULL,
                    kline_type TEXT,
                    payload TEXT NOT NULL,
                    created_at TEXT DEFAULT (datetime('now'))
                );
                CREATE INDEX IF NOT EXISTS idx_backtests_code ON backtests(code);
                CREATE INDEX IF NOT EXISTS idx_backtests_strategy ON backtests(strategy_name);
            """)
            conn.commit()

    def save(self, backtest: Backtest) -> str:
        backtest_id = uuid.uuid4().hex[:16]
        payload = json.dumps(_backtest_to_dict(backtest), ensure_ascii=False, default=str)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO backtests (backtest_id, code, strategy_name, kline_type, payload) "
                "VALUES (?,?,?,?,?)",
                (backtest_id, backtest.code, backtest.strategy_name, backtest.kline_type, payload),
            )
            conn.commit()
        return backtest_id

    def get(self, backtest_id: str) -> Optional[Backtest]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT payload FROM backtests WHERE backtest_id=?", (backtest_id,)
            ).fetchone()
        if row is None:
            return None
        return _dict_to_backtest(json.loads(row["payload"]))

    def list(
        self,
        code: Optional[str] = None,
        strategy_name: Optional[str] = None,
        limit: int = 100,
    ) -> List[Backtest]:
        query = "SELECT payload FROM backtests"
        conditions = []
        params: list = []
        if code is not None:
            conditions.append("code=?")
            params.append(code)
        if strategy_name is not None:
            conditions.append("strategy_name=?")
            params.append(strategy_name)
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(query, params).fetchall()
        return [_dict_to_backtest(json.loads(r["payload"])) for r in rows]

    def delete(self, backtest_id: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                "DELETE FROM backtests WHERE backtest_id=?", (backtest_id,)
            )
            conn.commit()
            return cur.rowcount > 0
