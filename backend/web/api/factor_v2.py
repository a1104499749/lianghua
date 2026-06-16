"""
V2 因子系统 API（FastAPI 版）

- /api/kline/batch                  L1 批量 K 线
- /api/factors/batch                L2 批量因子
- /api/realtime_factor/<code>       盘中实时因子
- /api/portfolio (GET/POST/PUT/DELETE)  组合管理
- /api/portfolio/<id>/events        组合事件
- /api/factor_value/batch           批量因子值
- /api/aggregation/run              触发分钟线聚合
- /api/scheduler/tasks              列出调度任务
- /api/cache/health                 缓存命中率

统一响应格式: {code, data, message}
"""
import logging
import threading
from datetime import datetime
from typing import Optional, Dict, Any
from fastapi import APIRouter, Body, Query

from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

logger = logging.getLogger(__name__)

router = APIRouter(tags=["factor_v2"])

# 全局 data_cache 由 main.py lifespan 注入
_data_cache = None
_factor_service = None


def set_factor_v2_cache(cache):
    """由 main.py lifespan 注入 data_cache"""
    global _data_cache, _factor_service
    _data_cache = cache
    try:
        from core.services import FactorService
        _factor_service = FactorService(cache) if cache else None
    except Exception as e:
        logger.warning(f"set_factor_v2_cache service init error: {e}")


def _get_cache():
    if _data_cache is None:
        from core.data_cache import DataCache, _default_db_path
        return DataCache(_default_db_path())
    return _data_cache


# ============================================================
# /api/kline/batch  (L1 批量 K 线)
# ============================================================

@router.get("/kline/batch", summary="L1 批量 K 线查询")
@handle_api_exceptions
async def api_kline_batch(
    codes: str = Query(..., description="逗号分隔的股票代码"),
    type: str = Query("K_DAY", description="K线类型"),
    start: Optional[str] = Query(None),
    end: Optional[str] = Query(None),
):
    code_list = [c.strip() for c in codes.split(",") if c.strip()]
    if not code_list:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少 codes 参数")

    cache = _get_cache()
    result = cache.get_cached_kline_batch(code_list, type, start, end)

    serializable = {}
    for code, df in result.items():
        if df is None or df.empty:
            serializable[code] = []
        else:
            serializable[code] = df.to_dict(orient="records")

    return api_success({
        "codes": code_list,
        "kline_type": type,
        "count": len([c for c, d in result.items() if d is not None and not d.empty]),
        "data": serializable,
    })


# ============================================================
# /api/factors/batch  (L2 + L3 批量因子)
# ============================================================

@router.post("/factors/batch", summary="L2 批量因子计算 + L3 批量写库")
@handle_api_exceptions
async def api_factors_batch(payload: dict = Body(default_factory=dict)):
    codes = payload.get("codes", [])
    kline_type = payload.get("kline_type", "K_DAY")
    factor_ids = payload.get("factor_ids")
    do_save = payload.get("save", False)

    if not codes:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少 codes 参数")
    if not isinstance(codes, list):
        return api_error(ApiErrorCode.PARAM_TYPE_ERROR, "codes 应为数组")

    cache = _get_cache()

    # L1: 批量拉 K 线
    t0 = datetime.now()
    kline_map = cache.get_cached_kline_batch(codes, kline_type)
    t_l1 = (datetime.now() - t0).total_seconds()

    # L2: 批量算因子
    from factors.factor_lib import FactorScheduler
    scheduler = FactorScheduler()
    results: Dict[str, Dict[str, Any]] = {}
    t0 = datetime.now()
    for code, df in kline_map.items():
        if df is None or df.empty:
            results[code] = {}
            continue
        try:
            factor_df = scheduler.compute(df, factor_ids or list(scheduler.registry.keys()))
            results[code] = {
                fid: factor_df[fid].to_dict() if fid in factor_df.columns else {}
                for fid in (factor_ids or [])
            }
        except Exception as e:
            logger.warning(f"compute batch {code} error: {e}")
            results[code] = {}
    t_l2 = (datetime.now() - t0).total_seconds()

    # L3: 批量写库（可选）
    saved = 0
    t_l3 = 0
    if do_save and results:
        t0 = datetime.now()
        save_results = {}
        for code, factors in results.items():
            save_results[code] = {}
            for fid, series_dict in factors.items():
                save_results[code][fid] = __import__("pandas").Series(series_dict)
        saved = cache.save_factor_result_batch(save_results)
        t_l3 = (datetime.now() - t0).total_seconds()

    return api_success({
        "code_count": len(codes),
        "success_count": sum(1 for r in results.values() if r),
        "results": results,
        "saved": saved,
        "timing": {
            "L1_load_kline_seconds": round(t_l1, 3),
            "L2_compute_factors_seconds": round(t_l2, 3),
            "L3_save_seconds": round(t_l3, 3),
        },
    })


