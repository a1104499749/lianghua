"""
FastAPI 依赖注入工厂（v2.7 DDD presentation/deps.py）

集中实例化 application services / domain services，供各 router 用 Depends 注入。
避免在每个 router 内重复 set_xxx_deps() 样板。
"""
from __future__ import annotations

import logging
import os
import sys
from functools import lru_cache
from typing import Any, Optional

# 把 backend/ 加入 sys.path，使 `from applications.xxx import yyy` 可用
_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

# ---------- 导入基础设施 ----------
from infrastructure.market_data.repositories import (
    SQLiteMarketDataRepository,
    InMemoryMarketDataRepository,
    SQLitePrefetchTaskRepository,
)
from infrastructure.market_data.futu_client import FutuClient
from infrastructure.market_data.futu_repository import FutuMarketDataRepository


# ---------- FutuClient 单例（生命周期与进程同）----------

_futu_client_singleton: Optional[FutuClient] = None


def get_futu_client() -> FutuClient:
    """获取 FutuClient 单例（从 config 读取 host/port）"""
    global _futu_client_singleton
    if _futu_client_singleton is None:
        # 从 config 读取（兼容 settings.py 与 kline.py）
        try:
            from config.settings import settings
            host = getattr(settings, "FUTU_HOST", "127.0.0.1")
            port = getattr(settings, "FUTU_PORT", 11111)
        except Exception:
            host = "127.0.0.1"
            port = 11111
        _futu_client_singleton = FutuClient(host=host, port=port)
    return _futu_client_singleton


# ---------- 仓储单例（生命周期与进程同）----------

_repo_singleton: Optional[FutuMarketDataRepository] = None


def _data_dir() -> str:
    """统一数据目录（确保存在）"""
    d = os.path.join(_PROJECT_ROOT, "data")
    os.makedirs(d, exist_ok=True)
    return d


def get_market_data_repository() -> FutuMarketDataRepository:
    """获取市场数据仓储（FutuMarketDataRepository 单例，含 SQLite 缓存 + futu-api 回源）"""
    global _repo_singleton
    if _repo_singleton is None:
        # 默认数据库路径
        db_path = os.path.join(_data_dir(), "quant_cache.db")
        cache_repo = SQLiteMarketDataRepository(db_path=db_path)
        _repo_singleton = FutuMarketDataRepository(
            futu_client=get_futu_client(),
            cache_repo=cache_repo,
            auto_fetch_on_cache_miss=True,
        )
    return _repo_singleton


# ---------- 各领域 SQLite 仓储单例（懒加载）----------

_sqlite_repos: dict[str, Any] = {}


def _get_sqlite_repo(name: str):
    """获取指定领域的 SQLite 仓储单例"""
    if name in _sqlite_repos:
        return _sqlite_repos[name]

    data_dir = _data_dir()
    if name == "strategy":
        from infrastructure.strategy.repositories import SQLiteStrategyRepository
        repo = SQLiteStrategyRepository(db_path=os.path.join(data_dir, "strategy.db"))
    elif name == "backtest":
        from infrastructure.backtest.repositories import SQLiteBacktestRepository
        repo = SQLiteBacktestRepository(db_path=os.path.join(data_dir, "backtests.db"))
    elif name == "portfolio_order":
        from infrastructure.portfolio.repositories import SQLiteOrderRepository
        repo = SQLiteOrderRepository(db_path=os.path.join(data_dir, "portfolio.db"))
    elif name == "portfolio_position":
        from infrastructure.portfolio.repositories import SQLitePositionRepository
        repo = SQLitePositionRepository(db_path=os.path.join(data_dir, "portfolio.db"))
    elif name == "portfolio_trade":
        from infrastructure.portfolio.repositories import SQLiteTradeRepository
        repo = SQLiteTradeRepository(db_path=os.path.join(data_dir, "portfolio.db"))
    elif name == "portfolio_cash":
        from infrastructure.portfolio.repositories import SQLiteCashRepository
        repo = SQLiteCashRepository(db_path=os.path.join(data_dir, "portfolio.db"))
    elif name == "alert":
        from infrastructure.alert.repositories import SQLiteAlertRepository
        repo = SQLiteAlertRepository(db_path=os.path.join(data_dir, "alerts.db"))
    elif name == "risk":
        from infrastructure.risk.repositories import SQLiteRiskProfileRepository
        repo = SQLiteRiskProfileRepository(db_path=os.path.join(data_dir, "risk.db"))
    elif name == "report":
        from infrastructure.report.repositories import SQLiteReportRepository
        repo = SQLiteReportRepository(db_path=os.path.join(data_dir, "reports.db"))
    else:
        raise ValueError(f"unknown sqlite repo: {name}")

    _sqlite_repos[name] = repo
    return repo


