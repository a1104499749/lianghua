"""可观测中心指标收集器与告警规则引擎测试。"""
from __future__ import annotations

from typing import Any, Optional

import pytest

from data_infrastructure.cache.manager import CacheLevel
from data_infrastructure.observability.alert_rules import (
    AlertRule,
    AlertRuleEngine,
    BUILTIN_RULES,
)
from data_infrastructure.observability.center import (
    AlertLevel,
    ObservabilityCenterImpl,
)
from data_infrastructure.observability.metrics_collector import MetricsCollector


class MockQualityEngine:
    """模拟质量引擎。"""

    def get_quality_events(self, limit: int = 50) -> list[dict]:
        return [
            {"asset_id": "kline:SH.600519:K_DAY", "passed": True, "score": 100.0},
            {"asset_id": "kline:SH.600519:K_DAY", "passed": True, "score": 95.0},
            {"asset_id": "factor:SH.600519:K_DAY", "passed": False, "score": 60.0},
        ]

    def get_quality_coverage(self) -> dict[str, int]:
        return {"kline": 5, "factor": 4, "signal": 4, "portfolio": 3}


class MockCacheManager:
    """模拟缓存管理器（与 CacheManager.get_hit_rate 接口对齐）。"""

    def get_hit_rate(self, level: Optional[CacheLevel] = None) -> float:
        rates = {
            CacheLevel.L1_MEMORY: 0.92,
            CacheLevel.L2_DISK: 0.85,
            None: 0.88,
        }
        return rates.get(level, 0.0)


class MockDAGEngine:
    """模拟 DAG 引擎。"""

    def get_task_stats(self) -> dict[str, Any]:
        return {"total": 100, "success": 98}


class TestMetricsCollector:
    """指标收集器测试。"""

    @pytest.fixture
    def collector(self) -> MetricsCollector:
        obs = ObservabilityCenterImpl()
        return MetricsCollector(
            observability=obs,
            quality_engine=MockQualityEngine(),
            cache_manager=MockCacheManager(),
            dag_engine=MockDAGEngine(),
        )

    def test_collect_quality_metrics(self, collector: MetricsCollector) -> None:
        """收集质量指标。"""
        metrics = collector.collect_all()
        # 3 个事件，2 个 passed → 66.67%
        assert "quality_pass_rate" in metrics
        assert 60 < metrics["quality_pass_rate"] < 70
        # 4 类覆盖 / 8 总类型 = 50%
        assert "quality_coverage" in metrics
        assert metrics["quality_coverage"] == 50.0

    def test_collect_cache_metrics(self, collector: MetricsCollector) -> None:
        """收集缓存指标。"""
        metrics = collector.collect_all()
        assert "l1_hit_rate" in metrics
        assert "l2_hit_rate" in metrics
        assert "overall_hit_rate" in metrics
        assert metrics["l1_hit_rate"] == 92.0

    def test_collect_task_metrics(self, collector: MetricsCollector) -> None:
        """收集任务指标。"""
        metrics = collector.collect_all()
        assert "task_success_rate" in metrics
        assert metrics["task_success_rate"] == 98.0

    def test_collect_reports_to_observability(self, collector: MetricsCollector) -> None:
        """收集后指标应上报到可观测中心。"""
        collector.collect_all()
        obs = collector._obs  # noqa: SLF001
        assert obs.get_metric("quality_pass_rate") is not None
        assert obs.get_metric("l1_hit_rate") is not None

    def test_get_snapshot(self, collector: MetricsCollector) -> None:
        """获取快照。"""
        snapshot = collector.get_snapshot()
        assert "health_score" in snapshot
        assert "metrics" in snapshot
        assert "quality_coverage" in snapshot
        assert "quality_events" in snapshot
        assert "alerts" in snapshot

    def test_collect_with_none_engines(self) -> None:
        """无引擎时不报错。"""
        obs = ObservabilityCenterImpl()
        collector = MetricsCollector(observability=obs)
        metrics = collector.collect_all()
        assert metrics == {}


class TestAlertRuleEngine:
    """告警规则引擎测试。"""

    @pytest.fixture
    def engine(self) -> AlertRuleEngine:
        obs = ObservabilityCenterImpl()
        return AlertRuleEngine(observability=obs)

    def test_builtin_rules_loaded(self, engine: AlertRuleEngine) -> None:
        """内置规则已加载。"""
        rules = engine.get_rules()
        assert len(rules) == len(BUILTIN_RULES)
        rule_names = [r.name for r in rules]
        assert "quality_pass_rate_critical" in rule_names
        assert "l1_hit_rate_low" in rule_names

    def test_register_custom_rule(self, engine: AlertRuleEngine) -> None:
        """注册自定义规则。"""
        custom = AlertRule(
            name="custom_test",
            level=AlertLevel.P2_INFO,
            metric_name="test_metric",
            condition="gt",
            threshold=50.0,
            message_template="test {value}",
        )
        engine.register_rule(custom)
        rules = engine.get_rules()
        assert any(r.name == "custom_test" for r in rules)

    def test_remove_rule(self, engine: AlertRuleEngine) -> None:
        """移除规则。"""
        engine.remove_rule("l1_hit_rate_low")
        rules = engine.get_rules()
        assert not any(r.name == "l1_hit_rate_low" for r in rules)

    def test_enable_disable_rule(self, engine: AlertRuleEngine) -> None:
        """启用/禁用规则。"""
        assert engine.disable_rule("l1_hit_rate_low")
        rules = {r.name: r for r in engine.get_rules()}
        assert rules["l1_hit_rate_low"].enabled is False

        assert engine.enable_rule("l1_hit_rate_low")
        rules = {r.name: r for r in engine.get_rules()}
        assert rules["l1_hit_rate_low"].enabled is True

    def test_evaluate_triggers_alert(self) -> None:
        """评估触发告警。"""
        obs = ObservabilityCenterImpl()
        received: list = []
        obs.subscribe_alerts(lambda level, msg: received.append((level, msg)))
        engine = AlertRuleEngine(observability=obs)

        # quality_pass_rate < 95 应触发 P0
        triggered = engine.evaluate({"quality_pass_rate": 80.0})
        assert any(r.name == "quality_pass_rate_critical" for r in triggered)
        assert len(received) > 0
        assert received[0][0] == AlertLevel.P0_CRITICAL

    def test_evaluate_no_trigger_when_ok(self, engine: AlertRuleEngine) -> None:
        """指标正常时不触发。"""
        triggered = engine.evaluate({
            "quality_pass_rate": 99.0,
            "l1_hit_rate": 95.0,
            "task_success_rate": 99.0,
        })
        assert len(triggered) == 0

    def test_cooldown_prevents_repeat(self) -> None:
        """冷却时间防止重复告警。"""
        obs = ObservabilityCenterImpl()
        engine = AlertRuleEngine(observability=obs)

        # 第一次触发
        triggered1 = engine.evaluate({"quality_pass_rate": 80.0})
        assert len(triggered1) > 0

        # 第二次应被冷却
        triggered2 = engine.evaluate({"quality_pass_rate": 80.0})
        assert len(triggered2) == 0

    def test_disabled_rule_not_triggered(self, engine: AlertRuleEngine) -> None:
        """禁用的规则不触发。"""
        engine.disable_rule("quality_pass_rate_critical")
        triggered = engine.evaluate({"quality_pass_rate": 50.0})
        assert not any(r.name == "quality_pass_rate_critical" for r in triggered)
