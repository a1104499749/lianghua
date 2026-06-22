"""
告警上下文（v2.7 DDD domains/alert/）

v2.7 B-003: 新增 SignalNotifier，支持 broadcast_signal_alert / broadcast_event_detected
v2.9（2026-06-22）：仓储接口 ABC → Protocol 迁移，去掉 I 前缀（P1-7）。
"""
from .entities import AlertRule, AlertEvent, AlertSeverity
from .services import AlertEngine
from .repositories import AlertRepository
from .evaluator import (
    AlertEvaluator,
    INDICATOR_TO_FACTOR_ID_MAP,
    INDICATOR_NOT_CACHEABLE,
)
from .notifier import (
    AlertNotifier,
    SignalNotifier,
    AlertBroadcaster,
    SignalBroadcaster,
    EventBroadcaster,
)
from .anomaly import AnomalyDetector

__all__ = [
    "AlertRule", "AlertEvent", "AlertSeverity",
    "AlertEngine", "AlertRepository",
    "AlertEvaluator", "INDICATOR_TO_FACTOR_ID_MAP", "INDICATOR_NOT_CACHEABLE",
    "AlertNotifier", "SignalNotifier",
    "AlertBroadcaster", "SignalBroadcaster", "EventBroadcaster",
    "AnomalyDetector",
]
