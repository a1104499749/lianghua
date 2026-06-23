"""
ObservabilityCenter 接口契约测试（Phase 0）

验证可观测中心接口定义存在、可以 import、Protocol 方法签名正确。
不测试具体实现（Phase 1+ 实现后补充）。
"""
from __future__ import annotations

import inspect
from typing import Protocol

from data_infrastructure.observability.center import AlertLevel, ObservabilityCenter


class TestAlertLevel:
    """AlertLevel 类契约测试"""

    def test_levels_exist(self) -> None:
        """验证所有告警级别常量存在"""
        assert AlertLevel.P0 == "p0"
        assert AlertLevel.P1 == "p1"
        assert AlertLevel.P2 == "p2"

    def test_is_str_subclass(self) -> None:
        """验证 AlertLevel 是 str 的子类"""
        assert issubclass(AlertLevel, str)


class TestObservabilityCenterProtocol:
    """ObservabilityCenter Protocol 契约测试"""

    def test_is_protocol(self) -> None:
        """验证 ObservabilityCenter 是 Protocol"""
        assert issubclass(ObservabilityCenter, Protocol)

    def test_has_get_health_score_method(self) -> None:
        """验证 get_health_score 方法存在"""
        assert hasattr(ObservabilityCenter, "get_health_score")

    def test_has_get_metrics_method(self) -> None:
        """验证 get_metrics 方法存在"""
        assert hasattr(ObservabilityCenter, "get_metrics")

    def test_has_get_metric_method(self) -> None:
        """验证 get_metric 方法存在"""
        assert hasattr(ObservabilityCenter, "get_metric")
        sig = inspect.signature(ObservabilityCenter.get_metric)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "metric_name" in params

    def test_has_record_metric_method(self) -> None:
        """验证 record_metric 方法存在"""
        assert hasattr(ObservabilityCenter, "record_metric")
        sig = inspect.signature(ObservabilityCenter.record_metric)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "metric_name" in params
        assert "value" in params
        assert "tags" in params

    def test_has_subscribe_alerts_method(self) -> None:
        """验证 subscribe_alerts 方法存在"""
        assert hasattr(ObservabilityCenter, "subscribe_alerts")
        sig = inspect.signature(ObservabilityCenter.subscribe_alerts)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "callback" in params

    def test_has_get_recent_alerts_method(self) -> None:
        """验证 get_recent_alerts 方法存在"""
        assert hasattr(ObservabilityCenter, "get_recent_alerts")
        sig = inspect.signature(ObservabilityCenter.get_recent_alerts)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "limit" in params

    def test_has_get_asset_health_method(self) -> None:
        """验证 get_asset_health 方法存在"""
        assert hasattr(ObservabilityCenter, "get_asset_health")
        sig = inspect.signature(ObservabilityCenter.get_asset_health)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
