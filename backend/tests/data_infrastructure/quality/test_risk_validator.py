"""风控数据质量校验器测试。

覆盖 risk_validator.py 的四层校验：
1. RiskCompletenessValidator — 完整性（None / 非 dict / 空 dict / metrics 缺字段 / drawdown 缺 max_drawdown）
2. RiskFormatValidator — 格式（数值字段类型、breach bool、reason str、exposures dict）
3. RiskLogicValidator — 逻辑（max_drawdown ∈ [0,1]、volatility 非负、比率合理范围、exposures 占比之和）
4. RiskOutlierValidator — 异常值（volatility 极端高 / 极端回撤深度 / 单一类别极端集中）
5. register_risk_validators — 引擎集成

支持 3 种数据形态：
- metrics: 风险指标（Sharpe/Sortino/Calmar/MaxDD/Volatility/TotalReturn）
- concentration: 集中度检查（breach/reason/exposures，asset_id 含 "concentration"）
- drawdown: 回撤检查（breach/reason/max_drawdown，asset_id 含 "drawdown"）
"""
from __future__ import annotations

from typing import Any, Dict

import pytest

from data_infrastructure.quality.engine import QualityEngineImpl, QualityLevel
from data_infrastructure.quality.validators.risk_validator import (
    RiskCompletenessValidator,
    RiskFormatValidator,
    RiskLogicValidator,
    RiskOutlierValidator,
    register_risk_validators,
)


# ---------------------------------------------------------------------------
# 数据构造工具
# ---------------------------------------------------------------------------

def _make_valid_metrics() -> Dict[str, Any]:
    """构造合法风险指标。"""
    return {
        "sharpe_ratio": 1.5,
        "sortino_ratio": 1.8,
        "max_drawdown": -0.15,  # 负值表示 15% 回撤
        "calmar_ratio": 1.2,
        "volatility": 0.20,
        "total_return": 0.30,
    }


def _make_valid_concentration() -> Dict[str, Any]:
    """构造合法集中度检查结果（asset_id 含 'concentration'）。"""
    return {
        "breach": False,
        "reason": "OK",
        "exposures": {"科技": 0.4, "金融": 0.3, "消费": 0.3},
    }


def _make_valid_drawdown() -> Dict[str, Any]:
    """构造合法回撤检查结果（asset_id 含 'drawdown'）。"""
    return {
        "breach": False,
        "reason": "未超阈值",
        "max_drawdown": 0.15,  # 正值（controller.last_max_drawdown = abs）
    }


# ---------------------------------------------------------------------------
# 第一层：RiskCompletenessValidator
# ---------------------------------------------------------------------------