# ---------- Application Service 单例（懒加载）----------

_app_services: dict[str, Any] = {}


def get_factor_app_service():
    """因子应用服务（注入 LLM 命名器，Phase 7）"""
    if "factor" not in _app_services:
        from applications.factor.services import FactorApplicationService
        from shared.infrastructure.llm import get_llm_client
        _app_services["factor"] = FactorApplicationService(
            llm_namer=get_llm_client(),
        )
    return _app_services["factor"]


def get_factor_async_service():
    """因子异步计算服务（v1.1 — RFC-0005 任务依赖图）

    职责：
    - 接收 (code, kline_type) → 后台算因子 → 写结果表 → WebSocket 推送
    - 与 K 线展示解耦：调用方显式 POST /api/v1/factor/calc-async 触发

    RFC-0001: 注入 ProgressBroadcaster（apps.realtime.broadcasters.ProgressBroadcasterImpl），
    不再让 application 层直接 import presentation 层。

    RFC-0005: 注入 TieredPrefetchService 作为任务依赖图服务，
    拉 K 线时空缓存时通过 prefetch.add_waiter 阻塞等待 futu 写入后唤醒。
    """
    if "factor_async" not in _app_services:
        from applications.factor.async_service import FactorAsyncService
        from applications.realtime.broadcasters import ProgressBroadcasterImpl
        from domains.factor.services import FactorCalculator
        from infrastructure.factor.result_repository import SQLiteFactorResultRepository
        _app_services["factor_async"] = FactorAsyncService(
            market_data_repo=get_market_data_repository(),
            result_repo=SQLiteFactorResultRepository(
                db_path=os.path.join(_data_dir(), "factor_results.db")
            ),
            calculator=FactorCalculator(),  # v3.1 严格化：必填
            progress_broadcaster=ProgressBroadcasterImpl(),
            # v1.1：注入任务依赖图服务（RFC-0005）
            prefetch_service=get_tiered_prefetch_service(),
        )
    return _app_services["factor_async"]


def get_market_data_app_service():
    """市场数据应用服务（带仓储注入）"""
    if "market_data" not in _app_services:
        from applications.market_data.services import MarketDataApplicationService
        _app_services["market_data"] = MarketDataApplicationService(
            repository=get_market_data_repository(),
        )
    return _app_services["market_data"]


def get_unified_kline_service():
    """统一拉线服务（v3.4：13 周期 + 校验 + 冲突检测 + 因子-周期映射）

    单一入口处理所有 K线周期请求，覆盖 K_DAY/K_WEEK/K_MON/K_QUARTER/K_YEAR/
    K_1M/K_3M/K_5M/K_10M/K_15M/K_30M/K_60M/K_120M 共 13 个周期。
    与因子计算完全解耦：只负责拉线 + 校验 + 日志。
    """
    if "unified_kline" not in _app_services:
        from applications.market_data.unified_service import UnifiedKLineService
        _app_services["unified_kline"] = UnifiedKLineService(
            repository=get_market_data_repository(),
        )
    return _app_services["unified_kline"]


