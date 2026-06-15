"""
数据可追溯 API (V2 §2.10)

追溯链路的 4 个核心键：
- 键 1: (code, kline_type, feature_id, sub_type, params_hash, hold_period) UNIQUE → event_evaluation
- 键 2: event_evaluation.event_ids_json → event_log
- 键 3: event_log.id → event_log 详情
- 键 4: (code, kline_type, time_key) UNIQUE → kline_cache

API 设计：
- GET /api/trace/event_evaluation/<id>    追溯评测结果
- GET /api/trace/event_log/<id>           追溯事件
- GET /api/trace/factor_value/<code>/<factor_id>/<time_key>  追溯因子值
- GET /api/trace/code/<code>/<time_key>   追溯某根 K 线
- GET /api/trace/portfolio/<id>/<code>    追溯组合内某只股票
"""
from __future__ import annotations

import json
import logging
from typing import Optional, List, Dict, Any

from flask import Blueprint, request

from .api_utils import (
    api_success, api_error, json_success, json_error,
    handle_api_exceptions, ApiErrorCode
)

logger = logging.getLogger(__name__)

trace_bp = Blueprint("trace_bp", __name__, url_prefix="/api/trace")


# 全局 data_cache 由 app.py 注入
_data_cache = None


def set_trace_cache(cache):
    """由 app.py 注入 data_cache"""
    global _data_cache
    _data_cache = cache


def _get_cache():
    if _data_cache is None:
        from core.data_cache import DataCache, _default_db_path
        return DataCache(_default_db_path())
    return _data_cache


# ============================================================
# 键 1: 评测结果 → 事件列表 → K 线（完整追溯链）
# ============================================================

@trace_bp.route("/event_evaluation/<int:evaluation_id>", methods=["GET"])
@handle_api_exceptions
def trace_event_evaluation(evaluation_id: int):
    """追溯评测结果：event_evaluation → event_log → kline_cache

    返回完整的 4 步追溯链
    """
    cache = _get_cache()
    ee = cache.get_event_evaluation_by_id(evaluation_id)
    if not ee:
        return json_error(ApiErrorCode.NOT_FOUND, f"评测结果 {evaluation_id} 不存在")

    # 解析 event_ids_json
    event_ids_raw = ee.get("event_ids_json", "[]")
    try:
        event_ids = json.loads(event_ids_raw) if event_ids_raw else []
    except Exception:
        event_ids = []

    if not isinstance(event_ids, list):
        event_ids = []

    # 拉取事件
    events = cache.get_event_log_by_ids(event_ids) if event_ids else []

    # 拉取关联 K 线
    klines = []
    for ev in events:
        k = cache.get_kline_by_triple(
            ev.get("code", ""), ev.get("kline_type", ""), ev.get("time_key", "")
        )
        if k:
            k["_event_id"] = ev.get("id")
            k["_event_sub_type"] = ev.get("sub_type")
            klines.append(k)

    return json_success({
        "evaluation": ee,
        "event_count": len(events),
        "events": events,
        "kline_count": len(klines),
        "klines": klines,
        "trace_path": [
            f"event_evaluation#{evaluation_id}",
            f"→ event_log[{len(events)} items]",
            f"→ kline_cache[{len(klines)} items]",
        ],
    })


# ============================================================
# 键 2: 单事件追溯
# ============================================================

@trace_bp.route("/event_log/<int:event_id>", methods=["GET"])
@handle_api_exceptions
def trace_event_log(event_id: int):
    """追溯单个事件：event_log → kline_cache + factor_value"""
    cache = _get_cache()

    conn = cache._get_conn()
    try:
        cursor = conn.execute("SELECT * FROM event_log WHERE id=?", (event_id,))
        row = cursor.fetchone()
        if not row:
            return json_error(ApiErrorCode.NOT_FOUND, f"事件 {event_id} 不存在")
        columns = [d[0] for d in cursor.description]
        ev = dict(zip(columns, row))
    finally:
        conn.close()

    code = ev.get("code", "")
    kline_type = ev.get("kline_type", "")
    time_key = ev.get("time_key", "")
    feature_id = ev.get("feature_id", "")

    # 关联 K 线
    kline = cache.get_kline_by_triple(code, kline_type, time_key)

    # 关联的 factor_values
    factor_values = {}
    try:
        fv = json.loads(ev.get("factor_values", "{}") or "{}")
        factor_values = fv
    except Exception:
        pass

    return json_success({
        "event": ev,
        "kline": kline,
        "factor_values": factor_values,
        "trace_path": [
            f"event_log#{event_id}",
            f"→ kline_cache({code}, {kline_type}, {time_key})",
        ],
    })


# ============================================================
# 键 3: 单个因子值追溯
# ============================================================

