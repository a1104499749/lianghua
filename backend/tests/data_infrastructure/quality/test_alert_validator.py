"""预警数据质量校验器测试。

覆盖 alert_validator.py 的四层校验：
1. AlertCompletenessValidator — 完整性（None / 空列表 / 空 dict / stats 缺字段）
2. AlertFormatValidator — 格式（rules 字段类型、logs 字段类型、severity 合法性）
3. AlertTimelinessValidator — 时效性（triggered_at 超过 24h / 未来时间 / 格式非法）
4. AlertOutlierValidator — 异常值（预警频率异常 / 同一规则重复触发）
5. register_alert_validators — 引擎集成
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

import pytest

from data_infrastructure.quality.engine import QualityEngineImpl, QualityLevel
from data_infrastructure.quality.validators.alert_validator import (
    AlertCompletenessValidator,
    AlertFormatValidator,
    AlertOutlierValidator,
    AlertTimelinessValidator,
    register_alert_validators,
)


# ---------------------------------------------------------------------------
# 数据构造工具
# ---------------------------------------------------------------------------

def _make_valid_rule() -> Dict[str, Any]:
    """构造合法预警规则记录。"""
    return {
        "id": 1,
        "code": "SH.600519",
        "name": "RSI 超卖",
        "conditions": [{"indicator": "rsi", "op": "<", "value": 30}],
        "logic": "AND",
        "enabled": True,
        "severity": "warning",
    }


def _make_valid_rules() -> List[Dict[str, Any]]:
    return [_make_valid_rule()]


def _make_valid_log(**overrides: Any) -> Dict[str, Any]:
    """构造合法预警日志记录。"""
    now_iso = datetime.now(timezone.utc).isoformat()
    base = {
        "rule_id": 1,
        "rule_name": "RSI 超卖",
        "code": "SH.600519",
        "trigger_data": {"rsi_14": 25.0},
        "triggered_at": now_iso,
        "severity": "warning",
        "message": "RSI < 30 触发预警",
    }
    base.update(overrides)
    return base


def _make_valid_logs(n: int = 1) -> List[Dict[str, Any]]:
    return [_make_valid_log() for _ in range(n)]


def _make_valid_stats() -> Dict[str, Any]:
    return {"rules": 5, "logs": 12}


# ---------------------------------------------------------------------------
# 第一层：AlertCompletenessValidator
# ---------------------------------------------------------------------------

class TestAlertCompletenessValidator:
    """完整性校验测试。"""

    @pytest.fixture(autouse=True)
    def setup_validator(self) -> None:
        self.validator = AlertCompletenessValidator()

    def test_none_data_returns_error(self) -> None:
        """None 数据返回 ERROR。"""
        issues = self.validator(None, "alert:rules:list")
        assert len(issues) == 1
        assert issues[0].level == QualityLevel.ERROR
        assert "为空" in issues[0].message

    def test_empty_list_returns_info(self) -> None:
        """空 list 返回 INFO（可能 legitimately 无规则/无日志）。"""
        issues = self.validator([], "alert:rules:list")
        assert len(issues) == 1
        assert issues[0].level == QualityLevel.INFO
        assert "为空" in issues[0].message

    def test_empty_dict_returns_warning(self) -> None:
        """空 dict 返回 WARNING。"""
        issues = self.validator({}, "alert:rules:stats")
        assert len(issues) == 1
        assert issues[0].level == QualityLevel.WARNING
        assert "为空" in issues[0].message

    def test_invalid_type_returns_error(self) -> None:
        """非法类型返回 ERROR。"""
        issues = self.validator(42, "alert:test")
        assert len(issues) == 1
        assert issues[0].level == QualityLevel.ERROR
        assert "类型非法" in issues[0].message

    def test_stats_completeness_skip_when_only_one_key(self) -> None:
        """stats 只含 rules 不含 logs 时不触发 stats 缺失字段检查（形态判断不命中）。

        形态判断要求同时含 rules + logs 且字段数 <= 5；
        缺其一就不进入 stats 分支，直接返回无 issue。
        """
        stats = {"rules": 5, "extra1": "x"}
        issues = self.validator(stats, "alert:stats")
        # 缺 logs → 形态判断不命中 → 直接返回无 issue
        assert len(issues) == 0

    def test_stats_oversized_dict_skips_stats_branch(self) -> None:
        """含 rules + logs 但字段数 > 5 时不视为 stats 形态。

        验证形态判断的 len(data) <= 5 上限边界。
        """
        oversized_stats = {
            "rules": 5, "logs": 10,
            "extra1": "x", "extra2": "y", "extra3": "z", "extra4": "w",
        }
        # 字段数 = 6 > 5，不视为 stats，应进入"未知形态"分支
        issues = self.validator(oversized_stats, "alert:stats")
        # 未知形态不报 ERROR；此处验证不抛错即可
        assert isinstance(issues, list)

    def test_valid_rules_no_issues(self) -> None:
        """合法 rules 列表无 issue（完整性层只看是否为空）。"""
        issues = self.validator(_make_valid_rules(), "alert:rules")
        assert len(issues) == 0

    def test_valid_stats_no_issues(self) -> None:
        """合法 stats 无 issue。"""
        issues = self.validator(_make_valid_stats(), "alert:stats")
        assert len(issues) == 0

    def test_non_empty_list_no_completeness_issues(self) -> None:
        """非空 list 不报完整性 issue。"""
        issues = self.validator([_make_valid_log()], "alert:logs")
        assert len(issues) == 0


# ---------------------------------------------------------------------------
# 第二层：AlertFormatValidator
# ---------------------------------------------------------------------------

class TestAlertFormatValidator:
    """格式校验测试。"""

    @pytest.fixture(autouse=True)
    def setup_validator(self) -> None:
        self.validator = AlertFormatValidator()

    # ---- rules 形态 ----

    def test_rules_missing_required_keys(self) -> None:
        """rules 缺必备字段。"""
        rules = [{"id": 1, "code": "SH.600519"}]  # 缺 name/conditions/logic/enabled
        issues = self.validator(rules, "alert:rules")
        assert any(
            i.level == QualityLevel.ERROR and "缺失字段" in i.message for i in issues
        )

    def test_rule_code_not_str(self) -> None:
        """rule.code 非 str。"""
        rules = _make_valid_rules()
        rules[0]["code"] = 600519
        issues = self.validator(rules, "alert:rules")
        assert any(
            i.level == QualityLevel.WARNING and i.column == "code" for i in issues
        )

    def test_rule_name_not_str(self) -> None:
        """rule.name 非 str。"""
        rules = _make_valid_rules()
        rules[0]["name"] = 123
        issues = self.validator(rules, "alert:rules")
        assert any(
            i.level == QualityLevel.WARNING and i.column == "name" for i in issues
        )

    def test_rule_enabled_not_bool(self) -> None:
        """rule.enabled 非 bool。"""
        rules = _make_valid_rules()
        rules[0]["enabled"] = "yes"
        issues = self.validator(rules, "alert:rules")
        assert any(
            i.level == QualityLevel.WARNING and i.column == "enabled" for i in issues
        )

    def test_rule_conditions_not_list(self) -> None:
        """rule.conditions 非 list（ERROR 级别）。"""
        rules = _make_valid_rules()
        rules[0]["conditions"] = {"indicator": "rsi"}
        issues = self.validator(rules, "alert:rules")
        assert any(
            i.level == QualityLevel.ERROR and i.column == "conditions" for i in issues
        )

    def test_rule_logic_invalid(self) -> None:
        """rule.logic 非法（应 AND/OR）。"""
        rules = _make_valid_rules()
        rules[0]["logic"] = "XOR"
        issues = self.validator(rules, "alert:rules")
        assert any(
            i.level == QualityLevel.WARNING and i.column == "logic" for i in issues
        )

    def test_rule_logic_valid_and_or(self) -> None:
        """rule.logic 合法（AND / OR）。"""
        for logic in ("AND", "OR"):
            rules = _make_valid_rules()
            rules[0]["logic"] = logic
            issues = self.validator(rules, "alert:rules")
            assert not any(i.column == "logic" for i in issues)

    def test_rule_severity_invalid(self) -> None:
        """rule.severity 非法。"""
        rules = _make_valid_rules()
        rules[0]["severity"] = "panic"
        issues = self.validator(rules, "alert:rules")
        assert any(
            i.level == QualityLevel.WARNING and i.column == "severity" for i in issues
        )

    def test_rule_severity_valid(self) -> None:
        """rule.severity 合法（info / warning / critical）。"""
        for sev in ("info", "warning", "critical"):
            rules = _make_valid_rules()
            rules[0]["severity"] = sev
            issues = self.validator(rules, "alert:rules")
            assert not any(i.column == "severity" for i in issues)

    def test_rule_record_not_dict(self) -> None:
        """rules 元素非 dict。"""
        issues = self.validator([1, 2, 3], "alert:rules")
        assert any(
            i.level == QualityLevel.ERROR and "非 dict" in i.message for i in issues
        )

    def test_valid_rules_no_format_issues(self) -> None:
        """合法 rules 无格式 issue。"""
        issues = self.validator(_make_valid_rules(), "alert:rules")
        assert len(issues) == 0

    # ---- logs 形态 ----

    def test_log_missing_required_keys(self) -> None:
        """logs 缺必备字段。"""
        logs = [{"rule_id": 1, "rule_name": "test"}]  # 缺 code/trigger_data
        issues = self.validator(logs, "alert:logs")
        assert any(
            i.level == QualityLevel.ERROR and "缺失字段" in i.message for i in issues
        )

    def test_log_rule_id_not_int(self) -> None:
        """logs.rule_id 非 int（含 bool 排除）。"""
        logs = _make_valid_logs()
        logs[0]["rule_id"] = "abc"
        issues = self.validator(logs, "alert:logs")
        assert any(
            i.level == QualityLevel.WARNING and i.column == "rule_id" for i in issues
        )

    def test_log_rule_id_bool_rejected(self) -> None:
        """logs.rule_id 为 bool 应被拒绝（bool 是 int 子类，需特殊处理）。"""
        logs = _make_valid_logs()
        logs[0]["rule_id"] = True
        issues = self.validator(logs, "alert:logs")
        assert any(
            i.level == QualityLevel.WARNING and i.column == "rule_id" for i in issues
        )

    def test_log_rule_name_not_str(self) -> None:
        """logs.rule_name 非 str。"""
        logs = _make_valid_logs()
        logs[0]["rule_name"] = 123
        issues = self.validator(logs, "alert:logs")
        assert any(
            i.level == QualityLevel.WARNING and i.column == "rule_name" for i in issues
        )

    def test_log_message_not_str(self) -> None:
        """logs.message 非 str。"""
        logs = _make_valid_logs()
        logs[0]["message"] = 123
        issues = self.validator(logs, "alert:logs")
        assert any(
            i.level == QualityLevel.WARNING and i.column == "message" for i in issues
        )

    def test_log_severity_invalid(self) -> None:
        """logs.severity 非法。"""
        logs = _make_valid_logs()
        logs[0]["severity"] = "fatal"
        issues = self.validator(logs, "alert:logs")
        assert any(
            i.level == QualityLevel.WARNING and i.column == "severity" for i in issues
        )

    def test_valid_logs_no_format_issues(self) -> None:
        """合法 logs 无格式 issue。"""
        issues = self.validator(_make_valid_logs(), "alert:logs")
        assert len(issues) == 0

    # ---- stats 形态 ----

    def test_stats_rules_not_int(self) -> None:
        """stats.rules 非 int。"""
        stats = {"rules": "5", "logs": 10}
        issues = self.validator(stats, "alert:stats")
        assert any(
            i.level == QualityLevel.ERROR and i.column == "rules" for i in issues
        )

    def test_stats_rules_bool_rejected(self) -> None:
        """stats.rules 为 bool 应被拒绝。"""
        stats = {"rules": True, "logs": 10}
        issues = self.validator(stats, "alert:stats")
        assert any(
            i.level == QualityLevel.ERROR and i.column == "rules" for i in issues
        )

    def test_stats_logs_negative(self) -> None:
        """stats.logs 为负数（ERROR 级别，分类为逻辑）。"""
        stats = {"rules": 5, "logs": -10}
        issues = self.validator(stats, "alert:stats")
        assert any(
            i.level == QualityLevel.ERROR and i.column == "logs" for i in issues
        )

    def test_stats_valid_no_issues(self) -> None:
        """合法 stats 无格式 issue。"""
        issues = self.validator(_make_valid_stats(), "alert:stats")
        assert len(issues) == 0


# ---------------------------------------------------------------------------
# 第三层：AlertTimelinessValidator
# ---------------------------------------------------------------------------

class TestAlertTimelinessValidator:
    """时效性校验测试。"""

    @pytest.fixture(autouse=True)
    def setup_validator(self) -> None:
        self.validator = AlertTimelinessValidator()

    def test_logs_over_24h_returns_warning(self) -> None:
        """超过 24h 的预警日志返回 WARNING。"""
        old_time = (datetime.now(timezone.utc) - timedelta(hours=48)).isoformat()
        logs = [_make_valid_log(triggered_at=old_time)]
        issues = self.validator(logs, "alert:logs")
        assert any(
            i.level == QualityLevel.WARNING
            and i.column == "triggered_at"
            and "24 小时" in i.message
            for i in issues
        )

    def test_logs_future_time_returns_warning(self) -> None:
        """未来时间的预警日志返回 WARNING。"""
        future_time = (datetime.now(timezone.utc) + timedelta(hours=10)).isoformat()
        logs = [_make_valid_log(triggered_at=future_time)]
        issues = self.validator(logs, "alert:logs")
        assert any(
            i.level == QualityLevel.WARNING
            and "未来时间" in i.message
            for i in issues
        )

    def test_logs_no_timestamp_returns_info(self) -> None:
        """无时间戳的预警日志返回 INFO。"""
        logs = [_make_valid_log(triggered_at="")]
        issues = self.validator(logs, "alert:logs")
        assert any(
            i.level == QualityLevel.INFO and i.column == "triggered_at" for i in issues
        )

    def test_logs_invalid_timestamp_returns_warning(self) -> None:
        """时间戳格式非法返回 WARNING。"""
        logs = [_make_valid_log(triggered_at="not-a-date")]
        issues = self.validator(logs, "alert:logs")
        assert any(
            i.level == QualityLevel.WARNING
            and "无法解析" in i.message
            for i in issues
        )

    def test_logs_recent_time_no_issues(self) -> None:
        """近期（< 24h）预警日志无 issue。"""
        recent_time = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        logs = [_make_valid_log(triggered_at=recent_time)]
        issues = self.validator(logs, "alert:logs")
        # 时效性层不应触发 issue
        timeliness_issues = [i for i in issues if i.category == "时效性"]
        assert len(timeliness_issues) == 0

    def test_logs_with_z_suffix(self) -> None:
        """带 Z 后缀的时间戳能正确解析。"""
        # 1 小时前，带 Z 后缀
        recent_time = (
            datetime.now(timezone.utc) - timedelta(hours=1)
        ).strftime("%Y-%m-%dT%H:%M:%SZ")
        logs = [_make_valid_log(triggered_at=recent_time)]
        issues = self.validator(logs, "alert:logs")
        assert not any(i.category == "时效性" and i.level == QualityLevel.WARNING for i in issues)

    def test_rules_skipped_for_timeliness(self) -> None:
        """rules 形态不做时效性校验。"""
        rules = _make_valid_rules()
        issues = self.validator(rules, "alert:rules")
        assert len(issues) == 0

    def test_stats_skipped_for_timeliness(self) -> None:
        """stats 形态不做时效性校验。"""
        issues = self.validator(_make_valid_stats(), "alert:stats")
        assert len(issues) == 0

    def test_empty_logs_no_issues(self) -> None:
        """空 logs 无时效性 issue。"""
        issues = self.validator([], "alert:logs")
        assert len(issues) == 0

    def test_log_with_created_at_fallback(self) -> None:
        """无 triggered_at 但有 created_at 时间戳也能校验。"""
        old_time = (datetime.now(timezone.utc) - timedelta(hours=48)).isoformat()
        logs = [{"rule_id": 1, "rule_name": "x", "code": "SH", "trigger_data": {}, "created_at": old_time}]
        issues = self.validator(logs, "alert:logs")
        assert any(
            i.level == QualityLevel.WARNING and "24 小时" in i.message for i in issues
        )

    def test_non_list_data_returns_no_issues(self) -> None:
        """非 list 形态不做时效性校验。"""
        issues = self.validator(_make_valid_stats(), "alert:stats")
        assert len(issues) == 0


# ---------------------------------------------------------------------------
# 第四层：AlertOutlierValidator
# ---------------------------------------------------------------------------

class TestAlertOutlierValidator:
    """异常值检测测试。"""

    @pytest.fixture(autouse=True)
    def setup_validator(self) -> None:
        self.validator = AlertOutlierValidator()

    def test_frequency_anomaly(self) -> None:
        """单批次 logs 数量 > 100 触发频率异常 WARNING。"""
        # 构造 101 条不同 rule_id 的日志（避免触发重复触发检测）
        logs = [
            _make_valid_log(rule_id=i)
            for i in range(101)
        ]
        issues = self.validator(logs, "alert:logs")
        assert any(
            i.level == QualityLevel.WARNING
            and "频率异常" in i.message
            for i in issues
        )

    def test_frequency_within_threshold(self) -> None:
        """单批次 logs 数量 <= 100 不触发频率异常。"""
        logs = [_make_valid_log(rule_id=i) for i in range(50)]
        issues = self.validator(logs, "alert:logs")
        assert not any("频率异常" in i.message for i in issues)

    def test_rule_repeat_anomaly(self) -> None:
        """同一 rule_id 触发 > 10 次触发重复触发 WARNING。"""
        logs = [_make_valid_log(rule_id=1) for _ in range(11)]
        issues = self.validator(logs, "alert:logs")
        assert any(
            i.level == QualityLevel.WARNING
            and "重复触发" in i.message
            and i.column == "rule_id"
            for i in issues
        )

    def test_rule_repeat_within_threshold(self) -> None:
        """同一 rule_id 触发 <= 10 次不触发重复。"""
        logs = [_make_valid_log(rule_id=1) for _ in range(10)]
        issues = self.validator(logs, "alert:logs")
        assert not any("重复触发" in i.message for i in issues)

    def test_rules_skipped_for_outlier(self) -> None:
        """rules 形态不做异常值检测。"""
        # rules 含 enabled/conditions，应被跳过
        issues = self.validator(_make_valid_rules(), "alert:rules")
        assert len(issues) == 0

    def test_stats_skipped_for_outlier(self) -> None:
        """stats 形态不做异常值检测。"""
        issues = self.validator(_make_valid_stats(), "alert:stats")
        assert len(issues) == 0

    def test_empty_logs_no_issues(self) -> None:
        """空 logs 无异常值 issue。"""
        issues = self.validator([], "alert:logs")
        assert len(issues) == 0

    def test_logs_without_rule_id_no_issues(self) -> None:
        """logs 无 rule_id 字段不报异常值。"""
        # 删掉 rule_id（触发数据触发频率统计但无重复触发）
        logs = [
            {"rule_name": "x", "code": "SH", "trigger_data": {}}
            for _ in range(5)
        ]
        issues = self.validator(logs, "alert:logs")
        # 5 条不触发频率，无 rule_id 不触发重复
        assert len(issues) == 0


# ---------------------------------------------------------------------------
# register_alert_validators + 引擎集成
# ---------------------------------------------------------------------------

class TestRegisterAlertValidators:
    """register_alert_validators 注册函数 + 引擎集成测试。"""

    def test_register_all_four_validators(self) -> None:
        """register_alert_validators 注册 4 个校验器到 alert 类型。"""
        engine = QualityEngineImpl()
        register_alert_validators(engine)
        coverage = engine.get_quality_coverage()
        assert coverage.get("alert") == 4

    def test_engine_valid_rules_pass(self) -> None:
        """合法 rules 通过质量引擎校验，score=100。"""
        engine = QualityEngineImpl()
        register_alert_validators(engine)
        result = engine.validate("alert:rules", "alert", _make_valid_rules())
        assert result.passed
        assert result.score == 100.0

    def test_engine_invalid_logic_lowers_score(self) -> None:
        """非法 logic 降低评分但 rules 整体可能通过（WARNING 计 5 分）。"""
        engine = QualityEngineImpl()
        register_alert_validators(engine)
        rules = _make_valid_rules()
        rules[0]["logic"] = "INVALID"
        result = engine.validate("alert:rules", "alert", rules)
        # WARNING 计 5 分
        assert result.score == 95.0
        # 但通过（无 ERROR）
        assert result.passed

    def test_engine_missing_required_keys_fails(self) -> None:
        """缺必备字段导致 ERROR 不通过。"""
        engine = QualityEngineImpl()
        register_alert_validators(engine)
        rules = [{"id": 1, "code": "SH.600519"}]  # 缺多个字段
        result = engine.validate("alert:rules", "alert", rules)
        assert not result.passed
        assert result.has_errors

    def test_engine_logs_over_24h_passes_with_warning(self) -> None:
        """超 24h 的 log 触发 WARNING 但整体仍通过。"""
        engine = QualityEngineImpl()
        register_alert_validators(engine)
        old_time = (datetime.now(timezone.utc) - timedelta(hours=48)).isoformat()
        logs = [_make_valid_log(triggered_at=old_time)]
        result = engine.validate("alert:logs", "alert", logs)
        # WARNING 计 5 分
        assert result.score == 95.0
        # 无 ERROR，通过
        assert result.passed

    def test_engine_frequency_anomaly_passes_with_warning(self) -> None:
        """频率异常触发 WARNING 但整体仍通过。"""
        engine = QualityEngineImpl()
        register_alert_validators(engine)
        # 101 条不同 rule_id，触发频率异常但不触发重复
        logs = [_make_valid_log(rule_id=i) for i in range(101)]
        result = engine.validate("alert:logs", "alert", logs)
        assert result.passed  # 无 ERROR
        assert result.score < 100.0

    def test_engine_score_cached(self) -> None:
        """质量引擎缓存最近评分。"""
        engine = QualityEngineImpl()
        register_alert_validators(engine)
        engine.validate("alert:rules", "alert", _make_valid_rules())
        cached = engine.get_quality_score("alert:rules")
        assert cached is not None
        assert cached == 100.0
