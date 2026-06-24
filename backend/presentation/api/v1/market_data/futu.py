"""
futu-api 相关路由：主动拉取 / 快照 / 搜索 / 连接状态 / 额度
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Body, Depends, Query

from infrastructure.market_data.futu_repository import FutuMarketDataRepository
from presentation.deps import get_market_data_repository, to_json_safe

from ..api_utils import ApiErrorCode, api_error, api_success, handle_api_exceptions

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/market-data", tags=["market_data_futu"])


@router.post("/kline/fetch", summary="从 futu-api 拉取 K 线并缓存")
@handle_api_exceptions
async def fetch_kline(
    payload: dict = Body(default_factory=dict),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """主动从 futu-api 拉取 K 线并写入本地缓存。"""
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    start = payload.get("start") or None
    end = payload.get("end") or None
    adjust = payload.get("adjust", "QFQ")
    count = int(payload.get("count", 1000))

    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")

    if not repo.is_futu_available():
        return api_error(
            ApiErrorCode.FUTU_API_ERROR,
            "富途 OpenD 未运行或无法连接，请先启动 OpenD",
        )

    df = repo.fetch_and_cache_kline(
        code=code, kline_type=kline_type,
        start=start, end=end, adjust=adjust, count=count,
    )
    return api_success({
        "code": code,
        "kline_type": kline_type,
        "rows": to_json_safe(df.to_dict(orient="records")),
        "count": len(df),
        "cached": True,
    })


@router.get("/snapshot", summary="实时行情快照（futu-api）")
@handle_api_exceptions
async def get_snapshot(
    codes: str = Query(..., description="股票代码列表，逗号分隔（如 SZ.000725,SH.600000）"),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """获取实时行情快照（futu-api get_market_snapshot）"""
    code_list = [c.strip() for c in codes.split(",") if c.strip()]
    if not code_list:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少股票代码")

    if not repo.is_futu_available():
        return api_error(
            ApiErrorCode.FUTU_API_ERROR,
            "富途 OpenD 未运行或无法连接，请先启动 OpenD",
        )

    df = repo.get_snapshot(code_list)
    return api_success({
        "rows": to_json_safe(df.to_dict(orient="records")),
        "count": len(df),
    })


@router.get("/snapshot-fallback", summary="行情快照（futu 不可用时回退到 K 线缓存最新收盘价）")
@handle_api_exceptions
async def get_snapshot_fallback(
    codes: str = Query(..., description="股票代码列表，逗号分隔（如 SZ.000725,SH.600000）"),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """优先 futu-api 快照；OpenD 不可用时取 K 线缓存最近一条 close 兜底"""
    code_list = [c.strip() for c in codes.split(",") if c.strip()]
    if not code_list:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少股票代码")

    rows: list[dict] = []
    try:
        if repo.is_futu_available():
            df = repo.get_snapshot(code_list)
            if not df.empty:
                rows = to_json_safe(df.to_dict(orient="records"))
    except Exception:
        pass

    fetched_codes = {str(r.get("code", "")) for r in rows}
    missing_codes = [c for c in code_list if c not in fetched_codes]
    for code in missing_codes:
        try:
            df = repo.get_kline(code=code, kline_type="K_DAY", count=2)
            if not df.empty:
                row = df.iloc[-1]
                prev_close = float(row.get("close", 0))
                if len(df) >= 2:
                    prev_close = float(df.iloc[-2].get("close", prev_close))
                rows.append({
                    "code": code,
                    "name": "",
                    "last_price": float(row.get("close", 0)),
                    "open": float(row.get("open", 0)),
                    "high": float(row.get("high", 0)),
                    "low": float(row.get("low", 0)),
                    "prev_close": prev_close,
                    "update_time": str(row.get("time_key", "")),
                    "fallback": True,
                })
        except Exception:
            continue

    return api_success({"rows": rows, "count": len(rows), "futu": len(rows) - len(missing_codes)})


@router.get("/search", summary="搜索股票（futu-api）")
@handle_api_exceptions
async def search_stock(
    keyword: str = Query(..., description="股票代码或名称片段"),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """搜索股票（futu-api，通过快照验证）"""
    if not repo.is_futu_available():
        return api_error(
            ApiErrorCode.FUTU_API_ERROR,
            "富途 OpenD 未运行或无法连接，请先启动 OpenD",
        )

    df = repo.search_stock(keyword)
    return api_success({
        "keyword": keyword,
        "rows": to_json_safe(df.to_dict(orient="records")),
        "count": len(df),
    })


@router.get("/futu/status", summary="futu OpenD 连接状态")
@handle_api_exceptions
async def futu_status(
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """检测 futu OpenD 是否可用"""
    return api_success({
        "available": repo.is_futu_available(),
    })


@router.get("/futu/quota", summary="futu 历史 K 线额度（v3.7 RFC-0002）")
@handle_api_exceptions
async def futu_quota(
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """查询 futu 历史 K 线额度"""
    return api_success(repo.get_quota_info())
