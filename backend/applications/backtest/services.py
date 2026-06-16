"""
backtest 应用服务（v2.7 DDD applications/backtest/services.py）

v2 plan §3 / ADR-005: 跨领域（backtest + 风险评估）才用 application 编排。
- 回测主体：domains/backtest/BacktestEngine
- 基准对比：domains/backtest/BenchmarkComparator
- PnL 报告：domains/backtest/PnLReportGenerator
- 风险指标：application 层显式调用 risk 应用服务（不直接耦合 domains.risk）
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

from domains.backtest.services import (
    BacktestEngine,
    BenchmarkComparator,
    PnLReportGenerator,
)
from domains.backtest.evaluation import PerformanceMetrics
from domains.strategy.registry import registry

logger = logging.getLogger(__name__)


@dataclass
class BacktestRequest:
    """回测请求 DTO"""
    df: pd.DataFrame
    code: str
    kline_type: str = "K_DAY"
    strategy_name: str = "ma_cross"
    params: Dict[str, Any] = field(default_factory=dict)
    benchmark_returns: Optional[pd.Series] = None
    initial_capital: float = 1_000_000


@dataclass
class BacktestResponse:
    """回测响应 DTO"""
    strategy: str
    code: str
    kline_type: str
    total_return: float
    sharpe: float
    max_drawdown: float
    win_rate: float
    total_trades: int
    metrics: Dict[str, float] = field(default_factory=dict)
    pnl_report: Dict[str, Any] = field(default_factory=dict)
    benchmark: Optional[Dict[str, float]] = None


class BacktestApplicationService:
    """回测应用服务（编排层）"""

    def __init__(
        self,
        engine: Optional[BacktestEngine] = None,
        benchmark_comparator: Optional[BenchmarkComparator] = None,
        pnl_generator: Optional[PnLReportGenerator] = None,
    ):
        self.engine = engine or BacktestEngine()
        self.benchmark = benchmark_comparator or BenchmarkComparator()
        self.pnl = pnl_generator or PnLReportGenerator()

    def run_backtest(self, req: BacktestRequest) -> BacktestResponse:
        """执行单次回测"""
        strategy = registry.create(req.strategy_name, req.params)
        result = strategy.backtest(
            req.df, code=req.code, initial_capital=req.initial_capital,
        )
        result["strategy"] = req.strategy_name

        equity_curve_data = result.get("equity_curve", [])
        if isinstance(equity_curve_data, list) and len(equity_curve_data) > 0:
            first = equity_curve_data[0]
            if isinstance(first, dict) and "equity" in first:
                equity_series = pd.Series([d["equity"] for d in equity_curve_data])
            else:
                equity_series = pd.Series(equity_curve_data)
        else:
            equity_series = pd.Series([self.engine.initial_capital])
        returns = equity_series.pct_change().dropna()
        metrics = PerformanceMetrics.all_metrics(returns, equity_series)

        pnl_report = self.pnl.summary(result.get("trades", []))

        benchmark_result = None
        if req.benchmark_returns is not None:
            benchmark_result = self.benchmark.compare(returns, req.benchmark_returns)

        return BacktestResponse(
            strategy=req.strategy_name,
            code=req.code,
            kline_type=req.kline_type,
            total_return=result.get("total_return", 0.0),
            sharpe=result.get("sharpe_ratio", metrics.get("sharpe", 0.0)),
            max_drawdown=result.get("max_drawdown", metrics.get("max_drawdown", 0.0)),
            win_rate=result.get("win_rate", 0.0),
            total_trades=result.get("total_trades", 0),
            metrics=metrics,
            pnl_report=pnl_report,
            benchmark=benchmark_result,
        )

    def run_multi_strategy(
        self,
        df: pd.DataFrame,
        strategy_specs: Sequence[Dict[str, Any]],
        code: str = "",
        kline_type: str = "K_DAY",
        initial_capital: float = 1_000_000,
    ) -> Dict[str, Any]:
        """跨策略对比"""
        if self.engine.initial_capital != initial_capital:
            self.engine.initial_capital = initial_capital
        return self.engine.run_multi_strategy(df, strategy_specs, code, kline_type)
