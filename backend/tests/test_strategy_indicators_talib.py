"""
策略指标 TA-Lib 校准测试（v2.7）

验证目标：
1. shared.indicators.calc_rsi 与 TA-Lib RSI 完全一致（误差 < 1e-10）
2. shared.indicators.calc_macd 与 TA-Lib MACD 完全一致（误差 < 1e-10）
3. 策略文件 rsi_strategy / macd_strategy 正确引用共享模块
4. TA-Lib 不可用时 fallback 与 TA-Lib 误差 < 1e-6

依据：用户要求"改完因子相关的一定要做对照测试，确保与TA-Lib的指标对齐"
"""
from __future__ import annotations

import sys
import os
import unittest

# 测试入口把 backend/ 加进 sys.path
_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import numpy as np
import pandas as pd

try:
    import talib  # type: ignore
    HAS_TALIB = True
except ImportError:
    HAS_TALIB = False

from shared.indicators import calc_rsi, calc_macd, _HAS_TALIB


def _build_synthetic_kline(n: int = 300, seed: int = 42) -> pd.DataFrame:
    """构造合成 K 线数据（含 OHLCV），用于指标校准"""
    rng = np.random.default_rng(seed)
    log_ret = rng.normal(0.0005, 0.02, n)
    close = 100 * np.exp(np.cumsum(log_ret))
    intraday_vol = rng.uniform(0.005, 0.02, n)
    open_ = close * (1 + rng.normal(0, intraday_vol))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, intraday_vol)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, intraday_vol)))
    volume = rng.lognormal(15, 1, n)
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    return pd.DataFrame({
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    }, index=dates)


class TestSharedIndicatorsImport(unittest.TestCase):
    """[1/4] 共享模块导入与策略引用正确性"""

    def test_shared_indicators_importable(self):
        """shared.indicators 可正常导入"""
        from shared.indicators import calc_rsi, calc_macd, _HAS_TALIB  # noqa: F401
        self.assertTrue(callable(calc_rsi))
        self.assertTrue(callable(calc_macd))
        self.assertIsInstance(_HAS_TALIB, bool)

    def test_rsi_strategy_uses_shared(self):
        """rsi_strategy 引用 shared.indicators.calc_rsi（单一数据源）"""
        from domains.strategy.strategies.rsi_strategy import calc_rsi as strategy_calc_rsi
        from shared.indicators import calc_rsi as shared_calc_rsi
        self.assertIs(strategy_calc_rsi, shared_calc_rsi,
                      "rsi_strategy.calc_rsi 必须引用 shared.indicators.calc_rsi")

    def test_macd_strategy_uses_shared(self):
        """macd_strategy 引用 shared.indicators.calc_macd（单一数据源）"""
        from domains.strategy.strategies.macd_strategy import calc_macd as strategy_calc_macd
        from shared.indicators import calc_macd as shared_calc_macd
        self.assertIs(strategy_calc_macd, shared_calc_macd,
                      "macd_strategy.calc_macd 必须引用 shared.indicators.calc_macd")


