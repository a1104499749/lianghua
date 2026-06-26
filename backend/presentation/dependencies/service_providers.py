"""应用服务提供者，负责各类应用服务与基础设施的创建。

所有公开的 get_xxx 函数均作为 FastAPI Depends 的工厂函数使用。
应用级单例通过 @lru_cache() 实现，替代原 deps.py 中分散的全局变量。
"""
from __future__ import annotations

import logging
import os
from functools import lru_cache
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)


class _LazyKLineReadyCallback:
    """延迟绑定的 K 线就绪回调容器（解决 svc ↔ repo 循环依赖）

    背景：repo 需要 svc.notify_kline_ready 作为 on_kline_ready callback，
    但 svc 又需要 repo 作为构造参数。直接注入会形成循环依赖。

    方案：repo 构造时注入此容器（callable），实际 callback 在 svc 创建后
    通过 bind() 绑定。容器自身仅是 DI 装配的内部细节，不是业务对象状态，
    因此不违反 "禁止 setter 反模式" 约束（约束针对业务对象暴露内部状态）。

    生命周期：模块级单例，与进程一致；通过 bind() 仅绑定一次。
    线程安全：bind 在 DI 装配时单线程执行，调用 __call__ 时已固定。
    """

    def __init__(self) -> None:
        self._cb: Optional[Callable[[str, str], None]] = None

    def bind(self, cb: Callable[[str, str], None]) -> None:
        """绑定实际 callback（仅 DI 装配时调用一次）"""
        self._cb = cb

    def __call__(self, code: str, kline_type: str) -> None:
        cb = self._cb
        if cb is not None:
            cb(code, kline_type)


# 模块级单例（DI 容器内部细节）
_lazy_kline_ready_callback = _LazyKLineReadyCallback()


# ---------- 基础设施依赖 ----------

def get_futu_client():
    """获取 FutuClient 单例（从 config 读取 host/port）。"""
    from .registry import get_registry
    return get_registry().get_singleton("futu_client")


@lru_cache()
def get_market_data_repository():
    """获取市场数据仓储（FutuMarketDataRepository 单例，含 SQLite 缓存 + futu-api 回源）。"""
    from infrastructure.market_data.repositories import SQLiteMarketDataRepository
    from infrastructure.market_data.futu_repository import FutuMarketDataRepository
    from .config import get_data_dir

    db_path = os.path.join(get_data_dir(), "quant_cache.db")
    cache_repo = SQLiteMarketDataRepository(db_path=db_path)
    return FutuMarketDataRepository(
        futu_client=get_futu_client(),
        cache_repo=cache_repo,
        auto_fetch_on_cache_miss=True,
        on_kline_ready=_lazy_kline_ready_callback,
    )


@lru_cache()
def get_prefetch_task_repository():
    """预取任务 SQLite 仓储单例。"""
    from infrastructure.market_data.repositories import SQLitePrefetchTaskRepository
    from .config import get_data_dir

    db_path = os.path.join(get_data_dir(), "prefetch_tasks.db")
    return SQLitePrefetchTaskRepository(db_path=db_path)


# ---------- Application Service 单例 ----------

@lru_cache()
def get_factor_app_service():
    """因子应用服务（注入 LLM 命名器，Phase 7）。"""
    from applications.factor.services import FactorApplicationService
    from shared.infrastructure.llm import get_llm_client
    return FactorApplicationService(
        llm_namer=get_llm_client(),
    )


@lru_cache()
def get_factor_async_service():
    """因子异步计算服务（v1.1 — RFC-0005 任务依赖图）。"""
    from applications.factor.async_service import FactorAsyncService
    from applications.realtime.broadcasters import ProgressBroadcasterImpl
    from domains.factor.services import FactorCalculator
    from infrastructure.factor.result_repository import SQLiteFactorResultRepository
    from .config import get_data_dir
    from .service_providers import get_tiered_prefetch_service

    return FactorAsyncService(
        market_data_repo=get_market_data_repository(),
        result_repo=SQLiteFactorResultRepository(
            db_path=os.path.join(get_data_dir(), "factor_results.db")
        ),
        calculator=FactorCalculator(),
        progress_broadcaster=ProgressBroadcasterImpl(),
        prefetch_service=get_tiered_prefetch_service(),
    )


@lru_cache()
def get_market_data_app_service():
    """市场数据应用服务（带仓储注入）。"""
    from applications.market_data.services import MarketDataApplicationService
    return MarketDataApplicationService(
        repository=get_market_data_repository(),
    )


