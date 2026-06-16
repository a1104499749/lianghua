"""
策略实现包（v2.7 DDD domains/strategy/strategies/__init__.py）

v2 plan §2.3 ADR-004: 策略实现位于 strategy 边界上下文内部，
通过 StrategyRegistry 自动发现并注册。
"""
from .base import BaseStrategy

__all__ = ["BaseStrategy"]
