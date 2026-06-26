"""数据基础设施层容器（门面模式）。

统一管理六大引擎的创建与生命周期，供依赖注入使用。

用法：
    from data_infrastructure.container import get_data_infra

    infra = get_data_infra()
    kline_df = infra.get_kline("SH.600519", "K_DAY")
"""
from __future__ import annotations

import logging
import os
import threading
from typing import Any, Optional

import pandas as pd

from data_infrastructure.assets.base import (
    AssetType,
    DataAsset,
    Priority,
    make_asset_id,
)
from data_infrastructure.cache.manager import CacheManager, CacheManagerImpl
from data_infrastructure.dag.engine import DAGEngine, DAGEngineImpl
from data_infrastructure.dag.providers.alert_provider import AlertProvider
from data_infrastructure.dag.providers.backtest_provider import BacktestProvider
from data_infrastructure.dag.providers.factor_provider import FactorProvider
from data_infrastructure.dag.providers.kline_provider import KLineProvider
from data_infrastructure.dag.providers.portfolio_provider import PortfolioProvider
from data_infrastructure.dag.providers.realtime_provider import RealtimeProvider
from data_infrastructure.dag.providers.risk_provider import RiskProvider
from data_infrastructure.dag.providers.signal_provider import SignalProvider
from data_infrastructure.lineage.tracker import (
    LineageTracker,
    LineageTrackerImpl,
)
from data_infrastructure.observability.center import (
    ObservabilityCenter,
    ObservabilityCenterImpl,
)
from data_infrastructure.quality.engine import (
    QualityEngine,
    QualityEngineImpl,
)
from data_infrastructure.versioning.manager import (
    VersionManager,
    VersionManagerImpl,
)

logger = logging.getLogger(__name__)

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)


def _get_data_dir() -> str:
    d = os.path.join(_PROJECT_ROOT, "data")
    os.makedirs(d, exist_ok=True)
    return d


