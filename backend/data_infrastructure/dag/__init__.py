"""
DAG 调度引擎模块（Phase 1）

负责数据资产的依赖图管理、优先级调度和生命周期控制。

Phase 3a 升级：
- create_default_dag_engine() 注册全部 8 类 Provider
- 注册完整的类型依赖图
- 集成血缘追踪器、版本管理器、可观测中心、质量引擎
"""
from __future__ import annotations

import logging
from typing import Optional

from data_infrastructure.assets.base import AssetType
from data_infrastructure.dag.engine import DAGEngine, DAGEngineImpl
from data_infrastructure.dag.priority_queue import PriorityQueue, PriorityQueueImpl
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

logger = logging.getLogger(__name__)

__all__ = [
    "DAGEngine",
    "DAGEngineImpl",
    "PriorityQueue",
    "PriorityQueueImpl",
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
    "create_default_dag_engine",
]


def create_default_dag_engine(
    market_data_repo: Optional[object] = None,
    prefetch_service: Optional[object] = None,
    factor_calculator: Optional[object] = None,
    signal_service: Optional[object] = None,
    portfolio_service: Optional[object] = None,
    risk_service: Optional[object] = None,
    alert_service: Optional[object] = None,
    backtest_service: Optional[object] = None,
    realtime_service: Optional[object] = None,
    lineage_tracker: Optional[object] = None,
    version_manager: Optional[object] = None,
    observability_center: Optional[object] = None,
    quality_engine: Optional[object] = None,
    auto_start: bool = True,
) -> DAGEngineImpl:
    """创建并初始化默认的 DAG 引擎（Phase 3a 完整版）

    工厂函数，负责：
    1. 创建 ProviderRegistry
    2. 注册全部 8 类 Provider：
       - KLineProvider（K 线）
       - FactorProvider（因子）
       - SignalProvider（信号）
       - PortfolioProvider（持仓）
       - RiskProvider（风控）
       - AlertProvider（预警）
       - BacktestProvider（回测）
       - RealtimeProvider（实时数据）
    3. 创建 DAGEngineImpl
    4. 注册完整的类型级依赖关系：
       - FACTOR depends_on KLINE
       - SIGNAL depends_on FACTOR
       - RISK depends_on KLINE + FACTOR + POSITION
       - ALERT depends_on SIGNAL + REALTIME_QUOTE
       - BACKTEST depends_on KLINE + FACTOR + STRATEGY
    5. 集成血缘追踪器、版本管理器、可观测中心、质量引擎
    6. 可选：启动调度线程

    Args:
        market_data_repo: 市场数据仓储实例（用于创建 KLineProvider）。
        prefetch_service: 分层预取服务实例（可选，传入 KLineProvider）。
        factor_calculator: 因子计算器（可选，传入 FactorProvider）。
        signal_service: 信号应用服务（可选，传入 SignalProvider）。
        portfolio_service: 持仓应用服务（可选，传入 PortfolioProvider）。
        risk_service: 风控应用服务（可选，传入 RiskProvider）。
        alert_service: 预警应用服务（可选，传入 AlertProvider）。
        backtest_service: 回测应用服务（可选，传入 BacktestProvider）。
        realtime_service: 实时订阅服务（可选，传入 RealtimeProvider）。
        lineage_tracker: 血缘追踪器实例（可选）。
        version_manager: 版本管理器实例（可选）。
        observability_center: 可观测中心实例（可选）。
        quality_engine: 质量引擎实例（可选）。
        auto_start: 是否自动启动调度线程（默认 True）。

    Returns:
        已初始化的 DAGEngineImpl 实例
    """
    # 1. 创建 ProviderRegistry
    providers = ProviderRegistry()

    # 2. 注册 KLineProvider
    if market_data_repo is None:
        # 使用 mock 版本，返回简单的 K 线数据
        class _MockMarketDataRepo:
            """Mock 市场数据仓储"""

            def get_kline(self, code: str, kline_type: str, adjust: str = "NONE") -> object:
                import pandas as pd
                data = []
                for i in range(50):
                    data.append({
                        "time_key": f"2024-01-{min(i+1, 31):02d}",
                        "open": 100.0 + i * 0.5,
                        "high": 102.0 + i * 0.5,
                        "low": 98.0 + i * 0.5,
                        "close": 101.0 + i * 0.5,
                        "volume": 10000 + i * 100,
                        "turnover": 1000000.0 + i * 1000.0,
                    })
                return pd.DataFrame(data)

        market_data_repo = _MockMarketDataRepo()

    kline_provider = KLineProvider(
        market_data_repo=market_data_repo,
        prefetch_service=prefetch_service,
    )
    providers.register(AssetType.KLINE.value, kline_provider)
    logger.debug("[create_default_dag_engine] KLineProvider 已注册")

    # 3. 注册 FactorProvider
    factor_provider = FactorProvider(
        factor_calculator=factor_calculator,
    )
    # 如果有 market_data_repo，设置为 K 线数据来源
    if market_data_repo is not None:
        factor_provider.set_kline_repo(market_data_repo)
    providers.register(AssetType.FACTOR.value, factor_provider)
    logger.debug("[create_default_dag_engine] FactorProvider 已注册")

    # 4. 注册 SignalProvider
    signal_provider = SignalProvider(signal_service=signal_service)
    providers.register(AssetType.SIGNAL.value, signal_provider)
    logger.debug("[create_default_dag_engine] SignalProvider 已注册")

    # 5. 注册 PortfolioProvider（持仓 → POSITION 类型）
    portfolio_provider = PortfolioProvider(portfolio_service=portfolio_service)
    providers.register(AssetType.POSITION.value, portfolio_provider)
    logger.debug("[create_default_dag_engine] PortfolioProvider 已注册 (position)")

    # 6. 注册 RiskProvider
    risk_provider = RiskProvider(risk_service=risk_service)
    providers.register(AssetType.RISK.value, risk_provider)
    logger.debug("[create_default_dag_engine] RiskProvider 已注册")

    # 7. 注册 AlertProvider
    alert_provider = AlertProvider(alert_service=alert_service)
    providers.register(AssetType.ALERT.value, alert_provider)
    logger.debug("[create_default_dag_engine] AlertProvider 已注册")

    # 8. 注册 BacktestProvider
    backtest_provider = BacktestProvider(backtest_service=backtest_service)
    providers.register(AssetType.BACKTEST.value, backtest_provider)
    logger.debug("[create_default_dag_engine] BacktestProvider 已注册")

    # 9. 注册 RealtimeProvider（实时报价）
    realtime_provider = RealtimeProvider(realtime_service=realtime_service)
    providers.register(AssetType.REALTIME_QUOTE.value, realtime_provider)
    providers.register(AssetType.REALTIME_KLINE.value, realtime_provider)
    logger.debug("[create_default_dag_engine] RealtimeProvider 已注册 (realtime_quote + realtime_kline)")

    # 10. 创建 DAG 引擎
    engine = DAGEngineImpl(
        providers=providers,
        lineage_tracker=lineage_tracker,
        version_manager=version_manager,
    )

    # 保存可选组件引用（通过属性附加，便于外部访问）
    if observability_center is not None:
        engine.observability_center = observability_center  # type: ignore[attr-defined]
    if quality_engine is not None:
        engine.quality_engine = quality_engine  # type: ignore[attr-defined]

    # 11. 注册完整的类型级依赖关系
    # 因子依赖 K 线
    engine.register_dependency(AssetType.FACTOR.value, AssetType.KLINE.value)
    # 信号依赖因子
    engine.register_dependency(AssetType.SIGNAL.value, AssetType.FACTOR.value)
    # 风控依赖 K 线 + 因子 + 持仓
    engine.register_dependency(AssetType.RISK.value, AssetType.KLINE.value)
    engine.register_dependency(AssetType.RISK.value, AssetType.FACTOR.value)
    engine.register_dependency(AssetType.RISK.value, AssetType.POSITION.value)
    # 预警依赖信号 + 实时报价
    engine.register_dependency(AssetType.ALERT.value, AssetType.SIGNAL.value)
    engine.register_dependency(AssetType.ALERT.value, AssetType.REALTIME_QUOTE.value)
    # 回测依赖 K 线 + 因子
    engine.register_dependency(AssetType.BACKTEST.value, AssetType.KLINE.value)
    engine.register_dependency(AssetType.BACKTEST.value, AssetType.FACTOR.value)

    logger.debug("[create_default_dag_engine] 类型依赖已注册 (完整版)")

    # 12. 启动调度线程
    if auto_start:
        engine.start()
        logger.debug("[create_default_dag_engine] 调度线程已启动")

    return engine