class TestRiskCompletenessValidator:
    """完整性校验测试。"""

    @pytest.fixture(autouse=True)
    def setup_validator(self) -> None:
        self.validator = RiskCompletenessValidator()

    def test_none_data_returns_error(self) -> None:
        """None 数据返回 ERROR。"""
        issues = self.validator(None, "risk:metrics")
        assert len(issues) == 1
        assert issues[0].level == QualityLevel.ERROR
        assert "为空" in issues[0].message

    def test_non_dict_returns_error(self) -> None:
        """非 dict 类型返回 ERROR。"""
        issues = self.validator([1, 2, 3], "risk:metrics")
        assert len(issues) == 1
        assert issues[0].level == QualityLevel.ERROR
        assert "应为 dict" in issues[0].message

    def test_empty_dict_returns_warning(self) -> None:
        """空 dict 返回 WARNING。"""
        issues = self.validator({}, "risk:metrics")
        assert len(issues) == 1
        assert issues[0].level == QualityLevel.WARNING
        assert "为空" in issues[0].message

    def test_metrics_missing_required_keys(self) -> None:
        """metrics 缺必备字段返回 ERROR。"""
        # 含 sharpe_ratio 但缺其他 5 个字段
        data = {"sharpe_ratio": 1.5}
        issues = self.validator(data, "risk:metrics")
        assert any(
            i.level == QualityLevel.ERROR and "metrics 缺失字段" in i.message for i in issues
        )

    def test_metrics_with_volatility_missing_keys(self) -> None:
        """含 volatility 字段也进入 metrics 分支。"""
        data = {"volatility": 0.2}
        issues = self.validator(data, "risk:metrics")
        assert any(
            i.level == QualityLevel.ERROR and "metrics 缺失字段" in i.message for i in issues
        )

    def test_concentration_missing_exposures(self) -> None:
        """concentration 形态缺 exposures 字段返回 WARNING。"""
        data = {"breach": False, "reason": "OK"}  # 缺 exposures
        issues = self.validator(data, "risk:concentration:check")
        assert any(
            i.level == QualityLevel.WARNING
            and "concentration 结果缺少 exposures" in i.message
            for i in issues
        )

    def test_drawdown_missing_max_drawdown(self) -> None:
        """drawdown 形态缺 max_drawdown 字段返回 WARNING。"""
        data = {"breach": False, "reason": "OK"}  # 缺 max_drawdown
        issues = self.validator(data, "risk:drawdown:check")
        assert any(
            i.level == QualityLevel.WARNING
            and "drawdown 结果缺少 max_drawdown" in i.message
            for i in issues
        )

    def test_breach_form_missing_required_keys(self) -> None:
        """breach 形态缺必备字段返回 ERROR。"""
        data = {"breach": True}  # 缺 reason
        issues = self.validator(data, "risk:drawdown:check")
        assert any(
            i.level == QualityLevel.ERROR and "检查结果缺失字段" in i.message for i in issues
        )

    def test_unknown_form_returns_warning(self) -> None:
        """未知形态返回 WARNING。"""
        data = {"unknown_field": 1, "other": 2}
        issues = self.validator(data, "risk:unknown")
        assert any(
            i.level == QualityLevel.WARNING and "形态未知" in i.message for i in issues
        )

    def test_valid_metrics_no_issues(self) -> None:
        """合法 metrics 无 issue。"""
        issues = self.validator(_make_valid_metrics(), "risk:metrics")
        assert len(issues) == 0

    def test_valid_concentration_no_issues(self) -> None:
        """合法 concentration 无 issue。"""
        issues = self.validator(
            _make_valid_concentration(), "risk:concentration:check"
        )
        assert len(issues) == 0

    def test_valid_drawdown_no_issues(self) -> None:
        """合法 drawdown 无 issue。"""
        issues = self.validator(_make_valid_drawdown(), "risk:drawdown:check")
        assert len(issues) == 0


# ---------------------------------------------------------------------------
# 第二层：RiskFormatValidator
# ---------------------------------------------------------------------------

