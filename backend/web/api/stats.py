"""
统计分析 API（FastAPI 版）

- 量价统计（按量/按价）
- 分时统计（分钟/5分钟/半小时/日/月/年）
- 自定义时段统计
- 统计标注
- 数据概览
- P2 支撑压力位 / 放量回测
- P3 分钟线分层统计

统一响应格式: {code, data, message}
"""
import json
import logging
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Query, Body

from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

logger = logging.getLogger(__name__)

router = APIRouter(tags=["stats"])

# 全局引用（由 main.py lifespan 注入）
_cache = None


def set_stats_deps(cache):
    """由 main.py lifespan 注入 cache"""
    global _cache
    _cache = cache


def _get_cache():
    if _cache is None:
        from core.data_cache import DataCache
        from config import DB_PATH
        return DataCache(DB_PATH)
    return _cache


# ============================================================
# /api/stats/<code>
# ============================================================

@router.get("/stats/{code}", summary="获取股票量价统计")
@handle_api_exceptions
async def get_stock_stats(
    code: str,
    granularity: Optional[str] = Query(None, description="K线粒度 (K_DAY/K_1M/...)"),
    kline_type: Optional[str] = Query(None, description="K线粒度（兼容旧字段）"),
    start: Optional[str] = Query(None),
    end: Optional[str] = Query(None),
):
    """获取股票量价统计

    V2 §2.11.1 改造：
    1. 先查 stat_results 缓存
    2. 未命中再计算（默认入库）
    """
    from core.cache_monitor import get_cache_monitor
    ktype = granularity or kline_type or "K_DAY"
    time_key = f"{start or 'start'}_{end or 'end'}"
    cache = _get_cache()
    cache_mon = get_cache_monitor()

    try:
        # 第 1 步：先查 stat_results 缓存
        cached_df = cache.get_stat_results(code, "price_volume", ktype, start, end)
        if cached_df is not None and not cached_df.empty:
            for _, row in cached_df.iterrows():
                if row.get("time_key", "").endswith(time_key) or row.get("time_key", "") == time_key:
                    try:
                        cached_data = json.loads(row.get("data_json", "{}"))
                        cached_data["source"] = "cache"
                        cache_mon.record_hit("stat_results")
                        return api_success(cached_data)
                    except Exception:
                        break
        cache_mon.record_miss("stat_results")

        # 第 2 步：未命中再计算（默认 save_result=True 自动入库）
        result = cache.compute_price_volume_stats(code, ktype, start, end)
        result["source"] = "computed"
        return api_success(result)
    except Exception as e:
        logger.error(f"Stats error for {code}: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/stats/<code>/intraday
# ============================================================

@router.get("/stats/{code}/intraday", summary="获取分时统计")
@handle_api_exceptions
async def get_intraday_stats(
    code: str,
    granularity: str = Query("K_1M"),
    date: Optional[str] = Query(None),
):
    try:
        result = _get_cache().compute_intraday_stats(code, granularity, date)
        return api_success(result)
    except Exception as e:
        logger.error(f"Intraday stats error for {code}: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/stats/<code>/custom
# ============================================================

@router.post("/stats/{code}/custom", summary="自定义时段统计")
@handle_api_exceptions
async def get_custom_stats(code: str, payload: dict = Body(default_factory=dict)):
    kline_type = payload.get("kline_type", "K_DAY")
    start = payload.get("start")
    end = payload.get("end")
    stat_dimension = payload.get("dimension", "both")  # price, volume, both

    try:
        result = _get_cache().compute_price_volume_stats(code, kline_type, start, end)
        if stat_dimension == "price":
            result.pop("volume_stats", None)
        elif stat_dimension == "volume":
            result.pop("price_stats", None)
        return api_success(result)
    except Exception as e:
        logger.error(f"Custom stats error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/stats/<code>/granularity
# ============================================================

@router.get("/stats/{code}/granularity", summary="按粒度获取统计数据")
@handle_api_exceptions
async def get_granularity_stats(
    code: str,
    granularity: str = Query("K_DAY"),
    start: Optional[str] = Query(None),
    end: Optional[str] = Query(None),
):
    valid_granularities = ["K_1M", "K_5M", "K_30M", "K_60M", "K_DAY", "K_WEEK", "K_MON"]
    if granularity not in valid_granularities:
        return api_error(
            ApiErrorCode.INVALID_PARAMS,
            f"Invalid granularity. Valid: {valid_granularities}",
        )

    try:
        df = _get_cache().get_cached_kline(code, granularity, start, end)
        if df.empty:
            return api_success({"records": [], "count": 0})

        records = []
        for _, row in df.iterrows():
            records.append({
                "time_key": str(row.get("time_key", "")),
                "open": float(row.get("open", 0)),
                "high": float(row.get("high", 0)),
                "low": float(row.get("low", 0)),
                "close": float(row.get("close", 0)),
                "volume": int(row.get("volume", 0)),
                "turnover": float(row.get("turnover", 0)),
                "change_rate": float(row.get("change_rate", 0)),
                "turnover_rate": float(row.get("turnover_rate", 0)),
            })

        return api_success({
            "granularity": granularity,
            "records": records,
            "count": len(records),
        })
    except Exception as e:
        logger.error(f"Granularity stats error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/annotations/<code>
# ============================================================

@router.get("/annotations/{code}", summary="获取股票的统计标注")
@handle_api_exceptions
async def get_annotations(code: str, type: Optional[str] = Query(None)):
    try:
        df = _get_cache().get_annotations(code, type)
        records = df.to_dict("records") if not df.empty else []
        return api_success({"annotations": records})
    except Exception as e:
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


@router.post("/annotations/{code}", summary="添加统计标注")
@handle_api_exceptions
async def add_annotation(code: str, payload: dict = Body(default_factory=dict)):
    try:
        ann_id = _get_cache().save_annotation(
            code=code,
            annotation_type=payload.get("type", "marker"),
            time_key=payload.get("date", payload.get("time_key", "")),
            label=payload.get("label", ""),
            description=payload.get("note", payload.get("description", "")),
            color=payload.get("color", "#f59e0b"),
            data_json=json.dumps(payload.get("data", {})),
        )
        return api_success({"id": ann_id})
    except Exception as e:
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


@router.delete("/annotations/{code}/{ann_id}", summary="删除标注")
@handle_api_exceptions
async def delete_annotation(code: str, ann_id: int):
    try:
        _get_cache().delete_annotation(ann_id)
        return api_success(None)
    except Exception as e:
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/data_summary
# ============================================================

@router.get("/data_summary", summary="获取数据概览")
@handle_api_exceptions
async def get_data_summary():
    try:
        summary = _get_cache().get_data_summary()
        return api_success(summary)
    except Exception as e:
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/fetch_log
# ============================================================

@router.get("/fetch_log", summary="获取数据获取记录")
@handle_api_exceptions
async def get_fetch_log(
    code: Optional[str] = Query(None),
    limit: int = Query(50, description="返回记录数限制"),
):
    try:
        df = _get_cache().get_fetch_log(code, limit)
        records = df.to_dict("records") if not df.empty else []
        return api_success(records)
    except Exception as e:
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# P2: 支撑压力位 API
# ============================================================

@router.get("/stats/{code}/support_resistance", summary="获取支撑压力位统计")
@handle_api_exceptions
async def get_support_resistance(
    code: str,
    granularity: Optional[str] = Query(None),
    kline_type: Optional[str] = Query(None),
    start: Optional[str] = Query(None),
    end: Optional[str] = Query(None),
    lookback: int = Query(60),
):
    ktype = granularity or kline_type or "K_DAY"
    try:
        result = _get_cache().compute_support_resistance_levels(code, ktype, start, end, lookback)
        return api_success(result)
    except Exception as e:
        logger.error(f"Support resistance error for {code}: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# P2: 放量回测 API
# ============================================================

@router.get("/stats/{code}/volume_spike_backtest", summary="放量回测统计")
@handle_api_exceptions
async def get_volume_spike_backtest(
    code: str,
    granularity: Optional[str] = Query(None),
    kline_type: Optional[str] = Query(None),
    start: Optional[str] = Query(None),
    end: Optional[str] = Query(None),
):
    ktype = granularity or kline_type or "K_DAY"
    try:
        result = _get_cache().compute_volume_spike_backtest(code, ktype, start, end)
        return api_success(result)
    except Exception as e:
        logger.error(f"Volume spike backtest error for {code}: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# P3: 分钟线分层统计 API
# ============================================================

@router.get("/stats/{code}/intraday_layered", summary="分钟线分层统计")
@handle_api_exceptions
async def get_intraday_layered_stats(
    code: str,
    granularity: str = Query("K_1M"),
    start: Optional[str] = Query(None),
    end: Optional[str] = Query(None),
):
    try:
        result = _get_cache().compute_intraday_layered_stats(code, granularity, start, end)
        return api_success(result)
    except Exception as e:
        logger.error(f"Intraday layered stats error for {code}: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# 统计结果持久化管理
# ============================================================

@router.delete("/stats/{code}/clear", summary="清理指定股票的所有统计结果")
@handle_api_exceptions
async def clear_stats(code: str):
    try:
        deleted_count = _get_cache().clear_stat_results(code)
        return api_success({
            "deleted_count": deleted_count,
            "message": f"成功清理 {deleted_count} 条统计结果",
        })
    except Exception as e:
        logger.error(f"Clear stats error for {code}: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


@router.post("/stats/{code}/recalculate", summary="重新计算并保存指定股票的所有统计结果")
@handle_api_exceptions
async def recalculate_stats(code: str, payload: dict = Body(default_factory=dict)):
    kline_type = payload.get("kline_type", payload.get("granularity", "K_DAY"))
    start = payload.get("start")
    end = payload.get("end")
    cache = _get_cache()

    try:
        # 1. 先清理旧数据
        deleted_count = cache.clear_stat_results(code)
        logger.info(f"Cleared {deleted_count} old stats for {code}")

        # 2. 重新计算并保存所有统计
        results = {}

        # P0+P1: 量价统计
        pv_result = cache.compute_price_volume_stats(code, kline_type, start, end, save_result=True)
        results["price_volume"] = "success" if "error" not in pv_result else "failed"

        # P2: 放量回测
        vs_result = cache.compute_volume_spike_backtest(code, kline_type, start, end, save_result=True)
        results["volume_spike_backtest"] = "success" if "error" not in vs_result else "failed"

        # P2: 支撑压力位
        sr_result = cache.compute_support_resistance_levels(code, kline_type, start, end, save_result=True)
        results["support_resistance"] = "success" if "error" not in sr_result else "failed"

        # P3: 分钟线分层统计（仅对分钟线粒度有效）
        if kline_type in ["K_1M", "K_5M", "K_30M", "K_60M"]:
            il_result = cache.compute_intraday_layered_stats(code, kline_type, start, end, save_result=True)
            results["intraday_layered"] = "success" if "error" not in il_result else "failed"
        else:
            results["intraday_layered"] = "skipped (not intraday granularity)"

        return api_success({
            "kline_type": kline_type,
            "cleared_count": deleted_count,
            "results": results,
            "message": "统计结果重新计算完成",
        })
    except Exception as e:
        logger.error(f"Recalculate stats error for {code}: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))
