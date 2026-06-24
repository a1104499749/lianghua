"""流批一体计算引擎测试（3a.8）。

覆盖：
- SlidingWindow 滑动窗口状态
- StreamBatchEngine 批量计算
- StreamBatchEngine 流式计算
- 流批同源一致性验证（核心验收）
- 预热机制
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

from data_infrastructure.dag.providers import declarative_factors  # noqa: E402
from data_infrastructure.dag.providers.factor_definition import (  # noqa: E402
    DeclarativeFactorRegistry,
)
from data_infrastructure.pipelines.stream_batch import (  # noqa: E402
    SlidingWindow,
    StreamBatchEngine,
    StreamState,
)


# ────────── 测试夹具 ──────────


@pytest.fixture
def sample_df() -> pd.DataFrame:
    """生成 400 根 K 线的测试数据（足够覆盖 EMA 流批一致性窗口）。"""
    np.random.seed(42)
    n = 400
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


@pytest.fixture
def engine(registry: DeclarativeFactorRegistry) -> StreamBatchEngine:
    """流批一体引擎。"""
    return StreamBatchEngine(registry)


# ────────── 滑动窗口测试 ──────────


class TestSlidingWindow:
    """SlidingWindow 滑动窗口测试。"""

    def test_append_and_export(self) -> None:
        """追加与导出。"""
        window = SlidingWindow(max_size=3)
        window.append({"close": 10.0})
        window.append({"close": 11.0})
        window.append({"close": 12.0})
        assert len(window) == 3
        assert window.is_full()

        df = window.to_dataframe()
        assert len(df) == 3
        assert list(df["close"]) == [10.0, 11.0, 12.0]

    def test_overflow_evicts_oldest(self) -> None:
        """溢出淘汰最旧。"""
        window = SlidingWindow(max_size=2)
        window.append({"close": 10.0})
        window.append({"close": 11.0})
        window.append({"close": 12.0})
        assert len(window) == 2
        df = window.to_dataframe()
        assert list(df["close"]) == [11.0, 12.0]

    def test_column_mismatch_raises(self) -> None:
        """列名不一致抛异常。"""
        window = SlidingWindow(max_size=3)
        window.append({"close": 10.0, "open": 9.0})
        with pytest.raises(ValueError, match="列名不一致"):
            window.append({"close": 11.0})

    def test_empty_window_export(self) -> None:
        """空窗口导出空 DataFrame。"""
        window = SlidingWindow(max_size=3)
        df = window.to_dataframe()
        assert df.empty

    def test_reset(self) -> None:
        """重置窗口。"""
        window = SlidingWindow(max_size=3)
        window.append({"close": 10.0})
        window.reset()
        assert len(window) == 0


# ────────── 批量计算测试 ──────────


class TestBatchCompute:
    """StreamBatchEngine 批量计算测试。"""

    def test_compute_batch(
        self,
        engine: StreamBatchEngine,
        sample_df: pd.DataFrame,
    ) -> None:
        """批量计算返回完整 Series。"""
        series = engine.compute_batch("decl_ma_cross_5_20", sample_df)
        assert len(series) == len(sample_df)
        # 前 19 个为 NaN（20 日窗口）
        assert series.iloc[:19].isna().all()
        # 第 20 个开始有值
        assert not pd.isna(series.iloc[19])

    def test_compute_batch_multi(
        self,
        engine: StreamBatchEngine,
        sample_df: pd.DataFrame,
    ) -> None:
        """批量计算多因子。"""
        result = engine.compute_batch_multi(
            ["decl_ma_cross_5_20", "decl_trend_strength"], sample_df
        )
        assert len(result.columns) == 2
        assert len(result) == len(sample_df)

    def test_compute_batch_unregistered_raises(
        self,
        engine: StreamBatchEngine,
        sample_df: pd.DataFrame,
    ) -> None:
        """批量计算未注册因子抛异常。"""
        with pytest.raises(KeyError, match="未注册"):
            engine.compute_batch("nonexistent", sample_df)


# ────────── 流式计算测试 ──────────


class TestStreamCompute:
    """StreamBatchEngine 流式计算测试。"""

    def test_init_stream(
        self,
        engine: StreamBatchEngine,
    ) -> None:
        """初始化流式状态。"""
        state = engine.init_stream("decl_ma_cross_5_20")
        assert isinstance(state, StreamState)
        assert len(state.window) == 0
        assert not state.window.is_full()

    def test_init_stream_no_window_size_raises(
        self,
        registry: DeclarativeFactorRegistry,
    ) -> None:
        """未声明 window_size 的因子无法流式计算。"""
        from data_infrastructure.dag.providers.factor_definition import (
            FactorDefinition,
        )

        reg = DeclarativeFactorRegistry()
        defn = FactorDefinition(
            name="no_window",
            category="x",
            inputs=["close"],
            compute_fn=lambda df, s: df["close"],
            window_size=None,
        )
        reg.register_factor(defn)
        eng = StreamBatchEngine(reg)
        with pytest.raises(ValueError, match="未声明 window_size"):
            eng.init_stream("no_window")

    def test_stream_warmup_returns_none(
        self,
        engine: StreamBatchEngine,
        sample_df: pd.DataFrame,
    ) -> None:
        """预热期内流式计算返回 None。"""
        state = engine.init_stream("decl_ma_cross_5_20")
        records = sample_df.to_dict("records")
        # 前 N 根（窗口未填满）返回 None
        none_count = 0
        for bar in records[:30]:
            value, state = engine.compute_stream("decl_ma_cross_5_20", bar, state)
            if value is None:
                none_count += 1
        assert none_count > 0

    def test_stream_after_warmup_returns_value(
        self,
        engine: StreamBatchEngine,
        sample_df: pd.DataFrame,
    ) -> None:
        """预热后流式计算返回因子值。"""
        state = engine.init_stream("decl_ma_cross_5_20")
        records = sample_df.to_dict("records")
        # 填满窗口
        for bar in records[:60]:
            value, state = engine.compute_stream("decl_ma_cross_5_20", bar, state)
        # 第 61 根应返回有效值
        value, state = engine.compute_stream(
            "decl_ma_cross_5_20", records[60], state
        )
        assert value is not None
        assert isinstance(value, float)

    def test_warmup_stream(
        self,
        engine: StreamBatchEngine,
        sample_df: pd.DataFrame,
    ) -> None:
        """预热流式状态。"""
        records = sample_df.to_dict("records")[:50]
        state = engine.warmup_stream("decl_ma_cross_5_20", records)
        assert len(state.window) == min(50, state.window.max_size)
        # 预热后下一个 bar 即可计算
        value, state = engine.compute_stream(
            "decl_ma_cross_5_20", sample_df.to_dict("records")[50], state
        )
        assert value is not None


# ────────── 流批同源一致性测试（核心验收） ──────────


class TestStreamBatchConsistency:
    """流批同源一致性测试（3a.8 核心验收）。"""

    def test_ma_cross_5_20_consistency(
        self,
        engine: StreamBatchEngine,
        sample_df: pd.DataFrame,
    ) -> None:
        """ma_cross_5_20 流批同源一致性（相对误差 ≤ 1e-6）。"""
        report = engine.verify_consistency(
            "decl_ma_cross_5_20", sample_df, tolerance=1e-6
        )
        assert report["batch_stream_match"], (
            f"流批不一致：max_rel_diff={report['max_rel_diff']}"
        )
        assert report["max_rel_diff"] <= 1e-6
        assert report["compared_count"] > 0

    def test_trend_strength_consistency(
        self,
        engine: StreamBatchEngine,
        sample_df: pd.DataFrame,
    ) -> None:
        """trend_strength 流批同源一致性。"""
        report = engine.verify_consistency(
            "decl_trend_strength", sample_df, tolerance=1e-6
        )
        assert report["batch_stream_match"], (
            f"流批不一致：max_rel_diff={report['max_rel_diff']}"
        )

    def test_price_ma_ratio_consistency(
        self,
        engine: StreamBatchEngine,
        sample_df: pd.DataFrame,
    ) -> None:
        """price_ma_ratio 流批同源一致性。"""
        report = engine.verify_consistency(
            "decl_price_ma_ratio", sample_df, tolerance=1e-6
        )
        assert report["batch_stream_match"]

    def test_ma_cross_5_60_consistency(
        self,
        engine: StreamBatchEngine,
        sample_df: pd.DataFrame,
    ) -> None:
        """ma_cross_5_60 流批同源一致性（60 日大窗口）。"""
        report = engine.verify_consistency(
            "decl_ma_cross_5_60", sample_df, tolerance=1e-6
        )
        assert report["batch_stream_match"]

    def test_macd_signal_consistency(
        self,
        engine: StreamBatchEngine,
        sample_df: pd.DataFrame,
    ) -> None:
        """macd_signal 流批同源一致性（EMA 类因子，近似一致）。

        EMA 是 IIR 滤波器，有限滑动窗口无法精确复现全量 EMA。
        此处验证近似一致性（相对误差 ≤ 1e-3），窗口足够大时收敛。
        精确一致需状态式流计算（维护 EMA 前值），属后续优化项。
        """
        report = engine.verify_consistency(
            "decl_macd_signal", sample_df, tolerance=1e-3
        )
        assert report["batch_stream_match"], (
            f"MACD 流批不一致：max_rel_diff={report['max_rel_diff']}"
        )

    def test_consistency_report_fields(
        self,
        engine: StreamBatchEngine,
        sample_df: pd.DataFrame,
    ) -> None:
        """一致性报告字段完整。"""
        report = engine.verify_consistency(
            "decl_ma_cross_5_20", sample_df
        )
        assert "factor_name" in report
        assert "batch_stream_match" in report
        assert "max_abs_diff" in report
        assert "max_rel_diff" in report
        assert "compared_count" in report
        assert "warmup_count" in report
        assert "total_bars" in report
        assert report["total_bars"] == len(sample_df)
        assert report["warmup_count"] > 0  # 有预热期
