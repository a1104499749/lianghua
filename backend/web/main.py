"""
FastAPI 入口 - lianghua 量化分析系统

完整 FastAPI + orval 标准架构：
- 所有 API 路由通过 FastAPI APIRouter 实现
- 统一响应格式 {code, data, message}
- 集成 WebSocket 实时推送
- 自动生成 OpenAPI 规范（前端 orval 自动消费）
- 静态文件服务（React 前端）
- 启动时初始化 DataCache、AlertEngine、Scheduler 等

启动：
    uvicorn backend.web.main:app --host 0.0.0.0 --port 5023

API 清单见 docs/api-inventory.md
"""
from __future__ import annotations

import json
import logging
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

# backend/ 加入 sys.path - 指向 backend/ 目录，使 `from web.xxx import yyy` 可用
_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
# 兼容旧引用：项目根目录
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
BACKEND_DIR = _BACKEND_DIR

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

logger = logging.getLogger(__name__)


# ============================================================
# 全局资源（lifespan 初始化）
# ============================================================

class AppState:
    """全局应用状态"""
    cache: Optional[object] = None
    futu_client: Optional[object] = None
    alert_engine: Optional[object] = None
    scheduler: Optional[object] = None


app_state = AppState()


def get_cache():
    """全局 cache 访问器（兼容老代码）"""
    if app_state.cache is None:
        from core.data_cache import DataCache
        from config import DB_PATH
        app_state.cache = DataCache(DB_PATH)
    return app_state.cache


def get_client():
    """全局 futu client 访问器（兼容老代码）"""
    if app_state.futu_client is None:
        from core.futu_client import FutuClient
        from config import FUTU_HOST, FUTU_PORT
        app_state.futu_client = FutuClient(host=FUTU_HOST, port=FUTU_PORT)
    return app_state.futu_client


# ============================================================
# Lifespan 钩子
# ============================================================

@asynccontextmanager
async def lifespan(fastapi_app: FastAPI):
    """FastAPI 启动/关闭钩子"""
    # ===== 启动阶段 =====
    logger.info("=" * 60)
    logger.info("FastAPI 启动: lianghua 量化分析系统")
    logger.info("=" * 60)

    try:
        # 1. 初始化 DataCache
        from core.data_cache import DataCache
        from config import DB_PATH
        app_state.cache = DataCache(DB_PATH)
        logger.info("✓ DataCache 初始化完成: %s", DB_PATH)

        # 2. 初始化 FutuClient
        from core.futu_client import FutuClient
        from config import FUTU_HOST, FUTU_PORT
        app_state.futu_client = FutuClient(host=FUTU_HOST, port=FUTU_PORT)
        logger.info("✓ FutuClient 初始化完成: %s:%s", FUTU_HOST, FUTU_PORT)

        # 3. 注入依赖到各 API 模块
        from web.api.finance import set_finance_deps
        from web.api.trade_records import set_trade_cache
        from web.api.trace import set_trace_cache
        from web.api.analysis import set_analysis_deps
        from web.api.factors import set_factors_cache
        from web.api.events import set_events_deps
        from web.api.stats import set_stats_deps
        from web.api.alerts import set_alert_engine
        from web.api.factor_v2 import set_factor_v2_cache

        set_finance_deps(app_state.cache, get_client)
        set_trade_cache(app_state.cache)
        set_trace_cache(app_state.cache)
        set_analysis_deps(app_state.cache, get_client)
        set_factors_cache(app_state.cache)
        set_stats_deps(app_state.cache)
        # 提前 import ws 广播函数以供 set_events_deps 使用
        from web.ws import broadcast_progress
        set_events_deps(app_state.cache, broadcast_progress)
        set_factor_v2_cache(app_state.cache)

        # indicators 依赖
        from web.api.indicators import set_cache as set_indicators_cache
        set_indicators_cache(app_state.cache)

        logger.info("✓ 基础 API 依赖注入完成")

        # 4. 初始化 Scheduler
        from core.scheduler import scheduler
        app_state.scheduler = scheduler

        # 5. 注入 scheduler 依赖（含广播函数）
        from web.api.scheduler import set_scheduler_deps
        from web.api.market import set_market_deps
        from web.ws import (
            broadcast_anomaly, broadcast_backtest_result,
        )

        set_scheduler_deps(
            app_state.scheduler,
            app_state.cache,
            get_client,
            broadcast_progress,
            broadcast_anomaly,
            broadcast_backtest_result,
        )
        set_market_deps(
            app_state.cache,
            get_client,
            broadcast_progress,
            broadcast_backtest_result,
            broadcast_anomaly,
        )

        # data_ops 依赖
        from web.api.data_ops import set_data_ops_deps
        set_data_ops_deps(
            app_state.cache,
            get_client,
            broadcast_progress,
            broadcast_backtest_result,
        )

        logger.info("✓ Scheduler & Market & DataOps API 依赖注入完成")

        # 6. 初始化 AlertEngine
        from alerts.alert_engine import AlertEngine
        from config import ALERT_CONFIG
        app_state.alert_engine = AlertEngine(
            data_cache=app_state.cache,
            futu_client_getter=get_client,
            poll_interval=ALERT_CONFIG.get('poll_interval', 60),
        )
        set_alert_engine(app_state.alert_engine)
        logger.info("✓ AlertEngine 初始化完成")

        # 7. 启动 AlertEngine 轮询
        if ALERT_CONFIG.get('enabled', True):
            app_state.alert_engine.start_polling()
            logger.info("✓ AlertEngine 轮询已启动")

        # 8. 注册 factor_v2 / trace 蓝图（如果还有遗留 Flask 蓝图）
        # 跳过 - 全部走 FastAPI router

        # 9. 启动 Scheduler
        app_state.scheduler.start()
        logger.info("✓ Scheduler 已启动")

        logger.info("=" * 60)
        logger.info("lianghua FastAPI 应用就绪")
        logger.info("Swagger UI: http://localhost:5023/docs")
        logger.info("OpenAPI:    http://localhost:5023/openapi.json")
        logger.info("=" * 60)

    except Exception as e:
        logger.error("✗ FastAPI 启动失败: %s", e, exc_info=True)
        raise

    yield

    # ===== 关闭阶段 =====
    logger.info("FastAPI 关闭: 清理资源...")
    try:
        if app_state.alert_engine:
            app_state.alert_engine.stop_polling()
        if app_state.scheduler:
            app_state.scheduler.stop()
    except Exception as e:
        logger.error(f"关闭资源失败: {e}")
    logger.info("FastAPI 关闭完成")


