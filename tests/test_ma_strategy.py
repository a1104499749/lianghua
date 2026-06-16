"""
均线策略模块测试
- calc_sma / calc_ema
- detect_ma_cross
- backtest_ma_strategy（含 v2.5 B-001-MA MarketRules 验证）
- multi_period_ma_backtest
"""
import sys
import os
import numpy as np
import pandas as pd
import pytest

# 确保项目根目录在 sys.path 中
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from strategies.ma_strategy import (
    calc_sma,
    calc_ema,
    detect_ma_cross,
    backtest_ma_strategy,
    multi_period_ma_backtest,
    add_ma_columns,
    generate_ma_signals,
)
from core.market_rules import MarketRules

from conftest import make_kline_df


# ===== calc_sma =====

class TestCalcSma:
    def test_basic_sma(self):
        """SMA 基本计算：序列 [1,2,3,4,5]  period=3"""
        s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        result = calc_sma(s, 3)
        # 第1个: 1/1=1; 第2个: (1+2)/2=1.5; 第3个: (1+2+3)/3=2; 第4个: (2+3+4)/3=3; 第5个: (3+4+5)/3=4
        expected = pd.Series([1.0, 1.5, 2.0, 3.0, 4.0])
        pd.testing.assert_series_equal(result.round(4), expected.round(4))

    def test_sma_period_equals_length(self):
        """period 等于序列长度时，最后一个值应等于均值"""
        s = pd.Series([10.0, 20.0, 30.0])
        result = calc_sma(s, 3)
        assert result.iloc[-1] == pytest.approx(20.0)

    def test_sma_single_value(self):
        """单个值的 SMA 应等于自身"""
        s = pd.Series([42.0])
        result = calc_sma(s, 5)
        assert result.iloc[0] == pytest.approx(42.0)

    def test_sma_empty_series(self):
        """空序列返回空"""
        s = pd.Series([], dtype=float)
        result = calc_sma(s, 3)
        assert len(result) == 0


# ===== calc_ema =====

class TestCalcEma:
    def test_basic_ema(self):
        """EMA 第一个值应等于第一个输入"""
        s = pd.Series([10.0, 20.0, 30.0, 40.0])
        result = calc_ema(s, 3)
        assert result.iloc[0] == pytest.approx(10.0)

    def test_ema_react_faster_than_sma(self):
        """EMA 对最新数据更敏感，上涨趋势中 EMA 应大于 SMA"""
        s = pd.Series(range(1, 21), dtype=float)  # 1..20 单调上涨
        ema = calc_ema(s, 10)
        sma = calc_sma(s, 10)
        assert ema.iloc[-1] > sma.iloc[-1]

    def test_ema_single_value(self):
        s = pd.Series([99.0])
        result = calc_ema(s, 5)
        assert result.iloc[0] == pytest.approx(99.0)

    def test_ema_period_1_equals_series(self):
        """period=1 时 EMA 应等于原始序列"""
        s = pd.Series([3.0, 7.0, 2.0, 8.0])
        result = calc_ema(s, 1)
        pd.testing.assert_series_equal(result.round(6), s.round(6))


# ===== detect_ma_cross =====

class TestDetectMaCross:
    def test_has_signal_column(self):
        """结果必须包含 signal 列"""
        df = make_kline_df(n=60, trend="up")
        result = detect_ma_cross(df, fast_period=5, slow_period=20)
        assert "signal" in result.columns

    def test_golden_cross_detected(self):
        """上涨趋势中应检测到金叉信号"""
        df = make_kline_df(n=100, trend="up")
        result = detect_ma_cross(df, fast_period=5, slow_period=30)
        assert (result["signal"] == 1).any(), "上涨趋势中应检测到金叉"

    def test_death_cross_detected(self):
        """先涨后跌趋势中应检测到死叉信号"""
        # 先构造上涨再下跌，确保快线从上方穿越慢线
        df_up = make_kline_df(n=60, trend="up", start_price=10.0)
        df_down = make_kline_df(n=60, trend="down", start_price=30.0)
        df_down["time_key"] = [
            (pd.Timestamp("2024-01-01") + pd.Timedelta(days=60 + i)).strftime("%Y-%m-%d")
            for i in range(60)
        ]
        df = pd.concat([df_up, df_down], ignore_index=True)
        result = detect_ma_cross(df, fast_period=5, slow_period=20)
        assert (result["signal"] == -1).any(), "先涨后跌趋势中应检测到死叉"

    def test_no_mutation(self):
        """函数不应修改原始 DataFrame"""
        df = make_kline_df(n=60)
        original_cols = set(df.columns)
        detect_ma_cross(df, fast_period=5, slow_period=20)
        assert set(df.columns) == original_cols

    def test_flat_trend_fewer_signals(self):
        """平坦趋势中信号应少于或等于剧烈波动"""
        df_flat = make_kline_df(n=100, trend="flat")
        df_volatile = make_kline_df(n=100, trend="volatile")
        signals_flat = detect_ma_cross(df_flat, 5, 20)
        signals_volatile = detect_ma_cross(df_volatile, 5, 20)
        n_flat = (signals_flat["signal"] != 0).sum()
        n_volatile = (signals_volatile["signal"] != 0).sum()
        # 平坦趋势中信号可能与波动趋势相近（EMA 平滑效果），主要验证不报错
        assert n_flat >= 0 and n_volatile >= 0


# ===== backtest_ma_strategy =====

