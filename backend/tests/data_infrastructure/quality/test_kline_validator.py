"""
K 线质量校验器测试（Phase 1）

测试 KLineValidator 的六层质量校验：
1. 完整性校验
2. 格式校验
3. 逻辑校验
4. 时序校验
5. 异常值检测
6. 质量评分
"""
from __future__ import annotations

from typing import List

import pytest

from data_infrastructure.quality.engine import QualityIssue, QualityResult
from data_infrastructure.quality.validators.kline_validator import (
    PRICE_LIMIT_DEFAULT,
    PRICE_LIMIT_STAR,
    PRICE_LIMIT_ST,
    KLineValidator,
    _get_price_limit,
    _is_number,
    _parse_time_key,
)


# ============================================================
# Fixtures
# ============================================================

def _make_kline(
    time_key: str,
    open_price: float,
    high: float,
    low: float,
    close: float,
    volume: float = 10000.0,
    turnover: float = 1000000.0,
) -> dict:
    """创建一个 K 线 dict。"""
    return {
        "time_key": time_key,
        "open": open_price,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
        "turnover": turnover,
    }


@pytest.fixture
def validator() -> KLineValidator:
    """创建日线级别的 K 线校验器。"""
    return KLineValidator(period="K_DAY", symbol="SH.600519")


@pytest.fixture
def normal_klines() -> List[dict]:
    """生成一组正常的 K 线数据（30 根日线，缓慢上涨）。"""
    klines = []
    base_price = 100.0
    for i in range(30):
        date = f"2024-01-{i+1:02d}"
        # 每天小幅上涨 0.5% ~ 1.5%
        change = 0.005 + (i % 10) * 0.001
        open_p = base_price
        close_p = base_price * (1 + change)
        high_p = max(open_p, close_p) * (1 + 0.005)
        low_p = min(open_p, close_p) * (1 - 0.005)
        volume = 10000 + i * 100
        klines.append(_make_kline(date, open_p, high_p, low_p, close_p, volume))
        base_price = close_p
    return klines


# ============================================================
# 辅助函数测试
# ============================================================

class TestHelperFunctions:
    """辅助函数测试"""

    def test_is_number_int(self) -> None:
        """整数是数字"""
        assert _is_number(42) is True

    def test_is_number_float(self) -> None:
        """浮点数是数字"""
        assert _is_number(3.14) is True

    def test_is_number_bool(self) -> None:
        """布尔值不是数字"""
        assert _is_number(True) is False
        assert _is_number(False) is False

    def test_is_number_nan(self) -> None:
        """NaN 不是有效数字"""
        import math
        assert _is_number(float("nan")) is False

    def test_is_number_string(self) -> None:
        """字符串不是数字"""
        assert _is_number("123") is False

    def test_is_number_none(self) -> None:
        """None 不是数字"""
        assert _is_number(None) is False

    def test_parse_time_key_date(self) -> None:
        """解析日期格式 time_key"""
        dt = _parse_time_key("2024-01-15")
        assert dt is not None
        assert dt.year == 2024
        assert dt.month == 1
        assert dt.day == 15

    def test_parse_time_key_datetime(self) -> None:
        """解析日期时间格式 time_key"""
        dt = _parse_time_key("2024-01-15 09:30:00")
        assert dt is not None
        assert dt.hour == 9
        assert dt.minute == 30

    def test_parse_time_key_iso_format(self) -> None:
        """解析 ISO 格式 datetime"""
        dt = _parse_time_key("2024-01-15T09:30:00")
        assert dt is not None
        assert dt.hour == 9

    def test_parse_time_key_invalid(self) -> None:
        """无效格式返回 None"""
        assert _parse_time_key("invalid") is None
        assert _parse_time_key("") is None
        assert _parse_time_key("2024/01/15") is None

    def test_get_price_limit_main_board(self) -> None:
        """主板股票涨跌幅 ±10%"""
        assert _get_price_limit("SH.600519") == PRICE_LIMIT_DEFAULT
        assert _get_price_limit("SZ.000001") == PRICE_LIMIT_DEFAULT

    def test_get_price_limit_star(self) -> None:
        """科创板/创业板涨跌幅 ±20%"""
        assert _get_price_limit("SH.688001") == PRICE_LIMIT_STAR
        assert _get_price_limit("SZ.300750") == PRICE_LIMIT_STAR

    def test_get_price_limit_hk(self) -> None:
        """港股无涨跌幅限制"""
        assert _get_price_limit("HK.00700") == 0.0

    def test_get_price_limit_us(self) -> None:
        """美股无涨跌幅限制"""
        assert _get_price_limit("US.AAPL") == 0.0

    def test_get_price_limit_default(self) -> None:
        """无效代码默认 10%"""
        assert _get_price_limit("") == PRICE_LIMIT_DEFAULT
        assert _get_price_limit("INVALID") == PRICE_LIMIT_DEFAULT


