"""
数据基础设施层（Phase 3a/3b — 完整 Provider + 可观测中心）

定位：跨领域的数据资产管理、调度、质量、缓存、血缘、版本、可观测的统一基础设施。
与 domains/ 各领域的关系：
- domains/ 定义业务实体和仓储接口
- data_infrastructure/ 提供通用的数据资产生命周期管理能力

Phase 1 新增：
- KLineProvider：包装现有 K 线服务，作为 DAG 引擎的 K 线数据提供者
- DAGKLineRepository：通过 DAG 引擎获取 K 线，对领域层透明
- create_default_dag_engine：DAG 引擎工厂函数

Phase 3a 新增：
- 6 类 Provider：Signal / Portfolio / Risk / Alert / Backtest / Realtime
- 完整的类型依赖图

Phase 3b 新增：
- ObservabilityCenterImpl：可观测中心实现
- FactorValidator：因子质量校验器
- 质量引擎完善
"""
from __future__ import annotations

from data_infrastructure.assets.base import (
    AssetPriority,
    AssetStatus,
    AssetType,
    DataAsset,
)
from data_infrastructure.dag import (
    AlertProvider,
    BacktestProvider,
    DAGEngine,
    DAGEngineImpl,
    FactorProvider,
    KLineProvider,
    PortfolioProvider,
    PriorityQueue,
    PriorityQueueImpl,
    ProviderRegistry,
    RealtimeProvider,
    RiskProvider,
    SignalProvider,
    create_default_dag_engine,
)
from data_infrastructure.dag.providers.base import DataProvider
from data_infrastructure.observability import (
    AlertLevel,
    ObservabilityCenter,
    ObservabilityCenterImpl,
)
from data_infrastructure.quality import (
    QualityEngine,
    QualityEngineImpl,
    QualityIssue,
    QualityResult,
)
from data_infrastructure.repositories.kline_repository import DAGKLineRepository

__all__ = [
    # 资产模型
    "AssetPriority",
    "AssetStatus",
    "AssetType",
    "DataAsset",
    # DAG 引擎
    "DAGEngine",
    "DAGEngineImpl",
    "PriorityQueue",
    "PriorityQueueImpl",
    # Provider（全部 8 类）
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
    # 工厂函数
    "create_default_dag_engine",
    # Repository
    "DAGKLineRepository",
    # 可观测中心
    "ObservabilityCenter",
    "ObservabilityCenterImpl",
    "AlertLevel",
    # 质量引擎
    "QualityEngine",
    "QualityEngineImpl",
    "QualityIssue",
    "QualityResult",
]