# ============================================================
# FastAPI 应用实例
# ============================================================

app = FastAPI(
    title="lianghua Quant API",
    version="2.0.0",
    description=(
        "lianghua 量化分析系统 FastAPI 入口\n\n"
        "- 统一响应格式: {code, data, message}\n"
        "- 自动生成 OpenAPI 规范（orval 直接消费）\n"
        "- 集成 WebSocket 实时推送\n"
        "- 完整 API 清单见 docs/api-inventory.md"
    ),
    lifespan=lifespan,
)

# CORS（开发环境开放）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# 元信息端点
# ============================================================

@app.get("/health", tags=["meta"], summary="健康检查")
async def health():
    """健康检查端点"""
    cache_ready = app_state.cache is not None
    client_ready = app_state.futu_client is not None
    return {
        "code": 0,
        "data": {
            "status": "ok" if (cache_ready and client_ready) else "degraded",
            "framework": "FastAPI",
            "cache_ready": cache_ready,
            "client_ready": client_ready,
            "alert_engine_running": app_state.alert_engine is not None,
            "scheduler_running": app_state.scheduler is not None,
        },
        "message": "success",
    }


@app.get("/api_inventory", tags=["meta"], summary="API 端点清单摘要")
async def api_inventory():
    """API 端点清单摘要"""
    inventory_path = Path(_PROJECT_ROOT) / "docs" / "api-inventory.md"
    if inventory_path.exists():
        try:
            content = inventory_path.read_text(encoding="utf-8")
            summary_lines = [
                line.strip() for line in content.splitlines()
                if "端点总数" in line or "已迁移" in line or "待迁移" in line
            ]
            if summary_lines:
                return {"code": 0, "data": {"summary": summary_lines[0]}, "message": "success"}
        except Exception as e:
            return {"code": 3001, "message": str(e), "data": None}
    return {"code": 0, "data": {"summary": "见 docs/api-inventory.md"}, "message": "success"}


@app.get("/api/cache/health", tags=["meta"], summary="缓存健康检查")
async def api_cache_health():
    """缓存健康检查（与 /api/trace/cache/health 镜像）"""
    try:
        from core.cache_monitor import get_cache_monitor, get_indicator_cache_monitor
        cm = get_cache_monitor()
        im = get_indicator_cache_monitor()
        return {
            "code": 0,
            "data": {
                "table_health": cm.health_check(),
                "indicator_health": im.get_report(),
            },
            "message": "success",
        }
    except Exception as e:
        return {"code": 1001, "message": str(e), "data": None}