@lru_cache()
def get_unified_kline_service():
    """统一拉线服务（v3.4：13 周期 + 校验 + 冲突检测 + 因子-周期映射）。"""
    from applications.market_data.unified_service import UnifiedKLineService
    return UnifiedKLineService(
        repository=get_market_data_repository(),
    )


@lru_cache()
def get_strategy_app_service():
    """策略应用服务（注入 SQLiteStrategyRepository 持久化策略配置/信号）。"""
    from applications.strategy.services import StrategyApplicationService
    from .repository_factory import get_sqlite_repository
    return StrategyApplicationService(
        repository=get_sqlite_repository("strategy"),
    )


@lru_cache()
def get_backtest_app_service():
    """回测应用服务（注入 SQLiteBacktestRepository 持久化回测结果）。"""
    from applications.backtest.services import BacktestApplicationService
    from .repository_factory import get_sqlite_repository
    return BacktestApplicationService(
        repository=get_sqlite_repository("backtest"),
    )


@lru_cache()
def get_portfolio_app_service():
    """组合（模拟交易）应用服务（注入 4 个 SQLite 仓储持久化订单/持仓/成交/资金）。"""
    from applications.portfolio.services import PortfolioApplicationService
    from domains.portfolio.services import PortfolioService
    from .repository_factory import get_sqlite_repository

    portfolio_service = PortfolioService(
        order_repo=get_sqlite_repository("portfolio_order"),
        position_repo=get_sqlite_repository("portfolio_position"),
        trade_repo=get_sqlite_repository("portfolio_trade"),
        cash_repo=get_sqlite_repository("portfolio_cash"),
        initial_cash=1_000_000,
    )
    return PortfolioApplicationService(
        portfolio_service=portfolio_service,
    )


@lru_cache()
def get_alert_app_service():
    """告警应用服务（注入 SQLiteAlertRepository + WebSocket 广播器）。

    WebSocket 广播通道：broadcast_alert
    """
    from applications.alert.services import AlertApplicationService
    from applications.realtime.broadcasters import AlertBroadcasterImpl
    from domains.alert.notifier import AlertNotifier
    from .repository_factory import get_sqlite_repository

    notifier = AlertNotifier(broadcaster=AlertBroadcasterImpl())
    return AlertApplicationService(
        repository=get_sqlite_repository("alert"),
        notifier=notifier,
    )


@lru_cache()
def get_signal_notifier():
    """因子信号/事件通知器（v2.7 B-003）。

    WebSocket 广播通道：broadcast_signal_alert / broadcast_event_detected
    """
    from applications.realtime.broadcasters import (
        EventDetectedBroadcasterImpl,
        SignalAlertBroadcasterImpl,
    )
    from domains.alert.notifier import SignalNotifier
    return SignalNotifier(
        signal_broadcaster=SignalAlertBroadcasterImpl(),
        event_broadcaster=EventDetectedBroadcasterImpl(),
    )


@lru_cache()
def get_report_app_service():
    """报告应用服务（注入 SQLiteReportRepository 持久化报告）。"""
    from applications.report.services import ReportApplicationService
    from .repository_factory import get_sqlite_repository
    return ReportApplicationService(
        report_repo=get_sqlite_repository("report"),
    )


@lru_cache()
def get_risk_app_service():
    """风控应用服务（注入 SQLiteRiskProfileRepository 持久化风控配置）。"""
    from applications.risk.services import RiskApplicationService
    from .repository_factory import get_sqlite_repository
    return RiskApplicationService(
        profile_repo=get_sqlite_repository("risk"),
    )


@lru_cache()
def get_signal_app_service():
    """信号应用服务（注入因子计算器 + 信号规则仓储 + 信号日志仓储 + 市场数据仓储）。"""
    from applications.signal.services import SignalApplicationService
    from domains.factor.correlation import FactorCorrelationAnalyzer
    from domains.factor.scoring import FactorScoringService
    from domains.factor.services import FactorCalculator
    from domains.strategy.signal_combination import SignalCombinationEngine
    from infrastructure.signal.repositories import (
        SQLiteSignalLogRepository,
        SQLiteSignalRuleRepository,
    )
    from .config import get_data_dir

    data_dir = get_data_dir()
    calculator = FactorCalculator()
    signal_rule_repo = SQLiteSignalRuleRepository(
        db_path=os.path.join(data_dir, "signals.db")
    )
    signal_log_repo = SQLiteSignalLogRepository(
        db_path=os.path.join(data_dir, "signals.db")
    )
    return SignalApplicationService(
        factor_calculator=calculator,
        scoring_service=FactorScoringService(calculator),
        signal_engine=SignalCombinationEngine(calculator),
        correlation_analyzer=FactorCorrelationAnalyzer(calculator),
        signal_rule_repo=signal_rule_repo,
        signal_log_repo=signal_log_repo,
        market_data_repo=get_market_data_repository(),
    )


