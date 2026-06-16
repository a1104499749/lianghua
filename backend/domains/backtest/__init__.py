"""
回测上下文（v2.6 DDD domains/backtest/）

v2.6 增量：BE-01 滑点/手续费独立模块
- slippage.py：4 种滑点模型
- commission.py：4 种手续费模型
- transaction_cost.py：组合门面
"""
from .entities import Backtest, EquityCurve, Trade
from .services import BacktestEngine, BenchmarkComparator, PnLReportGenerator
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

__all__ = [
    "Backtest", "EquityCurve", "Trade",
    "BacktestEngine", "BenchmarkComparator", "PnLReportGenerator",
    "PerformanceMetrics",
    "SlippageCalculator", "SlippageConfig", "SlippageModel", "make_default_slippage",
    "CommissionCalculator", "CommissionConfig", "CommissionModel", "make_default_commission",
    "TransactionCostModel", "TradeCostBreakdown",
]
