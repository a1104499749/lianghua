"""可观测中心测试。"""
from __future__ import annotations

import pytest

from data_infrastructure.observability.center import (
    AlertLevel,
    ObservabilityCenterImpl,
)


class TestObservabilityCenter:
    """可观测中心测试。"""

    @pytest.fixture
    def center(self) -> ObservabilityCenterImpl:
        return ObservabilityCenterImpl()

    def test_record_and_get_metric(self, center: ObservabilityCenterImpl) -> None:
        """记录与查询指标。"""
        center.record_metric("l1_hit_rate", 95.0, "%")
        metric = center.get_metric("l1_hit_rate")
        assert metric is not None
        assert metric.value == 95.0

    def test_health_score(self, center: ObservabilityCenterImpl) -> None:
        """健康评分。"""
        center.record_metric("quality_pass_rate", 99.5)
        center.record_metric("overall_hit_rate", 96.0)
        center.record_metric("task_success_rate", 99.5)

        score = center.get_health_score()
        assert 0 < score <= 100

    def test_alert_subscription(self, center: ObservabilityCenterImpl) -> None:
        """告警订阅。"""
        received: list = []
        unsub = center.subscribe_alerts(
            lambda level, msg: received.append((level, msg))
        )

        center.raise_alert(AlertLevel.P1_WARNING, "测试告警")
        assert len(received) == 1
        assert received[0][1] == "测试告警"

        unsub()
        center.raise_alert(AlertLevel.P2_INFO, "再测试")
        assert len(received) == 1  # 取消订阅后不再收到

    def test_auto_alert_on_low_metric(self, center: ObservabilityCenterImpl) -> None:
        """指标低于阈值自动告警。"""
        received: list = []
        center.subscribe_alerts(
            lambda level, msg: received.append((level, msg))
        )

        center.record_metric("quality_pass_rate", 50.0)
        assert len(received) >= 1
        assert received[0][0] == AlertLevel.P0_CRITICAL

    def test_recent_alerts(self, center: ObservabilityCenterImpl) -> None:
        """最近告警历史。"""
        for i in range(5):
            center.raise_alert(AlertLevel.P2_INFO, f"告警{i}")

        alerts = center.get_recent_alerts(limit=3)
        assert len(alerts) == 3