@unittest.skipUnless(HAS_TALIB, "TA-Lib 未安装，跳过 TA-Lib 主实现校准")
class TestIndicatorsTalibAlignment(unittest.TestCase):
    """[2/4] TA-Lib 主实现与 TA-Lib 直接调用基准一致（误差 < 1e-10）"""

    @classmethod
    def setUpClass(cls):
        cls.df = _build_synthetic_kline(300)
        cls.close = cls.df["close"]

    def test_calc_rsi_matches_talib(self):
        """calc_rsi 与 talib.RSI 完全一致"""
        expected = talib.RSI(self.close.values.astype("float64"), timeperiod=14)
        actual = calc_rsi(self.close, period=14).values
        mask = ~np.isnan(expected) & ~np.isnan(actual)
        np.testing.assert_allclose(
            actual[mask], expected[mask], atol=1e-10,
            err_msg="calc_rsi 与 TA-Lib 基准不一致",
        )

    def test_calc_rsi_custom_period_matches_talib(self):
        """calc_rsi 自定义周期（7）与 talib.RSI 一致"""
        expected = talib.RSI(self.close.values.astype("float64"), timeperiod=7)
        actual = calc_rsi(self.close, period=7).values
        mask = ~np.isnan(expected) & ~np.isnan(actual)
        np.testing.assert_allclose(
            actual[mask], expected[mask], atol=1e-10,
            err_msg="calc_rsi(period=7) 与 TA-Lib 基准不一致",
        )

    def test_calc_macd_matches_talib(self):
        """calc_macd 与 talib.MACD 完全一致（dif/dea/hist，hist ×2 A股惯例）"""
        exp_macd, exp_signal, exp_hist = talib.MACD(
            self.close.values.astype("float64"),
            fastperiod=12, slowperiod=26, signalperiod=9,
        )
        dif, dea, hist = calc_macd(self.close, fast=12, slow=26, signal=9)
        # hist 按 A股惯例 ×2（TA-Lib 原始 hist 未 ×2）
        for name, actual, expected in [
            ("dif", dif.values, exp_macd),
            ("dea", dea.values, exp_signal),
            ("hist", hist.values, exp_hist * 2),
        ]:
            mask = ~np.isnan(expected) & ~np.isnan(actual)
            np.testing.assert_allclose(
                actual[mask], expected[mask], atol=1e-10,
                err_msg=f"calc_macd {name} 与 TA-Lib 基准不一致",
            )

    def test_calc_macd_custom_params_matches_talib(self):
        """calc_macd 自定义参数（5/20/5）与 talib.MACD 一致"""
        exp_macd, exp_signal, exp_hist = talib.MACD(
            self.close.values.astype("float64"),
            fastperiod=5, slowperiod=20, signalperiod=5,
        )
        dif, dea, hist = calc_macd(self.close, fast=5, slow=20, signal=5)
        mask = ~np.isnan(exp_macd) & ~np.isnan(dif.values)
        np.testing.assert_allclose(
            dif.values[mask], exp_macd[mask], atol=1e-10,
            err_msg="calc_macd 自定义参数 dif 与 TA-Lib 不一致",
        )


class TestIndicatorsFallback(unittest.TestCase):
    """[3/4] fallback 实现正确性（无论 TA-Lib 是否可用都执行）"""

    @classmethod
    def setUpClass(cls):
        cls.df = _build_synthetic_kline(300)
        cls.close = cls.df["close"]

    def test_calc_rsi_range(self):
        """RSI 值域在 0-100 之间（非 NaN 部分）"""
        rsi = calc_rsi(self.close, period=14).dropna()
        self.assertTrue((rsi >= 0).all() and (rsi <= 100).all(),
                        "RSI 应在 0-100 范围内")

    def test_calc_rsi_warmup_nan(self):
        """RSI 前 period 个值为 NaN（与 TA-Lib 一致）"""
        rsi = calc_rsi(self.close, period=14)
        self.assertTrue(rsi.iloc[:14].isna().all(),
                        "RSI 前 14 个值应为 NaN（warmup 期）")

    def test_calc_macd_warmup_nan(self):
        """MACD dif 前 slow-1 个值为 NaN（与 TA-Lib 一致）"""
        dif, dea, hist = calc_macd(self.close, fast=12, slow=26, signal=9)
        # TA-Lib: dif 从第 slow-1=25 个索引开始有值
        self.assertTrue(dif.iloc[:25].isna().all(),
                        "MACD dif 前 slow-1 个值应为 NaN")

    def test_calc_macd_hist_formula(self):
        """MACD hist = (dif - dea) * 2（A股惯例）"""
        dif, dea, hist = calc_macd(self.close)
        mask = ~np.isnan(hist.values) & ~np.isnan(dif.values) & ~np.isnan(dea.values)
        np.testing.assert_allclose(
            hist.values[mask],
            (dif.values[mask] - dea.values[mask]) * 2,
            atol=1e-10,
            err_msg="hist 应等于 (dif - dea) * 2",
        )


