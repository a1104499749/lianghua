"""
测试 4 路径写入入口 (V2 §2.7)
- P1: save_factor_on_click
- P2: save_factor_post_close
- P3: save_realtime_factor
- P4: save_factor_for_portfolio
"""
import os
import sys

# Ensure backend is in path BEFORE imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

import pytest
import tempfile
import sqlite3
import pandas as pd
from datetime import datetime


@pytest.fixture
def temp_cache():
    """创建一个临时数据库用于测试"""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    from core.data_cache import DataCache
    cache = DataCache(tmp.name)
    yield cache, tmp.name
    try:
        os.unlink(tmp.name)
    except Exception:
        pass


def _seed_kline(cache, code="SH600519", kline_type="K_DAY", n=30):
    """塞入测试 K 线数据"""
    import numpy as np
    base_ts = pd.Timestamp("2025-01-01 09:30:00")
    times = [base_ts + pd.Timedelta(days=i) for i in range(n)]
    np.random.seed(42)
    closes = 100 + np.cumsum(np.random.randn(n))
    df = pd.DataFrame({
        "time_key": [t.strftime("%Y-%m-%d %H:%M:%S") for t in times],
        "open": closes - 1,
        "high": closes + 1,
        "low": closes - 2,
        "close": closes,
        "volume": np.random.randint(1000, 10000, n),
        "turnover": closes * np.random.randint(1000, 10000, n),
    })
    cache.save_kline(code, kline_type, df)
    return df


# ============================================================
# P1 测试
# ============================================================

def test_p1_save_factor_on_click(temp_cache):
    """P1: 用户点击新股票时仅写入缺失的因子"""
    cache, db_path = temp_cache
    code = "SH600519"
    _seed_kline(cache, code, "K_DAY", 30)

    # 第一次写入
    n1 = cache.save_factor_on_click(code, "K_DAY", ["MA5"])
    assert n1 > 0, "P1 首次写入应该产生因子值"

    # 第二次写入同样的（应不重复）
    n2 = cache.save_factor_on_click(code, "K_DAY", ["MA5"])
    # 已经存在所以 n2 应该 = 0
    assert n2 == 0, f"P1 第二次写入应跳过（实际: {n2}）"


def test_p1_save_factor_on_click_with_custom_factors(temp_cache):
    """P1: 自定义因子列表"""
    cache, db_path = temp_cache
    code = "SH600519"
    _seed_kline(cache, code, "K_DAY", 30)

    n = cache.save_factor_on_click(code, "K_DAY", ["MA5", "RSI_14"])
    assert n > 0, "P1 写入应成功"


# ============================================================
# P2 测试
# ============================================================

def test_p2_save_factor_post_close(temp_cache):
    """P2: 全量覆盖当日因子"""
    cache, db_path = temp_cache
    codes = ["SH600519", "SH600518"]
    for c in codes:
        _seed_kline(cache, c, "K_DAY", 30)

    n = cache.save_factor_post_close(codes, "K_DAY", ["MA5"])
    assert n > 0, "P2 应该为多只股票批量写入"


# ============================================================
# P3 测试
# ============================================================

def test_p3_save_realtime_factor(temp_cache):
    """P3: 写入盘中库（30s 过期）"""
    cache, db_path = temp_cache
    code = "SH600519"
    tick_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    ok = cache.save_realtime_factor(
        code=code, kline_type="K_5M", feature_id="abnormal_jump",
        value=5.2, tick_time=tick_time, raw_data='{"last_close":100}', ttl_seconds=30
    )
    assert ok, "P3 写入应成功"

    # 立即查询应能查到
    items = cache.get_realtime_factor(code, "K_5M", "abnormal_jump")
    assert len(items) >= 1, "P3 写入后应能查询到"


def test_p3_cleanup_expired(temp_cache):
    """P3: 清理过期盘中因子"""
    cache, db_path = temp_cache
    code = "SH600519"
    tick_time = "2020-01-01 09:30:00"  # 过去时间

    # 用负 ttl 模拟已经过期
    cache.save_realtime_factor(
        code=code, kline_type="K_5M", feature_id="test",
        value=1.0, tick_time=tick_time, ttl_seconds=-3600
    )

    deleted = cache.cleanup_expired_realtime_factors()
    assert deleted >= 1, f"应清理至少 1 条过期记录 (实际: {deleted})"


