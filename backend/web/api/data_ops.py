"""
数据操作 API（FastAPI 版）

- POST /api/fetch_stock                 获取单只股票数据
- POST /api/fetch_all                   一键获取所有股票
- GET  /api/fetch_status                获取任务状态
- POST /api/fetch_cancel                取消任务
- GET  /api/data_coverage               获取数据覆盖
- POST /api/backtest_all                一键回测
- GET  /api/backtest_status             回测状态
- GET  /api/backtest_results            回测结果
- GET  /api/kline_types                 支持的K线类型
- GET  /api/search_stocks               搜索股票
- GET  /api/data_stats/{code}           数据统计
- DELETE /api/stocks/{code}             删除股票
- GET/POST /api/market_snapshot         市场快照

统一响应格式: {code, data, message}
"""
import logging
import threading
from datetime import datetime, timedelta
from typing import Optional
import pandas as pd
from fastapi import APIRouter, Query, Body, Request

from config import (
    STOCK_CODES, BACKTEST_CONFIG, KLINE_TYPE_PRIORITY, KL_TYPE_MAP,
    LONG_PERIOD_TYPES, load_stocks, save_stocks,
)
from .api_utils import api_success, api_error, ApiErrorCode

logger = logging.getLogger(__name__)

router = APIRouter(tags=["data_ops"])

# ===== 依赖注入（由 main.py lifespan 调用）=====
_cache = None
_futu_client_getter = None
_broadcast_progress = None
_broadcast_backtest_result = None
_ws_broadcast_func = None  # 通用 WebSocket 广播（events.py / ws.py 共享）


def set_data_ops_deps(cache, futu_client_getter, broadcast_progress, broadcast_backtest_result, ws_broadcast=None):
    """注入依赖（main.py lifespan 调用）"""
    global _cache, _futu_client_getter, _broadcast_progress, _broadcast_backtest_result, _ws_broadcast_func
    _cache = cache
    _futu_client_getter = futu_client_getter
    _broadcast_progress = broadcast_progress
    _broadcast_backtest_result = broadcast_backtest_result
    _ws_broadcast_func = ws_broadcast


def _ws_broadcast(msg: dict):
    """通用 WebSocket 广播（注入后用 _ws_broadcast_func，否则退化 noop）"""
    if _ws_broadcast_func is not None:
        try:
            _ws_broadcast_func(msg)
        except Exception as e:
            logger.debug(f"ws broadcast error: {e}")


# 取消事件
_cancel_event = threading.Event()
_task_status = {
    "fetch_all": {"running": False, "progress": 0, "total": 0, "current": "", "errors": [], "skipped": 0},
    "backtest_all": {"running": False, "progress": 0, "total": 0, "current": "", "errors": []},
}


def _was_recently_fetched(code, ktype, skip_hours):
    if skip_hours <= 0:
        return False
    try:
        log_df = _cache.get_fetch_log(code=code, limit=50)
        if log_df.empty:
            return False
        cutoff = datetime.now() - timedelta(hours=skip_hours)
        for _, row in log_df.iterrows():
            if row['kline_type'] == ktype and row['status'] == 'success':
                fetch_time = row['fetch_time']
                if isinstance(fetch_time, str):
                    fetch_time = datetime.fromisoformat(fetch_time)
                if fetch_time >= cutoff:
                    return True
    except Exception as e:
        logger.warning(f"Recent fetch check error for {code}/{ktype}: {e}")
    return False


