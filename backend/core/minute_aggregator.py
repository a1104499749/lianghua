"""
分钟线分档降维 (V2 §6)

将 1 分钟 K 线聚合为 5/15/30 分钟 K 线，并清理 30 天前的 1 分钟原始数据。

设计：
- 输入：kline_cache 表中 kline_type='K_1M' 的历史数据
- 输出：kline_cache 表中 kline_type='K_5M' / 'K_15M' / 'K_30M' 的聚合数据
- 清理：删除 30 天前的 K_1M 原始数据
- 调度：每日盘后由 scheduler.run_minute_kline_aggregation 调用
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

import pandas as pd

logger = logging.getLogger(__name__)


class MinuteKlineAggregator:
    """分钟线分档降维器（V2 §6）

    5 分钟聚合规则（以 09:30 起点的连续 5 分钟）：
    - 09:30-09:34 -> 09:30
    - 09:35-09:39 -> 09:35
    - 09:40-09:44 -> 09:40
    - 10:30-10:34 -> 10:30
    - 13:00-13:04 -> 13:00

    30 分钟聚合规则（以 09:30 / 13:00 起点的连续 30 分钟）：
    - 09:30-09:59 -> 09:30
    - 10:00-10:29 -> 10:00
    - 10:30-10:59 -> 10:30
    - 11:00-11:29 -> 11:00
    - 13:00-13:29 -> 13:00
    - 14:00-14:29 -> 14:00
    - 14:30-14:59 -> 14:30

    15 分钟聚合规则（以 09:30 / 13:00 起点的连续 15 分钟）：
    - 09:30-09:44 -> 09:30
    - 09:45-09:59 -> 09:45
    - 10:00-10:14 -> 10:00
    - 13:00-13:14 -> 13:00
    """

    AGGREGATION_RULES = {
        "K_5M": 5,
        "K_15M": 15,
        "K_30M": 30,
    }

    KEEP_DAYS = 30  # K_1M 保留天数

    def __init__(self, cache):
        self.cache = cache
        self._conn = None

    def aggregate_all(self, target_types: Optional[List[str]] = None) -> Dict[str, Any]:
        """执行所有聚合 + 清理任务

        Args:
            target_types: 要聚合的目标 K 线类型，如 ['K_5M', 'K_15M', 'K_30M']
                          None 表示全部

        Returns:
            {"aggregated": {"K_5M": 1000, ...}, "cleaned": 500, "errors": []}
        """
        if target_types is None:
            target_types = list(self.AGGREGATION_RULES.keys())

        result = {
            "aggregated": {},
            "cleaned": 0,
            "errors": [],
        }

        for tgt in target_types:
            if tgt not in self.AGGREGATION_RULES:
                continue
            try:
                n = self._aggregate_to(tgt)
                result["aggregated"][tgt] = n
            except Exception as e:
                logger.error(f"aggregate {tgt} failed: {e}")
                result["errors"].append({"target": tgt, "error": str(e)})

        try:
            result["cleaned"] = self._cleanup_old_minute_klines()
        except Exception as e:
            logger.error(f"cleanup old K_1M failed: {e}")
            result["errors"].append({"target": "cleanup", "error": str(e)})

        return result

    def _aggregate_to(self, target_type: str) -> int:
        """聚合 K_1M -> target_type"""
        period = self.AGGREGATION_RULES[target_type]
        conn = self.cache._get_conn()
        try:
            klines_by_code = self._fetch_k1m_grouped_by_code(conn)
            total = 0
            for code, df in klines_by_code.items():
                if df.empty:
                    continue
                agg = self._aggregate_one_code(df, period)
                if agg.empty:
                    continue
                n = self._save_aggregated(code, target_type, agg)
                total += n
            return total
        finally:
            conn.close()

    def _fetch_k1m_grouped_by_code(self, conn) -> Dict[str, pd.DataFrame]:
        """拉取所有 K_1M 数据并按 code 分组"""
        cutoff = (datetime.now() - timedelta(days=self.KEEP_DAYS)).strftime("%Y-%m-%d")
        df = pd.read_sql_query("""
            SELECT code, time_key, open, high, low, close, volume, turnover
            FROM kline_cache
            WHERE kline_type = 'K_1M'
              AND time_key < ?
            ORDER BY code, time_key ASC
        """, conn, params=[cutoff + " 00:00:00"])
        if df.empty:
            return {}
        result = {}
        for code, sub in df.groupby("code"):
            result[code] = sub.reset_index(drop=True)
        return result

    def _aggregate_one_code(self, df: pd.DataFrame, period_minutes: int) -> pd.DataFrame:
        """对单只股票 1 分钟线进行聚合

        A股交易时段：
        - 上午: 09:30-11:30
        - 下午: 13:00-15:00
        """
        if df.empty:
            return df

        df = df.copy()
        df["time_key"] = pd.to_datetime(df["time_key"])
        df["bucket_start"] = df["time_key"].apply(
            lambda t: self._bucketize(t, period_minutes)
        )

        agg = df.groupby("bucket_start").agg(
            open=("open", "first"),
            high=("high", "max"),
            low=("low", "min"),
            close=("close", "last"),
            volume=("volume", "sum"),
            turnover=("turnover", "sum"),
        ).reset_index()
        agg = agg.rename(columns={"bucket_start": "time_key"})
        return agg

    def _bucketize(self, ts: pd.Timestamp, period_minutes: int) -> pd.Timestamp:
        """将 1 分钟时间戳映射到对应周期桶的起点

        关键：A 股有 11:30-13:00 的午休时段，不能用 floor/period 直接算
        """
        h, m = ts.hour, ts.minute
        # 上午 09:30-11:30
        if h == 9 and m >= 30:
            start_min = 30
        elif h == 10:
            start_min = 0
        elif h == 11 and m <= 30:
            start_min = 0
        elif h == 11 and m > 30:
            # 11:30 之后视为上午最后一根（聚合到 11:00 起点或 11:30 起点）
            # 我们选择 11:00 起点以避免单个不完整桶
            start_min = 0
        # 下午 13:00-15:00
        elif h == 13:
            start_min = 0
        elif h == 14:
            start_min = 0
        else:
            # 非交易时段（不会发生，仅做保护）
            start_min = 0

        # 计算桶起点：减去 (start_min 或 0) % period_minutes 的余数
        minutes_from_open = h * 60 + m - (9 * 60 + 30)
        bucket_idx = minutes_from_open // period_minutes
        bucket_start_min = 9 * 60 + 30 + bucket_idx * period_minutes

        bucket_h = bucket_start_min // 60
        bucket_m = bucket_start_min % 60
        return ts.replace(hour=bucket_h, minute=bucket_m, second=0, microsecond=0)

    def _save_aggregated(self, code: str, target_type: str, agg: pd.DataFrame) -> int:
        """写入聚合结果到 kline_cache"""
        if agg.empty:
            return 0
        conn = self.cache._get_conn()
        try:
            count = 0
            for _, row in agg.iterrows():
                tk = row["time_key"]
                if isinstance(tk, pd.Timestamp):
                    tk = tk.strftime("%Y-%m-%d %H:%M:%S")
                conn.execute("""
                    INSERT OR REPLACE INTO kline_cache
                    (code, kline_type, time_key, open, high, low, close,
                     volume, turnover, turnover_rate, change_rate, last_close)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0)
                """, (
                    code, target_type, str(tk),
                    float(row["open"]) if row["open"] is not None else None,
                    float(row["high"]) if row["high"] is not None else None,
                    float(row["low"]) if row["low"] is not None else None,
                    float(row["close"]) if row["close"] is not None else None,
                    int(row["volume"]) if row["volume"] is not None else None,
                    float(row["turnover"]) if row["turnover"] is not None else None,
                ))
                count += 1
            conn.commit()
            return count
        finally:
            conn.close()

    def _cleanup_old_minute_klines(self) -> int:
        """清理 KEEP_DAYS 天前的 K_1M 原始数据"""
        conn = self.cache._get_conn()
        try:
            cutoff = (datetime.now() - timedelta(days=self.KEEP_DAYS)).strftime("%Y-%m-%d")
            cursor = conn.execute(
                "DELETE FROM kline_cache WHERE kline_type='K_1M' AND time_key < ?",
                (cutoff + " 00:00:00",)
            )
            deleted = cursor.rowcount
            conn.commit()
            logger.info(f"Cleaned {deleted} K_1M rows older than {self.KEEP_DAYS} days")
            return deleted
        finally:
            conn.close()

    def get_aggregation_stats(self) -> Dict[str, Any]:
        """查询当前各档分钟线的条数（用于监控）"""
        conn = self.cache._get_conn()
        try:
            result = {}
            for kt in ["K_1M", "K_5M", "K_15M", "K_30M"]:
                cursor = conn.execute(
                    "SELECT COUNT(*) FROM kline_cache WHERE kline_type=?",
                    (kt,)
                )
                row = cursor.fetchone()
                result[kt] = row[0] if row else 0
            return result
        finally:
            conn.close()


# ============================================================
# Scheduler 集成
# ============================================================

def run_minute_kline_aggregation(cache=None) -> Dict[str, Any]:
    """定时任务入口：执行分钟线降维 + 清理

    Args:
        cache: DataCache 实例，None 时自动创建

    Returns:
        聚合结果
    """
    if cache is None:
        from core.data_cache import DataCache, _default_db_path
        cache = DataCache(_default_db_path())

    aggregator = MinuteKlineAggregator(cache)
    return aggregator.aggregate_all()
