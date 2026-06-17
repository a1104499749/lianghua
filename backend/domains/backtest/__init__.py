"""
回测上下文（v2.6 DDD domains/backtest/）

v2.6 增量：BE-01 滑点/手续费独立模块
- slippage.py：4 种滑点模型
- commission.py：4 种手续费模型
- transaction_cost.py：组合门面

v2.7 增量：
- pnl_report.py — quantstats 包装
- benchmark.py — 基准对比模块（从 services.py 抽取，符合 01-backend-python.md §1）
"""
from .entities import Backtest, EquityCurve, Trade
from .services import BacktestEngine, PnLReportGenerator
from .benchmark import BenchmarkComparator, BenchmarkResult, COMMON_BENCHMARKS
from .evaluation import PerformanceMetrics
from .slippage import (
    SlippageCalculator, SlippageConfig, SlippageModel, make_default_slippage,
)
from .commission import (
    CommissionCalculator, CommissionConfig, CommissionModel, make_default_commission,
)
from .transaction_cost import (
    TransactionCostModel, TradeCostBreakdown,
)
from .pnl_report import (
    calc_extended_metrics,
    equity_to_returns,
    generate_quantstats_html,
    is_quantstats_available,
)

__all__ = [
    "Backtest", "EquityCurve", "Trade",
    "BacktestEngine", "PnLReportGenerator",
    "BenchmarkComparator", "BenchmarkResult", "COMMON_BENCHMARKS",
    "PerformanceMetrics",
    "SlippageCalculator", "SlippageConfig", "SlippageModel", "make_default_slippage",
    "CommissionCalculator", "CommissionConfig", "CommissionModel", "make_default_commission",
    "TransactionCostModel", "TradeCostBreakdown",
    "calc_extended_metrics",
    "equity_to_returns",
    "generate_quantstats_html",
    "is_quantstats_available",
]
