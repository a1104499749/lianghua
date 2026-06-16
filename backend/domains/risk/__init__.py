"""
risk 边界上下文入口（v2.7 DDD domains/risk/__init__.py）

v2 plan §2.3 ADR-004: risk 独立于 strategy 的边界上下文。
"""
from .entities import (
    RiskAction, RiskProfile, StopLossRule, StopLossType,
    TakeProfitRule, TakeProfitType, PositionSizeRule, PositionSizerType,
    DrawdownRule, ConcentrationRule, PositionInfo,
)
from .services import (
    # 子算法
    StopLossStrategy, FixedStopLoss, TrailingStopLoss, ATRStopLoss, TimeStopLoss,
    TakeProfitStrategy, FixedTakeProfit, TrailingTakeProfit, PartialTakeProfit,
    PositionSizer, FixedPositionSizer, KellyPositionSizer, VolatilityPositionSizer,
    DrawdownController, ConcentrationController, RiskMetrics,
    # 门面
    RiskManager, RiskEventCallback,
    # 事件常量
    RISK_EVENT_STOP_LOSS, RISK_EVENT_TAKE_PROFIT,
    RISK_EVENT_PARTIAL_TAKE_PROFIT, RISK_EVENT_DRAWDOWN, RISK_EVENT_COOLDOWN,
)
from .repositories import RiskProfileRepository, PositionTrackingRepository

__all__ = [
    # entities
    "RiskAction", "RiskProfile", "StopLossRule", "StopLossType",
    "TakeProfitRule", "TakeProfitType", "PositionSizeRule", "PositionSizerType",
    "DrawdownRule", "ConcentrationRule", "PositionInfo",
    # services
    "StopLossStrategy", "FixedStopLoss", "TrailingStopLoss", "ATRStopLoss", "TimeStopLoss",
    "TakeProfitStrategy", "FixedTakeProfit", "TrailingTakeProfit", "PartialTakeProfit",
    "PositionSizer", "FixedPositionSizer", "KellyPositionSizer", "VolatilityPositionSizer",
    "DrawdownController", "ConcentrationController", "RiskMetrics",
    "RiskManager", "RiskEventCallback",
    "RISK_EVENT_STOP_LOSS", "RISK_EVENT_TAKE_PROFIT",
    "RISK_EVENT_PARTIAL_TAKE_PROFIT", "RISK_EVENT_DRAWDOWN", "RISK_EVENT_COOLDOWN",
    # repositories
    "RiskProfileRepository", "PositionTrackingRepository",
]