class TestRiskFormatValidator:
    """格式校验测试。"""

    @pytest.fixture(autouse=True)
    def setup_validator(self) -> None:
        self.validator = RiskFormatValidator()

    def test_metrics_field_is_bool(self) -> None:
        """数值字段为 bool 视为类型错误（ERROR）。"""
        data = _make_valid_metrics()
        data["sharpe_ratio"] = True
        issues = self.validator(data, "risk:metrics")
        assert any(
            i.level == QualityLevel.ERROR
            and i.column == "sharpe_ratio"
            and "bool" in i.message
            for i in issues
        )

    def test_metrics_field_is_str(self) -> None:
        """数值字段为 str 视为类型错误（ERROR）。"""
        data = _make_valid_metrics()
        data["volatility"] = "0.2"
        issues = self.validator(data, "risk:metrics")
        assert any(
            i.level == QualityLevel.ERROR
            and i.column == "volatility"
            and "类型错误" in i.message
            for i in issues
        )

    def test_breach_not_bool_returns_warning(self) -> None:
        """breach 非 bool 返回 WARNING。"""
        data = _make_valid_concentration()
        data["breach"] = "yes"
        issues = self.validator(data, "risk:concentration:check")
        assert any(
            i.level == QualityLevel.WARNING
            and i.column == "breach"
            and "应为 bool" in i.message
            for i in issues
        )

    def test_reason_not_str_returns_warning(self) -> None:
        """reason 非 str 返回 WARNING。"""
        data = _make_valid_concentration()
        data["reason"] = 123
        issues = self.validator(data, "risk:concentration:check")
        assert any(
            i.level == QualityLevel.WARNING
            and i.column == "reason"
            and "应为 str" in i.message
            for i in issues
        )

    def test_exposures_not_dict_returns_warning(self) -> None:
        """exposures 非 dict 返回 WARNING。"""
        data = _make_valid_concentration()
        data["exposures"] = ["a", "b", "c"]
        issues = self.validator(data, "risk:concentration:check")
        assert any(
            i.level == QualityLevel.WARNING
            and i.column == "exposures"
            and "应为 dict" in i.message
            for i in issues
        )

    def test_valid_metrics_no_issues(self) -> None:
        """合法 metrics 无格式 issue。"""
        issues = self.validator(_make_valid_metrics(), "risk:metrics")
        assert len(issues) == 0

    def test_valid_concentration_no_issues(self) -> None:
        """合法 concentration 无格式 issue。"""
        issues = self.validator(
            _make_valid_concentration(), "risk:concentration:check"
        )
        assert len(issues) == 0

    def test_non_dict_returns_no_issues(self) -> None:
        """非 dict 数据不报格式 issue（已在完整性层报 ERROR）。"""
        issues = self.validator([1, 2, 3], "risk:metrics")
        assert len(issues) == 0

    def test_metrics_field_int_allowed(self) -> None:
        """数值字段为 int（非 bool）合法。"""
        data = _make_valid_metrics()
        data["sharpe_ratio"] = 1  # int 也合法
        issues = self.validator(data, "risk:metrics")
        assert not any(i.column == "sharpe_ratio" for i in issues)


# ---------------------------------------------------------------------------
# 第三层：RiskLogicValidator
# ---------------------------------------------------------------------------

