"""
数据缓存层 - SQLite
- K线数据缓存
- 资金流数据缓存
- 增量更新
"""
import os
import sqlite3
import logging
from datetime import datetime, timedelta
from typing import Optional, List
import pandas as pd

logger = logging.getLogger(__name__)


class DataCache:
    """SQLite 数据缓存"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._init_db()

    def _get_conn(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        """初始化数据库表"""
        conn = self._get_conn()
        cursor = conn.cursor()

        # K线缓存表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS kline_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                name TEXT,
                kline_type TEXT NOT NULL,
                time_key TEXT NOT NULL,
                open REAL, high REAL, low REAL, close REAL,
                pe_ratio REAL, turnover_rate REAL,
                volume INTEGER, turnover REAL,
                change_rate REAL, last_close REAL,
                UNIQUE(code, kline_type, time_key)
            )
        """)

        # 资金流缓存表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS capital_flow_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                period_type TEXT NOT NULL,
                capital_flow_item_time TEXT NOT NULL,
                in_flow REAL, main_in_flow REAL,
                super_in_flow REAL, big_in_flow REAL,
                mid_in_flow REAL, sml_in_flow REAL,
                UNIQUE(code, period_type, capital_flow_item_time)
            )
        """)

        # 板块信息缓存
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS plate_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                plate_code TEXT NOT NULL,
                plate_name TEXT,
                plate_type TEXT,
                UNIQUE(code, plate_code)
            )
        """)

        # 异常事件记录
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS anomaly_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                time TEXT NOT NULL,
                anomaly_type TEXT NOT NULL,
                severity TEXT,
                description TEXT,
                value REAL,
                threshold REAL,
                kline_type TEXT,
                related_data TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 回测结果
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS backtest_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                strategy TEXT NOT NULL,
                code TEXT NOT NULL,
                kline_type TEXT NOT NULL,
                total_trades INTEGER,
                win_trades INTEGER,
                win_rate REAL,
                total_return REAL,
                max_drawdown REAL,
                sharpe_ratio REAL,
                params TEXT,
                run_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 索引
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_kline_code_type ON kline_cache(code, kline_type)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_kline_time ON kline_cache(time_key)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_capital_code ON capital_flow_cache(code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_anomaly_code ON anomaly_events(code)")

        conn.commit()
        conn.close()
        logger.info(f"Database initialized at {self.db_path}")

    # ===== K线缓存操作 =====

    def save_kline(self, code: str, kline_type: str, df: pd.DataFrame):
        """保存K线数据到缓存"""
        if df.empty:
            return 0

        conn = self._get_conn()
        count = 0
        for _, row in df.iterrows():
            try:
                conn.execute("""
                    INSERT OR REPLACE INTO kline_cache
                    (code, kline_type, time_key, open, high, low, close,
                     volume, turnover, turnover_rate, change_rate, last_close)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    code, kline_type,
                    str(row.get('time_key', row.get('time', ''))),
                    row.get('open'), row.get('high'), row.get('low'), row.get('close'),
                    row.get('volume'), row.get('turnover'),
                    row.get('turnover_rate', 0), row.get('change_rate', 0),
                    row.get('last_close', 0)
                ))
                count += 1
            except Exception as e:
                logger.warning(f"Save kline row error: {e}")

        conn.commit()
        conn.close()
        logger.info(f"Cached {count} {kline_type} bars for {code}")
        return count

    def get_cached_kline(
        self,
        code: str,
        kline_type: str,
        start: str = None,
        end: str = None
    ) -> pd.DataFrame:
        """从缓存读取K线数据"""
        conn = self._get_conn()
        query = "SELECT * FROM kline_cache WHERE code=? AND kline_type=?"
        params = [code, kline_type]

        if start:
            query += " AND time_key >= ?"
            params.append(start)
        if end:
            query += " AND time_key <= ?"
            params.append(end)

        query += " ORDER BY time_key ASC"
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        return df

    def get_last_cached_time(self, code: str, kline_type: str) -> Optional[str]:
        """获取缓存中最新的K线时间"""
        conn = self._get_conn()
        cursor = conn.execute(
            "SELECT MAX(time_key) FROM kline_cache WHERE code=? AND kline_type=?",
            (code, kline_type)
        )
        result = cursor.fetchone()
        conn.close()
        return result[0] if result and result[0] else None

    # ===== 资金流缓存操作 =====

    def save_capital_flow(self, code: str, period_type: str, df: pd.DataFrame):
        """保存资金流数据"""
        if df.empty:
            return 0

        conn = self._get_conn()
        count = 0
        for _, row in df.iterrows():
            try:
                conn.execute("""
                    INSERT OR REPLACE INTO capital_flow_cache
                    (code, period_type, capital_flow_item_time, in_flow, main_in_flow,
                     super_in_flow, big_in_flow, mid_in_flow, sml_in_flow)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    code, period_type,
                    str(row.get('capital_flow_item_time', row.get('time', ''))),
                    row.get('in_flow', 0), row.get('main_in_flow', 0),
                    row.get('super_in_flow', 0), row.get('big_in_flow', 0),
                    row.get('mid_in_flow', 0), row.get('sml_in_flow', 0)
                ))
                count += 1
            except Exception as e:
                logger.warning(f"Save capital flow row error: {e}")

        conn.commit()
        conn.close()
        return count

    def get_cached_capital_flow(
        self,
        code: str,
        period_type: str = "DAY",
        start: str = None,
        end: str = None
    ) -> pd.DataFrame:
        """从缓存读取资金流数据"""
        conn = self._get_conn()
        query = "SELECT * FROM capital_flow_cache WHERE code=? AND period_type=?"
        params = [code, period_type]

        if start:
            query += " AND capital_flow_item_time >= ?"
            params.append(start)
        if end:
            query += " AND capital_flow_item_time <= ?"
            params.append(end)

        query += " ORDER BY capital_flow_item_time ASC"
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        return df

    # ===== 板块缓存 =====

    def save_plate_info(self, code: str, plate_data: pd.DataFrame):
        """保存板块信息"""
        if plate_data.empty:
            return
        conn = self._get_conn()
        for _, row in plate_data.iterrows():
            try:
                conn.execute("""
                    INSERT OR REPLACE INTO plate_cache (code, plate_code, plate_name, plate_type)
                    VALUES (?, ?, ?, ?)
                """, (code, row.get('plate_code'), row.get('plate_name'), row.get('plate_type')))
            except Exception as e:
                logger.warning(f"Save plate info error: {e}")
        conn.commit()
        conn.close()

    def get_stock_plates(self, code: str) -> pd.DataFrame:
        """获取股票的板块信息"""
        conn = self._get_conn()
        df = pd.read_sql_query(
            "SELECT * FROM plate_cache WHERE code=?",
            conn, params=[code]
        )
        conn.close()
        return df

    # ===== 板块成分股缓存 =====

    def save_plate_stock_list(self, plate_code: str, stock_df: pd.DataFrame):
        """缓存板块成分股列表"""
        if stock_df.empty:
            return 0
        conn = self._get_conn()
        # 先创建表（如果不存在）
        conn.execute("""
            CREATE TABLE IF NOT EXISTS plate_stock_list (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plate_code TEXT NOT NULL,
                stock_code TEXT NOT NULL,
                stock_name TEXT,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(plate_code, stock_code)
            )
        """)
        count = 0
        for _, row in stock_df.iterrows():
            try:
                conn.execute("""
                    INSERT OR REPLACE INTO plate_stock_list (plate_code, stock_code, stock_name)
                    VALUES (?, ?, ?)
                """, (
                    plate_code,
                    str(row.get('code', row.get('stock_code', ''))),
                    str(row.get('name', row.get('stock_name', '')))
                ))
                count += 1
            except Exception as e:
                logger.warning(f"Save plate stock error: {e}")
        conn.commit()
        conn.close()
        return count

    def get_plate_stock_list(self, plate_code: str) -> pd.DataFrame:
        """获取缓存的板块成分股"""
        conn = self._get_conn()
        try:
            df = pd.read_sql_query(
                "SELECT * FROM plate_stock_list WHERE plate_code=?",
                conn, params=[plate_code]
            )
        except Exception:
            df = pd.DataFrame()
        conn.close()
        return df

    # ===== 行业分析结果缓存 =====

    def save_industry_analysis(self, code: str, plate_code: str, analysis_json: str):
        """保存行业分析结果"""
        conn = self._get_conn()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS industry_analysis_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                plate_code TEXT NOT NULL,
                analysis_json TEXT,
                run_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(code, plate_code)
            )
        """)
        conn.execute("""
            INSERT OR REPLACE INTO industry_analysis_cache (code, plate_code, analysis_json)
            VALUES (?, ?, ?)
        """, (code, plate_code, analysis_json))
        conn.commit()
        conn.close()

    def get_industry_analysis(self, code: str) -> Optional[dict]:
        """获取缓存的行业分析结果"""
        conn = self._get_conn()
        try:
            cursor = conn.execute(
                "SELECT analysis_json, run_at FROM industry_analysis_cache WHERE code=? ORDER BY run_at DESC LIMIT 1",
                (code,)
            )
            row = cursor.fetchone()
            if row:
                import json
                result = json.loads(row[0])
                result['cached_at'] = row[1]
                return result
        except Exception:
            pass
        conn.close()
        return None

    # ===== 异常事件 =====

    def save_anomaly(self, code: str, time: str, anomaly_type: str,
                     severity: str, description: str, value: float,
                     threshold: float, kline_type: str, related_data: str = ""):
        """保存异常事件"""
        conn = self._get_conn()
        conn.execute("""
            INSERT INTO anomaly_events
            (code, time, anomaly_type, severity, description, value, threshold, kline_type, related_data)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (code, time, anomaly_type, severity, description, value, threshold, kline_type, related_data))
        conn.commit()
        conn.close()

    def get_anomalies(self, code: str = None, start: str = None, end: str = None) -> pd.DataFrame:
        """查询异常事件"""
        conn = self._get_conn()
        query = "SELECT * FROM anomaly_events WHERE 1=1"
        params = []

        if code:
            query += " AND code=?"
            params.append(code)
        if start:
            query += " AND time >= ?"
            params.append(start)
        if end:
            query += " AND time <= ?"
            params.append(end)

        query += " ORDER BY time DESC"
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        return df

    # ===== 回测结果 =====

    def save_backtest_result(self, strategy: str, code: str, kline_type: str,
                             total_trades: int, win_trades: int, win_rate: float,
                             total_return: float, max_drawdown: float,
                             sharpe_ratio: float, params: str = ""):
        """保存回测结果"""
        conn = self._get_conn()
        conn.execute("""
            INSERT INTO backtest_results
            (strategy, code, kline_type, total_trades, win_trades, win_rate,
             total_return, max_drawdown, sharpe_ratio, params)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (strategy, code, kline_type, total_trades, win_trades, win_rate,
              total_return, max_drawdown, sharpe_ratio, params))
        conn.commit()
        conn.close()

    def get_backtest_results(self, strategy: str = None, code: str = None) -> pd.DataFrame:
        """查询回测结果"""
        conn = self._get_conn()
        query = "SELECT * FROM backtest_results WHERE 1=1"
        params = []

        if strategy:
            query += " AND strategy=?"
            params.append(strategy)
        if code:
            query += " AND code=?"
            params.append(code)

        query += " ORDER BY run_at DESC"
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        return df