# ============================================================
# /api/realtime_factor/<code>  盘中实时因子
# ============================================================

@router.get("/realtime_factor/{code}", summary="盘中实时因子（最近 N 条）")
@handle_api_exceptions
async def api_realtime_factor(
    code: str,
    feature_id: Optional[str] = Query(None),
    kline_type: str = Query("K_5M"),
    limit: int = Query(50),
):
    items = _get_cache().get_realtime_factor(code, kline_type, feature_id or "", "")[:limit]
    return api_success({
        "code": code,
        "feature_id": feature_id,
        "kline_type": kline_type,
        "count": len(items),
        "items": items,
    })


@router.post("/realtime_factor/cleanup", summary="手动清理过期的盘中因子")
@handle_api_exceptions
async def api_realtime_factor_cleanup():
    n = _get_cache().cleanup_expired_realtime_factors()
    return api_success({"deleted": n})


# ============================================================
# /api/portfolio  组合管理
# ============================================================

@router.get("/portfolio", summary="列出所有组合")
@handle_api_exceptions
async def api_portfolio_list():
    cache = _get_cache()
    items = cache.list_portfolios()
    return api_success({
        "count": len(items),
        "items": items,
    })


@router.post("/portfolio", summary="创建组合")
@handle_api_exceptions
async def api_portfolio_create(payload: dict = Body(default_factory=dict)):
    name = payload.get("name", "").strip()
    codes = payload.get("codes", [])
    kline_type = payload.get("kline_type", "K_DAY")
    signal_config = payload.get("signal_config", {})

    if not name:
        return api_error(ApiErrorCode.MISSING_REQUIRED_FIELD, "缺少 name 字段")
    if not codes or not isinstance(codes, list):
        return api_error(ApiErrorCode.MISSING_REQUIRED_FIELD, "缺少 codes 字段（数组）")

    cache = _get_cache()
    portfolio_id = cache.save_portfolio(name, codes, kline_type, signal_config)
    return api_success({
        "portfolio_id": portfolio_id,
        "name": name,
        "codes": codes,
    })


@router.get("/portfolio/{portfolio_id}", summary="获取组合详情")
@handle_api_exceptions
async def api_portfolio_get(portfolio_id: int):
    cache = _get_cache()
    portfolio = cache.get_portfolio(portfolio_id)
    if not portfolio:
        return api_error(ApiErrorCode.NOT_FOUND, f"组合 {portfolio_id} 不存在")
    return api_success(portfolio)


@router.put("/portfolio/{portfolio_id}", summary="更新组合")
@handle_api_exceptions
async def api_portfolio_update(portfolio_id: int, payload: dict = Body(default_factory=dict)):
    name = payload.get("name", "").strip()
    codes = payload.get("codes", [])
    kline_type = payload.get("kline_type", "K_DAY")
    signal_config = payload.get("signal_config", {})

    if not name:
        return api_error(ApiErrorCode.MISSING_REQUIRED_FIELD, "缺少 name 字段")

    cache = _get_cache()
    existing = cache.get_portfolio(portfolio_id)
    if not existing:
        return api_error(ApiErrorCode.NOT_FOUND, f"组合 {portfolio_id} 不存在")

    if not codes:
        codes = existing.get("codes_list", [])
    cache.save_portfolio(name, codes, kline_type, signal_config)
    return api_success({"portfolio_id": portfolio_id, "name": name, "codes": codes})


@router.delete("/portfolio/{portfolio_id}", summary="删除组合")
@handle_api_exceptions
async def api_portfolio_delete(portfolio_id: int):
    cache = _get_cache()
    ok = cache.delete_portfolio(portfolio_id)
    if not ok:
        return api_error(ApiErrorCode.OPERATION_FAILED, "删除失败")
    return api_success({"deleted": portfolio_id})


