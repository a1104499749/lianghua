"""声明式因子定义测试（3a.7）。

覆盖：
- FactorDefinition / SubexprDefinition 数据类
- @factor_definition / @subexpr_definition 装饰器
- DeclarativeFactorRegistry 注册与查找
- FactorEvaluator CSE（公共子表达式消除）命中与复用
- 声明式因子与领域层 FactorCalculator 数值一致性
"""
from __future__ import annotations

import sys
import os

import numpy as np
import pandas as pd
import pytest

# 确保 backend/ 在 sys.path
_BACKEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..")
)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from data_infrastructure.dag.providers.factor_definition import (  # noqa: E402
    DeclarativeFactorRegistry,
    FactorDefinition,
    FactorEvaluator,
    SubexprDefinition,
    factor_definition,
    subexpr_definition,
)
from data_infrastructure.dag.providers import declarative_factors  # noqa: E402


# ────────── 测试夹具 ──────────


@pytest.fixture
def sample_df() -> pd.DataFrame:
    """生成 100 根 K 线的测试数据。"""
    np.random.seed(42)
    n = 100
    close = 10.0 + np.cumsum(np.random.normal(0, 0.2, n))
    return pd.DataFrame({
        "time_key": pd.date_range("2026-01-01", periods=n, freq="D").strftime(
            "%Y-%m-%d"
        ),
        "open": close - np.random.uniform(0, 0.1, n),
        "high": close + np.random.uniform(0.1, 0.3, n),
        "low": close - np.random.uniform(0.1, 0.3, n),
        "close": close,
        "volume": np.random.randint(1000, 5000, n).astype(float),
    })


@pytest.fixture
def registry() -> DeclarativeFactorRegistry:
    """注册声明式示例因子的注册表。"""
    reg = DeclarativeFactorRegistry()
    reg.register_from_module(declarative_factors)
    return reg


# ────────── 数据类测试 ──────────


class TestFactorDefinition:
    """FactorDefinition / SubexprDefinition 数据类测试。"""

    def test_factor_definition_basic(self) -> None:
        """因子定义基本属性。"""
        defn = FactorDefinition(
            name="test_factor",
            category="测试",
            inputs=["close"],
            params={"period": 14},
        )
        assert defn.name == "test_factor"
        assert defn.inputs == ["close"]
        assert defn.params == {"period": 14}
        assert defn.subexpr_keys == []
        assert defn.window_size is None

    def test_factor_definition_empty_name_raises(self) -> None:
        """因子名为空抛异常。"""
        with pytest.raises(ValueError, match="name 不能为空"):
            FactorDefinition(name="", category="x", inputs=["close"])

    def test_factor_definition_empty_inputs_raises(self) -> None:
        """inputs 为空抛异常。"""
        with pytest.raises(ValueError, match="inputs 不能为空"):
            FactorDefinition(name="x", category="y", inputs=[])

    def test_subexpr_definition_basic(self) -> None:
        """子表达式定义基本属性。"""
        defn = SubexprDefinition(
            key="sma_20",
            inputs=["close"],
            compute_fn=lambda df: df["close"].rolling(20).mean(),
        )
        assert defn.key == "sma_20"
        assert defn.inputs == ["close"]

    def test_subexpr_definition_empty_key_raises(self) -> None:
        """子表达式 key 为空抛异常。"""
        with pytest.raises(ValueError, match="key 不能为空"):
            SubexprDefinition(
                key="", inputs=["close"], compute_fn=lambda df: df["close"]
            )

    def test_evaluate_without_compute_fn_raises(self) -> None:
        """未绑定 compute_fn 求值抛异常。"""
        defn = FactorDefinition(name="x", category="y", inputs=["close"])
        with pytest.raises(ValueError, match="未绑定 compute_fn"):
            defn.evaluate(pd.DataFrame({"close": [1, 2, 3]}))


# ────────── 装饰器测试 ──────────


