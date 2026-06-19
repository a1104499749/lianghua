"""
市场数据 SQLite 仓储实现（v2.5 DDD infrastructure/market_data/repositories.py）

实现 IMarketDataRepository 接口，纯 DDD 干净实现。
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import List, Optional

import pandas as pd

from domains.market_data.entities import PrefetchStatus, TieredPrefetchTask
from domains.market_data.repositories import IMarketDataRepository, IPrefetchTaskRepository


class InMemoryPrefetchTaskRepository(IPrefetchTaskRepository):
    """内存版预取任务仓储（用于测试）。"""

    def __init__(self):
        self._tasks: dict[str, TieredPrefetchTask] = {}

    def save(self, task: TieredPrefetchTask) -> None:
        self._tasks[task.task_id] = task

    def get(self, task_id: str) -> Optional[TieredPrefetchTask]:
        return self._tasks.get(task_id)

    def list_by_code(
        self, code: str, status: Optional[str] = None
    ) -> List[TieredPrefetchTask]:
        tasks = [t for t in self._tasks.values() if t.code == code]
        if status:
            tasks = [t for t in tasks if t.status.value == status]
        return tasks

    def list_running(self) -> List[TieredPrefetchTask]:
        return [
            t
            for t in self._tasks.values()
            if t.status in (PrefetchStatus.PENDING, PrefetchStatus.RUNNING)
        ]


class SQLitePrefetchTaskRepository(IPrefetchTaskRepository):
    """SQLite 预取任务仓储实现。"""

    def __init__(self, db_path: str = "data/quant_cache.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self):
        conn = self._connect()
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS prefetch_tasks (
                    task_id TEXT PRIMARY KEY,
                    code TEXT NOT NULL,
                    target_kline_type TEXT NOT NULL,
                    adjust TEXT NOT NULL,
                    status TEXT NOT NULL,
                    progress REAL DEFAULT 0.0,
                    message TEXT DEFAULT '',
                    daily_rows INTEGER DEFAULT 0,
                    minute_total_rows INTEGER DEFAULT 0,
                    segments_done INTEGER DEFAULT 0,
                    segments_total INTEGER DEFAULT 0,
                    error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_prefetch_code ON prefetch_tasks(code);
                CREATE INDEX IF NOT EXISTS idx_prefetch_status ON prefetch_tasks(status);
            """)
            conn.commit()
        finally:
            conn.close()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def save(self, task: TieredPrefetchTask) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO prefetch_tasks (
                    task_id, code, target_kline_type, adjust, status, progress,
                    message, daily_rows, minute_total_rows, segments_done, segments_total,
                    error, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task.task_id,
                    task.code,
                    task.target_kline_type,
                    task.adjust,
                    task.status.value,
                    task.progress,
                    task.message,
                    task.daily_rows,
                    task.minute_total_rows,
                    task.segments_done,
                    task.segments_total,
                    task.error,
                    task.created_at,
                    task.updated_at,
                ),
            )
            conn.commit()

    def get(self, task_id: str) -> Optional[TieredPrefetchTask]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM prefetch_tasks WHERE task_id=?", (task_id,)
            ).fetchone()
            return self._row_to_task(row) if row else None

    def list_by_code(
        self, code: str, status: Optional[str] = None
    ) -> List[TieredPrefetchTask]:
        sql = "SELECT * FROM prefetch_tasks WHERE code=?"
        params = [code]
        if status:
            sql += " AND status=?"
            params.append(status)
        sql += " ORDER BY created_at DESC"
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._row_to_task(r) for r in rows]

    def list_running(self) -> List[TieredPrefetchTask]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM prefetch_tasks WHERE status IN ('pending', 'running')"
            ).fetchall()
            return [self._row_to_task(r) for r in rows]

    @staticmethod
    def _row_to_task(row: sqlite3.Row) -> TieredPrefetchTask:
        return TieredPrefetchTask(
            task_id=str(row["task_id"]),
            code=str(row["code"]),
            target_kline_type=str(row["target_kline_type"]),
            adjust=str(row["adjust"]),
            status=PrefetchStatus(str(row["status"])),
            progress=float(row["progress"]),
            message=str(row["message"] or ""),
            daily_rows=int(row["daily_rows"]),
            minute_total_rows=int(row["minute_total_rows"]),
            segments_done=int(row["segments_done"]),
            segments_total=int(row["segments_total"]),
            error=row["error"],
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )


