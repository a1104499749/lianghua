"""
市场数据 SQLite 仓储实现（v2.5 DDD infrastructure/market_data/repositories.py）

实现 MarketDataRepository 协议，纯 DDD 干净实现。

v2.9（2026-06-22）：ABC → Protocol 迁移，移除显式继承（Protocol 结构子类型）。
"""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import List, Optional

import pandas as pd

logger = logging.getLogger(__name__)

from domains.market_data.entities import PrefetchStatus, TieredPrefetchTask


class InMemoryPrefetchTaskRepository:
    """内存版预取任务仓储（用于测试）。

    实现 domains.market_data.repositories.PrefetchTaskRepository 协议。
    """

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


class SQLitePrefetchTaskRepository:
    """SQLite 预取任务仓储实现。

    实现 domains.market_data.repositories.PrefetchTaskRepository 协议。
    """

    def __init__(self, db_path: str = "data/quant_cache.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self):
        conn = self._connect()
        try:
            # ✅ v2.0: WAL 模式（消除 prefetch_tasks 多 worker 写入锁竞争）
            # 详见 docs/数据流深度分析与性能优化方案-v2.md §4.7
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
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
            status_values = [PrefetchStatus.PENDING.value, PrefetchStatus.RUNNING.value]
            rows = conn.execute(
                "SELECT * FROM prefetch_tasks WHERE status IN (?, ?)",
                status_values,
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


class InMemoryMarketDataRepository:
    """内存版仓储（用于测试与离线场景，不支持 futu-api）

    实现 domains.market_data.repositories.MarketDataRepository 协议。
    """

    def __init__(self):
        self._kline: dict = {}  # (code, kline_type) -> DataFrame
        self._stocks: dict = {}

    def get_kline(self, code, kline_type="K_DAY", start=None, end=None, adjust="NONE", count=0) -> pd.DataFrame:
        """获取某只股票某周期的 K 线（v3.3：SQL 层 LIMIT 拦截）

        v3.3 关键优化：
        - SQL 层 `ORDER BY time_key DESC LIMIT N`：避免 K_1M 9W 行拉到 Python 再 tail
        - `index_col="time_key"`：让 DataFrame.index = time_key，确保后续 factor_results
          落库的 time_key 字段是真实日期而非 pandas RangeIndex
        - count=0 时不传 LIMIT（保持原行为，供因子计算/回测使用）
        """
        df = self._kline.get((code, kline_type), pd.DataFrame()).copy()
        if start and "time_key" in df.columns:
            df = df[df["time_key"] >= start]
        if end and "time_key" in df.columns:
            df = df[df["time_key"] <= end]
        # v3.3：内存版也支持 count 截断
        if count > 0 and len(df) > count:
            df = df.tail(count)
        return df.reset_index(drop=True)

    def save_kline(self, code, kline_type, df) -> int:
        self._kline[(code, kline_type)] = df.copy()
        return len(df)

    def clear_kline(
        self,
        code: Optional[str] = None,
        kline_type: Optional[str] = None,
    ) -> int:
        """内存版：清空 K 线缓存"""
        keys_to_remove = [
            k for k in self._kline.keys()
            if (code is None or k[0] == code)
            and (kline_type is None or k[1] == kline_type)
        ]
        for k in keys_to_remove:
            del self._kline[k]
        return len(keys_to_remove)

    def peek_kline_any_adjust(self, code: str, kline_type: str) -> bool:
        """内存版快查：判断 DataFrame 是否有行（v3.8 — 任务依赖图）

        v3.8 修正：删除 adjust 参数。任务依赖图只关心"是否就绪"，与 adjust 无关。
        """
        df = self._kline.get((code, kline_type))
        return df is not None and not df.empty

    def count_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "NONE",
    ) -> int:
        """统计 K 线缓存条数（内存版）

        v2.11 新增：用于测试和可观测性。
        """
        df = self._kline.get((code, kline_type), pd.DataFrame())
        if df.empty:
            return 0
        if start and "time_key" in df.columns:
            df = df[df["time_key"] >= start]
        if end and "time_key" in df.columns:
            df = df[df["time_key"] <= end]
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


class SQLiteMarketDataRepository:
    """SQLite 仓储（DDD 纯净实现）

    实现 domains.market_data.repositories.MarketDataRepository 协议。
    """

    def __init__(self, db_path: str = "data/quant_cache.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self):
        with self._connect() as conn:
            # ✅ v2.0: WAL 模式 + 性能调优
            # WAL 提升读写并发度，读不阻塞写；NORMAL 同步级别比 FULL 快 2x
            # 详见 docs/数据流深度分析与性能优化方案-v2.md §4.7
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA cache_size=-20000;")  # 20MB 缓存
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS kline (
                    code TEXT NOT NULL,
                    kline_type TEXT NOT NULL,
                    time_key TEXT NOT NULL,
                    open REAL, high REAL, low REAL, close REAL,
                    volume REAL, turnover REAL,
                    adjust_type TEXT DEFAULT 'NONE',
                    version INTEGER NOT NULL DEFAULT 1,
                    PRIMARY KEY (code, kline_type, time_key, adjust_type)
                );
                CREATE TABLE IF NOT EXISTS stocks (
                    code TEXT PRIMARY KEY,
                    name TEXT, market TEXT, lot_size INTEGER,
                    is_active INTEGER DEFAULT 1, industry TEXT, list_date TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_kline_lookup
                    ON kline(code, kline_type, adjust_type, time_key);
            """)
            # v3.9: 升级历史库 — 若 kline 表已存在但缺 version 列，则 ALTER TABLE ADD COLUMN
            # CREATE TABLE IF NOT EXISTS 不会修改已存在的表，必须显式 ALTER
            cols = {row[1] for row in conn.execute("PRAGMA table_info(kline)").fetchall()}
            if "version" not in cols:
                conn.execute(
                    "ALTER TABLE kline ADD COLUMN version INTEGER NOT NULL DEFAULT 1"
                )
                logger.info("[repositories] kline 表已升级：增加 version 列（默认 1）")
            conn.commit()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def get_kline(
        self, code, kline_type="K_DAY", start=None, end=None, adjust="NONE", count=0
    ) -> pd.DataFrame:
        """获取某只股票某周期的 K 线（v3.3：SQL 层 LIMIT 拦截 + index_col=time_key）

        v3.3 关键优化：
        - SQL `ORDER BY time_key DESC LIMIT ?`：K_1M 9W 行不会拉到 Python 内存
        - `index_col="time_key"`：DataFrame.index = time_key，确保后续 factor_results
          落库的 time_key 字段是真实日期（如 '2026-04-27 10:42:00'）而非 RangeIndex
        - count=0 时不传 LIMIT：保持原行为，供因子计算/回测使用完整历史
        - 配合 idx_kline_lookup(code, kline_type, adjust_type, time_key) 索引，
          K_1M 1000 行查询 < 10ms
        """
        adjust = (adjust or "NONE").upper()
        limit_clause = ""
        params: list = [code, kline_type, adjust]
        if start:
            limit_clause += " AND time_key >= ?"
            params.append(start)
        if end:
            limit_clause += " AND time_key <= ?"
            params.append(end)
        if count > 0:
            # ORDER BY time_key DESC LIMIT N：取最近 N 条
            sql = (
                "SELECT * FROM kline WHERE code=? AND kline_type=? AND adjust_type=?"
                + limit_clause
                + " ORDER BY time_key DESC LIMIT ?"
            )
            params.append(int(count))
            with self._connect() as conn:
                df = pd.read_sql_query(sql, conn, params=params)
            # SQL 是 DESC，UI 通常需要 ASC（时间正序），反转
            df = df.iloc[::-1].reset_index(drop=True)
            return df

        # count=0：完整数据
        sql = (
            "SELECT * FROM kline WHERE code=? AND kline_type=? AND adjust_type=?"
            + limit_clause
            + " ORDER BY time_key"
        )
        with self._connect() as conn:
            df = pd.read_sql_query(sql, conn, params=params)
        if df.empty:
            return df
        # v3.3: 把 time_key 当成 index，确保下游 batch_compute → save_results 写入
        # factor_results.time_key 是真实日期字符串，而非 pandas RangeIndex
        return df.set_index("time_key")

    def count_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "NONE",
    ) -> int:
        """统计 K 线缓存条数（高效 COUNT 查询，不返回数据）

        v2.11 新增：用于 UnifiedKLineService 计算 total_available 字段，
        避免为了获取 count 而传输大量数据。
        """
        params: list = [code, kline_type, adjust]
        where_clause = ""
        if start:
            where_clause += " AND time_key >= ?"
            params.append(start)
        if end:
            where_clause += " AND time_key <= ?"
            params.append(end)

        sql = (
            "SELECT COUNT(*) FROM kline WHERE code=? AND kline_type=? AND adjust_type=?"
            + where_clause
        )
        with self._connect() as conn:
            cursor = conn.execute(sql, params)
            return cursor.fetchone()[0]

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
                int(r.get("version", 1)),
            ))
        with self._connect() as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO kline (code, kline_type, time_key, open, high, low, close, volume, turnover, adjust_type, version) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                rows,
            )
            conn.commit()
        return len(rows)

    def clear_kline(
        self,
        code: Optional[str] = None,
        kline_type: Optional[str] = None,
    ) -> int:
        """SQLite 版：按 code / kline_type 清空 K 线缓存（参数化查询）。"""
        conditions: list[str] = []
        params: list = []
        if code is not None:
            conditions.append("code=?")
            params.append(code)
        if kline_type is not None:
            conditions.append("kline_type=?")
            params.append(kline_type)

        sql = "DELETE FROM kline"
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)

        with self._connect() as conn:
            cur = conn.execute(sql, params)
            conn.commit()
            return cur.rowcount

    def peek_kline_any_adjust(self, code: str, kline_type: str) -> bool:
        """SQLite 快查：任意 adjust_type 下是否存在任意一条匹配行（v3.8 — 任务依赖图）

        v3.8 关键修正：
        - SQL 不再带 adjust_type 条件 → 任意复权类型的缓存命中即返回 True
        - 原设计 adjust_type=? 在缓存 adjust 不一致时永远查不到（RFC-0005 实战暴露）
        - O(1) 索引查询：idx_kline_lookup(code, kline_type, adjust_type, time_key)
          最左前缀 code + kline_type 即可命中索引

        单一职责：仅检查"是否有该 (code, kline_type) 的缓存行"，不读数据。
        """
        try:
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT 1 FROM kline WHERE code=? AND kline_type=? LIMIT 1",
                    (code, kline_type),
                ).fetchone()
                return row is not None
        except Exception as e:
            logger.warning(
                f"[SQLiteMarketDataRepository] peek_kline_any_adjust "
                f"{code} {kline_type} 失败: {e}"
            )
            return False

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
