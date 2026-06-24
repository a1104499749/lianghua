"""质量引擎测试。"""
from __future__ import annotations

import pandas as pd
import pytest

from data_infrastructure.quality.engine import (
    QualityEngineImpl,
    QualityLevel,
)
from data_infrastructure.quality.validators.kline_validator import (
    KLINE_VALIDATORS,
    validate_completeness,
    validate_format,
    validate_logic,
    validate_outliers,
    validate_timeseries,
)


class TestKLineValidators:
    """K 线校验器测试。"""

    def test_valid_kline(self) -> None:
        """合法 K 线无问题。"""
        df = pd.DataFrame(
            {
                "time_key": ["2026-01-01", "2026-01-02", "2026-01-03"],
                "open": [10.0, 11.0, 12.0],
                "high": [12.0, 13.0, 14.0],
                "low": [9.0, 10.0, 11.0],
                "close": [11.0, 12.0, 13.0],
                "volume": [1000, 2000, 3000],
            }
        )
        for v in KLINE_VALIDATORS:
            issues = v(df, "test")
            assert all(i.level != QualityLevel.ERROR for i in issues)

    def test_empty_data(self) -> None:
        """空数据检测。"""
        issues = validate_completeness(pd.DataFrame(), "test")
        assert any(i.level == QualityLevel.ERROR for i in issues)

    def test_negative_price(self) -> None:
        """负价格检测。"""
        df = pd.DataFrame(
            {
                "time_key": ["2026-01-01"],
                "open": [-10.0],
                "high": [12.0],
                "low": [9.0],
                "close": [11.0],
                "volume": [1000],
            }
        )
        issues = validate_format(df, "test")
        assert any(i.level == QualityLevel.ERROR for i in issues)

    def test_ohlc_logic_error(self) -> None:
        """OHLC 逻辑错误检测。"""
        df = pd.DataFrame(
            {
                "time_key": ["2026-01-01"],
                "open": [10.0],
                "high": [5.0],  # high < open，错误
                "low": [9.0],
                "close": [11.0],
                "volume": [1000],
            }
        )
        issues = validate_logic(df, "test")
        assert any(i.level == QualityLevel.ERROR for i in issues)

    def test_duplicate_timestamp(self) -> None:
        """重复时间戳检测。"""
        df = pd.DataFrame(
            {
                "time_key": ["2026-01-01", "2026-01-01"],
                "open": [10.0, 11.0],
                "high": [12.0, 13.0],
                "low": [9.0, 10.0],
                "close": [11.0, 12.0],
                "volume": [1000, 2000],
            }
        )
        issues = validate_timeseries(df, "test")
        assert any("重复" in i.message for i in issues)


class TestQualityEngine:
    """质量引擎测试。"""

    @pytest.fixture
    def engine(self) -> QualityEngineImpl:
        e = QualityEngineImpl()
        for v in KLINE_VALIDATORS:
            e.register_validator("kline", v)
        return e

    def test_valid_data_passes(self, engine: QualityEngineImpl) -> None:
        """合法数据通过校验。"""
        df = pd.DataFrame(
            {
                "time_key": ["2026-01-01", "2026-01-02"],
                "open": [10.0, 11.0],
                "high": [12.0, 13.0],
                "low": [9.0, 10.0],
                "close": [11.0, 12.0],
                "volume": [1000, 2000],
            }
        )
        result = engine.validate("test:kline", "kline", df)
        assert result.passed is True
        assert result.score > 80

    def test_invalid_data_fails(self, engine: QualityEngineImpl) -> None:
        """非法数据不通过。"""
        result = engine.validate("test:kline", "kline", pd.DataFrame())
        assert result.passed is False
        assert result.score <= 80

    def test_quality_score_cached(self, engine: QualityEngineImpl) -> None:
        """质量评分缓存。"""
        df = pd.DataFrame(
            {
                "time_key": ["2026-01-01"],
                "open": [10.0],
                "high": [12.0],
                "low": [9.0],
                "close": [11.0],
                "volume": [1000],
            }
        )
        engine.validate("test:kline", "kline", df)
        assert engine.get_quality_score("test:kline") is not None
