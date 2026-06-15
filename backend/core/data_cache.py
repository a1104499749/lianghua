"""
数据缓存层 - SQLite
- K线数据缓存
- 资金流数据缓存
- 增量更新
"""
import json
import os
import sqlite3
import logging
from datetime import datetime, timedelta
from typing import Optional, List, Tuple

# 统计算法库
from .stats_algorithms import (
    compute_all_basic_stats,
    backtest_volume_spike,
    compute_support_resistance,
    compute_intraday_layered_stats
)
import pandas as pd
import numpy as np
from scipy import stats as scipy_stats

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

        # ===== 预警规则表 =====
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alert_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                name TEXT NOT NULL,
                period TEXT DEFAULT 'day',
                conditions TEXT NOT NULL,
                logic TEXT DEFAULT 'AND',
                enabled INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # ===== 预警触发日志 =====
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alert_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rule_id INTEGER,
                rule_name TEXT,
                code TEXT NOT NULL,
                trigger_time TEXT DEFAULT CURRENT_TIMESTAMP,
                trigger_data TEXT,
                FOREIGN KEY (rule_id) REFERENCES alert_rules(id) ON DELETE SET NULL
            )
        """)

        # ===== 统计结果表 =====
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stat_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                stat_type TEXT NOT NULL,      -- price/volume/price_volume/capital_flow/risk/backtest/support_resistance/intraday
                granularity TEXT NOT NULL,    -- K_1M/K_5M/K_DAY等
                time_key TEXT NOT NULL,       -- 统计时间维度/范围标识
                data_json TEXT,               -- JSON格式存储完整统计结果
                computed_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(code, stat_type, granularity, time_key)
            )
        """)

        # 数据库迁移：确保stat_results表有所有必要列（兼容旧版本数据库）
        required_columns = {
            'data_json': 'TEXT',
            'computed_at': 'TEXT DEFAULT CURRENT_TIMESTAMP',
        }

        for col_name, col_type in required_columns.items():
            try:
                cursor.execute(f"SELECT {col_name} FROM stat_results LIMIT 1")
            except Exception:
                logger.info(f"Migrating stat_results table: adding {col_name} column...")
                cursor.execute(f"ALTER TABLE stat_results ADD COLUMN {col_name} {col_type}")
                conn.commit()
                logger.info(f"Migration completed: {col_name} column added to stat_results")

        # ===== 统计标注表 =====
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stat_annotations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                annotation_type TEXT NOT NULL,
                time_key TEXT NOT NULL,
                label TEXT,
                description TEXT,
                color TEXT DEFAULT '#f59e0b',
                data_json TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # ===== 数据获取记录 =====
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fetch_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                kline_type TEXT NOT NULL,
                fetch_time TEXT DEFAULT CURRENT_TIMESTAMP,
                record_count INTEGER DEFAULT 0,
                status TEXT DEFAULT 'success',
                error_msg TEXT
            )
        """)

        # ===== 因子计算结果缓存 =====
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS factor_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                factor_name TEXT NOT NULL,
                result_type TEXT NOT NULL,
                params TEXT,
                result_data TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                expires_at TEXT,
                UNIQUE(code, factor_name, result_type, params)
            )
        """)

        # ===== 交易记录表 (从PDF导入的真实交易) =====
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trade_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                settle_date TEXT NOT NULL,
                account TEXT,
                business_type TEXT,
                code TEXT,
                name TEXT,
                price REAL DEFAULT 0,
                quantity REAL DEFAULT 0,
                amount REAL DEFAULT 0,
                balance REAL DEFAULT 0,
                fund_change REAL DEFAULT 0,
                commission REAL DEFAULT 0,
                net_commission REAL DEFAULT 0,
                stamp_tax REAL DEFAULT 0,
                transfer_fee REAL DEFAULT 0,
                currency TEXT DEFAULT 'CNY',
                other_fee REAL DEFAULT 0,
                source_pdf TEXT,
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                UNIQUE(settle_date, code, quantity, amount)
            )
        """)

        # ===== 持仓记录表 (从PDF导入) =====
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS holding_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account TEXT,
                market TEXT,
                sec_account TEXT,
                name TEXT,
                code TEXT,
                sec_type TEXT,
                balance REAL DEFAULT 0,
                available REAL DEFAULT 0,
                market_value REAL DEFAULT 0,
                cost_price REAL DEFAULT 0,
                latest_price REAL DEFAULT 0,
                profit_loss REAL DEFAULT 0,
                currency TEXT DEFAULT 'CNY',
                source_pdf TEXT,
                snapshot_date TEXT,
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                UNIQUE(code, account, snapshot_date)
            )
        """)

        # ===== 利润表 =====
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS financial_income (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                report_date TEXT NOT NULL,
                announce_date TEXT,
                revenue REAL, cost_of_revenue REAL, gross_profit REAL,
                operating_expense REAL, operating_profit REAL,
                net_profit REAL, net_profit_attr REAL,
                eps_basic REAL, eps_diluted REAL,
                raw_json TEXT,
                created_at TEXT DEFAULT (datetime('now','localtime')),
                UNIQUE(code, report_date)
            )
        """)

        # ===== 资产负债表 =====
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS financial_balance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                report_date TEXT NOT NULL,
                total_assets REAL, total_liabilities REAL, total_equity REAL,
                current_assets REAL, current_liabilities REAL,
                cash_and_equivalents REAL, inventory REAL, accounts_receivable REAL,
                debt_to_equity REAL,
                raw_json TEXT,
                created_at TEXT DEFAULT (datetime('now','localtime')),
                UNIQUE(code, report_date)
            )
        """)

        # ===== 现金流量表 =====
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS financial_cashflow (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                report_date TEXT NOT NULL,
                operating_cashflow REAL, investing_cashflow REAL, financing_cashflow REAL,
                free_cashflow REAL, capex REAL,
                raw_json TEXT,
                created_at TEXT DEFAULT (datetime('now','localtime')),
                UNIQUE(code, report_date)
            )
        """)

        # ===== 公司概况 =====
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS company_profile (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                name TEXT, market TEXT, industry TEXT, sector TEXT,
                description TEXT, website TEXT, employees INTEGER,
                ipo_date TEXT, market_cap REAL, shares_outstanding REAL,
                raw_json TEXT,
                updated_at TEXT DEFAULT (datetime('now','localtime'))
            )
        """)

        # 索引
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_kline_code_type ON kline_cache(code, kline_type)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_kline_time ON kline_cache(time_key)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_capital_code ON capital_flow_cache(code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_anomaly_code ON anomaly_events(code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_alert_rules_code ON alert_rules(code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_alert_logs_code ON alert_logs(code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_alert_logs_time ON alert_logs(trigger_time)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_stat_code_type ON stat_results(code, stat_type, granularity)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_stat_time ON stat_results(time_key)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_annotation_code ON stat_annotations(code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_fetch_log_code ON fetch_log(code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_factor_code_name ON factor_results(code, factor_name)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_trade_code ON trade_records(code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_trade_date ON trade_records(settle_date)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_holding_code ON holding_records(code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_financial_income_code ON financial_income(code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_financial_balance_code ON financial_balance(code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_financial_cashflow_code ON financial_cashflow(code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_company_profile_code ON company_profile(code)")

        # ===== 因子系统表 (来自 data/schema_factor_system.sql) =====
        self._init_factor_system_tables(cursor)

        conn.commit()
        conn.close()
        logger.info(f"Database initialized at {self.db_path}")

    def _init_factor_system_tables(self, cursor):
        """初始化因子系统的 5 张表（factor_value / event_log / event_evaluation / signal_subscription / precompute_task）"""
        # 1. 因子值缓存表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS factor_value (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                kline_type TEXT NOT NULL,
                factor_id TEXT NOT NULL,
                params_hash TEXT NOT NULL DEFAULT '',
                time_key TEXT NOT NULL,
                value REAL,
                created_at TEXT DEFAULT (datetime('now')),
                UNIQUE(code, kline_type, factor_id, params_hash, time_key)
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_fv_code_ktype_factor ON factor_value(code, kline_type, factor_id, params_hash)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_fv_time ON factor_value(time_key)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_fv_factor ON factor_value(factor_id)")

        # 2. 事件日志表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS event_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                kline_type TEXT NOT NULL,
                feature_id TEXT NOT NULL,
                sub_type TEXT NOT NULL,
                direction INTEGER NOT NULL DEFAULT 0,
                params_hash TEXT NOT NULL DEFAULT '',
                params_json TEXT DEFAULT '{}',
                time_key TEXT NOT NULL,
                trigger_price REAL,
                factor_values TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                UNIQUE(code, kline_type, feature_id, sub_type, params_hash, time_key)
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_el_code_type_feature ON event_log(code, kline_type, feature_id, params_hash)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_el_time ON event_log(time_key)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_el_sub_type ON event_log(feature_id, sub_type)")

        # 3. 事件评测表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS event_evaluation (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                kline_type TEXT NOT NULL,
                feature_id TEXT NOT NULL,
                sub_type TEXT NOT NULL,
                params_hash TEXT NOT NULL DEFAULT '',
                hold_period INTEGER NOT NULL,
                sample_size INTEGER,
                win_count INTEGER,
                win_rate REAL,
                avg_return REAL,
                median_return REAL,
                max_return REAL,
                min_return REAL,
                profit_loss_ratio REAL,
                event_ids_json TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now')),
                UNIQUE(code, kline_type, feature_id, sub_type, params_hash, hold_period)
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_ee_lookup ON event_evaluation(code, kline_type, feature_id, sub_type, params_hash, hold_period)")

        # 4. 信号订阅表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS signal_subscription (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                kline_type TEXT NOT NULL,
                feature_id TEXT NOT NULL,
                sub_type TEXT DEFAULT '',
                params_json TEXT NOT NULL DEFAULT '{}',
                params_hash TEXT NOT NULL DEFAULT '',
                direction TEXT NOT NULL DEFAULT 'both',
                alert_enabled INTEGER NOT NULL DEFAULT 1,
                enabled INTEGER NOT NULL DEFAULT 1,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            )
        """)
        # v1.1.1 修复：先清理历史遗留的重复订阅行（保留 id 最大的），再创建唯一索引
        # 老版本无 UNIQUE 约束时同一 (code, kline_type, feature_id, sub_type, params_hash) 会插入多行
        cursor.execute("""
            DELETE FROM signal_subscription
            WHERE id NOT IN (
                SELECT MAX(id) FROM signal_subscription
                GROUP BY code, kline_type, feature_id, sub_type, params_hash
            )
        """)
        # 唯一索引：同一 (code, kline_type, feature_id, sub_type, params_hash) 只允许一条 enabled=1 的记录
        # v1.1 修复：之前无 UNIQUE 约束导致重复订阅会 INSERT OR REPLACE 出新行
        cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_ss_unique ON signal_subscription(code, kline_type, feature_id, sub_type, params_hash)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_ss_code ON signal_subscription(code, kline_type)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_ss_feature ON signal_subscription(feature_id)")

        # 5. 预计算任务队列表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS precompute_task (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT UNIQUE NOT NULL,
                code TEXT NOT NULL,
                kline_type TEXT NOT NULL,
                task_type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                progress INTEGER DEFAULT 0,
                total INTEGER DEFAULT 0,
                detail TEXT,
                error TEXT,
                started_at TEXT,
                finished_at TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_pt_status ON precompute_task(status, created_at)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_pt_code ON precompute_task(code, kline_type)")

        # ===== V2 因子系统新增表 =====

        # 6. 盘中实时因子库（盘后/盘中双轨，expires=30s）
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS realtime_factor (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                kline_type TEXT NOT NULL,
                feature_id TEXT NOT NULL,
                params_hash TEXT NOT NULL DEFAULT '',
                tick_time TEXT NOT NULL,
                value REAL,
                raw_data TEXT,
                computed_at TEXT DEFAULT (datetime('now')),
                expires_at TEXT NOT NULL,
                UNIQUE(code, kline_type, feature_id, params_hash, tick_time)
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_realtime_expires ON realtime_factor(expires_at)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_realtime_code ON realtime_factor(code, kline_type, feature_id, tick_time)")

        # 7. 组合预警表（多只股票共享一组信号）
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS portfolio (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                codes TEXT NOT NULL,
                kline_type TEXT NOT NULL DEFAULT 'K_DAY',
                signal_config TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_portfolio_name ON portfolio(name)")

        # 8. event_log 增加 portfolio_id 列（迁移）
        try:
            cursor.execute("SELECT portfolio_id FROM event_log LIMIT 1")
        except Exception:
            logger.info("Migrating event_log table: adding portfolio_id column...")
            cursor.execute("ALTER TABLE event_log ADD COLUMN portfolio_id INTEGER REFERENCES portfolio(id)")
            # 注意：commit 由调用方 _init_db 统一处理
            logger.info("Migration completed: portfolio_id column added to event_log")

        # 9. batch_progress 表（V2 批量任务进度跟踪）
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS batch_progress (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT UNIQUE NOT NULL,
                total INTEGER NOT NULL DEFAULT 0,
                completed INTEGER NOT NULL DEFAULT 0,
                failed INTEGER NOT NULL DEFAULT 0,
                current_code TEXT,
                eta_seconds INTEGER,
                status TEXT NOT NULL DEFAULT 'running',
                error TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_batch_progress_status ON batch_progress(status, created_at)")

        logger.info("Factor system tables initialized")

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

    def get_kline_date_range(self, code: str, kline_type: str) -> Tuple[Optional[str], Optional[str]]:
        """获取数据库中某股票某K线类型的日期范围（仅日期部分）"""
        conn = self._get_conn()
        cursor = conn.execute(
            "SELECT MIN(DATE(time_key)), MAX(DATE(time_key)) FROM kline_cache WHERE code=? AND kline_type=?",
            (code, kline_type)
        )
        result = cursor.fetchone()
        conn.close()
        return (result[0] if result and result[0] else None, 
                result[1] if result and result[1] else None)

    def find_data_gaps(self, code: str, kline_type: str, 
                       start: str, end: str) -> list:
        """找出数据库中缺失的日期范围
        
        Args:
            code: 股票代码
            kline_type: K线类型
            start: 开始日期 (YYYY-MM-DD)
            end: 结束日期 (YYYY-MM-DD)
            
        Returns:
            List of (gap_start, gap_end) tuples
        """
        from datetime import datetime, timedelta
        
        # 获取数据库中已有数据的日期范围
        min_date, max_date = self.get_kline_date_range(code, kline_type)
        
        if not min_date or not max_date:
            # 数据库中没有数据，整个范围都是缺口
            return [(start, end)]
        
        gaps = []
        start_dt = datetime.strptime(start, '%Y-%m-%d')
        end_dt = datetime.strptime(end, '%Y-%m-%d')
        
        # 处理 min_date/max_date 可能包含时间部分的情况
        min_date_str = min_date[:10] if min_date and len(min_date) >= 10 else min_date
        max_date_str = max_date[:10] if max_date and len(max_date) >= 10 else max_date
        
        min_dt = datetime.strptime(min_date_str, '%Y-%m-%d') if min_date_str else None
        max_dt = datetime.strptime(max_date_str, '%Y-%m-%d') if max_date_str else None
        
        # 情况1: 请求的开始日期早于数据库最小日期 -> 缺口 [start, min_date-1]
        if start_dt < min_dt:
            gap_end = min_dt - timedelta(days=1)
            gaps.append((start, gap_end.strftime('%Y-%m-%d')))
        
        # 情况2: 请求的结束日期晚于数据库最大日期 -> 缺口 [max_date+1, end]
        if end_dt > max_dt:
            gap_start = max_dt + timedelta(days=1)
            gaps.append((gap_start.strftime('%Y-%m-%d'), end))
        
        return gaps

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

    # ===== 预警规则操作 =====

    def save_alert_rule(self, code: str, name: str, period: str,
                        conditions: str, logic: str = 'AND', enabled: int = 1) -> int:
        """保存预警规则，返回 rule_id"""
        conn = self._get_conn()
        cursor = conn.execute("""
            INSERT INTO alert_rules (code, name, period, conditions, logic, enabled)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (code, name, period, conditions, logic, enabled))
        rule_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return rule_id

    def get_alert_rules(self, code: str = None) -> pd.DataFrame:
        """获取预警规则"""
        conn = self._get_conn()
        if code:
            df = pd.read_sql_query(
                "SELECT * FROM alert_rules WHERE code=? ORDER BY created_at DESC",
                conn, params=[code]
            )
        else:
            df = pd.read_sql_query(
                "SELECT * FROM alert_rules ORDER BY created_at DESC", conn
            )
        conn.close()
        return df

    def delete_alert_rule(self, rule_id: int):
        """删除预警规则"""
        conn = self._get_conn()
        conn.execute("DELETE FROM alert_rules WHERE id=?", (rule_id,))
        conn.commit()
        conn.close()

    def toggle_alert_rule(self, rule_id: int) -> int:
        """切换规则启用状态，返回新状态"""
        conn = self._get_conn()
        cursor = conn.execute("SELECT enabled FROM alert_rules WHERE id=?", (rule_id,))
        row = cursor.fetchone()
        if not row:
            conn.close()
            raise ValueError(f"Rule {rule_id} not found")
        new_state = 0 if row[0] else 1
        conn.execute("UPDATE alert_rules SET enabled=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                      (new_state, rule_id))
        conn.commit()
        conn.close()
        return new_state

    # ===== 预警日志操作 =====

    def save_alert_log(self, rule_id: int, rule_name: str, code: str, trigger_data: str):
        """保存预警触发日志"""
        conn = self._get_conn()
        conn.execute("""
            INSERT INTO alert_logs (rule_id, rule_name, code, trigger_data)
            VALUES (?, ?, ?, ?)
        """, (rule_id, rule_name, code, trigger_data))
        conn.commit()
        conn.close()

    def get_alert_logs(self, code: str = None, limit: int = 100) -> pd.DataFrame:
        """获取预警触发历史"""
        conn = self._get_conn()
        if code:
            df = pd.read_sql_query(
                "SELECT * FROM alert_logs WHERE code=? ORDER BY trigger_time DESC LIMIT ?",
                conn, params=[code, limit]
            )
        else:
            df = pd.read_sql_query(
                "SELECT * FROM alert_logs ORDER BY trigger_time DESC LIMIT ?",
                conn, params=[limit]
            )
        conn.close()
        return df

    # ===== 统计结果操作 =====

    def save_stat_result(self, code: str, stat_type: str, granularity: str,
                         time_key: str, data: dict):
        """保存统计结果（使用JSON格式存储完整结果）"""
        import json
        conn = self._get_conn()
        conn.execute("""
            INSERT OR REPLACE INTO stat_results
            (code, stat_type, granularity, time_key, data_json, computed_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (
            code, stat_type, granularity, time_key,
            json.dumps(data, ensure_ascii=False, default=str)
        ))
        conn.commit()
        conn.close()

    def save_stat_results_batch(self, code: str, stat_type: str, granularity: str,
                                records: list):
        """批量保存统计结果"""
        if not records:
            return 0
        import json
        conn = self._get_conn()
        count = 0
        for rec in records:
            try:
                time_key = rec.pop('time_key', '')
                conn.execute("""
                    INSERT OR REPLACE INTO stat_results
                    (code, stat_type, granularity, time_key, data_json, computed_at)
                    VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """, (
                    code, stat_type, granularity, time_key,
                    json.dumps(rec, ensure_ascii=False, default=str)
                ))
                count += 1
            except Exception as e:
                logger.warning(f"Save stat result error: {e}")
        conn.commit()
        conn.close()
        return count

    def clear_stat_results(self, code: str, stat_type: str = None,
                           granularity: str = None) -> int:
        """
        清理指定股票的统计结果
        Args:
            code: 股票代码
            stat_type: 统计类型（None表示全部）
            granularity: K线粒度（None表示全部）
        Returns:
            删除的记录数
        """
        conn = self._get_conn()
        conditions = ["code=?"]
        params = [code]

        if stat_type:
            conditions.append("stat_type=?")
            params.append(stat_type)
        if granularity:
            conditions.append("granularity=?")
            params.append(granularity)

        where_clause = " AND ".join(conditions)
        cursor = conn.execute(f"DELETE FROM stat_results WHERE {where_clause}", params)
        deleted = cursor.rowcount
        conn.commit()
        conn.close()
        logger.info(f"Cleared {deleted} stat results for {code}")
        return deleted

    def get_stat_results(self, code: str, stat_type: str = None,
                         granularity: str = None, start: str = None,
                         end: str = None) -> pd.DataFrame:
        """获取统计结果"""
        conn = self._get_conn()
        query = "SELECT * FROM stat_results WHERE code=?"
        params = [code]

        if stat_type:
            query += " AND stat_type=?"
            params.append(stat_type)
        if granularity:
            query += " AND granularity=?"
            params.append(granularity)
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

    # ===== 统计标注操作 =====

    def save_annotation(self, code: str, annotation_type: str, time_key: str,
                        label: str = "", description: str = "",
                        color: str = "#f59e0b", data_json: str = "") -> int:
        """保存统计标注"""
        conn = self._get_conn()
        cursor = conn.execute("""
            INSERT INTO stat_annotations
            (code, annotation_type, time_key, label, description, color, data_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (code, annotation_type, time_key, label, description, color, data_json))
        ann_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return ann_id

    def get_annotations(self, code: str = None, annotation_type: str = None) -> pd.DataFrame:
        """获取统计标注"""
        conn = self._get_conn()
        query = "SELECT * FROM stat_annotations WHERE 1=1"
        params = []

        if code:
            query += " AND code=?"
            params.append(code)
        if annotation_type:
            query += " AND annotation_type=?"
            params.append(annotation_type)

        query += " ORDER BY time_key DESC"
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        return df

    def delete_annotation(self, ann_id: int):
        """删除标注"""
        conn = self._get_conn()
        conn.execute("DELETE FROM stat_annotations WHERE id=?", (ann_id,))
        conn.commit()
        conn.close()

    # ===== 数据获取记录 =====

    def log_fetch(self, code: str, kline_type: str, record_count: int,
                  status: str = "success", error_msg: str = ""):
        """记录数据获取"""
        conn = self._get_conn()
        conn.execute("""
            INSERT INTO fetch_log (code, kline_type, record_count, status, error_msg)
            VALUES (?, ?, ?, ?, ?)
        """, (code, kline_type, record_count, status, error_msg))
        conn.commit()
        conn.close()

    def get_fetch_log(self, code: str = None, limit: int = 50) -> pd.DataFrame:
        """获取数据获取记录"""
        conn = self._get_conn()
        if code:
            df = pd.read_sql_query(
                "SELECT * FROM fetch_log WHERE code=? ORDER BY fetch_time DESC LIMIT ?",
                conn, params=[code, limit]
            )
        else:
            df = pd.read_sql_query(
                "SELECT * FROM fetch_log ORDER BY fetch_time DESC LIMIT ?",
                conn, params=[limit]
            )
        conn.close()
        return df

    # ===== 统计计算方法 =====

    def compute_price_volume_stats(self, code: str, kline_type: str = "K_DAY",
                                    start: str = None, end: str = None,
                                    save_result: bool = True) -> dict:
        """
        计算量价统计数据
        返回按量和按价的统计结果
        使用 stats_algorithms.py 中的统计算法库

        V2 §2.11.5: 默认 save_result=True（自动入库）
        """
        df = self.get_cached_kline(code, kline_type, start, end)
        if df.empty:
            return {"error": "No data available"}

        # 获取资金流数据
        capital_flow_df = self.get_cached_capital_flow(code, "DAY", start, end)

        # 调用统计算法库计算P0+P1所有统计
        algorithm_stats = compute_all_basic_stats(df, capital_flow_df)

        stats = {
            "code": code,
            "kline_type": kline_type,
            "period": {"start": start, "end": end},
            "count": len(df),
            "price_stats": algorithm_stats.get("price_stats", {}),
            "volume_stats": algorithm_stats.get("volume_stats", {}),
            "change_stats": algorithm_stats.get("change_stats", {}),
            "turnover_stats": algorithm_stats.get("turnover_stats", {}),
            "price_volume_correlation": algorithm_stats.get("price_volume_correlation", {}),
            "capital_flow_stats": algorithm_stats.get("capital_flow_stats", {}),
            "risk_metrics": algorithm_stats.get("risk_metrics", {}),
        }

        # V2 §2.11.5: 默认入库
        if save_result:
            time_key = f"{start or 'start'}_{end or 'end'}"
            self.save_stat_result(code, "price_volume", kline_type, time_key, stats)

        return stats

    # ===== P2 放量回测API =====

    def compute_volume_spike_backtest(self, code: str, kline_type: str = "K_DAY",
                                       start: str = None, end: str = None,
                                       multipliers: list = None, periods: list = None,
                                       save_result: bool = False) -> dict:
        """
        放量回测API
        统计放量信号后持有N周期的胜率和盈亏比
        """
        df = self.get_cached_kline(code, kline_type, start, end)
        if df.empty:
            return {"error": "No data available"}

        # 调用统计算法库
        backtest_results = backtest_volume_spike(df, multipliers, periods)

        result = {
            "code": code,
            "kline_type": kline_type,
            "period": {"start": start, "end": end},
            "sample_count": len(df),
            "backtest_results": backtest_results
        }

        # 持久化保存统计结果
        if save_result:
            time_key = f"{start or 'start'}_{end or 'end'}"
            self.save_stat_result(code, "volume_spike_backtest", kline_type, time_key, result)

        return result

    # ===== P2 支撑压力位API =====

    def compute_support_resistance_levels(self, code: str, kline_type: str = "K_DAY",
                                           start: str = None, end: str = None,
                                           lookback: int = 60,
                                           save_result: bool = False) -> dict:
        """
        支撑压力位统计API
        基于成交量密集区、历史高低点、均线计算支撑压力位
        """
        df = self.get_cached_kline(code, kline_type, start, end)
        if df.empty:
            return {"error": "No data available"}

        # 调用统计算法库
        sr_result = compute_support_resistance(df, lookback)

        result = {
            "code": code,
            "kline_type": kline_type,
            "period": {"start": start, "end": end},
            "lookback": lookback,
            **sr_result
        }

        # 持久化保存统计结果
        if save_result:
            time_key = f"{start or 'start'}_{end or 'end'}"
            self.save_stat_result(code, "support_resistance", kline_type, time_key, result)

        return result

    # ===== P3 分钟线分层统计API =====

    def compute_intraday_layered_stats(self, code: str, granularity: str = "K_1M",
                                        start: str = None, end: str = None,
                                        save_result: bool = False) -> dict:
        """
        分钟线分层统计API（解决1年1分钟线性能问题）
        L1: 按日分组 → L2: 按年聚合 → L3: 全量统计
        性能提升：12万条→250条，提升约500倍
        """
        df = self.get_cached_kline(code, granularity, start, end)
        if df.empty:
            return {"error": "No intraday data available"}

        # 调用分层统计算法
        layered_result = compute_intraday_layered_stats(df)

        result = {
            "code": code,
            "granularity": granularity,
            "period": {"start": start, "end": end},
            **layered_result
        }

        # 持久化保存统计结果
        if save_result:
            time_key = f"{start or 'start'}_{end or 'end'}"
            self.save_stat_result(code, "intraday_layered", granularity, time_key, result)

        return result

    def compute_intraday_stats(self, code: str, granularity: str = "K_1M",
                                date: str = None) -> dict:
        """
        计算分时统计数据
        granularity: K_1M, K_5M, K_30M
        """
        df = self.get_cached_kline(code, granularity, start=date, end=date)
        if df.empty:
            return {"error": "No intraday data"}

        stats = {
            "code": code,
            "granularity": granularity,
            "date": date,
            "count": len(df),
            "volume_distribution": [],
            "price_distribution": [],
        }

        if 'volume' in df.columns and 'close' in df.columns:
            vol = df['volume'].astype(float)
            close = df['close'].astype(float)

            # 分时量分布
            for _, row in df.iterrows():
                stats["volume_distribution"].append({
                    "time": str(row.get('time_key', '')),
                    "volume": float(row.get('volume', 0)),
                    "price": float(row.get('close', 0)),
                })

            # 按价格区间统计成交量
            if len(close) > 0:
                price_min = close.min()
                price_max = close.max()
                price_step = (price_max - price_min) / 10 if price_max > price_min else 1
                for i in range(10):
                    low = price_min + i * price_step
                    high = low + price_step
                    mask = (close >= low) & (close < high)
                    vol_in_range = vol[mask].sum()
                    stats["price_distribution"].append({
                        "range": f"{low:.2f}-{high:.2f}",
                        "volume": float(vol_in_range),
                        "count": int(mask.sum()),
                    })

        return stats

    def get_data_summary(self) -> dict:
        """获取数据概览摘要"""
        conn = self._get_conn()
        summary = {}

        # K线数据统计
        try:
            cursor = conn.execute("""
                SELECT code, kline_type, COUNT(*) as cnt,
                       MIN(time_key) as earliest, MAX(time_key) as latest
                FROM kline_cache
                GROUP BY code, kline_type
                ORDER BY code, kline_type
            """)
            rows = cursor.fetchall()
            summary['kline_data'] = [
                {"code": r[0], "type": r[1], "count": r[2],
                 "earliest": r[3], "latest": r[4]}
                for r in rows
            ]
        except Exception:
            summary['kline_data'] = []

        # 统计结果
        try:
            cursor = conn.execute("""
                SELECT code, stat_type, granularity, COUNT(*) as cnt
                FROM stat_results
                GROUP BY code, stat_type, granularity
            """)
            rows = cursor.fetchall()
            summary['stat_data'] = [
                {"code": r[0], "type": r[1], "granularity": r[2], "count": r[3]}
                for r in rows
            ]
        except Exception:
            summary['stat_data'] = []

        # 标注数量
        try:
            cursor = conn.execute("SELECT COUNT(*) FROM stat_annotations")
            summary['annotation_count'] = cursor.fetchone()[0]
        except Exception:
            summary['annotation_count'] = 0

        # 获取记录
        try:
            cursor = conn.execute("""
                SELECT code, kline_type, fetch_time, record_count, status
                FROM fetch_log ORDER BY fetch_time DESC LIMIT 10
            """)
            rows = cursor.fetchall()
            summary['recent_fetches'] = [
                {"code": r[0], "type": r[1], "time": r[2],
                 "count": r[3], "status": r[4]}
                for r in rows
            ]
        except Exception:
            summary['recent_fetches'] = []

        conn.close()
        return summary

    # ===== 因子结果缓存操作 =====

    def get_cached_factor_result(self, code: str, factor_name: str,
                                  result_type: str, params: dict = None) -> Optional[dict]:
        """获取缓存的因子计算结果

        Args:
            code: 股票代码
            factor_name: 因子名称
            result_type: 结果类型 ('ic'/'layer'/'decay'/'score')
            params: 参数字典

        Returns:
            缓存的结果字典，无缓存返回 None
        """
        conn = self._get_conn()
        params_json = json.dumps(params or {}, sort_keys=True)

        cursor = conn.execute("""
            SELECT result_data FROM factor_results
            WHERE code=? AND factor_name=? AND result_type=? AND params=?
            AND (expires_at IS NULL OR expires_at > datetime('now', 'localtime'))
            ORDER BY created_at DESC LIMIT 1
        """, (code, factor_name, result_type, params_json))

        row = cursor.fetchone()
        conn.close()

        if row:
            try:
                return json.loads(row[0])
            except Exception:
                return None
        return None

    def save_factor_result(self, code: str, factor_name: str,
                           result_type: str, params: dict, result_data: dict,
                           expires_hours: int = 24):
        """保存因子计算结果

        Args:
            code: 股票代码
            factor_name: 因子名称
            result_type: 结果类型
            params: 参数字典
            result_data: 结果数据
            expires_hours: 缓存过期时间(小时)，默认24小时
        """
        conn = self._get_conn()
        params_json = json.dumps(params or {}, sort_keys=True)
        result_json = json.dumps(result_data, ensure_ascii=False, default=str)

        # 计算过期时间
        expires_at = None
        if expires_hours > 0:
            from datetime import datetime, timedelta
            expires_at = (datetime.now() + timedelta(hours=expires_hours)).strftime('%Y-%m-%d %H:%M:%S')

        try:
            conn.execute("""
                INSERT OR REPLACE INTO factor_results
                (code, factor_name, result_type, params, result_data, expires_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (code, factor_name, result_type, params_json, result_json, expires_at))
            conn.commit()
        except Exception as e:
            logger.warning(f"保存因子结果失败: {e}")
        finally:
            conn.close()

    def clear_factor_cache(self, code: str = None, factor_name: str = None):
        """清除因子缓存

        Args:
            code: 指定股票代码，None表示全部
            factor_name: 指定因子名称，None表示全部
        """
        conn = self._get_conn()
        conditions = []
        params = []

        if code:
            conditions.append("code=?")
            params.append(code)
        if factor_name:
            conditions.append("factor_name=?")
            params.append(factor_name)

        where_clause = " AND ".join(conditions) if conditions else "1=1"
        conn.execute(f"DELETE FROM factor_results WHERE {where_clause}", params)
        conn.commit()
        conn.close()

    # ===== 交易记录操作 =====

    def save_trade_records(self, records: list) -> int:
        """批量保存交易记录

        Args:
            records: 交易记录列表，每条记录为字典

        Returns:
            成功保存的记录数
        """
        if not records:
            return 0

        conn = self._get_conn()
        count = 0

        for rec in records:
            try:
                conn.execute("""
                    INSERT OR IGNORE INTO trade_records
                    (settle_date, account, business_type, code, name,
                     price, quantity, amount, balance, fund_change,
                     commission, net_commission, stamp_tax, transfer_fee,
                     currency, other_fee, source_pdf)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    rec.get('交收日期', ''),
                    rec.get('资金账号', ''),
                    rec.get('业务说明', ''),
                    rec.get('证券代码', ''),
                    rec.get('证券名称', ''),
                    rec.get('成交价格', 0),
                    rec.get('成交数量', 0),
                    rec.get('成交金额', 0),
                    rec.get('证券余额', 0),
                    rec.get('资金发生数', 0),
                    rec.get('总佣金', 0),
                    rec.get('净佣金', 0),
                    rec.get('印花税', 0),
                    rec.get('过户费', 0),
                    rec.get('币种', 'CNY'),
                    rec.get('其他费', 0),
                    rec.get('source_pdf', ''),
                ))
                count += 1
            except Exception as e:
                logger.warning(f"保存交易记录失败: {e}")

        conn.commit()
        conn.close()
        return count

    def save_holding_records(self, records: list, snapshot_date: str = None) -> int:
        """批量保存持仓记录

        Args:
            records: 持仓记录列表
            snapshot_date: 快照日期，默认为今天

        Returns:
            成功保存的记录数
        """
        if not records:
            return 0

        if snapshot_date is None:
            from datetime import datetime
            snapshot_date = datetime.now().strftime('%Y%m%d')

        conn = self._get_conn()
        count = 0

        for rec in records:
            try:
                conn.execute("""
                    INSERT OR REPLACE INTO holding_records
                    (account, market, sec_account, name, code, sec_type,
                     balance, available, market_value, cost_price,
                     latest_price, profit_loss, currency, source_pdf, snapshot_date)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    rec.get('资金账号', ''),
                    rec.get('市场', ''),
                    rec.get('证券账号', ''),
                    rec.get('证券名称', ''),
                    rec.get('证券代码', ''),
                    rec.get('证券类别', ''),
                    rec.get('股份余额', 0),
                    rec.get('股份可用', 0),
                    rec.get('市值', 0),
                    rec.get('买入成本', 0),
                    rec.get('最新价', 0),
                    rec.get('浮盈浮亏', 0),
                    rec.get('币种', 'CNY'),
                    rec.get('source_pdf', ''),
                    snapshot_date,
                ))
                count += 1
            except Exception as e:
                logger.warning(f"保存持仓记录失败: {e}")

        conn.commit()
        conn.close()
        return count

    def get_trade_records(self, code: str = None, start_date: str = None,
                          end_date: str = None, limit: int = 1000) -> list:
        """获取交易记录

        Args:
            code: 股票代码，None表示全部
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
            limit: 返回记录数限制

        Returns:
            交易记录列表
        """
        conn = self._get_conn()
        conditions = []
        params = []

        if code:
            conditions.append("code=?")
            params.append(code)
        if start_date:
            conditions.append("settle_date>=?")
            params.append(start_date)
        if end_date:
            conditions.append("settle_date<=?")
            params.append(end_date)

        where_clause = " AND ".join(conditions) if conditions else "1=1"

        cursor = conn.execute(f"""
            SELECT * FROM trade_records
            WHERE {where_clause}
            ORDER BY settle_date DESC, id DESC
            LIMIT ?
        """, params + [limit])

        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        conn.close()

        return [dict(zip(columns, row)) for row in rows]

    def get_holding_records(self, snapshot_date: str = None) -> list:
        """获取持仓记录

        Args:
            snapshot_date: 快照日期，None表示最新

        Returns:
            持仓记录列表
        """
        conn = self._get_conn()

        if snapshot_date is None:
            cursor = conn.execute("""
                SELECT * FROM holding_records
                WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM holding_records)
                ORDER BY market_value DESC
            """)
        else:
            cursor = conn.execute("""
                SELECT * FROM holding_records
                WHERE snapshot_date=?
                ORDER BY market_value DESC
            """, (snapshot_date,))

        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        conn.close()

        return [dict(zip(columns, row)) for row in rows]

    def get_trade_summary(self) -> dict:
        """获取交易记录摘要统计"""
        conn = self._get_conn()

        try:
            # 总记录数
            cursor = conn.execute("SELECT COUNT(*) FROM trade_records")
            total_count = cursor.fetchone()[0]

            # 按业务类型统计
            cursor = conn.execute("""
                SELECT business_type, COUNT(*) as cnt, SUM(amount) as total_amount
                FROM trade_records
                GROUP BY business_type
                ORDER BY cnt DESC
            """)
            by_type = [{"type": r[0], "count": r[1], "amount": r[2]} for r in cursor.fetchall()]

            # 按股票统计
            cursor = conn.execute("""
                SELECT code, name, COUNT(*) as cnt,
                       SUM(CASE WHEN business_type LIKE '%买%' THEN amount ELSE 0 END) as buy_amount,
                       SUM(CASE WHEN business_type LIKE '%卖%' THEN amount ELSE 0 END) as sell_amount
                FROM trade_records
                WHERE code != ''
                GROUP BY code
                ORDER BY cnt DESC
                LIMIT 20
            """)
            by_stock = [{"code": r[0], "name": r[1], "count": r[2],
                        "buy_amount": r[3], "sell_amount": r[4]}
                       for r in cursor.fetchall()]

            # 日期范围
            cursor = conn.execute("""
                SELECT MIN(settle_date), MAX(settle_date) FROM trade_records
            """)
            date_range = cursor.fetchone()

            return {
                "total_count": total_count,
                "by_type": by_type,
                "by_stock": by_stock,
                "date_range": {
                    "start": date_range[0] if date_range else None,
                    "end": date_range[1] if date_range else None,
                }
            }
        except Exception as e:
            logger.warning(f"获取交易摘要失败: {e}")
            return {"total_count": 0, "by_type": [], "by_stock": [], "date_range": {}}
        finally:
            conn.close()

    # ===== 级联删除与统计 =====

    def delete_stock_cascade(self, code: str) -> dict:
        """级联删除指定股票的所有关联数据（17张表）
        Returns: {"tables": {"kline_cache": 150, ...}, "total": 500}
        """
        tables = [
            'kline_cache', 'capital_flow_cache', 'plate_cache',
            'anomaly_events', 'backtest_results', 'alert_rules', 'alert_logs',
            'stat_results', 'stat_annotations', 'factor_results',
            'trade_records', 'holding_records', 'fetch_log',
            'financial_income', 'financial_balance', 'financial_cashflow',
            'company_profile'
        ]
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            result = {}
            total = 0
            for table in tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table} WHERE code=?", (code,))
                count = cursor.fetchone()[0]
                if count > 0:
                    cursor.execute(f"DELETE FROM {table} WHERE code=?", (code,))
                    result[table] = count
                    total += count
            conn.commit()
            return {"tables": result, "total": total}
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()

    def get_stock_data_stats(self, code: str) -> dict:
        """获取指定股票在各表中的数据统计"""
        tables = [
            'kline_cache', 'capital_flow_cache', 'plate_cache',
            'anomaly_events', 'backtest_results', 'alert_rules', 'alert_logs',
            'stat_results', 'stat_annotations', 'factor_results',
            'trade_records', 'holding_records', 'fetch_log',
            'financial_income', 'financial_balance', 'financial_cashflow',
            'company_profile'
        ]
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            result = {}
            total = 0
            for table in tables:
                try:
                    cursor.execute(f"SELECT COUNT(*) FROM {table} WHERE code=?", (code,))
                    count = cursor.fetchone()[0]
                    if count > 0:
                        result[table] = count
                        total += count
                except Exception:
                    pass
            result['_total'] = total
            return result
        finally:
            conn.close()

    # ===== 财务数据操作 =====

    def save_financial_income(self, code: str, records: list) -> int:
        """保存利润表数据"""
        if not records:
            return 0
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            count = 0
            for rec in records:
                cursor.execute("""
                    INSERT OR REPLACE INTO financial_income
                    (code, report_date, announce_date, revenue, cost_of_revenue, gross_profit,
                     operating_expense, operating_profit, net_profit, net_profit_attr,
                     eps_basic, eps_diluted, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    code, rec.get('report_date'), rec.get('announce_date'),
                    rec.get('revenue'), rec.get('cost_of_revenue'), rec.get('gross_profit'),
                    rec.get('operating_expense'), rec.get('operating_profit'),
                    rec.get('net_profit'), rec.get('net_profit_attr'),
                    rec.get('eps_basic'), rec.get('eps_diluted'),
                    rec.get('raw_json')
                ))
                count += 1
            conn.commit()
            return count
        finally:
            conn.close()

    def save_financial_balance(self, code: str, records: list) -> int:
        """保存资产负债表数据"""
        if not records:
            return 0
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            count = 0
            for rec in records:
                cursor.execute("""
                    INSERT OR REPLACE INTO financial_balance
                    (code, report_date, total_assets, total_liabilities, total_equity,
                     current_assets, current_liabilities, cash_and_equivalents,
                     inventory, accounts_receivable, debt_to_equity, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    code, rec.get('report_date'),
                    rec.get('total_assets'), rec.get('total_liabilities'), rec.get('total_equity'),
                    rec.get('current_assets'), rec.get('current_liabilities'),
                    rec.get('cash_and_equivalents'), rec.get('inventory'),
                    rec.get('accounts_receivable'), rec.get('debt_to_equity'),
                    rec.get('raw_json')
                ))
                count += 1
            conn.commit()
            return count
        finally:
            conn.close()

    def save_financial_cashflow(self, code: str, records: list) -> int:
        """保存现金流量表数据"""
        if not records:
            return 0
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            count = 0
            for rec in records:
                cursor.execute("""
                    INSERT OR REPLACE INTO financial_cashflow
                    (code, report_date, operating_cashflow, investing_cashflow,
                     financing_cashflow, free_cashflow, capex, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    code, rec.get('report_date'),
                    rec.get('operating_cashflow'), rec.get('investing_cashflow'),
                    rec.get('financing_cashflow'), rec.get('free_cashflow'),
                    rec.get('capex'), rec.get('raw_json')
                ))
                count += 1
            conn.commit()
            return count
        finally:
            conn.close()

    def save_company_profile(self, code: str, profile: dict) -> bool:
        """保存公司概况"""
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO company_profile
                (code, name, market, industry, sector, description, website,
                 employees, ipo_date, market_cap, shares_outstanding, raw_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                code, profile.get('name'), profile.get('market'),
                profile.get('industry'), profile.get('sector'),
                profile.get('description'), profile.get('website'),
                profile.get('employees'), profile.get('ipo_date'),
                profile.get('market_cap'), profile.get('shares_outstanding'),
                profile.get('raw_json')
            ))
            conn.commit()
            return True
        finally:
            conn.close()

    def get_financial_income(self, code: str, limit: int = 10) -> list:
        """获取利润表"""
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM financial_income WHERE code=? ORDER BY report_date DESC LIMIT ?
            """, (code, limit))
            columns = [d[0] for d in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
        finally:
            conn.close()

    def get_financial_balance(self, code: str, limit: int = 10) -> list:
        """获取资产负债表"""
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM financial_balance WHERE code=? ORDER BY report_date DESC LIMIT ?
            """, (code, limit))
            columns = [d[0] for d in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
        finally:
            conn.close()

    def get_financial_cashflow(self, code: str, limit: int = 10) -> list:
        """获取现金流量表"""
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM financial_cashflow WHERE code=? ORDER BY report_date DESC LIMIT ?
            """, (code, limit))
            columns = [d[0] for d in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
        finally:
            conn.close()

    def get_company_profile_data(self, code: str) -> dict:
        """获取公司概况"""
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM company_profile WHERE code=?", (code,))
            row = cursor.fetchone()
            if row:
                columns = [d[0] for d in cursor.description]
                return dict(zip(columns, row))
            return {}
        finally:
            conn.close()

    # ===================================================================
    # V2 因子系统：4 路径写入入口 + L1/L2/L3 批量基础设施
    # (V2 §2.7, §2.8, §2.6, §4)
    # ===================================================================

    # ---------- factor_value 基础操作 ----------

    def save_factor_value(self, code: str, kline_type: str, factor_id: str,
                          params_hash: str, time_key: str, value: float) -> bool:
        """factor_value 写入单条记录（内部用，业务层禁止直接调用）"""
        try:
            conn = self._get_conn()
            conn.execute("""
                INSERT OR REPLACE INTO factor_value
                (code, kline_type, factor_id, params_hash, time_key, value, created_at)
                VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
            """, (code, kline_type, factor_id, params_hash, time_key, value))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            logger.error(f"save_factor_value error: {e}")
            return False

    def get_factor_value_series(self, code: str, kline_type: str,
                                 factor_id: str, params_hash: str = "",
                                 start: str = None, end: str = None) -> dict:
        """读取单只股票某因子的时间序列"""
        conn = self._get_conn()
        try:
            query = "SELECT time_key, value FROM factor_value WHERE code=? AND kline_type=? AND factor_id=? AND params_hash=?"
            params = [code, kline_type, factor_id, params_hash]
            if start:
                query += " AND time_key >= ?"
                params.append(start)
            if end:
                query += " AND time_key <= ?"
                params.append(end)
            query += " ORDER BY time_key ASC"
            cursor = conn.execute(query, params)
            rows = cursor.fetchall()
            return {r[0]: r[1] for r in rows}
        finally:
            conn.close()

    def has_factor_value(self, code: str, kline_type: str, factor_id: str,
                         params_hash: str, time_key: str) -> bool:
        """判断某 (code, kline_type, factor_id, params_hash, time_key) 是否已存在"""
        conn = self._get_conn()
        try:
            cursor = conn.execute("""
                SELECT 1 FROM factor_value
                WHERE code=? AND kline_type=? AND factor_id=? AND params_hash=? AND time_key=?
                LIMIT 1
            """, (code, kline_type, factor_id, params_hash, time_key))
            return cursor.fetchone() is not None
        finally:
            conn.close()

    # ---------- P1: 点击单股入口 (V2 §2.7) ----------

    def save_factor_on_click(self, code: str, kline_type: str,
                               factor_ids: list = None) -> int:
        """P1: 用户点击新股票时调用，仅写入当日缺失的因子，不重算已有结果

        Args:
            code: 股票代码
            kline_type: K线类型
            factor_ids: 要写入的因子ID列表，None 表示写入所有29 因子

        Returns:
            实际写入的记录数
        """
        if factor_ids is None:
            factor_ids = list(_factor_ids_default())

        # 先在当前 cache 上拿 K 线（保证看到测试数据或实例数据）
        df = self.get_cached_kline(code, kline_type)
        if df is None or df.empty:
            return 0

        from factors.factor_lib import FactorScheduler
        scheduler = FactorScheduler()
        try:
            factor_df = scheduler.compute(df, factor_ids)
        except Exception as e:
            logger.warning(f"save_factor_on_click {code} compute error: {e}")
            return 0

        conn = self._get_conn()
        count = 0
        try:
            for fid in factor_ids:
                if fid not in factor_df.columns:
                    continue
                series = factor_df[fid]
                if series is None or (hasattr(series, "empty") and series.empty):
                    continue
                for tk_idx, val in series.items():
                    if val is None or (isinstance(val, float) and val != val):  # NaN
                        continue
                    # 优先从 DataFrame 查 time_key 列，否则用索引
                    if "time_key" in factor_df.columns:
                        try:
                            tk_str = str(factor_df.loc[tk_idx, "time_key"])[:19]
                        except Exception:
                            tk_str = str(tk_idx)[:19]
                    else:
                        tk_str = str(tk_idx)[:19]
                    # 仅写入当日缺失的
                    if not self.has_factor_value(code, kline_type, fid, "", tk_str):
                        conn.execute("""
                            INSERT OR REPLACE INTO factor_value
                            (code, kline_type, factor_id, params_hash, time_key, value, created_at)
                            VALUES (?, ?, ?, '', ?, ?, datetime('now'))
                        """, (code, kline_type, fid, tk_str, float(val)))
                        count += 1
            conn.commit()
            return count
        finally:
            conn.close()

    # ---------- P2: 盘后定时入口 (V2 §2.7) ----------

    def save_factor_post_close(self, codes: list, kline_type: str,
                                factor_ids: list = None) -> int:
        """P2: 全量覆盖当日因子，盘后权威

        Args:
            codes: 股票代码列表
            kline_type: K线类型
            factor_ids: 要计算的因子列表，None 表示全部 29 因子

        Returns:
            实际写入的记录数
        """
        if factor_ids is None:
            factor_ids = list(_factor_ids_default())
        from factors.factor_lib import FactorScheduler
        scheduler = FactorScheduler()
        total = 0
        for code in codes:
            try:
                df = self.get_cached_kline(code, kline_type)
                if df is None or df.empty:
                    continue
                factor_df = scheduler.compute(df, factor_ids)
                for fid in factor_ids:
                    if fid not in factor_df.columns:
                        continue
                    series = factor_df[fid]
                    if series is None or (hasattr(series, "empty") and series.empty):
                        continue
                    for tk_idx, val in series.items():
                        if val is None or (isinstance(val, float) and val != val):  # NaN
                            continue
                        if "time_key" in factor_df.columns:
                            try:
                                tk_str = str(factor_df.loc[tk_idx, "time_key"])[:19]
                            except Exception:
                                tk_str = str(tk_idx)[:19]
                        else:
                            tk_str = str(tk_idx)[:19]
                        if self.save_factor_value(code, kline_type, fid, "", tk_str, float(val)):
                            total += 1
            except Exception as e:
                logger.warning(f"save_factor_post_close {code} error: {e}")
        return total

    # ---------- P3: 盘中推送入口 (V2 §2.7 + §2.6) ----------

    def save_realtime_factor(self, code: str, kline_type: str, feature_id: str,
                              value: float, tick_time: str,
                              params_hash: str = "", raw_data: str = None,
                              ttl_seconds: int = 30) -> bool:
        """P3: 写入盘中库（expires=30s，可配置）

        Args:
            code: 股票代码
            kline_type: K线类型
            feature_id: 因子/事件ID
            value: 因子值
            tick_time: tick 时间戳
            params_hash: 参数 hash
            raw_data: 异动检测需要的额外字段
            ttl_seconds: 过期时间(秒)，默认 30s

        Returns:
            写入是否成功
        """
        from datetime import datetime, timedelta
        try:
            # 使用 UTC 时间与 SQLite 的 datetime('now') 保持一致
            now_utc = datetime.utcnow()
            expires_at = (now_utc + timedelta(seconds=ttl_seconds)).strftime("%Y-%m-%d %H:%M:%S")
            conn = self._get_conn()
            conn.execute("""
                INSERT OR REPLACE INTO realtime_factor
                (code, kline_type, feature_id, params_hash, tick_time, value, raw_data, computed_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'), ?)
            """, (code, kline_type, feature_id, params_hash, tick_time, value, raw_data, expires_at))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            logger.error(f"save_realtime_factor error: {e}")
            return False

    def get_realtime_factor(self, code: str, kline_type: str, feature_id: str,
                             params_hash: str = "") -> list:
        """获取某只股票某因子的盘中实时值（仅返回未过期的）"""
        conn = self._get_conn()
        try:
            cursor = conn.execute("""
                SELECT tick_time, value, raw_data FROM realtime_factor
                WHERE code=? AND kline_type=? AND feature_id=? AND params_hash=?
                  AND expires_at > datetime('now')
                ORDER BY tick_time DESC LIMIT 100
            """, (code, kline_type, feature_id, params_hash))
            return [{"tick_time": r[0], "value": r[1], "raw_data": r[2]} for r in cursor.fetchall()]
        finally:
            conn.close()

    def cleanup_expired_realtime_factors(self) -> int:
        """清理过期的盘中因子（expires_at < now）"""
        conn = self._get_conn()
        try:
            cursor = conn.execute("DELETE FROM realtime_factor WHERE expires_at < datetime('now')")
            deleted = cursor.rowcount
            conn.commit()
            return deleted
        finally:
            conn.close()

    # ---------- P4: 组合预警入口 (V2 §2.7) ----------

    def save_factor_for_portfolio(self, portfolio_id: int,
                                   kline_type: str = None) -> int:
        """P4: 批量写库多只股票（复用 P2 写库路径）

        Args:
            portfolio_id: 组合ID
            kline_type: K线类型，None 表示使用组合自身配置

        Returns:
            写入的记录数
        """
        portfolio = self.get_portfolio(portfolio_id)
        if not portfolio:
            logger.warning(f"Portfolio {portfolio_id} not found")
            return 0
        codes = portfolio.get("codes_list", [])
        if not codes:
            return 0
        kt = kline_type or portfolio.get("kline_type", "K_DAY")
        return self.save_factor_post_close(codes, kt)

    # ---------- L1: 批量 K 线预加载 (V2 §2.8) ----------

    def get_cached_kline_batch(self, codes: list, kline_type: str,
                                start: str = None, end: str = None) -> dict:
        """L1 基础设施层：一次 SQL 拉取 N 只股票的 K 线

        Args:
            codes: 股票代码列表
            kline_type: K线类型
            start: 起始时间
            end: 结束时间

        Returns:
            Dict[code, pd.DataFrame] - 字典形式返回各股票 K 线
        """
        if not codes:
            return {}
        conn = self._get_conn()
        try:
            # 一次 SQL IN 拉取全部
            placeholders = ",".join(["?"] * len(codes))
            query = f"""
                SELECT * FROM kline_cache
                WHERE code IN ({placeholders}) AND kline_type=?
            """
            params = list(codes) + [kline_type]
            if start:
                query += " AND time_key >= ?"
                params.append(start)
            if end:
                query += " AND time_key <= ?"
                params.append(end)
            query += " ORDER BY code, time_key ASC"
            df = pd.read_sql_query(query, conn, params=params)
            if df.empty:
                return {code: pd.DataFrame() for code in codes}
            # 拆分到各 code
            result = {}
            for code in codes:
                sub = df[df["code"] == code].copy()
                result[code] = sub.reset_index(drop=True)
            return result
        finally:
            conn.close()

    # ---------- L3: 批量因子写库 (V2 §2.8) ----------

    def save_factor_result_batch(self, results: dict) -> int:
        """L3 基础设施层：批量入库因子结果（executemany + 事务）

        Args:
            results: Dict[code, Dict[factor_id, pd.Series(time_key -> value)]]

        Returns:
            写入的记录数
        """
        if not results:
            return 0
        conn = self._get_conn()
        try:
            batch_data = []
            for code, factors in results.items():
                for fid, series in factors.items():
                    if series is None or (hasattr(series, "empty") and series.empty):
                        continue
                    for tk, val in series.items():
                        if val is None or (isinstance(val, float) and val != val):
                            continue
                        batch_data.append((code, fid, "", str(tk)[:19], float(val)))

            if not batch_data:
                return 0
            # executemany 批量插入
            conn.executemany("""
                INSERT OR REPLACE INTO factor_value
                (code, kline_type, factor_id, params_hash, time_key, value, created_at)
                VALUES (?, 'K_DAY', ?, ?, ?, ?, datetime('now'))
            """, [(c, fid, ph, tk, v) for c, fid, ph, tk, v in batch_data])
            count = len(batch_data)
            conn.commit()
            return count
        except Exception as e:
            logger.error(f"save_factor_result_batch error: {e}")
            conn.rollback()
            return 0
        finally:
            conn.close()

    # ---------- 组合管理 (V2 §4) ----------

    def save_portfolio(self, name: str, codes: list, kline_type: str = "K_DAY",
                        signal_config: dict = None) -> int:
        """创建/更新组合

        Returns:
            portfolio_id
        """
        import json
        codes_json = json.dumps(codes, ensure_ascii=False)
        config_json = json.dumps(signal_config or {}, ensure_ascii=False)
        conn = self._get_conn()
        try:
            conn.execute("""
                INSERT OR REPLACE INTO portfolio
                (name, codes, kline_type, signal_config, created_at, updated_at)
                VALUES (?, ?, ?, ?,
                  COALESCE((SELECT created_at FROM portfolio WHERE name=?), datetime('now')),
                  datetime('now'))
            """, (name, codes_json, kline_type, config_json, name))
            cursor = conn.execute("SELECT id FROM portfolio WHERE name=?", (name,))
            row = cursor.fetchone()
            portfolio_id = row[0] if row else 0
            conn.commit()
            return portfolio_id
        finally:
            conn.close()

    def get_portfolio(self, portfolio_id: int) -> dict:
        """获取组合详情"""
        import json
        conn = self._get_conn()
        try:
            cursor = conn.execute("SELECT * FROM portfolio WHERE id=?", (portfolio_id,))
            row = cursor.fetchone()
            if not row:
                return {}
            columns = [d[0] for d in cursor.description]
            result = dict(zip(columns, row))
            try:
                result["codes_list"] = json.loads(result.get("codes") or "[]")
            except Exception:
                result["codes_list"] = []
            try:
                result["signal_config_dict"] = json.loads(result.get("signal_config") or "{}")
            except Exception:
                result["signal_config_dict"] = {}
            return result
        finally:
            conn.close()

    def list_portfolios(self) -> list:
        """列出所有组合"""
        import json
        conn = self._get_conn()
        try:
            cursor = conn.execute("SELECT * FROM portfolio ORDER BY created_at DESC")
            columns = [d[0] for d in cursor.description]
            result = []
            for row in cursor.fetchall():
                item = dict(zip(columns, row))
                try:
                    item["codes_list"] = json.loads(item.get("codes") or "[]")
                except Exception:
                    item["codes_list"] = []
                result.append(item)
            return result
        finally:
            conn.close()

    def delete_portfolio(self, portfolio_id: int) -> bool:
        """删除组合"""
        conn = self._get_conn()
        try:
            conn.execute("DELETE FROM portfolio WHERE id=?", (portfolio_id,))
            conn.commit()
            return True
        except Exception as e:
            logger.error(f"delete_portfolio error: {e}")
            return False
        finally:
            conn.close()

    def get_portfolio_events(self, portfolio_id: int, limit: int = 200) -> list:
        """获取组合内所有股票的事件（V2 §4 API）"""
        portfolio = self.get_portfolio(portfolio_id)
        if not portfolio:
            return []
        codes = portfolio["codes_list"]
        if not codes:
            return []
        conn = self._get_conn()
        try:
            placeholders = ",".join(["?"] * len(codes))
            cursor = conn.execute(f"""
                SELECT * FROM event_log
                WHERE code IN ({placeholders})
                ORDER BY time_key DESC LIMIT ?
            """, codes + [limit])
            columns = [d[0] for d in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
        finally:
            conn.close()

    # ---------- 批量任务进度 ----------

    def init_batch_progress(self, task_id: str, total: int) -> None:
        """初始化批量任务进度"""
        conn = self._get_conn()
        try:
            conn.execute("""
                INSERT OR REPLACE INTO batch_progress
                (task_id, total, completed, failed, status, created_at, updated_at)
                VALUES (?, ?, 0, 0, 'running', datetime('now'), datetime('now'))
            """, (task_id, total))
            conn.commit()
        finally:
            conn.close()

    def update_batch_progress(self, task_id: str, completed: int = None,
                                failed: int = None, current_code: str = None,
                                eta_seconds: int = None, status: str = None) -> None:
        """更新批量任务进度"""
        conn = self._get_conn()
        try:
            updates = ["updated_at=datetime('now')"]
            params = []
            if completed is not None:
                updates.append("completed=?")
                params.append(completed)
            if failed is not None:
                updates.append("failed=?")
                params.append(failed)
            if current_code is not None:
                updates.append("current_code=?")
                params.append(current_code)
            if eta_seconds is not None:
                updates.append("eta_seconds=?")
                params.append(eta_seconds)
            if status is not None:
                updates.append("status=?")
                params.append(status)
            params.append(task_id)
            conn.execute(f"UPDATE batch_progress SET {', '.join(updates)} WHERE task_id=?", params)
            conn.commit()
        finally:
            conn.close()

    def get_batch_progress(self, task_id: str) -> dict:
        """获取批量任务进度"""
        conn = self._get_conn()
        try:
            cursor = conn.execute("SELECT * FROM batch_progress WHERE task_id=?", (task_id,))
            row = cursor.fetchone()
            if not row:
                return {}
            columns = [d[0] for d in cursor.description]
            return dict(zip(columns, row))
        finally:
            conn.close()

    # ---------- 因子值表清理 ----------

    def cleanup_old_factor_values(self, days: int = 30) -> int:
        """清理过期的因子值（V2 §2.11.3：factor_results 不清理，但可清理临时结果）"""
        conn = self._get_conn()
        try:
            cursor = conn.execute("""
                DELETE FROM factor_results
                WHERE expires_at IS NOT NULL AND expires_at < datetime('now', '-' || ? || ' days')
            """, (days,))
            deleted = cursor.rowcount
            conn.commit()
            return deleted
        finally:
            conn.close()

    # ---------- event_log 写入 ----------

    def save_event_log(self, code: str, kline_type: str, feature_id: str,
                        sub_type: str, direction: int, params_hash: str,
                        time_key: str, trigger_price: float = None,
                        factor_values: dict = None, params_json: str = "{}",
                        portfolio_id: int = None) -> int:
        """写入 event_log 单条记录（service 层调用）"""
        import json
        conn = self._get_conn()
        try:
            fv_json = json.dumps(factor_values or {}, ensure_ascii=False, default=str)
            cursor = conn.execute("""
                INSERT OR IGNORE INTO event_log
                (code, kline_type, feature_id, sub_type, direction, params_hash, params_json,
                 time_key, trigger_price, factor_values, portfolio_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
            """, (code, kline_type, feature_id, sub_type, direction, params_hash,
                  params_json, time_key, trigger_price, fv_json, portfolio_id))
            conn.commit()
            return cursor.lastrowid
        finally:
            conn.close()

    def save_event_evaluation(self, code: str, kline_type: str, feature_id: str,
                                sub_type: str, params_hash: str, hold_period: int,
                                sample_size: int, win_count: int, win_rate: float,
                                avg_return: float, median_return: float = None,
                                max_return: float = None, min_return: float = None,
                                profit_loss_ratio: float = None,
                                event_ids: list = None) -> int:
        """写入/更新 event_evaluation 单条记录（service 层调用）"""
        import json
        event_ids_json = json.dumps(event_ids or [], ensure_ascii=False)
        conn = self._get_conn()
        try:
            conn.execute("""
                INSERT OR REPLACE INTO event_evaluation
                (code, kline_type, feature_id, sub_type, params_hash, hold_period,
                 sample_size, win_count, win_rate, avg_return, median_return,
                 max_return, min_return, profit_loss_ratio, event_ids_json,
                 created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                  COALESCE((SELECT created_at FROM event_evaluation
                            WHERE code=? AND kline_type=? AND feature_id=? AND sub_type=?
                              AND params_hash=? AND hold_period=?),
                           datetime('now')),
                  datetime('now'))
            """, (code, kline_type, feature_id, sub_type, params_hash, hold_period,
                  sample_size, win_count, win_rate, avg_return, median_return,
                  max_return, min_return, profit_loss_ratio, event_ids_json,
                  code, kline_type, feature_id, sub_type, params_hash, hold_period))
            conn.commit()
            # 返回主键
            cursor = conn.execute("""
                SELECT id FROM event_evaluation
                WHERE code=? AND kline_type=? AND feature_id=? AND sub_type=?
                  AND params_hash=? AND hold_period=?
            """, (code, kline_type, feature_id, sub_type, params_hash, hold_period))
            row = cursor.fetchone()
            return row[0] if row else 0
        finally:
            conn.close()

    # ---------- 因子值溯源（V2 §2.10）----------

    def get_event_evaluation_by_id(self, evaluation_id: int) -> dict:
        """通过主键获取评测结果"""
        conn = self._get_conn()
        try:
            cursor = conn.execute("SELECT * FROM event_evaluation WHERE id=?", (evaluation_id,))
            row = cursor.fetchone()
            if not row:
                return {}
            columns = [d[0] for d in cursor.description]
            return dict(zip(columns, row))
        finally:
            conn.close()

    def get_event_log_by_ids(self, event_ids: list) -> list:
        """通过 ID 列表获取事件"""
        if not event_ids:
            return []
        conn = self._get_conn()
        try:
            placeholders = ",".join(["?"] * len(event_ids))
            cursor = conn.execute(f"SELECT * FROM event_log WHERE id IN ({placeholders})", event_ids)
            columns = [d[0] for d in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
        finally:
            conn.close()

    def get_kline_by_triple(self, code: str, kline_type: str, time_key: str) -> dict:
        """通过 (code, kline_type, time_key) 唯一键获取 K 线"""
        conn = self._get_conn()
        try:
            cursor = conn.execute("""
                SELECT * FROM kline_cache WHERE code=? AND kline_type=? AND time_key=? LIMIT 1
            """, (code, kline_type, time_key))
            row = cursor.fetchone()
            if not row:
                return {}
            columns = [d[0] for d in cursor.description]
            return dict(zip(columns, row))
        finally:
            conn.close()

    def get_event_log_by_triple(self, code: str, kline_type: str,
                                 feature_id: str, sub_type: str,
                                 params_hash: str, time_key: str) -> dict:
        """通过 (code, kline_type, feature_id, sub_type, params_hash, time_key) 获取单条事件"""
        conn = self._get_conn()
        try:
            cursor = conn.execute("""
                SELECT * FROM event_log
                WHERE code=? AND kline_type=? AND feature_id=? AND sub_type=?
                  AND params_hash=? AND time_key=? LIMIT 1
            """, (code, kline_type, feature_id, sub_type, params_hash, time_key))
            row = cursor.fetchone()
            if not row:
                return {}
            columns = [d[0] for d in cursor.description]
            return dict(zip(columns, row))
        finally:
            conn.close()

    def get_factor_value_at(self, code: str, kline_type: str, factor_id: str,
                             time_key: str, params_hash: str = "") -> float:
        """获取某根 K 线的某因子值（用于追溯）"""
        conn = self._get_conn()
        try:
            cursor = conn.execute("""
                SELECT value FROM factor_value
                WHERE code=? AND kline_type=? AND factor_id=? AND params_hash=? AND time_key=?
                LIMIT 1
            """, (code, kline_type, factor_id, params_hash, time_key))
            row = cursor.fetchone()
            return row[0] if row else None
        finally:
            conn.close()


# ===================================================================
# 内部辅助函数（避免循环导入）
# ===================================================================

def _factor_ids_default():
    """默认 29 因子列表（V2 §1.2 与实操手册 §1.2 对齐）"""
    try:
        from factors.factor_lib import FACTOR_REGISTRY
        return list(FACTOR_REGISTRY.keys())
    except Exception:
        return [
            "MA5", "MA10", "MA20", "MA60", "ROC_5", "ROC_20", "BIAS_5", "CLOSE_POS_60",
            "KLEN", "KMID", "KUP", "KLOW", "DOJI",
            "VOL_MA5", "VOL_MA20", "VOL_RATIO_5", "VOL_RATIO_20", "VOL_TREND_5_20",
            "ATR_14", "STD_20", "HL_RATIO", "MAX_DD_20",
            "RSI_14", "MACD_DIF", "MACD_DEA", "KDJ_K", "KDJ_D",
            "MAIN_INFLOW_5", "MAIN_INFLOW_RATIO_5"
        ]


def _compute_factor_inline(code: str, kline_type: str, factor_id: str):
    """行内计算单只股票的单因子（返回 pd.Series）"""
    try:
        from core.data_cache import DataCache
        cache = DataCache(_default_db_path())
        df = cache.get_cached_kline(code, kline_type)
        if df.empty:
            return None
        from factors.factor_lib import FactorScheduler
        scheduler = FactorScheduler()
        result = scheduler.compute(df, [factor_id])
        return result[factor_id] if factor_id in result.columns else None
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.warning(f"_compute_factor_inline({code}, {factor_id}) error: {e}")
        return None


def _compute_factors_inline(code: str, kline_type: str, factor_ids: list) -> dict:
    """行内计算单只股票的多个因子"""
    try:
        from core.data_cache import DataCache
        cache = DataCache(_default_db_path())
        df = cache.get_cached_kline(code, kline_type)
        if df.empty:
            return {}
        from factors.factor_lib import FactorScheduler
        scheduler = FactorScheduler()
        result = scheduler.compute(df, factor_ids)
        return {fid: result[fid] for fid in factor_ids if fid in result.columns}
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.warning(f"_compute_factors_inline({code}) error: {e}")
        return {}


def _default_db_path() -> str:
    """从 config 读取 DB_PATH"""
    try:
        from config import DB_PATH
        return DB_PATH
    except Exception:
        import os
        return os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "lianghua.db")
