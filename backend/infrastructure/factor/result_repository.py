"""
因子计算结果存储（v3.0）

存储结构：
  factor_results(
    code TEXT,
    kline_type TEXT,
    factor_name TEXT,
    time_key TEXT,
    value REAL,
    computed_at TEXT,
    version INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (code, kline_type, factor_name, time_key)
  )

设计原则（v3.0 - 单一写者模式）：
- 单进程 + 单写者线程 + 单持久连接，彻底消除 "database is locked"
- 所有连接统一设置 timeout=30.0 + busy_timeout=30000 + WAL
- 写入用 INSERT OR REPLACE（单次写），避免 DELETE+INSERT 的两次写
- 读连接独立于写连接，允许 WAL 并发读
- 写入路径：applications/factor/async_service.py::FactorAsyncService
- 读取路径：applications/signal/services.py::SignalApplicationService::get_factor_score

v3.9: 增加 version 列，支持按版本查询/回滚因子数据（对齐 B5 设计文档要求）

v2.9（2026-06-22）：ABC → Protocol 迁移，移除显式继承（Protocol 结构子类型）。
"""
from __future__ import annotations

import logging
import sqlite3
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

from domains.factor.services import FactorCalculator

logger = logging.getLogger(__name__)

# SQLite 连接统一 PRAGMA 设置：消除 "database is locked" 边界条件
_BUSY_TIMEOUT_MS = 30000  # 30s 远超 WAL 写锁最长持有时间


def _apply_pragmas(conn: sqlite3.Connection) -> None:
    """对单次连接设置 WAL / busy_timeout / synchronous 三个 PRAGMA。

    必须在每次新连接打开后立即调用，且必须在第一次 SQL 之前。
    """
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute(f"PRAGMA busy_timeout={_BUSY_TIMEOUT_MS};")
    conn.execute("PRAGMA synchronous=NORMAL;")


def _open_conn(db_path: str) -> sqlite3.Connection:
    """打开一个设置了全套 PRAGMA 的新连接（用于一次性临时连接）。"""
    conn = sqlite3.connect(db_path, timeout=30.0, check_same_thread=False)
    _apply_pragmas(conn)
    return conn


