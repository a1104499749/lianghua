"""
事件 API 模块

- GET  /api/events                          列出某股票的所有事件
- GET  /api/events/evaluation               查询评测结果
- GET  /api/events/subscriptions            当前订阅列表
- POST /api/events/subscribe                 新增订阅（同时自动触发预计算）
- DELETE /api/events/subscribe/<id>          取消订阅
- GET  /api/events/precompute                触发预计算
- GET  /api/events/latest                    最新事件（实时检测）
- GET  /api/events/presets                   预设因子组合（A 股经典组合）
"""
import json
import logging
import sqlite3
import threading
import time
import uuid
from typing import Optional
from flask import Blueprint, request, jsonify

from .api_utils import api_success, api_error, ApiErrorCode

logger = logging.getLogger(__name__)
events_bp = Blueprint('events', __name__)

# 全局依赖（由 app.py 注入）
_cache = None
_ws_broadcast = None  # WebSocket 广播函数


def set_events_deps(cache, ws_broadcast=None):
    """注入依赖"""
    global _cache, _ws_broadcast
    _cache = cache
    _ws_broadcast = ws_broadcast


def _get_db():
    """获取 DB 连接"""
    if _cache is None:
        from config import DB_PATH
        import sqlite3
        return sqlite3.connect(DB_PATH)
    return _cache._get_conn()


# ============================================================
# 预设因子组合（A 股经典组合，覆盖 6 大类事件）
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
        "description": "3 连阳/3 连阴 + 跳空缺口，捕捉短期动量（v1.1.1: gap 已展开为 2 行）",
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
        "description": "布林上下轨突破 + 极端放量，高波动突破策略（v1.1.1: 完整展开）",
        "items": [
            {"feature_id": "boll_break", "sub_type": "upper_break", "params": {}, "direction": "long"},
            {"feature_id": "boll_break", "sub_type": "lower_break", "params": {}, "direction": "short"},
            {"feature_id": "limit_move", "sub_type": "limit_up", "params": {}, "direction": "long"},
            {"feature_id": "limit_move", "sub_type": "limit_down", "params": {}, "direction": "short"},
        ],
    },
]


def _to_json_safe(obj):
    """简化版 JSON 转换"""
    if isinstance(obj, dict):
        return {k: _to_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_json_safe(v) for v in obj]
    if hasattr(obj, 'item'):
        try:
            return obj.item()
        except Exception:
            pass
    if obj is None:
        return None
    return obj


