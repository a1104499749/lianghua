"""
risk 边界上下文实体（v2.7 DDD domains/risk/entities.py）

v2 plan §2.3 ADR-004: risk 独立领域（独立于 strategy）。
风险算法（VaR/最大回撤/Kelly 公式）是独立数学库，与 strategy 解耦才能复用。

聚合根：RiskProfile
值对象：StopLossRule, TakeProfitRule, PositionSizeRule
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Dict, Any, List


class RiskAction(str, Enum):
    """风控动作"""
    HOLD = "hold"           # 持有
    CLOSE = "close"         # 平仓
    REDUCE = "reduce"       # 减仓
    STOP_NEW = "stop_new"   # 停止开新仓


class StopLossType(str, Enum):
    """止损类型"""
    FIXED = "fixed"           # 固定百分比
    TRAILING = "trailing"     # 移动止损
    ATR = "atr"               # ATR 波动率止损
    TIME = "time"             # 时间止损


class TakeProfitType(str, Enum):
    """止盈类型"""
    FIXED = "fixed"           # 固定百分比
    TRAILING = "trailing"     # 移动止盈
    PARTIAL = "partial"       # 分批止盈


class PositionSizerType(str, Enum):
    """仓位计算类型"""
    FIXED = "fixed"           # 固定比例
    KELLY = "kelly"           # 凯利公式
    VOLATILITY = "volatility" # 波动率目标


@dataclass
class StopLossRule:
    """止损规则（v2.7 risk 值对象）"""
    type: StopLossType = StopLossType.FIXED
    pct: float = 0.05                  # 固定止损 5%
    trailing_pct: float = 0.03         # 移动止损回撤 3%
    atr_multiplier: float = 2.0        # ATR 止损倍数
    time_stop_days: int = 10           # 时间止损天数


@dataclass
class TakeProfitRule:
    """止盈规则（v2.7 risk 值对象）"""
    type: TakeProfitType = TakeProfitType.FIXED
    pct: float = 0.10                  # 固定止盈 10%
    trailing_pct: float = 0.05         # 移动止盈回撤 5%
    partial_levels: List[float] = field(default_factory=lambda: [0.05, 0.10, 0.15])
    partial_pcts: List[float] = field(default_factory=lambda: [0.3, 0.3, 0.4])


@dataclass
class PositionSizeRule:
    """仓位规则（v2.7 risk 值对象）"""
    type: PositionSizerType = PositionSizerType.FIXED
    fixed_pct: float = 0.10            # 固定仓位 10%
    kelly_fraction: float = 0.5        # 凯利分数（半凯利）
    volatility_target: float = 0.02    # 波动率目标 2%
    max_position_pct: float = 0.20     # 单股仓位上限 20%


@dataclass
class DrawdownRule:
    """回撤规则（v2.7 risk 值对象）"""
    max_drawdown_pct: float = 0.15     # 最大回撤 15%
    consecutive_loss_limit: int = 3    # 连续亏损次数
    cooldown_days: int = 5             # 冷却天数


@dataclass
class ConcentrationRule:
    """集中度规则（v2.7 risk 值对象）"""
    max_single_position: float = 0.30  # 单股最大 30%
    max_sector_exposure: float = 0.50  # 单行业 50%
    max_correlation: float = 0.80      # 最大相关性


@dataclass
class RiskProfile:
    """风控配置聚合根（v2.7 risk 核心实体）

    整合止损/止盈/仓位/回撤/集中度/滑点全部规则。
    """
    stop_loss: StopLossRule = field(default_factory=StopLossRule)
    take_profit: TakeProfitRule = field(default_factory=TakeProfitRule)
    position_size: PositionSizeRule = field(default_factory=PositionSizeRule)
    drawdown: DrawdownRule = field(default_factory=DrawdownRule)
    concentration: ConcentrationRule = field(default_factory=ConcentrationRule)
    include_slippage: bool = True
    slippage_pct: float = 0.001

    # 启用开关
    stop_loss_enabled: bool = True
    take_profit_enabled: bool = True

    def to_dict(self) -> Dict[str, Any]:
        """导出为字典"""
        return {
            "stop_loss": self.stop_loss.__dict__,
            "take_profit": self.take_profit.__dict__,
            "position_size": self.position_size.__dict__,
            "drawdown": self.drawdown.__dict__,
            "concentration": self.concentration.__dict__,
            "include_slippage": self.include_slippage,
            "slippage_pct": self.slippage_pct,
            "stop_loss_enabled": self.stop_loss_enabled,
            "take_profit_enabled": self.take_profit_enabled,
        }


@dataclass
class PositionInfo:
    """持仓信息（v2.7 risk 内部状态）"""

    code: str
    name: str
    entry_price: float
    entry_date: str
    shares: int
    cost: float
    current_price: float = 0.0
    highest_price: float = 0.0
    lowest_price: float = float("inf")
    holding_days: int = 0
    unrealized_pnl: float = 0.0
    unrealized_pnl_pct: float = 0.0
    # 分批止盈：已执行级别索引集合（PartialTakeProfit 使用）
    take_profit_executed: set = field(default_factory=set)
