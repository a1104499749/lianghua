"""
数据缓存模块测试
- save_kline / get_cached_kline
- save_capital_flow / get_cached_capital_flow
"""
import sys
import os
import tempfile
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from core.data_cache import DataCache
from conftest import make_kline_df, make_capital_flow_df


@pytest.fixture
def cache(tmp_path):
    """每个测试使用独立的临时数据库"""
    db_path = str(tmp_path / "test_cache.db")
    return DataCache(db_path)


# ===== K 线缓存 =====

class TestKlineCache:
    def test_save_and_retrieve(self, cache):
        """保存 K 线后应能原样取回"""
        df = make_kline_df(n=20)
        count = cache.save_kline("SH.601138", "K_DAY", df)
        assert count == 20

        cached = cache.get_cached_kline("SH.601138", "K_DAY")
        assert len(cached) == 20

    def test_save_empty_df(self, cache):
        """保存空 DataFrame 应返回 0"""
        count = cache.save_kline("SH.601138", "K_DAY", pd.DataFrame())
        assert count == 0

    def test_dedup_on_save(self, cache):
        """相同 code+kline_type+time_key 应覆盖而非重复"""
        df = make_kline_df(n=10)
        cache.save_kline("SH.601138", "K_DAY", df)
        cache.save_kline("SH.601138", "K_DAY", df)  # 再次保存
        cached = cache.get_cached_kline("SH.601138", "K_DAY")
        assert len(cached) == 10  # 不应变成 20

    def test_date_range_filter(self, cache):
        """应支持按日期范围过滤"""
        df = make_kline_df(n=30)
        cache.save_kline("SH.601138", "K_DAY", df)

        time_keys = sorted(df["time_key"].tolist())
        start = time_keys[10]
        end = time_keys[20]

        cached = cache.get_cached_kline("SH.601138", "K_DAY", start=start, end=end)
        assert len(cached) == 11  # 10..20 共 11 条

    def test_different_kline_type_isolated(self, cache):
        """不同 kline_type 应隔离存储"""
        df_day = make_kline_df(n=10)
        df_week = make_kline_df(n=5)
        cache.save_kline("SH.601138", "K_DAY", df_day)
        cache.save_kline("SH.601138", "K_WEEK", df_week)

        assert len(cache.get_cached_kline("SH.601138", "K_DAY")) == 10
        assert len(cache.get_cached_kline("SH.601138", "K_WEEK")) == 5

    def test_get_last_cached_time(self, cache):
        """应能获取最新缓存时间"""
        df = make_kline_df(n=10)
        cache.save_kline("SH.601138", "K_DAY", df)
        last_time = cache.get_last_cached_time("SH.601138", "K_DAY")
        assert last_time is not None
        assert last_time == df["time_key"].iloc[-1]

    def test_get_last_cached_time_empty(self, cache):
        """无缓存时应返回 None"""
        result = cache.get_last_cached_time("SH.999999", "K_DAY")
        assert result is None


# ===== 资金流缓存 =====

class TestCapitalFlowCache:
    def test_save_and_retrieve(self, cache):
        df = make_capital_flow_df(n=15)
        count = cache.save_capital_flow("SH.601138", "DAY", df)
        assert count == 15

        cached = cache.get_cached_capital_flow("SH.601138", "DAY")
        assert len(cached) == 15

    def test_save_empty_df(self, cache):
        count = cache.save_capital_flow("SH.601138", "DAY", pd.DataFrame())
        assert count == 0

    def test_dedup_on_save(self, cache):
        df = make_capital_flow_df(n=10)
        cache.save_capital_flow("SH.601138", "DAY", df)
        cache.save_capital_flow("SH.601138", "DAY", df)
        cached = cache.get_cached_capital_flow("SH.601138", "DAY")
        assert len(cached) == 10

    def test_date_range_filter(self, cache):
        df = make_capital_flow_df(n=20)
        cache.save_capital_flow("SH.601138", "DAY", df)
        times = sorted(df["capital_flow_item_time"].tolist())
        cached = cache.get_cached_capital_flow(
            "SH.601138", "DAY", start=times[5], end=times[10]
        )
        assert len(cached) >= 1

    def test_different_period_type_isolated(self, cache):
        df_day = make_capital_flow_df(n=10)
        df_week = make_capital_flow_df(n=5)
        cache.save_capital_flow("SH.601138", "DAY", df_day)
        cache.save_capital_flow("SH.601138", "WEEK", df_week)

        assert len(cache.get_cached_capital_flow("SH.601138", "DAY")) == 10
        assert len(cache.get_cached_capital_flow("SH.601138", "WEEK")) == 5

    def test_nonexistent_code_returns_empty(self, cache):
        cached = cache.get_cached_capital_flow("SH.999999", "DAY")
        assert len(cached) == 0
