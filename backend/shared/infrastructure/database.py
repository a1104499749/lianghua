"""
DuckDB 分析引擎（v2.7 DDD shared/infrastructure/database.py）

v2 plan ADR-008 双库架构：
- SQLite: 事务型数据（alert_rules, trade_records, holding_records）
- DuckDB: 分析型查询（kline_cache, factor_value, stat_results）

通过 ATTACH 直接查询 SQLite 文件，无需数据拷贝/同步。
当 DuckDB 不可用时自动回退到 SQLite 查询路径。

用法:
    from shared.infrastructure.database import AnalyticsDB, get_analytics_db
    adb = get_analytics_db()
    df = adb.query_monthly_volume(["SH.601138", "SZ.002594"], years=3)
"""
import logging
import os
from typing import List, Optional

import pandas as pd

logger = logging.getLogger(__name__)

# 项目级单例
_analytics_db_instance: Optional["AnalyticsDB"] = None


def get_analytics_db(db_path: str = None) -> "AnalyticsDB":
    """获取 AnalyticsDB 单例（线程安全由 DuckDB 内部保证）

    Args:
        db_path: SQLite 数据库路径，None 则使用 config.DB_PATH

    Returns:
        AnalyticsDB 实例
    """
    global _analytics_db_instance
    if _analytics_db_instance is not None:
        return _analytics_db_instance

    if db_path is None:
        from config.settings import get_settings
        db_path = get_settings().CACHE_DB_PATH

    _analytics_db_instance = AnalyticsDB(db_path)
    return _analytics_db_instance


