"""
风险管理主模块
统一管理止损、止盈、仓位、回撤、集中度等风控策略
"""

import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Tuple
from enum import Enum

from .stop_loss import StopLossStrategy, FixedStopLoss, TrailingStopLoss, ATRStopLoss, TimeStopLoss
from .take_profit import TakeProfitStrategy, FixedTakeProfit, TrailingTakeProfit, PartialTakeProfit
from .position_sizer import PositionSizer, FixedPositionSizer, KellyPositionSizer, VolatilityPositionSizer
from .drawdown_control import DrawdownController
from .concentration import ConcentrationController
from .metrics import RiskMetrics


class RiskAction(Enum):
    """风控动作"""
    HOLD = "hold"           # 持有
    CLOSE = "close"         # 平仓
    REDUCE = "reduce"       # 减仓
    STOP_NEW = "stop_new"   # 停止开新仓


@dataclass
class RiskConfig:
    """风控配置"""
    # 止损配置
    stop_loss_enabled: bool = True
    stop_loss_type: str = "fixed"       # fixed/trailing/atr/time
    stop_loss_pct: float = 0.05         # 固定止损比例 5%
    trailing_pct: float = 0.03          # 移动止损回撤比例 3%
    atr_multiplier: float = 2.0         # ATR止损倍数
    time_stop_days: int = 10            # 时间止损天数

    # 止盈配置
    take_profit_enabled: bool = True
    take_profit_type: str = "fixed"     # fixed/trailing/partial
    take_profit_pct: float = 0.10       # 固定止盈比例 10%
    trailing_profit_pct: float = 0.05   # 移动止盈回撤比例 5%
    partial_levels: List[float] = field(default_factory=lambda: [0.05, 0.10, 0.15])  # 分批止盈水平
    partial_pcts: List[float] = field(default_factory=lambda: [0.3, 0.3, 0.4])       # 分批止盈比例

    # 仓位管理配置
    position_sizer_type: str = "fixed"  # fixed/kelly/volatility
    fixed_position_pct: float = 0.1     # 固定仓位比例 10%
    kelly_fraction: float = 0.5         # 凯利公式分数
    volatility_target: float = 0.02     # 波动率目标 2%

    # 回撤控制配置
    max_drawdown_pct: float = 0.15      # 最大回撤限制 15%
    consecutive_loss_limit: int = 3     # 连续亏损次数限制
    cooldown_days: int = 5              # 冷却期天数

    # 集中度控制配置
    max_single_position: float = 0.3    # 单股最大仓位 30%
    max_sector_exposure: float = 0.5    # 单行业最大敞口 50%
    max_correlation: float = 0.8        # 最大相关性阈值

    # 交易成本配置
    include_slippage: bool = True
    slippage_pct: float = 0.001         # 滑点 0.1%


@dataclass
class PositionInfo:
    """持仓信息"""
    code: str
    name: str
    entry_price: float
    entry_date: pd.Timestamp
    shares: int
    cost: float
    current_price: float = 0.0
    highest_price: float = 0.0
    lowest_price: float = float('inf')
    holding_days: int = 0
    unrealized_pnl: float = 0.0
    unrealized_pnl_pct: float = 0.0


