"""
backtest 应用服务（v2.8 DDD applications/backtest/services.py）

v2.8 变更：
- run_multi_strategy 从 domains/backtest/services.py 编排层下移（消除 strategy.registry 跨域 import 违规）
- 详见 docs/trae规则/reports/fix-report-2026-06-22.md

v2 plan §3 / ADR-005: 跨领域（backtest + 风险评估）才用 application 编排。
- 回测主体：domains/backtest/BacktestEngine
- 基准对比：domains/backtest/BenchmarkComparator
- PnL 报告：domains/backtest/PnLReportGenerator
- 风险指标：application 层显式调用 risk 应用服务（不直接耦合 domains.risk）
- 跨策略对比：v2.8 下沉到 application 层（依赖 strategy.registry 跨域）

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
        """跨策略基准对比（v2.8 DDD: 编排层下移到 application）

        原位于 domains/backtest/services.py:420，依赖 strategy.registry
        违反 00-project-overview.md 全局硬约束 #4（domain service 不可跨领域直接调用）。
        v2.8 修复：编排逻辑全部下沉到 application 层。

        Args:
            df: K 线数据
            strategy_specs: 策略规格列表 [{"name": "ma_cross", "params": {...}}, ...]
            code: 股票代码
            kline_type: K 线周期
            initial_capital: 初始资金
            execution: 成交模式

        Returns:
            {
                "code": str,
                "kline_type": str,
                "results": List[Dict],   # 每个策略的回测结果
                "comparison": pd.DataFrame,  # 横向对比表
                "best_strategy": str,    # 按 total_return 选最优
                "errors": List[Dict],    # 失败原因
            }
        """
        if self.engine.initial_capital != initial_capital:
            self.engine.initial_capital = initial_capital

        results: List[Dict[str, Any]] = []
        errors: List[Dict[str, str]] = []

        for spec in strategy_specs:
            name = spec.get("name")
            params = spec.get("params") or {}
            if not name:
                errors.append({"name": "<empty>", "error": "策略名不能为空"})
                continue
            try:
                strategy = registry.create(name, params)
            except Exception as e:
                errors.append({"name": name, "error": f"创建策略失败: {e}"})
                continue
            try:
                bt = self.engine.run(
                    df=df, strategy=strategy, code=code,
                    strategy_name=name, kline_type=kline_type,
                    execution=execution,
                )
                result = {
                    "strategy": name,
                    "code": code,
                    "kline_type": kline_type,
                    "params": params,
                    "total_return": bt.total_return,
                    "max_drawdown": bt.max_drawdown,
                    "sharpe_ratio": bt.sharpe_ratio,
                    "win_rate": bt.win_rate,
                    "total_trades": bt.total_trades,
                    "win_trades": bt.win_trades,
                    "final_capital": bt.final_capital,
                    "execution_mode": bt.metrics.get("execution_mode", ""),
                }
                results.append(result)
            except Exception as e:
                errors.append({"name": name, "error": f"回测执行失败: {e}"})

        comparison_df = self.engine.compare_strategies(results) if results else pd.DataFrame()
        best = None
        if results:
            best = max(results, key=lambda r: r.get("total_return", float("-inf")))
            best = best.get("strategy") or best.get("name")

        return {
            "code": code,
            "kline_type": kline_type,
            "results": results,
            "comparison": comparison_df,
            "best_strategy": best,
            "errors": errors,
        }

