"""
BacktestEngine 跨策略基准对比测试（v2.5 S-004）
- run_multi_strategy_backtest
- compare_multi_strategy
- 错误隔离（单个策略失败不影响其他）
"""
import sys
import os
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from core.backtest_engine import BacktestEngine
from strategies.registry import registry
from conftest import make_kline_df


@pytest.fixture
def engine():
    return BacktestEngine(initial_capital=1_000_000)


@pytest.fixture
def df_200():
    return make_kline_df(n=200, trend="up", start_price=20.0)


@pytest.fixture
def auto_registry():
    """确保策略已注册（不依赖 import 顺序副作用）"""
    if len(registry) == 0:
        registry.auto_discover()
    return registry


class TestRunMultiStrategyBacktest:
    def test_empty_specs_returns_empty(self, engine):
        """空策略列表应返回空 results，best_strategy=None"""
        out = engine.run_multi_strategy_backtest(
            make_kline_df(n=60), strategy_specs=[], code="SH.601138"
        )
        assert out["results"] == []
        assert out["best_strategy"] is None
        assert out["errors"] == []
        assert out["code"] == "SH.601138"
        assert isinstance(out["comparison"], pd.DataFrame)
        assert len(out["comparison"]) == 0

    def test_single_strategy(self, engine, df_200, auto_registry):
        """单个策略的跨策略对比"""
        out = engine.run_multi_strategy_backtest(
            df_200,
            strategy_specs=[{"name": "ma_cross", "params": {"fast_period": 5, "slow_period": 20}}],
            code="SH.601138",
            kline_type="K_DAY",
        )
        assert isinstance(out["results"], list)
        assert len(out["results"]) == 1
        assert out["best_strategy"] == "ma_cross"
        assert out["errors"] == []

    def test_multiple_strategies_returns_comparison(self, engine, df_200, auto_registry):
        """多个策略应产生对比表"""
        specs = [
            {"name": "ma_cross", "params": {"fast_period": 5, "slow_period": 20}},
            {"name": "ma_cross", "params": {"fast_period": 10, "slow_period": 30}},
        ]
        out = engine.run_multi_strategy_backtest(
            df_200, strategy_specs=specs, code="SH.601138"
        )
        assert len(out["results"]) == 2
        # 横向对比表
        assert isinstance(out["comparison"], pd.DataFrame)
        assert len(out["comparison"]) == 2
        # 最佳策略应有名字
        assert out["best_strategy"] is not None

    def test_unknown_strategy_recorded_in_errors(self, engine, df_200, auto_registry):
        """未知策略名应记录到 errors 但不影响其他策略"""
        specs = [
            {"name": "ma_cross", "params": {"fast_period": 5, "slow_period": 20}},
            {"name": "nonexistent_strategy_xyz", "params": {}},
        ]
        out = engine.run_multi_strategy_backtest(
            df_200, strategy_specs=specs, code="SH.601138"
        )
        # 已知策略应执行成功
        assert len(out["results"]) == 1
        assert out["results"][0]["strategy"] == "ma_cross"
        # 未知策略应记录到 errors
        assert len(out["errors"]) == 1
        assert out["errors"][0]["name"] == "nonexistent_strategy_xyz"
        assert "创建策略失败" in out["errors"][0]["error"]

    def test_empty_name_recorded_in_errors(self, engine, df_200):
        """空策略名应记录错误"""
        specs = [
            {"name": "", "params": {}},
            {"name": "ma_cross", "params": {"fast_period": 5, "slow_period": 20}},
        ]
        out = engine.run_multi_strategy_backtest(df_200, strategy_specs=specs)
        assert len(out["results"]) == 1
        assert len(out["errors"]) == 1
        assert out["errors"][0]["name"] == "<empty>"

    def test_results_contain_params(self, engine, df_200, auto_registry):
        """结果应包含调用时传入的 params 字段"""
        params = {"fast_period": 7, "slow_period": 25}
        out = engine.run_multi_strategy_backtest(
            df_200,
            strategy_specs=[{"name": "ma_cross", "params": params}],
        )
        assert out["results"][0]["params"] == params

    def test_results_carry_code_and_kline_type(self, engine, df_200, auto_registry):
        """结果应带上 code / kline_type 标签"""
        out = engine.run_multi_strategy_backtest(
            df_200,
            strategy_specs=[{"name": "ma_cross", "params": {"fast_period": 5, "slow_period": 20}}],
            code="SZ.000001",
            kline_type="K_60M",
        )
        r = out["results"][0]
        assert r["code"] == "SZ.000001"
        assert r["kline_type"] == "K_60M"


class TestCompareMultiStrategy:
    def test_empty_returns_empty_df(self, engine):
        """空结果应返回空 DataFrame"""
        df = engine.compare_multi_strategy([])
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 0
        assert "strategy" in df.columns or df.index.name == "strategy"

    def test_results_ranked_by_sharpe(self, engine):
        """结果应按 sharpe 降序排序"""
        results = [
            {"strategy": "low_sharpe", "sharpe_ratio": 0.5, "total_return": 0.2,
             "win_rate": 0.5, "max_drawdown": 0.1, "total_trades": 10},
            {"strategy": "high_sharpe", "sharpe_ratio": 2.0, "total_return": 0.5,
             "win_rate": 0.6, "max_drawdown": 0.15, "total_trades": 15},
        ]
        df = engine.compare_multi_strategy(results)
        assert list(df.index) == ["high_sharpe", "low_sharpe"]
        assert "sharpe" in df.columns
        assert "total_return" in df.columns
        assert "win_rate" in df.columns
        assert "max_drawdown" in df.columns
        assert "n_trades" in df.columns

    def test_metrics_dict_preferred(self, engine):
        """当 results 含 metrics 嵌套字典时，应优先读取 metrics 内的指标"""
        results = [
            {
                "strategy": "with_metrics",
                "metrics": {
                    "sharpe_ratio": 1.5,
                    "sortino_ratio": 2.0,
                    "calmar_ratio": 1.2,
                },
                "total_return": 0.3,
                "win_rate": 0.55,
                "max_drawdown": 0.1,
                "total_trades": 20,
            },
        ]
        df = engine.compare_multi_strategy(results)
        assert df.loc["with_metrics", "sharpe"] == 1.5
        assert df.loc["with_metrics", "sortino"] == 2.0
        assert df.loc["with_metrics", "calmar"] == 1.2

    def test_handles_missing_metrics(self, engine):
        """缺少 metrics 字段时回退到顶层字段"""
        results = [
            {"name": "no_metrics", "sharpe_ratio": 0.8, "total_return": 0.1,
             "win_rate": 0.5, "max_drawdown": 0.05, "total_trades": 5},
        ]
        df = engine.compare_multi_strategy(results)
        # 缺失 name 时使用 "?"
        assert len(df) == 1
        assert df.iloc[0]["sharpe"] == 0.8

    def test_handles_no_strategy_field(self, engine):
        """当结果完全没有 name/strategy 字段时使用 ? 占位"""
        results = [
            {"sharpe_ratio": 1.0, "total_return": 0.1, "win_rate": 0.5,
             "max_drawdown": 0.05, "total_trades": 3},
        ]
        df = engine.compare_multi_strategy(results)
        assert len(df) == 1
        # 索引应为 "?"
        assert "?" in df.index or df.index[0] == "?"