class InMemoryMarketDataRepository(IMarketDataRepository):
    """内存版仓储（用于测试与离线场景，不支持 futu-api）"""

    def __init__(self):
        self._kline: dict = {}  # (code, kline_type) -> DataFrame
        self._stocks: dict = {}

    def get_kline(self, code, kline_type="K_DAY", start=None, end=None, adjust="NONE") -> pd.DataFrame:
        df = self._kline.get((code, kline_type), pd.DataFrame()).copy()
        if start and "time_key" in df.columns:
            df = df[df["time_key"] >= start]
        if end and "time_key" in df.columns:
            df = df[df["time_key"] <= end]
        return df.reset_index(drop=True)

    def save_kline(self, code, kline_type, df) -> int:
        self._kline[(code, kline_type)] = df.copy()
        return len(df)

    def list_codes(self) -> List[str]:
        return list({k[0] for k in self._kline.keys()})

    def get_stock(self, code) -> Optional[dict]:
        return self._stocks.get(code)

    def save_stock(self, stock) -> int:
        self._stocks[stock["code"]] = stock
        return 1

    # ---------- futu-api 实时拉取（内存版不支持，返回空）----------

    def fetch_kline(self, code, kline_type="K_DAY", start=None, end=None, adjust="qfq", count=1000) -> pd.DataFrame:
        return pd.DataFrame()

    def fetch_and_cache_kline(self, code, kline_type="K_DAY", start=None, end=None, adjust="qfq", count=1000) -> pd.DataFrame:
        return pd.DataFrame()

    def get_snapshot(self, codes: List[str]) -> pd.DataFrame:
        return pd.DataFrame()

    def search_stock(self, keyword: str) -> pd.DataFrame:
        return pd.DataFrame()

    def is_futu_available(self) -> bool:
        return False


class SQLiteMarketDataRepository(IMarketDataRepository):
    """SQLite 仓储（DDD 纯净实现）"""

    def __init__(self, db_path: str = "data/quant_cache.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self):
        conn = self._connect()
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS kline (
                    code TEXT NOT NULL,
                    kline_type TEXT NOT NULL,
                    time_key TEXT NOT NULL,
                    open REAL, high REAL, low REAL, close REAL,
                    volume REAL, turnover REAL,
                    adjust_type TEXT DEFAULT 'NONE',
                    PRIMARY KEY (code, kline_type, time_key, adjust_type)
                );
                CREATE TABLE IF NOT EXISTS stocks (
                    code TEXT PRIMARY KEY,
                    name TEXT, market TEXT, lot_size INTEGER,
                    is_active INTEGER DEFAULT 1, industry TEXT, list_date TEXT
                );
            """)
            conn.commit()
        finally:
            conn.close()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def get_kline(self, code, kline_type="K_DAY", start=None, end=None, adjust="NONE") -> pd.DataFrame:
        sql = "SELECT * FROM kline WHERE code=? AND kline_type=? AND adjust_type=?"
        params = [code, kline_type, adjust]
        if start:
            sql += " AND time_key >= ?"
            params.append(start)
        if end:
            sql += " AND time_key <= ?"
            params.append(end)
        sql += " ORDER BY time_key"
        with self._connect() as conn:
            return pd.read_sql_query(sql, conn, params=params)

    def save_kline(self, code, kline_type, df) -> int:
        if df is None or len(df) == 0:
            return 0
        rows = []
        for _, r in df.iterrows():
            rows.append((
                code, kline_type, str(r.get("time_key", "")),
                r.get("open"), r.get("high"), r.get("low"), r.get("close"),
                r.get("volume"), r.get("turnover", 0),
                r.get("adjust_type", "NONE"),
            ))
        with self._connect() as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO kline (code, kline_type, time_key, open, high, low, close, volume, turnover, adjust_type) VALUES (?,?,?,?,?,?,?,?,?,?)",
                rows,
            )
            conn.commit()
        return len(rows)

    def list_codes(self) -> List[str]:
        with self._connect() as conn:
            return [r["code"] for r in conn.execute("SELECT DISTINCT code FROM kline")]

    def get_stock(self, code) -> Optional[dict]:
        with self._connect() as conn:
            r = conn.execute("SELECT * FROM stocks WHERE code=?", (code,)).fetchone()
            return dict(r) if r else None

    def save_stock(self, stock) -> int:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO stocks (code, name, market, lot_size, is_active, industry, list_date) VALUES (?,?,?,?,?,?,?)",
                (
                    stock["code"], stock.get("name", ""), stock.get("market", ""),
                    stock.get("lot_size", 100), int(stock.get("is_active", True)),
                    stock.get("industry"), stock.get("list_date"),
                ),
            )
            conn.commit()
        return 1

    # ---------- futu-api 实时拉取（SQLite 版不支持直连，需 FutuMarketDataRepository 包装）----------

    def fetch_kline(self, code, kline_type="K_DAY", start=None, end=None, adjust="qfq", count=1000) -> pd.DataFrame:
        """SQLite 仓储不直连 futu-api，返回空。请使用 FutuMarketDataRepository。"""
        return pd.DataFrame()

    def fetch_and_cache_kline(self, code, kline_type="K_DAY", start=None, end=None, adjust="qfq", count=1000) -> pd.DataFrame:
        """SQLite 仓储不直连 futu-api，返回空。请使用 FutuMarketDataRepository。"""
        return pd.DataFrame()

    def get_snapshot(self, codes: List[str]) -> pd.DataFrame:
        """SQLite 仓储不直连 futu-api，返回空。请使用 FutuMarketDataRepository。"""
        return pd.DataFrame()

    def search_stock(self, keyword: str) -> pd.DataFrame:
        """SQLite 仓储不直连 futu-api，返回空。请使用 FutuMarketDataRepository。"""
        return pd.DataFrame()

    def is_futu_available(self) -> bool:
        """SQLite 仓储不直连 futu-api，返回 False。"""
        return False
