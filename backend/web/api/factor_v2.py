"""
V2 因子系统 API (V2 §4.2)

新增接口：
- /api/kline/batch                  L1 批量 K 线
- /api/factors/batch                L2 批量因子
- /api/realtime_factor/<code>       盘中实时因子
- /api/portfolio (GET/POST/PUT/DELETE)  组合管理
- /api/portfolio/<id>/events        组合事件
- /api/factor_value/batch           批量因子值
- /api/aggregation/run              触发分钟线聚合
- /api/scheduler/tasks              列出调度任务
"""
from __future__ import annotations

import json
import logging
import threading
from datetime import datetime
from typing import Optional, List, Dict, Any

from flask import Blueprint, request

from .api_utils import (
    api_success, api_error, json_success, json_error,
    handle_api_exceptions, ApiErrorCode
)

logger = logging.getLogger(__name__)

factor_v2_bp = Blueprint("factor_v2_bp", __name__, url_prefix="/api")


# 全局 data_cache 由 app.py 注入
_data_cache = None
_factor_service = None


def set_factor_v2_cache(cache):
    """由 app.py 注入 data_cache"""
    global _data_cache, _factor_service
    _data_cache = cache
    try:
        from core.services import FactorService, EventService, KlineService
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

@factor_v2_bp.route("/kline/batch", methods=["GET"])
@handle_api_exceptions
def api_kline_batch():
    """GET /api/kline/batch?codes=SH600519,SH600518&type=day&start=...&end=...

    对应 V2 L1 基础设施层
    """
    codes_str = request.args.get("codes", "").strip()
    if not codes_str:
        return json_error(ApiErrorCode.INVALID_PARAMS, "缺少 codes 参数")
    codes = [c.strip() for c in codes_str.split(",") if c.strip()]
    kline_type = request.args.get("type", "K_DAY")
    start = request.args.get("start")
    end = request.args.get("end")

    cache = _get_cache()
    result = cache.get_cached_kline_batch(codes, kline_type, start, end)

    # 转换为可序列化格式
    serializable = {}
    for code, df in result.items():
        if df is None or df.empty:
            serializable[code] = []
        else:
            serializable[code] = df.to_dict(orient="records")

    return json_success({
        "codes": codes,
        "kline_type": kline_type,
        "count": len([c for c, d in result.items() if d is not None and not d.empty]),
        "data": serializable,
    })


# ============================================================
# /api/factors/batch  (L2 + L3 批量因子)
# ============================================================

