"""
backtest 应用服务（v2.7 DDD applications/backtest/services.py）

v2 plan §3 / ADR-005: 跨领域（backtest + 风险评估）才用 application 编排。
- 回测主体：domains/backtest/BacktestEngine
- 基准对比：domains/backtest/BenchmarkComparator
- PnL 报告：domains/backtest/PnLReportGenerator
- 风险指标：application 层显式调用 risk 应用服务（不直接耦合 domains.risk）

v2.7 修复：
- 不再调用 strategy.backtest()（BaseStrategy 无此方法）
- 改为通过 BacktestEngine.run(strategy=strategy) 编排
- 支持日线 T+1 / 1min T+0 成交模式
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
    execution: Optional[str] = None  # T+1 / T+0，None 时按 kline_type 自动选择


@dataclass
class BacktestResponse:
    """回测响应 DTO"""
    strategy: str
    code: str
    kline_type: str
    execution_mode: str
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
        repository: Optional[Any] = None,
    ):
        self.engine = engine or BacktestEngine()
        self.benchmark = benchmark_comparator or BenchmarkComparator()
        self.pnl = pnl_generator or PnLReportGenerator()
        self.repository = repository  # 可选：SQLiteBacktestRepository 持久化回测结果

    def run_backtest(self, req: BacktestRequest) -> BacktestResponse:
        """执行单次回测

        v2.7: 通过 BacktestEngine.run(strategy=...) 编排，
              不再调用 strategy.backtest()（BaseStrategy 无此方法）
        """
        # 同步引擎初始资金
        if self.engine.initial_capital != req.initial_capital:
            self.engine.initial_capital = req.initial_capital

        # 创建策略实例
        strategy = registry.create(req.strategy_name, req.params)

        # 通过引擎执行回测（自动按 kline_type 选择 T+1/T+0）
        bt = self.engine.run(
            df=req.df, strategy=strategy, code=req.code,
            strategy_name=req.strategy_name, kline_type=req.kline_type,
            execution=req.execution,
        )

        # 计算扩展指标
        equity_series = pd.Series(bt.equity_curve.equity) if bt.equity_curve else pd.Series([self.engine.initial_capital])
        returns = equity_series.pct_change().dropna()
        metrics = PerformanceMetrics.all_metrics(returns, equity_series)
        metrics["execution_mode"] = bt.metrics.get("execution_mode", "")
        metrics["annual_factor"] = bt.metrics.get("annual_factor", 252)

        # PnL 报告
        pnl_report = self.pnl.summary(bt.trades, bt.equity_curve)

        # 基准对比
        benchmark_result = None
        if req.benchmark_returns is not None:
            benchmark_result = self.benchmark.compare(returns, req.benchmark_returns)

        return BacktestResponse(
            strategy=req.strategy_name,
            code=req.code,
            kline_type=req.kline_type,
            execution_mode=bt.metrics.get("execution_mode", ""),
            total_return=bt.total_return,
            sharpe=bt.sharpe_ratio,
            max_drawdown=bt.max_drawdown,
            win_rate=bt.win_rate,
            total_trades=bt.total_trades,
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
        execution: Optional[str] = None,
    ) -> Dict[str, Any]:
        """跨策略对比"""
        if self.engine.initial_capital != initial_capital:
            self.engine.initial_capital = initial_capital
        return self.engine.run_multi_strategy(
            df, strategy_specs, code=code,
            kline_type=kline_type, execution=execution,
        )
