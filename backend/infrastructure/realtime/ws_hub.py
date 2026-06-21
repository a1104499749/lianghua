"""实时推送基础设施（WebSocket Hub）

提供与 FastAPI / presentation 层完全解耦的：
- WebSocket 连接池
- 广播原语
- numpy 类型转换

被 presentation.api.ws_router 用于 register/unregister，
被 applications.realtime.broadcasters 用于发送消息。

设计原则
=========
- **模块级单例**：本项目是单进程，模块级状态可接受
- **线程安全**：所有读写都用 _ws_lock 保护
- **死连接自动清理**：send_text 失败时自动从连接池移除
- **零 FastAPI 依赖**：本文件不 import fastapi / starlette（保持纯基础设施）
"""
from __future__ import annotations

import asyncio
import json
import logging
import threading
from typing import Any, Set

logger = logging.getLogger(__name__)

# 尝试导入 numpy（用于 JSON 转换），失败则降级
try:
    import numpy as np
    _HAS_NUMPY = True
except ImportError:
    np = None  # type: ignore[assignment]
    _HAS_NUMPY = False


# ========== WebSocket 连接池（模块级单例） ==========

_ws_clients: Set[Any] = set()
_ws_lock = threading.Lock()


def _to_json_safe(obj: Any) -> Any:
    """递归转换 numpy 类型为 Python 原生类型（确保 json.dumps 可序列化）"""
    if _HAS_NUMPY:
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
    if isinstance(obj, dict):
        return {k: _to_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_json_safe(i) for i in obj]
    return obj


async def register(websocket: Any) -> None:
    """注册新的 WebSocket 连接（async）

    Args:
        websocket: FastAPI / starlette WebSocket 实例
    """
    await websocket.accept()
    with _ws_lock:
        _ws_clients.add(websocket)
    logger.info(f"WebSocket client connected. Total: {len(_ws_clients)}")


async def unregister(websocket: Any) -> None:
    """注销 WebSocket 连接（async）"""
    with _ws_lock:
        _ws_clients.discard(websocket)
    logger.info(f"WebSocket client removed. Total: {len(_ws_clients)}")


def get_client_count() -> int:
    """获取当前连接数"""
    with _ws_lock:
        return len(_ws_clients)


def broadcast(message: dict) -> None:
    """向所有连接的客户端广播消息（线程安全，**同步可调用**）

    工作原理：
    1. 在锁内拷贝一份连接列表（避免长时间持锁）
    2. 转换 numpy 类型
    3. 序列化 JSON
    4. 在 FastAPI 的 event loop 中异步发送（通过 run_coroutine_threadsafe）
    5. 失败的连接标记为 dead，下一轮统一清理

    Args:
        message: 任意 dict（payload），可含 numpy 类型（会自动转换）
    """
    dead = []
    with _ws_lock:
        clients = list(_ws_clients)

    safe_message = _to_json_safe(message)
    payload = json.dumps(safe_message, ensure_ascii=False)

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
