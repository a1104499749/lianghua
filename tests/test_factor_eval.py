"""
F-002 因子评价体系测试

测试 core/factor_eval.py 模块的：
1. IC 评价（Rank/Pearson）
2. IC 衰减曲线
3. 分层回测
4. 滚动 IC
5. 便捷函数
"""
import pytest
import numpy as np
import pandas as pd
from core.factor_eval import (
    FactorEvaluator,
    FactorICResult,
    FactorDecayResult,
    LayerBacktestResult,
    compute_factor_ic,
    compute_factor_decay,
    compute_layer_backtest,
    DEFAULT_DECAY_LAGS,
    DEFAULT_ROLLING_WINDOW,
    DEFAULT_LAYER_N_GROUPS,
)


# ============================================================
# 工具：构造模拟数据
# ============================================================

def make_synthetic_kline(n: int = 200, seed: int = 42, trend_factor: float = 0.6) -> pd.DataFrame:
    """构造模拟 K线 + 同步因子

    Args:
        n: 数据条数
        seed: 随机种子
        trend_factor: 因子与未来收益的相关强度（0~1）

    Returns:
        含 time_key, close, volume, factor 列的 DataFrame
    """
    np.random.seed(seed)
    # 基础价格：随机游走
    rets = np.random.normal(0.0005, 0.02, n)
    close = 100 * (1 + pd.Series(rets)).cumprod()
    # 因子：与未来收益正相关（trend_factor 越大相关性越强）
    future_rets = pd.Series(rets).shift(-5).fillna(0)
    factor = trend_factor * future_rets + (1 - trend_factor) * np.random.normal(0, 0.01, n)

    df = pd.DataFrame({
        "time_key": pd.date_range("2024-01-01", periods=n, freq="D").astype(str),
        "open": close * (1 + np.random.normal(0, 0.005, n)),
        "high": close * (1 + np.abs(np.random.normal(0, 0.01, n))),
        "low": close * (1 - np.abs(np.random.normal(0, 0.01, n))),
        "close": close,
        "volume": np.random.randint(1000000, 10000000, n),
        "factor": factor,
    })
    return df


# ============================================================
# 1. IC 评价
# ============================================================

class TestEvaluateIC:
    """IC 评价测试"""

    def test_basic_ic_calculation(self):
        """基础 IC 计算：因子与未来收益正相关应得正 IC"""
        df = make_synthetic_kline(n=200, trend_factor=0.8)
        factor = df["factor"]
        evaluator = FactorEvaluator(df, factor, forward_days=5, code="TEST", factor_name="test")
        result = evaluator.evaluate_ic()

        assert isinstance(result, FactorICResult)
        assert result.code == "TEST"
        assert result.factor == "test"
        assert result.forward_days == 5
        assert result.n_samples > 100
        # trend_factor=0.8 强正相关，rank_ic 应 > 0.1
        assert result.rank_ic > 0.1, f"预期正相关 IC，实际 {result.rank_ic}"
        # Pearson IC 也应正
        assert result.pearson_ic > 0.1
        # 质量评级
        assert result.quality in ("EXCELLENT", "GOOD", "ACCEPTABLE")

    def test_ic_with_random_factor(self):
        """随机因子 IC 应接近 0"""
        df = make_synthetic_kline(n=200, seed=1)
        # 噪声因子（与未来收益无关）
        random_factor = pd.Series(np.random.RandomState(99).normal(0, 1, len(df)))
        evaluator = FactorEvaluator(df, random_factor, forward_days=5)
        result = evaluator.evaluate_ic()

        # 随机因子的 |IC| 应 < 0.1
        assert abs(result.rank_ic) < 0.15, f"随机因子 IC 应接近 0，实际 {result.rank_ic}"

    def test_ic_with_negative_correlation(self):
        """负相关因子 IC 应为负"""
        df = make_synthetic_kline(n=200, seed=2, trend_factor=0.8)
        # 取因子相反数
        neg_factor = -df["factor"]
        evaluator = FactorEvaluator(df, neg_factor, forward_days=5)
        result = evaluator.evaluate_ic()

        assert result.rank_ic < -0.1, f"负相关 IC 应为负，实际 {result.rank_ic}"

    def test_ic_with_insufficient_samples(self):
        """样本不足应返回 INSUFFICIENT 质量"""
        df = make_synthetic_kline(n=2)
        factor = df["factor"]
        evaluator = FactorEvaluator(df, factor, forward_days=5)
        result = evaluator.evaluate_ic()

        assert result.quality == "INSUFFICIENT"
        assert result.n_samples < 3

    def test_ic_quality_grading(self):
        """IC 质量评级测试"""
        # 优秀
        assert FactorEvaluator._grade_ic(0.06) == "EXCELLENT"
        assert FactorEvaluator._grade_ic(0.05) == "EXCELLENT"
        # 良好
        assert FactorEvaluator._grade_ic(0.04) == "GOOD"
        assert FactorEvaluator._grade_ic(0.03) == "GOOD"
        # 可接受
        assert FactorEvaluator._grade_ic(0.025) == "ACCEPTABLE"
        assert FactorEvaluator._grade_ic(0.02) == "ACCEPTABLE"
        # 弱
        assert FactorEvaluator._grade_ic(0.01) == "WEAK"
        assert FactorEvaluator._grade_ic(0.0) == "WEAK"

    def test_t_stat_and_p_value(self):
        """t 统计量和 p 值应合理"""
        df = make_synthetic_kline(n=200, trend_factor=0.8)
        factor = df["factor"]
        evaluator = FactorEvaluator(df, factor, forward_days=5)
        result = evaluator.evaluate_ic()

        # t 统计量绝对值应 > 2（表示显著）
        assert abs(result.t_stat) > 2.0
        # p 值应 < 0.05
        assert result.p_value < 0.05

    def test_to_dict_serialization(self):
        """to_dict 应能正确序列化"""
        df = make_synthetic_kline(n=100)
        evaluator = FactorEvaluator(df, df["factor"], forward_days=5)
        result = evaluator.evaluate_ic()

        d = result.to_dict()
        assert "rank_ic" in d
        assert "pearson_ic" in d
        assert "quality" in d
        assert "n_samples" in d


