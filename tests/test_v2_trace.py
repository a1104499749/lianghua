"""
测试数据可追溯 API (V2 §2.10)
- 评测结果 → 事件 → K 线
- 事件 → K 线 + 因子值
- 因子值 → K 线
- K 线 → 事件 + 因子 + 统计
"""
import os
import sys
import json
import pytest
import tempfile
import sqlite3
import pandas as pd
from datetime import datetime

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


def _seed_full_chain(cache, code="SH600519", time_key="2025-01-15"):
    """塞入完整的追溯链：K线 → 因子 → 事件 → 评测"""
    df = pd.DataFrame([{
        "time_key": time_key,
        "open": 100.0, "high": 101.0, "low": 99.5, "close": 100.5,
        "volume": 10000, "turnover": 1005000.0,
    }])
    cache.save_kline(code, "K_DAY", df)

    # 写因子值
    cache.save_factor_value(code, "K_DAY", "MA5", "", time_key, 100.2)
    cache.save_factor_value(code, "K_DAY", "RSI_14", "", time_key, 55.5)

    # 写事件
    event_id = cache.save_event_log(
        code=code, kline_type="K_DAY", feature_id="ma_cross", sub_type="golden_cross",
        direction=1, params_hash="", time_key=time_key, trigger_price=100.5,
        factor_values={"MA5": 100.2, "MA10": 99.8}
    )

    # 写评测
    eid = cache.save_event_evaluation(
        code=code, kline_type="K_DAY", feature_id="ma_cross", sub_type="golden_cross",
        params_hash="", hold_period=5, sample_size=10, win_count=6,
        win_rate=60.0, avg_return=2.5, event_ids=[event_id]
    )

    return {"event_id": event_id, "evaluation_id": eid}


def test_get_event_evaluation_by_id(temp_cache):
    cache, db_path = temp_cache
    ids = _seed_full_chain(cache)
    eid = ids["evaluation_id"]

    result = cache.get_event_evaluation_by_id(eid)
    assert result["id"] == eid
    assert result["feature_id"] == "ma_cross"
    assert result["sub_type"] == "golden_cross"


def test_get_event_log_by_ids(temp_cache):
    cache, db_path = temp_cache
    ids = _seed_full_chain(cache)
    events = cache.get_event_log_by_ids([ids["event_id"]])
    assert len(events) == 1
    assert events[0]["feature_id"] == "ma_cross"


def test_get_kline_by_triple(temp_cache):
    cache, db_path = temp_cache
    _seed_full_chain(cache, time_key="2025-01-15")

    k = cache.get_kline_by_triple("SH600519", "K_DAY", "2025-01-15")
    assert k["close"] == 100.5
    assert k["code"] == "SH600519"


def test_get_factor_value_at(temp_cache):
    cache, db_path = temp_cache
    _seed_full_chain(cache)

    v = cache.get_factor_value_at("SH600519", "K_DAY", "MA5", "2025-01-15")
    assert v == 100.2


def test_get_event_log_by_triple(temp_cache):
    cache, db_path = temp_cache
    ids = _seed_full_chain(cache)

    ev = cache.get_event_log_by_triple(
        "SH600519", "K_DAY", "ma_cross", "golden_cross", "", "2025-01-15"
    )
    assert ev["id"] == ids["event_id"]


def test_trace_api_endpoints(temp_cache):
    """测试 trace API 端到端（用 Flask test client）"""
    cache, db_path = temp_cache
    ids = _seed_full_chain(cache)

    # 替换全局 _data_cache
    import web.api.trace as trace_module
    trace_module._data_cache = cache

    from web.api.trace import trace_bp
    from flask import Flask
    app = Flask(__name__)
    app.register_blueprint(trace_bp)

    client = app.test_client()

    # 1. 评测追溯
    resp = client.get(f"/api/trace/event_evaluation/{ids['evaluation_id']}")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    assert "evaluation" in data["data"]
    assert "events" in data["data"]
    assert "klines" in data["data"]

    # 2. 事件追溯
    resp = client.get(f"/api/trace/event_log/{ids['event_id']}")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    assert "event" in data["data"]
    assert "kline" in data["data"]

    # 3. 因子值追溯
    resp = client.get("/api/trace/factor_value/SH600519/MA5/2025-01-15?kline_type=K_DAY")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    assert data["data"]["value"] == 100.2

    # 4. K 线追溯
    resp = client.get("/api/trace/kline/SH600519/2025-01-15?kline_type=K_DAY")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    assert "kline" in data["data"]
    assert len(data["data"]["factors"]) >= 1
    assert len(data["data"]["events"]) >= 1

    # 5. 通用追溯入口
    resp = client.get(f"/api/trace/event_evaluation/{ids['evaluation_id']}")
    assert resp.status_code == 200
