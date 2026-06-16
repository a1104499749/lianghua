"""
回测评价指标（v2.5 DDD domains/backtest/evaluation.py）
"""
from __future__ import annotations

import math
from typing import Dict, List

import numpy as np
import pandas as pd


class PerformanceMetrics:
    """回测性能指标计算"""

    @staticmethod
    def sharpe_ratio(returns: pd.Series, annual_factor: float = 252, risk_free: float = 0.0) -> float:
        if returns.std() == 0 or len(returns) < 2:
            return 0.0
        excess = returns - risk_free / annual_factor
        return float(excess.mean() / returns.std() * math.sqrt(annual_factor))

    @staticmethod
    def sortino_ratio(returns: pd.Series, annual_factor: float = 252, risk_free: float = 0.0) -> float:
        downside = returns[returns < 0]
        if len(downside) < 2 or downside.std() == 0:
            return 0.0
        excess = returns.mean() - risk_free / annual_factor
        return float(excess / downside.std() * math.sqrt(annual_factor))

    @staticmethod
    def max_drawdown(equity: pd.Series) -> float:
        if len(equity) == 0:
            return 0.0
        running_max = equity.cummax()
        drawdown = (equity - running_max) / running_max
        return float(drawdown.min())

    @staticmethod
    def calmar_ratio(returns: pd.Series, equity: pd.Series) -> float:
        mdd = PerformanceMetrics.max_drawdown(equity)
        if mdd == 0:
            return 0.0
        annual = returns.mean() * 252
        return float(annual / abs(mdd))

    @staticmethod
    def all_metrics(returns: pd.Series, equity: pd.Series) -> Dict[str, float]:
        return {
            "sharpe": PerformanceMetrics.sharpe_ratio(returns),
            "sortino": PerformanceMetrics.sortino_ratio(returns),
            "max_drawdown": PerformanceMetrics.max_drawdown(equity),
            "calmar": PerformanceMetrics.calmar_ratio(returns, equity),
            "total_return": float((equity.iloc[-1] / equity.iloc[0] - 1)) if len(equity) > 1 else 0.0,
            "annual_volatility": float(returns.std() * math.sqrt(252)) if len(returns) > 1 else 0.0,
        }
