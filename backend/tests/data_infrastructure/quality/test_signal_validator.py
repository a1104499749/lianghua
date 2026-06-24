"""信号数据质量校验器测试。"""
from __future__ import annotations

from typing import Any, Dict

import pytest

from data_infrastructure.quality.engine import QualityEngineImpl, QualityLevel
from data_infrastructure.quality.validators.signal_validator import (
    SIGNAL_VALIDATORS,
    validate_completeness,
    validate_format,
    validate_logic,
    validate_timeliness,
)


def _make_valid_signal() -> Dict[str, Any]:
    """构造合法信号数据。"""
    return {
        "code": "SH.600519",
        "kline_type": "K_DAY",
        "signals": [
            {
                "rule_id": "rsi_oversold",
                "rule_name": "RSI 超卖",
                "time_key": "2024-06-24",
                "trigger_price": 1850.0,
                "direction": "long",
                "factor_values": {"rsi_14": 25.0},
            }
        ],
        "signal_count": 1,
    }


class TestSignalValidators:
    """信号校验器测试。"""

    def test_completeness_none(self) -> None:
        """空数据校验。"""
        issues = validate_completeness(None, "signal:SH.600519:K_DAY:scan")
        assert len(issues) == 1
        assert issues[0].level == QualityLevel.ERROR

    def test_completeness_not_dict(self) -> None:
        """非 dict 类型。"""
        issues = validate_completeness([1, 2, 3], "signal:test")
        assert any(i.level == QualityLevel.ERROR for i in issues)

    def test_completeness_missing_fields(self) -> None:
        """缺失必备字段。"""
        data = {"code": "SH.600519"}  # 缺 kline_type/signals
        issues = validate_completeness(data, "signal:test")
        assert any("缺失字段" in i.message for i in issues)

    def test_completeness_error_response(self) -> None:
        """应用服务返回错误。"""
        data = {"code": "SH.600519", "error": "无K线数据"}
        issues = validate_completeness(data, "signal:test")
        assert any(i.level == QualityLevel.WARNING for i in issues)

    def test_completeness_valid(self) -> None:
        """合法数据无问题。"""
        issues = validate_completeness(_make_valid_signal(), "signal:test")
        assert len(issues) == 0

    def test_format_signals_not_list(self) -> None:
        """signals 非 list。"""
        data = _make_valid_signal()
        data["signals"] = "not_a_list"
        issues = validate_format(data, "signal:test")
        assert any("应为 list" in i.message for i in issues)

    def test_format_signal_missing_fields(self) -> None:
        """信号元素缺失字段。"""
        data = _make_valid_signal()
        data["signals"] = [{"rule_id": "test"}]  # 缺 time_key/trigger_price/direction
        issues = validate_format(data, "signal:test")
        assert any("缺失字段" in i.message for i in issues)

    def test_logic_invalid_direction(self) -> None:
        """非法 direction。"""
        data = _make_valid_signal()
        data["signals"][0]["direction"] = "invalid"
        issues = validate_logic(data, "signal:test")
        assert any("direction 非法" in i.message for i in issues)

    def test_logic_negative_price(self) -> None:
        """trigger_price 非正数。"""
        data = _make_valid_signal()
        data["signals"][0]["trigger_price"] = -100.0
        issues = validate_logic(data, "signal:test")
        assert any("非正数" in i.message for i in issues)

    def test_logic_valid_direction(self) -> None:
        """合法 direction（long/short/buy/sell）。"""
        for direction in ("long", "short", "buy", "sell"):
            data = _make_valid_signal()
            data["signals"][0]["direction"] = direction
            issues = validate_logic(data, "signal:test")
            assert not any("direction" in i.message for i in issues)

    def test_timeliness_empty_time_key(self) -> None:
        """time_key 为空。"""
        data = _make_valid_signal()
        data["signals"][0]["time_key"] = ""
        issues = validate_timeliness(data, "signal:test")
        assert any("time_key 为空" in i.message for i in issues)

    def test_timeliness_count_mismatch(self) -> None:
        """signal_count 与实际数量不一致。"""
        data = _make_valid_signal()
        data["signal_count"] = 99
        issues = validate_timeliness(data, "signal:test")
        assert any("不一致" in i.message for i in issues)

    def test_engine_integration_valid(self) -> None:
        """质量引擎集成：合法数据应通过。"""
        engine = QualityEngineImpl()
        for v in SIGNAL_VALIDATORS:
            engine.register_validator("signal", v)
        result = engine.validate("signal:SH.600519:K_DAY:scan", "signal", _make_valid_signal())
        assert result.passed
        assert result.score == 100.0

    def test_engine_integration_invalid(self) -> None:
        """质量引擎集成：非法 direction 应降分。"""
        engine = QualityEngineImpl()
        for v in SIGNAL_VALIDATORS:
            engine.register_validator("signal", v)
        data = _make_valid_signal()
        data["signals"][0]["direction"] = "invalid"
        result = engine.validate("signal:test", "signal", data)
        assert not result.passed  # ERROR 级别
        assert result.score < 100.0
