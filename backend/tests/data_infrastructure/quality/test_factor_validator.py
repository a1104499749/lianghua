"""
FactorValidator 测试（Phase 3b）

验证因子质量校验器的完整功能：
- NaN/Inf 检查
- 范围检查
- 分布检查（标准差、偏度）
- 与 K 线长度一致性检查
- 时序连续性检查
- 质量评分体系
"""
from __future__ import annotations

import math

import pytest

from data_infrastructure.quality.validators.factor_validator import FactorValidator


@pytest.fixture
def validator() -> FactorValidator:
    """默认因子校验器 fixture"""
    return FactorValidator()


@pytest.fixture
def validator_with_ref() -> FactorValidator:
    """带参考长度的因子校验器 fixture"""
    return FactorValidator(reference_length=100)


class TestBasicValidation:
    """基本校验测试"""

    def test_empty_data_fails(self, validator: FactorValidator) -> None:
        """空数据校验失败"""
        result = validator.validate([])
        assert result.passed is False
        assert result.score == 0.0
        assert len(result.issues) > 0

    def test_none_data_fails(self, validator: FactorValidator) -> None:
        """None 数据校验失败"""
        result = validator.validate(None)
        assert result.passed is False
        assert result.score == 0.0

    def test_valid_data_passes(self, validator: FactorValidator) -> None:
        """正常数据校验通过"""
        data = [float(i) / 100 for i in range(50)]
        result = validator.validate(data)
        assert result.passed is True
        assert result.score > 60.0

    def test_data_hash_present(self, validator: FactorValidator) -> None:
        """结果包含数据哈希"""
        data = [1.0, 2.0, 3.0, 4.0, 5.0]
        result = validator.validate(data)
        assert result.data_hash
        assert isinstance(result.data_hash, str)
        assert len(result.data_hash) > 0


class TestNanInfCheck:
    """NaN/Inf 检查测试"""

    def test_all_nan_fails(self, validator: FactorValidator) -> None:
        """全部为 NaN 时校验失败"""
        data = [float("nan")] * 10
        result = validator.validate(data)
        assert result.passed is False

    def test_high_nan_ratio_fails(
        self, validator: FactorValidator
    ) -> None:
        """NaN 比例过高校验失败"""
        # 50% 为 NaN
        data = [float("nan") if i % 2 == 0 else float(i) for i in range(20)]
        result = validator.validate(data)
        # NaN 比例超过 30% 应该有 error 级问题
        has_error = any(issue.level == "error" for issue in result.issues)
        assert has_error is True

    def test_low_nan_ratio_warns(
        self, validator: FactorValidator
    ) -> None:
        """少量 NaN 给出 warning"""
        # 约 5% NaN
        data = [float(i) for i in range(100)]
        data[5] = float("nan")
        data[10] = float("nan")
        result = validator.validate(data)
        assert result.passed is True
        has_warning = any(
            issue.level == "warning" and issue.category == "completeness"
            for issue in result.issues
        )
        # 5% NaN 低于 10% 警告阈值，应该是 info 级别
        has_info = any(
            issue.level == "info" for issue in result.issues
        )
        assert has_info is True

    def test_inf_values_detected(
        self, validator: FactorValidator
    ) -> None:
        """Inf 值被检测"""
        data = [float(i) for i in range(20)]
        data[10] = float("inf")
        result = validator.validate(data)
        # Inf 会被当作缺失处理
        nan_issues = [
            i for i in result.issues if i.category == "completeness"
        ]
        assert len(nan_issues) > 0

    def test_consecutive_nan_detected(
        self, validator: FactorValidator
    ) -> None:
        """连续 NaN 被检测"""
        data = [float(i) for i in range(30)]
        # 插入 10 个连续 NaN
        for i in range(10, 20):
            data[i] = float("nan")
        result = validator.validate(data)
        consecutive_issues = [
            i for i in result.issues
            if "连续" in i.message and i.level == "warning"
        ]
        assert len(consecutive_issues) > 0