def get_strategy_app_service():
    """策略应用服务（注入 SQLiteStrategyRepository 持久化策略配置/信号）"""
    if "strategy" not in _app_services:
        from applications.strategy.services import StrategyApplicationService
        _app_services["strategy"] = StrategyApplicationService(
            repository=_get_sqlite_repo("strategy"),
        )
    return _app_services["strategy"]


def get_backtest_app_service():
    """回测应用服务（注入 SQLiteBacktestRepository 持久化回测结果）"""
    if "backtest" not in _app_services:
        from applications.backtest.services import BacktestApplicationService
        _app_services["backtest"] = BacktestApplicationService(
            repository=_get_sqlite_repo("backtest"),
        )
    return _app_services["backtest"]


def get_portfolio_app_service():
    """组合（模拟交易）应用服务（注入 4 个 SQLite 仓储持久化订单/持仓/成交/资金）"""
    if "portfolio" not in _app_services:
        from applications.portfolio.services import PortfolioApplicationService
        from domains.portfolio.services import PortfolioService
        portfolio_service = PortfolioService(
            order_repo=_get_sqlite_repo("portfolio_order"),
            position_repo=_get_sqlite_repo("portfolio_position"),
            trade_repo=_get_sqlite_repo("portfolio_trade"),
            cash_repo=_get_sqlite_repo("portfolio_cash"),
            initial_cash=1_000_000,
        )
        _app_services["portfolio"] = PortfolioApplicationService(
            portfolio_service=portfolio_service,
        )
    return _app_services["portfolio"]


def get_alert_app_service():
    """告警应用服务（注入 SQLiteAlertRepository + WebSocket 广播器）"""
    if "alert" not in _app_services:
        from applications.alert.services import AlertApplicationService
        from applications.realtime.broadcasters import AlertBroadcasterImpl
        from domains.alert.notifier import AlertNotifier
        # RFC-0001: 注入 AlertBroadcasterImpl（apps 层实现），不直接 import presentation.ws
        notifier = AlertNotifier(broadcaster=AlertBroadcasterImpl())
        _app_services["alert"] = AlertApplicationService(
            repository=_get_sqlite_repo("alert"),
            notifier=notifier,
        )
    return _app_services["alert"]


def get_signal_notifier():
    """因子信号/事件通知器（v2.7 B-003: 注入 broadcast_signal_alert + broadcast_event_detected）

    确保三个 WebSocket 广播通道均在 lifespan 中初始化：
    - broadcast_alert         → 通过 get_alert_app_service() 注入
    - broadcast_signal_alert  → 通过本函数注入
    - broadcast_event_detected → 通过本函数注入

    RFC-0001: 改用 apps.realtime.broadcasters 中的实现，不再 import presentation.ws
    """
    if "signal_notifier" not in _app_services:
        from applications.realtime.broadcasters import (
            EventDetectedBroadcasterImpl,
            SignalAlertBroadcasterImpl,
        )
        from domains.alert.notifier import SignalNotifier
        _app_services["signal_notifier"] = SignalNotifier(
            signal_broadcaster=SignalAlertBroadcasterImpl(),
            event_broadcaster=EventDetectedBroadcasterImpl(),
        )
    return _app_services["signal_notifier"]


def get_report_app_service():
    """报告应用服务（注入 SQLiteReportRepository 持久化报告）"""
    if "report" not in _app_services:
        from applications.report.services import ReportApplicationService
        _app_services["report"] = ReportApplicationService(
            report_repo=_get_sqlite_repo("report"),
        )
    return _app_services["report"]


def get_risk_app_service():
    """风控应用服务（注入 SQLiteRiskProfileRepository 持久化风控配置）"""
    if "risk" not in _app_services:
        from applications.risk.services import RiskApplicationService
        _app_services["risk"] = RiskApplicationService(
            profile_repo=_get_sqlite_repo("risk"),
        )
    return _app_services["risk"]


