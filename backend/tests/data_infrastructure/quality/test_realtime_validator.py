"""实时行情数据质量校验器测试。"""
from __future__ import annotations

import time
from typing import Any, Dict

import pytest

from data_infrastructure.quality.engine import QualityEngineImpl, QualityLevel
from data_infrastructure.quality.validators.realtime_validator import (
    REALTIME_VALIDATORS,
    validate_completeness,
    validate_format,
    validate_logic,
    validate_timeliness,
)


def _make_valid_quote() -> Dict[str, Any]:
    """构造合法实时行情。"""
    return {
        "code": "SH.600519",
        "price": 1850.0,
        "volume": 10000,
        "turnover": 18_500_000.0,
        "timestamp_ms": int(time.time() * 1000),
        "open_price": 1820.0,
        "high_price": 1860.0,
        "low_price": 1815.0,
        "prev_close": 1830.0,
    }


class TestRealtimeValidators:
    """实时行情校验器测试。"""

    def test_completeness_none(self) -> None:
        """空数据。"""
        issues = validate_completeness(None, "realtime_quote:SH.600519")
        assert len(issues) == 1
        assert issues[0].level == QualityLevel.ERROR

    def test_completeness_not_dict(self) -> None:
        """非 dict。"""
        issues = validate_completeness([1, 2], "realtime_quote:test")
        assert any(i.level == QualityLevel.ERROR for i in issues)

    def test_completeness_missing_code(self) -> None:
        """缺失 code。"""
        data = {"price": 100.0}
        issues = validate_completeness(data, "realtime_quote:test")
        assert any("code" in i.message for i in issues)

    def test_completeness_missing_price(self) -> None:
        """缺失 price/last_price。"""
        data = {"code": "SH.600519"}
        issues = validate_completeness(data, "realtime_quote:test")
        assert any("price" in i.message for i in issues)

    def test_format_price_str(self) -> None:
        """price 非数值。"""
        data = _make_valid_quote()
        data["price"] = "1850"
        issues = validate_format(data, "realtime_quote:test")
        assert any("price 非数值" in i.message for i in issues)

    def test_format_timestamp_str(self) -> None:
        """timestamp_ms 非整数。"""
        data = _make_valid_quote()
        data["timestamp_ms"] = "123"
        issues = validate_format(data, "realtime_quote:test")
        assert any("timestamp_ms 非整数" in i.message for i in issues)

    def test_logic_zero_price(self) -> None:
        """price 为 0（ERROR）。"""
        data = _make_valid_quote()
        data["price"] = 0
        issues = validate_logic(data, "realtime_quote:test")
        assert any("price 非正数" in i.message for i in issues)

    def test_logic_negative_volume(self) -> None:
        """volume 负数。"""
        data = _make_valid_quote()
        data["volume"] = -100
        issues = validate_logic(data, "realtime_quote:test")
        assert any("volume 负数" in i.message for i in issues)

    def test_logic_high_lt_low(self) -> None:
        """high < low。"""
        data = _make_valid_quote()
        data["high_price"] = 1800.0
        data["low_price"] = 1900.0
        issues = validate_logic(data, "realtime_quote:test")
        assert any("high_price < low_price" in i.message for i in issues)

    def test_timeliness_stale(self) -> None:
        """过期数据（WARNING）。"""
        data = _make_valid_quote()
        data["timestamp_ms"] = int(time.time() * 1000) - 600_000  # 10 分钟前
        issues = validate_timeliness(data, "realtime_quote:test")
        assert any("过期" in i.message for i in issues)

    def test_timeliness_future(self) -> None:
        """未来时间戳（WARNING）。"""
        data = _make_valid_quote()
        data["timestamp_ms"] = int(time.time() * 1000) + 60_000  # 1 分钟后
        issues = validate_timeliness(data, "realtime_quote:test")
        assert any("未来时间" in i.message for i in issues)

    def test_timeliness_valid(self) -> None:
        """当前时间戳无问题。"""
        issues = validate_timeliness(_make_valid_quote(), "realtime_quote:test")
        assert len(issues) == 0

    def test_engine_integration_valid(self) -> None:
        """质量引擎集成：合法行情通过。"""
        engine = QualityEngineImpl()
        for v in REALTIME_VALIDATORS:
            engine.register_validator("realtime_quote", v)
        result = engine.validate("realtime_quote:test", "realtime_quote", _make_valid_quote())
        assert result.passed
        assert result.score == 100.0

    def test_engine_integration_zero_price(self) -> None:
        """质量引擎集成：price=0 不通过。"""
        engine = QualityEngineImpl()
        for v in REALTIME_VALIDATORS:
            engine.register_validator("realtime_quote", v)
        data = _make_valid_quote()
        data["price"] = 0
        result = engine.validate("realtime_quote:test", "realtime_quote", data)
        assert not result.passed