# ============================================================
# 2. 滚动 IC
# ============================================================

class TestRollingIC:
    """滚动 IC 测试"""

    def test_rolling_ic_with_stable_factor(self):
        """稳定因子滚动 IC 应有较高 IR"""
        df = make_synthetic_kline(n=200, trend_factor=0.8)
        evaluator = FactorEvaluator(df, df["factor"], forward_days=5)
        result = evaluator.evaluate_rolling_ic(window=60, step=20)

        assert result["window"] == 60
        assert len(result["ic_series"]) > 0
        # 稳定正相关因子，IR 应 > 0
        assert result["ic_mean"] > 0
        assert result["ic_positive_ratio"] > 0.5

    def test_rolling_ic_ir_quality(self):
        """IR 质量评级测试"""
        assert FactorEvaluator._grade_ir(1.5) == "STRONG"
        assert FactorEvaluator._grade_ir(1.0) == "STRONG"
        assert FactorEvaluator._grade_ir(0.7) == "GOOD"
        assert FactorEvaluator._grade_ir(0.5) == "GOOD"
        assert FactorEvaluator._grade_ir(0.3) == "ACCEPTABLE"
        assert FactorEvaluator._grade_ir(0.1) == "WEAK"

    def test_rolling_ic_insufficient(self):
        """样本不足应返回 INSUFFICIENT"""
        df = make_synthetic_kline(n=30)  # 不足以 window=60
        evaluator = FactorEvaluator(df, df["factor"], forward_days=5)
        result = evaluator.evaluate_rolling_ic(window=60)

        assert result["quality"] == "INSUFFICIENT"
        assert len(result["ic_series"]) == 0


# ============================================================
# 3. IC 衰减曲线
# ============================================================

class TestDecay:
    """IC 衰减曲线测试"""

    def test_decay_basic(self):
        """基础 IC 衰减：默认 lags 序列应完整"""
        df = make_synthetic_kline(n=300, trend_factor=0.6)
        evaluator = FactorEvaluator(df, df["factor"], forward_days=5)
        result = evaluator.evaluate_decay()

        assert isinstance(result, FactorDecayResult)
        assert len(result.decay_data) == len(DEFAULT_DECAY_LAGS)
        for lag in DEFAULT_DECAY_LAGS:
            assert lag in result.decay_data
            assert "rank_ic" in result.decay_data[lag]
            assert "pearson_ic" in result.decay_data[lag]

    def test_decay_best_lag_selected(self):
        """最佳 lag 应是 IC 绝对值最大的"""
        df = make_synthetic_kline(n=300, trend_factor=0.7)
        evaluator = FactorEvaluator(df, df["factor"], forward_days=5)
        result = evaluator.evaluate_decay()

        # best_lag 应在 lags 中
        assert result.best_lag in DEFAULT_DECAY_LAGS
        # 最佳 lag 的 |IC| 应 >= 其他 lag
        best_ic = abs(result.decay_data[result.best_lag]["rank_ic"])
        for lag, data in result.decay_data.items():
            assert best_ic >= abs(data["rank_ic"]) - 1e-9

    def test_decay_with_custom_lags(self):
        """自定义 lags 序列"""
        df = make_synthetic_kline(n=200, trend_factor=0.6)
        evaluator = FactorEvaluator(df, df["factor"], forward_days=5)
        custom_lags = [1, 3, 7, 14]
        result = evaluator.evaluate_decay(lags=custom_lags)

        assert len(result.decay_data) == len(custom_lags)
        for lag in custom_lags:
            assert lag in result.decay_data

    def test_decay_to_dict(self):
        """decay to_dict 序列化"""
        df = make_synthetic_kline(n=200)
        evaluator = FactorEvaluator(df, df["factor"], forward_days=5)
        result = evaluator.evaluate_decay()
        d = result.to_dict()

        assert "decay_data" in d
        assert "half_life" in d
        assert "best_lag" in d
        # decay_data key 转为 str
        for k in d["decay_data"].keys():
            assert isinstance(k, str)