class RiskManager:
    """风险管理器"""

    def __init__(self, config: Optional[RiskConfig] = None):
        self.config = config or RiskConfig()

        # 初始化各风控组件
        self._init_stop_loss()
        self._init_take_profit()
        self._init_position_sizer()
        self._init_drawdown_control()
        self._init_concentration_control()

        # 持仓跟踪
        self.positions: Dict[str, PositionInfo] = {}

        # 风险指标计算器
        self.metrics = RiskMetrics()

        # 状态跟踪
        self.portfolio_value = 0.0
        self.peak_value = 0.0
        self.consecutive_losses = 0
        self.is_cooling_down = False
        self.cooldown_end_date: Optional[pd.Timestamp] = None

    def _init_stop_loss(self):
        """初始化止损策略"""
        if self.config.stop_loss_type == "fixed":
            self.stop_loss = FixedStopLoss(self.config.stop_loss_pct)
        elif self.config.stop_loss_type == "trailing":
            self.stop_loss = TrailingStopLoss(self.config.trailing_pct)
        elif self.config.stop_loss_type == "atr":
            self.stop_loss = ATRStopLoss(self.config.atr_multiplier)
        elif self.config.stop_loss_type == "time":
            self.stop_loss = TimeStopLoss(self.config.time_stop_days)
        else:
            self.stop_loss = FixedStopLoss(self.config.stop_loss_pct)

    def _init_take_profit(self):
        """初始化止盈策略"""
        if self.config.take_profit_type == "fixed":
            self.take_profit = FixedTakeProfit(self.config.take_profit_pct)
        elif self.config.take_profit_type == "trailing":
            self.take_profit = TrailingTakeProfit(self.config.trailing_profit_pct)
        elif self.config.take_profit_type == "partial":
            self.take_profit = PartialTakeProfit(
                self.config.partial_levels,
                self.config.partial_pcts
            )
        else:
            self.take_profit = FixedTakeProfit(self.config.take_profit_pct)

    def _init_position_sizer(self):
        """初始化仓位管理器"""
        if self.config.position_sizer_type == "fixed":
            self.position_sizer = FixedPositionSizer(self.config.fixed_position_pct)
        elif self.config.position_sizer_type == "kelly":
            self.position_sizer = KellyPositionSizer(self.config.kelly_fraction)
        elif self.config.position_sizer_type == "volatility":
            self.position_sizer = VolatilityPositionSizer(self.config.volatility_target)
        else:
            self.position_sizer = FixedPositionSizer(self.config.fixed_position_pct)

    def _init_drawdown_control(self):
        """初始化回撤控制器"""
        self.drawdown_control = DrawdownController(
            max_drawdown_pct=self.config.max_drawdown_pct,
            consecutive_loss_limit=self.config.consecutive_loss_limit,
            cooldown_days=self.config.cooldown_days
        )

    def _init_concentration_control(self):
        """初始化集中度控制器"""
        self.concentration_control = ConcentrationController(
            max_single_position=self.config.max_single_position,
            max_sector_exposure=self.config.max_sector_exposure,
            max_correlation=self.config.max_correlation
        )

    def update_portfolio(self, portfolio_value: float, current_date: pd.Timestamp):
        """
        更新投资组合状态

        Args:
            portfolio_value: 当前组合价值
            current_date: 当前日期
        """
        self.portfolio_value = portfolio_value
        self.peak_value = max(self.peak_value, portfolio_value)

        # 更新回撤控制
        self.drawdown_control.update(portfolio_value, current_date)

        # 检查冷却期
        if self.is_cooling_down and self.cooldown_end_date:
            if current_date >= self.cooldown_end_date:
                self.is_cooling_down = False
                self.cooldown_end_date = None

    def check_entry(self, code: str, name: str, price: float,
                   shares: int, current_date: pd.Timestamp,
                   market_data: Optional[pd.DataFrame] = None) -> Tuple[bool, int, str]:
        """
        检查是否允许开仓

        Args:
            code: 股票代码
            name: 股票名称
            price: 买入价格
            shares: 买入股数
            current_date: 当前日期
            market_data: 市场数据(用于ATR计算等)

        Returns:
            (是否允许, 调整后股数, 原因)
        """
        # 1. 检查冷却期
        if self.is_cooling_down:
            return False, 0, f"冷却期中，至 {self.cooldown_end_date}"

        # 2. 检查回撤控制
        if not self.drawdown_control.allow_new_entry():
            return False, 0, "回撤超限，禁止开新仓"

        # 3. 计算建议仓位
        suggested_shares = self.position_sizer.calculate(
            portfolio_value=self.portfolio_value,
            price=price,
            market_data=market_data
        )
        shares = min(shares, suggested_shares)

        # 4. 检查集中度
        position_value = price * shares
        can_add, reason = self.concentration_control.check_position(
            code=code,
            position_value=position_value,
            total_value=self.portfolio_value,
            positions=self.positions
        )
        if not can_add:
            return False, 0, reason

        # 5. 记录持仓
        self.positions[code] = PositionInfo(
            code=code,
            name=name,
            entry_price=price,
            entry_date=current_date,
            shares=shares,
            cost=price * shares,
            current_price=price,
            highest_price=price,
            lowest_price=price
        )

        return True, shares, "通过"

    def check_exit(self, code: str, current_price: float,
                  current_date: pd.Timestamp,
                  market_data: Optional[pd.DataFrame] = None) -> Tuple[RiskAction, str]:
        """
        检查是否需要平仓

        Args:
            code: 股票代码
            current_price: 当前价格
            current_date: 当前日期
            market_data: 市场数据

        Returns:
            (风控动作, 原因)
        """
        if code not in self.positions:
            return RiskAction.HOLD, "无持仓"

        pos = self.positions[code]

        # 更新持仓信息
        pos.current_price = current_price
        pos.highest_price = max(pos.highest_price, current_price)
        pos.lowest_price = min(pos.lowest_price, current_price)
        pos.holding_days = (current_date - pos.entry_date).days
        pos.unrealized_pnl = (current_price - pos.entry_price) * pos.shares
        pos.unrealized_pnl_pct = (current_price - pos.entry_price) / pos.entry_price

        # 1. 检查止损
        if self.config.stop_loss_enabled:
            should_stop, stop_reason = self.stop_loss.check(
                entry_price=pos.entry_price,
                current_price=current_price,
                highest_price=pos.highest_price,
                holding_days=pos.holding_days,
                market_data=market_data
            )
            if should_stop:
                return RiskAction.CLOSE, f"止损: {stop_reason}"

        # 2. 检查止盈
        if self.config.take_profit_enabled:
            tp_action, tp_reason = self.take_profit.check(
                entry_price=pos.entry_price,
                current_price=current_price,
                highest_price=pos.highest_price,
                shares=pos.shares
            )
            if tp_action == "close":
                return RiskAction.CLOSE, f"止盈: {tp_reason}"
            elif tp_action == "reduce":
                return RiskAction.REDUCE, f"部分止盈: {tp_reason}"

        return RiskAction.HOLD, "继续持有"

    def on_trade_closed(self, code: str, pnl: float, current_date: pd.Timestamp):
        """
        交易关闭回调

        Args:
            code: 股票代码
            pnl: 盈亏金额
            current_date: 当前日期
        """
        # 移除持仓
        if code in self.positions:
            del self.positions[code]

        # 更新连续亏损
        if pnl < 0:
            self.consecutive_losses += 1
            if self.consecutive_losses >= self.config.consecutive_loss_limit:
                self.is_cooling_down = True
                self.cooldown_end_date = current_date + pd.Timedelta(days=self.config.cooldown_days)
        else:
            self.consecutive_losses = 0

    def get_position_size(self, price: float,
                         market_data: Optional[pd.DataFrame] = None) -> int:
        """
        获取建议仓位大小

        Args:
            price: 股票价格
            market_data: 市场数据

        Returns:
            建议股数
        """
        return self.position_sizer.calculate(
            portfolio_value=self.portfolio_value,
            price=price,
            market_data=market_data
        )

    def get_risk_metrics(self, returns: pd.Series) -> Dict[str, float]:
        """
        计算风险指标

        Args:
            returns: 收益率序列

        Returns:
            风险指标字典
        """
        return self.metrics.calculate_all(returns)

    def get_status(self) -> Dict:
        """
        获取风控状态

        Returns:
            状态字典
        """
        return {
            'portfolio_value': self.portfolio_value,
            'peak_value': self.peak_value,
            'current_drawdown': (self.peak_value - self.portfolio_value) / self.peak_value if self.peak_value > 0 else 0,
            'position_count': len(self.positions),
            'positions': {code: {
                'name': pos.name,
                'entry_price': pos.entry_price,
                'current_price': pos.current_price,
                'pnl_pct': pos.unrealized_pnl_pct,
                'holding_days': pos.holding_days
            } for code, pos in self.positions.items()},
            'consecutive_losses': self.consecutive_losses,
            'is_cooling_down': self.is_cooling_down,
            'cooldown_end': self.cooldown_end_date,
            'drawdown_status': self.drawdown_control.get_status()
        }
