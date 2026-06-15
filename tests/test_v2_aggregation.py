"""
测试 1 分钟 K 线聚合 (V2 §6)
- 1 分钟 → 5 分钟
- 1 分钟 → 15 分钟
- 1 分钟 → 30 分钟
- 清理 30 天前 1 分钟原始数据
"""
import os
import sys
import pytest
import tempfile
import sqlite3
import pandas as pd
from datetime import datetime, timedelta

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)


@pytest.fixture
def temp_cache():
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    from core.data_cache import DataCache
    cache = DataCache(tmp.name)
    yield cache, tmp.name
    try:
        os.unlink(tmp.name)
    except Exception:
        pass


def _seed_1m_kline(cache, code="SH600519", date_str="2025-01-15", n_bars=240):
    """塞入一天的 1 分钟 K 线（240 根 = 4 小时交易时段）"""
    base = datetime.strptime(f"{date_str} 09:30:00", "%Y-%m-%d %H:%M:%S")
    rows = []
    price = 100.0
    for i in range(n_bars):
        # 跳过午休 11:30-13:00
        ts = base + timedelta(minutes=i)
        if ts.hour == 11 and ts.minute >= 30:
            ts = base + timedelta(minutes=i + 90)
        if ts.hour == 12:
            continue
        if ts.hour >= 13:
            ts = base + timedelta(minutes=i + 90)
        if ts.hour >= 15:
            break
        rows.append({
            "time_key": ts.strftime("%Y-%m-%d %H:%M:%S"),
            "open": price,
            "high": price + 0.5,
            "low": price - 0.5,
            "close": price + 0.1,
            "volume": 1000 + i,
            "turnover": price * 1000,
        })
        price += 0.1
    df = pd.DataFrame(rows)
    cache.save_kline(code, "K_1M", df)
    return df


def test_aggregate_5m(temp_cache):
    """聚合 1 分钟 → 5 分钟"""
    cache, db_path = temp_cache
    _seed_1m_kline(cache, "SH1", "2025-01-15")

    from core.minute_aggregator import MinuteKlineAggregator
    agg = MinuteKlineAggregator(cache)
    n = agg._aggregate_to("K_5M")
    assert n > 0, f"5 分钟聚合应产生记录 (实际: {n})"


def test_aggregate_15m(temp_cache):
    """聚合 1 分钟 → 15 分钟"""
    cache, db_path = temp_cache
    _seed_1m_kline(cache, "SH1", "2025-01-15")

    from core.minute_aggregator import MinuteKlineAggregator
    agg = MinuteKlineAggregator(cache)
    n = agg._aggregate_to("K_15M")
    assert n > 0, f"15 分钟聚合应产生记录 (实际: {n})"


def test_aggregate_30m(temp_cache):
    """聚合 1 分钟 → 30 分钟"""
    cache, db_path = temp_cache
    _seed_1m_kline(cache, "SH1", "2025-01-15")

    from core.minute_aggregator import MinuteKlineAggregator
    agg = MinuteKlineAggregator(cache)
    n = agg._aggregate_to("K_30M")
    assert n > 0, f"30 分钟聚合应产生记录 (实际: {n})"


def test_aggregate_all(temp_cache):
    """执行全量聚合 + 清理"""
    cache, db_path = temp_cache
    _seed_1m_kline(cache, "SH1", "2025-01-15")

    from core.minute_aggregator import MinuteKlineAggregator
    agg = MinuteKlineAggregator(cache)
    result = agg.aggregate_all()
    assert "K_5M" in result["aggregated"]
    assert "K_15M" in result["aggregated"]
    assert "K_30M" in result["aggregated"]
    # 30 天前的数据才会被清理，本次 1 分钟数据不会被清理
    assert result["cleaned"] >= 0


def test_aggregation_stats(temp_cache):
    """查询聚合统计"""
    cache, db_path = temp_cache
    _seed_1m_kline(cache, "SH1", "2025-01-15")

    from core.minute_aggregator import MinuteKlineAggregator
    agg = MinuteKlineAggregator(cache)
    stats = agg.get_aggregation_stats()
    assert "K_1M" in stats
    assert "K_5M" in stats
    assert stats["K_1M"] > 0


def test_cleanup_old_minute_klines(temp_cache):
    """清理 30 天前的 1 分钟数据"""
    cache, db_path = temp_cache
    old_date = (datetime.now() - timedelta(days=60)).strftime("%Y-%m-%d")
    _seed_1m_kline(cache, "SH1", old_date)

    from core.minute_aggregator import MinuteKlineAggregator
    agg = MinuteKlineAggregator(cache)
    deleted = agg._cleanup_old_minute_klines()
    assert deleted > 0, "应清理 30 天前的 1 分钟数据"