@lru_cache()
def get_statement_import_service():
    """对账单导入应用服务（注入 portfolio 成交/持仓仓储 + 默认对账单路径）。"""
    from applications.portfolio.statement_import import (
        StatementImportService,
        StatementPaths,
    )
    from config.paths import DATA_DIR
    from .repository_factory import get_sqlite_repository

    service = StatementImportService(
        trade_repo=get_sqlite_repository("portfolio_trade"),
        position_repo=get_sqlite_repository("portfolio_position"),
    )
    service.default_paths = StatementPaths(
        securities_balance=DATA_DIR / "BalanceStatement" / "03001204327438_SecuritiesBalanceStatement.json",
        proof_of_stake=DATA_DIR / "BalanceStatement" / "03001204327438_ProofOfStake.json",
    )
    return service


@lru_cache()
def get_kline_marker_app_service():
    """K 线 markers BFF 聚合应用服务（注入各领域 app service）。"""
    from applications.kline.services import KLineMarkerApplicationService
    return KLineMarkerApplicationService(
        market_data_svc=get_market_data_app_service(),
        strategy_svc=get_strategy_app_service(),
        portfolio_svc=get_portfolio_app_service(),
        backtest_svc=get_backtest_app_service(),
        alert_svc=get_alert_app_service(),
        risk_svc=get_risk_app_service(),
    )


@lru_cache()
def get_tiered_prefetch_service():
    """K 线分层异步预取服务（v3.7 — 任务依赖图 RFC-0005）。"""
    from applications.market_data.prefetch import TieredPrefetchService
    from applications.realtime.broadcasters import ProgressBroadcasterImpl
    repo = get_market_data_repository()
    svc = TieredPrefetchService(
        repository=repo,
        task_repository=get_prefetch_task_repository(),
        progress_broadcaster=ProgressBroadcasterImpl(),
    )
    # 延迟绑定 K 线就绪回调（解决 svc ↔ repo 循环依赖 — 见 _LazyKLineReadyCallback）
    _lazy_kline_ready_callback.bind(svc.notify_kline_ready)
    svc.recover_running_tasks()
    return svc


# ---------- 数据基础设施层 ----------

@lru_cache()
def get_data_infrastructure():
    """数据基础设施层容器单例。

    初始化六大引擎（DAG/质量/缓存/血缘/版本/可观测），
    注入现有 market_data_repository 作为 K 线数据源。

    Phase 2 起注入 factor_calculator + factor_result_repo，
    自动注册 FactorProvider，启用 K 线→因子依赖链与血缘追踪。

    Phase 3a 起注入 signal/portfolio/risk/alert/backtest/realtime 六类服务，
    全量 8 类 Provider 注册完成，质量校验覆盖率 100%。
    """
    from data_infrastructure.container import initialize_data_infrastructure
    from domains.factor.services import FactorCalculator
    from infrastructure.factor.result_repository import SQLiteFactorResultRepository
    from .config import get_data_dir
    import os

    data_dir = get_data_dir()

    # L2 缓存：diskcache（如可用则启用，否则降级为仅 L1 内存缓存）
    l2_cache = None
    try:
        import diskcache
        l2_cache_dir = os.path.join(data_dir, "cache", "diskcache")
        os.makedirs(l2_cache_dir, exist_ok=True)
        l2_cache = diskcache.Cache(l2_cache_dir, size_limit=2 * 1024 * 1024 * 1024)  # 2GB
    except ImportError:
        pass  # diskcache 未安装时降级为仅 L1

    return initialize_data_infrastructure(
        market_data_repo=get_market_data_repository(),
        factor_calculator=FactorCalculator(),
        factor_result_repo=SQLiteFactorResultRepository(
            db_path=os.path.join(data_dir, "factor_results.db")
        ),
        l2_cache=l2_cache,
        num_workers=2,
        signal_service=get_signal_app_service(),
        portfolio_service=get_portfolio_app_service(),
        risk_service=get_risk_app_service(),
        alert_service=get_alert_app_service(),
        backtest_service=get_backtest_app_service(),
        realtime_quote_repo=get_realtime_subscriber(),
    )


