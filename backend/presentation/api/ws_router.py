"""WebSocket 路由（presentation/api/ws_router.py）

RFC-0001: 从 presentation/ws.py 迁出，仅保留 FastAPI 路由层职责
- 路由注册 (ws_router)
- WebSocket 端点 (/ws)
- 反向调用 infrastructure.realtime.ws_hub.register/unregister

被 presentation/main.py 通过 include_router 加载。
"""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from infrastructure.realtime.ws_hub import register, unregister

logger = logging.getLogger(__name__)

ws_router = APIRouter(tags=["websocket"])


@ws_router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 端点（替代 flask_sock 的 /ws）

    接收客户端心跳、广播各类业务事件。
    业务事件由 applications.realtime.broadcasters 通过 ws_hub.broadcast 发送，
    本路由只负责连接管理（register / unregister / 心跳处理）。
    """
    await register(websocket)
    try:
        while True:
            # 接收客户端消息（心跳等）
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                if msg.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
            except (json.JSONDecodeError, TypeError):
                logger.debug(f"Invalid WebSocket message: {data}")
    except WebSocketDisconnect:
        await unregister(websocket)
    except Exception as e:
        logger.debug(f"WebSocket error: {e}")
        await unregister(websocket)
