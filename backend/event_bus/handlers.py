"""
事件总线默认 handler 注册（v2.5 DDD event_bus/handlers.py）

提供：
- RiskAlertHandler：将 RiskEvent 转发到 AlertEngine
- register_default_handlers：批量注册
"""
import logging
from typing import Any, Dict, Optional

from .bus import BaseEvent, EventBus, event_bus, EventPriority

logger = logging.getLogger(__name__)


# ────────── 风险事件 ──────────


class RiskStopLossEvent(BaseEvent):
    """风控止损事件"""
    pass


class RiskTakeProfitEvent(BaseEvent):
    """风控止盈事件"""
    pass


class RiskPartialTakeProfitEvent(BaseEvent):
    """风控部分止盈事件"""
    pass


class RiskDrawdownEvent(BaseEvent):
    """回撤超限事件"""
    pass


class RiskCooldownEvent(BaseEvent):
    """冷却期进入事件"""
    pass


# ────────── 告警事件 ──────────


class AlertTriggeredEvent(BaseEvent):
    """告警已触发事件"""
    pass


# ────────── 默认 handler ──────────


class RiskAlertHandler:
    """将风控事件转发到 AlertEngine

    设计原则：
    1. 不依赖具体 AlertEngine 接口，通过 alert_engine 注入
    2. 与 RiskAlertBridge（risk/risk_alert_bridge.py）相比，这里走 event_bus，
       适用于跨模块解耦场景
    """

    EVENT_TYPE_MAP = {
        "RiskStopLossEvent": "stop_loss",
        "RiskTakeProfitEvent": "take_profit",
        "RiskPartialTakeProfitEvent": "partial_take_profit",
        "RiskDrawdownEvent": "drawdown_limit",
        "RiskCooldownEvent": "cooldown",
    }

    def __init__(self, alert_engine: Optional[Any] = None):
        self.alert_engine = alert_engine
        self._unsubscribers = []

    def attach(self, bus: EventBus = None) -> None:
        """附加到事件总线"""
        bus = bus or event_bus
        for event_type in self.EVENT_TYPE_MAP.keys():
            unsub = bus.subscribe(
                event_type,
                self.handle,
                priority=EventPriority.HIGH,
            )
            self._unsubscribers.append(unsub)
        logger.info("RiskAlertHandler attached to event bus")

    def detach(self) -> None:
        for unsub in self._unsubscribers:
            try:
                unsub()
            except Exception as e:  # noqa: BLE001
                logger.warning(f"unsubscribe error: {e}")
        self._unsubscribers.clear()

    def handle(self, event: BaseEvent) -> None:
        """处理风控事件"""
        if self.alert_engine is None:
            return
        event_type_short = self.EVENT_TYPE_MAP.get(event.event_type)
        if not event_type_short:
            return
        # 优先调用 trigger_risk_event
        if hasattr(self.alert_engine, "trigger_risk_event"):
            try:
                self.alert_engine.trigger_risk_event(event_type_short, event.payload)
            except Exception as e:  # noqa: BLE001
                logger.warning(f"alert_engine.trigger_risk_event failed: {e}")


def register_default_handlers(alert_engine: Optional[Any] = None) -> RiskAlertHandler:
    """注册默认 handler 集合

    Args:
        alert_engine: 告警引擎实例

    Returns:
        创建的 RiskAlertHandler 实例（用于生命周期管理）
    """
    handler = RiskAlertHandler(alert_engine)
    handler.attach()
    return handler