class TestRiskLogicValidator:
    """逻辑校验测试。"""

    @pytest.fixture(autouse=True)
    def setup_validator(self) -> None:
        self.validator = RiskLogicValidator()

    def test_max_drawdown_out_of_range_returns_error(self) -> None:
        """max_drawdown 绝对值 > 1 返回 ERROR。"""
        data = _make_valid_metrics()
        data["max_drawdown"] = -1.5
        issues = self.validator(data, "risk:metrics")
        assert any(
            i.level == QualityLevel.ERROR
            and i.column == "max_drawdown"
            and "超出 [0,1]" in i.message
            for i in issues
        )

    def test_max_drawdown_positive_out_of_range(self) -> None:
        """正值 max_drawdown > 1 也返回 ERROR。"""
        data = _make_valid_drawdown()
        data["max_drawdown"] = 1.5
        issues = self.validator(data, "risk:drawdown:check")
        assert any(
            i.level == QualityLevel.ERROR
            and i.column == "max_drawdown"
            and "超出 [0,1]" in i.message
            for i in issues
        )

    def test_max_drawdown_large_but_in_range_returns_warning(self) -> None:
        """max_drawdown 绝对值 > 0.5 但 <= 1 返回 WARNING。"""
        data = _make_valid_metrics()
        data["max_drawdown"] = -0.6
        issues = self.validator(data, "risk:metrics")
        assert any(
            i.level == QualityLevel.WARNING
            and i.column == "max_drawdown"
            and ">50%" in i.message
            for i in issues
        )

    def test_max_drawdown_normal_no_issue(self) -> None:
        """max_drawdown 在正常区间无 issue。"""
        data = _make_valid_metrics()
        data["max_drawdown"] = -0.15
        issues = self.validator(data, "risk:metrics")
        assert not any(i.column == "max_drawdown" for i in issues)

    def test_negative_volatility_returns_error(self) -> None:
        """volatility 为负数返回 ERROR。"""
        data = _make_valid_metrics()
        data["volatility"] = -0.2
        issues = self.validator(data, "risk:metrics")
        assert any(
            i.level == QualityLevel.ERROR
            and i.column == "volatility"
            and "为负数" in i.message
            for i in issues
        )

    def test_sharpe_ratio_extreme_returns_warning(self) -> None:
        """sharpe_ratio 绝对值 > 10 触发异常值 WARNING。"""
        data = _make_valid_metrics()
        data["sharpe_ratio"] = 15.0
        issues = self.validator(data, "risk:metrics")
        assert any(
            i.level == QualityLevel.WARNING
            and i.column == "sharpe_ratio"
            and "极端值" in i.message
            for i in issues
        )

    def test_sortino_ratio_extreme_returns_warning(self) -> None:
        """sortino_ratio 绝对值 > 10 触发异常值 WARNING。"""
        data = _make_valid_metrics()
        data["sortino_ratio"] = -20.0
        issues = self.validator(data, "risk:metrics")
        assert any(
            i.level == QualityLevel.WARNING
            and i.column == "sortino_ratio"
            and "极端值" in i.message
            for i in issues
        )

    def test_calmar_ratio_extreme_returns_warning(self) -> None:
        """calmar_ratio 绝对值 > 10 触发异常值 WARNING。"""
        data = _make_valid_metrics()
        data["calmar_ratio"] = 50.0
        issues = self.validator(data, "risk:metrics")
        assert any(
            i.level == QualityLevel.WARNING
            and i.column == "calmar_ratio"
            for i in issues
        )

    def test_total_return_extreme_returns_warning(self) -> None:
        """total_return 绝对值 > 5 触发异常值 WARNING。"""
        data = _make_valid_metrics()
        data["total_return"] = 6.0
        issues = self.validator(data, "risk:metrics")
        assert any(
            i.level == QualityLevel.WARNING
            and i.column == "total_return"
            for i in issues
        )

    def test_exposures_sum_deviation_returns_warning(self) -> None:
        """exposures 占比之和偏离 1.0 超过 5% 返回 WARNING。"""
        data = _make_valid_concentration()
        # 总和 0.5，偏离 1.0 共 0.5 > 5%
        data["exposures"] = {"科技": 0.3, "金融": 0.2}
        issues = self.validator(data, "risk:concentration:check")
        assert any(
            i.level == QualityLevel.WARNING
            and i.column == "exposures"
            and "偏离 1.0" in i.message
            for i in issues
        )

    def test_exposures_sum_within_tolerance_no_issue(self) -> None:
        """exposures 占比之和 ≈ 1.0（容差 5%）无 issue。"""
        data = _make_valid_concentration()
        data["exposures"] = {"科技": 0.4, "金融": 0.3, "消费": 0.3}  # 总和 1.0
        issues = self.validator(data, "risk:concentration:check")
        assert not any(
            i.column == "exposures" and "偏离 1.0" in i.message for i in issues
        )

    def test_non_dict_returns_no_issues(self) -> None:
        """非 dict 数据不报逻辑 issue。"""
        issues = self.validator([1, 2, 3], "risk:metrics")
        assert len(issues) == 0

    def test_max_drawdown_bool_skipped(self) -> None:
        """max_drawdown 为 bool 时跳过校验（bool 是 int 子类，需特殊处理）。"""
        data = _make_valid_metrics()
        data["max_drawdown"] = True
        issues = self.validator(data, "risk:metrics")
        # bool 不视为数值，跳过
        assert not any(
            i.column == "max_drawdown" and "超出 [0,1]" in i.message for i in issues
        )


# ---------------------------------------------------------------------------
# 第四层：RiskOutlierValidator
# ---------------------------------------------------------------------------