class DataInfrastructureContainer:
    """数据基础设施层容器。

    持有六大引擎的实例，提供统一访问入口。
    通过延迟注入现有 Repository，避免循环依赖。
    """

    def __init__(self) -> None:
        self._dag: Optional[DAGEngineImpl] = None
        self._quality: Optional[QualityEngineImpl] = None
        self._cache: Optional[CacheManagerImpl] = None
        self._lineage: Optional[LineageTrackerImpl] = None
        self._versioning: Optional[VersionManagerImpl] = None
        self._observability: Optional[ObservabilityCenterImpl] = None
        # Phase 3b.2: 可观测中心扩展
        self._metrics_collector: Optional[Any] = None
        self._alert_rules: Optional[Any] = None
        self._lock = threading.Lock()
        self._initialized = False
        # Provider 依赖（initialize 时注入）
        self._market_data_repo: Any = None
        self._factor_calculator: Any = None
        self._factor_result_repo: Any = None

    def initialize(
        self,
        market_data_repo: Any,
        factor_calculator: Optional[Any] = None,
        factor_result_repo: Optional[Any] = None,
        l2_cache: Optional[Any] = None,
        num_workers: int = 2,
        signal_service: Optional[Any] = None,
        portfolio_service: Optional[Any] = None,
        risk_service: Optional[Any] = None,
        alert_service: Optional[Any] = None,
        backtest_service: Optional[Any] = None,
        realtime_quote_repo: Optional[Any] = None,
    ) -> None:
        """初始化数据基础设施层。

        Args:
            market_data_repo: 现有 MarketDataRepository（FutuMarketDataRepository）
            factor_calculator: FactorCalculator 实例（可选，Phase 2 因子接入）
            factor_result_repo: SQLiteFactorResultRepository 实例（可选，Phase 2）
            l2_cache: diskcache 实例（可选）
            num_workers: DAG 工作线程数
            signal_service: SignalApplicationService 实例（可选，Phase 3a.1）
            portfolio_service: PortfolioApplicationService 实例（可选，Phase 3a.2）
            risk_service: RiskApplicationService 实例（可选，Phase 3a.3）
            alert_service: AlertApplicationService 实例（可选，Phase 3a.4）
            backtest_service: BacktestApplicationService 实例（可选，Phase 3a.5）
            realtime_quote_repo: 实时行情仓储（可选，Phase 3a.6）
        """
        with self._lock:
            if self._initialized:
                logger.info("[data_infra] 已初始化，跳过")
                return

            self._market_data_repo = market_data_repo
            self._factor_calculator = factor_calculator
            self._factor_result_repo = factor_result_repo

            # 创建六大引擎
            self._quality = QualityEngineImpl()
            self._cache = CacheManagerImpl(l2_cache=l2_cache)
            lineage_db = os.path.join(_get_data_dir(), "quant_cache.db")
            self._lineage = LineageTrackerImpl(db_path=lineage_db)
            self._versioning = VersionManagerImpl()
            self._observability = ObservabilityCenterImpl()
            self._dag = DAGEngineImpl(num_workers=num_workers)

            # 注册 K 线 Provider
            kline_provider = KLineProvider(
                market_data_repo=market_data_repo,
                quality_engine=self._quality,
                lineage_tracker=self._lineage,
            )
            self._dag.register_provider(AssetType.KLINE, kline_provider)

            # 注册因子 Provider（Phase 2 — 可选，需注入 calculator + result_repo）
            if factor_calculator is not None and factor_result_repo is not None:
                factor_provider = FactorProvider(
                    market_data_repo=market_data_repo,
                    factor_calculator=factor_calculator,
                    result_repo=factor_result_repo,
                    quality_engine=self._quality,
                    lineage_tracker=self._lineage,
                    version_manager=self._versioning,
                )
                self._dag.register_provider(AssetType.FACTOR, factor_provider)
                logger.info("[data_infra] 因子 Provider 已注册")
            else:
                logger.info("[data_infra] 因子 Provider 未注册（缺少 calculator/result_repo）")

            # Phase 3a.1: 信号 Provider
            if signal_service is not None:
                signal_provider = SignalProvider(
                    signal_service=signal_service,
                    quality_engine=self._quality,
                    lineage_tracker=self._lineage,
                    version_manager=self._versioning,
                )
                self._dag.register_provider(AssetType.SIGNAL, signal_provider)
                logger.info("[data_infra] 信号 Provider 已注册")

            # Phase 3a.2: 持仓 Provider
            if portfolio_service is not None:
                portfolio_provider = PortfolioProvider(
                    portfolio_service=portfolio_service,
                    quality_engine=self._quality,
                    lineage_tracker=self._lineage,
                    version_manager=self._versioning,
                )
                self._dag.register_provider(AssetType.POSITION, portfolio_provider)
                logger.info("[data_infra] 持仓 Provider 已注册")

            # Phase 3a.3: 风控 Provider
            if risk_service is not None:
                risk_provider = RiskProvider(
                    risk_service=risk_service,
                    portfolio_service=portfolio_service,
                    quality_engine=self._quality,
                    lineage_tracker=self._lineage,
                    version_manager=self._versioning,
                )
                self._dag.register_provider(AssetType.RISK, risk_provider)
                logger.info("[data_infra] 风控 Provider 已注册")

            # Phase 3a.4: 预警 Provider
            if alert_service is not None:
                alert_provider = AlertProvider(
                    alert_service=alert_service,
                    quality_engine=self._quality,
                    lineage_tracker=self._lineage,
                    version_manager=self._versioning,
                )
                self._dag.register_provider(AssetType.ALERT, alert_provider)
                logger.info("[data_infra] 预警 Provider 已注册")

            # Phase 3a.5: 回测 Provider
            if backtest_service is not None:
                backtest_provider = BacktestProvider(
                    backtest_service=backtest_service,
                    market_data_repo=market_data_repo,
                    quality_engine=self._quality,
                    lineage_tracker=self._lineage,
                    version_manager=self._versioning,
                )
                self._dag.register_provider(AssetType.BACKTEST, backtest_provider)
                logger.info("[data_infra] 回测 Provider 已注册")

            # Phase 3a.6: 实时行情 Provider
            if realtime_quote_repo is not None:
                realtime_provider = RealtimeProvider(
                    realtime_quote_repo=realtime_quote_repo,
                    quality_engine=self._quality,
                    lineage_tracker=self._lineage,
                    version_manager=self._versioning,
                )
                self._dag.register_provider(AssetType.REALTIME_QUOTE, realtime_provider)
                logger.info("[data_infra] 实时行情 Provider 已注册")

            # 启动 DAG 引擎
            self._dag.start()

            # Phase 3b.2: 初始化可观测中心指标收集器与告警规则引擎
            from data_infrastructure.observability.alert_rules import AlertRuleEngine
            from data_infrastructure.observability.metrics_collector import (
                MetricsCollector,
            )

            self._metrics_collector = MetricsCollector(
                observability=self._observability,
                quality_engine=self._quality,
                cache_manager=self._cache,
                dag_engine=self._dag,
            )
            self._alert_rules = AlertRuleEngine(observability=self._observability)
            logger.info("[data_infra] 可观测中心指标收集器与告警规则引擎已初始化")

            self._initialized = True
            registered = [
                "KLINE",
                "FACTOR" if factor_calculator else None,
                "SIGNAL" if signal_service else None,
                "POSITION" if portfolio_service else None,
                "RISK" if risk_service else None,
                "ALERT" if alert_service else None,
                "BACKTEST" if backtest_service else None,
                "REALTIME_QUOTE" if realtime_quote_repo else None,
            ]
            registered = [r for r in registered if r]
            logger.info(
                "[data_infra] 初始化完成 (workers=%d, providers=%s)",
                num_workers,
                registered,
            )

    @property
    def dag(self) -> DAGEngineImpl:
        if self._dag is None:
            raise RuntimeError("数据基础设施层未初始化，请先调用 initialize()")
        return self._dag

    @property
    def quality(self) -> QualityEngineImpl:
        if self._quality is None:
            raise RuntimeError("数据基础设施层未初始化")
        return self._quality

    @property
    def cache(self) -> CacheManagerImpl:
        if self._cache is None:
            raise RuntimeError("数据基础设施层未初始化")
        return self._cache

    @property
    def lineage(self) -> LineageTrackerImpl:
        if self._lineage is None:
            raise RuntimeError("数据基础设施层未初始化")
        return self._lineage

    @property
    def versioning(self) -> VersionManagerImpl:
        if self._versioning is None:
            raise RuntimeError("数据基础设施层未初始化")
        return self._versioning

    @property
    def observability(self) -> ObservabilityCenterImpl:
        if self._observability is None:
            raise RuntimeError("数据基础设施层未初始化")
        return self._observability

    @property
    def metrics_collector(self) -> Any:
        """Phase 3b.2: 指标收集器。"""
        if self._metrics_collector is None:
            raise RuntimeError("数据基础设施层未初始化")
        return self._metrics_collector

    @property
    def alert_rules(self) -> Any:
        """Phase 3b.2: 告警规则引擎。"""
        if self._alert_rules is None:
            raise RuntimeError("数据基础设施层未初始化")
        return self._alert_rules

    def get_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        priority: Priority = Priority.P1,
        timeout: Optional[float] = 30.0,
        adjust: str = "qfq",
        force_refresh: bool = False,
    ) -> pd.DataFrame:
        """获取 K 线数据（便捷方法）。

        自动注册资产、提交加载、阻塞等待结果。

        Args:
            code: 股票代码
            kline_type: K线周期
            priority: 加载优先级
            timeout: 超时时间（秒）
            adjust: 复权类型（qfq/hfq/none）
            force_refresh: 是否强制刷新（invalidate 后重新加载）
        """
        asset_id = make_asset_id(AssetType.KLINE, code, kline_type)
        if force_refresh:
            self.dag.invalidate(asset_id)
        asset = DataAsset(
            asset_id=asset_id,
            asset_type=AssetType.KLINE,
            symbol=code,
            period=kline_type,
            priority=priority,
            metadata={"adjust": adjust},
        )
        self.dag.register_asset(asset)
        self.dag.submit(asset_id, priority)
        return self.dag.get_asset(asset_id, timeout=timeout)

    def get_factor(
        self,
        code: str,
        kline_type: str = "K_DAY",
        factor_name: Optional[str] = None,
        priority: Priority = Priority.P2,
        timeout: Optional[float] = 60.0,
        force_refresh: bool = False,
    ) -> Any:
        """获取因子数据（便捷方法，Phase 2）。

        自动注册因子资产（含 K 线依赖）、提交加载、阻塞等待结果。
        DAG 引擎自动确保 K 线依赖就绪后再计算因子。

        Args:
            code: 股票代码
            kline_type: K 线周期
            factor_name: 因子名（None 表示全部因子）
            priority: 加载优先级
            timeout: 超时时间（秒）
            force_refresh: 是否强制刷新（invalidate K线+因子后重新计算）

        Returns:
            pd.Series（单因子）或 pd.DataFrame（全部因子）
        """
        kline_asset_id = make_asset_id(AssetType.KLINE, code, kline_type)
        if force_refresh:
            self.dag.invalidate(kline_asset_id)
        if self.dag.get_asset_status(kline_asset_id) is None or force_refresh:
            kline_asset = DataAsset(
                asset_id=kline_asset_id,
                asset_type=AssetType.KLINE,
                symbol=code,
                period=kline_type,
                priority=priority,
                metadata={"adjust": "qfq"},
            )
            self.dag.register_asset(kline_asset)

        asset_id = make_asset_id(
            AssetType.FACTOR, code, kline_type, factor_name
        )
        if force_refresh:
            self.dag.invalidate(asset_id)
        asset = DataAsset(
            asset_id=asset_id,
            asset_type=AssetType.FACTOR,
            symbol=code,
            period=kline_type,
            priority=priority,
            metadata={"factor_name": factor_name} if factor_name else {},
        )
        self.dag.register_asset(asset)
        self.dag.submit(asset_id, priority)
        return self.dag.get_asset(asset_id, timeout=timeout)

    def shutdown(self) -> None:
        """关闭数据基础设施层。"""
        with self._lock:
            if self._dag is not None:
                self._dag.shutdown()
            self._initialized = False
            logger.info("[data_infra] 已关闭")


