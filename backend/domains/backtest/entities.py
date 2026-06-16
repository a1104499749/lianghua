"""
回测上下文实体（v2.5 DDD domains/backtest/entities.py）
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from datetime import datetime


@dataclass
class Trade:
    """单笔交易记录"""
    code: str
    entry_date: str
    entry_price: float
    exit_date: Optional[str] = None
    exit_price: Optional[float] = None
    shares: int = 0
    side: str = "long"  # long / short
    pnl: float = 0.0
    pnl_pct: float = 0.0
    fee: float = 0.0
    reason: str = ""


@dataclass
class EquityCurve:
    """权益曲线"""
    time_key: List[str] = field(default_factory=list)
    equity: List[float] = field(default_factory=list)
    drawdown: List[float] = field(default_factory=list)
    returns: List[float] = field(default_factory=list)


@dataclass
class Backtest:
    """回测结果聚合"""
    strategy_name: str
    code: str
    kline_type: str
    start_date: str
    end_date: str
    initial_capital: float
    final_capital: float
    total_return: float = 0.0
    annual_return: float = 0.0
    max_drawdown: float = 0.0
    sharpe_ratio: float = 0.0
    sortino_ratio: float = 0.0
    calmar_ratio: float = 0.0
    win_rate: float = 0.0
    total_trades: int = 0
    win_trades: int = 0
    trades: List[Trade] = field(default_factory=list)
    equity_curve: Optional[EquityCurve] = None
    metrics: Dict[str, Any] = field(default_factory=dict)
