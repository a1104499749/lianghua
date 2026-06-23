"""
K线多周期统一拉线测试（v3.4）

验证目标：
1. 13 个 KLinePeriod 枚举 + is_minute/is_intraday/minutes_per_bar/pandas_freq
2. time_key 解析/标准化/UTC 对齐/格式校验
3. 30 个因子-周期兼容表（overnight_gap/intraday_return 仅日线）
4. 冲突检测（time_key 格式、时序、重复、因子-周期）
5. UnifiedKLineService 端到端（mock repository）
"""
from __future__ import annotations

import os
import sys
from typing import Optional
from unittest.mock import MagicMock

import pandas as pd
import pytest

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from domains.market_data.kline_periods import (  # noqa: E402
    FACTOR_COMPAT_TABLE,
    KLinePeriod,
    detect_conflicts,
    get_compat,
    is_factor_supported,
    list_supported_factors,
    normalize_time_key,
    parse_time_key,
    suggest_factors_for_period,
    validate_time_keys,
)
from applications.market_data.unified_service import (  # noqa: E402
    UnifiedKLineRequest,
    UnifiedKLineService,
)


# ============================================================
# 1. KLinePeriod 枚举
# ============================================================


def test_kline_period_enum_count():
    """13 个 K线周期（8 分钟级 + 5 日级及以上）"""
    assert len(KLinePeriod) == 13
    assert len(list(KLinePeriod)) == 13


def test_kline_period_is_minute():
    """8 个分钟级 + 5 个日级"""
    minute = [p for p in KLinePeriod if p.is_minute]
    non_minute = [p for p in KLinePeriod if not p.is_minute]
    assert len(minute) == 8
    assert len(non_minute) == 5
    assert KLinePeriod.K_DAY not in minute
    assert KLinePeriod.K_1M in minute


def test_kline_period_minutes_per_bar():
    """minutes_per_bar 正确性"""
    assert KLinePeriod.K_1M.minutes_per_bar == 1
    assert KLinePeriod.K_5M.minutes_per_bar == 5
    assert KLinePeriod.K_60M.minutes_per_bar == 60
    assert KLinePeriod.K_DAY.minutes_per_bar == 240  # A 股 4h
    assert KLinePeriod.K_WEEK.minutes_per_bar == 240 * 5


def test_kline_period_is_valid():
    assert KLinePeriod.is_valid("K_DAY") is True
    assert KLinePeriod.is_valid("K_1M") is True
    assert KLinePeriod.is_valid("K_BAD") is False
    assert KLinePeriod.is_valid("") is False


# ============================================================
# 2. time_key 解析/标准化
# ============================================================


def test_parse_time_key_day():
    dt = parse_time_key("2026-04-27", KLinePeriod.K_DAY)
    assert dt is not None
    assert dt.year == 2026 and dt.month == 4 and dt.day == 27
    assert dt.tzinfo is not None  # UTC


def test_parse_time_key_day_with_zero_time():
    """兼容历史数据：K_DAY 在 SQLite 实际存 'YYYY-MM-DD 00:00:00'"""
    dt = parse_time_key("2025-06-19 00:00:00", KLinePeriod.K_DAY)
    assert dt is not None
    assert dt.year == 2025 and dt.month == 6 and dt.day == 19
    assert dt.tzinfo is not None  # UTC
    # 标准化后应该回到纯 YYYY-MM-DD
    assert normalize_time_key("2025-06-19 00:00:00", KLinePeriod.K_DAY) == "2025-06-19"


def test_parse_time_key_minute():
    dt = parse_time_key("2026-04-27 10:30:00", KLinePeriod.K_1M)
    assert dt is not None
    assert dt.hour == 10 and dt.minute == 30


def test_parse_time_key_minute_iso_t():
    """兼容 ISO8601 'T' 分隔符"""
    dt = parse_time_key("2026-04-27T10:30:00", KLinePeriod.K_1M)
    assert dt is not None
    assert dt.hour == 10


def test_parse_time_key_minute_requires_time():
    """分钟级必须带时分秒"""
    assert parse_time_key("2026-04-27", KLinePeriod.K_1M) is None
    assert parse_time_key("2026-04-27 10:30", KLinePeriod.K_1M) is None


def test_parse_time_key_invalid():
    assert parse_time_key("not a date", KLinePeriod.K_DAY) is None
    assert parse_time_key("", KLinePeriod.K_DAY) is None
    assert parse_time_key(None, KLinePeriod.K_DAY) is None  # type: ignore


def test_normalize_time_key():
    """标准化为 ISO8601"""
    assert normalize_time_key("2026-04-27", KLinePeriod.K_DAY) == "2026-04-27"
    assert normalize_time_key("2026-04-27 10:30:00", KLinePeriod.K_1M) == "2026-04-27T10:30:00"
    assert normalize_time_key("2026-04-27T10:30:00", KLinePeriod.K_1M) == "2026-04-27T10:30:00"
    # 失败原样返回
    assert normalize_time_key("garbage", KLinePeriod.K_DAY) == "garbage"


