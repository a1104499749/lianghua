"""
FastAPI 应用入口（v2.7 DDD presentation/main.py）

- 纯 DDD 路径：lifespan 初始化 application services
- API 路径：/api/v1/*
- WebSocket：/ws
- 健康检查：/api/v1/meta/health

无 set_xxx_deps 兼容代码（v2 §2.2 ADR-006）。
"""
from __future__ import annotations

import logging
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

# 把 backend/ 与项目根加入 sys.path
_BACKEND_DIR = os.path.abspath(os.path.dirname(__file__))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动时初始化 application services（DDD 路径）

    v2.7 B-003: 显式初始化三个 WebSocket 广播通道：
    - broadcast_alert         → 通过 get_alert_app_service() 注入 AlertNotifier
    - broadcast_signal_alert  → 通过 get_signal_notifier() 注入 SignalNotifier
    - broadcast_event_detected → 通过 get_signal_notifier() 注入 SignalNotifier

    v2.0: 启动时统一初始化所有仓储 schema + WAL 模式 + DuckDB ATTACH，
    避免运行时首次请求触发 PRAGMA 抢文件锁（消除 database is locked）。
    详见 docs/数据流深度分析与性能优化方案-v2.md §4.4
    """
    # 强制预实例化所有应用服务（确保启动时一切就绪）
    import asyncio
    from presentation.deps import (
        get_market_data_app_service,
        get_factor_app_service,
        get_strategy_app_service,
        get_backtest_app_service,
        get_portfolio_app_service,
        get_alert_app_service,
        get_report_app_service,
        get_risk_app_service,
        get_signal_notifier,
        get_tiered_prefetch_service,
        get_realtime_subscriber,
        get_subscription_reload_service,
    )
    get_market_data_app_service()
    get_factor_app_service()
    get_strategy_app_service()
    get_backtest_app_service()
    get_portfolio_app_service()
    get_alert_app_service()
    get_report_app_service()
    get_risk_app_service()
    # v2.7 B-003: 显式初始化 SignalNotifier，确保 broadcast_signal_alert /
    # broadcast_event_detected 两个 WebSocket 通道在启动时注入
    get_signal_notifier()

    # P0-2: 后台同步对账单（不阻塞 lifespan，启动后异步执行）
    async def _sync_statements_bg():
        """后台同步对账单，确保持仓表非空"""
        try:
            from presentation.deps import get_statement_import_service
            import_svc = get_statement_import_service()
            # sync_all() 是同步阻塞调用，放到线程池执行避免阻塞事件循环
            sync_result = await asyncio.to_thread(import_svc.sync_all)
            logger.info(
                "Auto-synced portfolio statements: trades=%d positions=%d",
                sync_result.get("trades", {}).get("imported", 0),
                sync_result.get("positions", {}).get("imported", 0),
            )
        except FileNotFoundError as e:
            logger.warning("对账单文件缺失，跳过自动同步: %s", e)
        except Exception as e:
            logger.warning("自动同步对账单失败（不阻塞启动）: %s", e)

    asyncio.create_task(_sync_statements_bg())
    # v3.1: 恢复未完成的 K 线分层预取任务并在后台线程重启分钟数据拉取
    prefetch_svc = get_tiered_prefetch_service()
    recovered = prefetch_svc.recover_running_tasks()
    if recovered:
        for task in recovered:
            asyncio.create_task(
                asyncio.to_thread(prefetch_svc.run_async_minute_segments, task.task_id)
            )
        logger.info(f"DDD application services initialized; recovered {len(recovered)} prefetch tasks")
    else:
        logger.info("DDD application services initialized (3 WebSocket channels: alert / signal_alert / event_detected)")

    # v2.2: 启动富途实时订阅(方式 C + HandlerRegistry 热更)
    realtime_subscriber = get_realtime_subscriber()
    if realtime_subscriber is not None:
        asyncio.create_task(realtime_subscriber.start())
        logger.info("Realtime subscriber initialized (way C + HandlerRegistry)")

        # P2-5: 轮询 OpenD 连接就绪后自动订阅持仓股（替代硬编码 sleep）
        async def _auto_subscribe_portfolio():
            """轮询 subscriber 连接状态，就绪后自动订阅持仓股的 QUOTE + ORDER_BOOK"""
            # 最多等待 10 秒（100 次 × 0.1s），避免 OpenD 未启动时无限阻塞
            for _ in range(100):
                if realtime_subscriber.is_connected():
                    break
                await asyncio.sleep(0.1)
            else:
                logger.warning("OpenD 连接超时（10s），跳过自动订阅持仓股")
                return

            try:
                from presentation.deps import get_realtime_subscription_service
                svc = get_realtime_subscription_service()
                if svc is not None:
                    result = svc.auto_subscribe_portfolio_stocks()
                    if result.get("subscribed"):
                        logger.info("Auto-subscribed %d portfolio stocks: %s",
                                    len(result["subscribed"]), result["subscribed"])
                    elif result.get("error"):
                        logger.warning("Auto-subscribe skipped: %s", result["error"])
            except Exception as e:
                logger.warning("Auto-subscribe portfolio stocks failed: %s", e)

        asyncio.create_task(_auto_subscribe_portfolio())

        # v2.2: SIGHUP 信号触发 handler 热更（Unix 系统）
        if sys.platform != "win32":
            import signal

            def _sighup_handler(signum, frame):
                reload_svc = get_subscription_reload_service()
                if reload_svc:
                    record = reload_svc.reload_handlers()
                    if record.success:
                        logger.info("SIGHUP reload: version=%d", record.version)
                    else:
                        logger.error("SIGHUP reload failed: %s", record.error)

            signal.signal(signal.SIGHUP, _sighup_handler)
            logger.info("SIGHUP handler installed for handler hot-reload")

    # ✅ v2.0: 启动时预热所有 SQLite 仓储（建表 + WAL 模式）
    # + 预初始化 DuckDB ATTACH（避免运行时首次查询 ATTACH 耗时）
    # 消除"首次请求时 _init_schema 抢文件锁导致 database is locked"
    try:
        from config.settings import get_settings
        from infrastructure.market_data.repositories import (
            SQLiteMarketDataRepository,
            SQLitePrefetchTaskRepository,
        )
        from infrastructure.factor.result_repository import SQLiteFactorResultRepository
        from shared.infrastructure.database import get_analytics_db

        settings = get_settings()
        cache_db = getattr(settings, "CACHE_DB_PATH", "data/quant_cache.db")
        factor_db = getattr(settings, "FACTOR_DB_PATH", "data/factor_results.db")

        # 触发 _init_schema（WAL + indexes）
        SQLiteMarketDataRepository(db_path=cache_db)
        SQLitePrefetchTaskRepository(db_path=cache_db)
        SQLiteFactorResultRepository(db_path=factor_db)

        # 预初始化 DuckDB（v2.0 接管 load_factor_panel）
        adb = get_analytics_db(db_path=cache_db)
        if adb.available:
            health = adb.health_check()
            logger.info(f"DuckDB ready: v{health.get('version')}, "
                        f"{health.get('tables_accessible', 0)} rows accessible")
    except Exception as e:
        # 初始化失败不阻塞应用启动（运行时仍可重试）
        logger.warning(f"v2.0 lifespan pre-init partial failure: {e}")

    yield
    # 关闭时清理
    if realtime_subscriber is not None:
        try:
            await realtime_subscriber.stop()
        except Exception:
            pass
    try:
        from shared.infrastructure.database import get_analytics_db
        adb = get_analytics_db()
        adb.close()
    except Exception:
        pass


def create_app() -> FastAPI:
    """构造 FastAPI 应用"""
    app = FastAPI(
        title="lianghua Quant API",
        version="2.7.0",
        description="DDD 架构量化分析后端（v2.7 DDD 纯净版）",
        lifespan=lifespan,
    )

    # 中间件（注册顺序：后注册先执行 → 请求经 Timing → RequestId → ErrorHandling → 业务）
    from presentation.middleware import (
        ErrorHandlingMiddleware,
        RequestIdMiddleware,
        TimingMiddleware,
        KlineCoalesceMiddleware,  # v3.7 L3：K 线拉线同 key 合并（防前端 ResizeObserver 抖动）
    )
    app.add_middleware(ErrorHandlingMiddleware)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(TimingMiddleware)
    app.add_middleware(KlineCoalesceMiddleware)

    # CORS（开发期开放）
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 注册 v1 API 路由（全部 /api/v1/*）
    from presentation.api import register_v1_routes
    register_v1_routes(app)

    # 注册 WebSocket（RFC-0001: 路由层迁到 presentation/api/ws_router.py）
    from presentation.api.ws_router import ws_router
    app.include_router(ws_router)

    # 静态资源：React SPA（Vite 构建产物落到 backend/presentation/static/react/）
    from fastapi.staticfiles import StaticFiles
    react_dir = Path(_BACKEND_DIR) / "static" / "react"
    if react_dir.exists():
        app.mount("/react", StaticFiles(directory=str(react_dir), html=True), name="react")

    return app


app = create_app()