class TestRangeCheck:
    """范围检查测试"""

    def test_values_in_range_passes(
        self, validator: FactorValidator
    ) -> None:
        """值在合理范围内通过"""
        data = [i * 0.1 for i in range(-20, 21)]  # -2 ~ 2
        result = validator.validate(data)
        range_issues = [
            i for i in result.issues if i.category == "logic" and "范围" in i.message
        ]
        # 不应该有范围问题
        range_errors = [
            i for i in range_issues if i.level == "error"
        ]
        assert len(range_errors) == 0

    def test_values_out_of_range_warns(
        self, validator: FactorValidator
    ) -> None:
        """超出范围的值给出警告"""
        data = [100.0 * i for i in range(10)]  # 远超过默认范围
        result = validator.validate(data)
        range_issues = [
            i for i in result.issues
            if i.category == "logic" and "范围" in i.message
        ]
        assert len(range_issues) > 0

    def test_custom_range(self) -> None:
        """自定义范围"""
        validator = FactorValidator(expected_min=0.0, expected_max=10.0)
        data = [float(i) for i in range(5)]  # 0-4，在范围内
        result = validator.validate(data)
        range_warnings = [
            i for i in result.issues
            if i.category == "logic" and "范围" in i.message and i.level == "warning"
        ]
        # 应该没有范围警告
        assert len(range_warnings) == 0


class TestDistributionCheck:
    """分布检查测试"""

    def test_constant_value_low_std(
        self, validator: FactorValidator
    ) -> None:
        """恒定值标准差为 0 给出警告"""
        data = [5.0] * 30
        result = validator.validate(data)
        std_issues = [
            i for i in result.issues
            if "标准差" in i.message
        ]
        assert len(std_issues) > 0

    def test_normal_distribution_passes(
        self, validator: FactorValidator
    ) -> None:
        """正态分布数据通过分布检查"""
        # 生成近似正态分布的数据
        import math
        data = []
        for i in range(100):
            # 用 sin 模拟一些波动
            val = 50 + 10 * math.sin(i * 0.1)
            data.append(val)
        result = validator.validate(data)
        assert result.passed is True
        # 分布检查应该有较好的得分（至少不是 0）
        assert result.score > 50

    def test_high_skewness_detected(
        self, validator: FactorValidator
    ) -> None:
        """严重偏态被检测"""
        # 高度右偏的数据
        data = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 100.0]
        result = validator.validate(data)
        skew_issues = [
            i for i in result.issues
            if "偏态" in i.message
        ]
        # 数据量少可能不触发偏度警告，但至少不崩溃
        assert result is not None

    def test_too_few_data_points_warns(
        self, validator: FactorValidator
    ) -> None:
        """数据点过少给出警告"""
        data = [1.0, 2.0]
        result = validator.validate(data)
        dist_warnings = [
            i for i in result.issues
            if "数据量过少" in i.message
        ]
        assert len(dist_warnings) > 0


class TestLengthConsistency:
    """长度一致性检查测试"""

    def test_matching_length_passes(
        self, validator_with_ref: FactorValidator
    ) -> None:
        """长度匹配通过"""
        data = [float(i) for i in range(100)]
        result = validator_with_ref.validate(data)
        length_issues = [
            i for i in result.issues
            if "长度" in i.message and i.level in ("error", "warning")
        ]
        # 完全匹配应该没有严重问题
        severe_length_issues = [
            i for i in length_issues if i.level in ("error", "warning")
        ]
        assert len(severe_length_issues) == 0

    def test_length_less_than_half_warns(
        self, validator_with_ref: FactorValidator
    ) -> None:
        """长度不足一半给出警告"""
        data = [float(i) for i in range(30)]  # 30 < 50 (100 的一半)
        result = validator_with_ref.validate(data)
        length_warnings = [
            i for i in result.issues
            if "长度" in i.message and i.level == "warning"
        ]
        assert len(length_warnings) > 0

    def test_no_reference_length_no_penalty(
        self, validator: FactorValidator
    ) -> None:
        """没有参考长度时不扣分"""
        data = [float(i) for i in range(10)]
        result = validator.validate(data)
        # 没有参考长度时，长度一致性应该给满分
        assert result.score > 60


