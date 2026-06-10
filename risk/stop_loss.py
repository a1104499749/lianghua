"""
止损策略模块
支持多种止损方式：固定止损、移动止损、ATR止损、时间止损
"""

import pandas as pd
import numpy as np
from abc import ABC, abstractmethod
from typing import Optional, Tuple


class StopLossStrategy(ABC):
    """止损策略基类"""

    @abstractmethod
    def check(self, entry_price: float, current_price: float,
              highest_price: float, holding_days: int,
              market_data: Optional[pd.DataFrame] = None) -> Tuple[bool, str]:
        """
        检查是否触发止损

        Args:
            entry_price: 买入价格
            current_price: 当前价格
            highest_price: 持仓期间最高价
            holding_days: 持仓天数
            market_data: 市场数据

        Returns:
            (是否触发止损, 原因)
        """
        pass


class FixedStopLoss(StopLossStrategy):
    """固定比例止损"""

    def __init__(self, stop_loss_pct: float = 0.05):
        """
        Args:
            stop_loss_pct: 止损比例，如0.05表示5%
        """
        self.stop_loss_pct = stop_loss_pct

    def check(self, entry_price: float, current_price: float,
              highest_price: float, holding_days: int,
              market_data: Optional[pd.DataFrame] = None) -> Tuple[bool, str]:
        loss_pct = (current_price - entry_price) / entry_price

        if loss_pct <= -self.stop_loss_pct:
            return True, f"亏损 {abs(loss_pct)*100:.1f}% 超过阈值 {self.stop_loss_pct*100:.1f}%"

        return False, ""


class TrailingStopLoss(StopLossStrategy):
    """移动止损（追踪止损）"""

    def __init__(self, trailing_pct: float = 0.03):
        """
        Args:
            trailing_pct: 从最高点回撤的比例，如0.03表示3%
        """
        self.trailing_pct = trailing_pct

    def check(self, entry_price: float, current_price: float,
              highest_price: float, holding_days: int,
              market_data: Optional[pd.DataFrame] = None) -> Tuple[bool, str]:
        if highest_price <= entry_price:
            # 未盈利，使用固定止损
            loss_pct = (current_price - entry_price) / entry_price
            if loss_pct <= -0.05:  # 默认5%固定止损
                return True, f"未盈利，亏损 {abs(loss_pct)*100:.1f}%"
            return False, ""

        # 计算从最高点的回撤
        drawdown_from_high = (highest_price - current_price) / highest_price

        if drawdown_from_high >= self.trailing_pct:
            return True, f"从最高点 {highest_price:.2f} 回撤 {drawdown_from_high*100:.1f}%"

        return False, ""


class ATRStopLoss(StopLossStrategy):
    """ATR止损（基于波动率）"""

    def __init__(self, atr_multiplier: float = 2.0, atr_period: int = 14):
        """
        Args:
            atr_multiplier: ATR倍数
            atr_period: ATR计算周期
        """
        self.atr_multiplier = atr_multiplier
        self.atr_period = atr_period

    def check(self, entry_price: float, current_price: float,
              highest_price: float, holding_days: int,
              market_data: Optional[pd.DataFrame] = None) -> Tuple[bool, str]:
        if market_data is None or len(market_data) < self.atr_period:
            # 无市场数据，回退到固定止损
            loss_pct = (current_price - entry_price) / entry_price
            if loss_pct <= -0.05:
                return True, f"无ATR数据，使用固定止损 {abs(loss_pct)*100:.1f}%"
            return False, ""

        # 计算ATR
        high = market_data['high'].values
        low = market_data['low'].values
        close = market_data['close'].values

        tr = np.maximum(
            high[1:] - low[1:],
            np.maximum(
                abs(high[1:] - close[:-1]),
                abs(low[1:] - close[:-1])
            )
        )

        atr = np.mean(tr[-self.atr_period:])
        stop_distance = atr * self.atr_multiplier
        stop_price = entry_price - stop_distance

        if current_price <= stop_price:
            loss_pct = (current_price - entry_price) / entry_price
            return True, f"价格 {current_price:.2f} 低于ATR止损 {stop_price:.2f} (ATR={atr:.2f}, 倍数={self.atr_multiplier})"

        return False, ""


class TimeStopLoss(StopLossStrategy):
    """时间止损"""

    def __init__(self, max_holding_days: int = 10, min_profit_pct: float = 0.02):
        """
        Args:
            max_holding_days: 最大持仓天数
            min_profit_pct: 持仓到期时最低盈利要求
        """
        self.max_holding_days = max_holding_days
        self.min_profit_pct = min_profit_pct

    def check(self, entry_price: float, current_price: float,
              highest_price: float, holding_days: int,
              market_data: Optional[pd.DataFrame] = None) -> Tuple[bool, str]:
        if holding_days >= self.max_holding_days:
            profit_pct = (current_price - entry_price) / entry_price
            if profit_pct < self.min_profit_pct:
                return True, f"持仓 {holding_days} 天，盈利 {profit_pct*100:.1f}% 未达 {self.min_profit_pct*100:.1f}%"

        return False, ""


class CompositeStopLoss(StopLossStrategy):
    """组合止损（多个止损条件同时生效）"""

    def __init__(self, strategies: list):
        """
        Args:
            strategies: 止损策略列表
        """
        self.strategies = strategies

    def check(self, entry_price: float, current_price: float,
              highest_price: float, holding_days: int,
              market_data: Optional[pd.DataFrame] = None) -> Tuple[bool, str]:
        reasons = []
        for strategy in self.strategies:
            triggered, reason = strategy.check(
                entry_price, current_price, highest_price,
                holding_days, market_data
            )
            if triggered:
                reasons.append(reason)

        if reasons:
            return True, "; ".join(reasons)

        return False, ""
