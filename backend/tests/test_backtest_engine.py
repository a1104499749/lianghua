"""
回测引擎测试（v2.7）

验证目标：
1. BacktestEngine.run(signal_fn=...) 基本功能（无 strategy.backtest() 调用）
2. BacktestEngine.run(strategy=...) 通过 BaseStrategy.generate_signals 编排
3. 日线 T+1 成交模式（信号日 t，成交日 t+1）
4. 1min T+0 成交模式（信号当根 K 线即成交）
5. BacktestApplicationService.run_backtest 端到端
6. run_multi_strategy 跨策略对比
7. 交易成本正确扣除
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


def _build_daily_kline(n: int = 100, seed: int = 42) -> pd.DataFrame:
    """构造日线 K 线（含 OHLCV + time_key）"""
    rng = np.random.default_rng(seed)
    log_ret = rng.normal(0.001, 0.02, n)
    close = 100 * np.exp(np.cumsum(log_ret))
    intraday_vol = rng.uniform(0.005, 0.02, n)
    open_ = close * (1 + rng.normal(0, intraday_vol))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, intraday_vol)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, intraday_vol)))
    volume = rng.lognormal(15, 1, n)
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    return pd.DataFrame({
        "time_key": [d.strftime("%Y-%m-%d") for d in dates],
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    }, index=dates)


def _build_1min_kline(n: int = 500, seed: int = 42) -> pd.DataFrame:
    """构造 1 分钟 K 线"""
    rng = np.random.default_rng(seed)
    log_ret = rng.normal(0.0001, 0.005, n)
    close = 100 * np.exp(np.cumsum(log_ret))
    intraday_vol = rng.uniform(0.001, 0.005, n)
    open_ = close * (1 + rng.normal(0, intraday_vol))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, intraday_vol)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, intraday_vol)))
    volume = rng.lognormal(10, 1, n)
    dates = pd.date_range("2024-01-01 09:30", periods=n, freq="1min")
    return pd.DataFrame({
        "time_key": [d.strftime("%Y-%m-%d %H:%M") for d in dates],
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    }, index=dates)


def _ma_cross_signal(df: pd.DataFrame) -> pd.Series:
    """简单均线交叉信号：MA5 上穿 MA20 买入，下穿卖出"""
    ma5 = df["close"].rolling(5).mean()
    ma20 = df["close"].rolling(20).mean()
    fast_above = (ma5 > ma20).astype(int)
    cross = fast_above.diff()
    sig = pd.Series(0, index=df.index)
    sig[cross == 1] = 1
    sig[cross == -1] = -1
    return sig


class TestBacktestEngineBasic(unittest.TestCase):
    """[1/7] BacktestEngine 基本功能"""

    def test_run_with_signal_fn(self):
        """signal_fn 模式可运行"""
        df = _build_daily_kline(100)
        from domains.backtest.services import BacktestEngine
        engine = BacktestEngine(initial_capital=1_000_000)
        bt = engine.run(
            df=df, signal_fn=_ma_cross_signal,
            code="SZ.000725", strategy_name="ma_cross_test",
            kline_type="K_DAY",
        )
        self.assertEqual(bt.code, "SZ.000725")
        self.assertEqual(bt.kline_type, "K_DAY")
        self.assertEqual(bt.initial_capital, 1_000_000)
        self.assertGreater(bt.final_capital, 0)
        self.assertEqual(bt.metrics["execution_mode"], "T+1")

    def test_run_with_strategy(self):
        """strategy 模式可运行（不调用 strategy.backtest）"""
        df = _build_daily_kline(100)
        from domains.backtest.services import BacktestEngine
        from domains.strategy.strategies.ma_strategy import MACrossStrategy
        engine = BacktestEngine(initial_capital=1_000_000)
        strategy = MACrossStrategy({"fast": 5, "slow": 20, "volume_confirm": False})
        bt = engine.run(
            df=df, strategy=strategy,
            code="SZ.000725", kline_type="K_DAY",
        )
        self.assertEqual(bt.strategy_name, "ma_cross")
        self.assertGreater(bt.final_capital, 0)

    def test_run_empty_df(self):
        """空 DataFrame 返回初始资金"""
        from domains.backtest.services import BacktestEngine
        engine = BacktestEngine(initial_capital=500_000)
        bt = engine.run(df=pd.DataFrame(), signal_fn=lambda df: pd.Series(), code="SZ.000725")
        self.assertEqual(bt.final_capital, 500_000)
        self.assertEqual(bt.total_return, 0.0)

    def test_run_strategy_helper(self):
        """run_strategy 便捷方法"""
        df = _build_daily_kline(100)
        from domains.backtest.services import BacktestEngine
        from domains.strategy.strategies.ma_strategy import MACrossStrategy
        engine = BacktestEngine()
        strategy = MACrossStrategy({"fast": 5, "slow": 20, "volume_confirm": False})
        bt = engine.run_strategy(df=df, strategy=strategy, code="SZ.000725", kline_type="K_DAY")
        self.assertEqual(bt.code, "SZ.000725")


class TestExecutionModes(unittest.TestCase):
    """[2/7] 成交模式：日线 T+1 / 1min T+0"""

    def test_daily_default_t_plus_1(self):
        """日线默认 T+1"""
        df = _build_daily_kline(100)
        from domains.backtest.services import BacktestEngine
        engine = BacktestEngine()
        bt = engine.run(
            df=df, signal_fn=_ma_cross_signal,
            code="SZ.000725", kline_type="K_DAY",
        )
        self.assertEqual(bt.metrics["execution_mode"], "T+1")

    def test_1min_default_t_plus_0(self):
        """1min 默认 T+0"""
        df = _build_1min_kline(500)
        from domains.backtest.services import BacktestEngine
        engine = BacktestEngine()
        bt = engine.run(
            df=df, signal_fn=_ma_cross_signal,
            code="SZ.000725", kline_type="K_1M",
        )
        self.assertEqual(bt.metrics["execution_mode"], "T+0")

    def test_explicit_execution_override(self):
        """显式 execution 参数覆盖默认"""
        df = _build_daily_kline(100)
        from domains.backtest.services import BacktestEngine
        engine = BacktestEngine()
        bt = engine.run(
            df=df, signal_fn=_ma_cross_signal,
            code="SZ.000725", kline_type="K_DAY",
            execution="T+0",
        )
        self.assertEqual(bt.metrics["execution_mode"], "T+0")

    def test_t_plus_1_delays_execution(self):
        """T+1 模式下，信号日 t 的成交发生在 t+1

        构造场景：第 10 日产生买入信号，T+1 模式下第 11 日才成交。
        通过对比 T+0 和 T+1 的成交价验证。
        """
        # 构造 20 日数据，第 10 日 close=100，第 11 日 close=110
        dates = pd.date_range("2024-01-01", periods=20, freq="D")
        close = np.ones(20) * 100.0
        close[10] = 100.0  # 信号日
        close[11] = 110.0  # T+1 成交日
        df = pd.DataFrame({
            "time_key": [d.strftime("%Y-%m-%d") for d in dates],
            "open": close, "high": close, "low": close,
            "close": close, "volume": np.ones(20) * 10000,
        }, index=dates)

        # 信号：第 10 日买入
        sig = pd.Series(0, index=df.index)
        sig.iloc[10] = 1

        from domains.backtest.services import BacktestEngine, TransactionCostModel
        # 零成本模型，便于验证成交价
        engine = BacktestEngine(cost_model=TransactionCostModel.zero())

        # T+0：第 10 日成交，entry_price = 100
        bt_t0 = engine.run(df=df, signal_fn=lambda df: sig, code="SZ.000725",
                           kline_type="K_DAY", execution="T+0")
        # T+1：第 11 日成交，entry_price = 110
        bt_t1 = engine.run(df=df, signal_fn=lambda df: sig, code="SZ.000725",
                           kline_type="K_DAY", execution="T+1")

        self.assertEqual(bt_t0.metrics["execution_mode"], "T+0")
        self.assertEqual(bt_t1.metrics["execution_mode"], "T+1")
        # 两种模式都应有成交
        self.assertGreater(bt_t0.total_trades, 0)
        self.assertGreater(bt_t1.total_trades, 0)
        # T+0 entry_price=100, T+1 entry_price=110
        self.assertAlmostEqual(bt_t0.trades[0].entry_price, 100.0, places=6)
        self.assertAlmostEqual(bt_t1.trades[0].entry_price, 110.0, places=6)


class TestTransactionCost(unittest.TestCase):
    """[3/7] 交易成本扣除"""

    def test_cost_reduces_capital(self):
        """有成本时 final_capital < 无成本时"""
        df = _build_daily_kline(100)
        from domains.backtest.services import BacktestEngine, TransactionCostModel

        engine_zero = BacktestEngine(cost_model=TransactionCostModel.zero())
        engine_default = BacktestEngine(cost_model=TransactionCostModel.default())

        bt_zero = engine_zero.run(df=df, signal_fn=_ma_cross_signal, code="SZ.000725", kline_type="K_DAY")
        bt_default = engine_default.run(df=df, signal_fn=_ma_cross_signal, code="SZ.000725", kline_type="K_DAY")

        # 有成本时 final_capital 应小于等于无成本时（允许相等当无交易时）
        if bt_zero.total_trades > 0:
            self.assertLessEqual(bt_default.final_capital, bt_zero.final_capital,
                                 "有交易成本时 final_capital 应 <= 无成本时")

    def test_zero_cost_model(self):
        """零成本模型：无滑点无手续费"""
        from domains.backtest.transaction_cost import TransactionCostModel
        model = TransactionCostModel.zero()
        bd = model.calc_trade(price=10.0, shares=100, side="buy", is_shanghai=True)
        self.assertEqual(bd.commission, 0.0)
        self.assertEqual(bd.stamp_tax, 0.0)
        self.assertEqual(bd.slippage, 0.0)
        self.assertEqual(bd.total_fee, 0.0)


class TestApplicationService(unittest.TestCase):
    """[4/7] BacktestApplicationService 端到端"""

    def test_run_backtest_daily(self):
        """日线回测端到端"""
        df = _build_daily_kline(100)
        from applications.backtest.services import BacktestApplicationService, BacktestRequest
        svc = BacktestApplicationService()
        req = BacktestRequest(
            df=df, code="SZ.000725", kline_type="K_DAY",
            strategy_name="ma_cross",
            params={"fast": 5, "slow": 20, "volume_confirm": False},
            initial_capital=1_000_000,
        )
        resp = svc.run_backtest(req)
        self.assertEqual(resp.strategy, "ma_cross")
        self.assertEqual(resp.code, "SZ.000725")
        self.assertEqual(resp.kline_type, "K_DAY")
        self.assertEqual(resp.execution_mode, "T+1")
        self.assertIn("sharpe", resp.metrics)
        self.assertIn("max_drawdown", resp.metrics)

    def test_run_backtest_1min(self):
        """1min 回测端到端"""
        df = _build_1min_kline(500)
        from applications.backtest.services import BacktestApplicationService, BacktestRequest
        svc = BacktestApplicationService()
        req = BacktestRequest(
            df=df, code="SZ.000725", kline_type="K_1M",
            strategy_name="ma_cross",
            params={"fast": 5, "slow": 20, "volume_confirm": False},
            initial_capital=1_000_000,
        )
        resp = svc.run_backtest(req)
        self.assertEqual(resp.execution_mode, "T+0")
        self.assertEqual(resp.kline_type, "K_1M")

    def test_run_backtest_explicit_execution(self):
        """显式指定 execution 覆盖默认"""
        df = _build_daily_kline(100)
        from applications.backtest.services import BacktestApplicationService, BacktestRequest
        svc = BacktestApplicationService()
        req = BacktestRequest(
            df=df, code="SZ.000725", kline_type="K_DAY",
            strategy_name="ma_cross",
            params={"fast": 5, "slow": 20, "volume_confirm": False},
            execution="T+0",
        )
        resp = svc.run_backtest(req)
        self.assertEqual(resp.execution_mode, "T+0")


class TestMultiStrategy(unittest.TestCase):
    """[5/7] 多策略对比（v2.8 DDD：run_multi_strategy 已从 domain 移到 application）"""

    def test_run_multi_strategy(self):
        """多策略对比可运行"""
        df = _build_daily_kline(100)
        # v2.8: run_multi_strategy 编排层下移到 application，测试改用 BacktestApplicationService
        from applications.backtest.services import BacktestApplicationService
        from domains.backtest.services import BacktestEngine
        engine = BacktestEngine()
        app = BacktestApplicationService(engine=engine)
        specs = [
            {"name": "ma_cross", "params": {"fast": 5, "slow": 20, "volume_confirm": False}},
            {"name": "ma_cross", "params": {"fast": 10, "slow": 30, "volume_confirm": False}},
        ]
        result = app.run_multi_strategy(df, specs, code="SZ.000725", kline_type="K_DAY")
        self.assertEqual(result["code"], "SZ.000725")
        self.assertEqual(len(result["results"]), 2)
        self.assertEqual(len(result["errors"]), 0)
        self.assertIn("comparison", result)
        # best_strategy 应为其中一个
        self.assertIn(result["best_strategy"], ["ma_cross"])

    def test_multi_strategy_with_1min(self):
        """1min 多策略对比"""
        df = _build_1min_kline(500)
        # v2.8: 用 BacktestApplicationService
        from applications.backtest.services import BacktestApplicationService
        from domains.backtest.services import BacktestEngine
        engine = BacktestEngine()
        app = BacktestApplicationService(engine=engine)
        specs = [
            {"name": "ma_cross", "params": {"fast": 5, "slow": 20, "volume_confirm": False}},
        ]
        result = app.run_multi_strategy(df, specs, code="SZ.000725", kline_type="K_1M")
        self.assertEqual(len(result["results"]), 1)
        self.assertEqual(result["results"][0]["execution_mode"], "T+0")

    def test_multi_strategy_invalid_name(self):
        """无效策略名进入 errors"""
        df = _build_daily_kline(100)
        # v2.8: 用 BacktestApplicationService
        from applications.backtest.services import BacktestApplicationService
        from domains.backtest.services import BacktestEngine
        engine = BacktestEngine()
        app = BacktestApplicationService(engine=engine)
        specs = [{"name": "nonexistent_strategy", "params": {}}]
        result = app.run_multi_strategy(df, specs, code="SZ.000725")
        self.assertEqual(len(result["results"]), 0)
        self.assertEqual(len(result["errors"]), 1)
        self.assertIn("error", result["errors"][0])


class TestAnnualFactor(unittest.TestCase):
    """[6/7] 年化因子"""

    def test_annual_factor_mapping(self):
        """各周期年化因子正确"""
        from domains.backtest.services import BacktestEngine
        self.assertEqual(BacktestEngine._annual_factor("K_DAY"), 252)
        self.assertEqual(BacktestEngine._annual_factor("K_WEEK"), 52)
        self.assertEqual(BacktestEngine._annual_factor("K_MON"), 12)
        self.assertEqual(BacktestEngine._annual_factor("K_1M"), 240 * 252)
        self.assertEqual(BacktestEngine._annual_factor("K_5M"), 48 * 252)
        self.assertEqual(BacktestEngine._annual_factor("K_60M"), 4 * 252)
        # 未知周期默认 252
        self.assertEqual(BacktestEngine._annual_factor("UNKNOWN"), 252)


class TestEquityCurve(unittest.TestCase):
    """[7/7] 权益曲线完整性"""

    def test_equity_curve_length(self):
        """权益曲线长度 = K 线长度"""
        df = _build_daily_kline(100)
        from domains.backtest.services import BacktestEngine
        engine = BacktestEngine()
        bt = engine.run(df=df, signal_fn=_ma_cross_signal, code="SZ.000725", kline_type="K_DAY")
        self.assertIsNotNone(bt.equity_curve)
        self.assertEqual(len(bt.equity_curve.equity), 100)
        self.assertEqual(len(bt.equity_curve.time_key), 100)
        self.assertEqual(len(bt.equity_curve.drawdown), 100)

    def test_drawdown_non_positive(self):
        """回撤值 <= 0"""
        df = _build_daily_kline(100)
        from domains.backtest.services import BacktestEngine
        engine = BacktestEngine()
        bt = engine.run(df=df, signal_fn=_ma_cross_signal, code="SZ.000725", kline_type="K_DAY")
        for dd in bt.equity_curve.drawdown:
            self.assertLessEqual(dd, 0.0)

    def test_initial_equity(self):
        """首日权益 = 初始资金"""
        df = _build_daily_kline(100)
        from domains.backtest.services import BacktestEngine
        engine = BacktestEngine(initial_capital=2_000_000)
        bt = engine.run(df=df, signal_fn=_ma_cross_signal, code="SZ.000725", kline_type="K_DAY")
        self.assertAlmostEqual(bt.equity_curve.equity[0], 2_000_000, places=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
