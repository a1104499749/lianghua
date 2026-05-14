"""
MACD 策略模块测试
- calc_macd
- MACDStrategy.generate_signals
- MACDStrategy.backtest
"""
import sys
import os
import pytest
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from strategies.macd_strategy import calc_macd, MACDStrategy
from conftest import make_kline_df


class TestCalcMacd:
    def test_returns_dataframe_with_columns(self):
        """应返回包含 macd_dif, macd_dea, macd_hist 三列的 DataFrame"""
        df = make_kline_df(n=100, trend="up")
        result = calc_macd(df['close'])
        assert isinstance(result, pd.DataFrame)
        assert "macd_dif" in result.columns
        assert "macd_dea" in result.columns
        assert "macd_hist" in result.columns
        assert len(result) == 100

    def test_histogram_is_diff_times_two(self):
        """柱状图 = (DIF - DEA) * 2"""
        df = make_kline_df(n=100, trend="up")
        result = calc_macd(df['close'])
        expected = (result["macd_dif"] - result["macd_dea"]) * 2
        pd.testing.assert_series_equal(result["macd_hist"], expected, check_names=False)

    def test_custom_params(self):
        """自定义参数应生效"""
        df = make_kline_df(n=100)
        r1 = calc_macd(df['close'], fast=12, slow=26, signal=9)
        r2 = calc_macd(df['close'], fast=5, slow=20, signal=5)
        # 不同参数应产生不同结果
        assert not r1["macd_dif"].equals(r2["macd_dif"])


class TestMACDStrategy:
    def test_name(self):
        assert MACDStrategy.name == "macd"

    def test_generate_signals_has_column(self):
        """应生成 signal 列"""
        df = make_kline_df(n=100, trend="up")
        strategy = MACDStrategy()
        result = strategy.generate_signals(df)
        assert "signal" in result.columns

    def test_signals_values(self):
        """signal 值只能是 1, -1, 0"""
        df = make_kline_df(n=200, trend="volatile")
        strategy = MACDStrategy()
        result = strategy.generate_signals(df)
        unique = set(result['signal'].unique())
        assert unique.issubset({1, -1, 0})

    def test_up_trend_has_buy_signal(self):
        """强势上涨应有买入信号"""
        df = make_kline_df(n=200, trend="up", start_price=20.0)
        strategy = MACDStrategy()
        result = strategy.generate_signals(df)
        assert (result['signal'] == 1).any()

    def test_backtest_returns_dict(self):
        """回测应返回标准结果字典"""
        df = make_kline_df(n=200, trend="up")
        strategy = MACDStrategy()
        result = strategy.backtest(df)
        assert isinstance(result, dict)
        assert "total_trades" in result
        assert "win_rate" in result
        assert "total_return" in result
