"""
portfolio 边界上下文入口（v2.7 DDD domains/portfolio/__init__.py）

v2 plan §2.3 ADR-004: portfolio 为第 6 个独立业务上下文。
"""
from .entities import (
    Order, OrderSide, OrderStatus, OrderType,
    Position, Trade, Cash,
)
from .repositories import (
    OrderRepository, PositionRepository, TradeRepository, CashRepository,
)
from .services import (
    MatchingEngine, PortfolioService, PortfolioStatus,
)

__all__ = [
    # entities
    "Order", "OrderSide", "OrderStatus", "OrderType",
    "Position", "Trade", "Cash",
    # repositories
    "OrderRepository", "PositionRepository", "TradeRepository", "CashRepository",
    # services
    "MatchingEngine", "PortfolioService", "PortfolioStatus",
]