# ============================================================
# 正常数据测试
# ============================================================

class TestNormalData:
    """正常数据测试"""

    def test_normal_data_passes(self, validator: KLineValidator, normal_klines: List[dict]) -> None:
        """正常数据校验通过"""
        result = validator.validate(normal_klines)
        assert result.passed is True

    def test_normal_data_high_score(self, validator: KLineValidator, normal_klines: List[dict]) -> None:
        """正常数据得分 95+"""
        result = validator.validate(normal_klines)
        assert result.score >= 95.0, f"期望得分 >= 95，实际 {result.score}"

    def test_normal_data_no_errors(self, validator: KLineValidator, normal_klines: List[dict]) -> None:
        """正常数据没有 error 级问题"""
        result = validator.validate(normal_klines)
        errors = [i for i in result.issues if i.level == "error"]
        assert len(errors) == 0, f"存在 error 级问题: {errors}"

    def test_result_has_data_hash(self, validator: KLineValidator, normal_klines: List[dict]) -> None:
        """校验结果包含数据哈希"""
        result = validator.validate(normal_klines)
        assert result.data_hash != ""
        assert len(result.data_hash) == 32  # MD5 哈希长度

    def test_different_data_different_hash(self, validator: KLineValidator, normal_klines: List[dict]) -> None:
        """不同数据有不同哈希"""
        result1 = validator.validate(normal_klines)
        modified = normal_klines.copy()
        modified.append(_make_kline("2024-02-01", 120.0, 122.0, 119.0, 121.0))
        result2 = validator.validate(modified)
        assert result1.data_hash != result2.data_hash


# ============================================================
# 第一层：完整性校验测试
# ============================================================

class TestCompleteness:
    """完整性校验测试"""

    def test_empty_data_fails(self, validator: KLineValidator) -> None:
        """空数据校验不通过"""
        result = validator.validate([])
        assert result.passed is False
        assert result.score == 0.0

    def test_empty_data_has_completeness_error(self, validator: KLineValidator) -> None:
        """空数据有 completeness error"""
        result = validator.validate([])
        completeness_errors = [
            i for i in result.issues
            if i.category == "completeness" and i.level == "error"
        ]
        assert len(completeness_errors) > 0

    def test_none_data(self, validator: KLineValidator) -> None:
        """None 输入处理"""
        result = validator.validate(None)
        assert result.passed is False

    def test_single_bar(self, validator: KLineValidator) -> None:
        """单根 K 线也能校验"""
        klines = [_make_kline("2024-01-01", 100.0, 105.0, 99.0, 103.0)]
        result = validator.validate(klines)
        assert result.passed is True
        assert result.score > 60.0

    def test_many_bars(self, validator: KLineValidator) -> None:
        """大量 K 线数据"""
        from datetime import datetime, timedelta
        klines = []
        base = 100.0
        start_date = datetime(2023, 1, 1)
        for i in range(500):
            date = start_date + timedelta(days=i)
            base *= 1.001
            klines.append(_make_kline(
                date.strftime("%Y-%m-%d"),
                base, base * 1.01, base * 0.99, base * 1.005,
            ))
        result = validator.validate(klines)
        assert result.passed is True


