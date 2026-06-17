"""
alerts API 路由（v2.7 DDD presentation/api/v1/alerts.py）

告警规则 CRUD / 日志查询 / 异常检测。调用 applications/alert/ 应用服务。
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Query

from presentation.deps import get_alert_app_service, get_market_data_repository, to_json_safe
from applications.alert.services import AlertApplicationService
from infrastructure.market_data.futu_repository import FutuMarketDataRepository
from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

router = APIRouter(prefix="/alert", tags=["alerts"])


@router.post("/rules", summary="创建告警规则（DDD）")
@handle_api_exceptions
async def create_rule(
    payload: dict = Body(default_factory=dict),
    svc: AlertApplicationService = Depends(get_alert_app_service),
):
    rule = svc.create_rule(payload)
    return api_success(rule)


@router.get("/rules", summary="查询告警规则（DDD）")
@handle_api_exceptions
async def list_rules(
    code: str = Query("", description="股票代码过滤"),
    svc: AlertApplicationService = Depends(get_alert_app_service),
):
    rules = svc.list_rules(code=code or None)
    return api_success({"rules": rules, "count": len(rules)})


@router.get("/logs", summary="查询告警日志（DDD）")
@handle_api_exceptions
async def list_logs(
    code: str = Query(""),
    limit: int = Query(100),
    svc: AlertApplicationService = Depends(get_alert_app_service),
):
    logs = svc.list_logs(code=code or None, limit=limit)
    return api_success({"logs": logs, "count": len(logs)})


@router.get("/stats", summary="告警统计（DDD）")
@handle_api_exceptions
async def stats(
    svc: AlertApplicationService = Depends(get_alert_app_service),
):
    return api_success(svc.stats())


@router.post("/anomaly/detect", summary="异常检测（DDD）")
@handle_api_exceptions
async def detect_anomaly(
    payload: dict = Body(default_factory=dict),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")

    from domains.alert.anomaly import AnomalyDetector
    df = repo.get_kline(code=code, kline_type=kline_type)
    if df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"无K线数据: {code}")

    detector = AnomalyDetector()
    anomalies = detector.detect_all(code=code, kline_df=df, kline_type=kline_type)
    return api_success({"anomalies": anomalies, "count": len(anomalies)})