def get_signal_app_service():
    """信号应用服务（注入因子计算器 + 信号规则仓储 + 信号日志仓储 + 市场数据仓储）"""
    if "signal" not in _app_services:
        from applications.signal.services import SignalApplicationService
        from domains.factor.services import FactorCalculator
        from domains.factor.scoring import FactorScoringService
        from domains.strategy.signal_combination import SignalCombinationEngine
        from domains.factor.correlation import FactorCorrelationAnalyzer
        from infrastructure.signal.repositories import (
            SQLiteSignalRuleRepository,
            SQLiteSignalLogRepository,
        )

        data_dir = _data_dir()
        calculator = FactorCalculator()
        signal_rule_repo = SQLiteSignalRuleRepository(
            db_path=os.path.join(data_dir, "signals.db")
        )
        signal_log_repo = SQLiteSignalLogRepository(
            db_path=os.path.join(data_dir, "signals.db")
        )

        _app_services["signal"] = SignalApplicationService(
            factor_calculator=calculator,
            scoring_service=FactorScoringService(calculator),
            signal_engine=SignalCombinationEngine(calculator),
            correlation_analyzer=FactorCorrelationAnalyzer(calculator),
            signal_rule_repo=signal_rule_repo,
            signal_log_repo=signal_log_repo,
            market_data_repo=get_market_data_repository(),
        )
    return _app_services["signal"]


def get_statement_import_service():
    """对账单导入应用服务（注入 portfolio 成交/持仓仓储 + 默认对账单路径）"""
    if "statement_import" not in _app_services:
        from applications.portfolio.statement_import import (
            StatementImportService,
            StatementPaths,
        )
        from config.paths import DATA_DIR
        default_paths = StatementPaths(
            securities_balance=DATA_DIR / "BalanceStatement" / "03001204327438_SecuritiesBalanceStatement.json",
            proof_of_stake=DATA_DIR / "BalanceStatement" / "03001204327438_ProofOfStake.json",
        )
        _app_services["statement_import"] = StatementImportService(
            trade_repo=_get_sqlite_repo("portfolio_trade"),
            position_repo=_get_sqlite_repo("portfolio_position"),
            default_paths=default_paths,
        )
    return _app_services["statement_import"]


def get_kline_marker_app_service():
    """K 线 markers BFF 聚合应用服务（注入各领域 app service）"""
    if "kline_marker" not in _app_services:
        from applications.kline.services import KLineMarkerApplicationService
        _app_services["kline_marker"] = KLineMarkerApplicationService(
            market_data_svc=get_market_data_app_service(),
            strategy_svc=get_strategy_app_service(),
            portfolio_svc=get_portfolio_app_service(),
            backtest_svc=get_backtest_app_service(),
            alert_svc=get_alert_app_service(),
            risk_svc=get_risk_app_service(),
        )
    return _app_services["kline_marker"]


_prefetch_task_repo_singleton: Optional[SQLitePrefetchTaskRepository] = None


def get_prefetch_task_repository() -> SQLitePrefetchTaskRepository:
    """预取任务 SQLite 仓储单例"""
    global _prefetch_task_repo_singleton
    if _prefetch_task_repo_singleton is None:
        db_path = os.path.join(_data_dir(), "prefetch_tasks.db")
        _prefetch_task_repo_singleton = SQLitePrefetchTaskRepository(db_path=db_path)
    return _prefetch_task_repo_singleton


