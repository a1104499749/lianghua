"""
事件 API（FastAPI 版）

- GET  /api/events                       列出某股票的所有事件
- GET  /api/events/evaluation            查询评测结果
- GET  /api/events/subscriptions         当前订阅列表
- POST /api/events/subscribe             新增订阅
- DELETE /api/events/subscribe/{sub_id}  取消订阅
- POST /api/events/apply_preset          一键应用预设
- GET  /api/events/presets               预设因子组合
- POST /api/events/precompute            触发预计算
- GET  /api/events/task/{task_id}        查询任务状态
- GET  /api/events/features              事件元信息
- GET  /api/events/latest                实时检测最新事件
- GET  /api/factors/values               因子值查询
- GET  /api/factors/list                 因子元信息列表

统一响应格式: {code, data, message}
"""
import json
import logging
import sqlite3
import threading
import time
import uuid
from typing import Optional
from fastapi import APIRouter, Query, Body

from .api_utils import api_success, api_error, ApiErrorCode

logger = logging.getLogger(__name__)

router = APIRouter(tags=["events"])

# 依赖注入
_cache = None
_ws_broadcast = None


def set_events_deps(cache, ws_broadcast=None):
    global _cache, _ws_broadcast
    _cache = cache
    _ws_broadcast = ws_broadcast


def _get_db():
    if _cache is None:
        from config import DB_PATH
        return sqlite3.connect(DB_PATH)
    return _cache._get_conn()


# ============================================================
# 预设因子组合（A 股经典组合）
# ============================================================
PRESETS = [
    {
        "id": "classic_ma",
        "name": "均线金叉经典组合",
        "category": "趋势",
        "description": "5×10/10×20 均线金叉 + 多头排列，A 股趋势策略最常用",
        "items": [
            {"feature_id": "ma_cross", "sub_type": "golden_cross", "params": {"fast": 5, "slow": 10}, "direction": "long"},
            {"feature_id": "ma_cross", "sub_type": "death_cross", "params": {"fast": 5, "slow": 10}, "direction": "short"},
            {"feature_id": "ma_align", "sub_type": "bullish_align", "params": {"periods": "5,10,20"}, "direction": "long"},
        ],
    },
    {
        "id": "volume_breakout",
        "name": "放量突破组合",
        "category": "量能",
        "description": "2x/3x 放量 + 均线金叉共振，捕捉量价齐升的强势股",
        "items": [
            {"feature_id": "volume_spike", "sub_type": "moderate_2x", "params": {"multiplier": 2.0}, "direction": "both"},
            {"feature_id": "volume_spike", "sub_type": "spike_3x", "params": {"multiplier": 3.0}, "direction": "both"},
            {"feature_id": "ma_cross", "sub_type": "golden_cross", "params": {"fast": 5, "slow": 20}, "direction": "long"},
        ],
    },
    {
        "id": "rsi_reversal",
        "name": "RSI 反转组合",
        "category": "反转",
        "description": "RSI 超卖反弹 + 超买回调，超跌反弹型策略",
        "items": [
            {"feature_id": "rsi_extreme", "sub_type": "oversold", "params": {"threshold": 30}, "direction": "long"},
            {"feature_id": "rsi_extreme", "sub_type": "overbought", "params": {"threshold": 70}, "direction": "short"},
            {"feature_id": "kdj_cross", "sub_type": "golden_cross", "params": {}, "direction": "long"},
        ],
    },
    {
        "id": "macd_trend",
        "name": "MACD 中线趋势",
        "category": "趋势",
        "description": "MACD 金叉/死叉，中长线趋势跟随",
        "items": [
            {"feature_id": "macd_cross", "sub_type": "golden_cross", "params": {}, "direction": "long"},
            {"feature_id": "macd_cross", "sub_type": "death_cross", "params": {}, "direction": "short"},
        ],
    },
    {
        "id": "consecutive_momentum",
        "name": "连阳/连阴动量",
        "category": "动量",
        "description": "3 连阳/3 连阴 + 跳空缺口，捕捉短期动量",
        "items": [
            {"feature_id": "consecutive", "sub_type": "n_bull_3", "params": {"n": 3}, "direction": "long"},
            {"feature_id": "consecutive", "sub_type": "n_bear_3", "params": {"n": 3}, "direction": "short"},
            {"feature_id": "gap", "sub_type": "up_gap", "params": {}, "direction": "long"},
            {"feature_id": "gap", "sub_type": "down_gap", "params": {}, "direction": "short"},
        ],
    },
    {
        "id": "boll_breakout",
        "name": "布林突破组合",
        "category": "波动率",
        "description": "布林上下轨突破 + 极端放量，高波动突破策略",
        "items": [
            {"feature_id": "boll_break", "sub_type": "upper_break", "params": {}, "direction": "long"},
            {"feature_id": "boll_break", "sub_type": "lower_break", "params": {}, "direction": "short"},
            {"feature_id": "limit_move", "sub_type": "limit_up", "params": {}, "direction": "long"},
            {"feature_id": "limit_move", "sub_type": "limit_down", "params": {}, "direction": "short"},
        ],
    },
]


