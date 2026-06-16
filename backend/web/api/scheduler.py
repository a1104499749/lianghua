"""
调度器 API（FastAPI 版）

- GET  /api/scheduler/tasks         列出所有调度任务
- POST /api/scheduler/start         启动调度器
- POST /api/scheduler/stop          停止调度器
- POST /api/scheduler/task          添加定时任务
- DELETE /api/scheduler/task/{id}   删除调度任务
- GET  /api/ws/status               WebSocket 连接状态

统一响应格式: {code, data, message}
"""
import json
import logging
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Body

from .api_utils import (
    api_success, api_error, ApiErrorCode, handle_api_exceptions,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["scheduler"])

# 全局引用（由 main.py lifespan 注入）
_scheduler = None
_broadcast_progress = None
_broadcast_anomaly = None
_broadcast_backtest_result = None
_cache = None
_futu_client_getter = None
_get_client_fn = None


def set_scheduler_deps(
    scheduler,
    cache,
    futu_client_getter,
    broadcast_progress,
    broadcast_anomaly,
    broadcast_backtest_result,
):
    """注入依赖"""
    global _scheduler, _cache, _futu_client_getter, _get_client_fn
    global _broadcast_progress, _broadcast_anomaly, _broadcast_backtest_result
    _scheduler = scheduler
    _cache = cache
    _futu_client_getter = futu_client_getter
    _get_client_fn = futu_client_getter
    _broadcast_progress = broadcast_progress
    _broadcast_anomaly = broadcast_anomaly
    _broadcast_backtest_result = broadcast_backtest_result


def _get_ws_client_count():
    from web.ws import get_client_count
    return get_client_count()


def _task_data_sync():
    """定时数据同步任务"""
    from config import STOCKS
    current_count = 0
    total_stocks = len(STOCKS)
    now = datetime.now()
    s = (now - timedelta(days=90)).strftime('%Y-%m-%d')
    e = now.strftime('%Y-%m-%d')

    for name, info in STOCKS.items():
        code = info['a_share']
        current_count += 1
        progress = int((current_count / total_stocks) * 100)
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "data_sync",
                "progress": progress,
                "current": current_count,
                "total": total_stocks,
                "detail": f"正在同步 {code}...",
                "status": "running",
            })
        try:
            client = _futu_client_getter() if _futu_client_getter else None
            if not client:
                continue
            ok, df = client.get_history_kline(code, start=s, end=e, ktype="K_DAY")
            if ok and not df.empty and _cache:
                _cache.save_kline(code, "K_DAY", df)
        except Exception as ex:
            logger.error(f"Data sync error for {code}: {ex}")
            if _broadcast_progress:
                _broadcast_progress({
                    "task_id": "data_sync",
                    "progress": progress,
                    "current": current_count,
                    "total": total_stocks,
                    "detail": f"同步失败 {code}: {ex}",
                    "status": "error",
                })

    if _broadcast_progress:
        _broadcast_progress({
            "task_id": "data_sync",
            "progress": 100,
            "current": total_stocks,
            "total": total_stocks,
            "detail": "数据同步完成",
            "status": "done",
        })


def _task_anomaly_detect():
    """定时异常检测任务"""
    from config import STOCKS
    from detectors.anomaly_detector import AnomalyDetector

    now = datetime.now()
    s = (now - timedelta(days=30)).strftime('%Y-%m-%d')
    e = now.strftime('%Y-%m-%d')
    total_stocks = len(STOCKS)
    current_count = 0

    detector = AnomalyDetector()
    for name, info in STOCKS.items():
        code = info['a_share']
        current_count += 1
        progress = int((current_count / total_stocks) * 100)
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "anomaly_detect",
                "progress": progress,
                "current": current_count,
                "total": total_stocks,
                "detail": f"正在检测 {code}...",
                "status": "running",
            })
        if not _cache:
            continue
        df = _cache.get_cached_kline(code, "K_DAY", s, e)
        if df.empty:
            continue
        anomalies = detector.detect_all(df, kline_type="K_DAY", code=code)
        if _broadcast_anomaly:
            for a in anomalies:
                _broadcast_anomaly(code, a)

    if _broadcast_progress:
        _broadcast_progress({
            "task_id": "anomaly_detect",
            "progress": 100,
            "current": total_stocks,
            "total": total_stocks,
            "detail": "异常检测完成",
            "status": "done",
        })