@factor_v2_bp.route("/factors/batch", methods=["POST"])
@handle_api_exceptions
def api_factors_batch():
    """POST /api/factors/batch

    Body: {"codes": [...], "kline_type": "K_DAY", "factor_ids": ["MA5", "RSI_14"], "save": true}
    对应 V2 L2 批量计算 + L3 批量写库
    """
    body = request.get_json(silent=True) or {}
    codes = body.get("codes", [])
    kline_type = body.get("kline_type", "K_DAY")
    factor_ids = body.get("factor_ids")
    do_save = body.get("save", False)

    if not codes:
        return json_error(ApiErrorCode.INVALID_PARAMS, "缺少 codes 参数")
    if not isinstance(codes, list):
        return json_error(ApiErrorCode.PARAM_TYPE_ERROR, "codes 应为数组")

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

    return json_success({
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

@factor_v2_bp.route("/realtime_factor/<code>", methods=["GET"])
@handle_api_exceptions
def api_realtime_factor(code: str):
    """GET /api/realtime_factor/<code>?feature_id=abnormal_jump&kline_type=K_5M

    Returns: 最新的盘中因子值（30s 内）
    """
    feature_id = request.args.get("feature_id")
    kline_type = request.args.get("kline_type", "K_5M")
    limit = int(request.args.get("limit", "50"))

    cache = _get_cache()
    items = cache.get_realtime_factor(code, kline_type, feature_id or "", "")[:limit]

    return json_success({
        "code": code,
        "feature_id": feature_id,
        "kline_type": kline_type,
        "count": len(items),
        "items": items,
    })


@factor_v2_bp.route("/realtime_factor/cleanup", methods=["POST"])
@handle_api_exceptions
def api_realtime_factor_cleanup():
    """POST /api/realtime_factor/cleanup  手动清理过期的盘中因子"""
    cache = _get_cache()
    n = cache.cleanup_expired_realtime_factors()
    return json_success({"deleted": n})


# ============================================================
# /api/portfolio  组合管理
# ============================================================

@factor_v2_bp.route("/portfolio", methods=["GET"])
@handle_api_exceptions
def api_portfolio_list():
    """GET /api/portfolio  列出所有组合"""
    cache = _get_cache()
    items = cache.list_portfolios()
    return json_success({
        "count": len(items),
        "items": items,
    })


@factor_v2_bp.route("/portfolio", methods=["POST"])
@handle_api_exceptions
def api_portfolio_create():
    """POST /api/portfolio

    Body: {"name": "...", "codes": [...], "kline_type": "K_DAY", "signal_config": {...}}
    """
    body = request.get_json(silent=True) or {}
    name = body.get("name", "").strip()
    codes = body.get("codes", [])
    kline_type = body.get("kline_type", "K_DAY")
    signal_config = body.get("signal_config", {})

    if not name:
        return json_error(ApiErrorCode.MISSING_REQUIRED_FIELD, "缺少 name 字段")
    if not codes or not isinstance(codes, list):
        return json_error(ApiErrorCode.MISSING_REQUIRED_FIELD, "缺少 codes 字段（数组）")

    cache = _get_cache()
    portfolio_id = cache.save_portfolio(name, codes, kline_type, signal_config)
    return json_success({
        "portfolio_id": portfolio_id,
        "name": name,
        "codes": codes,
    })


@factor_v2_bp.route("/portfolio/<int:portfolio_id>", methods=["GET"])
@handle_api_exceptions
def api_portfolio_get(portfolio_id: int):
    """GET /api/portfolio/<id>  获取组合详情"""
    cache = _get_cache()
    portfolio = cache.get_portfolio(portfolio_id)
    if not portfolio:
        return json_error(ApiErrorCode.NOT_FOUND, f"组合 {portfolio_id} 不存在")
    return json_success(portfolio)


@factor_v2_bp.route("/portfolio/<int:portfolio_id>", methods=["PUT"])
@handle_api_exceptions
def api_portfolio_update(portfolio_id: int):
    """PUT /api/portfolio/<id>

    Body: {"name": "...", "codes": [...], ...}
    """
    body = request.get_json(silent=True) or {}
    name = body.get("name", "").strip()
    codes = body.get("codes", [])
    kline_type = body.get("kline_type", "K_DAY")
    signal_config = body.get("signal_config", {})

    if not name:
        return json_error(ApiErrorCode.MISSING_REQUIRED_FIELD, "缺少 name 字段")

    cache = _get_cache()
    existing = cache.get_portfolio(portfolio_id)
    if not existing:
        return json_error(ApiErrorCode.NOT_FOUND, f"组合 {portfolio_id} 不存在")

    if not codes:
        codes = existing.get("codes_list", [])
    cache.save_portfolio(name, codes, kline_type, signal_config)
    return json_success({"portfolio_id": portfolio_id, "name": name, "codes": codes})


@factor_v2_bp.route("/portfolio/<int:portfolio_id>", methods=["DELETE"])
@handle_api_exceptions
def api_portfolio_delete(portfolio_id: int):
    """DELETE /api/portfolio/<id>"""
    cache = _get_cache()
    ok = cache.delete_portfolio(portfolio_id)
    if not ok:
        return json_error(ApiErrorCode.OPERATION_FAILED, "删除失败")
    return json_success({"deleted": portfolio_id})


@factor_v2_bp.route("/portfolio/<int:portfolio_id>/events", methods=["GET"])
@handle_api_exceptions
def api_portfolio_events(portfolio_id: int):
    """GET /api/portfolio/<id>/events?limit=200  组合事件列表"""
    limit = int(request.args.get("limit", "200"))
    cache = _get_cache()
    events = cache.get_portfolio_events(portfolio_id, limit)
    return json_success({
        "portfolio_id": portfolio_id,
        "count": len(events),
        "items": events,
    })


@factor_v2_bp.route("/portfolio/<int:portfolio_id>/compute_factors", methods=["POST"])
@handle_api_exceptions
def api_portfolio_compute_factors(portfolio_id: int):
    """POST /api/portfolio/<id>/compute_factors  触发组合因子计算（走 P4 路径）"""
    cache = _get_cache()
    kline_type = request.args.get("kline_type")
    n = cache.save_factor_for_portfolio(portfolio_id, kline_type)
    return json_success({"portfolio_id": portfolio_id, "saved_records": n})


# ============================================================
# /api/factor_value/batch  批量因子值
# ============================================================

@factor_v2_bp.route("/factor_value/batch", methods=["POST"])
@handle_api_exceptions
def api_factor_value_batch():
    """POST /api/factor_value/batch

    Body: {"code": "SH600519", "kline_type": "K_DAY", "factor_ids": ["MA5", "RSI_14"], "start": "...", "end": "..."}
    """
    body = request.get_json(silent=True) or {}
    code = body.get("code", "").strip()
    kline_type = body.get("kline_type", "K_DAY")
    factor_ids = body.get("factor_ids", [])
    start = body.get("start")
    end = body.get("end")

    if not code:
        return json_error(ApiErrorCode.MISSING_REQUIRED_FIELD, "缺少 code 字段")
    if not factor_ids:
        return json_error(ApiErrorCode.MISSING_REQUIRED_FIELD, "缺少 factor_ids 字段")

    cache = _get_cache()
    data = {}
    for fid in factor_ids:
        try:
            series = cache.get_factor_value_series(code, kline_type, fid, "", start, end)
            data[fid] = series
        except Exception as e:
            data[fid] = {"error": str(e)}

    return json_success({
        "code": code,
        "kline_type": kline_type,
        "factor_ids": factor_ids,
        "data": data,
    })


# ============================================================
# /api/aggregation/run  触发分钟线聚合
# ============================================================

_aggregation_lock = threading.Lock()
_last_aggregation_result = None


@factor_v2_bp.route("/aggregation/run", methods=["POST"])
@handle_api_exceptions
def api_aggregation_run():
    """POST /api/aggregation/run  触发分钟线降维聚合（异步）"""
    global _last_aggregation_result

    if not _aggregation_lock.acquire(blocking=False):
        return json_error(ApiErrorCode.TASK_ALREADY_RUNNING, "聚合任务正在运行中")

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
    return json_success({"status": "started", "message": "聚合任务已启动"})


@factor_v2_bp.route("/aggregation/last", methods=["GET"])
@handle_api_exceptions
def api_aggregation_last():
    """GET /api/aggregation/last  查看最近一次聚合结果"""
    return json_success(_last_aggregation_result or {"message": "尚未执行聚合"})


@factor_v2_bp.route("/aggregation/stats", methods=["GET"])
@handle_api_exceptions
def api_aggregation_stats():
    """GET /api/aggregation/stats  查看各档分钟线统计"""
    cache = _get_cache()
    try:
        from core.minute_aggregator import MinuteKlineAggregator
        agg = MinuteKlineAggregator(cache)
        return json_success(agg.get_aggregation_stats())
    except Exception as e:
        return json_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/scheduler 调度任务管理
# ============================================================

@factor_v2_bp.route("/scheduler/tasks", methods=["GET"])
@handle_api_exceptions
def api_scheduler_tasks():
    """GET /api/scheduler/tasks  列出所有调度任务"""
    try:
        from core.scheduler import scheduler
        return json_success({"tasks": scheduler.list_tasks()})
    except Exception as e:
        return json_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# 缓存命中率监控 API
# ============================================================

@factor_v2_bp.route("/cache/health", methods=["GET"])
@handle_api_exceptions
def api_cache_health():
    """GET /api/cache/health  缓存命中率健康检查（V2 §2.11.4）"""
    from core.cache_monitor import get_cache_monitor, get_indicator_cache_monitor
    cm = get_cache_monitor()
    im = get_indicator_cache_monitor()
    return json_success({
        "table_health": cm.health_check(),
        "indicator_health": im.get_report(),
    })


# ============================================================
# 注册辅助
# ============================================================

def register_factor_v2_blueprint(app, cache=None):
    """注册 V2 因子系统蓝图（供 app.py 调用）"""
    if cache is not None:
        set_factor_v2_cache(cache)
    app.register_blueprint(factor_v2_bp)
    logger.info("Factor V2 API registered at /api")
