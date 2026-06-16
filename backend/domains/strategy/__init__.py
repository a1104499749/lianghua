"""
strategy 边界上下文入口（v2.7 DDD domains/strategy/__init__.py）

v2 plan §2.3 ADR-004: strategy 与 risk 解耦。
本包仅保留策略相关：Strategy、Signal、Position、SignalGenerator、StrategyRegistry。

风险相关已迁移到 `domains/risk/`：
- RiskManager, RiskAction, RiskProfile, RiskConfig → domains/risk/

策略实现位于 `domains/strategy/strategies/` 子包。
"""
from .entities import Strategy, Signal, SignalType, Position
from .services import SignalGenerator, generate_signals_from_df, aggregate_positions
from .registry import StrategyRegistry, registry
from .strategies.base import BaseStrategy

__all__ = [
    # entities
    "Strategy", "Signal", "SignalType", "Position",
    # services
    "SignalGenerator", "generate_signals_from_df", "aggregate_positions",
    # registry
    "StrategyRegistry", "registry",
    # strategies base
    "BaseStrategy",
]