@router.post("/fetch_stock", summary="获取单只股票数据（智能拉取）")
async def fetch_single_stock(payload: dict = Body(default_factory=dict)):
    """智能拉取：检查数据库缺口，只拉取缺失数据"""
    code = payload.get("code")
    kline_types = payload.get("kline_types", KLINE_TYPE_PRIORITY)
    start = payload.get("start", (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d"))
    end = payload.get("end", datetime.now().strftime("%Y-%m-%d"))
    force = bool(payload.get("force", False))

    kline_types = [KL_TYPE_MAP.get(t, t) for t in kline_types]

    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "Missing code")

    try:
        client = _futu_client_getter()

        # 检查 Futu 额度
        try:
            ok, quota_info = client.get_history_kl_quota(get_detail=False)
            if ok:
                quota_used = quota_info.get('quota_used', 0)
                quota_total = quota_info.get('quota_total', 0)
                remaining = quota_total - quota_used
                if remaining < len(kline_types):
                    return api_error(
                        ApiErrorCode.EXTERNAL_SERVICE_ERROR,
                        f"Futu API 额度不足（剩余 {remaining}，需要 {len(kline_types)}）",
                        {"used": quota_used, "total": quota_total, "remaining": remaining},
                    )
        except Exception as qe:
            logger.warning(f"Quota check failed: {qe}")

        results = {}
        total_ktypes = len(kline_types)

        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "fetch_single",
                "progress": 0,
                "current": 0,
                "total": total_ktypes,
                "detail": f"开始智能获取 {code} 的数据...",
                "status": "running",
            })

        for idx, ktype in enumerate(kline_types, start=1):
            progress = int((idx / total_ktypes) * 100)
            type_name = {v: k for k, v in KL_TYPE_MAP.items()}.get(ktype, ktype)
            is_minute = ktype in ('K_1M', 'K_3M', 'K_5M', 'K_10M', 'K_15M', 'K_30M', 'K_60M', 'K_120M')

            if _broadcast_progress:
                _broadcast_progress({
                    "task_id": "fetch_single",
                    "progress": progress,
                    "current": idx,
                    "total": total_ktypes,
                    "detail": f"正在检查 {code} 的 {type_name} 数据缺口...",
                    "status": "running",
                })

            is_long_period = ktype in LONG_PERIOD_TYPES
            fetch_start = None if is_long_period else start
            fetch_end = None if is_long_period else end

            if not force:
                gaps = _cache.find_data_gaps(code, ktype, fetch_start, fetch_end) if not is_long_period else [(None, None)]
                if not gaps and not is_long_period:
                    results[ktype] = {"count": 0, "status": "skipped", "reason": "data_exists"}
                    continue

                total_count = 0
                fetch_segments = gaps if gaps else [(None, None)]
                for gap_idx, (gap_start, gap_end) in enumerate(fetch_segments, start=1):
                    if _broadcast_progress:
                        detail = f"正在获取 {code} 的 {type_name} 数据"
                        if not is_long_period and gap_start and gap_end:
                            detail += f"（{gap_start} 至 {gap_end}，第{gap_idx}/{len(fetch_segments)}段）"
                        elif is_long_period:
                            detail += "（全量历史）"
                        _broadcast_progress({
                            "task_id": "fetch_single",
                            "progress": progress,
                            "current": idx,
                            "total": total_ktypes,
                            "detail": f"{detail}...",
                            "status": "running",
                        })

                    ok, df = client.get_history_kline(code, start=gap_start, end=gap_end, ktype=ktype)

                    if ok and not is_minute:
                        try:
                            ok2, today_df = client.get_latest_bar(code, ktype=ktype)
                            if ok2 and not today_df.empty:
                                if df.empty:
                                    df = today_df
                                else:
                                    today_key = today_df.iloc[0].get('time_key', '')
                                    existing_keys = set(df['time_key'].astype(str)) if 'time_key' in df.columns else set()
                                    if str(today_key) not in existing_keys:
                                        df = pd.concat([df, today_df], ignore_index=True)
                        except Exception as supp_err:
                            logger.debug(f"Today supplement failed for {code}/{ktype}: {supp_err}")

                    if ok and not df.empty:
                        try:
                            from core.services import get_kline_service
                            count = get_kline_service(_cache).save_from_futu(code, ktype, df)
                        except Exception:
                            count = _cache.save_kline(code, ktype, df)
                        _cache.log_fetch(code, ktype, count)
                        total_count += count
                    else:
                        _cache.log_fetch(code, ktype, 0, "failed", "No data returned")

                results[ktype] = {"count": total_count, "status": "success", "gaps_filled": len(fetch_segments)}
            else:
                if _broadcast_progress:
                    _broadcast_progress({
                        "task_id": "fetch_single",
                        "progress": progress,
                        "current": idx,
                        "total": total_ktypes,
                        "detail": f"正在获取 {code} 的 {type_name} 数据（强制重新获取）...",
                        "status": "running",
                    })

                ok, df = client.get_history_kline(code, start=fetch_start, end=fetch_end, ktype=ktype)
                if ok and not df.empty:
                    try:
                        from core.services import get_kline_service
                        count = get_kline_service(_cache).save_from_futu(code, ktype, df)
                    except Exception:
                        count = _cache.save_kline(code, ktype, df)
                    _cache.log_fetch(code, ktype, count)
                    results[ktype] = {"count": count, "status": "success"}
                else:
                    _cache.log_fetch(code, ktype, 0, "failed", "No data returned")
                    results[ktype] = {"count": 0, "status": "failed"}

        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "fetch_single",
                "progress": 100,
                "current": total_ktypes,
                "total": total_ktypes,
                "detail": f"{code} 数据获取完成",
                "status": "done",
            })

        return api_success(results)
    except Exception as e:
        logger.error(f"Fetch stock error: {e}")
        try:
            _cache.log_fetch(code, "", 0, "error", str(e))
        except Exception:
            pass
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "fetch_single",
                "progress": 0,
                "current": 0,
                "total": 0,
                "detail": f"获取 {code} 数据失败: {e}",
                "status": "error",
            })
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


