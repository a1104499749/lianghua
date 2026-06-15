"""
测试异动检测 (V2 §5)
- VirtualBar 状态机
- AbnormalDetector
- 4 类异动事件
"""
import os
import sys
import pytest
import tempfile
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


# ============================================================
# VirtualBar 测试
# ============================================================

def test_virtual_bar_accumulates_ticks():
    """VirtualBar 应累积 tick 到 current_bar"""
    from core.virtual_bar import VirtualBar
    vb = VirtualBar("SH600519", "K_5M")

    vb.on_tick({"price": 100.0, "volume": 1000, "timestamp": "2025-01-15 09:30:00"})
    vb.on_tick({"price": 101.0, "volume": 500, "timestamp": "2025-01-15 09:30:01"})

    state = vb.get_current_state()
    assert state["current_bar"]["open"] == 100.0
    assert state["current_bar"]["high"] == 101.0
    assert state["current_bar"]["close"] == 101.0
    assert state["current_bar"]["volume"] == 1500
    assert state["current_bar"]["tick_count"] == 2


def test_virtual_bar_detects_abnormal_jump():
    """VirtualBar 应检测异常跳价"""
    from core.virtual_bar import VirtualBar
    vb = VirtualBar("SH600519", "K_5M")
    vb.jump_threshold_pct = 3.0
    vb.last_close = 100.0

    # 价格跳涨 5%
    events = vb.on_tick({"price": 105.0, "volume": 1000, "timestamp": "2025-01-15 09:30:00"})
    assert any(e["sub_type"] == "abnormal_jump" for e in events)
    event = next(e for e in events if e["sub_type"] == "abnormal_jump")
    assert event["direction"] == 1
    assert event["value"] >= 3.0


def test_virtual_bar_detects_volume_surge():
    """VirtualBar 应检测放量"""
    from core.virtual_bar import VirtualBar
    vb = VirtualBar("SH600519", "K_5M")
    vb.volume_surge_multiplier = 3.0

    # 先累积一些正常 tick 建立 baseline
    for i in range(5):
        vb.on_tick({"price": 100.0, "volume": 100, "timestamp": f"2025-01-15 09:30:{i:02d}"})

    # 突然大单
    events = vb.on_tick({"price": 100.0, "volume": 1000, "timestamp": "2025-01-15 09:30:10"})

    assert any(e["sub_type"] == "volume_surge" for e in events)


def test_virtual_bar_detects_order_sweep():
    """VirtualBar 应检测大单扫货"""
    from core.virtual_bar import VirtualBar
    vb = VirtualBar("SH600519", "K_5M")
    vb.order_sweep_ratio = 0.8

    # 主动买入占 90%
    events = vb.on_tick({
        "price": 100.0, "volume": 1000, "timestamp": "2025-01-15 09:30:00",
        "active_buy_vol": 900
    })

    assert any(e["sub_type"] == "order_sweep" for e in events)


def test_virtual_bar_detects_price_limit():
    """VirtualBar 应检测涨跌停"""
    from core.virtual_bar import VirtualBar
    vb = VirtualBar("SH600519", "K_5M")
    vb.last_close = 100.0

    # 涨停
    events = vb.on_tick({"price": 110.0, "volume": 100, "timestamp": "2025-01-15 09:30:00"})
    assert any(e["sub_type"] == "price_limit" and e["direction"] == 1 for e in events)

    # 跌停
    events = vb.on_tick({"price": 90.0, "volume": 100, "timestamp": "2025-01-15 09:30:01"})
    assert any(e["sub_type"] == "price_limit" and e["direction"] == -1 for e in events)


def test_virtual_bar_on_bar_close():
    """K线收盘时定稿 current_bar"""
    from core.virtual_bar import VirtualBar
    vb = VirtualBar("SH600519", "K_5M")

    vb.on_tick({"price": 100.0, "volume": 1000, "timestamp": "2025-01-15 09:30:00"})
    bar = vb.on_bar_close()

    assert bar is not None
    assert bar["open"] == 100.0
    assert vb.current_bar is None
    assert vb.last_close == 100.0


def test_virtual_bar_reset():
    """重置 VirtualBar"""
    from core.virtual_bar import VirtualBar
    vb = VirtualBar("SH600519", "K_5M")
    vb.on_tick({"price": 100.0, "volume": 1000, "timestamp": "2025-01-15 09:30:00"})
    vb.reset()

    state = vb.get_current_state()
    assert state["current_bar"] is None
    assert state["last_close"] is None
    assert state["tick_count"] == 0


# ============================================================
# AbnormalDetector 测试
# ============================================================

def test_abnormal_detector_basic(temp_cache):
    """AbnormalDetector 基础功能"""
    from core.abnormal_detector import AbnormalDetector, clear_detectors
    clear_detectors()

    cache, _ = temp_cache
    detector = AbnormalDetector("SH600519", "K_5M", cache)
    detector.virtual_bar.jump_threshold_pct = 3.0
    detector.virtual_bar.last_close = 100.0

    events = detector.detect_abnormal({
        "price": 105.0, "volume": 100, "timestamp": "2025-01-15 09:30:00"
    })

    assert len(events) >= 1
    # 异动事件应已写入 realtime_factor
    items = cache.get_realtime_factor("SH600519", "K_5M", "abnormal_jump")
    assert len(items) >= 1


def test_get_abnormal_detector_singleton():
    """get_abnormal_detector 返回单例"""
    from core.abnormal_detector import get_abnormal_detector, clear_detectors
    clear_detectors()
    d1 = get_abnormal_detector("SH1", "K_5M")
    d2 = get_abnormal_detector("SH1", "K_5M")
    assert d1 is d2
