"""因子值质量校验器测试。"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from data_infrastructure.quality.engine import QualityEngineImpl, QualityLevel
from data_infrastructure.quality.validators.factor_validator import (
    FACTOR_VALIDATORS,
    validate_completeness,
    validate_distribution,
    validate_format,
    validate_outliers,
)


class TestFactorValidators:
    """因子校验器测试。"""

    def test_completeness_empty(self) -> None:
        """空数据校验。"""
        series = pd.Series(dtype="float64")
        issues = validate_completeness(series.to_frame(), "factor:SH.600519:K_DAY:rsi_14")
        assert len(issues) == 1
        assert issues[0].level == QualityLevel.ERROR
        assert "为空" in issues[0].message

    def test_completeness_high_nan(self) -> None:
        """NaN 比例过高。"""
        series = pd.Series([1.0, np.nan, np.nan, np.nan, np.nan, np.nan])
        issues = validate_completeness(series.to_frame(), "factor:test")
        assert any(i.level == QualityLevel.ERROR and "50%" in i.message for i in issues)

    def test_completeness_low_nan(self) -> None:
        """NaN 比例较低（警告）。"""
        series = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, np.nan, np.nan])
        issues = validate_completeness(series.to_frame(), "factor:test")
        assert any(i.level == QualityLevel.WARNING for i in issues)

    def test_completeness_clean(self) -> None:
        """干净数据无问题。"""
        series = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        issues = validate_completeness(series.to_frame(), "factor:test")
        assert len(issues) == 0

    def test_format_inf(self) -> None:
        """Inf 值检测。"""
        series = pd.Series([1.0, 2.0, np.inf, 3.0, 4.0])
        issues = validate_format(series.to_frame(), "factor:test")
        assert any(i.level == QualityLevel.ERROR and "Inf" in i.message for i in issues)

    def test_format_clean(self) -> None:
        """干净数据无格式问题。"""
        series = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        issues = validate_format(series.to_frame(), "factor:test")
        assert len(issues) == 0

    def test_outliers_normal(self) -> None:
        """正常分布无异常值。"""
        np.random.seed(42)
        series = pd.Series(np.random.normal(0, 1, 100))
        issues = validate_outliers(series.to_frame(), "factor:test")
        # 正态分布 3-sigma 外的点很少，不应触发警告
        assert len(issues) == 0 or all(i.level != QualityLevel.ERROR for i in issues)

    def test_outliers_extreme(self) -> None:
        """极端异常值检测。"""
        # 2/21 ≈ 9.5% > 5% 阈值，触发 WARNING
        series = pd.Series([1.0] * 19 + [1000.0] * 2)
        issues = validate_outliers(series.to_frame(), "factor:test")
        # 应检测到异常值
        assert any("异常值" in i.message for i in issues)

    def test_distribution_zero_std(self) -> None:
        """零方差（无区分度）。"""
        series = pd.Series([5.0, 5.0, 5.0, 5.0, 5.0])
        issues = validate_distribution(series.to_frame(), "factor:test")
        assert any(i.level == QualityLevel.WARNING and "区分度" in i.message for i in issues)

    def test_distribution_normal(self) -> None:
        """正常分布无问题。"""
        series = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        issues = validate_distribution(series.to_frame(), "factor:test")
        assert len(issues) == 0

    def test_quality_engine_integration(self) -> None:
        """质量引擎集成测试。"""
        engine = QualityEngineImpl()
        for v in FACTOR_VALIDATORS:
            engine.register_validator("factor", v)

        # 干净数据
        clean = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0]).to_frame(name="rsi_14")
        result = engine.validate("factor:SH.600519:K_DAY:rsi_14", "factor", clean)
        assert result.passed
        assert result.score == 100.0

        # 有 Inf 的数据
        bad = pd.Series([1.0, 2.0, np.inf, 3.0, 4.0]).to_frame(name="rsi_14")
        result = engine.validate("factor:bad", "factor", bad)
        assert not result.passed
        assert result.score < 100.0

    def test_series_input(self) -> None:
        """直接传 Series 也能工作。"""
        series = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        issues = validate_completeness(series, "factor:test")
        assert len(issues) == 0