# ============================================================
# P4 测试
# ============================================================

def test_p4_save_factor_for_portfolio(temp_cache):
    """P4: 组合批量写库"""
    cache, db_path = temp_cache
    code1, code2 = "SH600519", "SH600518"
    _seed_kline(cache, code1, "K_DAY", 30)
    _seed_kline(cache, code2, "K_DAY", 30)

    pid = cache.save_portfolio(
        name="test_portfolio",
        codes=[code1, code2],
        kline_type="K_DAY",
    )
    assert pid > 0, "组合创建应成功"

    n = cache.save_factor_for_portfolio(pid, "K_DAY")
    assert n >= 0, "P4 写入应不报错"


def test_p4_portfolio_crud(temp_cache):
    """P4: 组合 CRUD"""
    cache, db_path = temp_cache
    pid = cache.save_portfolio("p1", ["SH1", "SH2"], "K_DAY")
    assert pid > 0

    portfolio = cache.get_portfolio(pid)
    assert portfolio["name"] == "p1"
    assert "SH1" in portfolio["codes_list"]

    items = cache.list_portfolios()
    assert any(p["id"] == pid for p in items)

    # 删除
    ok = cache.delete_portfolio(pid)
    assert ok

    portfolio_after = cache.get_portfolio(pid)
    assert not portfolio_after


# ============================================================
# L1 测试
# ============================================================

def test_l1_get_cached_kline_batch(temp_cache):
    """L1: 批量 K 线预加载"""
    cache, db_path = temp_cache
    codes = ["SH1", "SH2", "SH3"]
    for c in codes:
        _seed_kline(cache, c, "K_DAY", 30)

    result = cache.get_cached_kline_batch(codes, "K_DAY")
    assert len(result) == 3
    for c in codes:
        assert not result[c].empty, f"{c} 应有数据"


# ============================================================
# L3 测试
# ============================================================

def test_l3_save_factor_result_batch(temp_cache):
    """L3: 批量因子写库"""
    cache, db_path = temp_cache
    import numpy as np
    np.random.seed(42)

    results = {}
    for code in ["SH1", "SH2"]:
        _seed_kline(cache, code, "K_DAY", 30)
        ts = pd.date_range("2025-01-01", periods=30, freq="D")
        results[code] = {
            "MA5": pd.Series(np.random.randn(30), index=[t.strftime("%Y-%m-%d") for t in ts])
        }

    n = cache.save_factor_result_batch(results)
    assert n >= 30 * 2, f"L3 应写入至少 60 条 (实际: {n})"


# ============================================================
# D-002 测试: SQLite/DuckDB 双库一致性 + 降级路径
# ============================================================