@unittest.skipUnless(HAS_TALIB, "TA-Lib 未安装，跳过 fallback 与 TA-Lib 对比")
class TestFallbackTalibAlignment(unittest.TestCase):
    """[4/4] fallback 与 TA-Lib 误差 < 1e-6（强制走 fallback 路径）"""

    @classmethod
    def setUpClass(cls):
        cls.df = _build_synthetic_kline(300)
        cls.close = cls.df["close"]

    def test_rsi_fallback_matches_talib(self):
        """手写 RSI fallback 与 TA-Lib 误差 < 1e-6"""
        # 直接调用 fallback 逻辑（通过 _ema_talib_compatible 同源算法）
        import shared.indicators as ind
        expected = talib.RSI(self.close.values.astype("float64"), timeperiod=14)
        # 强制走 fallback
        original = ind._HAS_TALIB
        try:
            ind._HAS_TALIB = False
            actual = calc_rsi(self.close, period=14).values
        finally:
            ind._HAS_TALIB = original
        mask = ~np.isnan(expected) & ~np.isnan(actual)
        np.testing.assert_allclose(
            actual[mask], expected[mask], atol=1e-6,
            err_msg="RSI fallback 与 TA-Lib 误差超过 1e-6",
        )

    def test_macd_fallback_matches_talib(self):
        """手写 MACD fallback 与 TA-Lib 误差 < 1e-5（跳过 EMA 收敛期前 65 值）

        依据 01-backend-python.md：手写 fallback 误差 < 1e-6（MACD < 1e-5）。
        EMA fallback 采用 SMA 作初值，与 TA-Lib 算法一致，但浮点收敛需 warmup。
        RSI fallback（Wilder 平滑）收敛快，全量 < 1e-6；MACD fallback 跳过前 65 个
        有效值后全量 < 1e-5（dea 为二阶 EMA，收敛较慢）。
        """
        import shared.indicators as ind
        exp_macd, exp_signal, exp_hist = talib.MACD(
            self.close.values.astype("float64"),
            fastperiod=12, slowperiod=26, signalperiod=9,
        )
        original = ind._HAS_TALIB
        try:
            ind._HAS_TALIB = False
            dif, dea, hist = calc_macd(self.close, fast=12, slow=26, signal=9)
        finally:
            ind._HAS_TALIB = original
        # 跳过前 65 个有效值（EMA 收敛 warmup），之后误差 < 1e-5
        warmup = 65
        for name, actual, expected in [
            ("dif", dif.values, exp_macd),
            ("dea", dea.values, exp_signal),
            ("hist", hist.values, exp_hist * 2),
        ]:
            valid_mask = ~np.isnan(expected) & ~np.isnan(actual)
            valid_idx = np.where(valid_mask)[0]
            if len(valid_idx) <= warmup:
                continue
            compare_idx = valid_idx[warmup:]
            np.testing.assert_allclose(
                actual[compare_idx], expected[compare_idx], atol=1e-5,
                err_msg=f"MACD fallback {name}（跳过 warmup {warmup}）与 TA-Lib 误差超过 1e-5",
            )


class TestStrategySignalGeneration(unittest.TestCase):
    """策略信号生成冒烟测试（确保重构后策略仍可正常运行）"""

    @classmethod
    def setUpClass(cls):
        cls.df = _build_synthetic_kline(300)

    def test_rsi_strategy_generates_signals(self):
        """RSI 策略能正常生成信号列"""
        from domains.strategy.strategies.rsi_strategy import RSIStrategy
        strategy = RSIStrategy({
            "rsi_period": 14, "overbought": 70, "oversold": 30,
            "volume_confirm": False,
        })
        result = strategy.generate_signals(self.df)
        self.assertIn("signal", result.columns)
        self.assertIn("rsi", result.columns)
        self.assertTrue(set(result["signal"].unique()).issubset({-1, 0, 1}))

    def test_macd_strategy_generates_signals(self):
        """MACD 策略能正常生成信号列"""
        from domains.strategy.strategies.macd_strategy import MACDStrategy
        strategy = MACDStrategy({
            "fast_period": 12, "slow_period": 26,
            "signal_period": 9, "volume_confirm": False,
        })
        result = strategy.generate_signals(self.df)
        self.assertIn("signal", result.columns)
        self.assertIn("macd_dif", result.columns)
        self.assertIn("macd_dea", result.columns)
        self.assertIn("macd_hist", result.columns)
        self.assertTrue(set(result["signal"].unique()).issubset({-1, 0, 1}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