@router.post("/fetch_all", summary="一键获取所有股票数据（后台异步）")
async def fetch_all_stocks(payload: dict = Body(default_factory=dict)):
    if _task_status["fetch_all"]["running"]:
        return api_error(ApiErrorCode.BUSINESS_ERROR, "Fetch task already running")

    kline_types = payload.get("kline_types", KLINE_TYPE_PRIORITY)
    kline_types = [KL_TYPE_MAP.get(t, t) for t in kline_types]
    sorted_types = sorted(kline_types, key=lambda x: KLINE_TYPE_PRIORITY.index(x) if x in KLINE_TYPE_PRIORITY else 999)
    start = payload.get("start", (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d"))
    end = payload.get("end", datetime.now().strftime("%Y-%m-%d"))
    skip_recent_hours = int(payload.get("skip_recent_hours", 0))
    force = bool(payload.get("force", False))

    def do_fetch():
        _cancel_event.clear()
        total_tasks = len(STOCK_CODES) * len(sorted_types)
        _task_status["fetch_all"] = {
            "running": True, "progress": 0, "total": total_tasks,
            "current": "", "errors": [], "skipped": 0,
        }
        client = _futu_client_getter()
        completed = 0
        skipped = 0

        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "data_fetch",
                "progress": 0,
                "current": 0,
                "total": total_tasks,
                "skipped": 0,
                "detail": "开始获取数据（增量更新模式）...",
                "status": "running",
            })

        for ktype in sorted_types:
            type_name = {v: k for k, v in KL_TYPE_MAP.items()}.get(ktype, ktype)
            is_long_period = ktype in LONG_PERIOD_TYPES
            is_minute = ktype in ('K_1M', 'K_3M', 'K_5M', 'K_10M', 'K_15M', 'K_30M', 'K_60M', 'K_120M')

            for stock in STOCK_CODES:
                if _cancel_event.is_set():
                    _task_status["fetch_all"]["running"] = False
                    if _broadcast_progress:
                        _broadcast_progress({
                            "task_id": "data_fetch",
                            "progress": int((completed / total_tasks) * 100) if total_tasks else 0,
                            "current": completed,
                            "total": total_tasks,
                            "skipped": skipped,
                            "detail": "数据获取已取消",
                            "status": "cancelled",
                        })
                    return

                code = stock['code']
                completed += 1
                progress = int((completed / total_tasks) * 100)
                _task_status["fetch_all"]["current"] = f"{code} ({type_name})"
                _task_status["fetch_all"]["progress"] = completed

                if not force and _was_recently_fetched(code, ktype, skip_recent_hours):
                    skipped += 1
                    _task_status["fetch_all"]["skipped"] = skipped
                    if _broadcast_progress:
                        _broadcast_progress({
                            "task_id": "data_fetch",
                            "progress": progress,
                            "current": completed,
                            "total": total_tasks,
                            "skipped": skipped,
                            "detail": f"跳过 {code} 的 {type_name}（近期已获取）",
                            "status": "running",
                        })
                    continue

                try:
                    if is_long_period:
                        fetch_start, fetch_end, hint = None, None, "（全量历史）"
                    elif not force:
                        db_min, db_max = _cache.get_kline_date_range(code, ktype)
                        if db_max:
                            last_date = datetime.strptime(db_max, '%Y-%m-%d') if isinstance(db_max, str) else db_max
                            incremental_start = (last_date + timedelta(days=1)).strftime('%Y-%m-%d')
                            today_str = datetime.now().strftime('%Y-%m-%d')
                            if incremental_start > today_str:
                                skipped += 1
                                _task_status["fetch_all"]["skipped"] = skipped
                                if _broadcast_progress:
                                    _broadcast_progress({
                                        "task_id": "data_fetch",
                                        "progress": progress,
                                        "current": completed,
                                        "total": total_tasks,
                                        "skipped": skipped,
                                        "detail": f"跳过 {code} 的 {type_name}（数据已最新到 {db_max}）",
                                        "status": "running",
                                    })
                                continue
                            fetch_start, fetch_end, hint = incremental_start, end, f"（增量：{incremental_start} 起）"
                        else:
                            fetch_start, fetch_end, hint = start, end, "（首次拉取全量）"
                    else:
                        fetch_start = None if is_long_period else start
                        fetch_end = None if is_long_period else end
                        hint = "（强制重新获取）"

                    if _broadcast_progress:
                        if is_minute:
                            hint += "（分钟数据量大，请耐心等待）"
                        _broadcast_progress({
                            "task_id": "data_fetch",
                            "progress": progress,
                            "current": completed,
                            "total": total_tasks,
                            "skipped": skipped,
                            "detail": f"正在获取 {code} 的 {type_name} 数据{hint}...",
                            "status": "running",
                        })

                    ok, df = client.get_history_kline(code, start=fetch_start, end=fetch_end, ktype=ktype)
                    if ok and not is_minute and not is_long_period:
                        try:
                            ok2, today_df = client.get_latest_bar(code, ktype=ktype)
                            if ok2 and not today_df.empty:
                                if df.empty:
                                    df = today_df
                                else:
                                    today_key = today_df.iloc[0].get('time_key', '')
                                    existing_keys = set(df['time_key'].astype(str)) if 'time_key' in df.columns else set()
                                    if str(today_key) not in existing_keys:
                                        df = pd.concat([df, today_df], ignore_index=True)
                        except Exception:
                            pass

                    if ok and not df.empty:
                        try:
                            from core.services import get_kline_service
                            count = get_kline_service(_cache).save_from_futu(code, ktype, df)
                        except Exception:
                            count = _cache.save_kline(code, ktype, df)
                        _cache.log_fetch(code, ktype, count)
                    else:
                        _cache.log_fetch(code, ktype, 0, "failed", "No data")
                except Exception as e:
                    _task_status["fetch_all"]["errors"].append(f"{code}/{ktype}: {str(e)}")
                    logger.error(f"Fetch {code}/{ktype} error: {e}")

        _task_status["fetch_all"]["running"] = False
        _task_status["fetch_all"]["progress"] = total_tasks
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "data_fetch",
                "progress": 100,
                "current": total_tasks,
                "total": total_tasks,
                "skipped": skipped,
                "detail": f"数据获取完成（跳过 {skipped} 项已最新）" if skipped else "数据获取完成",
                "status": "done",
            })

    threading.Thread(target=do_fetch, daemon=True).start()

    return api_success({
        "message": "Fetch started",
        "total": len(STOCK_CODES),
        "kline_types": sorted_types,
    })


