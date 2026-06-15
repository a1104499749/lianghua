"""
测试批量基础设施层 (V2 §2.8)
- L1: get_cached_kline_batch
- L2: compute_batch (in factor_lib)
- L3: save_factor_result_batch
"""
import os
import sys
import time
import pytest
import tempfile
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


def _make_df(n=60, base_price=100.0):
    np.random.seed(0)
    closes = base_price + np.cumsum(np.random.randn(n) * 0.1)
    base = pd.date_range("2024-01-01", periods=n, freq="D")
    return pd.DataFrame({
        "time_key": [t.strftime("%Y-%m-%d") for t in base],
        "open": closes - 0.5,
        "high": closes + 1.0,
        "low": closes - 1.0,
        "close": closes,
        "volume": np.random.randint(1000, 100000, n),
        "turnover": closes * np.random.randint(1000, 100000, n),
    })


# ============================================================
# L1: 批量 K 线预加载
# ============================================================

def test_l1_batch_load(temp_cache):
    """L1: 一次 SQL 拉取 N 只股票"""
    cache, _ = temp_cache
    codes = [f"SH{i:06d}" for i in range(1, 11)]
    for c in codes:
        cache.save_kline(c, "K_DAY", _make_df(60))

    t0 = time.time()
    result = cache.get_cached_kline_batch(codes, "K_DAY")
    elapsed = time.time() - t0

    assert len(result) == 10
    for c in codes:
        assert len(result[c]) == 60
    # 性能：N=10 时 < 1s
    assert elapsed < 2.0, f"L1 性能不达标: {elapsed}s"


def test_l1_batch_with_date_range(temp_cache):
    """L1: 带日期范围"""
    cache, _ = temp_cache
    for c in ["SH1", "SH2"]:
        cache.save_kline(c, "K_DAY", _make_df(60))

    result = cache.get_cached_kline_batch(["SH1", "SH2"], "K_DAY", start="2024-01-15", end="2024-01-25")
    for c in ["SH1", "SH2"]:
        assert 5 <= len(result[c]) <= 12  # 大约 10 天


# ============================================================
# L2: 批量因子计算
# ============================================================

def test_l2_compute_batch(temp_cache):
    """L2: N 只股票并行算因子"""
    from factors.factor_lib import compute_batch

    codes_dict = {}
    for i in range(5):
        code = f"SH{i+1}"
        codes_dict[code] = _make_df(60)

    t0 = time.time()
    results = compute_batch(codes_dict, ["MA5", "RSI_14"], n_workers=4)
    elapsed = time.time() - t0

    assert len(results) == 5
    for c in codes_dict:
        assert "MA5" in results[c]
        assert "RSI_14" in results[c]
    # 性能：N=5 时 < 5s
    assert elapsed < 5.0, f"L2 性能不达标: {elapsed}s"


def test_l2_compute_batch_empty():
    """L2: 空输入"""
    from factors.factor_lib import compute_batch
    results = compute_batch({}, ["MA5"])
    assert results == {}


# ============================================================
# L3: 批量写库
# ============================================================

def test_l3_save_batch(temp_cache):
    """L3: executemany 批量入库"""
    cache, _ = temp_cache
    # 先塞 K 线（让 kline_cache 有数据）
    for c in ["SH1", "SH2"]:
        cache.save_kline(c, "K_DAY", _make_df(30))

    # 准备批量结果
    results = {}
    for c in ["SH1", "SH2"]:
        ts = pd.date_range("2024-01-01", periods=30, freq="D")
        results[c] = {
            "MA5": pd.Series(np.random.randn(30) * 5 + 100, index=[t.strftime("%Y-%m-%d") for t in ts])
        }

    n = cache.save_factor_result_batch(results)
    # 30 * 2 = 60 条
    assert n == 60, f"L3 应写入 60 条 (实际: {n})"


def test_l3_save_batch_empty(temp_cache):
    """L3: 空输入"""
    cache, _ = temp_cache
    assert cache.save_factor_result_batch({}) == 0
    assert cache.save_factor_result_batch({"SH1": {}}) == 0


# ============================================================
# L1+L2+L3 完整链路
# ============================================================

def test_l1_l2_l3_integration(temp_cache):
    """L1 → L2 → L3 完整链路"""
    cache, _ = temp_cache
    codes = ["SH1", "SH2", "SH3"]
    for c in codes:
        cache.save_kline(c, "K_DAY", _make_df(30))

    # L1
    kline_map = cache.get_cached_kline_batch(codes, "K_DAY")
    assert len(kline_map) == 3

    # L2
    from factors.factor_lib import compute_batch
    results = compute_batch(kline_map, ["MA5"], n_workers=2)
    assert len(results) == 3

    # L3
    n = cache.save_factor_result_batch(results)
    assert n > 0