# ============================================================
# 1. 事件列表
# ============================================================
@events_bp.route('/api/events', methods=['GET'])
def list_events():
    """列出某股票的所有事件

    Query: code, kline_type, feature_id (可选), sub_type (可选), start, end, limit
    """
    code = request.args.get('code', '')
    kline_type = request.args.get('kline_type', 'K_DAY')
    feature_id = request.args.get('feature_id', '')
    sub_type = request.args.get('sub_type', '')
    start = request.args.get('start', '')
    end = request.args.get('end', '')
    limit = int(request.args.get('limit', 500))

    if not code:
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "code is required")), 400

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
        return jsonify(api_success({"events": events, "count": len(events)}))
    except Exception as e:
        logger.error(f"List events error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


# ============================================================
# 2. 评测结果
# ============================================================
@events_bp.route('/api/events/evaluation', methods=['GET'])
def get_evaluation():
    """查询评测结果"""
    code = request.args.get('code', '')
    kline_type = request.args.get('kline_type', 'K_DAY')
    feature_id = request.args.get('feature_id', '')

    if not code:
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "code is required")), 400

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

        # 按 sub_type 分组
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
        return jsonify(api_success({
            "code": code,
            "feature_id": feature_id,
            "subtypes": list(by_subtype.values()),
            "count": len(by_subtype),
        }))
    except Exception as e:
        logger.error(f"Get evaluation error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


# ============================================================
# 3. 订阅管理
# ============================================================
@events_bp.route('/api/events/subscriptions', methods=['GET'])
def list_subscriptions():
    """列出所有订阅"""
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
        return jsonify(api_success({"subscriptions": result, "count": len(result)}))
    except Exception as e:
        logger.error(f"List subscriptions error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


@events_bp.route('/api/events/subscribe', methods=['POST'])
def subscribe():
    """新增订阅

    v1.1 修复：
    1. 使用 INSERT ... ON CONFLICT 走 UNIQUE 索引去重（之前 INSERT OR REPLACE 会创建新行）
    2. 订阅成功后自动触发后台预计算（之前只返回 task_id 但不实际启动）
    3. v1.1.1: direction="both" + sub_type="*" 时，自动展开为多行订阅（long + short）
       例如：订阅 gap + direction=both → 同时写入 up_gap+long 和 down_gap+short 两行
    """
    data = request.get_json(silent=True) or {}
    code = data.get('code', '')
    kline_type = data.get('kline_type', 'K_DAY')
    feature_id = data.get('feature_id', '')
    sub_type = data.get('sub_type', '*')  # v1.1.1: 默认 "*" 展开为该 feature 全部子类型
    params = data.get('params', {})
    direction = data.get('direction', 'both')
    alert_enabled = 1 if data.get('alert_enabled', True) else 0
    auto_precompute = bool(data.get('auto_precompute', True))  # 默认开

    if not code or not feature_id:
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "code, feature_id required")), 400

    # 计算 params_hash
    from factors.factor_lib import hash_params as fp_hash
    from core.event_engine import expand_subtype_by_direction

    # v1.1.1: 按 direction 展开 sub_type（both → long+short）
    expanded = expand_subtype_by_direction(feature_id, sub_type, direction)
    if not expanded:
        expanded = [(sub_type, direction)]  # 兜底

    params_hash = fp_hash(params)
    params_json = json.dumps(params, ensure_ascii=False, sort_keys=True)

    try:
        conn = _get_db()
        cursor = conn.cursor()
        sub_ids = []
        for st, sd in expanded:
            # v1.1 修复：走 UNIQUE 索引的 ON CONFLICT 语法更新已存在记录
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
            # 拿已有 id（更新场景下 lastrowid 可能为 0）
            if not sub_id:
                row = cursor.execute("""
                    SELECT id FROM signal_subscription
                    WHERE code=? AND kline_type=? AND feature_id=? AND sub_type=? AND params_hash=?
                """, (code, kline_type, feature_id, st, params_hash)).fetchone()
                sub_id = row[0] if row else 0
            sub_ids.append(sub_id)
        conn.commit()
        conn.close()

        # v1.1 修复：订阅后自动触发预计算（之前只返回 task_id 但线程未启动）
        task_id = None
        if auto_precompute:
            task_id = _start_precompute_async(code, kline_type)

        return jsonify(api_success({
            "subscription_ids": sub_ids,
            "subscription_id": sub_ids[0] if sub_ids else 0,
            "expanded": [{"sub_type": st, "direction": sd} for st, sd in expanded],
            "params_hash": params_hash,
            "task_id": task_id,
            "auto_precompute": auto_precompute and task_id is not None,
            "message": f"订阅成功（{len(expanded)} 项）" + ("，预计算已在后台启动" if task_id else ""),
        }))
    except Exception as e:
        logger.error(f"Subscribe error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


# ============================================================
# 3.5 预设因子组合
# ============================================================
@events_bp.route('/api/events/presets', methods=['GET'])
def list_presets():
    """列出所有预设因子组合（A 股经典组合）"""
    return jsonify(api_success({"presets": PRESETS, "count": len(PRESETS)}))


@events_bp.route('/api/events/apply_preset', methods=['POST'])
def apply_preset():
    """一键应用预设因子组合

    Body: {code, kline_type, preset_id}
    - 将预设中的所有 item 写入 signal_subscription
    - 自动触发预计算
    - 返回已应用的订阅数和 task_id
    """
    data = request.get_json(silent=True) or {}
    code = data.get('code', '')
    kline_type = data.get('kline_type', 'K_DAY')
    preset_id = data.get('preset_id', '')

    if not code or not preset_id:
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "code, preset_id required")), 400

    preset = next((p for p in PRESETS if p['id'] == preset_id), None)
    if not preset:
        return jsonify(api_error(ApiErrorCode.NOT_FOUND, f"预设不存在: {preset_id}")), 404

    from factors.factor_lib import hash_params as fp_hash

    try:
        conn = _get_db()
        cursor = conn.cursor()
        applied = 0
        for item in preset['items']:
            params = item.get('params', {})
            params_hash = fp_hash(params)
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

        # 自动触发预计算
        task_id = _start_precompute_async(code, kline_type)

        return jsonify(api_success({
            "preset_id": preset_id,
            "preset_name": preset['name'],
            "applied_count": applied,
            "task_id": task_id,
            "message": f"已应用预设「{preset['name']}」({applied} 项)，预计算已启动",
        }))
    except Exception as e:
        logger.error(f"Apply preset error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


@events_bp.route('/api/events/subscribe/<int:sub_id>', methods=['DELETE'])
def unsubscribe(sub_id):
    """取消订阅"""
    try:
        conn = _get_db()
        cursor = conn.cursor()
        cursor.execute("UPDATE signal_subscription SET enabled = 0 WHERE id = ?", (sub_id,))
        conn.commit()
        affected = cursor.rowcount
        conn.close()
        if affected == 0:
            return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, f"订阅不存在: {sub_id}")), 404
        return jsonify(api_success({"id": sub_id, "message": "已取消订阅"}))
    except Exception as e:
        logger.error(f"Unsubscribe error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


# ============================================================
# 4. 预计算触发（提取为可复用函数）
# ============================================================
def _start_precompute_async(code: str, kline_type: str, factor_ids=None, compute_events: bool = True) -> Optional[str]:
    """启动预计算任务（异步执行）

    返回 task_id 字符串；如果 _cache 未初始化则返回 None。

    业务逻辑：
    1. 写入 precompute_task 表（pending）
    2. 后台线程中执行因子计算 + 事件检测 + 评测
    3. 实时通过 WebSocket 推送进度
    """
    from factors.factor_lib import FactorScheduler, FACTOR_REGISTRY
    from core.event_engine import EventEngine
    from core.evaluation import evaluate_events
    import threading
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
        try:
            # 更新为 running
            conn = _get_db()
            conn.execute("UPDATE precompute_task SET status='running', started_at=datetime('now') WHERE task_id=?", (task_id,))
            conn.commit()

            # 拉 K线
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

            # 1. 计算因子
            scheduler = FactorScheduler()
            try:
                factor_df = scheduler.compute(df, factor_ids)
            except Exception as e:
                conn.execute("UPDATE precompute_task SET status='error', error=?, finished_at=datetime('now') WHERE task_id=?", (str(e), task_id))
                conn.commit()
                conn.close()
                return

            # 2. 写 factor_value 表
            for fid in factor_ids:
                if fid not in factor_df.columns:
                    done += 1
                    continue
                values = factor_df[fid]
                rows = []
                for idx, val in values.items():
                    if pd.isna(val):
                        continue
                    t = str(factor_df.loc[idx, "time_key"]) if "time_key" in factor_df.columns else str(idx)
                    rows.append((code, kline_type, fid, "", t, float(val)))
                if rows:
                    conn.executemany("""
                        INSERT OR REPLACE INTO factor_value
                        (code, kline_type, factor_id, params_hash, time_key, value)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, rows)
                conn.commit()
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
                        "detail": f"计算因子 {fid}",
                    })

            # 3. 检测事件
            if compute_events:
                done += 1
                progress = int(done / total * 100) if total else 100
                conn.execute("UPDATE precompute_task SET progress=? WHERE task_id=?", (progress, task_id))
                conn.commit()
                if _ws_broadcast:
                    _ws_broadcast({"type": "precompute_progress", "task_id": task_id, "code": code, "progress": progress, "detail": "检测事件..."})

                engine = EventEngine(factor_df, code=code)
                events_df = engine.detect_all()

                # 4. 写 event_log 表
                if events_df is not None and not events_df.empty:
                    rows = []
                    for _, ev in events_df.iterrows():
                        rows.append((
                            code, kline_type,
                            ev.get("feature_id", ""), ev.get("sub_type", ""),
                            int(ev.get("direction", 0)), ev.get("params_hash", ""),
                            json.dumps({}),
                            str(ev.get("time_key", "")),
                            float(ev.get("trigger_price", 0) or 0),
                            json.dumps(ev.get("factor_values", {}), ensure_ascii=False),
                        ))
                    conn.executemany("""
                        INSERT OR IGNORE INTO event_log
                        (code, kline_type, feature_id, sub_type, direction,
                         params_hash, params_json, time_key, trigger_price, factor_values)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, rows)
                    conn.commit()

                # 5. 评测
                try:
                    evaluation_results = evaluate_events(events_df if events_df is not None else pd.DataFrame(), factor_df, kline_type=kline_type)
                    for stats in evaluation_results.values():
                        conn.execute("""
                            INSERT OR REPLACE INTO event_evaluation
                            (code, kline_type, feature_id, sub_type, params_hash, hold_period,
                             sample_size, win_count, win_rate, avg_return, median_return,
                             max_return, min_return, profit_loss_ratio, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                        """, (
                            code, kline_type,
                            stats["feature_id"], stats["sub_type"], stats["params_hash"],
                            stats["hold_period"],
                            stats["sample_size"], stats["win_count"], stats["win_rate"],
                            stats["avg_return"], stats["median_return"],
                            stats["max_return"], stats["min_return"],
                            stats["profit_loss_ratio"],
                        ))
                    conn.commit()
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

    thread = threading.Thread(target=_run_task, daemon=True)
    thread.start()
    return task_id


@events_bp.route('/api/events/precompute', methods=['POST'])
def trigger_precompute():
    """触发预计算（异步）

    Body: {code, kline_type, factor_ids: [], compute_events: bool}
    """
    from factors.factor_lib import FACTOR_REGISTRY

    data = request.get_json(silent=True) or {}
    code = data.get('code', '')
    kline_type = data.get('kline_type', 'K_DAY')
    factor_ids = data.get('factor_ids', list(FACTOR_REGISTRY.keys()))
    compute_events = data.get('compute_events', True)

    if not code:
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "code required")), 400

    task_id = _start_precompute_async(code, kline_type, factor_ids, compute_events)
    if not task_id:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, "启动预计算失败（cache 未初始化或写任务失败）")), 500

    return jsonify(api_success({
        "task_id": task_id,
        "code": code,
        "kline_type": kline_type,
        "factor_count": len(factor_ids),
        "compute_events": compute_events,
        "status": "pending",
    }))