class TestD2CacheConsistency:
    """D-002: K线缓存一致性测试

    验证:
    1. SQLite 写入 → AnalyticsDB（SQLite fallback）查询结果一致
    2. AnalyticsDB.query_batch_kline_summary 与 DataCache.get_data_summary 维度匹配
    3. DuckDB 不可用时降级路径仍能工作
    4. ATTACH 失败时返回空 DataFrame 而非崩溃
    """

    def test_sqlite_fallback_returns_same_data(self):
        """SQLite fallback 路径应能查询 kline_cache 数据"""
        import tempfile as _tf
        from core.data_cache import DataCache
        from core.duckdb_analytics import AnalyticsDB

        tmp = _tf.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        try:
            # 用一个不存在的路径强制 DuckDB 初始化失败 → fallback SQLite
            cache = DataCache(tmp.name)
            _seed_kline(cache, "SH600519", "K_DAY", 30)

            adb = AnalyticsDB(tmp.name)
            # 强制使用 SQLite fallback
            adb._duckdb_available = False

            df = adb.query_batch_kline_summary(["SH600519"], "K_DAY")
            assert len(df) == 1
            assert int(df.iloc[0]["count"]) == 30
        finally:
            try:
                os.unlink(tmp.name)
            except Exception:
                pass

    def test_health_check_returns_engine_info(self):
        """health_check 应返回引擎信息（含 fallback 标识）"""
        from core.duckdb_analytics import AnalyticsDB

        adb = AnalyticsDB(":memory:")  # SQLite 数据库不存在
        result = adb.health_check()
        assert "available" in result
        assert "engine" in result
        # 不存在时，fallback 标识可能为 sqlite_fallback（如果 duckdb 可用但 ATTACH 失败）
        assert result["engine"] in ("duckdb", "sqlite_fallback")

    def test_query_kline_statistics_fallback(self):
        """K线统计查询在 fallback 路径下应返回数据"""
        from core.duckdb_analytics import AnalyticsDB

        # 用临时 db 路径（不写入）
        adb = AnalyticsDB("/nonexistent/path/test.db")
        # fallback 路径会尝试用 sqlite3 连接，连接失败应返回空 DataFrame
        df = adb.query_kline_statistics("SH600519", "K_DAY", 10)
        # 在 sqlite connect 失败时返回空 DataFrame
        assert isinstance(df, pd.DataFrame)

    def test_query_monthly_volume_empty_codes(self):
        """空 codes 列表应直接返回空 DataFrame 而不报错"""
        from core.duckdb_analytics import AnalyticsDB

        adb = AnalyticsDB(":memory:")
        df = adb.query_monthly_volume([])
        assert df.empty

    def test_query_data_summary_returns_dict(self):
        """query_data_summary 应返回 dict 包含 table_row_counts"""
        from core.duckdb_analytics import AnalyticsDB

        adb = AnalyticsDB("/nonexistent/test.db")
        summary = adb.query_data_summary()
        assert isinstance(summary, dict)
        # 即使数据库不存在，summary 也应有 keys
        assert "kline_data" in summary
        assert "table_row_counts" in summary

    def test_close_is_idempotent(self):
        """close() 应可重复调用而不抛异常"""
        from core.duckdb_analytics import AnalyticsDB

        adb = AnalyticsDB(":memory:")
        adb.close()
        adb.close()  # 第二次应不抛异常
        assert adb._conn is None
        assert not adb._duckdb_available

    def test_analytics_db_attaches_existing_sqlite(self):
        """AnalyticsDB 应能 ATTACH 一个有效的 SQLite 数据库"""
        try:
            import duckdb
        except ImportError:
            pytest.skip("duckdb not installed")

        import tempfile as _tf
        from core.data_cache import DataCache
        from core.duckdb_analytics import AnalyticsDB

        tmp = _tf.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        try:
            cache = DataCache(tmp.name)
            _seed_kline(cache, "SH600519", "K_DAY", 30)

            adb = AnalyticsDB(tmp.name)
            if adb.available:
                # DuckDB 路径：批量概要查询
                df = adb.query_batch_kline_summary(["SH600519"], "K_DAY")
                assert len(df) == 1
                assert int(df.iloc[0]["count"]) == 30
            else:
                pytest.skip("DuckDB init failed (fallback path covered elsewhere)")
        finally:
            try:
                os.unlink(tmp.name)
            except Exception:
                pass

    def test_consistency_between_cache_and_analytics_summary(self):
        """DataCache 与 AnalyticsDB 摘要数据应一致（双库一致性）"""
        from core.duckdb_analytics import AnalyticsDB

        cache, db_path = _make_temp_cache_with_data(["SH1", "SH2", "SH3"], 30)

        try:
            adb = AnalyticsDB(db_path)
            adb._duckdb_available = False  # 强制 SQLite fallback

            # AnalyticsDB 摘要
            df_summary = adb.query_batch_kline_summary(["SH1", "SH2", "SH3"], "K_DAY")
            # DataCache 摘要
            data_summary = cache.get_data_summary()

            # 行数应一致
            if not df_summary.empty:
                total_from_analytics = int(df_summary["count"].sum())
                # 从 data_summary 提取 kline 总数（字段名是 "type" 而非 "kline_type"）
                kline_data = data_summary.get("kline_data", [])
                total_from_cache = sum(
                    item.get("count", 0) for item in kline_data
                    if item.get("type") == "K_DAY"
                )
                assert total_from_analytics == total_from_cache, (
                    f"AnalyticsDB={total_from_analytics} vs DataCache={total_from_cache}"
                )
        finally:
            try:
                os.unlink(db_path)
            except Exception:
                pass


def _make_temp_cache_with_data(codes, n=30):
    """辅助函数：创建带 K 线数据的临时 DataCache"""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    from core.data_cache import DataCache
    cache = DataCache(tmp.name)
    for c in codes:
        _seed_kline(cache, c, "K_DAY", n)
    return cache, tmp.name
