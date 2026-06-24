"""交易/持仓数据质量校验器测试。"""
from __future__ import annotations

from typing import Any, Dict, List

import pytest

from data_infrastructure.quality.engine import QualityEngineImpl, QualityLevel
from data_infrastructure.quality.validators.portfolio_validator import (
    PORTFOLIO_VALIDATORS,
    validate_completeness,
    validate_format,
    validate_logic,
)


def _make_valid_positions() -> List[Dict[str, Any]]:
    """构造合法持仓列表。"""
    return [
        {
            "code": "SH.600519",
            "name": "贵州茅台",
            "shares": 100,
            "available_shares": 100,
            "entry_price": 1800.0,
            "current_price": 1850.0,
            "market_value": 185000.0,
            "unrealized_pnl": 5000.0,
            "side": "long",
        }
    ]


def _make_valid_orders() -> List[Dict[str, Any]]:
    """构造合法订单列表。"""
    return [
        {
            "order_id": "ORD001",
            "code": "SH.600519",
            "side": "buy",
            "order_type": "limit",
            "shares": 100,
            "filled_shares": 100,
            "price": 1800.0,
            "avg_filled_price": 1800.0,
            "status": "filled",
        }
    ]


class TestPortfolioValidators:
    """持仓校验器测试。"""

    def test_completeness_none(self) -> None:
        """空数据。"""
        issues = validate_completeness(None, "position:default:positions")
        assert len(issues) == 1
        assert issues[0].level == QualityLevel.ERROR

    def test_completeness_empty_list(self) -> None:
        """空列表（INFO 级别）。"""
        issues = validate_completeness([], "position:default:positions")
        assert any(i.level == QualityLevel.INFO for i in issues)

    def test_completeness_empty_dict(self) -> None:
        """空 dict（WARNING 级别）。"""
        issues = validate_completeness({}, "position:default:status")
        assert any(i.level == QualityLevel.WARNING for i in issues)

    def test_completeness_invalid_type(self) -> None:
        """非法类型。"""
        issues = validate_completeness(42, "position:test")
        assert any(i.level == QualityLevel.ERROR for i in issues)

    def test_format_non_dict_element(self) -> None:
        """列表元素非 dict。"""
        issues = validate_format([1, 2, 3], "position:test")
        assert any("非 dict" in i.message for i in issues)

    def test_format_shares_not_numeric(self) -> None:
        """shares 非数值。"""
        data = _make_valid_positions()
        data[0]["shares"] = "100"
        issues = validate_format(data, "position:test")
        assert any("shares 非数值" in i.message for i in issues)

    def test_logic_negative_shares(self) -> None:
        """shares 负数。"""
        data = _make_valid_positions()
        data[0]["shares"] = -100
        issues = validate_logic(data, "position:test")
        assert any("shares 负数" in i.message for i in issues)

    def test_logic_zero_entry_price(self) -> None:
        """entry_price 为 0（ERROR）。"""
        data = _make_valid_positions()
        data[0]["entry_price"] = 0.0
        issues = validate_logic(data, "position:test")
        assert any("entry_price 非正数" in i.message for i in issues)

    def test_logic_market_value_mismatch(self) -> None:
        """market_value 与 shares*price 不一致。"""
        data = _make_valid_positions()
        data[0]["market_value"] = 999999.0  # 偏差大
        issues = validate_logic(data, "position:test")
        assert any("偏差" in i.message for i in issues)

    def test_logic_market_value_correct(self) -> None:
        """market_value 一致无问题。"""
        data = _make_valid_positions()
        issues = validate_logic(data, "position:test")
        assert not any("偏差" in i.message for i in issues)

    def test_orders_valid(self) -> None:
        """合法订单无问题。"""
        issues = validate_logic(_make_valid_orders(), "position:default:orders")
        assert not any(i.level == QualityLevel.ERROR for i in issues)

    def test_engine_integration_valid(self) -> None:
        """质量引擎集成：合法持仓通过。"""
        engine = QualityEngineImpl()
        for v in PORTFOLIO_VALIDATORS:
            engine.register_validator("portfolio", v)
        result = engine.validate("position:default:positions", "portfolio", _make_valid_positions())
        assert result.passed
        assert result.score == 100.0

    def test_engine_integration_negative_shares(self) -> None:
        """质量引擎集成：负 shares 不通过。"""
        engine = QualityEngineImpl()
        for v in PORTFOLIO_VALIDATORS:
            engine.register_validator("portfolio", v)
        data = _make_valid_positions()
        data[0]["shares"] = -100
        result = engine.validate("position:test", "portfolio", data)
        assert not result.passed
