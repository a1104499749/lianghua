"""
shared.domain — DDD 共享领域层。

按 V2 架构调整：
- values.py: 不可变值对象（StockCode, KLineType, Period, Market）
- exceptions.py: 领域异常基类 + 具体异常
- events.py: 领域事件机制（v2.6 新增）
"""
from .values import Market, KLineType, StockCode, Period
from .exceptions import (
    DomainError,
    ResourceNotFound,
    StockNotFound,
    ValidationFailed,
    ExternalServiceError,
    DatabaseError,
    BusinessRuleViolation,
    TaskAlreadyRunning,
    Unauthorized,
)
from .events import (
    DomainEvent,
    DomainEventPublisher,
    KLineUpdated,
    StockAdjusted,
    FactorComputed,
    FactorEvaluated,
    SignalGenerated,
    RiskActionTriggered,
    BacktestStarted,
    BacktestCompleted,
    AlertRuleCreated,
    AlertTriggered,
)

__all__ = [
    # values
    "Market",
    "KLineType",
    "StockCode",
    "Period",
    # exceptions
    "DomainError",
    "ResourceNotFound",
    "StockNotFound",
    "ValidationFailed",
    "ExternalServiceError",
    "DatabaseError",
    "BusinessRuleViolation",
    "TaskAlreadyRunning",
    "Unauthorized",
    # 领域事件（v2.6）
    "DomainEvent",
    "DomainEventPublisher",
    "KLineUpdated",
    "StockAdjusted",
    "FactorComputed",
    "FactorEvaluated",
    "SignalGenerated",
    "RiskActionTriggered",
    "BacktestStarted",
    "BacktestCompleted",
    "AlertRuleCreated",
    "AlertTriggered",
]
