"""
数据模型定义
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List
import pandas as pd


@dataclass
class KLineData:
    """K线数据"""
    code: str
    time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    turnover: float
    turnover_rate: float = 0.0
    change_rate: float = 0.0
    last_close: float = 0.0
    kline_type: str = "K_DAY"


@dataclass
class CapitalFlowData:
    """资金流数据"""
    code: str
    time: datetime
    in_flow: float = 0.0          # 整体净流入
    main_in_flow: float = 0.0     # 主力净流入
    super_in_flow: float = 0.0    # 特大单净流入
    big_in_flow: float = 0.0      # 大单净流入
    mid_in_flow: float = 0.0      # 中单净流入
    sml_in_flow: float = 0.0      # 小单净流入


@dataclass
class CapitalDistribution:
    """资金分布快照"""
    code: str
    update_time: datetime
    capital_in_super: float = 0.0
    capital_in_big: float = 0.0
    capital_in_mid: float = 0.0
    capital_in_small: float = 0.0
    capital_out_super: float = 0.0
    capital_out_big: float = 0.0
    capital_out_mid: float = 0.0
    capital_out_small: float = 0.0


@dataclass
class PlateInfo:
    """板块信息"""
    plate_code: str
    plate_name: str
    plate_type: str  # INDUSTRY, CONCEPT, REGION, OTHER


@dataclass
class Signal:
    """交易信号"""
    code: str
    time: datetime
    signal_type: str  # BUY, SELL
    strategy: str     # 策略名称
    price: float
    reason: str = ""
    metadata: dict = field(default_factory=dict)


@dataclass
class BacktestResult:
    """回测结果"""
    strategy: str
    code: str
    kline_type: str
    total_trades: int = 0
    win_trades: int = 0
    lose_trades: int = 0
    win_rate: float = 0.0
    total_return: float = 0.0
    max_drawdown: float = 0.0
    sharpe_ratio: float = 0.0
    profit_factor: float = 0.0
    avg_win: float = 0.0
    avg_loss: float = 0.0
    signals: List[Signal] = field(default_factory=list)
    equity_curve: List[dict] = field(default_factory=list)
    trades: List[dict] = field(default_factory=list)


@dataclass
class AnomalyEvent:
    """异常事件"""
    code: str
    time: datetime
    anomaly_type: str  # VOLUME, CAPITAL_FLOW, PRICE, AMPLITUDE
    severity: str      # HIGH, MEDIUM, LOW
    description: str
    value: float
    threshold: float
    kline_type: str
    related_data: dict = field(default_factory=dict)


@dataclass
class IndustryAnalysis:
    """行业联动分析"""
    plate_code: str
    plate_name: str
    target_stock: str
    leader_or_follower: str  # LEADER, FOLLOWER, INDEPENDENT
    correlation_score: float = 0.0
    volume_sync_score: float = 0.0
    capital_sync_score: float = 0.0
    lead_lag_minutes: int = 0  # 正数=目标领先, 负数=目标滞后
    details: dict = field(default_factory=dict)