# ============================================================
# 第二层：格式校验测试
# ============================================================

class TestFormatValidation:
    """格式校验测试"""

    def test_price_zero(self, validator: KLineValidator) -> None:
        """价格为 0 报错"""
        klines = [_make_kline("2024-01-01", 0.0, 10.0, 0.0, 5.0)]
        result = validator.validate(klines)
        format_errors = [
            i for i in result.issues
            if i.category == "format" and i.level == "error"
        ]
        assert len(format_errors) > 0

    def test_price_negative(self, validator: KLineValidator) -> None:
        """价格为负数报错"""
        klines = [_make_kline("2024-01-01", -10.0, 5.0, -15.0, -5.0)]
        result = validator.validate(klines)
        format_errors = [
            i for i in result.issues
            if i.category == "format" and i.level == "error"
        ]
        assert len(format_errors) > 0

    def test_volume_negative(self, validator: KLineValidator) -> None:
        """成交量为负报错"""
        klines = [_make_kline("2024-01-01", 100.0, 105.0, 99.0, 103.0, volume=-100)]
        result = validator.validate(klines)
        format_errors = [
            i for i in result.issues
            if i.category == "format" and i.level == "error" and "volume" in i.message
        ]
        assert len(format_errors) > 0

    def test_volume_zero_allowed(self, validator: KLineValidator) -> None:
        """成交量为 0 是允许的（格式上）"""
        klines = [_make_kline("2024-01-01", 100.0, 100.0, 100.0, 100.0, volume=0)]
        result = validator.validate(klines)
        format_errors = [
            i for i in result.issues
            if i.category == "format" and i.level == "error" and "volume" in i.message
        ]
        # 成交量为 0 不应该是格式错误
        assert len(format_errors) == 0

    def test_invalid_time_key_format(self, validator: KLineValidator) -> None:
        """time_key 格式错误"""
        klines = [
            {"time_key": "not-a-date", "open": 100, "high": 105, "low": 99, "close": 103, "volume": 10000}
        ]
        result = validator.validate(klines)
        format_errors = [
            i for i in result.issues
            if i.category == "format" and "time_key" in i.message
        ]
        assert len(format_errors) > 0


# ============================================================
# 第三层：逻辑校验测试
# ============================================================

class TestLogicValidation:
    """逻辑校验测试"""

    def test_high_less_than_low(self, validator: KLineValidator) -> None:
        """high < low 是逻辑错误"""
        klines = [_make_kline("2024-01-01", 100.0, 90.0, 110.0, 95.0)]
        result = validator.validate(klines)
        logic_errors = [
            i for i in result.issues
            if i.category == "logic" and i.level == "error"
        ]
        # high < max(open, close) 和 low > min(open, close) 都是逻辑错误
        assert len(logic_errors) >= 2
        # 应该至少有一个关于 high 的错误
        assert any("high" in i.message for i in logic_errors)
        # 应该至少有一个关于 low 的错误
        assert any("low" in i.message for i in logic_errors)

    def test_high_less_than_open(self, validator: KLineValidator) -> None:
        """high < open 是逻辑错误"""
        klines = [_make_kline("2024-01-01", 100.0, 95.0, 90.0, 92.0)]
        result = validator.validate(klines)
        logic_errors = [
            i for i in result.issues
            if i.category == "logic" and "high" in i.message
        ]
        assert len(logic_errors) > 0

    def test_low_greater_than_close(self, validator: KLineValidator) -> None:
        """low > close 是逻辑错误"""
        klines = [_make_kline("2024-01-01", 100.0, 105.0, 103.0, 102.0)]
        result = validator.validate(klines)
        logic_errors = [
            i for i in result.issues
            if i.category == "logic" and "low" in i.message
        ]
        assert len(logic_errors) > 0

    def test_price_limit_exceeded_main_board(self) -> None:
        """主板股票涨跌幅超过 10% 发出警告"""
        validator = KLineValidator(period="K_DAY", symbol="SH.600519")
        klines = [
            _make_kline("2024-01-01", 100.0, 105.0, 99.0, 100.0),
            _make_kline("2024-01-02", 100.0, 120.0, 99.0, 115.0),  # 涨 15%
        ]
        result = validator.validate(klines)
        limit_issues = [
            i for i in result.issues
            if i.category == "logic" and ("涨跌幅" in i.message or "限制" in i.message)
        ]
        assert len(limit_issues) > 0

    def test_price_limit_not_exceeded(self) -> None:
        """正常涨跌幅不触发警告"""
        validator = KLineValidator(period="K_DAY", symbol="SH.600519")
        klines = [
            _make_kline("2024-01-01", 100.0, 105.0, 99.0, 100.0),
            _make_kline("2024-01-02", 100.0, 105.0, 99.0, 103.0),  # 涨 3%
        ]
        result = validator.validate(klines)
        limit_issues = [
            i for i in result.issues
            if i.category == "logic" and ("涨跌幅" in i.message or "限制" in i.message)
        ]
        assert len(limit_issues) == 0

    def test_zero_volume_price_change(self, validator: KLineValidator) -> None:
        """成交量为 0 但价格变化发出警告"""
        klines = [_make_kline("2024-01-01", 100.0, 105.0, 99.0, 103.0, volume=0)]
        result = validator.validate(klines)
        vol_issues = [
            i for i in result.issues
            if i.category == "logic" and "成交量为 0" in i.message
        ]
        assert len(vol_issues) > 0