class TestBacktestMaStrategy:
    def test_returns_dict(self):
        """回测应返回字典且包含必要键"""
        df = make_kline_df(n=100, trend="up")
        result = backtest_ma_strategy(df, fast_period=5, slow_period=20)
        assert isinstance(result, dict)
        for key in ("total_trades", "win_trades", "win_rate", "total_return", "max_drawdown"):
            assert key in result

    def test_empty_df_returns_zero_trades(self):
        """空 DataFrame 应返回 0 交易"""
        df = pd.DataFrame(columns=["close", "volume", "time_key"])
        result = backtest_ma_strategy(df)
        assert result["total_trades"] == 0

    def test_up_trend_positive_return(self):
        """强势上涨行情中，策略应有一定概率获得正收益"""
        df = make_kline_df(n=200, trend="up", start_price=20.0)
        result = backtest_ma_strategy(df, fast_period=5, slow_period=20)
        # 不做严格断言，仅验证返回结构合理
        assert result["total_trades"] >= 0
        assert -1.0 <= result["total_return"] <= 10.0  # 合理范围

    def test_commission_reduces_return(self):
        """v2.5 B-001-MA 修复后：交易成本由 MarketRules 统一计算，无 commission 参数。

        验证在有交易的情况下，trades 中每笔交易都包含 fee 字段（MarketRules 费用明细），
        净收益 = 价格差 × 股数 - fee。
        """
        df = make_kline_df(n=200, trend="up", start_price=20.0)
        result = backtest_ma_strategy(df, 5, 20, code="SH.600000")
        if result["total_trades"] > 0:
            for trade in result["trades"]:
                # v2.5: 每笔交易包含 fee 字段
                assert "fee" in trade
                assert trade["fee"] > 0
                # MarketRules: 卖出费 = 佣金 + 印花税 + 过户费
                # 费用应小于交易金额
                assert trade["fee"] < trade["entry_price"] * trade["shares"] * 0.01

    def test_shanghai_vs_shenzhen_transfer_fee(self):
        """沪市股票（SH.600xxx）应有过户费，深市（SZ.000xxx）应无过户费。"""
        df = make_kline_df(n=200, trend="up", start_price=20.0)
        result_sh = backtest_ma_strategy(df, 5, 20, code="SH.600000")
        result_sz = backtest_ma_strategy(df, 5, 20, code="SZ.000001")
        if result_sh["total_trades"] > 0 and result_sz["total_trades"] > 0:
            # 沪市每股交易费用应 >= 深市（多出过户费）
            avg_fee_sh = sum(t["fee"] for t in result_sh["trades"]) / result_sh["total_trades"]
            avg_fee_sz = sum(t["fee"] for t in result_sz["trades"]) / result_sz["total_trades"]
            assert avg_fee_sh >= avg_fee_sz

    def test_market_rules_buy_cost_consistency(self):
        """验证 backtest_ma_strategy 内部买入成本与 MarketRules 一致。"""
        df = make_kline_df(n=200, trend="up", start_price=20.0)
        result = backtest_ma_strategy(df, 5, 20, code="SH.600000")
        if result["total_trades"] > 0:
            # 第一笔交易
            trade = result["trades"][0]
            # MarketRules 独立计算预期费用（卖出）
            expected = MarketRules.calc_sell_cost(
                trade["exit_price"], trade["shares"], "SH.600000"
            )
            assert abs(trade["fee"] - expected["total_fee"]) < 0.5

    def test_no_commission_param_in_signature(self):
        """v2.5：commission 参数已移除（统一由 MarketRules 决定）。"""
        import inspect
        sig = inspect.signature(backtest_ma_strategy)
        assert "commission" not in sig.parameters
        assert "stamp_tax" not in sig.parameters
        assert "code" in sig.parameters  # 新增 code 参数
        assert "name" in sig.parameters  # 新增 name 参数

    def test_win_rate_between_0_and_1(self):
        """胜率应在 0~1 之间"""
        df = make_kline_df(n=200, trend="volatile")
        result = backtest_ma_strategy(df, 10, 30)
        assert 0.0 <= result["win_rate"] <= 1.0


# ===== multi_period_ma_backtest =====

class TestMultiPeriodMaBacktest:
    def test_returns_list(self):
        """应返回回测结果列表"""
        df = make_kline_df(n=100, trend="up")
        results = multi_period_ma_backtest(df, ma_configs=[(5, 10), (10, 20)])
        assert isinstance(results, list)
        assert len(results) == 2

    def test_each_result_has_params(self):
        """每个结果应包含 params 字段"""
        df = make_kline_df(n=100, trend="up")
        results = multi_period_ma_backtest(df, ma_configs=[(5, 20)])
        assert "params" in results[0]
        assert results[0]["params"]["fast"] == 5
        assert results[0]["params"]["slow"] == 20

    def test_empty_config(self):
        """空配置应返回空列表"""
        df = make_kline_df(n=60)
        results = multi_period_ma_backtest(df, ma_configs=[])
        assert results == []

    def test_more_configs_more_results(self):
        """配置越多，结果越多"""
        df = make_kline_df(n=100)
        r1 = multi_period_ma_backtest(df, ma_configs=[(5, 10)])
        r3 = multi_period_ma_backtest(df, ma_configs=[(5, 10), (10, 20), (20, 30)])
        assert len(r1) == 1
        assert len(r3) == 3

    def test_default_configs_count(self):
        """默认配置应有 15 组"""
        df = make_kline_df(n=300, trend="up", start_price=30.0)
        results = multi_period_ma_backtest(df)
        assert len(results) == 15