class TestDecorators:
    """@factor_definition / @subexpr_definition 装饰器测试。"""

    def test_factor_definition_decorator_attaches(self) -> None:
        """装饰器把定义附加到函数属性。"""
        from data_infrastructure.dag.providers.factor_definition import (
            FactorDefinition,
        )

        @factor_definition(
            name="test_dec_factor",
            category="测试",
            inputs=["close"],
            window_size=10,
        )
        def my_factor(df: pd.DataFrame, subexprs: dict) -> pd.Series:
            return df["close"].rolling(10).mean()

        # 装饰器返回原函数，附加 _factor_definition 属性
        assert my_factor.__name__ == "my_factor"
        assert hasattr(my_factor, "_factor_definition")
        defn: FactorDefinition = my_factor._factor_definition  # type: ignore[attr-defined]
        assert defn.name == "test_dec_factor"
        assert defn.window_size == 10

    def test_subexpr_definition_decorator_attaches(self) -> None:
        """子表达式装饰器把定义附加到函数属性。"""
        from data_infrastructure.dag.providers.factor_definition import (
            SubexprDefinition,
        )

        @subexpr_definition(key="test_sub", inputs=["close"])
        def my_sub(df: pd.DataFrame) -> pd.Series:
            return df["close"]

        assert hasattr(my_sub, "_subexpr_definition")
        defn: SubexprDefinition = my_sub._subexpr_definition  # type: ignore[attr-defined]
        assert defn.key == "test_sub"

    def test_register_from_module_collects(self) -> None:
        """register_from_module 扫描模块收集装饰器定义。"""
        import types

        from data_infrastructure.dag.providers.factor_definition import (
            DeclarativeFactorRegistry,
        )

        # 构造一个临时模块
        mod = types.ModuleType("test_mod")

        @factor_definition(name="mod_factor", category="x", inputs=["close"])
        def f(df: pd.DataFrame, s: dict) -> pd.Series:
            return df["close"]

        @subexpr_definition(key="mod_sub", inputs=["close"])
        def g(df: pd.DataFrame) -> pd.Series:
            return df["close"]

        mod.f = f
        mod.g = g

        reg = DeclarativeFactorRegistry()
        count = reg.register_from_module(mod)
        assert count == 1
        assert reg.has_factor("mod_factor")
        assert reg.get_subexpr("mod_sub") is not None


# ────────── 注册表测试 ──────────


class TestDeclarativeFactorRegistry:
    """DeclarativeFactorRegistry 注册表测试。"""

    def test_register_and_lookup(self, registry: DeclarativeFactorRegistry) -> None:
        """注册与查找。"""
        assert registry.has_factor("decl_ma_cross_5_20")
        assert not registry.has_factor("nonexistent")

        defn = registry.get_factor("decl_ma_cross_5_20")
        assert defn is not None
        assert defn.name == "decl_ma_cross_5_20"
        assert "sma_5" in defn.subexpr_keys
        assert "sma_20" in defn.subexpr_keys

    def test_list_factors(self, registry: DeclarativeFactorRegistry) -> None:
        """列出所有因子名。"""
        factors = registry.list_factors()
        assert "decl_ma_cross_5_20" in factors
        assert "decl_trend_strength" in factors
        assert "decl_macd_signal" in factors
        assert registry.factor_count() >= 5

    def test_list_subexprs(self, registry: DeclarativeFactorRegistry) -> None:
        """列出所有子表达式。"""
        subexprs = registry.list_subexprs()
        assert "sma_5" in subexprs
        assert "sma_20" in subexprs
        assert "ema_12" in subexprs
        assert "ema_26" in subexprs

    def test_duplicate_factor_raises(self) -> None:
        """重复注册因子抛异常。"""
        reg = DeclarativeFactorRegistry()
        defn = FactorDefinition(
            name="dup",
            category="x",
            inputs=["close"],
            compute_fn=lambda df, s: df["close"],
        )
        reg.register_factor(defn)
        with pytest.raises(ValueError, match="已注册"):
            reg.register_factor(defn)

    def test_cse_stats(self, registry: DeclarativeFactorRegistry) -> None:
        """CSE 统计：sma_20 被 3 个因子引用。"""
        stats = registry.get_cse_stats()
        assert stats["sma_20"] == 3  # ma_cross_5_20, trend_strength, price_ma_ratio
        assert stats["sma_5"] == 2   # ma_cross_5_20, ma_cross_5_60
        assert stats["ema_12"] == 1  # macd_signal
        assert stats["ema_26"] == 1  # macd_signal

    def test_get_factors_using_subexpr(
        self, registry: DeclarativeFactorRegistry
    ) -> None:
        """查询依赖指定子表达式的因子。"""
        factors = registry.get_factors_using_subexpr("sma_20")
        assert "decl_ma_cross_5_20" in factors
        assert "decl_trend_strength" in factors
        assert "decl_price_ma_ratio" in factors


# ────────── 求值器与 CSE 测试 ──────────