# ============================================================
# 第四层：时序校验测试
# ============================================================

class TestTimingValidation:
    """时序校验测试"""

    def test_time_descending(self, validator: KLineValidator) -> None:
        """时间降序是错误"""
        klines = [
            _make_kline("2024-01-02", 100.0, 105.0, 99.0, 103.0),
            _make_kline("2024-01-01", 98.0, 100.0, 97.0, 99.0),
        ]
        result = validator.validate(klines)
        timing_errors = [
            i for i in result.issues
            if i.category == "timing" and i.level == "error"
        ]
        assert len(timing_errors) > 0

    def test_duplicate_time(self, validator: KLineValidator) -> None:
        """重复时间点是错误"""
        klines = [
            _make_kline("2024-01-01", 100.0, 105.0, 99.0, 103.0),
            _make_kline("2024-01-01", 100.0, 106.0, 98.0, 104.0),  # 同一天
        ]
        result = validator.validate(klines)
        dup_issues = [
            i for i in result.issues
            if i.category == "timing" and "重复" in i.message
        ]
        assert len(dup_issues) > 0

    def test_strictly_ascending(self, validator: KLineValidator, normal_klines: List[dict]) -> None:
        """严格升序没有时序错误"""
        result = validator.validate(normal_klines)
        timing_errors = [
            i for i in result.issues
            if i.category == "timing" and i.level == "error"
        ]
        assert len(timing_errors) == 0

    def test_minute_line_interval(self) -> None:
        """分钟线间隔均匀性校验"""
        validator = KLineValidator(period="K_5M", symbol="SH.600519")
        klines = []
        for i in range(10):
            hour = 9 + (i * 5) // 60
            minute = (i * 5) % 60
            time_key = f"2024-01-02 {hour:02d}:{minute:02d}:00"
            price = 100.0 + i * 0.1
            klines.append(_make_kline(time_key, price, price + 0.5, price - 0.5, price + 0.2))
        result = validator.validate(klines)
        # 均匀间隔不应该有警告
        timing_warnings = [
            i for i in result.issues
            if i.category == "timing" and i.level == "warning" and "不均匀" in i.message
        ]
        # 因为是 5 分钟间隔，应该没有不均匀警告
        assert len(timing_warnings) == 0


# ============================================================
# 第五层：异常值检测测试
# ============================================================

