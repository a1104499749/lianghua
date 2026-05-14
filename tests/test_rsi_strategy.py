"""
RSI 策略模块测试
- calc_rsi
- RSIStrategy.generate_signals
- RSIStrategy.backtest
"""
import sys
import os
import pytest
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from strategies.rsi_strategy import calc_rsi, RSIStrategy
from conftest import make_kline_df


class TestCalcRsi:
    def test_rsi_range(self):
        """RSI 值应在 0-100 之间"""
        df = make_kline_df(n=100, trend="volatile")
        rsi = calc_rsi(df['close'], period=14)
        valid = rsi.dropna()
        assert (valid >= 0).all()
        assert (valid <= 100).all()

    def test_rsi_length(self):
        """RSI 长度应与输入一致"""
        df = make_kline_df(n=100)
        rsi = calc_rsi(df['close'], period=14)
        assert len(rsi) == 100

    def test_up_trend_high_rsi(self):
        """持续上涨趋势中 RSI 应偏高"""
        df = make_kline_df(n=100, trend="up", start_price=10.0)
        rsi = calc_rsi(df['close'], period=14)
        # 上涨趋势中后期 RSI 应 > 50
        assert rsi.iloc[-1] > 50

    def test_down_trend_low_rsi(self):
        """持续下跌趋势中 RSI 应偏低"""
        df = make_kline_df(n=100, trend="down", start_price=30.0)
        rsi = calc_rsi(df['close'], period=14)
        assert rsi.iloc[-1] < 50


class TestRSIStrategy:
    def test_name(self):
        assert RSIStrategy.name == "rsi"

    def test_generate_signals_has_column(self):
        df = make_kline_df(n=100)
        strategy = RSIStrategy()
        result = strategy.generate_signals(df)
        assert "signal" in result.columns

    def test_signals_values(self):
        df = make_kline_df(n=200, trend="volatile")
        strategy = RSIStrategy()
        result = strategy.generate_signals(df)
        unique = set(result['signal'].unique())
        assert unique.issubset({1, -1, 0})

    def test_backtest_returns_dict(self):
        df = make_kline_df(n=200, trend="volatile")
        strategy = RSIStrategy()
        result = strategy.backtest(df)
        assert isinstance(result, dict)
        assert "total_trades" in result
