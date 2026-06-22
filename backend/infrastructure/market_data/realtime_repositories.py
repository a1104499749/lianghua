"""
实时市场数据 SQLite 仓储实现(v2.1 方式 C)

实现 RealtimeMarketDataRepository 协议。
- 与历史 K 线表隔离,单独表 realtime_ticks / realtime_kline
- WAL 模式,单写者 + 批量写入

v2.9（2026-06-22）：ABC → Protocol 迁移，移除显式继承（Protocol 结构子类型）。
"""
from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path
from typing import List, Optional

from domains.market_data.entities import RealtimeKline, RealtimeTick, RealtimeOrderBook

logger = logging.getLogger(__name__)


class SQLiteRealtimeMarketDataRepository:
    """实时市场数据 SQLite 仓储

    实现 domains.market_data.repositories.RealtimeMarketDataRepository 协议。
    """

    def __init__(self, db_path: str = "data/quant_cache.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS realtime_ticks (
                    code TEXT NOT NULL,
                    ts INTEGER NOT NULL,
                    last_price REAL NOT NULL,
                    volume INTEGER NOT NULL,
                    turnover REAL NOT NULL DEFAULT 0.0,
                    direction TEXT,
                    open_price REAL DEFAULT 0.0,
                    high_price REAL DEFAULT 0.0,
                    low_price REAL DEFAULT 0.0,
                    prev_close REAL DEFAULT 0.0,
                    subtype TEXT DEFAULT 'QUOTE',
                    raw_json TEXT,
                    PRIMARY KEY (code, ts)
                ) WITHOUT ROWID;
                CREATE INDEX IF NOT EXISTS idx_realtime_ticks_code_ts
                    ON realtime_ticks(code, ts DESC);

                CREATE TABLE IF NOT EXISTS realtime_kline (
                    code TEXT NOT NULL,
                    ktype TEXT NOT NULL,
                    time_key TEXT NOT NULL,
                    open REAL, high REAL, low REAL, close REAL,
                    volume INTEGER,
                    turnover REAL DEFAULT 0.0,
                    PRIMARY KEY (code, ktype, time_key)
                ) WITHOUT ROWID;
                CREATE INDEX IF NOT EXISTS idx_realtime_kline_code_ktype_ts
                    ON realtime_kline(code, ktype, time_key DESC);

                CREATE TABLE IF NOT EXISTS realtime_orderbook (
                    code TEXT NOT NULL,
                    ts INTEGER NOT NULL,
                    bid_json TEXT,
                    ask_json TEXT,
                    raw_json TEXT,
                    PRIMARY KEY (code, ts)
                ) WITHOUT ROWID;
                CREATE INDEX IF NOT EXISTS idx_realtime_orderbook_code_ts
                    ON realtime_orderbook(code, ts DESC);
                """
            )
            # v2.2.1 兼容升级：老表缺少新字段时追加
            self._upgrade_schema(conn)
            conn.commit()

    @staticmethod
    def _upgrade_schema(conn: sqlite3.Connection) -> None:
        # realtime_ticks 字段升级
        tick_cols = {col[1] for col in conn.execute("PRAGMA table_info(realtime_ticks)").fetchall()}
        for col, dtype in [
            ("open_price", "REAL DEFAULT 0.0"),
            ("high_price", "REAL DEFAULT 0.0"),
            ("low_price", "REAL DEFAULT 0.0"),
            ("prev_close", "REAL DEFAULT 0.0"),
            ("subtype", "TEXT DEFAULT 'QUOTE'"),
        ]:
            if col not in tick_cols:
                try:
                    conn.execute(f"ALTER TABLE realtime_ticks ADD COLUMN {col} {dtype}")
                except sqlite3.OperationalError:
                    pass

        # realtime_kline 字段升级
        kline_cols = {col[1] for col in conn.execute("PRAGMA table_info(realtime_kline)").fetchall()}
        for col, dtype in [("turnover", "REAL DEFAULT 0.0")]:
            if col not in kline_cols:
                try:
                    conn.execute(f"ALTER TABLE realtime_kline ADD COLUMN {col} {dtype}")
                except sqlite3.OperationalError:
                    pass

    def save_tick(self, tick: RealtimeTick) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO realtime_ticks
                (code, ts, last_price, volume, turnover, direction,
                 open_price, high_price, low_price, prev_close, subtype, raw_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tick.code,
                    tick.timestamp_ms,
                    tick.last_price,
                    tick.volume,
                    tick.turnover,
                    tick.direction,
                    tick.open_price,
                    tick.high_price,
                    tick.low_price,
                    tick.prev_close,
                    tick.subtype,
                    json.dumps(tick.raw, ensure_ascii=False),
                ),
            )
            conn.commit()

    def save_ticks_batch(self, ticks: List[RealtimeTick]) -> None:
        """P2-3 修复：批量写入 tick，单事务 commit，避免每条独立 commit 的开销"""
        if not ticks:
            return
        rows = [
            (
                t.code,
                t.timestamp_ms,
                t.last_price,
                t.volume,
                t.turnover,
                t.direction,
                t.open_price,
                t.high_price,
                t.low_price,
                t.prev_close,
                t.subtype,
                json.dumps(t.raw, ensure_ascii=False),
            )
            for t in ticks
        ]
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO realtime_ticks
                (code, ts, last_price, volume, turnover, direction,
                 open_price, high_price, low_price, prev_close, subtype, raw_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            conn.commit()

    def save_kline(self, kline: RealtimeKline) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO realtime_kline
                (code, ktype, time_key, open, high, low, close, volume, turnover)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    kline.code,
                    kline.ktype,
                    kline.time_key,
                    kline.open,
                    kline.high,
                    kline.low,
                    kline.close,
                    kline.volume,
                    kline.turnover,
                ),
            )
            conn.commit()

    def get_recent_ticks(self, code: str, limit: int = 100) -> List[RealtimeTick]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT code, ts, last_price, volume, turnover, direction,
                       open_price, high_price, low_price, prev_close, subtype, raw_json
                FROM realtime_ticks
                WHERE code=?
                ORDER BY ts DESC
                LIMIT ?
                """,
                (code, limit),
            ).fetchall()
        ticks: List[RealtimeTick] = []
        for row in rows:
            raw = {}
            if row["raw_json"]:
                try:
                    raw = json.loads(row["raw_json"])
                except json.JSONDecodeError:
                    raw = {}
            ticks.append(
                RealtimeTick(
                    code=str(row["code"]),
                    timestamp_ms=int(row["ts"]),
                    last_price=float(row["last_price"]),
                    volume=int(row["volume"]),
                    turnover=float(row["turnover"] or 0),
                    direction=str(row["direction"] or "neutral"),
                    raw=raw,
                    open_price=float(row["open_price"] or 0),
                    high_price=float(row["high_price"] or 0),
                    low_price=float(row["low_price"] or 0),
                    prev_close=float(row["prev_close"] or 0),
                    subtype=str(row["subtype"] or "QUOTE"),
                )
            )
        return ticks

    def get_latest_kline(self, code: str, ktype: str) -> Optional[RealtimeKline]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT code, ktype, time_key, open, high, low, close, volume, turnover
                FROM realtime_kline
                WHERE code=? AND ktype=?
                ORDER BY time_key DESC
                LIMIT 1
                """,
                (code, ktype),
            ).fetchone()
        if not row:
            return None
        return RealtimeKline(
            code=str(row["code"]),
            ktype=str(row["ktype"]),
            time_key=str(row["time_key"]),
            open=float(row["open"] or 0),
            high=float(row["high"] or 0),
            low=float(row["low"] or 0),
            close=float(row["close"] or 0),
            volume=int(row["volume"] or 0),
            turnover=float(row["turnover"] or 0),
        )

    def save_order_book(self, ob: RealtimeOrderBook) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO realtime_orderbook
                (code, ts, bid_json, ask_json, raw_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    ob.code,
                    ob.timestamp_ms,
                    json.dumps(ob.bid, ensure_ascii=False),
                    json.dumps(ob.ask, ensure_ascii=False),
                    json.dumps(ob.raw, ensure_ascii=False, default=str),
                ),
            )
            conn.commit()

    def save_order_books_batch(self, order_books: List[RealtimeOrderBook]) -> None:
        """P2-3 修复：批量写入五档盘口，单事务 commit"""
        if not order_books:
            return
        rows = [
            (
                ob.code,
                ob.timestamp_ms,
                json.dumps(ob.bid, ensure_ascii=False),
                json.dumps(ob.ask, ensure_ascii=False),
                json.dumps(ob.raw, ensure_ascii=False, default=str),
            )
            for ob in order_books
        ]
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO realtime_orderbook
                (code, ts, bid_json, ask_json, raw_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                rows,
            )
            conn.commit()

    def get_latest_order_book(self, code: str) -> Optional[RealtimeOrderBook]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT code, ts, bid_json, ask_json, raw_json
                FROM realtime_orderbook
                WHERE code=?
                ORDER BY ts DESC
                LIMIT 1
                """,
                (code,),
            ).fetchone()
        if not row:
            return None
        bid = []
        ask = []
        raw = {}
        try:
            bid = json.loads(row["bid_json"] or "[]")
        except json.JSONDecodeError:
            pass
        try:
            ask = json.loads(row["ask_json"] or "[]")
        except json.JSONDecodeError:
            pass
        try:
            raw = json.loads(row["raw_json"] or "{}")
        except json.JSONDecodeError:
            pass
        return RealtimeOrderBook(
            code=str(row["code"]),
            timestamp_ms=int(row["ts"]),
            bid=bid,
            ask=ask,
            raw=raw,
        )


