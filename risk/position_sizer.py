"""
仓位管理模块
支持多种仓位管理策略：固定仓位、凯利公式、波动率倒数法
"""

import pandas as pd
import numpy as np
from abc import ABC, abstractmethod
from typing import Optional


class PositionSizer(ABC):
    """仓位管理基类"""

    @abstractmethod
    def calculate(self, portfolio_value: float, price: float,
                  market_data: Optional[pd.DataFrame] = None) -> int:
        """
        计算建议仓位大小

        Args:
            portfolio_value: 投资组合总价值
            price: 股票价格
            market_data: 市场数据

        Returns:
            建议股数
        """
        pass


class FixedPositionSizer(PositionSizer):
    """固定仓位管理"""

    def __init__(self, position_pct: float = 0.1):
        """
        Args:
            position_pct: 单只股票占总资金的比例，如0.1表示10%
        """
        self.position_pct = position_pct

    def calculate(self, portfolio_value: float, price: float,
                  market_data: Optional[pd.DataFrame] = None) -> int:
        if price <= 0:
            return 0

        position_value = portfolio_value * self.position_pct
        shares = int(position_value / price)

        # 取整到100股（A股整手）
        shares = (shares // 100) * 100

        return max(shares, 0)


class KellyPositionSizer(PositionSizer):
    """凯利公式仓位管理"""

    def __init__(self, kelly_fraction: float = 0.5):
        """
        Args:
            kelly_fraction: 凯利公式分数，保守起见使用0.5（半凯利）
        """
        self.kelly_fraction = kelly_fraction

    def calculate(self, portfolio_value: float, price: float,
                  market_data: Optional[pd.DataFrame] = None) -> int:
        if price <= 0 or market_data is None or len(market_data) < 20:
            # 无数据时使用默认仓位
            return int(portfolio_value * 0.1 / price // 100) * 100

        # 计算历史胜率和盈亏比
        returns = market_data['close'].pct_change().dropna()
        wins = returns[returns > 0]
        losses = returns[returns < 0]

        if len(wins) == 0 or len(losses) == 0:
            return int(portfolio_value * 0.1 / price // 100) * 100

        win_rate = len(wins) / len(returns)
        avg_win = wins.mean()
        avg_loss = abs(losses.mean())

        if avg_loss == 0:
            return int(portfolio_value * 0.1 / price // 100) * 100

        # 凯利公式: f = (p * b - q) / b
        # p = 胜率, q = 败率, b = 盈亏比
        b = avg_win / avg_loss
        kelly_pct = (win_rate * b - (1 - win_rate)) / b

        # 应用凯利分数（保守）
        kelly_pct = kelly_pct * self.kelly_fraction

        # 限制仓位范围
        kelly_pct = max(0.02, min(kelly_pct, 0.25))  # 2%-25%

        position_value = portfolio_value * kelly_pct
        shares = int(position_value / price)

        # 取整到100股
        shares = (shares // 100) * 100

        return max(shares, 0)


class VolatilityPositionSizer(PositionSizer):
    """波动率倒数法仓位管理"""

    def __init__(self, volatility_target: float = 0.02,
                 lookback_period: int = 20):
        """
        Args:
            volatility_target: 目标波动率，如0.02表示2%
            lookback_period: 波动率计算回看周期
        """
        self.volatility_target = volatility_target
        self.lookback_period = lookback_period

    def calculate(self, portfolio_value: float, price: float,
                  market_data: Optional[pd.DataFrame] = None) -> int:
        if price <= 0:
            return 0

        # 计算波动率
        if market_data is not None and len(market_data) >= self.lookback_period:
            returns = market_data['close'].pct_change().dropna()
            volatility = returns.iloc[-self.lookback_period:].std()
        else:
            # 默认波动率
            volatility = 0.03

        if volatility == 0:
            volatility = 0.03

        # 波动率倒数法: 仓位 = 目标波动率 / 实际波动率
        position_pct = self.volatility_target / volatility

        # 限制仓位范围
        position_pct = max(0.02, min(position_pct, 0.30))  # 2%-30%

        position_value = portfolio_value * position_pct
        shares = int(position_value / price)

        # 取整到100股
        shares = (shares // 100) * 100

        return max(shares, 0)


class RiskParityPositionSizer(PositionSizer):
    """风险平价仓位管理"""

    def __init__(self, risk_budget: float = 0.01):
        """
        Args:
            risk_budget: 风险预算，如0.01表示1%
        """
        self.risk_budget = risk_budget

    def calculate(self, portfolio_value: float, price: float,
                  market_data: Optional[pd.DataFrame] = None) -> int:
        if price <= 0:
            return 0

        # 计算波动率
        if market_data is not None and len(market_data) >= 20:
            returns = market_data['close'].pct_change().dropna()
            volatility = returns.iloc[-20:].std()
        else:
            volatility = 0.03

        if volatility == 0:
            volatility = 0.03

        # 风险平价: 仓位 = 风险预算 / 波动率
        position_pct = self.risk_budget / volatility

        # 限制仓位范围
        position_pct = max(0.02, min(position_pct, 0.30))

        position_value = portfolio_value * position_pct
        shares = int(position_value / price)

        # 取整到100股
        shares = (shares // 100) * 100

        return max(shares, 0)


class MaxPositionSizer(PositionSizer):
    """最大仓位限制（装饰器模式）"""

    def __init__(self, base_sizer: PositionSizer,
                 max_position_pct: float = 0.3):
        """
        Args:
            base_sizer: 基础仓位管理器
            max_position_pct: 最大仓位比例
        """
        self.base_sizer = base_sizer
        self.max_position_pct = max_position_pct

    def calculate(self, portfolio_value: float, price: float,
                  market_data: Optional[pd.DataFrame] = None) -> int:
        # 计算基础仓位
        base_shares = self.base_sizer.calculate(portfolio_value, price, market_data)

        # 计算最大仓位
        max_shares = int(portfolio_value * self.max_position_pct / price // 100) * 100

        # 取较小值
        return min(base_shares, max_shares)
