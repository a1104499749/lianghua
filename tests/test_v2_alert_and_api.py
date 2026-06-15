"""
测试 alert_evaluator 缓存优先 + V2 因子系统 API (V2 §2.4)
- 缓存命中：直接返回 factor_value 表的值
- 缓存未命中：降级到 calc_xxx
- 监控：IndicatorCacheMonitor 记录 hit/miss
"""
import os
import sys
import pytest
import tempfile
import sqlite3
import pandas as pd
import numpy as np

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


def _seed_kline_with_factors(cache, code="SH600519", n=30):
    """塞入 K 线 + 因子值"""
    base = pd.date_range("2025-01-01", periods=n, freq="D")
    np.random.seed(42)
    closes = 100 + np.cumsum(np.random.randn(n))
    df = pd.DataFrame({
        "time_key": [t.strftime("%Y-%m-%d") for t in base],
        "open": closes - 1,
        "high": closes + 1,
        "low": closes - 2,
        "close": closes,
        "volume": np.random.randint(1000, 10000, n),
        "turnover": closes * np.random.randint(1000, 10000, n),
    })
    cache.save_kline(code, "K_DAY", df)

    # 写入 MA5 因子（最新一根）
    latest = base[-1].strftime("%Y-%m-%d")
    ma5_val = float(closes[-5:].mean())
    cache.save_factor_value(code, "K_DAY", "MA5", "", latest, ma5_val)
    return df, latest, ma5_val


# ============================================================
# INDICATOR_TO_FACTOR_ID_MAP 测试
# ============================================================

def test_indicator_to_factor_id_map():
    """indicator 名称能正确映射到 factor_id"""
    from alerts.alert_evaluator import INDICATOR_TO_FACTOR_ID_MAP
    assert INDICATOR_TO_FACTOR_ID_MAP["MA5"] == "MA5"
    assert INDICATOR_TO_FACTOR_ID_MAP["RSI"] == "RSI_14"
    assert INDICATOR_TO_FACTOR_ID_MAP["MACD"] == "MACD_DIF"
    assert INDICATOR_TO_FACTOR_ID_MAP["BIAS"] == "BIAS_5"
    # 异动类不在映射表
    assert "abnormal_jump" not in INDICATOR_TO_FACTOR_ID_MAP


# ============================================================
# _try_query_factor_value 测试
# ============================================================

def test_try_query_factor_value_hit(temp_cache):
    """缓存命中"""
    cache, db_path = temp_cache
    _seed_kline_with_factors(cache)

    import pandas as pd
    from alerts.alert_evaluator import _try_query_factor_value

    df = cache.get_cached_kline("SH600519", "K_DAY")
    result = _try_query_factor_value("MA5", df, code="SH600519", kline_type="K_DAY", db_path=db_path)
    assert result is not None, "缓存命中时应该返回 (current, prev) 元组"
    current, prev = result
    assert current is not None


def test_try_query_factor_value_miss(temp_cache):
    """缓存未命中（DB 中无对应因子）"""
    cache, db_path = temp_cache
    df = pd.DataFrame({
        "time_key": ["2025-01-01"],
        "open": [100.0], "high": [101.0], "low": [99.0], "close": [100.0],
        "volume": [1000], "turnover": [100000.0],
    })
    cache.save_kline("SH1", "K_DAY", df)

    from alerts.alert_evaluator import _try_query_factor_value
    result = _try_query_factor_value("MA5", df, code="SH1", kline_type="K_DAY")
    # 无 MA5 因子值，应返回 None
    assert result is None


# ============================================================
# get_indicator_value 缓存优先测试
# ============================================================

def test_get_indicator_value_uses_cache(temp_cache):
    """get_indicator_value 优先使用缓存"""
    cache, db_path = temp_cache
    df, latest, expected_ma5 = _seed_kline_with_factors(cache)

    from alerts.alert_evaluator import AlertEvaluator

    # 拿完整 K 线
    full_df = cache.get_cached_kline("SH600519", "K_DAY")

    # 应该命中缓存
    val = AlertEvaluator.get_indicator_value(
        full_df, "MA5", {}, code="SH600519", kline_type="K_DAY"
    )
    assert val is not None
    # 缓存值应等于 MA5 计算值
    assert abs(val - expected_ma5) < 0.01


def test_get_indicator_value_fallback_to_calc(temp_cache):
    """缓存未命中降级到 calc_xxx"""
    cache, db_path = temp_cache
    df = pd.DataFrame({
        "time_key": pd.date_range("2025-01-01", periods=20, freq="D").strftime("%Y-%m-%d"),
        "open": [100.0] * 20,
        "high": [101.0] * 20,
        "low": [99.0] * 20,
        "close": [100.0 + i * 0.1 for i in range(20)],
        "volume": [1000] * 20,
        "turnover": [100000.0] * 20,
    })
    cache.save_kline("SH1", "K_DAY", df)
    # 不写因子值，强制走降级路径

    full_df = cache.get_cached_kline("SH1", "K_DAY")

    from alerts.alert_evaluator import AlertEvaluator
    val = AlertEvaluator.get_indicator_value(
        full_df, "MA5", {}, code="SH1", kline_type="K_DAY"
    )
    assert val is not None, "降级路径应该仍能算出 MA5"


