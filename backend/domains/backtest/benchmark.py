"""
基准对比模块（v2.7 DDD domains/backtest/benchmark.py）

v2 plan §2.2 ADR-004 / 01-backend-python.md §1: domains/backtest/ 必须
包含 benchmark.py + pnl_report.py。本模块从 services.py 抽取
BenchmarkComparator 并增强：

- 6 个预设基准指数（CSI300/CSI500/GEM/SSE/SZSE/STAR50）
- 16 项对比指标（alpha/beta/IR/tracking_error/sharpe/...）
- 支持 BenchmarkResult 数据类输出
- 纯 DDD 实现，不依赖 core/
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np
import pandas as pd


# ────────── 预设基准 ──────────

COMMON_BENCHMARKS: Dict[str, str] = {
    "CSI300": "SH.000300",     # 沪深 300
    "CSIE500": "SH.000905",    # 中证 500
    "GEM": "SZ.399006",        # 创业板指
    "SSE": "SH.000001",        # 上证指数
    "SZSE": "SZ.399001",       # 深证成指
    "STAR50": "SH.000688",     # 科创 50
}

# 年化因子（按交易日）
ANNUALIZATION_FACTOR = 252


@dataclass
class BenchmarkResult:
    """基准对比结果（16 项指标）"""
    benchmark_code: str = ""
    benchmark_name: str = ""
    alpha: float = 0.0
    beta: float = 0.0
    information_ratio: float = 0.0
    tracking_error: float = 0.0
    sharpe: float = 0.0
    benchmark_sharpe: float = 0.0
    max_drawdown: float = 0.0
    benchmark_max_drawdown: float = 0.0
    total_return: float = 0.0
    benchmark_return: float = 0.0
    excess_return: float = 0.0
    annual_return: float = 0.0
    benchmark_annual_return: float = 0.0
    annual_excess_return: float = 0.0
    correlation: float = 0.0
    win_rate_vs_benchmark: float = 0.0

    def as_dict(self) -> Dict[str, float]:
        return {
            "benchmark_code": self.benchmark_code,
            "benchmark_name": self.benchmark_name,
            "alpha": round(self.alpha, 6),
            "beta": round(self.beta, 6),
            "information_ratio": round(self.information_ratio, 6),
            "tracking_error": round(self.tracking_error, 6),
            "sharpe": round(self.sharpe, 6),
            "benchmark_sharpe": round(self.benchmark_sharpe, 6),
            "max_drawdown": round(self.max_drawdown, 6),
            "benchmark_max_drawdown": round(self.benchmark_max_drawdown, 6),
            "total_return": round(self.total_return, 6),
            "benchmark_return": round(self.benchmark_return, 6),
            "excess_return": round(self.excess_return, 6),
            "annual_return": round(self.annual_return, 6),
            "benchmark_annual_return": round(self.benchmark_annual_return, 6),
            "annual_excess_return": round(self.annual_excess_return, 6),
            "correlation": round(self.correlation, 6),
            "win_rate_vs_benchmark": round(self.win_rate_vs_benchmark, 6),
        }


def _calc_sharpe(returns: pd.Series, annual_factor: int = ANNUALIZATION_FACTOR) -> float:
    """计算夏普比率（年化，无风险利率=0）"""
    if len(returns) < 2 or returns.std() == 0:
        return 0.0
    return float(returns.mean() / returns.std() * math.sqrt(annual_factor))


def _calc_max_drawdown(returns: pd.Series) -> float:
    """计算最大回撤"""
    if len(returns) == 0:
        return 0.0
    equity = (1 + returns).cumprod()
    peak = equity.cummax()
    dd = (equity - peak) / peak
    return float(dd.min())


def _calc_annual_return(returns: pd.Series, annual_factor: int = ANNUALIZATION_FACTOR) -> float:
    """计算年化收益"""
    if len(returns) == 0:
        return 0.0
    total = float((1 + returns).prod() - 1)
    n_periods = len(returns)
    if n_periods == 0:
        return 0.0
    return (1 + total) ** (annual_factor / n_periods) - 1


class BenchmarkComparator:
    """策略 vs 基准对比器（DDD 纯净实现）

    v2.7: 从 services.py 抽取到独立的 benchmark.py 模块，
    符合 01-backend-python.md §1 目录布局要求。

    用法：
        comparator = BenchmarkComparator()
        result = comparator.compare(strategy_returns, benchmark_returns)
        # 或指定基准代码
        result = comparator.compare_with_code(
            strategy_returns, benchmark_returns,
            benchmark_code="SH.000300", benchmark_name="沪深300",
        )
    """

    @staticmethod
    def compare(
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series,
    ) -> Dict[str, float]:
        """计算 alpha / beta / 信息比率（轻量接口）

        Args:
            strategy_returns: 策略日收益率序列
            benchmark_returns: 基准日收益率序列

        Returns:
            包含 alpha/beta/ir/excess_return 的字典
        """
        s = strategy_returns.dropna()
        b = benchmark_returns.dropna()
        common = s.index.intersection(b.index)
        if len(common) < 5:
            return {"alpha": 0.0, "beta": 0.0, "ir": 0.0, "excess_return": 0.0}

        s = s.loc[common]
        b = b.loc[common]

        # 协方差/方差
        cov = s.cov(b)
        var = b.var()
        beta = cov / var if var > 0 else 0.0

        # alpha = 平均超额收益（年化）
        excess = s - b
        alpha = excess.mean() * ANNUALIZATION_FACTOR

        # IR = 超额收益均值 / 超额收益标准差（年化）
        excess_std = excess.std()
        ir = (excess.mean() / excess_std) * math.sqrt(ANNUALIZATION_FACTOR) if excess_std > 0 else 0.0

        return {
            "alpha": float(alpha),
            "beta": float(beta),
            "ir": float(ir),
            "excess_return": float(excess.sum()),
        }

    @staticmethod
    def compare_full(
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series,
        benchmark_code: str = "",
        benchmark_name: str = "",
    ) -> BenchmarkResult:
        """完整 16 项指标对比

        Args:
            strategy_returns: 策略日收益率序列
            benchmark_returns: 基准日收益率序列
            benchmark_code: 基准代码（用于结果标识）
            benchmark_name: 基准名称（用于结果标识）

        Returns:
            BenchmarkResult 数据类
        """
        s = strategy_returns.dropna()
        b = benchmark_returns.dropna()
        common = s.index.intersection(b.index)

        if len(common) < 5:
            return BenchmarkResult(
                benchmark_code=benchmark_code,
                benchmark_name=benchmark_name,
            )

        s = s.loc[common]
        b = b.loc[common]
        excess = s - b

        # beta / alpha
        cov = s.cov(b)
        var = b.var()
        beta = float(cov / var) if var > 0 else 0.0
        alpha = float(excess.mean() * ANNUALIZATION_FACTOR)

        # 信息比率 / 跟踪误差
        excess_std = excess.std()
        ir = float((excess.mean() / excess_std) * math.sqrt(ANNUALIZATION_FACTOR)) if excess_std > 0 else 0.0
        tracking_error = float(excess_std * math.sqrt(ANNUALIZATION_FACTOR)) if excess_std > 0 else 0.0

        # 夏普
        sharpe = _calc_sharpe(s)
        benchmark_sharpe = _calc_sharpe(b)

        # 最大回撤
        max_dd = _calc_max_drawdown(s)
        benchmark_max_dd = _calc_max_drawdown(b)

        # 收益
        total_return = float((1 + s).prod() - 1)
        benchmark_return = float((1 + b).prod() - 1)
        excess_return = float(total_return - benchmark_return)

        # 年化
        annual_ret = _calc_annual_return(s)
        benchmark_annual_ret = _calc_annual_return(b)
        annual_excess = float(annual_ret - benchmark_annual_ret)

        # 相关性
        correlation = float(s.corr(b)) if len(s) > 1 else 0.0

        # 跑赢基准比例
        win_rate = float((excess > 0).sum() / len(excess)) if len(excess) > 0 else 0.0

        return BenchmarkResult(
            benchmark_code=benchmark_code,
            benchmark_name=benchmark_name,
            alpha=alpha,
            beta=beta,
            information_ratio=ir,
            tracking_error=tracking_error,
            sharpe=sharpe,
            benchmark_sharpe=benchmark_sharpe,
            max_drawdown=max_dd,
            benchmark_max_drawdown=benchmark_max_dd,
            total_return=total_return,
            benchmark_return=benchmark_return,
            excess_return=excess_return,
            annual_return=annual_ret,
            benchmark_annual_return=benchmark_annual_ret,
            annual_excess_return=annual_excess,
            correlation=correlation,
            win_rate_vs_benchmark=win_rate,
        )

    @staticmethod
    def compare_with_code(
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series,
        benchmark_code: str,
        benchmark_name: str = "",
    ) -> BenchmarkResult:
        """指定基准代码的完整对比（便捷方法）"""
        return BenchmarkComparator.compare_full(
            strategy_returns=strategy_returns,
            benchmark_returns=benchmark_returns,
            benchmark_code=benchmark_code,
            benchmark_name=benchmark_name,
        )

    @staticmethod
    def resolve_benchmark_code(name: str) -> Optional[str]:
        """按预设名称解析基准代码

        Args:
            name: 预设名（CSI300/CSIE500/GEM/SSE/SZSE/STAR50）或直接代码

        Returns:
            基准代码（如 SH.000300），未找到返回 None
        """
        if name in COMMON_BENCHMARKS:
            return COMMON_BENCHMARKS[name]
        # 直接代码格式（SH.xxx / SZ.xxx）
        if "." in name and name.split(".")[0] in ("SH", "SZ"):
            return name
        return None

    @staticmethod
    def list_preset_benchmarks() -> Dict[str, str]:
        """列出所有预设基准"""
        return dict(COMMON_BENCHMARKS)


__all__ = [
    "BenchmarkComparator",
    "BenchmarkResult",
    "COMMON_BENCHMARKS",
    "ANNUALIZATION_FACTOR",
]