@router.get("/fetch_status", summary="获取数据获取任务状态")
async def get_fetch_status():
    return api_success(_task_status["fetch_all"])


@router.post("/fetch_cancel", summary="取消 fetch_all 任务")
async def cancel_fetch():
    if not _task_status["fetch_all"]["running"]:
        return api_error(ApiErrorCode.BUSINESS_ERROR, "No fetch task running")
    _cancel_event.set()
    return api_success(None, "Cancel signal sent")


@router.get("/data_coverage", summary="获取数据覆盖状态")
async def get_data_coverage(code: Optional[str] = Query(None)):
    try:
        fetch_log = _cache.get_fetch_log(code=code, limit=200)
        coverage = {}
        if not fetch_log.empty:
            for _, row in fetch_log.iterrows():
                key = f"{row['code']}_{row['kline_type']}"
                existing = coverage.get(key)
                if existing is None or row['fetch_time'] > existing['last_fetch']:
                    coverage[key] = {
                        'code': row['code'],
                        'kline_type': row['kline_type'],
                        'last_fetch': row['fetch_time'],
                        'record_count': row['record_count'],
                        'status': row['status'],
                    }
        return api_success({
            "data": list(coverage.values()),
            "total": len(coverage),
        })
    except Exception as e:
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


@router.post("/backtest_all", summary="一键回测所有股票（后台异步）")
async def backtest_all_stocks(payload: dict = Body(default_factory=dict)):
    if _task_status["backtest_all"]["running"]:
        return api_error(ApiErrorCode.BUSINESS_ERROR, "Backtest task already running")

    strategy = payload.get("strategy", "ma_cross")
    kline_type = payload.get("kline_type", "K_DAY")

    def do_backtest():
        from strategies.ma_strategy import MaCrossStrategy
        _task_status["backtest_all"] = {
            "running": True, "progress": 0, "total": len(STOCK_CODES),
            "current": "", "errors": [],
        }
        strategy_cls = MaCrossStrategy
        strategy_params = payload.get("params", {"short_window": 5, "long_window": 20})
        total_stocks = len(STOCK_CODES)

        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "backtest_all",
                "progress": 0,
                "current": 0,
                "total": total_stocks,
                "detail": "开始一键回测...",
                "status": "running",
            })

        for i, stock in enumerate(STOCK_CODES):
            code = stock['code']
            _task_status["backtest_all"]["current"] = code
            _task_status["backtest_all"]["progress"] = i
            progress = int(((i + 1) / total_stocks) * 100)

            if _broadcast_progress:
                _broadcast_progress({
                    "task_id": "backtest_all",
                    "progress": progress,
                    "current": i + 1,
                    "total": total_stocks,
                    "detail": f"正在回测 {code}...",
                    "status": "running",
                })

            try:
                df = _cache.get_cached_kline(code, kline_type)
                if df.empty:
                    _task_status["backtest_all"]["errors"].append(f"{code}: No data")
                    continue
                engine = strategy_cls(**strategy_params)
                result = engine.run_backtest(df, BACKTEST_CONFIG)
                _cache.save_backtest_result(
                    strategy=strategy, code=code, kline_type=kline_type,
                    total_trades=result.get('total_trades', 0),
                    win_trades=result.get('win_trades', 0),
                    win_rate=result.get('win_rate', 0),
                    total_return=result.get('total_return', 0),
                    max_drawdown=result.get('max_drawdown', 0),
                    sharpe_ratio=result.get('sharpe_ratio', 0),
                    params=str(strategy_params),
                )
                if _broadcast_backtest_result:
                    _broadcast_backtest_result(code, result)
            except Exception as e:
                _task_status["backtest_all"]["errors"].append(f"{code}: {str(e)}")
                logger.error(f"Backtest {code} error: {e}")

        _task_status["backtest_all"]["running"] = False
        _task_status["backtest_all"]["progress"] = len(STOCK_CODES)
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "backtest_all",
                "progress": 100,
                "current": total_stocks,
                "total": total_stocks,
                "detail": "一键回测完成",
                "status": "done",
            })

    threading.Thread(target=do_backtest, daemon=True).start()

    return api_success({
        "message": "Backtest started",
        "total": len(STOCK_CODES),
        "strategy": strategy,
    })