# ============================================================
# 4. 分层回测
# ============================================================

class TestLayerBacktest:
    """分层回测测试"""

    def test_layer_backtest_basic(self):
        """基础分层回测：多空收益差应非零"""
        df = make_synthetic_kline(n=200, trend_factor=0.8)
        evaluator = FactorEvaluator(df, df["factor"], forward_days=5)
        result = evaluator.evaluate_layer_backtest(n_groups=5)

        assert isinstance(result, LayerBacktestResult)
        assert result.n_groups == 5
        assert len(result.group_returns) == 5
        # G1 < G2 < ... < G5 因子大小排序
        returns_list = [result.group_returns[f"G{i+1}"] for i in range(5)]
        # 多头-空头收益差非零
        assert result.long_short_spread != 0.0

    def test_layer_backtest_monotonicity(self):
        """单调性测试：强相关因子应单调"""
        df = make_synthetic_kline(n=500, trend_factor=1.0, seed=5)
        evaluator = FactorEvaluator(df, df["factor"], forward_days=5)
        result = evaluator.evaluate_layer_backtest(n_groups=5)

        # 强相关时（trend=1.0）应单调
        assert result.monotonic, f"强相关因子应单调，实际 group_returns={result.group_returns}"

    def test_layer_backtest_with_insufficient(self):
        """样本不足应返回空分组"""
        df = make_synthetic_kline(n=10)
        evaluator = FactorEvaluator(df, df["factor"], forward_days=5)
        result = evaluator.evaluate_layer_backtest(n_groups=5)

        assert len(result.group_returns) == 0
        assert result.long_short_spread == 0.0
        assert not result.monotonic

    def test_layer_backtest_three_groups(self):
        """三分位回测"""
        df = make_synthetic_kline(n=200, trend_factor=0.7)
        evaluator = FactorEvaluator(df, df["factor"], forward_days=5)
        result = evaluator.evaluate_layer_backtest(n_groups=3)

        assert result.n_groups == 3
        assert len(result.group_returns) == 3

    def test_layer_backtest_to_dict(self):
        """to_dict 序列化"""
        df = make_synthetic_kline(n=200)
        evaluator = FactorEvaluator(df, df["factor"], forward_days=5)
        result = evaluator.evaluate_layer_backtest(n_groups=5)
        d = result.to_dict()

        assert "group_returns" in d
        assert "long_short_spread" in d
        assert "monotonic" in d


# ============================================================
# 5. 便捷函数
# ============================================================

class TestConvenienceFunctions:
    """便捷函数测试"""

    def test_compute_factor_ic(self):
        """compute_factor_ic 便捷函数"""
        df = make_synthetic_kline(n=150, trend_factor=0.8)
        result = compute_factor_ic(df, df["factor"], forward_days=5, code="C1", factor_name="momentum")

        assert isinstance(result, FactorICResult)
        assert result.code == "C1"
        assert result.factor == "momentum"
        assert result.rank_ic > 0.1

    def test_compute_factor_decay(self):
        """compute_factor_decay 便捷函数"""
        df = make_synthetic_kline(n=200, trend_factor=0.6)
        result = compute_factor_decay(df, df["factor"], code="C2", factor_name="vol")

        assert isinstance(result, FactorDecayResult)
        assert result.code == "C2"
        assert result.factor == "vol"
        assert len(result.decay_data) == len(DEFAULT_DECAY_LAGS)

    def test_compute_layer_backtest(self):
        """compute_layer_backtest 便捷函数"""
        df = make_synthetic_kline(n=200, trend_factor=0.7)
        result = compute_layer_backtest(df, df["factor"], n_groups=5, code="C3", factor_name="rsi")

        assert isinstance(result, LayerBacktestResult)
        assert result.code == "C3"
        assert result.factor == "rsi"
        assert result.n_groups == 5


# ============================================================
# 6. 行业基准
# ============================================================

class TestIndustryBenchmark:
    """行业基准常量测试"""

    def test_thresholds_are_ordered(self):
        """阈值应单调（EXCELLENT > GOOD > ACCEPTABLE）"""
        from core.factor_eval import (
            IC_EXCELLENT_THRESHOLD,
            IC_GOOD_THRESHOLD,
            IC_ACCEPTABLE_THRESHOLD,
            IR_STRONG_THRESHOLD,
            IR_GOOD_THRESHOLD,
            IR_ACCEPTABLE_THRESHOLD,
        )

        assert IC_EXCELLENT_THRESHOLD > IC_GOOD_THRESHOLD > IC_ACCEPTABLE_THRESHOLD
        assert IR_STRONG_THRESHOLD > IR_GOOD_THRESHOLD > IR_ACCEPTABLE_THRESHOLD

    def test_default_params(self):
        """默认参数应符合行业实践"""
        assert DEFAULT_LAYER_N_GROUPS == 5
        assert DEFAULT_ROLLING_WINDOW == 60
        assert 1 in DEFAULT_DECAY_LAGS
        assert 20 in DEFAULT_DECAY_LAGS