def get_tiered_prefetch_service():
    """K 线分层异步预取服务（v3.7 — 任务依赖图 RFC-0005）

    单例 + DI 装配：
    1. 注入 MarketDataRepository 协议实例（fetch 真实数据）
    2. 注入 PrefetchTaskRepository 协议实例（任务状态持久化）
    3. 恢复未完成任务（recover_running_tasks）
    4. 关键：futu_repo.set_on_kline_ready(svc.notify_kline_ready) 装配任务依赖图回调
       - futu_repository 在 fetch_and_cache_kline 写入缓存后触发此回调
       - 回调唤醒所有等待该 (code, kline_type) 的 waiter（factor_task 等）
    """
    if "tiered_prefetch" not in _app_services:
        from applications.market_data.prefetch import TieredPrefetchService
        svc = TieredPrefetchService()
        repo = get_market_data_repository()
        svc.set_repository(repo)
        svc.set_task_repository(get_prefetch_task_repository())
        # v3.7：装配任务依赖图回调（避免 futu_repo 直接 import 应用服务）
        # 仓储不感知 prefetch_service 的存在，仅暴露 callback 钩子
        repo.set_on_kline_ready(svc.notify_kline_ready)
        svc.recover_running_tasks()
        _app_services["tiered_prefetch"] = svc
    return _app_services["tiered_prefetch"]


# ---------- 实时订阅(v2.1 方式 C) ----------

_realtime_subscriber_singleton: Optional[Any] = None
_realtime_subscription_service_singleton: Optional[Any] = None