@router.get("/backtest_status", summary="获取回测任务状态")
async def get_backtest_status():
    return api_success(_task_status["backtest_all"])


@router.get("/backtest_results", summary="获取回测结果")
async def get_backtest_results(
    code: Optional[str] = Query(None),
    strategy: Optional[str] = Query(None),
):
    try:
        df = _cache.get_backtest_results(strategy, code)
        records = df.to_dict('records') if not df.empty else []
        return api_success(records)
    except Exception as e:
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


@router.get("/kline_types", summary="获取支持的K线类型")
async def get_kline_types():
    return api_success({
        "all_types": list(KL_TYPE_MAP.values()),
        "common_types": KLINE_TYPE_PRIORITY,
        "priority_types": KLINE_TYPE_PRIORITY,
        "type_map": KL_TYPE_MAP,
    })


@router.get("/search_stocks", summary="搜索股票（富途API）")
async def search_stocks(q: str = Query("", description="搜索关键词")):
    keyword = q.strip()
    if not keyword:
        return api_success([])
    try:
        client = _futu_client_getter()
        if not client:
            return api_error(ApiErrorCode.EXTERNAL_SERVICE_ERROR, "Futu client not available", [])
        ok, df = client.search_stock(keyword)
        if not ok or df.empty:
            return api_success([])
        results = []
        seen_codes = set()
        for _, row in df.iterrows():
            code = str(row.get('code', ''))
            name = str(row.get('name', ''))
            if code and code not in seen_codes:
                seen_codes.add(code)
                results.append({
                    'code': code,
                    'name': name,
                    'market': row.get('market', code.split('.')[0] if '.' in code else ''),
                    'last_price': float(row.get('last_price', 0)),
                    'source': 'futu',
                })
        market_priority = {'SH': 0, 'SZ': 1, 'HK': 2, 'US': 3}
        results.sort(key=lambda x: market_priority.get(x.get('market', ''), 99))
        return api_success(results[:20])
    except ImportError:
        return api_error(ApiErrorCode.EXTERNAL_SERVICE_ERROR, "futu module not installed", [])
    except Exception as e:
        logger.error(f"Search error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e), [])


@router.get("/data_stats/{code}", summary="获取股票数据统计")
async def get_data_stats(code: str):
    try:
        stats = _cache.get_stock_data_stats(code)
        return api_success(stats)
    except Exception as e:
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


@router.delete("/stocks/{code}", summary="删除股票及其所有数据")
async def delete_stock(code: str):
    try:
        deleted = _cache.delete_stock_cascade(code)
        try:
            stocks = load_stocks()
            stock_name = None
            for name, info in stocks.items():
                if info.get('code') == code:
                    stock_name = name
                    break
            if stock_name:
                del stocks[stock_name]
                save_stocks(stocks)
        except Exception as config_err:
            logger.warning(f"Failed to remove {code} from stocks.json: {config_err}")
        return api_success({
            "message": f"股票 {code} 及其所有数据已删除",
            "deleted": deleted,
        })
    except Exception as e:
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# /api/market_snapshot 路由由 market.py 统一管理（避免路由冲突）
# data_ops.py 不再注册此端点


async def _do_market_snapshot(code_list):
    if not code_list:
        return api_error(ApiErrorCode.INVALID_PARAMS, "No stock codes provided")
    code_list = code_list[:400]
    try:
        client = _futu_client_getter()
        ok, df = client.get_market_snapshot(code_list)
        if not ok or df.empty:
            return api_error(ApiErrorCode.EXTERNAL_SERVICE_ERROR, "Failed to get market snapshot", [])
        results = []
        for _, row in df.iterrows():
            code = str(row.get('code', ''))
            name = str(row.get('name', ''))
            last_price = float(row.get('last_price', 0))
            prev_close = float(row.get('last_close', row.get('prev_close_price', 0)))
            open_price = float(row.get('open_price', row.get('open', 0)))
            high_price = float(row.get('high_price', row.get('high', 0)))
            low_price = float(row.get('low_price', row.get('low', 0)))
            volume = float(row.get('volume', 0))
            turnover = float(row.get('turnover', 0))
            change = last_price - prev_close if prev_close > 0 else 0
            change_percent = (change / prev_close * 100) if prev_close > 0 else 0
            results.append({
                'code': code, 'name': name,
                'price': last_price, 'open': open_price,
                'high': high_price, 'low': low_price,
                'prevClose': prev_close,
                'change': round(change, 4),
                'changePercent': round(change_percent, 2),
                'volume': volume, 'turnover': turnover,
            })
        return api_success(results)
    except Exception as e:
        logger.error(f"Market snapshot error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))
