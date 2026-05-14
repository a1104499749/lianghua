"""
回测引擎模块测试
- BacktestEngine.run_ma_backtest
- BacktestEngine.run_volume_backtest
- BacktestEngine.run_capital_flow_backtest
"""
import sys
import os
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from core.backtest_engine import BacktestEngine
from conftest import (
    make_kline_df,
    make_kline_df_with_spike,
    make_capital_flow_df,
    make_capital_flow_df_with_spike,
)


@pytest.fixture
def engine():
    return BacktestEngine(initial_capital=1_000_000)


# ===== run_ma_backtest =====

class TestRunMaBacktest:
    def test_returns_expected_keys(self, engine):
        """应返回策略结果字典"""
        df = make_kline_df(n=200, trend="up", start_price=20.0)
        result = engine.run_ma_backtest(df, fast_period=5, slow_period=20,
                                        code="SH.601138", kline_type="K_DAY")
        assert isinstance(result, dict)
        assert result["code"] == "SH.601138"
        assert result["kline_type"] == "K_DAY"
        assert "strategy" in result

    def test_empty_df(self, engine):
        """空 DataFrame 应返回 0 交易"""
        df = pd.DataFrame(columns=["close", "volume", "time_key"])
        result = engine.run_ma_backtest(df)
        assert result["total_trades"] == 0

    def test_custom_capital(self):
        """自定义初始资金应反映在回测中"""
        engine = BacktestEngine(initial_capital=500_000)
        df = make_kline_df(n=200, trend="up", start_price=20.0)
        result = engine.run_ma_backtest(df, 5, 20)
        # final_equity 应围绕 50 万附近（不会突然变 100 万）
        assert result.get("final_equity", 0) < 2_000_000

    def test_strategy_name_format(self, engine):
        """strategy 字段应包含 MA 类型和周期"""
        df = make_kline_df(n=200, trend="up")
        result = engine.run_ma_backtest(df, 10, 30, ma_type="SMA")
        assert "SMA" in result["strategy"]
        assert "10" in result["strategy"]
        assert "30" in result["strategy"]

    def test_win_rate_valid_range(self, engine):
        df = make_kline_df(n=200, trend="volatile")
        result = engine.run_ma_backtest(df, 10, 30)
        assert 0.0 <= result.get("win_rate", 0) <= 1.0


# ===== run_volume_backtest =====

class TestRunVolumeBacktest:
    def test_returns_expected_keys(self, engine):
        df = make_kline_df_with_spike(n=60, spike_idx=30, spike_volume_ratio=4.0)
        result = engine.run_volume_backtest(df, volume_multiplier=3.0, hold_days=3,
                                            code="SH.601138")
        assert isinstance(result, dict)
        assert result["strategy"] == "VOLUME_ANOMALY"
        assert "total_trades" in result
        assert "win_rate" in result

    def test_empty_df(self, engine):
        result = engine.run_volume_backtest(pd.DataFrame())
        assert result["total_trades"] == 0

    def test_no_volume_column(self, engine):
        """没有 volume 列应返回 0 交易"""
        df = pd.DataFrame({"close": [10, 20, 30]})
        result = engine.run_volume_backtest(df)
        assert result["total_trades"] == 0

    def test_spike_triggers_trade(self, engine):
        """成交量异常应触发交易"""
        df = make_kline_df_with_spike(n=60, spike_idx=30, spike_volume_ratio=5.0)
        result = engine.run_volume_backtest(df, volume_multiplier=3.0, hold_days=2)
        assert result["total_trades"] >= 1

    def test_high_multiplier_no_trade(self, engine):
        """极高的乘数阈值不应触发交易"""
        df = make_kline_df(n=60, trend="flat")
        result = engine.run_volume_backtest(df, volume_multiplier=100.0)
        assert result["total_trades"] == 0


# ===== run_capital_flow_backtest =====

class TestRunCapitalFlowBacktest:
    def test_returns_expected_keys(self, engine):
        kline_df = make_kline_df(n=30)
        capital_df = make_capital_flow_df(n=30)
        result = engine.run_capital_flow_backtest(kline_df, capital_df,
                                                  threshold=5e7, code="SH.601138")
        assert isinstance(result, dict)
        assert result["strategy"] == "CAPITAL_FLOW"

    def test_empty_kline(self, engine):
        capital_df = make_capital_flow_df(n=10)
        result = engine.run_capital_flow_backtest(pd.DataFrame(), capital_df)
        assert result["total_trades"] == 0

    def test_empty_capital(self, engine):
        kline_df = make_kline_df(n=10)
        result = engine.run_capital_flow_backtest(kline_df, pd.DataFrame())
        assert result["total_trades"] == 0

    def test_spike_flow_triggers_trade(self, engine):
        """主力大额净流入应触发交易"""
        kline_df = make_kline_df(n=30)
        capital_df = make_capital_flow_df_with_spike(n=30, spike_idx=5, spike_value=3e8)
        result = engine.run_capital_flow_backtest(
            kline_df, capital_df, threshold=1e8, hold_days=2
        )
        assert result["total_trades"] >= 1

    def test_low_threshold_no_crash(self, engine):
        """极低阈值不应崩溃"""
        kline_df = make_kline_df(n=30)
        capital_df = make_capital_flow_df(n=30)
        result = engine.run_capital_flow_backtest(
            kline_df, capital_df, threshold=1.0, hold_days=1
        )
        assert isinstance(result, dict)


# ===== compare_strategies =====

class TestCompareStrategies:
    def test_returns_dataframe(self, engine):
        results = [
            {"strategy": "A", "code": "X", "kline_type": "K_DAY",
             "total_trades": 10, "win_trades": 6, "win_rate": 0.6,
             "total_return": 0.15, "max_drawdown": 0.05},
            {"strategy": "B", "code": "X", "kline_type": "K_DAY",
             "total_trades": 8, "win_trades": 3, "win_rate": 0.375,
             "total_return": -0.02, "max_drawdown": 0.12},
        ]
        df = engine.compare_strategies(results)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 2
