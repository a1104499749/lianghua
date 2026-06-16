"""
进程内事件总线（v2.5 DDD event_bus）
- 同步发布/订阅，类型安全
- 支持优先级和异常隔离
- 单例模式（EventBus 进程内唯一）
"""
from .bus import EventBus, event_bus, BaseEvent, EventPriority
from .handlers import RiskAlertHandler, register_default_handlers

__all__ = [
    "EventBus",
    "event_bus",
    "BaseEvent",
    "EventPriority",
    "RiskAlertHandler",
    "register_default_handlers",
]
