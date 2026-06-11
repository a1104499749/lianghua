"""
止盈策略模块
支持多种止盈方式：固定止盈、移动止盈、分批止盈
"""

import pandas as pd
import numpy as np
from abc import ABC, abstractmethod
from typing import Optional, Tuple, List


class TakeProfitStrategy(ABC):
    """止盈策略基类"""

    @abstractmethod
    def check(self, entry_price: float, current_price: float,
              highest_price: float, shares: int) -> Tuple[str, str]:
        """
        检查是否触发止盈

        Args:
            entry_price: 买入价格
            current_price: 当前价格
            highest_price: 持仓期间最高价
            shares: 当前持仓股数

        Returns:
            (动作: hold/close/reduce, 原因)
        """
        pass


class FixedTakeProfit(TakeProfitStrategy):
    """固定比例止盈"""

    def __init__(self, take_profit_pct: float = 0.10):
        """
        Args:
            take_profit_pct: 止盈比例，如0.10表示10%
        """
        self.take_profit_pct = take_profit_pct

    def check(self, entry_price: float, current_price: float,
              highest_price: float, shares: int) -> Tuple[str, str]:
        profit_pct = (current_price - entry_price) / entry_price

        if profit_pct >= self.take_profit_pct:
            return "close", f"盈利 {profit_pct*100:.1f}% 达到 {self.take_profit_pct*100:.1f}%"

        return "hold", ""


class TrailingTakeProfit(TakeProfitStrategy):
    """移动止盈（追踪止盈）"""

    def __init__(self, trailing_pct: float = 0.05):
        """
        Args:
            trailing_pct: 从最高点回撤的比例，如0.05表示5%
        """
        self.trailing_pct = trailing_pct

    def check(self, entry_price: float, current_price: float,
              highest_price: float, shares: int) -> Tuple[str, str]:
        profit_pct = (current_price - entry_price) / entry_price

        # 至少盈利5%才启动移动止盈
        if profit_pct < 0.05:
            return "hold", ""

        # 计算从最高点的回撤
        drawdown_from_high = (highest_price - current_price) / highest_price

        if drawdown_from_high >= self.trailing_pct:
            return "close", f"从最高点 {highest_price:.2f} 回撤 {drawdown_from_high*100:.1f}%"

        return "hold", ""


class PartialTakeProfit(TakeProfitStrategy):
    """分批止盈"""

    def __init__(self, profit_levels: List[float] = None,
                 sell_pcts: List[float] = None):
        """
        Args:
            profit_levels: 止盈水平列表，如[0.05, 0.10, 0.15]
            sell_pcts: 每个水平对应的卖出比例，如[0.3, 0.3, 0.4]
        """
        self.profit_levels = profit_levels or [0.05, 0.10, 0.15]
        self.sell_pcts = sell_pcts or [0.3, 0.3, 0.4]

        # 跟踪已触发的止盈水平
        self.triggered_levels = set()

    def check(self, entry_price: float, current_price: float,
              highest_price: float, shares: int) -> Tuple[str, str]:
        profit_pct = (current_price - entry_price) / entry_price

        # 检查是否触发新的止盈水平
        for i, level in enumerate(self.profit_levels):
            if profit_pct >= level and i not in self.triggered_levels:
                self.triggered_levels.add(i)
                sell_pct = self.sell_pcts[i]
                return "reduce", f"盈利 {profit_pct*100:.1f}% 达到 {level*100:.1f}%，卖出 {sell_pct*100:.0f}%"

        return "hold", ""

    def reset(self):
        """重置触发状态"""
        self.triggered_levels.clear()


class DynamicTakeProfit(TakeProfitStrategy):
    """动态止盈（基于波动率调整）"""

    def __init__(self, base_pct: float = 0.10,
                 volatility_multiplier: float = 2.0):
        """
        Args:
            base_pct: 基础止盈比例
            volatility_multiplier: 波动率倍数
        """
        self.base_pct = base_pct
        self.volatility_multiplier = volatility_multiplier

    def check(self, entry_price: float, current_price: float,
              highest_price: float, shares: int,
              market_data: Optional[pd.DataFrame] = None) -> Tuple[str, str]:
        profit_pct = (current_price - entry_price) / entry_price

        # 计算动态止盈水平
        if market_data is not None and len(market_data) >= 20:
            returns = market_data['close'].pct_change().dropna()
            volatility = returns.std() * np.sqrt(252)  # 年化波动率
            dynamic_pct = self.base_pct + volatility * self.volatility_multiplier
        else:
            dynamic_pct = self.base_pct

        if profit_pct >= dynamic_pct:
            return "close", f"盈利 {profit_pct*100:.1f}% 达到动态止盈 {dynamic_pct*100:.1f}%"

        return "hold", ""


class CompositeTakeProfit(TakeProfitStrategy):
    """组合止盈（多个止盈条件同时生效）"""

    def __init__(self, strategies: List[Tuple[TakeProfitStrategy, float]]):
        """
        Args:
            strategies: (策略, 权重) 列表
        """
        self.strategies = strategies

    def check(self, entry_price: float, current_price: float,
              highest_price: float, shares: int) -> Tuple[str, str]:
        for strategy, weight in self.strategies:
            action, reason = strategy.check(
                entry_price, current_price, highest_price, shares
            )
            if action != "hold":
                return action, reason

        return "hold", ""