def test_get_indicator_value_use_cache_false(temp_cache):
    """use_cache=False 强制走降级"""
    cache, db_path = temp_cache
    df, latest, _ = _seed_kline_with_factors(cache)
    full_df = cache.get_cached_kline("SH600519", "K_DAY")

    from alerts.alert_evaluator import AlertEvaluator
    val = AlertEvaluator.get_indicator_value(
        full_df, "MA5", {}, code="SH600519", kline_type="K_DAY", use_cache=False
    )
    # 应该用 calc_xxx 算出
    assert val is not None


# ============================================================
# 缓存监控测试
# ============================================================

def test_cache_monitor_records():
    """缓存监控正确记录 hit/miss"""
    from core.cache_monitor import get_indicator_cache_monitor, get_cache_monitor, IndicatorCacheMonitor

    mon = get_indicator_cache_monitor()
    mon.record_hit("MA5")
    mon.record_hit("MA5")
    mon.record_miss("MA5")
    report = mon.get_report()
    assert report["by_indicator"]["MA5"]["hit"] >= 2
    assert report["by_indicator"]["MA5"]["miss"] >= 1


def test_cache_monitor_health_check():
    """缓存健康检查"""
    from core.cache_monitor import get_cache_monitor
    cm = get_cache_monitor()
    health = cm.health_check()
    assert "factor_value" in health
    assert "stat_results" in health


# ============================================================
# V2 API 测试
# ============================================================

def test_factor_v2_kline_batch_api(temp_cache):
    """测试 /api/kline/batch"""
    cache, db_path = temp_cache
    codes = ["SH1", "SH2"]
    for c in codes:
        df = pd.DataFrame({
            "time_key": pd.date_range("2025-01-01", periods=10, freq="D").strftime("%Y-%m-%d"),
            "open": [100.0] * 10, "high": [101.0] * 10, "low": [99.0] * 10,
            "close": [100.0] * 10, "volume": [1000] * 10, "turnover": [100000.0] * 10,
        })
        cache.save_kline(c, "K_DAY", df)

    import web.api.factor_v2 as v2_module
    v2_module._data_cache = cache

    from web.api.factor_v2 import factor_v2_bp
    from flask import Flask
    app = Flask(__name__)
    app.register_blueprint(factor_v2_bp)
    client = app.test_client()

    resp = client.get(f"/api/kline/batch?codes={','.join(codes)}&type=K_DAY")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    assert data["data"]["count"] == 2


def test_factor_v2_portfolio_api(temp_cache):
    """测试 /api/portfolio CRUD"""
    cache, db_path = temp_cache
    import web.api.factor_v2 as v2_module
    v2_module._data_cache = cache

    from web.api.factor_v2 import factor_v2_bp
    from flask import Flask
    app = Flask(__name__)
    app.register_blueprint(factor_v2_bp)
    client = app.test_client()

    # POST
    resp = client.post("/api/portfolio", json={
        "name": "test_p1", "codes": ["SH1", "SH2"], "kline_type": "K_DAY"
    })
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    pid = data["data"]["portfolio_id"]

    # GET list
    resp = client.get("/api/portfolio")
    data = resp.get_json()
    assert data["code"] == 0
    assert data["data"]["count"] >= 1

    # GET one
    resp = client.get(f"/api/portfolio/{pid}")
    data = resp.get_json()
    assert data["code"] == 0
    assert data["data"]["name"] == "test_p1"

    # DELETE
    resp = client.delete(f"/api/portfolio/{pid}")
    data = resp.get_json()
    assert data["code"] == 0


def test_factor_v2_realtime_factor_api(temp_cache):
    """测试 /api/realtime_factor"""
    cache, db_path = temp_cache
    import web.api.factor_v2 as v2_module
    v2_module._data_cache = cache

    # 写入一条
    from datetime import datetime
    cache.save_realtime_factor(
        code="SH1", kline_type="K_5M", feature_id="abnormal_jump",
        value=5.0, tick_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ttl_seconds=30
    )

    from web.api.factor_v2 import factor_v2_bp
    from flask import Flask
    app = Flask(__name__)
    app.register_blueprint(factor_v2_bp)
    client = app.test_client()

    resp = client.get("/api/realtime_factor/SH1?feature_id=abnormal_jump")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    assert data["data"]["count"] >= 1


def test_factor_v2_cache_health_api(temp_cache):
    """测试 /api/cache/health"""
    cache, db_path = temp_cache
    import web.api.factor_v2 as v2_module
    v2_module._data_cache = cache

    from web.api.factor_v2 import factor_v2_bp
    from flask import Flask
    app = Flask(__name__)
    app.register_blueprint(factor_v2_bp)
    client = app.test_client()

    resp = client.get("/api/cache/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    assert "table_health" in data["data"]
    assert "indicator_health" in data["data"]