class InMemoryRealtimeMarketDataRepository:
    """内存版实时市场数据仓储(测试用)

    实现 domains.market_data.repositories.RealtimeMarketDataRepository 协议。
    """

    def __init__(self):
        self._ticks: List[RealtimeTick] = []
        self._klines: List[RealtimeKline] = []
        self._order_books: List[RealtimeOrderBook] = []

    def save_tick(self, tick: RealtimeTick) -> None:
        self._ticks.append(tick)

    def save_kline(self, kline: RealtimeKline) -> None:
        self._klines.append(kline)

    def save_order_book(self, ob: RealtimeOrderBook) -> None:
        self._order_books.append(ob)

    def get_recent_ticks(self, code: str, limit: int = 100) -> List[RealtimeTick]:
        matched = [t for t in self._ticks if t.code == code]
        matched.sort(key=lambda t: t.timestamp_ms, reverse=True)
        return matched[:limit]

    def get_latest_kline(self, code: str, ktype: str) -> Optional[RealtimeKline]:
        # save_kline 是 append 语义；同一 bar 多次更新时，取最后一条即最新状态。
        matched = [k for k in self._klines if k.code == code and k.ktype == ktype]
        if not matched:
            return None
        # 按 time_key 分组，每个 bar 取最后写入的条目
        by_time_key: dict[str, RealtimeKline] = {}
        for k in matched:
            by_time_key[k.time_key] = k
        return max(by_time_key.values(), key=lambda k: k.time_key)

    def get_latest_order_book(self, code: str) -> Optional[RealtimeOrderBook]:
        matched = [ob for ob in self._order_books if ob.code == code]
        if not matched:
            return None
        return max(matched, key=lambda ob: ob.timestamp_ms)

    def save_ticks_batch(self, ticks: List[RealtimeTick]) -> None:
        """批量写入 tick（内存版：逐条 append）"""
        for tick in ticks:
            self.save_tick(tick)

    def save_order_books_batch(self, order_books: List[RealtimeOrderBook]) -> None:
        """批量写入五档盘口（内存版：逐条 append）"""
        for ob in order_books:
            self.save_order_book(ob)