# ============================================================
# 1. 事件列表
# ============================================================
@router.get("/events", summary="列出某股票的所有事件")
async def list_events(
    code: str = Query(...),
    kline_type: str = Query("K_DAY"),
    feature_id: str = Query(""),
    sub_type: str = Query(""),
    start: str = Query(""),
    end: str = Query(""),
    limit: int = Query(500),
):
    try:
        conn = _get_db()
        cursor = conn.cursor()
        query = """
            SELECT id, code, kline_type, feature_id, sub_type, direction,
                   params_hash, params_json, time_key, trigger_price, factor_values
            FROM event_log
            WHERE code = ? AND kline_type = ?
        """
        params = [code, kline_type]
        if feature_id:
            query += " AND feature_id = ?"
            params.append(feature_id)
        if sub_type:
            query += " AND sub_type = ?"
            params.append(sub_type)
        if start:
            query += " AND time_key >= ?"
            params.append(start)
        if end:
            query += " AND time_key <= ?"
            params.append(end)
        query += " ORDER BY time_key DESC LIMIT ?"
        params.append(limit)
        rows = cursor.execute(query, params).fetchall()
        cols = [d[0] for d in cursor.description]
        events = []
        for row in rows:
            ev = dict(zip(cols, row))
            if ev.get("factor_values"):
                try:
                    ev["factor_values"] = json.loads(ev["factor_values"])
                except Exception:
                    pass
            events.append(ev)
        conn.close()
        return api_success({"events": events, "count": len(events)})
    except Exception as e:
        logger.error(f"List events error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# 2. 评测结果
# ============================================================
@router.get("/events/evaluation", summary="查询评测结果")
async def get_evaluation(
    code: str = Query(...),
    kline_type: str = Query("K_DAY"),
    feature_id: str = Query(""),
):
    try:
        conn = _get_db()
        cursor = conn.cursor()
        query = """
            SELECT feature_id, sub_type, params_hash, hold_period,
                   sample_size, win_count, win_rate, avg_return,
                   median_return, max_return, min_return, profit_loss_ratio
            FROM event_evaluation
            WHERE code = ? AND kline_type = ?
        """
        params = [code, kline_type]
        if feature_id:
            query += " AND feature_id = ?"
            params.append(feature_id)
        query += " ORDER BY sub_type, hold_period"
        rows = cursor.execute(query, params).fetchall()
        cols = [d[0] for d in cursor.description]
        by_subtype = {}
        for row in rows:
            r = dict(zip(cols, row))
            sub = r["sub_type"]
            if sub not in by_subtype:
                by_subtype[sub] = {
                    "feature_id": r["feature_id"],
                    "sub_type": sub,
                    "params_hash": r["params_hash"],
                    "evaluations": {},
                }
            by_subtype[sub]["evaluations"][str(r["hold_period"])] = {
                "sample_size": r["sample_size"],
                "win_count": r["win_count"],
                "win_rate": r["win_rate"],
                "avg_return": r["avg_return"],
                "median_return": r["median_return"],
                "max_return": r["max_return"],
                "min_return": r["min_return"],
                "profit_loss_ratio": r["profit_loss_ratio"],
                "sample_insufficient": (r["sample_size"] or 0) < 5,
            }
        conn.close()
        return api_success({
            "code": code,
            "feature_id": feature_id,
            "subtypes": list(by_subtype.values()),
            "count": len(by_subtype),
        })
    except Exception as e:
        logger.error(f"Get evaluation error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# 3. 订阅管理
# ============================================================
@router.get("/events/subscriptions", summary="列出所有订阅")
async def list_subscriptions():
    try:
        conn = _get_db()
        cursor = conn.cursor()
        rows = cursor.execute("""
            SELECT id, code, kline_type, feature_id, sub_type, params_json,
                   params_hash, direction, alert_enabled, enabled, created_at
            FROM signal_subscription
            WHERE enabled = 1
            ORDER BY code, kline_type, feature_id
        """).fetchall()
        cols = [d[0] for d in cursor.description]
        result = []
        for row in rows:
            r = dict(zip(cols, row))
            try:
                r["params_json"] = json.loads(r["params_json"])
            except Exception:
                pass
            result.append(r)
        conn.close()
        return api_success({"subscriptions": result, "count": len(result)})
    except Exception as e:
        logger.error(f"List subscriptions error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


@router.post("/events/subscribe", summary="新增订阅（自动触发预计算）")
async def subscribe(payload: dict = Body(default_factory=dict)):
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    feature_id = payload.get("feature_id", "")
    sub_type = payload.get("sub_type", "*")
    params = payload.get("params", {})
    direction = payload.get("direction", "both")
    alert_enabled = 1 if payload.get("alert_enabled", True) else 0
    auto_precompute = bool(payload.get("auto_precompute", True))

    if not code or not feature_id:
        return api_error(ApiErrorCode.INVALID_PARAMS, "code, feature_id required")

    from factors.factor_lib import hash_params
    from core.event_engine import expand_subtype_by_direction

    expanded = expand_subtype_by_direction(feature_id, sub_type, direction)
    if not expanded:
        expanded = [(sub_type, direction)]

    params_hash = hash_params(params)
    params_json = json.dumps(params, ensure_ascii=False, sort_keys=True)

    try:
        conn = _get_db()
        cursor = conn.cursor()
        sub_ids = []
        for st, sd in expanded:
            cursor.execute("""
                INSERT INTO signal_subscription
                    (code, kline_type, feature_id, sub_type, params_json, params_hash,
                     direction, alert_enabled, enabled, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, datetime('now'))
                ON CONFLICT (code, kline_type, feature_id, sub_type, params_hash) DO UPDATE SET
                    params_json   = excluded.params_json,
                    direction     = excluded.direction,
                    alert_enabled = excluded.alert_enabled,
                    enabled       = 1,
                    updated_at    = datetime('now')
            """, (code, kline_type, feature_id, st, params_json, params_hash,
                  sd, alert_enabled))
            sub_id = cursor.lastrowid
            if not sub_id:
                row = cursor.execute("""
                    SELECT id FROM signal_subscription
                    WHERE code=? AND kline_type=? AND feature_id=? AND sub_type=? AND params_hash=?
                """, (code, kline_type, feature_id, st, params_hash)).fetchone()
                sub_id = row[0] if row else 0
            sub_ids.append(sub_id)
        conn.commit()
        conn.close()

        task_id = None
        if auto_precompute:
            task_id = _start_precompute_async(code, kline_type)

        return api_success({
            "subscription_ids": sub_ids,
            "subscription_id": sub_ids[0] if sub_ids else 0,
            "expanded": [{"sub_type": st, "direction": sd} for st, sd in expanded],
            "params_hash": params_hash,
            "task_id": task_id,
            "auto_precompute": auto_precompute and task_id is not None,
            "message": f"订阅成功（{len(expanded)} 项）" + ("，预计算已在后台启动" if task_id else ""),
        })
    except Exception as e:
        logger.error(f"Subscribe error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# 3.5 预设因子组合
# ============================================================
@router.get("/events/presets", summary="列出所有预设因子组合")
async def list_presets():
    return api_success({"presets": PRESETS, "count": len(PRESETS)})


@router.post("/events/apply_preset", summary="一键应用预设因子组合")
async def apply_preset(payload: dict = Body(default_factory=dict)):
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    preset_id = payload.get("preset_id", "")

    if not code or not preset_id:
        return api_error(ApiErrorCode.INVALID_PARAMS, "code, preset_id required")

    preset = next((p for p in PRESETS if p['id'] == preset_id), None)
    if not preset:
        return api_error(ApiErrorCode.NOT_FOUND, f"预设不存在: {preset_id}")

    from factors.factor_lib import hash_params

    try:
        conn = _get_db()
        cursor = conn.cursor()
        applied = 0
        for item in preset['items']:
            params = item.get('params', {})
            params_hash = hash_params(params)
            params_json = json.dumps(params, ensure_ascii=False, sort_keys=True)
            cursor.execute("""
                INSERT INTO signal_subscription
                    (code, kline_type, feature_id, sub_type, params_json, params_hash,
                     direction, alert_enabled, enabled, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, 1, datetime('now'))
                ON CONFLICT (code, kline_type, feature_id, sub_type, params_hash) DO UPDATE SET
                    params_json   = excluded.params_json,
                    direction     = excluded.direction,
                    alert_enabled = 1,
                    enabled       = 1,
                    updated_at    = datetime('now')
            """, (
                code, kline_type,
                item['feature_id'], item.get('sub_type', ''),
                params_json, params_hash,
                item.get('direction', 'both'),
            ))
            applied += 1
        conn.commit()
        conn.close()

        task_id = _start_precompute_async(code, kline_type)

        return api_success({
            "preset_id": preset_id,
            "preset_name": preset['name'],
            "applied_count": applied,
            "task_id": task_id,
            "message": f"已应用预设「{preset['name']}」({applied} 项)，预计算已启动",
        })
    except Exception as e:
        logger.error(f"Apply preset error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


@router.delete("/events/subscribe/{sub_id}", summary="取消订阅")
async def unsubscribe(sub_id: int):
    try:
        conn = _get_db()
        cursor = conn.cursor()
        cursor.execute("UPDATE signal_subscription SET enabled = 0 WHERE id = ?", (sub_id,))
        conn.commit()
        affected = cursor.rowcount
        conn.close()
        if affected == 0:
            return api_error(ApiErrorCode.DATA_NOT_FOUND, f"订阅不存在: {sub_id}")
        return api_success({"id": sub_id, "message": "已取消订阅"})
    except Exception as e:
        logger.error(f"Unsubscribe error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# 4. 预计算触发
# ============================================================
def _start_precompute_async(code: str, kline_type: str, factor_ids=None, compute_events: bool = True) -> Optional[str]:
    from factors.factor_lib import FactorScheduler, FACTOR_REGISTRY
    from core.event_engine import EventEngine
    from core.evaluation import evaluate_events
    from core.services import (
        get_factor_service, get_event_service, get_evaluation_service,
    )
    import pandas as pd

    if _cache is None:
        logger.warning("precompute skipped: _cache not initialized")
        return None

    if factor_ids is None:
        factor_ids = list(FACTOR_REGISTRY.keys())

    task_id = f"precompute_{int(time.time())}_{uuid.uuid4().hex[:6]}"

    try:
        conn = _get_db()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO precompute_task (task_id, code, kline_type, task_type, status, progress, total)
            VALUES (?, ?, ?, 'precompute', 'pending', 0, ?)
        """, (task_id, code, kline_type, len(factor_ids) + (1 if compute_events else 0)))
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Create precompute task error: {e}")
        return None

    def _run_task():
        factor_svc = get_factor_service(_cache)
        event_svc = get_event_service(_cache)
        eval_svc = get_evaluation_service(_cache)
        try:
            conn = _get_db()
            conn.execute("UPDATE precompute_task SET status='running', started_at=datetime('now') WHERE task_id=?", (task_id,))
            conn.commit()

            df = _cache.get_cached_kline(code, kline_type)
            if df is None or df.empty:
                conn.execute("UPDATE precompute_task SET status='error', error='无K线数据', finished_at=datetime('now') WHERE task_id=?", (task_id,))
                conn.commit()
                conn.close()
                if _ws_broadcast:
                    _ws_broadcast({"type": "precompute_progress", "task_id": task_id, "code": code, "status": "error", "detail": "无K线数据"})
                return

            total = len(factor_ids) + (1 if compute_events else 0)
            done = 0

            scheduler = FactorScheduler()
            try:
                factor_df = scheduler.compute(df, factor_ids)
            except Exception as e:
                conn.execute("UPDATE precompute_task SET status='error', error=?, finished_at=datetime('now') WHERE task_id=?", (str(e), task_id))
                conn.commit()
                conn.close()
                return

            for fid in factor_ids:
                if fid not in factor_df.columns:
                    done += 1
                    continue
                values = factor_df[fid]
                written = 0
                for idx, val in values.items():
                    if pd.isna(val):
                        continue
                    t = str(factor_df.loc[idx, "time_key"]) if "time_key" in factor_df.columns else str(idx)
                    if factor_svc.save(code, kline_type, fid, float(val), t):
                        written += 1
                done += 1
                progress = int(done / total * 100) if total else 100
                conn.execute("UPDATE precompute_task SET progress=? WHERE task_id=?", (progress, task_id))
                conn.commit()
                if _ws_broadcast:
                    _ws_broadcast({
                        "type": "precompute_progress",
                        "task_id": task_id,
                        "code": code,
                        "progress": progress,
                        "detail": f"计算因子 {fid} (写入 {written} 条)",
                    })

            if compute_events:
                done += 1
                progress = int(done / total * 100) if total else 100
                conn.execute("UPDATE precompute_task SET progress=? WHERE task_id=?", (progress, task_id))
                conn.commit()
                if _ws_broadcast:
                    _ws_broadcast({"type": "precompute_progress", "task_id": task_id, "code": code, "progress": progress, "detail": "检测事件..."})

                engine = EventEngine(factor_df, code=code)
                events_df = engine.detect_all()

                if events_df is not None and not events_df.empty:
                    for _, ev in events_df.iterrows():
                        event_svc.save(
                            code=code, kline_type=kline_type,
                            feature_id=ev.get("feature_id", ""),
                            sub_type=ev.get("sub_type", ""),
                            direction=int(ev.get("direction", 0)),
                            params_hash=ev.get("params_hash", ""),
                            time_key=str(ev.get("time_key", "")),
                            trigger_price=float(ev.get("trigger_price", 0) or 0),
                            factor_values=ev.get("factor_values", {}) or {},
                            params_json="{}",
                        )

                try:
                    evaluation_results = evaluate_events(events_df if events_df is not None else pd.DataFrame(), factor_df, kline_type=kline_type)
                    for stats in evaluation_results.values():
                        eval_svc.save(
                            code=code, kline_type=kline_type,
                            feature_id=stats["feature_id"],
                            sub_type=stats["sub_type"],
                            params_hash=stats["params_hash"],
                            hold_period=stats["hold_period"],
                            sample_size=stats["sample_size"],
                            win_count=stats["win_count"],
                            win_rate=stats["win_rate"],
                            avg_return=stats["avg_return"],
                            median_return=stats.get("median_return"),
                            max_return=stats.get("max_return"),
                            min_return=stats.get("min_return"),
                            profit_loss_ratio=stats.get("profit_loss_ratio"),
                        )
                except Exception as e:
                    logger.warning(f"Evaluation skipped: {e}")

            conn.execute("UPDATE precompute_task SET status='done', progress=100, finished_at=datetime('now') WHERE task_id=?", (task_id,))
            conn.commit()
            conn.close()
            if _ws_broadcast:
                _ws_broadcast({"type": "precompute_progress", "task_id": task_id, "code": code, "progress": 100, "status": "done", "detail": "预计算完成"})
        except Exception as e:
            logger.error(f"Precompute task error: {e}", exc_info=True)
            try:
                conn = _get_db()
                conn.execute("UPDATE precompute_task SET status='error', error=?, finished_at=datetime('now') WHERE task_id=?", (str(e), task_id))
                conn.commit()
                conn.close()
            except Exception:
                pass

    threading.Thread(target=_run_task, daemon=True).start()
    return task_id


@router.post("/events/precompute", summary="触发预计算（异步）")
async def trigger_precompute(payload: dict = Body(default_factory=dict)):
    from factors.factor_lib import FACTOR_REGISTRY

    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    factor_ids = payload.get("factor_ids", list(FACTOR_REGISTRY.keys()))
    compute_events = payload.get("compute_events", True)

    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "code required")

    task_id = _start_precompute_async(code, kline_type, factor_ids, compute_events)
    if not task_id:
        return api_error(ApiErrorCode.INTERNAL_ERROR, "启动预计算失败（cache 未初始化或写任务失败）")

    return api_success({
        "task_id": task_id,
        "code": code,
        "kline_type": kline_type,
        "factor_count": len(factor_ids),
        "compute_events": compute_events,
        "status": "pending",
    })


@router.get("/events/task/{task_id}", summary="查询预计算任务状态")
async def get_task_status(task_id: str):
    try:
        conn = _get_db()
        cursor = conn.cursor()
        row = cursor.execute("""
            SELECT task_id, code, kline_type, status, progress, total, detail, error,
                   started_at, finished_at
            FROM precompute_task
            WHERE task_id = ?
        """, (task_id,)).fetchone()
        conn.close()
        if not row:
            return api_error(ApiErrorCode.DATA_NOT_FOUND, "任务不存在")
        cols = ["task_id", "code", "kline_type", "status", "progress", "total",
                "detail", "error", "started_at", "finished_at"]
        return api_success(dict(zip(cols, row)))
    except Exception as e:
        logger.error(f"Get task status error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# 5. 事件元信息
# ============================================================
@router.get("/events/features", summary="列出所有事件元信息")
async def list_event_features():
    from core.event_engine import list_events as engine_list_events
    return api_success({"events": engine_list_events()})


# ============================================================
# 6. 因子值查询
# ============================================================
@router.get("/factors/values", summary="查询某股票的某因子值")
async def get_factor_values(
    code: str = Query(...),
    kline_type: str = Query("K_DAY"),
    factor_id: str = Query(...),
    params_hash: str = Query(""),
    start: str = Query(""),
    end: str = Query(""),
):
    try:
        conn = _get_db()
        cursor = conn.cursor()
        query = """
            SELECT time_key, value FROM factor_value
            WHERE code = ? AND kline_type = ? AND factor_id = ? AND params_hash = ?
        """
        params = [code, kline_type, factor_id, params_hash]
        if start:
            query += " AND time_key >= ?"
            params.append(start)
        if end:
            query += " AND time_key <= ?"
            params.append(end)
        query += " ORDER BY time_key"
        rows = cursor.execute(query, params).fetchall()
        conn.close()
        values = [{"time_key": r[0], "value": r[1]} for r in rows]
        return api_success({"factor_id": factor_id, "values": values, "count": len(values)})
    except Exception as e:
        logger.error(f"Get factor values error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# 7. 在线实时检测
# ============================================================
@router.get("/events/latest", summary="实时检测某股票最新 N 根 K 线触发的事件")
async def detect_latest_events(
    code: str = Query(...),
    kline_type: str = Query("K_DAY"),
    lookback: int = Query(5),
    broadcast: str = Query("false"),
):
    from core.event_engine import EventEngine
    do_broadcast = broadcast.lower() == "true"
    try:
        if _cache is None:
            return api_error(ApiErrorCode.INTERNAL_ERROR, "cache not initialized")
        df = _cache.get_cached_kline(code, kline_type)
        if df is None or len(df) == 0:
            return api_error(ApiErrorCode.DATA_NOT_FOUND, "无K线数据")

        name = ""
        try:
            stock_info = _cache.get_stock_info(code) if hasattr(_cache, 'get_stock_info') else None
            if stock_info:
                name = stock_info.get("name", "")
        except Exception:
            pass

        tail_n = max(lookback + 5, 10)
        if len(df) <= tail_n:
            sub = df.copy()
        else:
            sub = df.tail(tail_n).copy().reset_index(drop=True)

        from factors.factor_lib import FactorScheduler, FACTOR_REGISTRY
        scheduler = FactorScheduler()
        try:
            factor_df = scheduler.compute(sub, list(FACTOR_REGISTRY.keys()))
        except Exception as e:
            logger.error(f"Factor compute error: {e}")
            factor_df = sub.copy()

        engine = EventEngine(factor_df, code=code)
        events_df = engine.detect_all()

        events = []
        if not events_df.empty:
            for _, ev in events_df.iterrows():
                fv = ev.get("factor_values", {})
                if isinstance(fv, str):
                    try:
                        fv = json.loads(fv)
                    except Exception:
                        fv = {}
                events.append({
                    "time_key": str(ev.get("time_key", "")),
                    "feature_id": ev.get("feature_id", ""),
                    "sub_type": ev.get("sub_type", ""),
                    "direction": int(ev.get("direction", 0) or 0),
                    "params_hash": ev.get("params_hash", ""),
                    "trigger_price": float(ev.get("trigger_price", 0) or 0),
                    "factor_values": fv or {},
                })

        evaluations = {}
        if events:
            try:
                ev = events[-1]
                conn = _get_db()
                cursor = conn.cursor()
                rows = cursor.execute("""
                    SELECT hold_period, sample_size, win_count, win_rate, avg_return
                    FROM event_evaluation
                    WHERE code=? AND kline_type=? AND feature_id=? AND sub_type=?
                """, (code, kline_type, ev["feature_id"], ev["sub_type"])).fetchall()
                for r in rows:
                    evaluations[str(r[0])] = {
                        "sample_size": r[1],
                        "win_count": r[2],
                        "win_rate": r[3],
                        "avg_return": r[4],
                    }
                conn.close()
            except Exception as e:
                logger.debug(f"Load evaluation error: {e}")

        if do_broadcast and events and _ws_broadcast:
            latest = events[-1]
            try:
                _ws_broadcast({
                    "type": "signal_alert",
                    "data": {
                        "code": code,
                        "name": name,
                        "kline_type": kline_type,
                        "feature_id": latest["feature_id"],
                        "sub_type": latest["sub_type"],
                        "direction": latest["direction"],
                        "params": {},
                        "time_key": latest["time_key"],
                        "price": latest["trigger_price"],
                        "factor_value": latest["factor_values"],
                        "evaluations": evaluations,
                    }
                })
            except Exception as e:
                logger.error(f"Broadcast error: {e}")

        return api_success({
            "code": code,
            "kline_type": kline_type,
            "events": events,
            "count": len(events),
            "evaluations": evaluations,
        })
    except Exception as e:
        logger.error(f"Detect latest events error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# 8. 因子元信息（29 因子清单）
# 注: /api/factors/list 由 factors.py 统一管理，避免路由冲突
# ============================================================
