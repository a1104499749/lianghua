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


def _coerce_order_side(raw) -> OrderSide:
    """兼容历史数据中的 'BUY'/'SELL'/'buy'/'sell' 大小写差异

    历史 PDF 导入的成交/订单记录可能存大写值，而 OrderSide 枚举只识别小写。
    此处统一归一化为小写后再转换，转换失败时回退 BUY 并记 warning。
    """
    try:
        return OrderSide(str(raw).strip().lower())
    except ValueError:
        # 旧数据/异常值兜底，避免 '_row_to_*' 抛 ValueError 阻塞整个查询
        import logging
        logging.getLogger(__name__).warning("无法识别的 OrderSide=%r, 兜底为 BUY", raw)
        return OrderSide.BUY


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
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 100,
    ) -> List[Trade]:
        result = self._trades
        if code is not None:
            result = [t for t in result if t.code == code]
        if order_id is not None:
            result = [t for t in result if t.order_id == order_id]
        if start_date is not None:
            result = [t for t in result if (t.timestamp or "") >= start_date]
        if end_date is not None:
            result = [t for t in result if (t.timestamp or "") <= end_date]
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
            side=_coerce_order_side(r["side"]),
            order_type=OrderType(str(r["order_type"]).lower()),
            shares=r["shares"],
            price=r["price"],
            time_key=r["time_key"],
            status=OrderStatus(str(r["status"]).lower()),
            filled_shares=r["filled_shares"],
            avg_filled_price=r["avg_filled_price"],
            commission=r["commission"],
            stamp_tax=r["stamp_tax"],
        )