class AnalyticsDB:
    """DuckDB 分析引擎 — 通过 ATTACH 直接读取 SQLite 数据库

    设计原则:
    1. 只读分析：不通过 DuckDB 写入 SQLite 数据
    2. 透明回退：DuckDB 不可用时自动降级为 sqlite3 查询
    3. 窗口函数增强：利用 DuckDB 的 RANK/LAG/LEAD/SUM OVER 补充现有查询
    """

    def __init__(self, sqlite_db_path: str):
        """
        Args:
            sqlite_db_path: SQLite 数据库文件的绝对路径
        """
        self.sqlite_db_path = sqlite_db_path
        self._duckdb_available = False
        self._conn = None

        # 尝试初始化 DuckDB
        try:
            import duckdb
            self._conn = duckdb.connect(":memory:")
            # ATTACH SQLite 数据库（只读，零拷贝）
            self._conn.execute(
                f"ATTACH '{sqlite_db_path}' AS sqlite_db (TYPE sqlite, READ_ONLY)"
            )
            self._duckdb_available = True
            logger.info("DuckDB analytics engine ready (attached %s)", sqlite_db_path)
        except ImportError:
            logger.info("duckdb not installed, analytics will fall back to SQLite")
        except Exception as e:
            logger.warning("DuckDB init failed (%s), falling back to SQLite", e)

    @property
    def available(self) -> bool:
        """DuckDB 是否可用"""
        return self._duckdb_available

    def _execute(self, sql: str, params: list = None) -> pd.DataFrame:
        """执行分析查询，DuckDB 不可用时回退到 sqlite3

        Args:
            sql: SQL 查询（使用 DuckDB 方言；回退时会做基础语法适配）
            params: 查询参数

        Returns:
            pd.DataFrame 结果
        """
        if self._duckdb_available:
            try:
                if params:
                    return self._conn.execute(sql, params).df()
                return self._conn.execute(sql).df()
            except Exception as e:
                logger.warning("DuckDB query failed (%s), trying SQLite fallback", e)

        # SQLite fallback
        return self._sqlite_fallback(sql, params)

    def _sqlite_fallback(self, sql: str, params: list = None) -> pd.DataFrame:
        """SQLite 回退路径 — 做基础语法适配"""
        import sqlite3

        # 基础语法适配：DuckDB → SQLite
        adapted = sql
        adapted = adapted.replace("sqlite_db.", "")  # 去掉 schema 前缀
        adapted = adapted.replace("DATE_TRUNC('month', ", "SUBSTR(")  # 简化
        adapted = adapted.replace("CURRENT_DATE - INTERVAL", "DATE('now', '-')")

        conn = None
        try:
            conn = sqlite3.connect(self.sqlite_db_path)
            if params:
                df = pd.read_sql_query(adapted, conn, params=params)
            else:
                df = pd.read_sql_query(adapted, conn)
            return df
        except Exception as e:
            logger.error("SQLite fallback also failed: %s", e)
            return pd.DataFrame()
        finally:
            if conn:
                conn.close()

    def close(self):
        """关闭 DuckDB 连接"""
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None
            self._duckdb_available = False

    # ==================================================================
    #  K 线分析查询
    # ==================================================================

    def query_monthly_volume(self, codes: List[str], years: int = 3) -> pd.DataFrame:
        """查询多只股票过去 N 年的月均成交量

        SQLite 全表扫描 ~5-10s，DuckDB 列式查询 < 0.1s

        Args:
            codes: 股票代码列表
            years: 回看年数

        Returns:
            DataFrame[code, month, avg_volume, total_volume]
        """
        if not codes:
            return pd.DataFrame()

        placeholders = ", ".join(["?"] * len(codes))
        sql = f"""
            SELECT code,
                   DATE_TRUNC('month', CAST(time_key AS DATE)) AS month,
                   AVG(CAST(volume AS DOUBLE)) AS avg_volume,
                   SUM(CAST(volume AS BIGINT)) AS total_volume
            FROM sqlite_db.kline_cache
            WHERE code IN ({placeholders})
              AND time_key >= CAST(CURRENT_DATE - INTERVAL '{years}' YEAR AS TEXT)
            GROUP BY code, month
            ORDER BY code, month
        """
        return self._execute(sql, codes)

    def query_kline_statistics(self, code: str, kline_type: str = "K_DAY",
                              limit: int = 500) -> pd.DataFrame:
        """获取 K 线基础统计（含窗口函数）

        利用 DuckDB 窗口函数计算滚动指标，SQLite 回退时使用基础聚合。

        Args:
            code: 股票代码
            kline_type: K 线类型
            limit: 最近 N 根 K 线

        Returns:
            DataFrame[time_key, close, volume, ma5, ma20, volume_ratio, rank_by_volume]
        """
        sql = """
            SELECT
                time_key, close, volume,
                AVG(close) OVER (ORDER BY time_key ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) AS ma5,
                AVG(close) OVER (ORDER BY time_key ROWS BETWEEN 19 PRECEDING AND CURRENT ROW) AS ma20,
                CAST(volume AS DOUBLE) / NULLIF(
                    AVG(CAST(volume AS DOUBLE)) OVER (ORDER BY time_key ROWS BETWEEN 19 PRECEDING AND CURRENT ROW),
                    0
                ) AS volume_ratio,
                RANK() OVER (ORDER BY CAST(volume AS BIGINT) DESC) AS rank_by_volume
            FROM sqlite_db.kline_cache
            WHERE code = ? AND kline_type = ?
            ORDER BY time_key DESC
            LIMIT ?
        """
        return self._execute(sql, [code, kline_type, limit])

    def query_batch_kline_summary(self, codes: List[str],
                                   kline_type: str = "K_DAY") -> pd.DataFrame:
        """批量 K 线概要（替代 get_cached_kline_batch 的分析场景）

        Args:
            codes: 股票代码列表
            kline_type: K 线类型

        Returns:
            DataFrame[code, count, earliest, latest, avg_close, avg_volume, max_close, min_close]
        """
        if not codes:
            return pd.DataFrame()

        placeholders = ", ".join(["?"] * len(codes))
        sql = f"""
            SELECT
                code,
                COUNT(*) AS count,
                MIN(time_key) AS earliest,
                MAX(time_key) AS latest,
                AVG(close) AS avg_close,
                AVG(CAST(volume AS DOUBLE)) AS avg_volume,
                MAX(close) AS max_close,
                MIN(close) AS min_close
            FROM sqlite_db.kline_cache
            WHERE code IN ({placeholders}) AND kline_type = ?
            GROUP BY code
            ORDER BY code
        """
        return self._execute(sql, codes + [kline_type])

    # ==================================================================
    #  因子分析查询
    # ==================================================================

    def query_factor_ranking(self, factor_id: str, kline_type: str = "K_DAY",
                              date: str = None, top_n: int = 50) -> pd.DataFrame:
        """因子截面排名

        利用 DuckDB 窗口函数做 RANK，SQLite 回退时结果一致。

        Args:
            factor_id: 因子 ID (如 "ma5", "rsi14")
            kline_type: K 线类型
            date: 指定日期 (YYYY-MM-DD)，None 取最新日期
            top_n: 返回前 N 名

        Returns:
            DataFrame[code, value, rank, percentile]
        """
        date_filter = ""
        params = [factor_id, kline_type]
        if date:
            date_filter = "AND time_key = ?"
            params.append(date)
        else:
            # 子查询取最新日期
            date_filter = """AND time_key = (
                SELECT MAX(time_key) FROM sqlite_db.factor_value
                WHERE factor_id = ? AND kline_type = ?
            )"""
            params.extend([factor_id, kline_type])

        sql = f"""
            SELECT code, value,
                   RANK() OVER (ORDER BY value DESC) AS rank,
                   PERCENT_RANK() OVER (ORDER BY value DESC) AS percentile
            FROM sqlite_db.factor_value
            WHERE factor_id = ? AND kline_type = ?
            {date_filter}
            ORDER BY rank
            LIMIT ?
        """
        params.append(top_n)
        return self._execute(sql, params)

    def query_factor_cross_section(self, factor_ids: List[str],
                                    kline_type: str = "K_DAY",
                                    date: str = None) -> pd.DataFrame:
        """多因子截面数据（宽表）

        一次查询获取多只股票在多个因子上的值，适合做因子相关性分析。

        Args:
            factor_ids: 因子 ID 列表
            kline_type: K 线类型
            date: 日期，None 取最新

        Returns:
            DataFrame[code, factor1, factor2, ...]
        """
        if not factor_ids:
            return pd.DataFrame()

        # 用 PIVOT 的方式：每个 factor_id 作为一列
        pivot_cols = ", ".join([
            f"MAX(CASE WHEN factor_id = '{fid}' THEN value END) AS \"{fid}\""
            for fid in factor_ids
        ])

        date_filter = ""
        params = [kline_type]
        if date:
            date_filter = "AND time_key = ?"
            params.append(date)
        else:
            date_filter = """AND time_key = (
                SELECT MAX(time_key) FROM sqlite_db.factor_value
                WHERE kline_type = ?
            )"""
            params.append(kline_type)

        placeholders = ", ".join(["?"] * len(factor_ids))
        sql = f"""
            SELECT code, {pivot_cols}
            FROM sqlite_db.factor_value
            WHERE kline_type = ? AND factor_id IN ({placeholders})
            {date_filter}
            GROUP BY code
            ORDER BY code
        """
        params = [kline_type] + factor_ids + params[1:]
        return self._execute(sql, params)

    # ==================================================================
    #  交易分析查询
    # ==================================================================

    def query_trade_summary(self) -> pd.DataFrame:
        """交易记录汇总统计（替代 get_trade_summary 的分析部分）

        单次 SQL 完成按类型 + 按股票的聚合，避免 SQLite 的多次全表扫描。

        Returns:
            DataFrame[business_type, code, name, count, total_amount, buy_amount, sell_amount]
        """
        sql = """
            SELECT
                business_type,
                code,
                name,
                COUNT(*) AS count,
                SUM(amount) AS total_amount,
                SUM(CASE WHEN business_type LIKE '%买%' THEN amount ELSE 0 END) AS buy_amount,
                SUM(CASE WHEN business_type LIKE '%卖%' THEN amount ELSE 0 END) AS sell_amount
            FROM sqlite_db.trade_records
            WHERE code != ''
            GROUP BY business_type, code, name
            ORDER BY count DESC
        """
        return self._execute(sql)

    def query_monthly_pnl(self) -> pd.DataFrame:
        """按月统计交易盈亏

        利用 DuckDB 日期函数做月度聚合。

        Returns:
            DataFrame[month, trade_count, total_pnl, win_count, win_rate]
        """
        sql = """
            SELECT
                DATE_TRUNC('month', CAST(settle_date AS DATE)) AS month,
                COUNT(*) AS trade_count,
                SUM(amount) AS total_amount,
                SUM(CASE WHEN business_type LIKE '%买%' THEN 1 ELSE 0 END) AS buy_count,
                SUM(CASE WHEN business_type LIKE '%卖%' THEN 1 ELSE 0 END) AS sell_count
            FROM sqlite_db.trade_records
            GROUP BY month
            ORDER BY month
        """
        return self._execute(sql)

    # ==================================================================
    #  数据概览查询
    # ==================================================================

    def query_data_summary(self) -> dict:
        """数据概览（替代 get_data_summary 的分析部分）

        用 DuckDB 并行执行多个聚合查询，比 SQLite 串行快。

        Returns:
            dict 格式的摘要数据
        """
        summary = {}

        # K 线数据统计
        try:
            df = self._execute("""
                SELECT code, kline_type,
                       COUNT(*) AS cnt,
                       MIN(time_key) AS earliest,
                       MAX(time_key) AS latest
                FROM sqlite_db.kline_cache
                GROUP BY code, kline_type
                ORDER BY code, kline_type
            """)
            summary['kline_data'] = df.to_dict('records') if not df.empty else []
        except Exception:
            summary['kline_data'] = []

        # 统计结果
        try:
            df = self._execute("""
                SELECT code, stat_type, granularity, COUNT(*) AS cnt
                FROM sqlite_db.stat_results
                GROUP BY code, stat_type, granularity
            """)
            summary['stat_data'] = df.to_dict('records') if not df.empty else []
        except Exception:
            summary['stat_data'] = []

        # 表级行数统计（一次性获取所有表的大小）
        try:
            tables = [
                'kline_cache', 'factor_value', 'trade_records',
                'event_log', 'event_evaluation', 'stat_results',
                'capital_flow_cache', 'backtest_results',
            ]
            table_stats = {}
            for table in tables:
                try:
                    df = self._execute(
                        f"SELECT COUNT(*) AS cnt FROM sqlite_db.{table}"
                    )
                    table_stats[table] = int(df.iloc[0]['cnt']) if not df.empty else 0
                except Exception:
                    table_stats[table] = 0
            summary['table_row_counts'] = table_stats
        except Exception:
            summary['table_row_counts'] = {}

        return summary

    # ==================================================================
    #  事件分析查询
    # ==================================================================

    def query_event_win_rate_ranking(self, kline_type: str = "K_DAY",
                                      hold_period: int = 5,
                                      top_n: int = 20) -> pd.DataFrame:
        """事件胜率排名

        Args:
            kline_type: K 线类型
            hold_period: 持有周期
            top_n: 返回前 N 名

        Returns:
            DataFrame[code, feature_id, sub_type, win_rate, avg_return, sample_size]
        """
        sql = """
            SELECT code, feature_id, sub_type,
                   win_rate, avg_return, sample_size,
                   RANK() OVER (ORDER BY win_rate DESC) AS rank
            FROM sqlite_db.event_evaluation
            WHERE kline_type = ? AND hold_period = ?
              AND sample_size >= 10
            ORDER BY rank
            LIMIT ?
        """
        return self._execute(sql, [kline_type, hold_period, top_n])

    # ==================================================================
    #  健康检查
    # ==================================================================

    def health_check(self) -> dict:
        """DuckDB 引擎健康检查

        Returns:
            {"available": bool, "version": str, "sqlite_path": str, "tables_accessible": int}
        """
        result = {
            "available": self._duckdb_available,
            "sqlite_path": self.sqlite_db_path,
            "engine": "duckdb" if self._duckdb_available else "sqlite_fallback",
        }

        if self._duckdb_available:
            try:
                import duckdb
                result["version"] = duckdb.__version__
                # 测试 ATTACH 是否正常
                df = self._execute(
                    "SELECT COUNT(*) AS cnt FROM sqlite_db.kline_cache"
                )
                result["tables_accessible"] = int(df.iloc[0]["cnt"]) if not df.empty else 0
            except Exception as e:
                result["error"] = str(e)

        return result