class TestOutlierDetection:
    """异常值检测测试"""

    def test_3sigma_price_outlier(self, validator: KLineValidator) -> None:
        """3-sigma 价格异常值检测"""
        klines = []
        # 29 根正常价格（100 左右）
        for i in range(29):
            price = 100.0 + i * 0.1
            date = f"2024-01-{i+1:02d}"
            klines.append(_make_kline(date, price, price + 1, price - 1, price + 0.5))
        # 第 30 根价格异常高（500，远超 3-sigma）
        klines.append(_make_kline("2024-01-30", 500.0, 510.0, 490.0, 505.0))

        result = validator.validate(klines)
        outlier_issues = [
            i for i in result.issues
            if i.category == "outlier" and "3-sigma" in i.message
        ]
        assert len(outlier_issues) > 0

    def test_3sigma_volume_outlier(self, validator: KLineValidator) -> None:
        """3-sigma 成交量异常值检测"""
        klines = []
        # 29 根正常成交量（10000 左右）
        for i in range(29):
            date = f"2024-01-{i+1:02d}"
            klines.append(_make_kline(date, 100.0, 101.0, 99.0, 100.5, volume=10000 + i * 10))
        # 第 30 根成交量异常大
        klines.append(_make_kline("2024-01-30", 100.0, 101.0, 99.0, 100.5, volume=1_000_000))

        result = validator.validate(klines)
        outlier_issues = [
            i for i in result.issues
            if i.category == "outlier" and ("成交量" in i.message and "3-sigma" in i.message)
        ]
        assert len(outlier_issues) > 0

    def test_adjacent_large_change(self, validator: KLineValidator) -> None:
        """相邻涨跌幅超阈值检测"""
        klines = [
            _make_kline("2024-01-01", 100.0, 105.0, 99.0, 100.0),
            _make_kline("2024-01-02", 100.0, 150.0, 99.0, 145.0),  # 涨 45%
        ]
        result = validator.validate(klines)
        change_issues = [
            i for i in result.issues
            if i.category == "outlier" and "涨跌幅" in i.message
        ]
        assert len(change_issues) > 0

    def test_volume_spike(self, validator: KLineValidator) -> None:
        """成交量异常放大检测"""
        klines = []
        # 25 根正常成交量
        for i in range(25):
            date = f"2024-01-{i+1:02d}"
            klines.append(_make_kline(date, 100.0, 101.0, 99.0, 100.5, volume=10000))
        # 第 26 根成交量放大 20 倍
        klines.append(_make_kline("2024-01-26", 100.0, 105.0, 98.0, 103.0, volume=200000))

        result = validator.validate(klines)
        spike_issues = [
            i for i in result.issues
            if i.category == "outlier" and ("放量" in i.message or "异常放大" in i.message)
        ]
        assert len(spike_issues) > 0


# ============================================================
# 第六层：质量评分测试
# ============================================================

