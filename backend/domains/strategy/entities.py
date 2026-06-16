"""
策略上下文实体（v2.5 DDD domains/strategy/entities.py）
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any


class SignalType(str, Enum):
    """信号类型"""
    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"
    CLOSE = "close"
    REDUCE = "reduce"


@dataclass
class Signal:
    """交易信号"""
    code: str
    signal_type: SignalType
    price: float
    time_key: str
    strength: float = 1.0
    reason: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Position:
    """持仓"""
    code: str
    name: str
    shares: int
    entry_price: float
    entry_date: str
    highest_price: float = 0.0
    holding_days: int = 0
    unrealized_pnl: float = 0.0
    unrealized_pnl_pct: float = 0.0

    def __post_init__(self):
        if self.highest_price == 0.0:
            self.highest_price = self.entry_price


@dataclass
class Strategy:
    """策略聚合根"""
    name: str
    description: str = ""
    category: str = "custom"
    params: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    version: str = "1.0.0"
