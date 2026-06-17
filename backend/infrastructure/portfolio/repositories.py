"""
portfolio 仓储实现（v2.7 DDD infrastructure/portfolio/repositories.py）

实现 domains/portfolio/repositories.py 的 4 个 Protocol：
- OrderRepository / PositionRepository / TradeRepository / CashRepository

持久化订单/持仓/成交/资金（SQLite）。
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import List, Optional

from domains.portfolio.entities import (
    Order, Position, Trade, Cash,
    OrderSide, OrderType, OrderStatus,
)


class InMemoryOrderRepository:
    """内存订单仓储（测试用）"""

    def __init__(self):
        self._orders: dict[str, Order] = {}

    def save(self, order: Order) -> None:
        self._orders[order.order_id] = order

    def get(self, order_id: str) -> Optional[Order]:
        return self._orders.get(order_id)

    def list(
        self,
        code: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> List[Order]:
        result = list(self._orders.values())
        if code is not None:
            result = [o for o in result if o.code == code]
        if status is not None:
            result = [o for o in result if o.status.value == status]
        return result[-limit:]

    def update(self, order: Order) -> None:
        self._orders[order.order_id] = order

    def delete(self, order_id: str) -> bool:
        return self._orders.pop(order_id, None) is not None


class InMemoryPositionRepository:
    """内存持仓仓储（测试用）"""

    def __init__(self):
        self._positions: dict[str, Position] = {}

    def save(self, position: Position) -> None:
        self._positions[position.code] = position

    def get(self, code: str) -> Optional[Position]:
        return self._positions.get(code)

    def list(self) -> List[Position]:
        return list(self._positions.values())

    def update(self, position: Position) -> None:
        self._positions[position.code] = position

    def delete(self, code: str) -> bool:
        return self._positions.pop(code, None) is not None


class InMemoryTradeRepository:
    """内存成交仓储（测试用）"""

    def __init__(self):
        self._trades: List[Trade] = []

    def save(self, trade: Trade) -> None:
        self._trades.append(trade)

    def list(
        self,
        code: Optional[str] = None,
        order_id: Optional[str] = None,
        limit: int = 100,
    ) -> List[Trade]:
        result = self._trades
        if code is not None:
            result = [t for t in result if t.code == code]
        if order_id is not None:
            result = [t for t in result if t.order_id == order_id]
        return result[-limit:]


class InMemoryCashRepository:
    """内存资金仓储（测试用）"""

    def __init__(self, initial_cash: float = 1_000_000):
        self._cash = Cash(available=initial_cash, frozen=0.0, total=initial_cash)

    def load(self) -> Cash:
        return self._cash

    def save(self, cash: Cash) -> None:
        self._cash = cash


class SQLiteOrderRepository:
    """SQLite 订单仓储"""

    def __init__(self, db_path: str = "data/portfolio.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS orders (
                    order_id TEXT PRIMARY KEY,
                    code TEXT NOT NULL,
                    side TEXT NOT NULL,
                    order_type TEXT NOT NULL,
                    shares INTEGER NOT NULL,
                    price REAL NOT NULL,
                    time_key TEXT NOT NULL,
                    status TEXT NOT NULL,
                    filled_shares INTEGER DEFAULT 0,
                    avg_filled_price REAL DEFAULT 0.0,
                    commission REAL DEFAULT 0.0,
                    stamp_tax REAL DEFAULT 0.0,
                    created_at TEXT DEFAULT (datetime('now'))
                );
                CREATE INDEX IF NOT EXISTS idx_orders_code ON orders(code);
                CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
            """)
            conn.commit()

    def save(self, order: Order) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO orders "
                "(order_id, code, side, order_type, shares, price, time_key, status, "
                "filled_shares, avg_filled_price, commission, stamp_tax) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    order.order_id, order.code, order.side.value,
                    order.order_type.value, order.shares, order.price,
                    order.time_key, order.status.value,
                    order.filled_shares, order.avg_filled_price,
                    order.commission, order.stamp_tax,
                ),
            )
            conn.commit()

    def get(self, order_id: str) -> Optional[Order]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM orders WHERE order_id=?", (order_id,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_order(row)

    def list(
        self,
        code: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> List[Order]:
        query = "SELECT * FROM orders"
        conditions = []
        params: list = []
        if code is not None:
            conditions.append("code=?")
            params.append(code)
        if status is not None:
            conditions.append("status=?")
            params.append(status)
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_order(r) for r in rows]

    def update(self, order: Order) -> None:
        self.save(order)

    def delete(self, order_id: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute("DELETE FROM orders WHERE order_id=?", (order_id,))
            conn.commit()
            return cur.rowcount > 0

    @staticmethod
    def _row_to_order(r: sqlite3.Row) -> Order:
        return Order(
            order_id=r["order_id"],
            code=r["code"],
            side=OrderSide(r["side"]),
            order_type=OrderType(r["order_type"]),
            shares=r["shares"],
            price=r["price"],
            time_key=r["time_key"],
            status=OrderStatus(r["status"]),
            filled_shares=r["filled_shares"],
            avg_filled_price=r["avg_filled_price"],
            commission=r["commission"],
            stamp_tax=r["stamp_tax"],
        )