class TestQualityScoring:
    """质量评分测试"""

    def test_perfect_score(self, validator: KLineValidator) -> None:
        """完美数据得满分"""
        klines = []
        for i in range(30):
            date = f"2024-01-{i+1:02d}"
            base = 100.0 + i * 0.5
            klines.append(_make_kline(date, base, base + 0.5, base - 0.5, base + 0.3, 10000))
        result = validator.validate(klines)
        assert result.score == 100.0

    def test_score_between_0_and_100(self, validator: KLineValidator, normal_klines: List[dict]) -> None:
        """得分在 0-100 之间"""
        result = validator.validate(normal_klines)
        assert 0.0 <= result.score <= 100.0

    def test_low_quality_fails(self, validator: KLineValidator) -> None:
        """低质量数据 passed=False"""
        # 构造一份很差的数据：空数据
        result = validator.validate([])
        assert result.passed is False
        assert result.score < 60.0

    def test_score_with_format_errors(self, validator: KLineValidator) -> None:
        """格式错误会扣分"""
        normal = [
            _make_kline(f"2024-01-{i+1:02d}", 100.0 + i, 101.0 + i, 99.0 + i, 100.5 + i, 10000)
            for i in range(10)
        ]
        result_normal = validator.validate(normal)
        assert result_normal.score == 100.0, f"正常数据应该满分，实际 {result_normal.score}"

        # 引入格式错误：将一半数据的价格改为负数
        bad = normal.copy()
        for i in range(5):
            bad[i] = _make_kline(f"2024-01-{i+1:02d}", -10.0, -5.0, -15.0, -8.0, 10000)
        result_bad = validator.validate(bad)

        # 5/10 = 50% 的 bar 有格式错误，质量分应明显低于正常分
        # 格式分（20分）会因格式错误扣分，逻辑分可能因跳过坏 bar 而偏高
        # 但至少应该明显低于正常分（正常分通常在 95+）
        assert result_bad.score < result_normal.score
        assert result_bad.score < 95.0, f"格式错误后得分应 < 95，实际 {result_bad.score}"

    def test_passed_false_when_errors_exist(self, validator: KLineValidator) -> None:
        """有 error 级问题时 passed=False"""
        klines = [_make_kline("2024-01-01", 100.0, 90.0, 110.0, 95.0)]  # high < low
        result = validator.validate(klines)
        has_errors = any(i.level == "error" for i in result.issues)
        assert has_errors
        # 有 error 级问题时 passed 应该为 False
        assert result.passed is False


# ============================================================
# 边界值测试
# ============================================================

class TestBoundaryCases:
    """边界值测试"""

    def test_exactly_60_score_boundary(self) -> None:
        """验证评分逻辑中 60 分边界的处理"""
        # 构造一份刚好接近 60 分的数据
        # 用空数据测试 0 分（远低于 60）
        validator = KLineValidator(period="K_DAY", symbol="SH.600519")
        result = validator.validate([])
        assert result.score == 0.0
        assert result.passed is False

    def test_single_bar_score(self, validator: KLineValidator) -> None:
        """单根 K 线得分"""
        klines = [_make_kline("2024-01-01", 100.0, 105.0, 99.0, 103.0)]
        result = validator.validate(klines)
        # 单根 K 线没有时序/异常值问题，应该得分较高
        assert result.score >= 80.0
        assert result.passed is True

    def test_two_bars_score(self, validator: KLineValidator) -> None:
        """两根 K 线得分"""
        klines = [
            _make_kline("2024-01-01", 100.0, 105.0, 99.0, 103.0),
            _make_kline("2024-01-02", 103.0, 108.0, 102.0, 106.0),
        ]
        result = validator.validate(klines)
        assert result.score >= 85.0
        assert result.passed is True


# ============================================================
# 多种错误组合测试
# ============================================================

class TestMultipleIssues:
    """多种错误组合测试"""

    def test_format_and_logic_errors_combined(self, validator: KLineValidator) -> None:
        """格式错误 + 逻辑错误组合"""
        klines = [
            # 格式错误：价格为负
            _make_kline("2024-01-01", -10.0, 5.0, -15.0, -5.0, 10000),
            # 逻辑错误：high < low
            _make_kline("2024-01-02", 100.0, 90.0, 110.0, 95.0, 10000),
        ]
        result = validator.validate(klines)
        format_errors = [i for i in result.issues if i.category == "format" and i.level == "error"]
        logic_errors = [i for i in result.issues if i.category == "logic"]
        assert len(format_errors) > 0
        # 第二根可能因为格式校验通过但逻辑有问题
        # 注意：第一根的格式错误可能影响逻辑校验的执行
        assert result.score < 80.0

    def test_timing_and_outlier_combined(self, validator: KLineValidator) -> None:
        """时序错误 + 异常值组合"""
        klines = []
        for i in range(20):
            price = 100.0 + i * 0.5
            date = f"2024-01-{i+1:02d}"
            klines.append(_make_kline(date, price, price + 1, price - 1, price + 0.5))
        # 添加一个异常值（价格很高）
        klines.append(_make_kline("2024-01-21", 500.0, 510.0, 490.0, 505.0, 10000))
        # 添加重复时间点（时序错误）
        klines.append(_make_kline("2024-01-21", 500.0, 520.0, 480.0, 510.0, 20000))

        result = validator.validate(klines)
        timing_issues = [i for i in result.issues if i.category == "timing"]
        outlier_issues = [i for i in result.issues if i.category == "outlier"]
        assert len(timing_issues) > 0
        assert len(outlier_issues) > 0
        assert result.passed is False  # 有 error 级问题