# 全局单例
_container: Optional[DataInfrastructureContainer] = None
_container_lock = threading.Lock()


def get_data_infra() -> DataInfrastructureContainer:
    """获取数据基础设施层全局容器单例。"""
    global _container
    if _container is None:
        with _container_lock:
            if _container is None:
                _container = DataInfrastructureContainer()
    return _container


def initialize_data_infrastructure(
    market_data_repo: Any,
    factor_calculator: Optional[Any] = None,
    factor_result_repo: Optional[Any] = None,
    l2_cache: Optional[Any] = None,
    num_workers: int = 2,
    signal_service: Optional[Any] = None,
    portfolio_service: Optional[Any] = None,
    risk_service: Optional[Any] = None,
    alert_service: Optional[Any] = None,
    backtest_service: Optional[Any] = None,
    realtime_quote_repo: Optional[Any] = None,
) -> DataInfrastructureContainer:
    """初始化数据基础设施层（由 deps.py 调用）。

    Phase 2 起支持注入因子相关依赖（factor_calculator + factor_result_repo），
    注入后自动注册 FactorProvider，启用 K 线→因子依赖链。

    Phase 3a 起支持注入六类应用服务，注入后自动注册对应 Provider：
    - signal_service → SignalProvider（3a.1）
    - portfolio_service → PortfolioProvider（3a.2）
    - risk_service → RiskProvider（3a.3）
    - alert_service → AlertProvider（3a.4）
    - backtest_service → BacktestProvider（3a.5）
    - realtime_quote_repo → RealtimeProvider（3a.6）
    """
    container = get_data_infra()
    container.initialize(
        market_data_repo=market_data_repo,
        factor_calculator=factor_calculator,
        factor_result_repo=factor_result_repo,
        l2_cache=l2_cache,
        num_workers=num_workers,
        signal_service=signal_service,
        portfolio_service=portfolio_service,
        risk_service=risk_service,
        alert_service=alert_service,
        backtest_service=backtest_service,
        realtime_quote_repo=realtime_quote_repo,
    )
    return container


def reset_data_infrastructure() -> None:
    """重置数据基础设施层（用于测试）。"""
    global _container
    if _container is not None:
        _container.shutdown()
    _container = None
