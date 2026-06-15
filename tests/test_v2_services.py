"""
测试服务层 (V2 §2.12)
- FactorService / EventService / EvaluationService / KlineService
- service 写库时校验 kline_cache 存在
"""
import os
import sys
import pytest
import tempfile
import pandas as pd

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


def _seed_kline(cache, code="SH1", time_key="2025-01-15"):
    df = pd.DataFrame([{
        "time_key": time_key,
        "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5,
        "volume": 1000, "turnover": 100500.0,
    }])
    cache.save_kline(code, "K_DAY", df)


# ============================================================
# FactorService 测试
# ============================================================

def test_factor_service_save_validates_kline_cache(temp_cache):
    """FactorService.save 在 kline_cache 缺失时拒绝写入"""
    cache, _ = temp_cache
    from core.services import FactorService
    service = FactorService(cache)

    # kline_cache 缺失
    ok = service.save("SH1", "K_DAY", "MA5", 100.0, "2025-01-15")
    assert not ok, "kline_cache 缺失时应该返回 False"


def test_factor_service_save_with_kline(temp_cache):
    """kline_cache 存在时正常写入"""
    cache, _ = temp_cache
    _seed_kline(cache)

    from core.services import FactorService
    service = FactorService(cache)

    ok = service.save("SH1", "K_DAY", "MA5", 100.5, "2025-01-15")
    assert ok

    # 验证写入
    v = cache.get_factor_value_at("SH1", "K_DAY", "MA5", "2025-01-15")
    assert v == 100.5


def test_factor_service_rejects_none_value(temp_cache):
    """FactorService.save 拒绝 None value"""
    cache, _ = temp_cache
    _seed_kline(cache)

    from core.services import FactorService
    service = FactorService(cache)
    ok = service.save("SH1", "K_DAY", "MA5", None, "2025-01-15")
    assert not ok


# ============================================================
# EventService 测试
# ============================================================

def test_event_service_save_validates_kline_cache(temp_cache):
    """EventService.save 在 kline_cache 缺失时拒绝写入"""
    cache, _ = temp_cache
    from core.services import EventService
    service = EventService(cache)

    eid = service.save("SH1", "K_DAY", "ma_cross", "golden_cross", 1, "2025-01-15")
    assert eid == 0


def test_event_service_save_with_kline(temp_cache):
    """kline_cache 存在时正常写入"""
    cache, _ = temp_cache
    _seed_kline(cache)

    from core.services import EventService
    service = EventService(cache)

    eid = service.save(
        "SH1", "K_DAY", "ma_cross", "golden_cross", 1, "2025-01-15",
        trigger_price=100.5
    )
    assert eid > 0


# ============================================================
# EvaluationService 测试
# ============================================================

def test_evaluation_service_rejects_invalid(temp_cache):
    """EvaluationService.save 拒绝非法参数"""
    cache, _ = temp_cache
    from core.services import EvaluationService
    service = EvaluationService(cache)

    # hold_period <= 0
    eid = service.save(
        "SH1", "K_DAY", "ma_cross", "golden_cross", "", 0,
        10, 5, 50.0, 2.0
    )
    assert eid == 0

    # win_count > sample_size
    eid = service.save(
        "SH1", "K_DAY", "ma_cross", "golden_cross", "", 5,
        10, 20, 200.0, 2.0
    )
    assert eid == 0

    # win_rate > 100
    eid = service.save(
        "SH1", "K_DAY", "ma_cross", "golden_cross", "", 5,
        10, 5, 150.0, 2.0
    )
    assert eid == 0


def test_evaluation_service_save_valid(temp_cache):
    """合法参数能正常写入"""
    cache, _ = temp_cache
    from core.services import EvaluationService
    service = EvaluationService(cache)

    eid = service.save(
        "SH1", "K_DAY", "ma_cross", "golden_cross", "", 5,
        10, 6, 60.0, 2.5
    )
    assert eid > 0


# ============================================================
# KlineService 测试
# ============================================================

def test_kline_service_save_from_futu_validates_schema(temp_cache):
    """KlineService.save_from_futu 校验 DataFrame schema"""
    cache, _ = temp_cache
    from core.services import KlineService
    service = KlineService(cache)

    # 缺列
    bad_df = pd.DataFrame({"time_key": ["2025-01-15"], "close": [100.0]})
    n = service.save_from_futu("SH1", "K_DAY", bad_df)
    assert n == 0, "缺列时应该返回 0"


def test_kline_service_save_from_futu_valid(temp_cache):
    """合法 DataFrame 能正常写入"""
    cache, _ = temp_cache
    from core.services import KlineService
    service = KlineService(cache)

    df = pd.DataFrame([{
        "time_key": "2025-01-15",
        "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5,
        "volume": 1000, "turnover": 100500.0,
    }])
    n = service.save_from_futu("SH1", "K_DAY", df)
    assert n == 1


# ============================================================
# Service 单例测试
# ============================================================

def test_get_factor_service_singleton(temp_cache):
    """get_factor_service 返回单例"""
    cache, _ = temp_cache
    from core import services
    s1 = services.get_factor_service(cache)
    s2 = services.get_factor_service(cache)
    assert s1 is s2, "get_factor_service 应该返回同一实例"