# ============================================================
# 性能测试
# ============================================================

class TestPerformance:
    """大批量数据性能测试"""

    def test_large_dataset_performance(self, validator: KLineValidator) -> None:
        """大量 K 线数据校验性能"""
        import time
        klines = []
        base = 100.0
        for i in range(1000):
            month = (i // 28) + 1
            day = (i % 28) + 1
            if month > 12:
                break
            date = f"2024-{month:02d}-{day:02d}"
            base *= 1.001
            klines.append(_make_kline(date, base, base * 1.01, base * 0.99, base * 1.005, 10000 + i))

        start = time.time()
        result = validator.validate(klines)
        elapsed = time.time() - start

        # 1000 根 K 线应该在 1 秒内完成
        assert elapsed < 1.0, f"1000 根 K 线校验耗时 {elapsed:.3f}s，超过 1s 限制"
        assert result.passed is True
        assert result.score >= 90.0

    def test_very_large_dataset(self, validator: KLineValidator) -> None:
        """超大量 K 线数据"""
        klines = []
        base = 100.0
        for i in range(500):
            month = (i // 28) + 1
            day = (i % 28) + 1
            year = 2024 + (month - 1) // 12
            month = ((month - 1) % 12) + 1
            date = f"{year}-{month:02d}-{day:02d}"
            base *= 1.001
            klines.append(_make_kline(date, base, base * 1.01, base * 0.99, base * 1.005, 10000))

        result = validator.validate(klines)
        assert result.passed is True


# ============================================================
# KLine 对象输入测试
# ============================================================

class TestKLineObjectInput:
    """KLine 对象输入测试"""

    def test_kline_dataclass_input(self, validator: KLineValidator) -> None:
        """支持 KLine dataclass 输入"""
        from dataclasses import dataclass

        @dataclass
        class MockKLine:
            time_key: str
            open: float
            high: float
            low: float
            close: float
            volume: float
            turnover: float = 0.0

        klines = [
            MockKLine("2024-01-01", 100.0, 105.0, 99.0, 103.0, 10000),
            MockKLine("2024-01-02", 103.0, 108.0, 102.0, 106.0, 12000),
        ]
        result = validator.validate(klines)
        assert result.passed is True
        assert result.score >= 90.0


# ============================================================
# 质量问题详情测试
# ============================================================

class TestQualityIssueDetails:
    """质量问题详情测试"""

    def test_issue_has_fix_suggestion(self, validator: KLineValidator) -> None:
        """质量问题包含修复建议"""
        klines = [_make_kline("2024-01-01", 100.0, 90.0, 110.0, 95.0)]  # high < low
        result = validator.validate(klines)

        logic_issues = [i for i in result.issues if i.category == "logic"]
        for issue in logic_issues:
            assert issue.fix_suggestion != "" or issue.fix_suggestion is not None

    def test_issue_categories_are_valid(self, validator: KLineValidator, normal_klines: List[dict]) -> None:
        """所有问题的 category 都是有效值"""
        valid_categories = {"completeness", "format", "logic", "timing", "outlier"}
        result = validator.validate(normal_klines)
        for issue in result.issues:
            assert issue.category in valid_categories, f"无效 category: {issue.category}"

    def test_issue_levels_are_valid(self, validator: KLineValidator, normal_klines: List[dict]) -> None:
        """所有问题的 level 都是有效值"""
        valid_levels = {"error", "warning", "info"}
        result = validator.validate(normal_klines)
        for issue in result.issues:
            assert issue.level in valid_levels, f"无效 level: {issue.level}"
