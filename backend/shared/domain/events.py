"""
共享领域事件机制（v2.6 DDD shared/domain/events.py）

DDD 领域事件是聚合根状态变化的不可变记录。
与基础设施事件总线（event_bus/）的区别：
- 基础设施事件总线：跨进程、跨上下文的"集成事件"
- 领域事件：上下文内部的状态变化（可由 event_bus 桥接出去）

设计原则：
1. 自包含：包含所有必要上下文（不依赖外部查询）
2. 命名：过去时态（OrderPlaced / TradeExecuted / RiskLimitHit）
3. 类型化：每个事件一个 dataclass，类型安全
4. 自动 event_id：UUID4 唯一标识
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List
from uuid import uuid4

from event_bus.bus import BaseEvent as _BaseEvent, event_bus


@dataclass
class DomainEvent(_BaseEvent):
    """领域事件基类（DDD 风格）

    字段：
    - event_id: 唯一 ID（UUID4，自动生成）
    - occurred_at: 发生时间（UTC）
    - aggregate_id: 聚合根 ID（如订单号、回测 ID）
    - aggregate_type: 聚合根类型（如 Order / Backtest）
    - payload: 事件数据
    - event_type / source / priority: 继承自 BaseEvent

    注意：未使用 frozen=True，因为 BaseEvent 已 frozen 会冲突。
    实际"不可变"语义通过子类的事件驱动模式保证。
    """
    event_id: str = field(default_factory=lambda: str(uuid4()))
    occurred_at: datetime = field(default_factory=datetime.utcnow)
    aggregate_id: str = ""
    aggregate_type: str = ""


class DomainEventPublisher:
    """领域事件发布器（在上下文内统一发布接口）

    用法：
        class OrderService:
            def __init__(self):
                self.publisher = DomainEventPublisher()

            def place_order(self, order):
                # ... 业务逻辑 ...
                self.publisher.publish(OrderPlaced(
                    aggregate_id=order.id,
                    aggregate_type="Order",
                    payload={"code": order.code, "shares": order.shares}
                ))
    """

    def __init__(self, use_global_bus: bool = True):
        """初始化发布器

        Args:
            use_global_bus: True=使用全局 event_bus；False=仅本地记录
        """
        self._use_global_bus = use_global_bus
        self._local_events: List[DomainEvent] = []

    def publish(self, event: DomainEvent) -> None:
        """发布领域事件

        Args:
            event: 领域事件实例
        """
        if not self._use_global_bus:
            self._local_events.append(event)
            return
        event_bus.publish(event)

    def collect_local(self) -> List[DomainEvent]:
        """获取本地记录的事件（清空列表）

        Returns:
            本次调用 collect_local 以来发布的所有事件
        """
        events = list(self._local_events)
        self._local_events.clear()
        return events

    @property
    def local_events(self) -> List[DomainEvent]:
        """只读访问本地事件列表"""
        return list(self._local_events)


# ────────── 5 大上下文的典型领域事件 ──────────


# market_data 上下文
@dataclass
class KLineUpdated(DomainEvent):
    """K 线更新事件"""
    source: str = "market_data"


@dataclass
class StockAdjusted(DomainEvent):
    """复权完成事件"""
    source: str = "market_data"


# factor 上下文
@dataclass
class FactorComputed(DomainEvent):
    """因子计算完成事件"""
    source: str = "factor"


@dataclass
class FactorEvaluated(DomainEvent):
    """因子评价完成事件"""
    source: str = "factor"


# strategy 上下文
@dataclass
class SignalGenerated(DomainEvent):
    """交易信号生成事件"""
    source: str = "strategy"


@dataclass
class RiskActionTriggered(DomainEvent):
    """风控动作触发事件（止损/止盈/最大回撤）"""
    source: str = "strategy"


# backtest 上下文
@dataclass
class BacktestStarted(DomainEvent):
    """回测启动事件"""
    source: str = "backtest"


@dataclass
class BacktestCompleted(DomainEvent):
    """回测完成事件"""
    source: str = "backtest"


# alert 上下文
@dataclass
class AlertRuleCreated(DomainEvent):
    """预警规则创建事件"""
    source: str = "alert"


@dataclass
class AlertTriggered(DomainEvent):
    """预警触发事件"""
    source: str = "alert"


__all__ = [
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