class TestFactorEvaluator:
    """FactorEvaluator 求值器与 CSE 测试。"""

    def test_evaluate_single_factor(
        self,
        registry: DeclarativeFactorRegistry,
        sample_df: pd.DataFrame,
    ) -> None:
        """单因子求值正确。"""
        evaluator = FactorEvaluator(registry)
        series = evaluator.evaluate("decl_ma_cross_5_20", sample_df)

        # 与直接计算对比
        sma5 = sample_df["close"].rolling(5).mean()
        sma20 = sample_df["close"].rolling(20).mean()
        expected = (sma5 - sma20) / sample_df["close"]

        pd.testing.assert_series_equal(
            series, expected, check_names=False
        )

    def test_evaluate_unregistered_raises(
        self,
        registry: DeclarativeFactorRegistry,
        sample_df: pd.DataFrame,
    ) -> None:
        """求值未注册因子抛异常。"""
        evaluator = FactorEvaluator(registry)
        with pytest.raises(KeyError, match="未注册"):
            evaluator.evaluate("nonexistent", sample_df)

    def test_cse_reuses_subexpr(
        self,
        registry: DeclarativeFactorRegistry,
        sample_df: pd.DataFrame,
    ) -> None:
        """CSE 生效：批量求值时 sma_20 只计算一次。"""
        evaluator = FactorEvaluator(registry)
        # 三个因子都依赖 sma_20
        evaluator.evaluate_batch(
            ["decl_ma_cross_5_20", "decl_trend_strength", "decl_price_ma_ratio"],
            sample_df,
        )
        stats = evaluator.get_cse_stats()
        # sma_20 被请求 3 次，命中 2 次（首次 miss + 2 次 hit）
        assert stats["misses"] >= 1
        assert stats["hits"] >= 2
        # CSE 命中率 > 0
        assert evaluator.get_cse_hit_rate() > 0

    def test_cse_no_reuse_without_shared_subexpr(
        self,
        registry: DeclarativeFactorRegistry,
        sample_df: pd.DataFrame,
    ) -> None:
        """无共享子表达式时 CSE 不命中。"""
        evaluator = FactorEvaluator(registry)
        # macd_signal 依赖 ema_12/ema_26，与其他因子不共享
        evaluator.evaluate_batch(["decl_macd_signal"], sample_df)
        assert evaluator.get_cse_hit_rate() == 0.0

    def test_batch_evaluate_correctness(
        self,
        registry: DeclarativeFactorRegistry,
        sample_df: pd.DataFrame,
    ) -> None:
        """批量求值结果正确。"""
        evaluator = FactorEvaluator(registry)
        result = evaluator.evaluate_batch(
            ["decl_ma_cross_5_20", "decl_trend_strength"], sample_df
        )
        assert len(result.columns) == 2
        assert "decl_ma_cross_5_20" in result.columns
        assert "decl_trend_strength" in result.columns
        assert len(result) == len(sample_df)

    def test_reset_cache_clears_stats(
        self,
        registry: DeclarativeFactorRegistry,
        sample_df: pd.DataFrame,
    ) -> None:
        """重置缓存清空统计。"""
        evaluator = FactorEvaluator(registry)
        evaluator.evaluate_batch(
            ["decl_ma_cross_5_20", "decl_trend_strength"], sample_df
        )
        assert evaluator.get_cse_stats()["hits"] > 0
        evaluator.reset_cache()
        assert evaluator.get_cse_stats() == {"hits": 0, "misses": 0}


# ────────── 与领域层一致性测试 ──────────


class TestDomainConsistency:
    """声明式因子与领域层 FactorCalculator 数值一致性测试。"""

    def test_ma_cross_consistent_with_domain(
        self,
        registry: DeclarativeFactorRegistry,
        sample_df: pd.DataFrame,
    ) -> None:
        """声明式 ma_cross_5_20 与领域层 ma_cross_5_20 数值一致。"""
        from domains.factor.services import ma_cross_5_20

        evaluator = FactorEvaluator(registry)
        decl_series = evaluator.evaluate("decl_ma_cross_5_20", sample_df)
        domain_series = ma_cross_5_20(sample_df)

        pd.testing.assert_series_equal(
            decl_series, domain_series, check_names=False
        )

    def test_trend_strength_consistent_with_domain(
        self,
        registry: DeclarativeFactorRegistry,
        sample_df: pd.DataFrame,
    ) -> None:
        """声明式 trend_strength 与领域层 trend_strength 数值一致。"""
        from domains.factor.services import trend_strength

        evaluator = FactorEvaluator(registry)
        decl_series = evaluator.evaluate("decl_trend_strength", sample_df)
        domain_series = trend_strength(sample_df)

        pd.testing.assert_series_equal(
            decl_series, domain_series, check_names=False
        )