@router.get("/portfolio/{portfolio_id}/events", summary="组合事件列表")
@handle_api_exceptions
async def api_portfolio_events(portfolio_id: int, limit: int = Query(200)):
    events = _get_cache().get_portfolio_events(portfolio_id, limit)
    return api_success({
        "portfolio_id": portfolio_id,
        "count": len(events),
        "items": events,
    })


@router.post("/portfolio/{portfolio_id}/compute_factors", summary="触发组合因子计算")
@handle_api_exceptions
async def api_portfolio_compute_factors(
    portfolio_id: int,
    kline_type: Optional[str] = Query(None),
):
    cache = _get_cache()
    n = cache.save_factor_for_portfolio(portfolio_id, kline_type)
    return api_success({"portfolio_id": portfolio_id, "saved_records": n})


# ============================================================
# /api/factor_value/batch  批量因子值
# ============================================================

@router.post("/factor_value/batch", summary="批量因子值")
@handle_api_exceptions
async def api_factor_value_batch(payload: dict = Body(default_factory=dict)):
    code = payload.get("code", "").strip()
    kline_type = payload.get("kline_type", "K_DAY")
    factor_ids = payload.get("factor_ids", [])
    start = payload.get("start")
    end = payload.get("end")

    if not code:
        return api_error(ApiErrorCode.MISSING_REQUIRED_FIELD, "缺少 code 字段")
    if not factor_ids:
        return api_error(ApiErrorCode.MISSING_REQUIRED_FIELD, "缺少 factor_ids 字段")

    cache = _get_cache()
    data = {}
    for fid in factor_ids:
        try:
            series = cache.get_factor_value_series(code, kline_type, fid, "", start, end)
            data[fid] = series
        except Exception as e:
            data[fid] = {"error": str(e)}

    return api_success({
        "code": code,
        "kline_type": kline_type,
        "factor_ids": factor_ids,
        "data": data,
    })


# ============================================================
# /api/aggregation/*  分钟线聚合
# ============================================================

_aggregation_lock = threading.Lock()
_last_aggregation_result = None


@router.post("/aggregation/run", summary="触发分钟线降维聚合（异步）")
@handle_api_exceptions
async def api_aggregation_run():
    global _last_aggregation_result

    if not _aggregation_lock.acquire(blocking=False):
        return api_error(ApiErrorCode.TASK_ALREADY_RUNNING, "聚合任务正在运行中")

    def _run():
        global _last_aggregation_result
        try:
            from core.minute_aggregator import run_minute_kline_aggregation
            result = run_minute_kline_aggregation(_get_cache())
            _last_aggregation_result = {
                "result": result,
                "finished_at": datetime.now().isoformat(),
            }
            logger.info(f"Minute aggregation completed: {result}")
        except Exception as e:
            _last_aggregation_result = {
                "error": str(e),
                "finished_at": datetime.now().isoformat(),
            }
            logger.error(f"Minute aggregation failed: {e}")
        finally:
            _aggregation_lock.release()

    threading.Thread(target=_run, daemon=True).start()
    return api_success({"status": "started", "message": "聚合任务已启动"})


@router.get("/aggregation/last", summary="查看最近一次聚合结果")
@handle_api_exceptions
async def api_aggregation_last():
    return api_success(_last_aggregation_result or {"message": "尚未执行聚合"})


@router.get("/aggregation/stats", summary="查看各档分钟线统计")
@handle_api_exceptions
async def api_aggregation_stats():
    cache = _get_cache()
    try:
        from core.minute_aggregator import MinuteKlineAggregator
        agg = MinuteKlineAggregator(cache)
        return api_success(agg.get_aggregation_stats())
    except Exception as e:
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/factor_v2/scheduler/tasks  列出调度任务（V2 命名空间，避免与 scheduler.py 冲突）
# ============================================================

@router.get("/scheduler/tasks", summary="列出所有调度任务 (V2 命名空间)")
@handle_api_exceptions
async def api_scheduler_tasks():
    try:
        from core.scheduler import scheduler
        return api_success({"tasks": scheduler.list_tasks()})
    except Exception as e:
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/cache/health  缓存命中率监控
# ============================================================

@router.get("/cache/health", summary="缓存命中率健康检查")
@handle_api_exceptions
async def api_cache_health():
    from core.cache_monitor import get_cache_monitor, get_indicator_cache_monitor
    cm = get_cache_monitor()
    im = get_indicator_cache_monitor()
    return api_success({
        "table_health": cm.health_check(),
        "indicator_health": im.get_report(),
    })
