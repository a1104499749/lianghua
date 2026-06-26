"""K 线数据质量校验器测试。

覆盖 kline_validator.py 的六层校验：
1. validate_completeness — 完整性（空数据 / 缺列 / NaN）
2. validate_format — 格式（非正数价格 / 负 volume）
3. validate_logic — OHLC 关系（high>=max(open,close)>=low、high>=low）
4. validate_timeseries — 时序（重复 / 非升序）
5. validate_outliers — 异常值（3-sigma 涨跌幅 / 硬阈值 / 量异常放大）
6. 引擎集成 — KLINE_VALIDATORS 列表 + 评分公式
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from data_infrastructure.quality.engine import QualityEngineImpl, QualityLevel
from data_infrastructure.quality.validators.kline_validator import (
    KLINE_VALIDATORS,
    validate_completeness,
    validate_format,
    validate_logic,
    validate_outliers,
    validate_timeseries,
)


def _make_valid_kline(n: int = 30) -> pd.DataFrame:
    """构造合法 K 线（OHLC 满足逻辑约束、时间升序无重复）。"""
    np.random.seed(42)
    close = 100.0 + np.cumsum(np.random.normal(0, 0.5, n))
    return pd.DataFrame({
        "time_key": pd.date_range("2026-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
        "open": close - 0.1,
        "high": close + 0.3,
        "low": close - 0.3,
        "close": close,
        "volume": np.random.randint(1000, 5000, n).astype(float),
    })


class TestKLineCompletenessValidator:
    """第一层：完整性校验。"""

    def test_none_data(self) -> None:
        """None 数据返回 ERROR。"""
        issues = validate_completeness(None, "kline:SH.600519:K_DAY")  # type: ignore[arg-type]
        assert len(issues) == 1
        assert issues[0].level == QualityLevel.ERROR
        assert issues[0].category == "完整性"
        assert "为空" in issues[0].message

    def test_empty_dataframe(self) -> None:
        """空 DataFrame 返回 ERROR。"""
        issues = validate_completeness(pd.DataFrame(), "kline:test")
        assert len(issues) == 1
        assert issues[0].level == QualityLevel.ERROR
        assert "为空" in issues[0].message

    def test_missing_required_columns(self) -> None:
        """缺必备列返回 ERROR。"""
        df = pd.DataFrame({"time_key": ["2026-01-01"], "open": [10.0]})
        issues = validate_completeness(df, "kline:test")
        assert any(i.level == QualityLevel.ERROR and "缺失列" in i.message for i in issues)
        # 缺 high/low/close/volume
        assert any("high" in i.message for i in issues)

    def test_nan_in_price_columns(self) -> None:
        """价格列含 NaN 返回 WARNING。"""
        df = _make_valid_kline(5)
        df.loc[0, "close"] = np.nan
        issues = validate_completeness(df, "kline:test")
        assert any(
            i.level == QualityLevel.WARNING and i.column == "close" and "NaN" in i.message
            for i in issues
        )

    def test_valid_data_no_issues(self) -> None:
        """合法数据无 issue。"""
        issues = validate_completeness(_make_valid_kline(), "kline:test")
        assert len(issues) == 0


class TestKLineFormatValidator:
    """第二层：格式校验。"""

    def test_non_positive_open(self) -> None:
        """open 列存在非正数。"""
        df = _make_valid_kline(5)
        df.loc[0, "open"] = 0.0
        issues = validate_format(df, "kline:test")
        assert any(
            i.level == QualityLevel.ERROR and i.column == "open" and "非正数" in i.message
            for i in issues
        )

    def test_negative_close(self) -> None:
        """close 列存在负数。"""
        df = _make_valid_kline(5)
        df.loc[1, "close"] = -5.0
        issues = validate_format(df, "kline:test")
        assert any(
            i.level == QualityLevel.ERROR and i.column == "close" for i in issues
        )

    def test_negative_volume(self) -> None:
        """volume 列存在负数。"""
        df = _make_valid_kline(5)
        df.loc[0, "volume"] = -100.0
        issues = validate_format(df, "kline:test")
        assert any(
            i.level == QualityLevel.ERROR and i.column == "volume" and "负数" in i.message
            for i in issues
        )

    def test_zero_volume_is_allowed(self) -> None:
        """volume 为 0 不报错（只报负数）。"""
        df = _make_valid_kline(5)
        df.loc[0, "volume"] = 0.0
        issues = validate_format(df, "kline:test")
        assert not any(i.column == "volume" for i in issues)

    def test_empty_df_returns_no_issues(self) -> None:
        """空 DataFrame 不报格式问题（完整性已报）。"""
        issues = validate_format(pd.DataFrame(), "kline:test")
        assert len(issues) == 0

    def test_valid_data_no_issues(self) -> None:
        """合法数据无 issue。"""
        issues = validate_format(_make_valid_kline(), "kline:test")
        assert len(issues) == 0


class TestKLineLogicValidator:
    """第三层：OHLC 逻辑校验。"""

    def test_high_less_than_body_max(self) -> None:
        """high < max(open,close) 触发 ERROR。"""
        df = _make_valid_kline(5)
        df.loc[0, "high"] = 1.0  # 远低于 open/close
        issues = validate_logic(df, "kline:test")
        assert any(
            i.level == QualityLevel.ERROR and "high < max(open,close)" in i.message
            for i in issues
        )

    def test_low_greater_than_body_min(self) -> None:
        """low > min(open,close) 触发 ERROR。"""
        df = _make_valid_kline(5)
        df.loc[0, "low"] = 99999.0
        issues = validate_logic(df, "kline:test")
        assert any(
            i.level == QualityLevel.ERROR and "low > min(open,close)" in i.message
            for i in issues
        )

    def test_high_less_than_low(self) -> None:
        """high < low 触发 ERROR。"""
        df = _make_valid_kline(5)
        # 把 high 设小、low 设大，确保同时触发 high<low
        df.loc[0, "high"] = 1.0
        df.loc[0, "low"] = 10000.0
        issues = validate_logic(df, "kline:test")
        assert any(
            i.level == QualityLevel.ERROR and "high < low" in i.message
            for i in issues
        )

    def test_valid_data_no_issues(self) -> None:
        """合法 OHLC 关系无 issue。"""
        issues = validate_logic(_make_valid_kline(), "kline:test")
        assert len(issues) == 0

    def test_missing_ohlc_columns_returns_no_issues(self) -> None:
        """缺 OHLC 列时直接返回（不报错）。"""
        df = pd.DataFrame({"time_key": ["2026-01-01"], "volume": [1000.0]})
        issues = validate_logic(df, "kline:test")
        assert len(issues) == 0

    def test_empty_df_returns_no_issues(self) -> None:
        """空 DataFrame 不报逻辑问题。"""
        issues = validate_logic(pd.DataFrame(), "kline:test")
        assert len(issues) == 0


class TestKLineTimeseriesValidator:
    """第四层：时序校验。"""

    def test_duplicate_timestamps(self) -> None:
        """重复时间戳触发 WARNING。"""
        df = _make_valid_kline(5)
        df.loc[4, "time_key"] = df.loc[0, "time_key"]
        issues = validate_timeseries(df, "kline:test")
        assert any(
            i.level == QualityLevel.WARNING and "重复" in i.message for i in issues
        )

    def test_non_monotonic(self) -> None:
        """时间非升序触发 WARNING。"""
        df = _make_valid_kline(5)
        # 交换前两行的时间戳
        df.loc[0, "time_key"], df.loc[1, "time_key"] = (
            df.loc[1, "time_key"],
            df.loc[0, "time_key"],
        )
        issues = validate_timeseries(df, "kline:test")
        assert any(
            i.level == QualityLevel.WARNING and "非升序" in i.message for i in issues
        )

    def test_valid_data_no_issues(self) -> None:
        """合法时序无 issue。"""
        issues = validate_timeseries(_make_valid_kline(), "kline:test")
        assert len(issues) == 0

    def test_missing_time_key_returns_no_issues(self) -> None:
        """缺 time_key 列时直接返回。"""
        df = pd.DataFrame({"open": [1.0], "close": [1.0]})
        issues = validate_timeseries(df, "kline:test")
        assert len(issues) == 0

    def test_empty_df_returns_no_issues(self) -> None:
        """空 DataFrame 不报时序问题。"""
        issues = validate_timeseries(pd.DataFrame(), "kline:test")
        assert len(issues) == 0


class TestKLineOutlierValidator:
    """第五层：异常值检测。"""

    def test_insufficient_samples_returns_no_issues(self) -> None:
        """样本数 < 10 直接返回（不做异常检测）。"""
        df = _make_valid_kline(5)
        issues = validate_outliers(df, "kline:test")
        assert len(issues) == 0

    def test_hard_threshold_pct_change(self) -> None:
        """涨跌幅超 ±30% 硬阈值触发 WARNING。"""
        df = _make_valid_kline(15)
        # 让第 5 根 close 暴跌 50%（远超 30% 硬阈值）
        df.loc[5, "close"] = df.loc[4, "close"] * 0.5
        issues = validate_outliers(df, "kline:test")
        assert any(
            i.level == QualityLevel.WARNING
            and "异常值" in i.category
            and "硬阈值" in i.message
            for i in issues
        )

    def test_three_sigma_pct_change(self) -> None:
        """3-sigma 统计涨跌幅异常触发 WARNING。"""
        np.random.seed(42)
        n = 30
        # 正常波动 + 一个明显异常点（但低于硬阈值）
        close = 100.0 + np.cumsum(np.random.normal(0, 0.2, n))
        df = pd.DataFrame({
            "time_key": pd.date_range("2026-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
            "open": close - 0.05,
            "high": close + 0.1,
            "low": close - 0.1,
            "close": close,
            "volume": np.full(n, 1000.0, dtype=float),
        })
        # 涨幅 25%（低于 30% 硬阈值，但相对低波动期可能触发 3-sigma）
        df.loc[10, "close"] = df.loc[9, "close"] * 1.25
        issues = validate_outliers(df, "kline:test")
        # 至少触发一种异常（3-sigma 或硬阈值）
        pct_issues = [i for i in issues if i.category == "异常值" and "涨跌幅" in i.message]
        assert len(pct_issues) >= 1

    def test_volume_spike(self) -> None:
        """成交量异常放大触发 WARNING。"""
        np.random.seed(0)
        n = 20
        df = pd.DataFrame({
            "time_key": pd.date_range("2026-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
            "open": np.full(n, 100.0),
            "high": np.full(n, 100.5),
            "low": np.full(n, 99.5),
            "close": np.full(n, 100.0),
            "volume": np.full(n, 1000.0),
        })
        # 第 5 根放量 10 倍（远超 _VOLUME_SPIKE_RATIO=5.0 阈值）
        df.loc[5, "volume"] = 10000.0
        issues = validate_outliers(df, "kline:test")
        vol_issues = [
            i for i in issues
            if i.category == "异常值" and i.column == "volume" and "量异常" in i.message
        ]
        assert len(vol_issues) >= 1

    def test_normal_data_no_issues(self) -> None:
        """正常波动数据无 issue。"""
        np.random.seed(42)
        n = 30
        close = 100.0 + np.cumsum(np.random.normal(0, 0.5, n))
        df = pd.DataFrame({
            "time_key": pd.date_range("2026-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
            "open": close - 0.1,
            "high": close + 0.3,
            "low": close - 0.3,
            "close": close,
            "volume": np.random.randint(1000, 5000, n).astype(float),
        })
        issues = validate_outliers(df, "kline:test")
        # 正常分布数据理论上不应触发硬阈值 / 量异常告警
        assert not any("硬阈值" in i.message for i in issues)
        assert not any("量异常" in i.message for i in issues)

    def test_empty_df_returns_no_issues(self) -> None:
        """空 DataFrame 不报异常值。"""
        issues = validate_outliers(pd.DataFrame(), "kline:test")
        assert len(issues) == 0

    def test_missing_close_returns_no_issues(self) -> None:
        """缺 close 列直接返回。"""
        df = pd.DataFrame({"time_key": ["2026-01-01"], "volume": [100.0]})
        issues = validate_outliers(df, "kline:test")
        assert len(issues) == 0


class TestKLineValidatorsList:
    """KLINE_VALIDATORS 列表与引擎集成。"""

    def test_validators_list_complete(self) -> None:
        """KLINE_VALIDATORS 包含 5 个校验器。"""
        assert len(KLINE_VALIDATORS) == 5
        # 顺序：完整性→格式→逻辑→时序→异常值
        assert KLINE_VALIDATORS[0] is validate_completeness
        assert KLINE_VALIDATORS[1] is validate_format
        assert KLINE_VALIDATORS[2] is validate_logic
        assert KLINE_VALIDATORS[3] is validate_timeseries
        assert KLINE_VALIDATORS[4] is validate_outliers

    def test_engine_integration_valid_data(self) -> None:
        """合法 K 线通过质量引擎校验，score=100。"""
        engine = QualityEngineImpl()
        for v in KLINE_VALIDATORS:
            engine.register_validator("kline", v)
        df = _make_valid_kline()
        result = engine.validate("kline:SH.600519:K_DAY", "kline", df)
        assert result.passed
        assert result.score == 100.0
        assert result.has_errors is False
        assert result.row_count == 30

    def test_engine_integration_empty_data(self) -> None:
        """空 DataFrame 不通过，score=80（1 ERROR × 20 扣分，下限 0）。"""
        engine = QualityEngineImpl()
        for v in KLINE_VALIDATORS:
            engine.register_validator("kline", v)
        result = engine.validate("kline:empty", "kline", pd.DataFrame())
        assert not result.passed
        # 评分公式：100 - error*20 - warning*5，1 ERROR → 80
        assert result.score == 80.0
        assert result.has_errors
        assert len([i for i in result.issues if i.level == QualityLevel.ERROR]) == 1

    def test_engine_integration_logic_violation(self) -> None:
        """逻辑违例降分但不一定不通过（ERROR 计 20 分）。"""
        engine = QualityEngineImpl()
        for v in KLINE_VALIDATORS:
            engine.register_validator("kline", v)
        df = _make_valid_kline(20)
        df.loc[0, "high"] = 1.0  # 触发 high < max(open,close) ERROR
        result = engine.validate("kline:bad", "kline", df)
        assert result.has_errors
        assert result.score < 100.0

    def test_engine_score_cached(self) -> None:
        """质量引擎缓存最近评分。"""
        engine = QualityEngineImpl()
        for v in KLINE_VALIDATORS:
            engine.register_validator("kline", v)
        df = _make_valid_kline()
        engine.validate("kline:SH.600519:K_DAY", "kline", df)
        cached = engine.get_quality_score("kline:SH.600519:K_DAY")
        assert cached is not None
        assert cached == 100.0
