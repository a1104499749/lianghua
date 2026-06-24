"""可观测中心告警规则引擎。

基于指标阈值的告警规则引擎，支持 P0/P1/P2 三级告警。

告警级别：
- P0 严重：数据源不可用、校验通过率 < 95% → 系统通知+弹窗
- P1 警告：延迟 > 5s、命中率 < 70% → 通知栏
- P2 提示：单任务失败 → 日志

设计原则：
- 规则可配置、可扩展（注册制）
- 规则评估基于指标快照，不侵入各引擎
- 与 ObservabilityCenter.raise_alert 集成
"""
from __future__ import annotations

import copy
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from data_infrastructure.observability.center import (
    AlertLevel,
    ObservabilityCenter,
)

logger = logging.getLogger(__name__)


@dataclass
class AlertRule:
    """告警规则。"""

    name: str                          # 规则名（唯一标识）
    level: AlertLevel                  # 告警级别
    metric_name: str                   # 监控的指标名
    condition: str                     # 比较运算符: lt/le/gt/ge/eq
    threshold: float                   # 阈值
    message_template: str              # 告警消息模板（{metric} {value} {threshold}）
    enabled: bool = True               # 是否启用
    cooldown_seconds: float = 60.0     # 冷却时间（秒），避免重复告警
    last_triggered: Optional[float] = None  # 上次触发时间（time.time()）


# 内置告警规则（P0/P1/P2）
BUILTIN_RULES: list[AlertRule] = [
    # P0 严重
    AlertRule(
        name="quality_pass_rate_critical",
        level=AlertLevel.P0_CRITICAL,
        metric_name="quality_pass_rate",
        condition="lt",
        threshold=95.0,
        message_template="质量校验通过率 {value:.1f}% 低于阈值 {threshold:.1f}%",
    ),
    AlertRule(
        name="task_success_rate_critical",
        level=AlertLevel.P0_CRITICAL,
        metric_name="task_success_rate",
        condition="lt",
        threshold=95.0,
        message_template="任务成功率 {value:.1f}% 低于阈值 {threshold:.1f}%",
    ),
    # P1 警告
    AlertRule(
        name="l1_hit_rate_low",
        level=AlertLevel.P1_WARNING,
        metric_name="l1_hit_rate",
        condition="lt",
        threshold=70.0,
        message_template="L1 缓存命中率 {value:.1f}% 过低（阈值 {threshold:.1f}%）",
    ),
    AlertRule(
        name="l2_hit_rate_low",
        level=AlertLevel.P1_WARNING,
        metric_name="l2_hit_rate",
        condition="lt",
        threshold=70.0,
        message_template="L2 缓存命中率 {value:.1f}% 过低（阈值 {threshold:.1f}%）",
    ),
    AlertRule(
        name="overall_hit_rate_low",
        level=AlertLevel.P1_WARNING,
        metric_name="overall_hit_rate",
        condition="lt",
        threshold=70.0,
        message_template="整体缓存命中率 {value:.1f}% 过低（阈值 {threshold:.1f}%）",
    ),
    AlertRule(
        name="quality_coverage_low",
        level=AlertLevel.P1_WARNING,
        metric_name="quality_coverage",
        condition="lt",
        threshold=85.0,
        message_template="质量校验覆盖率 {value:.1f}% 低于阈值 {threshold:.1f}%",
    ),
    AlertRule(
        name="realtime_latency_high",
        level=AlertLevel.P1_WARNING,
        metric_name="realtime_latency_ms",
        condition="gt",
        threshold=1000.0,
        message_template="实时行情延迟 {value:.0f}ms 超过阈值 {threshold:.0f}ms",
    ),
]


class AlertRuleEngine:
    """告警规则引擎。

    评估指标快照，触发满足条件的告警规则。
    """

    def __init__(
        self,
        observability: ObservabilityCenter,
        rules: Optional[list[AlertRule]] = None,
    ) -> None:
        """
        Args:
            observability: 可观测中心（用于触发告警）
            rules: 初始规则列表（None 则使用内置规则）
        """
        self._obs = observability
        self._rules: dict[str, AlertRule] = {}
        # 注册初始规则（深拷贝避免共享状态泄漏）
        initial_rules = rules if rules is not None else BUILTIN_RULES
        for rule in initial_rules:
            self.register_rule(copy.deepcopy(rule))

    def register_rule(self, rule: AlertRule) -> None:
        """注册告警规则。"""
        self._rules[rule.name] = rule
        logger.debug("[alert_rules] 注册规则: %s (%s)", rule.name, rule.level.value)

    def remove_rule(self, name: str) -> bool:
        """移除告警规则。"""
        if name in self._rules:
            del self._rules[name]
            return True
        return False

    def get_rules(self) -> list[AlertRule]:
        """获取所有规则。"""
        return list(self._rules.values())

    def enable_rule(self, name: str) -> bool:
        """启用规则。"""
        if name in self._rules:
            self._rules[name].enabled = True
            return True
        return False

    def disable_rule(self, name: str) -> bool:
        """禁用规则。"""
        if name in self._rules:
            self._rules[name].enabled = False
            return True
        return False

    def evaluate(self, metrics: dict[str, float]) -> list[AlertRule]:
        """评估指标快照，触发满足条件的告警。

        Args:
            metrics: 指标名 -> 值

        Returns:
            触发的规则列表
        """
        import time

        triggered: list[AlertRule] = []
        now = time.time()

        for rule in self._rules.values():
            if not rule.enabled:
                continue

            value = metrics.get(rule.metric_name)
            if value is None:
                continue

            # 检查条件
            if not self._check_condition(value, rule.condition, rule.threshold):
                continue

            # 冷却检查
            if rule.last_triggered is not None:
                elapsed = now - rule.last_triggered
                if elapsed < rule.cooldown_seconds:
                    continue

            # 触发告警
            message = rule.message_template.format(
                metric=rule.metric_name,
                value=value,
                threshold=rule.threshold,
            )
            try:
                self._obs.raise_alert(
                    level=rule.level,
                    message=message,
                    source=f"alert_rule:{rule.name}",
                )
            except Exception as e:  # noqa: BLE001
                logger.warning("[alert_rules] 触发告警失败: %s", e)

            rule.last_triggered = now
            triggered.append(rule)

        return triggered

    @staticmethod
    def _check_condition(value: float, condition: str, threshold: float) -> bool:
        """检查条件是否满足。"""
        if condition == "lt":
            return value < threshold
        if condition == "le":
            return value <= threshold
        if condition == "gt":
            return value > threshold
        if condition == "ge":
            return value >= threshold
        if condition == "eq":
            return value == threshold
        logger.warning("[alert_rules] 未知条件: %s", condition)
        return False