def get_realtime_subscriber() -> Optional[Any]:
    """实时订阅器单例(仅 REALTIME_ENABLED=True 时构造, v2.2 带 HandlerRegistry)"""
    global _realtime_subscriber_singleton
    if _realtime_subscriber_singleton is not None:
        return _realtime_subscriber_singleton
    try:
        from config.settings import get_settings
        settings = get_settings()
        if not settings.REALTIME_ENABLED:
            return None
        from infrastructure.market_data.realtime_repositories import SQLiteRealtimeMarketDataRepository
        from infrastructure.market_data.realtime.subscriber import RealtimeSubscriber
        from infrastructure.market_data.realtime.handler_registry import HandlerRegistry
        from infrastructure.market_data.realtime.sink import RealtimeSink
        from applications.realtime.broadcasters import RealtimeQuoteBroadcasterImpl

        db_path = getattr(settings, "CACHE_DB_PATH", "data/quant_cache.db")
        repo = SQLiteRealtimeMarketDataRepository(db_path=db_path)
        broadcaster = RealtimeQuoteBroadcasterImpl()

        # v2.2: sink 与 registry 在 subscriber 外部构造，支持 handler 热更
        sink = RealtimeSink(
            repo=repo,
            batch_size=getattr(settings, "REALTIME_DB_BATCH_SIZE", 200),
            broadcaster=broadcaster,
            broadcast_enabled=getattr(settings, "REALTIME_WS_BROADCAST", True),
        )
        registry = HandlerRegistry(sink=sink)
        registry.register_defaults(getattr(settings, "REALTIME_SUBTYPES", ["QUOTE", "ORDER_BOOK"]))

        _realtime_subscriber_singleton = RealtimeSubscriber(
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
        return _realtime_subscriber_singleton
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.warning("Failed to build realtime subscriber: %s", e)
        return None


def get_realtime_subscription_service() -> Optional[Any]:
    """实时订阅应用服务单例

    P1-4 修复：复用 subscriber 内部的 repo，避免重复创建 SQLiteRealtimeMarketDataRepository。
    P1-1/P1-2 修复：注入 position_reader（持仓仓储），供 auto_subscribe_portfolio_stocks 使用。
    """
    global _realtime_subscription_service_singleton
    if _realtime_subscription_service_singleton is not None:
        return _realtime_subscription_service_singleton
    subscriber = get_realtime_subscriber()
    if subscriber is None:
        return None
    from applications.market_data.realtime_subscription import RealtimeSubscriptionService
    # 复用 subscriber 持有的 repo（与 sink/aggregator 共用同一实例）
    repo = subscriber.repo
    _realtime_subscription_service_singleton = RealtimeSubscriptionService(
        subscriber=subscriber,
        repo=repo,
        position_reader=_get_sqlite_repo("portfolio_position"),
    )
    return _realtime_subscription_service_singleton


# ---------- 热更服务(v2.2) ----------

_subscription_reload_service_singleton: Optional[Any] = None


def get_subscription_reload_service() -> Optional[Any]:
    """订阅热更应用服务单例"""
    global _subscription_reload_service_singleton
    if _subscription_reload_service_singleton is not None:
        return _subscription_reload_service_singleton

    subscriber = get_realtime_subscriber()
    if subscriber is None:
        return None

    from applications.market_data.subscription_reload import SubscriptionReloadService
    from applications.realtime.broadcasters import RealtimeQuoteBroadcasterImpl

    _subscription_reload_service_singleton = SubscriptionReloadService(
        handler_registry=subscriber.registry,
        subscriber=subscriber,
        broadcaster=RealtimeQuoteBroadcasterImpl(),
    )
    return _subscription_reload_service_singleton


# ---------- 工具：JSON 转换 ----------

def to_json_safe(obj: Any) -> Any:
    """递归转换 numpy/pandas 类型为 JSON 可序列化类型"""
    try:
        import numpy as np
    except ImportError:
        np = None
    try:
        import pandas as pd
    except ImportError:
        pd = None
    from datetime import datetime

    if np is not None and isinstance(obj, np.ndarray):
        return obj.tolist()
    if np is not None and isinstance(obj, np.bool_):
        return bool(obj)
    if np is not None and isinstance(obj, np.integer):
        return int(obj)
    if np is not None and isinstance(obj, np.floating):
        return float(obj)
    if pd is not None and isinstance(obj, pd.Timestamp):
        return str(obj)
    if pd is not None and isinstance(obj, pd.Series):
        return to_json_safe(obj.to_dict())
    if pd is not None and isinstance(obj, pd.DataFrame):
        return to_json_safe(obj.to_dict(orient="records"))
    if isinstance(obj, dict):
        return {k: to_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_json_safe(i) for i in obj]
    if isinstance(obj, datetime):
        return obj.isoformat()
    if pd is not None:
        try:
            if pd.isna(obj):
                return None
        except (TypeError, ValueError):
            pass
    return obj


# ---------- 健康探针 ----------

def health_snapshot() -> dict:
    """健康检查快照（供 /health 端点）"""
    repo = get_market_data_repository()
    # FutuMarketDataRepository 包装了 cache_repo，db_path 在 cache_repo 上
    db_path = getattr(repo, "db_path", None) or getattr(getattr(repo, "cache_repo", None), "db_path", "unknown")
    return {
        "framework": "FastAPI + DDD",
        "repo_db_path": db_path,
        "repo_ready": True,
        "futu_available": repo.is_futu_available() if hasattr(repo, "is_futu_available") else False,
    }


def reset_singletons() -> None:
    """重置所有单例（用于测试）

    P1-5 修复：补全 3 个实时订阅相关单例，避免测试间状态泄漏。
    """
    global _repo_singleton, _futu_client_singleton
    global _realtime_subscriber_singleton, _realtime_subscription_service_singleton
    global _subscription_reload_service_singleton, _prefetch_task_repo_singleton
    # 关闭 futu 客户端
    if _futu_client_singleton is not None:
        try:
            _futu_client_singleton.close()
        except Exception:
            pass
    # 停止实时订阅器
    if _realtime_subscriber_singleton is not None:
        try:
            # subscriber.stop() 是 async，测试场景中同步忽略即可；
            # 其内部线程为 daemon，会随进程退出
            client = getattr(_realtime_subscriber_singleton, "_client", None)
            if client is not None:
                client.close()
        except Exception:
            pass
    _futu_client_singleton = None
    _repo_singleton = None
    _realtime_subscriber_singleton = None
    _realtime_subscription_service_singleton = None
    _subscription_reload_service_singleton = None
    _prefetch_task_repo_singleton = None
    _sqlite_repos.clear()
    _app_services.clear()