@trace_bp.route("/factor_value/<code>/<factor_id>/<time_key>", methods=["GET"])
@handle_api_exceptions
def trace_factor_value(code: str, factor_id: str, time_key: str):
    """追溯某个因子值：factor_value → kline_cache"""
    cache = _get_cache()
    kline_type = request.args.get("kline_type", "K_DAY")
    params_hash = request.args.get("params_hash", "")

    value = cache.get_factor_value_at(code, kline_type, factor_id, time_key, params_hash)
    kline = cache.get_kline_by_triple(code, kline_type, time_key)

    # 同一时间该股的所有因子（对比）
    conn = cache._get_conn()
    try:
        cursor = conn.execute("""
            SELECT factor_id, value FROM factor_value
            WHERE code=? AND kline_type=? AND time_key=? AND params_hash=?
            ORDER BY factor_id
        """, (code, kline_type, time_key, params_hash))
        same_time_factors = [
            {"factor_id": r[0], "value": r[1]} for r in cursor.fetchall()
        ]
    finally:
        conn.close()

    return json_success({
        "code": code,
        "factor_id": factor_id,
        "time_key": time_key,
        "kline_type": kline_type,
        "value": value,
        "kline": kline,
        "same_time_factor_count": len(same_time_factors),
        "same_time_factors": same_time_factors,
        "trace_path": [
            f"factor_value({code}, {factor_id}, {time_key})",
            f"→ kline_cache({code}, {kline_type}, {time_key})",
        ],
    })


# ============================================================
# 键 4: 单根 K 线追溯（向上看有哪些事件/因子/统计）
# ============================================================

@trace_bp.route("/kline/<code>/<time_key>", methods=["GET"])
@handle_api_exceptions
def trace_kline(code: str, time_key: str):
    """追溯某根 K 线：kline_cache 向上看 event_log / factor_value / stat_results"""
    cache = _get_cache()
    kline_type = request.args.get("kline_type", "K_DAY")

    kline = cache.get_kline_by_triple(code, kline_type, time_key)
    if not kline:
        return json_error(ApiErrorCode.NOT_FOUND, f"K线 {code}/{kline_type}/{time_key} 不存在")

    conn = cache._get_conn()
    try:
        # 该 K 线对应的事件
        cursor = conn.execute("""
            SELECT * FROM event_log
            WHERE code=? AND kline_type=? AND time_key=?
            ORDER BY created_at DESC
        """, (code, kline_type, time_key))
        cols = [d[0] for d in cursor.description]
        events = [dict(zip(cols, r)) for r in cursor.fetchall()]

        # 该 K 线的所有因子
        cursor = conn.execute("""
            SELECT factor_id, value FROM factor_value
            WHERE code=? AND kline_type=? AND time_key=?
            ORDER BY factor_id
        """, (code, kline_type, time_key))
        factors = [{"factor_id": r[0], "value": r[1]} for r in cursor.fetchall()]

        # 该 K 线的统计结果
        cursor = conn.execute("""
            SELECT stat_type, granularity, data_json FROM stat_results
            WHERE code=? AND time_key=?
            ORDER BY stat_type, granularity
        """, (code, time_key))
        stats = [
            {"stat_type": r[0], "granularity": r[1], "data": json.loads(r[2]) if r[2] else None}
            for r in cursor.fetchall()
        ]
    finally:
        conn.close()

    return json_success({
        "kline": kline,
        "event_count": len(events),
        "events": events,
        "factor_count": len(factors),
        "factors": factors,
        "stat_count": len(stats),
        "stats": stats,
        "trace_path": [
            f"kline_cache({code}, {kline_type}, {time_key})",
            f"↑ event_log[{len(events)}]",
            f"↑ factor_value[{len(factors)}]",
            f"↑ stat_results[{len(stats)}]",
        ],
    })


# ============================================================
# 通用追溯入口
# ============================================================

@trace_bp.route("/<table>/<int:row_id>", methods=["GET"])
@handle_api_exceptions
def trace_generic(table: str, row_id: int):
    """通用追溯入口：根据 table 名称分发"""
    if table == "event_evaluation":
        return trace_event_evaluation(row_id)
    elif table == "event_log":
        return trace_event_log(row_id)
    else:
        return json_error(
            ApiErrorCode.INVALID_PARAMS,
            f"不支持追溯的 table: {table}（支持 event_evaluation / event_log）"
        )


# ============================================================
# 缓存命中率监控
# ============================================================

@trace_bp.route("/cache/health", methods=["GET"])
@handle_api_exceptions
def cache_health():
    """返回缓存命中率健康检查（V2 §2.11.4）"""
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

def register_trace_blueprint(app, cache=None):
    """注册追溯蓝图（供 app.py 调用）"""
    if cache is not None:
        set_trace_cache(cache)
    app.register_blueprint(trace_bp)
    logger.info("Trace API registered at /api/trace")
