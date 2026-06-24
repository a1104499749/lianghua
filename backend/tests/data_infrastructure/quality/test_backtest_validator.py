"""回测结果数据质量校验器测试。"""
from __future__ import annotations

from typing import Any, Dict

import pytest

from data_infrastructure.quality.engine import QualityEngineImpl, QualityLevel
from data_infrastructure.quality.validators.backtest_validator import (
    BACKTEST_VALIDATORS,
    validate_completeness,
    validate_format,
    validate_logic,
    validate_pnl_report,
)


def _make_valid_backtest() -> Dict[str, Any]:
    """构造合法回测结果。"""
    return {
        "strategy": "ma_cross",
        "code": "SH.600519",
        "kline_type": "K_DAY",
        "execution_mode": "T+1",
        "total_return": 0.25,
        "sharpe": 1.5,
        "max_drawdown": -0.12,
        "win_rate": 0.55,
        "total_trades": 20,
        "metrics": {"annual_return": 0.30, "volatility": 0.18},
        "pnl_report": {"total_pnl": 250000.0, "trade_count": 20},
    }


class TestBacktestValidators:
    """回测结果校验器测试。"""

    def test_completeness_none(self) -> None:
        """空数据。"""
        issues = validate_completeness(None, "backtest:SH.600519:K_DAY:ma_cross")
        assert len(issues) == 1
        assert issues[0].level == QualityLevel.ERROR

    def test_completeness_not_dict(self) -> None:
        """非 dict。"""
        issues = validate_completeness([1, 2], "backtest:test")
        assert any(i.level == QualityLevel.ERROR for i in issues)

    def test_completeness_missing_fields(self) -> None:
        """缺失必备字段。"""
        data = {"strategy": "ma_cross"}  # 缺 code/total_return 等
        issues = validate_completeness(data, "backtest:test")
        assert any("缺失字段" in i.message for i in issues)

    def test_completeness_missing_pnl(self) -> None:
        """缺失 pnl_report（WARNING）。"""
        data = _make_valid_backtest()
        del data["pnl_report"]
        issues = validate_completeness(data, "backtest:test")
        assert any("pnl_report" in i.message and i.level == QualityLevel.WARNING for i in issues)

    def test_format_total_trades_bool(self) -> None:
        """total_trades 为 bool（int 子类）。"""
        data = _make_valid_backtest()
        data["total_trades"] = True
        issues = validate_format(data, "backtest:test")
        assert any("bool" in i.message for i in issues)

    def test_format_sharpe_str(self) -> None:
        """sharpe 为字符串。"""
        data = _make_valid_backtest()
        data["sharpe"] = "1.5"
        issues = validate_format(data, "backtest:test")
        assert any("sharpe" in i.message and i.level == QualityLevel.ERROR for i in issues)

    def test_logic_positive_drawdown(self) -> None:
        """max_drawdown 为正数（WARNING）。"""
        data = _make_valid_backtest()
        data["max_drawdown"] = 0.12
        issues = validate_logic(data, "backtest:test")
        assert any("max_drawdown" in i.message for i in issues)

    def test_logic_negative_trades(self) -> None:
        """total_trades 负数（ERROR）。"""
        data = _make_valid_backtest()
        data["total_trades"] = -5
        issues = validate_logic(data, "backtest:test")
        assert any("total_trades 负数" in i.message for i in issues)

    def test_logic_win_rate_out_of_range(self) -> None:
        """win_rate 超出 [0,1]。"""
        data = _make_valid_backtest()
        data["win_rate"] = 1.5
        issues = validate_logic(data, "backtest:test")
        assert any("win_rate" in i.message for i in issues)

    def test_logic_extreme_sharpe(self) -> None:
        """sharpe 极端值。"""
        data = _make_valid_backtest()
        data["sharpe"] = 15.0
        issues = validate_logic(data, "backtest:test")
        assert any("sharpe 极端值" in i.message for i in issues)

    def test_pnl_report_empty(self) -> None:
        """pnl_report 为空 dict。"""
        data = _make_valid_backtest()
        data["pnl_report"] = {}
        issues = validate_pnl_report(data, "backtest:test")
        assert any("pnl_report 为空" in i.message for i in issues)

    def test_pnl_report_not_dict(self) -> None:
        """pnl_report 非 dict。"""
        data = _make_valid_backtest()
        data["pnl_report"] = "not_a_dict"
        issues = validate_pnl_report(data, "backtest:test")
        assert any("应为 dict" in i.message for i in issues)

    def test_engine_integration_valid(self) -> None:
        """质量引擎集成：合法回测结果通过。"""
        engine = QualityEngineImpl()
        for v in BACKTEST_VALIDATORS:
            engine.register_validator("backtest", v)
        result = engine.validate("backtest:test", "backtest", _make_valid_backtest())
        assert result.passed
        assert result.score == 100.0

    def test_engine_integration_negative_trades(self) -> None:
        """质量引擎集成：负 trades 不通过。"""
        engine = QualityEngineImpl()
        for v in BACKTEST_VALIDATORS:
            engine.register_validator("backtest", v)
        data = _make_valid_backtest()
        data["total_trades"] = -5
        result = engine.validate("backtest:test", "backtest", data)
        assert not result.passed
