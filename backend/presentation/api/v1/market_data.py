"""
market_data API 路由（v2.7 DDD presentation/api/v1/market_data.py）

K线 / 实时行情 / 复权 / 多周期。调用 applications/market_data/ 应用服务。
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Query

from presentation.deps import (
    get_market_data_app_service,
    to_json_safe,
)
from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

router = APIRouter(prefix="/market-data", tags=["market_data"])


@router.get("/kline", summary="获取 K 线（DDD）")
@handle_api_exceptions
async def get_kline(
    code: str = Query(..., description="股票代码"),
    kline_type: str = Query("K_DAY", description="K线类型 K_DAY/K_WEEK/K_MONTH/K_1M/K_5M/..."),
    start: str = Query("", description="开始日期 YYYY-MM-DD"),
    end: str = Query("", description="结束日期 YYYY-MM-DD"),
    adjust: str = Query("NONE", description="复权类型 NONE/FORWARD/BACKWARD"),
    count: int = Query(0, description="返回条数（0 = 全部）"),
):
    svc = get_market_data_app_service()
    if svc.repository is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "market_data repository not configured")
    df = svc.repository.get_kline(
        code=code, kline_type=kline_type,
        start=start or None, end=end or None, adjust=adjust,
    )
    if count > 0:
        df = df.tail(count)
    return api_success({
        "code": code,
        "kline_type": kline_type,
        "rows": to_json_safe(df.to_dict(orient="records")),
        "count": len(df),
    })


@router.post("/kline/save", summary="保存 K 线（DDD）")
@handle_api_exceptions
async def save_kline(payload: dict = Body(default_factory=dict)):
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    rows = payload.get("rows", [])
    if not code or not rows:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code/rows")
    import pandas as pd
    df = pd.DataFrame(rows)
    svc = get_market_data_app_service()
    if svc.repository is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "market_data repository not configured")
    n = svc.repository.save_kline(code, kline_type, df)
    return api_success({"saved_rows": n})


@router.get("/summary", summary="K 线摘要（DDD）")
@handle_api_exceptions
async def kline_summary(
    code: str = Query(...),
    kline_type: str = Query("K_DAY"),
):
    svc = get_market_data_app_service()
    summary = svc.get_kline_summary(code=code, kline_type=kline_type)
    return api_success(summary)


@router.get("/kline/with_factors", summary="K 线 + 同步计算因子（DDD）")
@handle_api_exceptions
async def kline_with_factors(
    code: str = Query(...),
    kline_type: str = Query("K_DAY"),
    factors: str = Query("", description="逗号分隔的因子名列表"),
    start: str = Query(""),
    end: str = Query(""),
    adjust: str = Query("NONE"),
):
    from applications.market_data.services import KlineRequest
    factor_names = [f.strip() for f in factors.split(",") if f.strip()] or None
    req = KlineRequest(
        code=code, kline_type=kline_type,
        start=start or None, end=end or None, adjust=adjust,
    )
    svc = get_market_data_app_service()
    resp = svc.get_kline_with_factors(req, factor_names=factor_names)
    return api_success({
        "code": resp.code,
        "kline_type": resp.kline_type,
        "kline_rows": to_json_safe(resp.kline.to_dict(orient="records")),
        "factors": to_json_safe(resp.factors.to_dict(orient="records")) if not resp.factors.empty else [],
        "ic": resp.ic,
    })