class SQLitePositionRepository:
    """SQLite 持仓仓储（v2.7 Phase B3）"""

    def __init__(self, db_path: str = "data/portfolio.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS positions (
                    code TEXT PRIMARY KEY,
                    name TEXT NOT NULL DEFAULT '',
                    shares INTEGER NOT NULL,
                    entry_price REAL NOT NULL,
                    entry_date TEXT NOT NULL,
                    current_price REAL DEFAULT 0.0,
                    highest_price REAL DEFAULT 0.0,
                    lowest_price REAL DEFAULT 0.0,
                    holding_days INTEGER DEFAULT 0,
                    realized_pnl REAL DEFAULT 0.0,
                    unrealized_pnl REAL DEFAULT 0.0,
                    unrealized_pnl_pct REAL DEFAULT 0.0,
                    available_shares INTEGER DEFAULT 0,
                    side TEXT NOT NULL DEFAULT 'buy'
                );
                CREATE INDEX IF NOT EXISTS idx_positions_code ON positions(code);
            """)
            conn.commit()

    def save(self, position: Position) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO positions "
                "(code, name, shares, entry_price, entry_date, current_price, "
                "highest_price, lowest_price, holding_days, realized_pnl, "
                "unrealized_pnl, unrealized_pnl_pct, available_shares, side) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    position.code, position.name, position.shares,
                    position.entry_price, position.entry_date,
                    position.current_price, position.highest_price,
                    position.lowest_price, position.holding_days,
                    position.realized_pnl, position.unrealized_pnl,
                    position.unrealized_pnl_pct, position.available_shares,
                    position.side.value,
                ),
            )
            conn.commit()

    def get(self, code: str) -> Optional[Position]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM positions WHERE code=?", (code,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_position(row)

    def list(self) -> List[Position]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM positions ORDER BY code").fetchall()
        return [self._row_to_position(r) for r in rows]

    def update(self, position: Position) -> None:
        self.save(position)

    def delete(self, code: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute("DELETE FROM positions WHERE code=?", (code,))
            conn.commit()
            return cur.rowcount > 0

    @staticmethod
    def _row_to_position(r: sqlite3.Row) -> Position:
        return Position(
            code=r["code"],
            name=r["name"],
            shares=r["shares"],
            entry_price=r["entry_price"],
            entry_date=r["entry_date"],
            current_price=r["current_price"],
            highest_price=r["highest_price"],
            lowest_price=r["lowest_price"],
            holding_days=r["holding_days"],
            realized_pnl=r["realized_pnl"],
            unrealized_pnl=r["unrealized_pnl"],
            unrealized_pnl_pct=r["unrealized_pnl_pct"],
            available_shares=r["available_shares"],
            side=OrderSide(r["side"]),
        )


class SQLiteTradeRepository:
    """SQLite 成交记录仓储（v2.7 Phase B3）"""

    def __init__(self, db_path: str = "data/portfolio.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS trades (
                    trade_id TEXT PRIMARY KEY,
                    order_id TEXT NOT NULL,
                    code TEXT NOT NULL,
                    side TEXT NOT NULL,
                    price REAL NOT NULL,
                    shares INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    commission REAL DEFAULT 0.0,
                    stamp_tax REAL DEFAULT 0.0,
                    transfer_fee REAL DEFAULT 0.0,
                    cash_flow REAL DEFAULT 0.0,
                    name TEXT DEFAULT '',
                    business_type TEXT DEFAULT '',
                    settle_date TEXT DEFAULT '',
                    amount REAL DEFAULT 0.0,
                    other_fee REAL DEFAULT 0.0,
                    source_pdf TEXT DEFAULT ''
                );
            """)
            # 兼容升级：老表缺少新字段时逐个追加
            self._upgrade_schema(conn)
            # 字段补齐后再创建索引，避免老表缺少 settle_date 时报错
            conn.executescript("""
                CREATE INDEX IF NOT EXISTS idx_trades_code ON trades(code);
                CREATE INDEX IF NOT EXISTS idx_trades_order_id ON trades(order_id);
                CREATE INDEX IF NOT EXISTS idx_trades_timestamp ON trades(timestamp);
                CREATE INDEX IF NOT EXISTS idx_trades_settle_date ON trades(settle_date);
            """)
            conn.commit()

    @staticmethod
    def _upgrade_schema(conn: sqlite3.Connection) -> None:
        existing = {col[1] for col in conn.execute("PRAGMA table_info(trades)").fetchall()}
        upgrades = [
            ("name", "TEXT DEFAULT ''"),
            ("business_type", "TEXT DEFAULT ''"),
            ("settle_date", "TEXT DEFAULT ''"),
            ("amount", "REAL DEFAULT 0.0"),
            ("other_fee", "REAL DEFAULT 0.0"),
            ("source_pdf", "TEXT DEFAULT ''"),
        ]
        for col, dtype in upgrades:
            if col not in existing:
                try:
                    conn.execute(f"ALTER TABLE trades ADD COLUMN {col} {dtype}")
                except sqlite3.OperationalError:
                    pass

    def save(self, trade: Trade) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO trades "
                "(trade_id, order_id, code, side, price, shares, timestamp, "
                "commission, stamp_tax, transfer_fee, cash_flow, name, "
                "business_type, settle_date, amount, other_fee, source_pdf) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    trade.trade_id, trade.order_id, trade.code,
                    trade.side.value, trade.price, trade.shares,
                    trade.timestamp, trade.commission, trade.stamp_tax,
                    trade.transfer_fee, trade.cash_flow, trade.name,
                    trade.business_type, trade.settle_date, trade.amount,
                    trade.other_fee, trade.source_pdf,
                ),
            )
            conn.commit()

    def list(
        self,
        code: Optional[str] = None,
        order_id: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 100,
    ) -> List[Trade]:
        query = "SELECT * FROM trades"
        conditions = []
        params: list = []
        if code is not None:
            conditions.append("code=?")
            params.append(code)
        if order_id is not None:
            conditions.append("order_id=?")
            params.append(order_id)
        if start_date is not None:
            conditions.append("timestamp>=?")
            params.append(start_date)
        if end_date is not None:
            conditions.append("timestamp<=?")
            params.append(end_date)
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_trade(r) for r in rows]

    @staticmethod
    def _row_to_trade(r: sqlite3.Row) -> Trade:
        return Trade(
            trade_id=r["trade_id"],
            order_id=r["order_id"],
            code=r["code"],
            side=_coerce_order_side(r["side"]),
            price=r["price"],
            shares=int(r["shares"]),
            timestamp=r["timestamp"],
            commission=r["commission"],
            stamp_tax=r["stamp_tax"],
            transfer_fee=r["transfer_fee"],
            cash_flow=r["cash_flow"],
            name=r["name"] if "name" in r.keys() else "",
            business_type=r["business_type"] if "business_type" in r.keys() else "",
            settle_date=r["settle_date"] if "settle_date" in r.keys() else "",
            amount=r["amount"] if "amount" in r.keys() else 0.0,
            other_fee=r["other_fee"] if "other_fee" in r.keys() else 0.0,
            source_pdf=r["source_pdf"] if "source_pdf" in r.keys() else "",
        )


class SQLiteCashRepository:
    """SQLite 资金账户仓储（v2.7 Phase B3）

    单行表：id=1 存储 Cash 快照。
    """

    def __init__(self, db_path: str = "data/portfolio.db", initial_cash: float = 1_000_000):
        self.db_path = db_path
        self.initial_cash = initial_cash
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS cash (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    available REAL NOT NULL,
                    frozen REAL NOT NULL,
                    total REAL NOT NULL,
                    updated_at TEXT DEFAULT (datetime('now'))
                );
            """)
            # 首次初始化：插入默认行
            cur = conn.execute("SELECT COUNT(*) FROM cash")
            if cur.fetchone()[0] == 0:
                conn.execute(
                    "INSERT INTO cash (id, available, frozen, total) VALUES (1, ?, 0, ?)",
                    (self.initial_cash, self.initial_cash),
                )
            conn.commit()

    def load(self) -> Cash:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM cash WHERE id=1").fetchone()
        if row is None:
            # 兜底（不应发生，_init_schema 已插入）
            return Cash(available=self.initial_cash, frozen=0.0, total=self.initial_cash)
        return Cash(
            available=row["available"],
            frozen=row["frozen"],
            total=row["total"],
        )

    def save(self, cash: Cash) -> None:
        cash._sync_total()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE cash SET available=?, frozen=?, total=?, updated_at=datetime('now') WHERE id=1",
                (cash.available, cash.frozen, cash.total),
            )
            conn.commit()