class TestRiskOutlierValidator:
    """异常值检测测试。"""

    @pytest.fixture(autouse=True)
    def setup_validator(self) -> None:
        self.validator = RiskOutlierValidator()

    def test_volatility_extreme_high_returns_warning(self) -> None:
        """volatility > 1.0 触发极端高 WARNING。"""
        data = _make_valid_metrics()
        data["volatility"] = 1.5
        issues = self.validator(data, "risk:metrics")
        assert any(
            i.level == QualityLevel.WARNING
            and i.column == "volatility"
            and "极端高" in i.message
            for i in issues
        )

    def test_volatility_at_threshold_no_warning(self) -> None:
        """volatility <= 1.0 不触发极端高 WARNING。"""
        data = _make_valid_metrics()
        data["volatility"] = 1.0  # 等于阈值，不触发（> 才触发）
        issues = self.validator(data, "risk:metrics")
        assert not any(
            i.column == "volatility" and "极端高" in i.message for i in issues
        )

    def test_extreme_drawdown_depth_returns_warning(self) -> None:
        """abs(max_drawdown) > 0.7 触发极端回撤深度 WARNING。"""
        data = _make_valid_metrics()
        data["max_drawdown"] = -0.85
        issues = self.validator(data, "risk:metrics")
        assert any(
            i.level == QualityLevel.WARNING
            and i.column == "max_drawdown"
            and "极端回撤深度" in i.message
            for i in issues
        )

    def test_extreme_drawdown_positive_value(self) -> None:
        """正值 max_drawdown > 0.7 也触发极端回撤深度 WARNING。"""
        data = _make_valid_drawdown()
        data["max_drawdown"] = 0.8
        issues = self.validator(data, "risk:drawdown:check")
        assert any(
            i.level == QualityLevel.WARNING
            and i.column == "max_drawdown"
            and "极端回撤深度" in i.message
            for i in issues
        )

    def test_single_exposure_extreme_returns_warning(self) -> None:
        """exposure 单值 > 0.5 触发极端集中 WARNING。"""
        data = _make_valid_concentration()
        data["exposures"] = {"科技": 0.7, "金融": 0.3}  # 科技 > 50%
        issues = self.validator(data, "risk:concentration:check")
        assert any(
            i.level == QualityLevel.WARNING
            and i.column == "exposures"
            and "极端集中" in i.message
            for i in issues
        )

    def test_multiple_extreme_exposures(self) -> None:
        """多个类别都极端集中也能检测到。"""
        data = _make_valid_concentration()
        data["exposures"] = {"A": 0.6, "B": 0.7}  # 两个都 > 50%
        issues = self.validator(data, "risk:concentration:check")
        assert any(
            "极端集中" in i.message for i in issues
        )

    def test_exposure_at_threshold_no_warning(self) -> None:
        """exposure 单值 = 0.5 不触发（> 才触发）。"""
        data = _make_valid_concentration()
        data["exposures"] = {"科技": 0.5, "金融": 0.5}
        issues = self.validator(data, "risk:concentration:check")
        assert not any("极端集中" in i.message for i in issues)

    def test_non_dict_returns_no_issues(self) -> None:
        """非 dict 数据不报异常值 issue。"""
        issues = self.validator([1, 2, 3], "risk:metrics")
        assert len(issues) == 0

    def test_empty_exposures_no_issues(self) -> None:
        """空 exposures 不报异常值 issue。"""
        data = _make_valid_concentration()
        data["exposures"] = {}
        issues = self.validator(data, "risk:concentration:check")
        assert not any("极端集中" in i.message for i in issues)

    def test_volatility_bool_skipped(self) -> None:
        """volatility 为 bool 时跳过（不视为数值）。"""
        data = _make_valid_metrics()
        data["volatility"] = True
        issues = self.validator(data, "risk:metrics")
        assert not any(
            i.column == "volatility" and "极端高" in i.message for i in issues
        )

    def test_normal_data_no_outlier_issues(self) -> None:
        """正常数据无异常值 issue。"""
        issues = self.validator(_make_valid_metrics(), "risk:metrics")
        assert len(issues) == 0

        issues = self.validator(
            _make_valid_concentration(), "risk:concentration:check"
        )
        assert len(issues) == 0


# ---------------------------------------------------------------------------
# register_risk_validators + 引擎集成
# ---------------------------------------------------------------------------