def test_validate_time_keys():
    assert validate_time_keys(["2026-04-20", "2026-04-21"], KLinePeriod.K_DAY) == []
    errs = validate_time_keys(["2026-04-20", "bad", "2026-04-21"], KLinePeriod.K_DAY)
    assert len(errs) == 1
    assert "bad" in errs[0]


# ============================================================
# 3. 因子-周期兼容表
# ============================================================


def test_compat_table_size():
    """30 个因子"""
    assert len(FACTOR_COMPAT_TABLE) >= 29  # v3.4 至少 29


def test_overnight_gap_only_day_plus():
    """overnight_gap 仅日线及以上"""
    for p in KLinePeriod:
        if p.is_minute:
            assert is_factor_supported("overnight_gap", p) is False
        else:
            assert is_factor_supported("overnight_gap", p) is True


def test_intraday_return_only_day():
    """intraday_return 仅日线"""
    assert is_factor_supported("intraday_return", KLinePeriod.K_DAY) is True
    assert is_factor_supported("intraday_return", KLinePeriod.K_WEEK) is False
    assert is_factor_supported("intraday_return", KLinePeriod.K_1M) is False


def test_momentum_60_all_periods():
    """momentum_60 所有周期都支持（语义：60 根 K线动量）"""
    for p in KLinePeriod:
        assert is_factor_supported("momentum_60", p) is True


def test_list_supported_factors_count():
    """K_DAY 30 因子，K_1M 28 因子（少了 overnight_gap + intraday_return）"""
    day_factors = list_supported_factors(KLinePeriod.K_DAY)
    m1_factors = list_supported_factors(KLinePeriod.K_1M)
    assert len(day_factors) == len(FACTOR_COMPAT_TABLE)
    assert len(m1_factors) == len(day_factors) - 2


def test_suggest_factors_ordered_by_warmup():
    """suggest_factors_for_period 按 warmup 升序"""
    suggested = suggest_factors_for_period(KLinePeriod.K_DAY)
    assert len(suggested) == len(FACTOR_COMPAT_TABLE)
    warmups = [FACTOR_COMPAT_TABLE[f].warmup_bars for f in suggested]
    assert warmups == sorted(warmups)


def test_get_compat_unknown():
    assert get_compat("not_a_factor") is None


# ============================================================
# 4. 冲突检测
# ============================================================


def test_detect_conflicts_clean():
    """干净数据无冲突"""
    r = detect_conflicts(
        "SZ.000725", KLinePeriod.K_DAY,
        ["2026-04-20", "2026-04-21", "2026-04-22"],
    )
    assert r.has_conflict is False
    assert r.errors == []
    assert r.warnings == []


def test_detect_conflicts_bad_time_key():
    """time_key 格式错 → errors + has_conflict"""
    r = detect_conflicts(
        "SZ.000725", KLinePeriod.K_1M,
        ["2026-04-27", "10:30:00", "abc"],
    )
    assert r.has_conflict is True
    assert len(r.errors) == 3
    assert all("不符合" in e for e in r.errors)


def test_detect_conflicts_unsupported_period():
    r = detect_conflicts("SZ.000725", "K_BAD", [])
    assert r.has_conflict is True
    assert "不支持" in r.errors[0]


def test_detect_conflicts_factor_period_mismatch():
    """K_1M + overnight_gap → warning"""
    r = detect_conflicts(
        "SZ.000725", KLinePeriod.K_1M,
        ["2026-04-27 10:30:00"] * 5,
        requested_factors=["overnight_gap", "momentum_5"],
    )
    assert any("overnight_gap" in w for w in r.warnings)


def test_detect_conflicts_warmup_insufficient():
    """warmup 不够 → warning"""
    r = detect_conflicts(
        "SZ.000725", KLinePeriod.K_DAY,
        ["2026-04-20", "2026-04-21", "2026-04-22"],  # 3 行
        requested_factors=["momentum_60"],  # warmup 60
    )
    assert any("warmup" in w for w in r.warnings)


def test_detect_conflicts_duplicate():
    """重复 time_key → warning"""
    r = detect_conflicts(
        "SZ.000725", KLinePeriod.K_DAY,
        ["2026-04-20", "2026-04-20", "2026-04-21"],
    )
    assert any("重复" in w for w in r.warnings)


def test_detect_conflicts_to_dict():
    r = detect_conflicts("SZ.000725", KLinePeriod.K_DAY, ["2026-04-20"])
    d = r.to_dict()
    assert d["code"] == "SZ.000725"
    assert d["period"] == "K_DAY"
    assert "errors" in d and "warnings" in d and "info" in d


# ============================================================
# 5. UnifiedKLineService 端到端（mock repository）
# ============================================================