@events_bp.route('/api/events/task/<task_id>', methods=['GET'])
def get_task_status(task_id):
    """查询预计算任务状态"""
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
            return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, "任务不存在")), 404
        cols = ["task_id", "code", "kline_type", "status", "progress", "total",
                "detail", "error", "started_at", "finished_at"]
        return jsonify(api_success(dict(zip(cols, row))))
    except Exception as e:
        logger.error(f"Get task status error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


# ============================================================
# 5. 事件元信息
# ============================================================
@events_bp.route('/api/events/features', methods=['GET'])
def list_event_features():
    """列出所有事件元信息"""
    from core.event_engine import list_events as engine_list_events
    return jsonify(api_success({"events": engine_list_events()}))


# ============================================================
# 6. 因子值查询
# ============================================================
@events_bp.route('/api/factors/values', methods=['GET'])
def get_factor_values():
    """查询某股票的某因子值"""
    code = request.args.get('code', '')
    kline_type = request.args.get('kline_type', 'K_DAY')
    factor_id = request.args.get('factor_id', '')
    params_hash = request.args.get('params_hash', '')
    start = request.args.get('start', '')
    end = request.args.get('end', '')

    if not code or not factor_id:
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "code, factor_id required")), 400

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
        return jsonify(api_success({"factor_id": factor_id, "values": values, "count": len(values)}))
    except Exception as e:
        logger.error(f"Get factor values error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


# ============================================================
# 7. 在线实时检测（detect_latest）
# ============================================================
@events_bp.route('/api/events/latest', methods=['GET'])
def detect_latest_events():
    """实时检测某股票最新 N 根 K 线触发的事件

    Query: code, kline_type, lookback (默认 5), broadcast (true/false)
    """
    from core.event_engine import EventEngine
    from web.ws import broadcast_signal_alert

    code = request.args.get('code', '')
    kline_type = request.args.get('kline_type', 'K_DAY')
    lookback = int(request.args.get('lookback', 5))
    do_broadcast = request.args.get('broadcast', 'false').lower() == 'true'

    if not code:
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "code is required")), 400

    try:
        # 拉取 K 线
        if _cache is None:
            return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, "cache not initialized")), 500
        df = _cache.get_cached_kline(code, kline_type)
        if df is None or len(df) == 0:
            return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, "无K线数据")), 404

        # 拉取股票名（可选）
        name = ""
        try:
            stock_info = _cache.get_stock_info(code) if hasattr(_cache, 'get_stock_info') else None
            if stock_info:
                name = stock_info.get("name", "")
        except Exception:
            pass

        # 取末尾 N 根 K 线
        tail_n = max(lookback + 5, 10)
        if len(df) <= tail_n:
            sub = df.copy()
        else:
            sub = df.tail(tail_n).copy().reset_index(drop=True)

        # 计算因子（同步）
        from factors.factor_lib import FactorScheduler, FACTOR_REGISTRY
        scheduler = FactorScheduler()
        try:
            factor_df = scheduler.compute(sub, list(FACTOR_REGISTRY.keys()))
        except Exception as e:
            logger.error(f"Factor compute error: {e}")
            factor_df = sub.copy()

        # 事件检测
        engine = EventEngine(factor_df, code=code)
        events_df = engine.detect_all()

        # 转成 dict 列表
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

        # 拉取最近一个事件的评测（如有）
        evaluations = {}
        if events:
            try:
                ev = events[-1]  # 推送最新一个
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

        # 广播最新一个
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

        return jsonify(api_success({
            "code": code,
            "kline_type": kline_type,
            "events": events,
            "count": len(events),
            "evaluations": evaluations,
        }))
    except Exception as e:
        logger.error(f"Detect latest events error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


# ============================================================
# 8. 因子元信息（29 因子清单）
# ============================================================
@events_bp.route('/api/factors/list', methods=['GET'])
def list_factors_meta():
    """返回 29 个因子的元信息 (factor_id, category, description, default_params)"""
    from factors.factor_lib import FACTOR_REGISTRY
    items = []
    for fid, meta in FACTOR_REGISTRY.items():
        items.append({
            "factor_id": fid,
            "category": meta.get("category", ""),
            "description": meta.get("description", ""),
            "default_params": meta.get("default_params", {}),
            "depends_on": meta.get("depends_on", []),
        })
    return jsonify(api_success({"factors": items, "count": len(items)}))
