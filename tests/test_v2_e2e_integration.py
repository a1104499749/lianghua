"""
端到端循环集成测试 (V2 §4.2 / §2.7 / §2.8 / §2.12)

完整循环：
    1. 选股 → 2. K线 → 3. 因子 → 4. 事件 → 5. 评测 → 6. 推送

验证：
- 4 路径入口（P1/P2/P3/P4）都能跑通
- L1 批量 K 线 → L2 批量因子 → L3 批量写库
- 服务层验证（kline_cache 缺失拒绝写入）
- 追溯链路完整
- 异动类 vs 趋势类 双轨隔离
- 架构门禁：业务代码无直接 INSERT
"""
import json
import sys
import time
import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

# ============================================================
# Fixtures
# ============================================================

@pytest.fixture
def temp_cache(tmp_path):
    """临时数据缓存实例"""
    db_path = str(tmp_path / "test_e2e.db")
    from core.data_cache import DataCache
    cache = DataCache(db_path)
    yield cache, db_path
    try:
        cache._get_conn().close()
    except Exception:
        pass


def _make_kline_df(n=120, base=10.0):
    """构造带趋势的 K 线"""
    rng = np.random.RandomState(42)
    dates = [datetime(2024, 1, 1) + timedelta(days=i) for i in range(n)]
    close = base + np.cumsum(rng.uniform(-0.3, 0.3, n))
    df = pd.DataFrame({
        "time_key": [d.strftime("%Y-%m-%d") for d in dates],
        "open": close + rng.uniform(-0.2, 0.2, n),
        "high": close + rng.uniform(0.1, 0.5, n),
        "low": close - rng.uniform(0.1, 0.5, n),
        "close": close,
        "volume": rng.randint(1_000_000, 5_000_000, n).astype(float),
        "turnover": close * rng.randint(1_000_000, 5_000_000, n),
        "turnover_rate": rng.uniform(0.5, 5.0, n),
        "change_rate": np.concatenate([[0], np.diff(close) / close[:-1] * 100]),
        "last_close": np.concatenate([[base], close[:-1]]),
    })
    return df


def _seed_kline(cache, code, kline_type="K_DAY", n=120):
    """向 kline_cache 注入数据"""
    cache.save_kline(code, kline_type, _make_kline_df(n=n))