def _mock_repo(rows: list) -> MagicMock:
    repo = MagicMock()
    df = pd.DataFrame(rows) if rows else pd.DataFrame()
    repo.get_kline.return_value = df
    return repo


def test_unified_service_basic_day():
    """K_DAY 1000 行"""
    repo = _mock_repo([
        {"time_key": "2026-04-20", "open": 1, "high": 2, "low": 0.5, "close": 1.5, "volume": 1000},
        {"time_key": "2026-04-21", "open": 1.5, "high": 2.5, "low": 1.0, "close": 2.0, "volume": 1100},
    ])
    svc = UnifiedKLineService(repository=repo)
    req = UnifiedKLineRequest(code="SZ.000725", kline_type="K_DAY", count=1000)
    resp = svc.fetch(req)
    assert resp.count == 2
    assert resp.kline_type == "K_DAY"
    assert resp.supported_factors  # 非空
    assert resp.kline_meta["is_minute"] is False
    assert resp.kline_meta["minutes_per_bar"] == 240
    repo.get_kline.assert_called_once_with(
        code="SZ.000725", kline_type="K_DAY",
        start=None, end=None, adjust="NONE", count=1000,
    )


def test_unified_service_basic_minute():
    """K_1M 标准化 time_key 为 ISO8601"""
    repo = _mock_repo([
        {"time_key": "2026-04-27 10:30:00", "close": 1.5},
        {"time_key": "2026-04-27 10:31:00", "close": 1.6},
    ])
    svc = UnifiedKLineService(repository=repo)
    req = UnifiedKLineRequest(code="SH.600000", kline_type="K_1M", count=100)
    resp = svc.fetch(req)
    assert resp.count == 2
    assert resp.rows[0]["time_key"] == "2026-04-27T10:30:00"  # 标准化
    assert resp.rows[1]["time_key"] == "2026-04-27T10:31:00"


def test_unified_service_truncated():
    """truncated=True 当行数 == count"""
    rows = [{"time_key": f"2026-04-{i % 28 + 1:02d}", "close": i} for i in range(1, 11)]
    repo = _mock_repo(rows)
    svc = UnifiedKLineService(repository=repo)
    req = UnifiedKLineRequest(code="SZ.000725", kline_type="K_DAY", count=10)
    resp = svc.fetch(req)
    assert resp.count == 10
    assert resp.truncated is True


def test_unified_service_invalid_period():
    """kline_type 非法 → ValueError"""
    svc = UnifiedKLineService(repository=_mock_repo([]))
    req = UnifiedKLineRequest(code="SZ.000725", kline_type="K_BAD")
    with pytest.raises(ValueError, match="不支持"):
        svc.fetch(req)


def test_unified_service_count_too_large():
    """count 超过上限 → ValueError"""
    svc = UnifiedKLineService(repository=_mock_repo([]))
    req = UnifiedKLineRequest(code="SZ.000725", kline_type="K_DAY", count=99999)
    with pytest.raises(ValueError, match="超过上限"):
        svc.fetch(req)


def test_unified_service_empty_code():
    """code 空 → ValueError"""
    svc = UnifiedKLineService(repository=_mock_repo([]))
    req = UnifiedKLineRequest(code="", kline_type="K_DAY")
    with pytest.raises(ValueError, match="code"):
        svc.fetch(req)


def test_unified_service_time_key_conflict_blocks_rows():
    """time_key 格式错 → 严重冲突 → 不返回 rows"""
    repo = _mock_repo([
        {"time_key": "2026-04-27 10:30:00"},  # 分钟级 OK
        {"time_key": "not a date"},  # 错
    ])
    svc = UnifiedKLineService(repository=repo)
    req = UnifiedKLineRequest(code="SZ.000725", kline_type="K_1M", count=100)
    resp = svc.fetch(req)
    # 严重冲突 → rows 留空，conflict 报告 errors
    assert resp.rows == []
    assert resp.conflict.has_conflict is True
    assert resp.count == 0


def test_unified_service_to_dict():
    """to_dict 输出字段完整"""
    repo = _mock_repo([{"time_key": "2026-04-20", "close": 1.5}])
    svc = UnifiedKLineService(repository=repo)
    req = UnifiedKLineRequest(code="SZ.000725", kline_type="K_DAY")
    resp = svc.fetch(req)
    d = resp.to_dict()
    for k in [
        "code", "kline_type", "count", "truncated", "requested_count",
        "elapsed_ms", "rows", "kline_meta", "conflict", "supported_factors",
    ]:
        assert k in d


def test_unified_service_13_periods_supported():
    """13 个周期全部能走通"""
    repo = _mock_repo([])
    svc = UnifiedKLineService(repository=repo)
    for p in KLinePeriod:
        req = UnifiedKLineRequest(code="SZ.000725", kline_type=p.value, count=100)
        resp = svc.fetch(req)
        assert resp.kline_type == p.value
        assert resp.kline_meta["minutes_per_bar"] == p.minutes_per_bar
