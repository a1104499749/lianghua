"""
风险指标计算模块
实现VaR、CVaR、最大回撤、波动率、夏普比率等风险指标计算
"""

import pandas as pd
import numpy as np
from typing import Optional, Dict, Tuple
from scipy import stats


class RiskMetrics:
    """风险指标计算器"""

    def __init__(self, risk_free_rate: float = 0.03):
        """
        Args:
            risk_free_rate: 无风险利率，默认3%
        """
        self.risk_free_rate = risk_free_rate

    def calculate_all(self, returns: pd.Series,
                     benchmark_returns: Optional[pd.Series] = None) -> Dict[str, float]:
        """
        计算所有风险指标

        Args:
            returns: 策略收益率序列
            benchmark_returns: 基准收益率序列

        Returns:
            风险指标字典
        """
        metrics = {}

        # 基础指标
        metrics['total_return'] = self.total_return(returns)
        metrics['annual_return'] = self.annual_return(returns)
        metrics['annual_volatility'] = self.annual_volatility(returns)

        # 风险调整指标
        metrics['sharpe_ratio'] = self.sharpe_ratio(returns)
        metrics['sortino_ratio'] = self.sortino_ratio(returns)
        metrics['calmar_ratio'] = self.calmar_ratio(returns)

        # 回撤指标
        metrics['max_drawdown'] = self.max_drawdown(returns)
        metrics['max_drawdown_duration'] = self.max_drawdown_duration(returns)

        # VaR指标
        metrics['var_95'] = self.var(returns, 0.05)
        metrics['var_99'] = self.var(returns, 0.01)
        metrics['cvar_95'] = self.cvar(returns, 0.05)
        metrics['cvar_99'] = self.cvar(returns, 0.01)

        # 交易统计
        metrics['win_rate'] = self.win_rate(returns)
        metrics['profit_factor'] = self.profit_factor(returns)
        metrics['avg_win'] = self.avg_win(returns)
        metrics['avg_loss'] = self.avg_loss(returns)
        metrics['max_win'] = returns.max() if len(returns) > 0 else 0
        metrics['max_loss'] = returns.min() if len(returns) > 0 else 0

        # 基准对比指标
        if benchmark_returns is not None and len(benchmark_returns) > 0:
            metrics['beta'] = self.beta(returns, benchmark_returns)
            metrics['alpha'] = self.alpha(returns, benchmark_returns)
            metrics['information_ratio'] = self.information_ratio(returns, benchmark_returns)
            metrics['tracking_error'] = self.tracking_error(returns, benchmark_returns)
            metrics['excess_return'] = metrics['annual_return'] - self.annual_return(benchmark_returns)

        return metrics

    def total_return(self, returns: pd.Series) -> float:
        """累计收益率"""
        if len(returns) == 0:
            return 0
        return (1 + returns).prod() - 1

    def annual_return(self, returns: pd.Series, trading_days: int = 252) -> float:
        """年化收益率"""
        if len(returns) == 0:
            return 0

        total = self.total_return(returns)
        n_years = len(returns) / trading_days

        if n_years <= 0:
            return 0

        return (1 + total) ** (1 / n_years) - 1

    def annual_volatility(self, returns: pd.Series, trading_days: int = 252) -> float:
        """年化波动率"""
        if len(returns) == 0:
            return 0

        return returns.std() * np.sqrt(trading_days)

    def sharpe_ratio(self, returns: pd.Series, trading_days: int = 252) -> float:
        """夏普比率"""
        if len(returns) == 0:
            return 0

        annual_ret = self.annual_return(returns, trading_days)
        annual_vol = self.annual_volatility(returns, trading_days)

        if annual_vol == 0:
            return 0

        return (annual_ret - self.risk_free_rate) / annual_vol

    def sortino_ratio(self, returns: pd.Series, trading_days: int = 252) -> float:
        """索提诺比率（只考虑下行风险）"""
        if len(returns) == 0:
            return 0

        annual_ret = self.annual_return(returns, trading_days)

        # 计算下行波动率
        downside_returns = returns[returns < 0]
        if len(downside_returns) == 0:
            return float('inf') if annual_ret > self.risk_free_rate else 0

        downside_vol = downside_returns.std() * np.sqrt(trading_days)

        if downside_vol == 0:
            return 0

        return (annual_ret - self.risk_free_rate) / downside_vol

    def calmar_ratio(self, returns: pd.Series, trading_days: int = 252) -> float:
        """卡尔马比率（收益/最大回撤）"""
        if len(returns) == 0:
            return 0

        annual_ret = self.annual_return(returns, trading_days)
        max_dd = self.max_drawdown(returns)

        if max_dd == 0:
            return float('inf') if annual_ret > 0 else 0

        return annual_ret / abs(max_dd)

    def max_drawdown(self, returns: pd.Series) -> float:
        """最大回撤"""
        if len(returns) == 0:
            return 0

        cumulative = (1 + returns).cumprod()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative - running_max) / running_max

        return drawdown.min()

    def max_drawdown_duration(self, returns: pd.Series) -> int:
        """最大回撤持续期（天数）"""
        if len(returns) == 0:
            return 0

        cumulative = (1 + returns).cumprod()
        running_max = cumulative.expanding().max()

        # 找到回撤期
        in_drawdown = cumulative < running_max
        drawdown_periods = []
        current_period = 0

        for is_dd in in_drawdown:
            if is_dd:
                current_period += 1
            else:
                if current_period > 0:
                    drawdown_periods.append(current_period)
                current_period = 0

        if current_period > 0:
            drawdown_periods.append(current_period)

        return max(drawdown_periods) if drawdown_periods else 0

    def var(self, returns: pd.Series, alpha: float = 0.05) -> float:
        """
        Value at Risk (VaR)

        Args:
            returns: 收益率序列
            alpha: 置信水平，如0.05表示95% VaR

        Returns:
            VaR值
        """
        if len(returns) == 0:
            return 0

        return np.percentile(returns, alpha * 100)

    def cvar(self, returns: pd.Series, alpha: float = 0.05) -> float:
        """
        Conditional VaR (CVaR) / Expected Shortfall

        Args:
            returns: 收益率序列
            alpha: 置信水平

        Returns:
            CVaR值
        """
        if len(returns) == 0:
            return 0

        var_value = self.var(returns, alpha)
        tail_returns = returns[returns <= var_value]

        if len(tail_returns) == 0:
            return var_value

        return tail_returns.mean()

    def beta(self, returns: pd.Series, benchmark_returns: pd.Series) -> float:
        """Beta系数"""
        if len(returns) < 2 or len(benchmark_returns) < 2:
            return 1.0

        # 对齐长度
        min_len = min(len(returns), len(benchmark_returns))
        returns = returns.iloc[-min_len:]
        benchmark_returns = benchmark_returns.iloc[-min_len:]

        covariance = np.cov(returns, benchmark_returns)[0][1]
        benchmark_variance = benchmark_returns.var()

        if benchmark_variance == 0:
            return 1.0

        return covariance / benchmark_variance

    def alpha(self, returns: pd.Series, benchmark_returns: pd.Series,
             trading_days: int = 252) -> float:
        """Alpha（超额收益）"""
        if len(returns) == 0 or len(benchmark_returns) == 0:
            return 0

        beta_value = self.beta(returns, benchmark_returns)
        annual_ret = self.annual_return(returns, trading_days)
        benchmark_annual_ret = self.annual_return(benchmark_returns, trading_days)

        return annual_ret - (self.risk_free_rate + beta_value * (benchmark_annual_ret - self.risk_free_rate))

    def information_ratio(self, returns: pd.Series,
                         benchmark_returns: pd.Series,
                         trading_days: int = 252) -> float:
        """信息比率"""
        if len(returns) == 0 or len(benchmark_returns) == 0:
            return 0

        # 计算超额收益
        min_len = min(len(returns), len(benchmark_returns))
        excess_returns = returns.iloc[-min_len:] - benchmark_returns.iloc[-min_len:]

        tracking_err = self.tracking_error(returns, benchmark_returns, trading_days)

        if tracking_err == 0:
            return 0

        excess_annual = excess_returns.mean() * trading_days
        return excess_annual / tracking_err

    def tracking_error(self, returns: pd.Series,
                      benchmark_returns: pd.Series,
                      trading_days: int = 252) -> float:
        """跟踪误差"""
        if len(returns) == 0 or len(benchmark_returns) == 0:
            return 0

        min_len = min(len(returns), len(benchmark_returns))
        excess_returns = returns.iloc[-min_len:] - benchmark_returns.iloc[-min_len:]

        return excess_returns.std() * np.sqrt(trading_days)

    def win_rate(self, returns: pd.Series) -> float:
        """胜率"""
        if len(returns) == 0:
            return 0

        wins = (returns > 0).sum()
        return wins / len(returns)

    def profit_factor(self, returns: pd.Series) -> float:
        """盈亏比"""
        if len(returns) == 0:
            return 0

        gains = returns[returns > 0].sum()
        losses = abs(returns[returns < 0].sum())

        if losses == 0:
            return float('inf') if gains > 0 else 0

        return gains / losses

    def avg_win(self, returns: pd.Series) -> float:
        """平均盈利"""
        wins = returns[returns > 0]
        return wins.mean() if len(wins) > 0 else 0

    def avg_loss(self, returns: pd.Series) -> float:
        """平均亏损"""
        losses = returns[returns < 0]
        return losses.mean() if len(losses) > 0 else 0

    def tail_ratio(self, returns: pd.Series) -> float:
        """尾部比率（95%分位数 / 5%分位数）"""
        if len(returns) < 20:
            return 1.0

        q95 = np.percentile(returns, 95)
        q5 = np.percentile(returns, 5)

        if q5 == 0:
            return float('inf') if q95 > 0 else 0

        return abs(q95 / q5)

    def skewness(self, returns: pd.Series) -> float:
        """偏度"""
        if len(returns) < 3:
            return 0

        return returns.skew()

    def kurtosis(self, returns: pd.Series) -> float:
        """峰度"""
        if len(returns) < 4:
            return 0

        return returns.kurtosis()

    def ulcer_index(self, returns: pd.Series) -> float:
        """溃疡指数（衡量回撤深度和持续时间）"""
        if len(returns) == 0:
            return 0

        cumulative = (1 + returns).cumprod()
        running_max = cumulative.expanding().max()
        drawdown_pct = (cumulative - running_max) / running_max * 100

        return np.sqrt((drawdown_pct ** 2).mean())

    def gain_to_pain_ratio(self, returns: pd.Series) -> float:
        """收益痛苦比"""
        if len(returns) == 0:
            return 0

        total_gain = returns.sum()
        pain = np.sqrt((returns[returns < 0] ** 2).sum())

        if pain == 0:
            return float('inf') if total_gain > 0 else 0

        return total_gain / pain