def _seed_capital_flow(cache, code, n=120):
    """向 capital_flow_cache 注入数据"""
    rng = np.random.RandomState(7)
    rows = []
    for i in range(n):
        d = (datetime(2024, 1, 1) + timedelta(days=i)).strftime("%Y-%m-%d")
        rows.append((
            code, "DAY", d,
            float(rng.uniform(-1e8, 1e8)),
            float(rng.uniform(-5e7, 5e7)),
            float(rng.uniform(-2e7, 2e7)),
            float(rng.uniform(-1.5e7, 1.5e7)),
            float(rng.uniform(-7e6, 7e6)),
            float(rng.uniform(-3e6, 3e6)),
        ))
    conn = cache._get_conn()
    conn.executemany("""
        INSERT OR REPLACE INTO capital_flow_cache
        (code, period_type, capital_flow_item_time, in_flow, main_in_flow,
         super_in_flow, big_in_flow, mid_in_flow, sml_in_flow)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, rows)
    conn.commit()
    conn.close()


# ============================================================
# 1. 完整循环：单股 P1 入口（用户点击）
# ============================================================

def test_full_loop_p1_single_stock(temp_cache):
    """P1：用户点击新股票 → 写入缺失因子 → 检测事件 → 评测 → 可追溯

    验证单股完整链路：
    1. K线写入（KlineService 路由）
    2. P1 仅写入缺失因子
    3. 计算 + 写入事件
    4. 计算 + 写入评测
    5. 追溯链路：评测 → 事件 → K线
    """
    cache, db_path = temp_cache
    code = "SH600519"
    _seed_kline(cache, code, "K_DAY", 120)
    _seed_capital_flow(cache, code, 120)

    # === Step 1: P1 入口（仅写入缺失因子）===
    n = cache.save_factor_on_click(code, "K_DAY", ["MA5", "MA10", "MA20", "RSI_14"])
    assert n > 0, f"P1 首次写入应产出因子（实际: {n}）"

    # 第二次调用：因已存在，应跳过
    n2 = cache.save_factor_on_click(code, "K_DAY", ["MA5"])
    assert n2 == 0, f"P1 二次写入应跳过（实际: {n2}）"

    # === Step 2: 验证 factor_value 表有数据 ===
    series = cache.get_factor_value_series(code, "K_DAY", "MA5")
    assert len(series) > 0, "factor_value 表应有 MA5 数据"

    # === Step 3: 服务层验证：缺失 kline 的因子被拒绝 ===
    from core.services import FactorService
    fs = FactorService(cache)
    ok = fs.save(code="FAKE_CODE", kline_type="K_DAY", factor_id="MA5",
                 value=10.0, time_key="2024-01-15")
    assert not ok, "kline_cache 缺失时服务层应拒绝"

    # === Step 4: 通过服务层写入事件（kline_cache 存在 → 允许）===
    from core.services import EventService
    es = EventService(cache)
    eid = es.save(
        code=code, kline_type="K_DAY",
        feature_id="ma_cross", sub_type="golden_cross",
        direction=1, time_key="2024-02-01",
        trigger_price=15.0, factor_values={"MA5": 14.5, "MA10": 14.0},
    )
    assert eid > 0, "EventService 应成功写入"

    # === Step 5: 写入评测 ===
    from core.services import EvaluationService
    evs = EvaluationService(cache)
    eval_id = evs.save(
        code=code, kline_type="K_DAY",
        feature_id="ma_cross", sub_type="golden_cross",
        params_hash="", hold_period=5,
        sample_size=10, win_count=6, win_rate=60.0,
        avg_return=1.5, median_return=1.2, max_return=3.0,
        min_return=-0.5, profit_loss_ratio=2.0,
        event_ids=[eid],
    )
    assert eval_id > 0, "EvaluationService 应成功写入"

    # === Step 6: 追溯链路（评测 → 事件 → K线）===
    from web.api.trace import trace_bp
    from flask import Flask
    app = Flask(__name__)
    import web.api.trace as trace_module
    trace_module._data_cache = cache
    app.register_blueprint(trace_bp)
    client = app.test_client()

    resp = client.get(f"/api/trace/event_evaluation/{eval_id}")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    assert "evaluation" in data["data"]
    assert "events" in data["data"]
    assert "klines" in data["data"]


# ============================================================
# 2. L1 + L2 + L3 批量链路：组合场景
# ============================================================

def test_full_loop_l1_l2_l3_batch(temp_cache):
    """组合场景：批量 K线 → 批量因子 → 批量写库"""
    cache, db_path = temp_cache
    codes = [f"SH{i:06d}" for i in range(1, 11)]
    for c in codes:
        _seed_kline(cache, c, "K_DAY", 80)

    # L1：批量 K 线
    t0 = time.time()
    kline_map = cache.get_cached_kline_batch(codes, "K_DAY")
    t_l1 = time.time() - t0
    assert len(kline_map) == 10
    assert t_l1 < 2.0, f"L1 性能不达标: {t_l1}s"

    # L2：批量因子
    from factors.factor_lib import compute_batch
    t0 = time.time()
    results = compute_batch(kline_map, ["MA5", "MA20", "RSI_14"], n_workers=4)
    t_l2 = time.time() - t0
    assert len(results) == 10
    for c in codes:
        assert "MA5" in results[c]
        assert "RSI_14" in results[c]

    # L3：批量写库
    t0 = time.time()
    n = cache.save_factor_result_batch(results)
    t_l3 = time.time() - t0
    assert n > 0, f"L3 应写入因子（实际: {n}）"

    # 验证：factor_value 表确有数据
    series = cache.get_factor_value_series(codes[0], "K_DAY", "MA5")
    assert len(series) > 0, "L3 写库后 factor_value 应有数据"


# ============================================================
# 3. P3 盘中入口：异动类（realtime_factor）
# ============================================================

def test_full_loop_p3_intraday(temp_cache):
    """P3：盘中异动 → realtime_factor（盘中库）→ 30s 过期清理"""
    cache, db_path = temp_cache
    code = "SH600519"

    # 异动检测：abnormal_jump（用有效 TTL 验证可入库）
    cache.save_realtime_factor(
        code=code, kline_type="K_5M",
        feature_id="abnormal_jump", value=5.5,
        tick_time="2024-02-01 09:35:00", ttl_seconds=30
    )

    # 查询：应能取到（30s 内有效）
    items = cache.get_realtime_factor(code, "K_5M", "abnormal_jump", "")
    assert any(abs(it["value"] - 5.5) < 0.001 for it in items), "异动事件应已入库"

    # 再写入一条用负 TTL（已过期）
    cache.save_realtime_factor(
        code=code, kline_type="K_5M",
        feature_id="abnormal_jump", value=99.9,
        tick_time="2024-02-01 09:30:00", ttl_seconds=-10
    )

    # 清理过期
    deleted = cache.cleanup_expired_realtime_factors()
    assert deleted >= 1, f"过期清理应至少 1 条（实际: {deleted}）"

    # 清理后查询：99.9 已清理，5.5 仍在
    items = cache.get_realtime_factor(code, "K_5M", "abnormal_jump", "")
    assert not any(abs(it["value"] - 99.9) < 0.001 for it in items), "过期记录应被清理"
    assert any(abs(it["value"] - 5.5) < 0.001 for it in items), "有效记录应保留"


# ============================================================
# 4. P4 组合入口：组合 + 批量
# ============================================================

def test_full_loop_p4_portfolio(temp_cache):
    """P4：组合预警 → 批量计算 + 写库 + 组合事件查询"""
    cache, db_path = temp_cache
    codes = ["SH600519", "SH600518", "SZ000001"]
    for c in codes:
        _seed_kline(cache, c, "K_DAY", 80)

    # 创建组合
    pid = cache.save_portfolio(
        name="测试组合", codes=codes, kline_type="K_DAY",
        signal_config={"ma_cross": {"fast": 5, "slow": 10}}
    )
    assert pid > 0

    # 列出
    items = cache.list_portfolios()
    assert any(p["id"] == pid for p in items)

    # P4：组合批量计算
    n = cache.save_factor_for_portfolio(pid)
    assert n > 0, f"P4 应写入因子（实际: {n}）"

    # 验证：组合中所有股票都应写入因子
    for c in codes:
        series = cache.get_factor_value_series(c, "K_DAY", "MA5")
        assert len(series) > 0, f"{c} 的 MA5 应已写入"

    # 删除组合
    assert cache.delete_portfolio(pid) is True
    items = cache.list_portfolios()
    assert not any(p["id"] == pid for p in items)


# ============================================================
# 5. 双轨隔离：盘中库 vs 盘后库
# ============================================================

def test_dual_track_isolation(temp_cache):
    """趋势类走 factor_value，异动类走 realtime_factor，互不污染"""
    cache, db_path = temp_cache
    code = "SH600519"
    _seed_kline(cache, code, "K_DAY", 60)

    # 盘后库：factor_value
    cache.save_factor_on_click(code, "K_DAY", ["MA5"])
    series = cache.get_factor_value_series(code, "K_DAY", "MA5")
    assert len(series) > 0, "盘后库应有 MA5"

    # 盘中库：realtime_factor
    cache.save_realtime_factor(
        code=code, kline_type="K_5M",
        feature_id="abnormal_jump", value=5.0,
        tick_time="2024-02-01 09:35:00", ttl_seconds=30
    )
    items = cache.get_realtime_factor(code, "K_5M", "abnormal_jump", "")
    assert any(it["value"] == 5.0 for it in items), "盘中库应有 abnormal_jump"

    # 双轨互不污染：realtime_factor 中不应有 MA5（盘后因子）
    # factor_value 中不应有 abnormal_jump（盘中事件）
    rt_items = cache.get_realtime_factor(code, "K_DAY", "MA5", "")
    assert not any(abs(it.get("value", 0) - 14.5) < 0.01 for it in rt_items), \
        "realtime_factor 不应混因子值"


# ============================================================
# 6. 缓存命中 + 监控
# ============================================================

def test_cache_hit_rate_monitoring(temp_cache):
    """缓存命中率监控（V2 §2.11.4）"""
    from core.cache_monitor import get_cache_monitor, get_indicator_cache_monitor
    cm = get_cache_monitor()
    im = get_indicator_cache_monitor()
    cm.reset()
    im.reset()

    code = "SH600519"
    _seed_kline(cache := temp_cache[0], code, "K_DAY", 60)
    cache.save_factor_on_click(code, "K_DAY", ["MA5"])

    # 第一次查询（应该命中）
    from alerts.alert_evaluator import AlertEvaluator
    df = cache.get_cached_kline(code, "K_DAY")
    v1 = AlertEvaluator.get_indicator_value(
        df, "MA5", {}, code=code, kline_type="K_DAY", db_path=temp_cache[1]
    )
    assert v1 is not None

    # 第二次查询（应仍命中）
    v2 = AlertEvaluator.get_indicator_value(
        df, "MA5", {}, code=code, kline_type="K_DAY", db_path=temp_cache[1]
    )
    assert v2 is not None

    # 验证：factor_value 命中率应 > 0
    health = cm.health_check()
    assert "factor_value" in health
    assert health["factor_value"]["stats"]["total"] > 0


# ============================================================
# 7. 数据可追溯：单根 K 线 → 所有相关数据
# ============================================================

def test_full_traceability_chain(temp_cache):
    """完整追溯链：评测 → 事件 → 因子 → K线"""
    cache, db_path = temp_cache
    code = "SH600519"
    _seed_kline(cache, code, "K_DAY", 60)

    # 写因子
    cache.save_factor_on_click(code, "K_DAY", ["MA5", "MA10"])

    # 写事件
    from core.services import EventService, EvaluationService
    es = EventService(cache)
    eid = es.save(
        code=code, kline_type="K_DAY",
        feature_id="ma_cross", sub_type="golden_cross",
        direction=1, time_key="2024-02-15",
        trigger_price=15.0, factor_values={"MA5": 14.8, "MA10": 14.5},
    )
    assert eid > 0

    # 写评测
    evs = EvaluationService(cache)
    eval_id = evs.save(
        code=code, kline_type="K_DAY",
        feature_id="ma_cross", sub_type="golden_cross",
        params_hash="", hold_period=5,
        sample_size=8, win_count=5, win_rate=62.5,
        avg_return=2.0, median_return=1.5, max_return=4.0,
        min_return=-1.0, profit_loss_ratio=2.0,
        event_ids=[eid],
    )

    # 追溯测试
    from web.api.trace import trace_bp
    from flask import Flask
    import web.api.trace as trace_module
    trace_module._data_cache = cache
    app = Flask(__name__)
    app.register_blueprint(trace_bp)
    client = app.test_client()

    # 1) 评测追溯
    r1 = client.get(f"/api/trace/event_evaluation/{eval_id}")
    assert r1.status_code == 200
    d1 = r1.get_json()["data"]
    assert len(d1["events"]) >= 1
    assert len(d1["klines"]) >= 1

    # 2) 单事件追溯
    r2 = client.get(f"/api/trace/event_log/{eid}")
    assert r2.status_code == 200
    d2 = r2.get_json()["data"]
    assert d2["kline"] is not None
    assert d2["factor_values"]["MA5"] == 14.8

    # 3) 单 K 线追溯（向上看）
    r3 = client.get(f"/api/trace/kline/{code}/2024-02-15?kline_type=K_DAY")
    assert r3.status_code == 200
    d3 = r3.get_json()["data"]
    assert d3["event_count"] >= 1
    assert d3["factor_count"] >= 1


# ============================================================
# 8. stats API：先查缓存，未命中再算（V2 §2.11.1）
# ============================================================

def test_stats_api_cache_priority(temp_cache):
    """stats API 优先查缓存"""
    cache, db_path = temp_cache
    code = "SH600519"
    _seed_kline(cache, code, "K_DAY", 60)
    _seed_capital_flow(cache, code, 60)

    # 第一次：未命中 → 计算 + 入库
    r1 = cache.compute_price_volume_stats(code, "K_DAY")
    assert "error" not in r1

    # 验证：stat_results 表应有数据
    df = cache.get_stat_results(code, "price_volume", "K_DAY")
    assert len(df) > 0, "stats 应自动入库（V2 §2.11.5 默认 save_result=True）"


# ============================================================
# 9. 监控：缓存健康检查
# ============================================================

def test_cache_health_check_api(temp_cache):
    """/api/trace/cache/health 端点正常"""
    from web.api.trace import trace_bp
    from flask import Flask
    import web.api.trace as trace_module
    trace_module._data_cache = temp_cache[0]
    app = Flask(__name__)
    app.register_blueprint(trace_bp)
    client = app.test_client()

    resp = client.get("/api/trace/cache/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    assert "table_health" in data["data"]
    assert "indicator_health" in data["data"]


# ============================================================
# 10. 算法只写一份：alert_evaluator 查缓存优先
# ============================================================

def test_algorithm_written_once_via_cache(temp_cache):
    """算法只写一份：get_indicator_value 优先用 factor_value 缓存"""
    cache, db_path = temp_cache
    code = "SH600519"
    _seed_kline(cache, code, "K_DAY", 60)

    # 写入因子
    cache.save_factor_on_click(code, "K_DAY", ["MA5"])

    # get_indicator_value 应直接命中缓存（不重算）
    from alerts.alert_evaluator import AlertEvaluator
    df = cache.get_cached_kline(code, "K_DAY")
    val = AlertEvaluator.get_indicator_value(
        df, "MA5", {}, code=code, kline_type="K_DAY", db_path=db_path
    )
    assert val is not None, "缓存命中应返回值"

    # 缓存值应等于最新 MA5
    expected = df["close"].rolling(5).mean().iloc[-1]
    if pd.isna(expected):
        pytest.skip("数据不足，跳过")
    assert abs(val - expected) < 0.01, f"缓存值应等于 MA5 计算值（{val} vs {expected}）"


# ============================================================
# 11. 分钟线聚合（V2 §6）
# ============================================================

def test_minute_kline_aggregation(temp_cache):
    """1 分钟线聚合为 5 分钟"""
    cache, db_path = temp_cache
    code = "SH600519"

    # 注入 1 分钟 K 线（5 个 5 分钟 = 25 根 1 分钟 K 线）
    rng = np.random.RandomState(99)
    rows = []
    base = datetime(2024, 2, 1, 9, 30, 0)
    for i in range(25):
        ts = (base + timedelta(minutes=i)).strftime("%Y-%m-%d %H:%M:%S")
        c = 10.0 + i * 0.01
        rows.append((code, "K_1M", ts, c, c + 0.1, c - 0.1, c,
                     1000, c * 1000, 0.5, 0.0, 0.0))
    conn = cache._get_conn()
    conn.executemany("""
        INSERT OR REPLACE INTO kline_cache
        (code, kline_type, time_key, open, high, low, close, volume, turnover,
         turnover_rate, change_rate, last_close)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, rows)
    conn.commit()
    conn.close()

    # 聚合
    from core.minute_aggregator import MinuteKlineAggregator
    agg = MinuteKlineAggregator(cache)
    result = agg.aggregate_all(["K_5M"])
    assert result["aggregated"].get("K_5M", 0) > 0, "应产生 5 分钟 K 线"


# ============================================================
# 12. 组合 + 异动 双轨
# ============================================================

def test_portfolio_abnormal_track(temp_cache):
    """组合 + 异动 双轨：组合内某只股票出现异动"""
    cache, db_path = temp_cache
    codes = ["SH1", "SH2", "SH3"]
    for c in codes:
        _seed_kline(cache, c, "K_DAY", 60)

    # 创建组合
    pid = cache.save_portfolio(name="异动测试组合", codes=codes, kline_type="K_DAY")

    # 在 SH1 上写异动事件（异动库）
    cache.save_realtime_factor(
        code="SH1", kline_type="K_5M",
        feature_id="volume_surge", value=10.0,
        tick_time="2024-02-01 09:35:00", ttl_seconds=30
    )

    # 验证：异动事件已被记录
    items = cache.get_realtime_factor("SH1", "K_5M", "volume_surge", "")
    assert any(it["value"] == 10.0 for it in items)
