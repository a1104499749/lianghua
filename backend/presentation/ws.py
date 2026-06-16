"""
WebSocket 实时推送模块（FastAPI 版）

替代原 flask_sock 实现，提供：
- 分析进度推送
- 异常事件实时告警
- 回测状态更新
- 预警事件推送
- 因子系统事件信号推送

FastAPI 原生 WebSocket 实现：使用 starlette/fastapi 的 WebSocket。
广播函数保持同步可调用（与原版一致），但内部使用线程安全队列。
"""
import asyncio
import json
import logging
import threading
from typing import Any, Optional

try:
    import numpy as np
except ImportError:
    np = None

logger = logging.getLogger(__name__)

# WebSocket 连接管理 - 使用锁保护并发访问
_ws_clients = set()
_ws_lock = threading.Lock()


def _to_json_safe(obj):
    """转换 numpy 类型为 Python 原生类型"""
    if np is not None and isinstance(obj, np.ndarray):
        return obj.tolist()
    if np is not None and isinstance(obj, (np.bool_,)):
        return bool(obj)
    if np is not None and isinstance(obj, (np.integer,)):
        return int(obj)
    if np is not None and isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, dict):
        return {k: _to_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_json_safe(i) for i in obj]
    return obj


def get_client_count():
    """获取当前连接数"""
    with _ws_lock:
        return len(_ws_clients)


async def register(websocket):
    """注册新的 WebSocket 连接（async）"""
    await websocket.accept()
    with _ws_lock:
        _ws_clients.add(websocket)
    logger.info(f"WebSocket client connected. Total: {len(_ws_clients)}")


async def unregister(websocket):
    """注销 WebSocket 连接（async）"""
    with _ws_lock:
        _ws_clients.discard(websocket)
    logger.info(f"WebSocket client removed. Total: {len(_ws_clients)}")


def broadcast(message: dict):
    """向所有连接的客户端广播消息（线程安全）"""
    dead = []
    # 拷贝一份避免长时间持锁
    with _ws_lock:
        clients = list(_ws_clients)

    # 先转换 numpy 类型，再序列化
    safe_message = _to_json_safe(message)
    payload = json.dumps(safe_message, ensure_ascii=False)

    # 收集死连接
    loop = None
    for ws in clients:
        try:
            if loop is None:
                try:
                    loop = asyncio.get_event_loop()
                    if loop.is_closed():
                        loop = None
                except RuntimeError:
                    loop = None
            if loop and loop.is_running():
                # 在事件循环中推送
                future = asyncio.run_coroutine_threadsafe(ws.send_text(payload), loop)
                try:
                    future.result(timeout=1.0)
                except Exception:
                    dead.append(ws)
            else:
                # 同步上下文：尝试直接发送（FastAPI 拒绝同步 send_text）
                # 在线程池中运行异步发送
                try:
                    asyncio.run(ws.send_text(payload))
                except Exception:
                    dead.append(ws)
        except Exception:
            dead.append(ws)

    if dead:
        with _ws_lock:
            for ws in dead:
                _ws_clients.discard(ws)
        logger.debug(f"Cleaned {len(dead)} dead WebSocket connections")


def broadcast_progress(data):
    """推送任务进度（data 必须为 dict）"""
    if not isinstance(data, dict):
        logger.warning(f"broadcast_progress expected dict, got {type(data).__name__}: {data!r}")
        data = {"task_id": str(data), "progress": 0, "status": "unknown", "detail": ""}
    broadcast({
        "type": "progress",
        "task_id": data.get("task_id", ""),
        "progress": data.get("progress", 0),
        "current": data.get("current", 0),
        "total": data.get("total", 0),
        "status": data.get("status", ""),
        "detail": data.get("detail", ""),
    })


def broadcast_anomaly(code: str, anomaly: dict):
    """推送异常事件"""
    broadcast({
        "type": "anomaly",
        "code": code,
        "data": anomaly,
    })


def broadcast_backtest_result(code: str, result: dict):
    """推送回测结果"""
    broadcast({
        "type": "backtest_result",
        "code": code,
        "data": result,
    })


def broadcast_alert(code: str, rule_name: str, rule_id: str,
                    trigger_data: dict, trigger_time: str = ""):
    """推送预警触发事件"""
    broadcast({
        "type": "alert",
        "code": code,
        "rule_name": rule_name,
        "rule_id": rule_id,
        "trigger_data": trigger_data,
        "trigger_time": trigger_time,
    })


def broadcast_signal_alert(
    code: str,
    name: str,
    kline_type: str,
    feature_id: str,
    sub_type: str,
    direction: int,
    params: dict,
    time_key: str,
    price: float,
    factor_value: dict,
    evaluations: dict,
):
    """推送因子系统事件信号 (signal_alert 格式，对齐实操手册 §7.5)"""
    broadcast({
        "type": "signal_alert",
        "data": {
            "code": code,
            "name": name,
            "kline_type": kline_type,
            "feature_id": feature_id,
            "sub_type": sub_type,
            "direction": direction,
            "params": params or {},
            "time_key": time_key,
            "price": price,
            "factor_value": factor_value or {},
            "evaluations": evaluations or {},
        },
    })


def broadcast_event_detected(
    code: str,
    name: str,
    kline_type: str,
    event_row: dict,
    evaluations: Optional[dict] = None,
):
    """推送事件检测结果（事件行直接转）"""
    broadcast_signal_alert(
        code=code,
        name=name,
        kline_type=kline_type,
        feature_id=event_row.get("feature_id", ""),
        sub_type=event_row.get("sub_type", ""),
        direction=int(event_row.get("direction", 0) or 0),
        params={},
        time_key=str(event_row.get("time_key", "")),
        price=float(event_row.get("trigger_price", 0) or 0),
        factor_value=event_row.get("factor_values", {}) or {},
        evaluations=evaluations or {},
    )


# ============================================================
# FastAPI 路由（由 main.py 引入）
# ============================================================

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

ws_router = APIRouter(tags=["websocket"])


@ws_router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 端点（替代 flask_sock 的 /ws）"""
    await register(websocket)
    try:
        while True:
            # 接收客户端消息（心跳等）
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                if msg.get('type') == 'ping':
                    await websocket.send_text(json.dumps({"type": "pong"}))
            except (json.JSONDecodeError, TypeError):
                logger.debug(f"Invalid WebSocket message: {data}")
    except WebSocketDisconnect:
        await unregister(websocket)
    except Exception as e:
        logger.debug(f"WebSocket error: {e}")
        await unregister(websocket)