# ---------- 实时订阅服务 ----------

@lru_cache()
def get_realtime_subscriber() -> Optional[Any]:
    """实时订阅器单例（仅 REALTIME_ENABLED=True 时构造，v2.2 带 HandlerRegistry）。"""
    try:
        from config.settings import get_settings
        settings = get_settings()
        if not settings.REALTIME_ENABLED:
            return None
        from applications.realtime.broadcasters import RealtimeQuoteBroadcasterImpl
        from infrastructure.market_data.realtime.handler_registry import HandlerRegistry
        from infrastructure.market_data.realtime.sink import RealtimeSink
        from infrastructure.market_data.realtime.subscriber import RealtimeSubscriber
        from infrastructure.market_data.realtime_repositories import SQLiteRealtimeMarketDataRepository

        db_path = getattr(settings, "CACHE_DB_PATH", "data/quant_cache.db")
        repo = SQLiteRealtimeMarketDataRepository(db_path=db_path)
        broadcaster = RealtimeQuoteBroadcasterImpl()

        sink = RealtimeSink(
            repo=repo,
            batch_size=getattr(settings, "REALTIME_DB_BATCH_SIZE", 200),
            broadcaster=broadcaster,
            broadcast_enabled=getattr(settings, "REALTIME_WS_BROADCAST", True),
        )
        registry = HandlerRegistry(sink=sink)
        registry.register_defaults(getattr(settings, "REALTIME_SUBTYPES", ["QUOTE", "ORDER_BOOK"]))

        return RealtimeSubscriber(
            repo=repo,
            handler_registry=registry,
            host=getattr(settings, "FUTU_HOST", "127.0.0.1"),
            port=getattr(settings, "FUTU_PORT", 11111),
            batch_size=getattr(settings, "REALTIME_DB_BATCH_SIZE", 200),
            broadcast_enabled=getattr(settings, "REALTIME_WS_BROADCAST", True),
            broadcaster=broadcaster,
            default_subtypes=getattr(settings, "REALTIME_SUBTYPES", ["QUOTE", "ORDER_BOOK"]),
            initial_codes=getattr(settings, "REALTIME_CODES", []),
        )
    except Exception as e:
        logger.warning("Failed to build realtime subscriber: %s", e)
        return None


@lru_cache()
def get_realtime_subscription_service() -> Optional[Any]:
    """实时订阅应用服务单例。

    P1-4 修复：复用 subscriber 内部的 repo，避免重复创建 SQLiteRealtimeMarketDataRepository。
    P1-1/P1-2 修复：注入 position_reader（持仓仓储），供 auto_subscribe_portfolio_stocks 使用。
    """
    subscriber = get_realtime_subscriber()
    if subscriber is None:
        return None
    from applications.market_data.realtime_subscription import RealtimeSubscriptionService
    from .repository_factory import get_sqlite_repository

    return RealtimeSubscriptionService(
        subscriber=subscriber,
        repo=subscriber.repo,
        position_reader=get_sqlite_repository("portfolio_position"),
    )


@lru_cache()
def get_subscription_reload_service() -> Optional[Any]:
    """订阅热更应用服务单例。"""
    subscriber = get_realtime_subscriber()
    if subscriber is None:
        return None
    from applications.market_data.subscription_reload import SubscriptionReloadService
    from applications.realtime.broadcasters import RealtimeQuoteBroadcasterImpl
    return SubscriptionReloadService(
        handler_registry=subscriber.registry,
        subscriber=subscriber,
        broadcaster=RealtimeQuoteBroadcasterImpl(),
    )


# ---------- 缓存清理 ----------

def clear_service_caches() -> None:
    """清空所有 @lru_cache 装饰的服务提供者缓存。

    主要用于测试隔离，确保 reset 后重新创建服务实例。
    """
    for _name, obj in globals().items():
        if callable(obj) and hasattr(obj, "cache_clear"):
            obj.cache_clear()


# ---------- 提供者注册 ----------

def register_service_providers() -> None:
    """注册应用服务提供者到 DependencyRegistry。

    当前所有应用服务均通过 @lru_cache 装饰的 get_xxx 函数实现单例，
    本函数保留作为未来需要 registry 统一管理的扩展点。
    """
    pass