def _task_backtest():
    """定时策略回测任务"""
    from config import STOCKS
    from strategies.ma_strategy import backtest_ma_strategy

    for name, info in STOCKS.items():
        code = info['a_share']
        if not _cache:
            continue
        df = _cache.get_cached_kline(code, "K_DAY")
        if df.empty:
            continue
        try:
            result = backtest_ma_strategy(df, 10, 30, 'EMA')
            if _broadcast_backtest_result:
                _broadcast_backtest_result(code, result)
            _cache.save_backtest_result(
                strategy=result.get('strategy', ''),
                code=code, kline_type='K_DAY',
                total_trades=result.get('total_trades', 0),
                win_trades=result.get('win_trades', 0),
                win_rate=result.get('win_rate', 0),
                total_return=result.get('total_return', 0),
                max_drawdown=result.get('max_drawdown', 0),
                sharpe_ratio=result.get('sharpe_ratio', 0),
                params='{"fast":10,"slow":30,"ma_type":"EMA"}',
            )
        except Exception as ex:
            logger.error(f"Backtest error for {code}: {ex}")


# 任务函数映射
_TASK_FUNC_MAP = {
    'data_sync': _task_data_sync,
    'anomaly_detect': _task_anomaly_detect,
    'backtest': _task_backtest,
}


# ============================================================
# /api/ws/status
# ============================================================

@router.get("/ws/status", summary="WebSocket 连接状态")
@handle_api_exceptions
async def api_ws_status():
    """WebSocket 连接状态"""
    return api_success({"connected_clients": _get_ws_client_count()})


# ============================================================
# /api/scheduler/tasks
# ============================================================

@router.get("/scheduler/tasks", summary="列出所有调度任务")
@handle_api_exceptions
async def api_scheduler_tasks():
    """列出所有调度任务"""
    if not _scheduler:
        return api_success({"tasks": []})
    return api_success({"tasks": _scheduler.list_tasks()})


# ============================================================
# /api/scheduler/start
# ============================================================

@router.post("/scheduler/start", summary="启动调度器")
@handle_api_exceptions
async def api_scheduler_start():
    """启动调度器"""
    if not _scheduler:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "scheduler not initialized")
    _scheduler.start()
    return api_success({"status": "started"})


# ============================================================
# /api/scheduler/stop
# ============================================================

@router.post("/scheduler/stop", summary="停止调度器")
@handle_api_exceptions
async def api_scheduler_stop():
    """停止调度器"""
    if not _scheduler:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "scheduler not initialized")
    _scheduler.stop()
    return api_success({"status": "stopped"})


# ============================================================
# /api/scheduler/task
# ============================================================

@router.post("/scheduler/task", summary="添加定时任务")
@handle_api_exceptions
async def api_scheduler_add_task(payload: dict = Body(default_factory=dict)):
    """添加定时任务"""
    if not _scheduler:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "scheduler not initialized")

    task_id = payload.get('task_id')
    task_type = payload.get('task_type', 'interval')
    if not task_id:
        return api_error(ApiErrorCode.INVALID_PARAMS, "task_id is required")

    func_name = payload.get('func', task_id)
    func = _TASK_FUNC_MAP.get(func_name)
    if not func:
        return api_error(ApiErrorCode.VALIDATION_ERROR, f"未知任务函数: {func_name}")

    if task_type == 'interval':
        interval = payload.get('interval_seconds', 3600)
        _scheduler.add_interval_task(task_id, func, interval)
    elif task_type == 'daily':
        hour = payload.get('hour', 9)
        minute = payload.get('minute', 30)
        _scheduler.add_daily_task(task_id, func, hour, minute)
    else:
        return api_error(ApiErrorCode.VALIDATION_ERROR, f"未知任务类型: {task_type}")

    return api_success({"status": "added", "task_id": task_id})


# ============================================================
# /api/scheduler/task/{task_id}
# ============================================================

@router.delete("/scheduler/task/{task_id}", summary="删除调度任务")
@handle_api_exceptions
async def api_scheduler_remove_task(task_id: str):
    """删除调度任务"""
    if not _scheduler:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "scheduler not initialized")
    ok = _scheduler.remove_task(task_id)
    if ok:
        return api_success({"status": "removed", "task_id": task_id})
    return api_error(ApiErrorCode.DATA_NOT_FOUND, "任务不存在")