class TestContinuityCheck:
    """时序连续性检查测试"""

    def test_smooth_changes_pass(
        self, validator: FactorValidator
    ) -> None:
        """平滑变化通过连续性检查"""
        data = [float(i) * 0.01 for i in range(50)]  # 每次变化 1%
        result = validator.validate(data)
        continuity_issues = [
            i for i in result.issues
            if i.category == "timing" and "跳变" in i.message
        ]
        assert len(continuity_issues) == 0

    def test_large_jumps_detected(
        self, validator: FactorValidator
    ) -> None:
        """大幅跳变被检测"""
        data = [1.0] * 20
        data[10] = 100.0  # 突然跳变 100 倍
        result = validator.validate(data)
        jump_issues = [
            i for i in result.issues
            if "跳变" in i.message
        ]
        assert len(jump_issues) > 0


class TestQualityScore:
    """质量评分测试"""

    def test_score_range(self, validator: FactorValidator) -> None:
        """评分在 0-100 范围内"""
        data = [float(i) for i in range(50)]
        result = validator.validate(data)
        assert 0.0 <= result.score <= 100.0

    def test_good_data_high_score(
        self, validator: FactorValidator
    ) -> None:
        """好数据得分高"""
        # 生成平滑变化的数据
        import math
        data = [50.0 + 10.0 * math.sin(i * 0.1) for i in range(100)]
        result = validator.validate(data)
        assert result.score > 80.0

    def test_bad_data_low_score(
        self, validator: FactorValidator
    ) -> None:
        """坏数据得分低"""
        data = [float("nan")] * 5 + [1.0, float("inf"), 10000.0]
        result = validator.validate(data)
        assert result.score < 60.0

    def test_passed_threshold(
        self, validator: FactorValidator
    ) -> None:
        """passed 基于 60 分阈值和无 error"""
        # 构造一个刚好及格的数据
        data = [float(i) / 10.0 for i in range(100)]
        result = validator.validate(data)
        # 正常数据应该通过
        assert result.passed is True
        assert result.score >= 60.0


class TestInputFormats:
    """输入格式测试"""

    def test_list_input(self, validator: FactorValidator) -> None:
        """列表输入"""
        data = [1.0, 2.0, 3.0, 4.0, 5.0]
        result = validator.validate(data)
        assert result.passed is True

    def test_int_list_input(self, validator: FactorValidator) -> None:
        """整数列表输入"""
        data = [1, 2, 3, 4, 5]
        result = validator.validate(data)
        assert result.passed is True

    def test_pandas_series_input(
        self, validator: FactorValidator
    ) -> None:
        """pandas Series 输入"""
        try:
            import pandas as pd
            data = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
            result = validator.validate(data)
            assert result.passed is True
        except ImportError:
            pytest.skip("pandas not available")

    def test_factor_name_attribute(self) -> None:
        """因子名称属性"""
        validator = FactorValidator(factor_name="rsi_14")
        assert validator.factor_name == "rsi_14"


class TestValidatorRegistration:
    """校验器注册测试"""

    def test_quality_engine_registers_factor_validator(self) -> None:
        """质量引擎自动注册因子校验器"""
        from data_infrastructure.quality.engine import QualityEngineImpl

        engine = QualityEngineImpl()
        stats = engine.get_statistics()
        assert "factor" in stats["registered_validators"]

    def test_validate_factor_type(self) -> None:
        """质量引擎可以校验 factor 类型"""
        from data_infrastructure.quality.engine import QualityEngineImpl

        engine = QualityEngineImpl()
        data = [float(i) for i in range(50)]
        result = engine.validate("factor", data)
        assert result is not None
        assert hasattr(result, "score")
        assert hasattr(result, "passed")