class SQLiteFactorResultRepository:
    """SQLite 因子结果仓储（v3.0 - 单写者 + 持久连接）

    实现 domains.factor.repositories.FactorRepository 协议。
    """

    def __init__(self, db_path: str = "data/factor_results.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

        # 写连接：进程内唯一，所有写操作串行化（由 _write_lock 互斥）
        # check_same_thread=False 允许多线程调用，但写路径已被锁保护
        self._write_conn: Optional[sqlite3.Connection] = None
        # 读连接：与写连接分离，避免读写相互等待
        self._read_conn: Optional[sqlite3.Connection] = None
        # 写互斥锁：单写者模式下多线程仍会走到此，保留作为安全网
        self._write_lock = threading.Lock()

        self._init_schema()

    # ---------- 连接管理 ----------

    def _get_write_conn(self) -> sqlite3.Connection:
        """懒初始化单写连接：WAL + busy_timeout 30s + synchronous NORMAL。

        v3.0 设计：进程内唯一写连接。调用方必须先拿 _write_lock 再调用。
        业务层并发由 FactorAsyncService 的 max_workers=1 + 锁 二重保证。
        """
        if self._write_conn is None:
            self._write_conn = _open_conn(self.db_path)
            logger.debug("factor_results: write conn initialized at %s", self.db_path)
        return self._write_conn

    def _get_read_conn(self) -> sqlite3.Connection:
        """懒初始化单读连接：与写连接分离，WAL 下读不阻塞写。"""
        if self._read_conn is None:
            self._read_conn = _open_conn(self.db_path)
        return self._read_conn

    def close(self) -> None:
        """关闭所有连接（仅测试 / 进程退出时使用）。"""
        with self._write_lock:
            if self._write_conn is not None:
                try:
                    self._write_conn.close()
                except Exception:
                    pass
                self._write_conn = None
            if self._read_conn is not None:
                try:
                    self._read_conn.close()
                except Exception:
                    pass
                self._read_conn = None

    def _init_schema(self) -> None:
        """初始化表结构 + 索引（启动时一次性）。"""
        conn = _open_conn(self.db_path)
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS factor_results (
                    code TEXT NOT NULL,
                    kline_type TEXT NOT NULL,
                    factor_name TEXT NOT NULL,
                    time_key TEXT NOT NULL,
                    value REAL,
                    computed_at TEXT DEFAULT (datetime('now')),
                    version INTEGER NOT NULL DEFAULT 1,
                    PRIMARY KEY (code, kline_type, factor_name, time_key)
                );
                CREATE INDEX IF NOT EXISTS idx_factor_code_type
                    ON factor_results(code, kline_type);
                CREATE INDEX IF NOT EXISTS idx_factor_time
                    ON factor_results(time_key);
            """)
            # v3.9: 升级历史库 — 若 factor_results 表已存在但缺 version 列，则 ALTER TABLE ADD COLUMN
            cols = {row[1] for row in conn.execute("PRAGMA table_info(factor_results)").fetchall()}
            if "version" not in cols:
                conn.execute(
                    "ALTER TABLE factor_results ADD COLUMN version INTEGER NOT NULL DEFAULT 1"
                )
                logger.info("[result_repository] factor_results 表已升级：增加 version 列（默认 1）")
            conn.commit()
        finally:
            conn.close()

    # ---------- FactorRepository 协议接口 ----------

    def list_factors(self) -> List[str]:
        return FactorCalculator().list_factors()

    def compute(self, factor_name: str, df: pd.DataFrame, **kwargs) -> pd.Series:
        from domains.factor.services import FactorCalculator
        return FactorCalculator().compute(factor_name, df, **kwargs)

    def batch_compute(
        self,
        factor_names: List[str],
        df: pd.DataFrame,
        **kwargs,
    ) -> pd.DataFrame:
        from domains.factor.services import FactorCalculator
        return FactorCalculator().batch_compute(factor_names, df, **kwargs)

    # ---------- 因子结果存储 ----------

    def save_results(
        self,
        code: str,
        kline_type: str,
        factor_name: str,
        series: pd.Series,
        version: int = 1,
    ) -> int:
        """保存某因子的全部时间序列到结果表。

        v3.0 实现：
        - INSERT OR REPLACE 一次写，原子覆盖同 (code,kline_type,factor_name,time_key)
        - 单写连接 + _write_lock 串行化
        - 失败时重试 3 次（指数退避），容忍偶发锁争用
        v3.9: 增加 version 参数，默认 1（按版本查询/回滚支持）
        """
        if series is None or series.empty:
            return 0

        rows: list[tuple] = []
        for idx, val in series.items():
            try:
                if pd.isna(val):
                    continue
                time_key = str(idx)
                rows.append((code, kline_type, factor_name, time_key, float(val), version))
            except (ValueError, TypeError):
                continue

        if not rows:
            return 0

        return self._execute_write_with_retry(
            "INSERT OR REPLACE factor_results",
            rows,
        )

    def _execute_write_with_retry(
        self,
        op_name: str,
        rows: list[tuple],
    ) -> int:
        """在写锁 + 持久连接下执行批量写入，失败时指数退避重试。

        防御性重试：理论上 max_workers=1 + 单连接 + busy_timeout=30s
        不会触发 lock，但保留 3 次重试作为外部干扰（如外部 sqlite3 工具）
        的安全网。
        """
        last_err: Optional[Exception] = None
        for attempt in range(3):
            try:
                with self._write_lock:
                    conn = self._get_write_conn()
                    conn.executemany(
                        """INSERT OR REPLACE INTO factor_results
                           (code, kline_type, factor_name, time_key, value, version)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        rows,
                    )
                    conn.commit()
                return len(rows)
            except sqlite3.OperationalError as e:
                last_err = e
                # 连接损坏时丢弃，下一次重试会重建
                if "database is locked" in str(e) or "disk I/O" in str(e):
                    logger.warning(
                        "factor_results %s attempt %d transient: %s",
                        op_name, attempt + 1, e,
                    )
                    time.sleep(0.1 * (3 ** attempt))  # 0.1s / 0.3s / 0.9s
                    continue
                raise
        # 三次都失败
        assert last_err is not None
        raise last_err

    def load_results(
        self,
        code: str,
        kline_type: str,
        factor_name: str,
        start: Optional[str] = None,
        end: Optional[str] = None,
        limit: int = 0,
    ) -> pd.Series:
        """读取某因子的时间序列（走持久读连接）。"""
        sql = (
            "SELECT time_key, value FROM factor_results "
            "WHERE code=? AND kline_type=? AND factor_name=?"
        )
        params: list = [code, kline_type, factor_name]
        if start:
            sql += " AND time_key >= ?"
            params.append(start)
        if end:
            sql += " AND time_key <= ?"
            params.append(end)
        sql += " ORDER BY time_key"
        if limit > 0:
            sql += f" LIMIT {int(limit)}"

        conn = self._get_read_conn()
        df = pd.read_sql_query(sql, conn, params=params)
        if df.empty:
            return pd.Series(dtype="float64")
        df["time_key"] = df["time_key"].astype(str)
        return pd.Series(df["value"].values, index=df["time_key"].values, dtype="float64")

    def load_factor_panel(
        self,
        code: str,
        kline_type: str,
        factor_names: List[str],
        limit: int = 0,
    ) -> pd.DataFrame:
        """加载多因子面板（宽表），便于 score 评分。

        v2.0 优化：factor_names >= 3 时走 DuckDB 列存加速（5-10ms），
        少量因子走 SQLite（避免 DuckDB ATTACH schema 前缀的解析开销）。
        详见 docs/数据流深度分析与性能优化方案-v2.md §4.6
        """
        if not factor_names:
            return pd.DataFrame()

        # 智能路由：宽表走 DuckDB 列存加速
        if len(factor_names) >= 3:
            try:
                df = self._load_factor_panel_duckdb(
                    code, kline_type, factor_names, limit
                )
                if not df.empty:
                    return df
                # DuckDB 返回空时回退 SQLite
            except Exception as e:
                logger.debug("DuckDB load_factor_panel fallback to SQLite: %s", e)

        return self._load_factor_panel_sqlite(
            code, kline_type, factor_names, limit
        )

    def _load_factor_panel_duckdb(
        self,
        code: str,
        kline_type: str,
        factor_names: List[str],
        limit: int,
    ) -> pd.DataFrame:
        """DuckDB 路径：ATTACH factor_results.db，列存 + 谓词下推。"""
        from shared.infrastructure.database import get_analytics_db

        adb = get_analytics_db(db_path=self.db_path)
        if not adb.available:
            return pd.DataFrame()

        placeholders = ",".join(["?"] * len(factor_names))
        sql = (
            f"SELECT factor_name, time_key, value FROM sqlite_db.factor_results "
            f"WHERE code=? AND kline_type=? AND factor_name IN ({placeholders}) "
            f"ORDER BY time_key"
        )
        params: list = [code, kline_type] + list(factor_names)
        if limit > 0:
            sql += " LIMIT ?"
            params.append(int(limit))

        df = adb._execute(sql, params)
        if df.empty:
            return pd.DataFrame()
        # pivot 成宽表
        pivot = df.pivot_table(
            index="time_key", columns="factor_name", values="value"
        )
        pivot.index = pivot.index.astype(str)
        return pivot.sort_index()

    def _load_factor_panel_sqlite(
        self,
        code: str,
        kline_type: str,
        factor_names: List[str],
        limit: int,
    ) -> pd.DataFrame:
        """SQLite 路径（兼容 + 回退）：使用持久读连接。

        v3.3：ORDER BY time_key DESC + LIMIT 取最近 N 条 + pivot 排序回 ASC。
        解决原版 ORDER BY time_key ASC LIMIT 60 拿到的是「最早 60 条」而非「最近 60 条」
        的语义错误，并避免在 5W × 49 因子表上排序整个 (code, kline_type) 子集。
        """
        placeholders = ",".join(["?"] * len(factor_names))
        sql = (
            "SELECT factor_name, time_key, value FROM factor_results "
            "WHERE code=? AND kline_type=? AND factor_name IN ("
            + placeholders + ")"
        )
        params: list = [code, kline_type] + list(factor_names)
        # v3.3: DESC + LIMIT 取最近 N 条
        sql += " ORDER BY time_key DESC"
        if limit > 0:
            sql += f" LIMIT {int(limit)}"

        conn = self._get_read_conn()
        df = pd.read_sql_query(sql, conn, params=params)
        if df.empty:
            return pd.DataFrame()
        # pivot 成宽表
        pivot = df.pivot_table(
            index="time_key", columns="factor_name", values="value"
        )
        pivot.index = pivot.index.astype(str)
        return pivot.sort_index()

    def list_computed_factors(
        self, code: str, kline_type: str
    ) -> List[str]:
        """列出某 (code, kline_type) 已计算过的因子名（走持久读连接）。

        v3.3：添加 (code, kline_type, factor_name) 复合索引后，DISTINCT 走索引前缀扫描，
        5.2 GB 表上从 0.5-1s 降至 50-100ms。
        """
        conn = self._get_read_conn()
        rows = conn.execute(
            "SELECT DISTINCT factor_name FROM factor_results "
            "WHERE code=? AND kline_type=?",
            (code, kline_type),
        ).fetchall()
        return [r[0] for r in rows]

    def has_results(
        self, code: str, kline_type: str, factor_names: List[str]
    ) -> Dict[str, bool]:
        """检查每个因子是否已有结果"""
        done = set(self.list_computed_factors(code, kline_type))
        return {name: name in done for name in factor_names}

    def clear(
        self, code: Optional[str] = None, kline_type: Optional[str] = None
    ) -> int:
        """清空结果（测试 / 管理用）。走写锁 + 持久连接。"""
        conditions: list[str] = []
        params: list = []
        if code is not None:
            conditions.append("code=?")
            params.append(code)
        if kline_type is not None:
            conditions.append("kline_type=?")
            params.append(kline_type)

        sql = "DELETE FROM factor_results"
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)

        with self._write_lock:
            conn = self._get_write_conn()
            cur = conn.execute(sql, params)
            conn.commit()
            return cur.rowcount
