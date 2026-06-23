"""
DAG 数据提供者模块（Phase 1）

各类资产数据的具体加载/计算提供者基类与注册表。

Phase 3a 新增：
- SignalProvider: 信号数据提供者
- PortfolioProvider: 持仓数据提供者
- RiskProvider: 风控数据提供者
- AlertProvider: 预警数据提供者
- BacktestProvider: 回测数据提供者
- RealtimeProvider: 实时数据提供者
"""
from __future__ import annotations

from data_infrastructure.dag.providers.alert_provider import AlertProvider
from data_infrastructure.dag.providers.backtest_provider import BacktestProvider
from data_infrastructure.dag.providers.base import DataProvider
from data_infrastructure.dag.providers.factor_provider import FactorProvider
from data_infrastructure.dag.providers.kline_provider import KLineProvider
from data_infrastructure.dag.providers.portfolio_provider import PortfolioProvider
from data_infrastructure.dag.providers.realtime_provider import RealtimeProvider
from data_infrastructure.dag.providers.registry import ProviderRegistry
from data_infrastructure.dag.providers.risk_provider import RiskProvider
from data_infrastructure.dag.providers.signal_provider import SignalProvider

__all__ = [
    "DataProvider",
    "KLineProvider",
    "FactorProvider",
    "SignalProvider",
    "PortfolioProvider",
    "RiskProvider",
    "AlertProvider",
    "BacktestProvider",
    "RealtimeProvider",
    "ProviderRegistry",
]