# ============================================================
# 注册 API Router
# ============================================================

# 基础数据 / 统计
from web.api.stats import router as stats_router
from web.api.factors import router as factors_router
from web.api.factor_v2 import router as factor_v2_router
from web.api.events import router as events_router

# 业务模块
from web.api.finance import router as finance_router
from web.api.trade_records import router as trade_records_router
from web.api.risk import router as risk_router
from web.api.alerts import router as alerts_router
from web.api.indicators import router as indicators_router
from web.api.data_ops import router as data_ops_router
from web.api.trace import router as trace_router
from web.api.analysis import router as analysis_router

# 市场数据 / 回测
from web.api.market import router as market_router
from web.api.scheduler import router as scheduler_router

# WebSocket
from web.ws import ws_router

# 通用前缀 /api
API_PREFIX = "/api"

# 注册所有 router
app.include_router(stats_router, prefix=API_PREFIX)
app.include_router(factors_router, prefix=API_PREFIX)
app.include_router(factor_v2_router, prefix=f"{API_PREFIX}/factor_v2")
app.include_router(events_router, prefix=API_PREFIX)
app.include_router(finance_router, prefix=API_PREFIX)
app.include_router(trade_records_router, prefix=API_PREFIX)
app.include_router(risk_router, prefix=API_PREFIX)
app.include_router(alerts_router, prefix=API_PREFIX)
app.include_router(indicators_router, prefix=API_PREFIX)
app.include_router(data_ops_router, prefix=API_PREFIX)
app.include_router(trace_router, prefix=API_PREFIX)
app.include_router(analysis_router, prefix=API_PREFIX)
app.include_router(market_router, prefix=API_PREFIX)
app.include_router(scheduler_router, prefix=API_PREFIX)

# WebSocket 路由（不需要 /api 前缀）
app.include_router(ws_router)

logger.info("FastAPI app created: all routers registered")


# ============================================================
# 静态文件服务（React 前端）
# ============================================================

# 静态资源路径
STATIC_DIR = Path(__file__).parent / "static"
TEMPLATES_DIR = Path(__file__).parent / "templates"


@app.get("/", include_in_schema=False)
async def serve_index():
    """主页（原版 index.html）"""
    index_html = STATIC_DIR / "index.html"
    if index_html.exists():
        return FileResponse(index_html)
    return JSONResponse(
        {"code": 0, "data": {"message": "lianghua API"}, "message": "success"},
    )


@app.get("/react", include_in_schema=False)
@app.get("/react/", include_in_schema=False)
async def serve_react_app():
    """React 新版页面"""
    react_index = STATIC_DIR / "react" / "index.html"
    if react_index.exists():
        return FileResponse(react_index)
    return JSONResponse(
        {"code": 3001, "message": "React build not found", "data": None},
        status_code=404,
    )


@app.get("/react/{filename:path}", include_in_schema=False)
async def serve_react_static(filename: str):
    """React 静态资源（JS/CSS/图片等）"""
    file_path = STATIC_DIR / "react" / filename
    if file_path.exists() and file_path.is_file():
        return FileResponse(file_path)
    # SPA fallback - 返回 index.html
    react_index = STATIC_DIR / "react" / "index.html"
    if react_index.exists():
        return FileResponse(react_index)
    return JSONResponse(
        {"code": 3001, "message": f"File not found: {filename}", "data": None},
        status_code=404,
    )


# 挂载 /static 目录
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ============================================================
# 全局异常处理
# ============================================================

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理 - 统一返回 {code, data, message} 格式
    
    保留 FastAPI 内置的 HTTPException 处理（404/422 等），
    仅对未预期的异常做统一包装。
    """
    from fastapi import HTTPException
    from fastapi.exception_handlers import http_exception_handler

    # HTTPException（404、422 等）交给 FastAPI 默认处理器
    if isinstance(exc, HTTPException):
        return await http_exception_handler(request, exc)

    logger.error(f"Unhandled exception in {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "code": 1001,
            "data": None,
            "message": f"服务器内部错误: {str(exc)}",
        },
    )


# ============================================================
# CLI 入口
# ============================================================

if __name__ == "__main__":
    import uvicorn
    from config import WEB_HOST, WEB_PORT
    uvicorn.run("web.main:app", host=WEB_HOST, port=WEB_PORT, reload=True)