class TestRegisterRiskValidators:
    """register_risk_validators 注册函数 + 引擎集成测试。"""

    def test_register_all_four_validators(self) -> None:
        """register_risk_validators 注册 4 个校验器到 risk 类型。"""
        engine = QualityEngineImpl()
        register_risk_validators(engine)
        coverage = engine.get_quality_coverage()
        assert coverage.get("risk") == 4

    def test_engine_valid_metrics_pass(self) -> None:
        """合法 metrics 通过质量引擎校验，score=100。"""
        engine = QualityEngineImpl()
        register_risk_validators(engine)
        result = engine.validate("risk:metrics", "risk", _make_valid_metrics())
        assert result.passed
        assert result.score == 100.0

    def test_engine_invalid_max_drawdown_fails(self) -> None:
        """max_drawdown 超范围（ERROR）导致不通过。

        max_drawdown=-1.5 同时触发：
        - LogicValidator: 超出 [0,1] ERROR
        - OutlierValidator: 极端回撤深度 WARNING
        评分 = 100 - 1*20 - 1*5 = 75
        """
        engine = QualityEngineImpl()
        register_risk_validators(engine)
        data = _make_valid_metrics()
        data["max_drawdown"] = -1.5
        result = engine.validate("risk:metrics", "risk", data)
        assert not result.passed
        assert result.has_errors
        # 1 ERROR + 1 WARNING → 100 - 20 - 5 = 75
        assert result.score == 75.0

    def test_engine_negative_volatility_fails(self) -> None:
        """volatility 为负数（ERROR）导致不通过。"""
        engine = QualityEngineImpl()
        register_risk_validators(engine)
        data = _make_valid_metrics()
        data["volatility"] = -0.1
        result = engine.validate("risk:metrics", "risk", data)
        assert not result.passed
        assert result.has_errors

    def test_engine_metrics_field_str_fails(self) -> None:
        """metrics 数值字段为 str（ERROR）导致不通过。"""
        engine = QualityEngineImpl()
        register_risk_validators(engine)
        data = _make_valid_metrics()
        data["sharpe_ratio"] = "high"
        result = engine.validate("risk:metrics", "risk", data)
        assert not result.passed

    def test_engine_warning_does_not_fail(self) -> None:
        """WARNING 级别（极端值 / 大回撤）不导致不通过。"""
        engine = QualityEngineImpl()
        register_risk_validators(engine)
        data = _make_valid_metrics()
        data["sharpe_ratio"] = 15.0  # 触发极端值 WARNING
        data["volatility"] = 1.5  # 触发极端高 WARNING
        result = engine.validate("risk:metrics", "risk", data)
        # 仅 WARNING，仍通过
        assert result.passed
        assert result.score < 100.0
        assert not result.has_errors

    def test_engine_concentration_passes(self) -> None:
        """合法 concentration 通过校验。"""
        engine = QualityEngineImpl()
        register_risk_validators(engine)
        result = engine.validate(
            "risk:concentration:check", "risk", _make_valid_concentration()
        )
        assert result.passed
        assert result.score == 100.0

    def test_engine_drawdown_passes(self) -> None:
        """合法 drawdown 通过校验。"""
        engine = QualityEngineImpl()
        register_risk_validators(engine)
        result = engine.validate(
            "risk:drawdown:check", "risk", _make_valid_drawdown()
        )
        assert result.passed
        assert result.score == 100.0

    def test_engine_score_cached(self) -> None:
        """质量引擎缓存最近评分。"""
        engine = QualityEngineImpl()
        register_risk_validators(engine)
        engine.validate("risk:metrics", "risk", _make_valid_metrics())
        cached = engine.get_quality_score("risk:metrics")
        assert cached is not None
        assert cached == 100.0

    def test_engine_none_data_fails(self) -> None:
        """None 数据导致不通过。"""
        engine = QualityEngineImpl()
        register_risk_validators(engine)
        result = engine.validate("risk:metrics", "risk", None)
        assert not result.passed
        assert result.has_errors
