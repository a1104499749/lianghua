"""
分层异步预取相关路由：提交任务 / 进度 / 按代码列任务
"""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Query

from applications.market_data.prefetch import TieredPrefetchService
from infrastructure.market_data.futu_repository import FutuMarketDataRepository
from presentation.deps import get_market_data_repository, get_tiered_prefetch_service, to_json_safe

from ..api_utils import ApiErrorCode, api_error, api_success, handle_api_exceptions

router = APIRouter(prefix="/market-data", tags=["market_data_prefetch"])


@router.post("/kline/fetch-tiered", summary="分层异步预取 K 线（日线立即返回 + 分钟后台拉取）")
@handle_api_exceptions
async def fetch_tiered_kline(
    background_tasks: BackgroundTasks,
    payload: dict = Body(default_factory=dict),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
    svc: TieredPrefetchService = Depends(get_tiered_prefetch_service),
):
    """
    分层拉取 K 线：
    1. 立即同步拉取日线数据并返回；
    2. 后台按年度分段拉取目标分钟周期数据并写入缓存。
    """
    code = payload.get("code", "")
    target_kline_type = payload.get("target_kline_type", "K_1M")
    adjust = payload.get("adjust", "QFQ")

    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")

    if not svc.is_minute_period(target_kline_type):
        return api_error(ApiErrorCode.INVALID_PARAMS, "target_kline_type 必须是分钟周期")

    if not repo.is_futu_available():
        return api_error(
            ApiErrorCode.FUTU_API_ERROR,
            "富途 OpenD 未运行或无法连接，请先启动 OpenD",
        )

    task = svc.submit(code=code, target_kline_type=target_kline_type, adjust=adjust)
    df_daily = svc.run_sync_initial(task.task_id)

    background_tasks.add_task(svc.run_async_minute_segments, task.task_id)

    return api_success({
        "task_id": task.task_id,
        "code": code,
        "target_kline_type": target_kline_type,
        "daily": {
            "kline_type": "K_DAY",
            "rows": to_json_safe(df_daily.to_dict(orient="records")) if df_daily is not None else [],
            "count": len(df_daily) if df_daily is not None else 0,
        },
        "status": task.status.value,
    })


@router.get("/kline/fetch-progress/{task_id}", summary="查询分层预取任务进度")
@handle_api_exceptions
async def get_fetch_progress(
    task_id: str,
    svc: TieredPrefetchService = Depends(get_tiered_prefetch_service),
):
    """查询分层异步预取任务进度。"""
    task = svc.get_task(task_id)
    if task is None:
        return api_error(ApiErrorCode.NOT_FOUND, "任务不存在")
    return api_success(task.to_dict())


@router.get("/kline/fetch-tasks/{code}", summary="按股票代码列出分层预取任务")
@handle_api_exceptions
async def list_fetch_tasks_by_code(
    code: str,
    status: str = Query("", description="按状态过滤 pending/running/done/failed"),
    svc: TieredPrefetchService = Depends(get_tiered_prefetch_service),
):
    """按股票代码列出分层预取任务，用于前端页面刷新或切换股票时恢复进度。"""
    tasks = svc.list_tasks_by_code(code, status=status or None)
    return api_success({
        "code": code,
        "tasks": [t.to_dict() for t in tasks],
        "count": len(tasks),
    })
