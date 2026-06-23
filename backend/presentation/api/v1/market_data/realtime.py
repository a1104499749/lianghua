"""
实时行情相关路由：订阅 / tick / 合成 K 线 / 盘口 / 持仓自动订阅
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query

from applications.market_data.realtime_subscription import RealtimeSubscriptionService
from presentation.deps import get_realtime_subscription_service
from presentation.schemas.market_data import RealtimeSubscribeBody, RealtimeUnsubscribeBody

from ..api_utils import ApiErrorCode, api_error, api_success, handle_api_exceptions

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/market-data", tags=["market_data_realtime"])


@router.post("/realtime/subscribe", summary="订阅实时行情")
@handle_api_exceptions
async def realtime_subscribe(
    payload: RealtimeSubscribeBody,
    svc: RealtimeSubscriptionService = Depends(get_realtime_subscription_service),
):
    """前端调用,订阅某只股票的实时行情"""
    if not payload.code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")
    if svc is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "实时订阅未启用")
    result = svc.subscribe(payload.code, payload.subtypes)
    return api_success({"code": payload.code, "subtypes": payload.subtypes or ["QUOTE"], "opend_result": result})


@router.post("/realtime/unsubscribe", summary="取消实时行情订阅")
@handle_api_exceptions
async def realtime_unsubscribe(
    payload: RealtimeUnsubscribeBody,
    svc: RealtimeSubscriptionService = Depends(get_realtime_subscription_service),
):
    if not payload.code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")
    if svc is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "实时订阅未启用")
    result = svc.unsubscribe(payload.code, payload.subtypes)
    return api_success({"code": payload.code, "opend_result": result})


@router.get("/realtime/subscription", summary="查询实时订阅状态（额度 + 列表）")
@handle_api_exceptions
async def realtime_subscription_status(
    svc: RealtimeSubscriptionService = Depends(get_realtime_subscription_service),
):
    """查询富途实时订阅状态"""
    if svc is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "实时订阅未启用")
    try:
        status = svc.query_subscription()
    except Exception as e:
        logger.warning("Failed to query OpenD subscription: %s", e)
        status = svc.get_local_subscription_status()
        status["opend_query_error"] = str(e)
    return api_success(status)


@router.get("/realtime/ticks", summary="查询最近实时 tick")
@handle_api_exceptions
async def realtime_ticks(
    code: str = Query(...),
    limit: int = Query(100, ge=1, le=1000),
    svc: RealtimeSubscriptionService = Depends(get_realtime_subscription_service),
):
    if svc is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "实时订阅未启用")
    rows = svc.get_recent_ticks(code, limit)
    return api_success({"code": code, "rows": rows, "count": len(rows)})


@router.get("/realtime/kline/{code}/{ktype}", summary="查询实时合成 K 线")
@handle_api_exceptions
async def realtime_kline(
    code: str,
    ktype: str,
    svc: RealtimeSubscriptionService = Depends(get_realtime_subscription_service),
):
    """查询由实时 tick 聚合合成的最新一根 K 线（支持 K_1M / K_DAY）"""
    if svc is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "实时订阅未启用")
    data = svc.get_realtime_kline(code, ktype)
    if data is None:
        return api_error(ApiErrorCode.BUSINESS_ERROR, f"暂无 {code} 的 {ktype} 实时 K 线")
    return api_success(data)


@router.get("/realtime/orderbook/{code}", summary="查询最新五档盘口")
@handle_api_exceptions
async def realtime_orderbook(
    code: str,
    svc: RealtimeSubscriptionService = Depends(get_realtime_subscription_service),
):
    """查询由 ORDER_BOOK 推送合成的最新五档盘口数据"""
    if svc is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "实时订阅未启用")
    data = svc.get_latest_order_book(code)
    if data is None:
        return api_error(ApiErrorCode.BUSINESS_ERROR, f"暂无 {code} 的五档盘口数据")
    return api_success(data)


@router.post("/realtime/auto-subscribe-portfolio", summary="自动订阅持仓股的 QUOTE + ORDER_BOOK")
@handle_api_exceptions
async def realtime_auto_subscribe_portfolio(
    svc: RealtimeSubscriptionService = Depends(get_realtime_subscription_service),
):
    """从 portfolio 仓储读取当前持仓，为每只持仓股订阅 3 秒快照和五档盘口"""
    if svc is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "实时订阅未启用")
    result = svc.auto_subscribe_portfolio_stocks()
    return api_success(result)
