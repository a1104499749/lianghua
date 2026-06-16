"""
meta API 路由（v2.7 DDD presentation/api/v1/meta.py）

健康检查 / 系统信息 / 事件总线统计。
"""
from __future__ import annotations

from fastapi import APIRouter

from presentation.deps import health_snapshot
from event_bus.bus import event_bus
from .api_utils import api_success, handle_api_exceptions

router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("/health", summary="健康检查（DDD）")
@handle_api_exceptions
async def health():
    return api_success(health_snapshot())


@router.get("/event_bus/stats", summary="事件总线统计（DDD）")
@handle_api_exceptions
async def event_bus_stats():
    return api_success(event_bus.get_stats())


@router.post("/event_bus/reset", summary="重置事件总线统计（DDD）")
@handle_api_exceptions
async def event_bus_reset():
    event_bus.reset_stats()
    return api_success({"reset": True})


@router.get("/info", summary="系统信息（DDD）")
@handle_api_exceptions
async def info():
    return api_success({
        "framework": "FastAPI + DDD",
        "version": "v2.7",
        "contexts": [
            "market_data", "factor", "strategy", "backtest",
            "portfolio", "alert", "risk", "report",
        ],
        "endpoint_prefix": "/api/v1",
    })
