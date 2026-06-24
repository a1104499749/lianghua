"""请求 ID 中间件（纯 ASGI 版本）

为每个请求注入 X-Request-ID（缺失时自动生成），便于日志追踪。
纯 ASGI 实现：不继承 BaseHTTPMiddleware，避免 7 个中间对象/请求的开销。
"""
from __future__ import annotations

import uuid

from starlette.types import ASGIApp, Receive, Scope, Send

_REQUEST_ID_HEADER = b"x-request-id"


class RequestIdMiddleware:
    """请求 ID 中间件：注入 + 回写 X-Request-ID"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # 从请求头提取 request_id，缺失时生成
        req_id = None
        for name, value in scope.get("headers", []):
            if name == _REQUEST_ID_HEADER:
                req_id = value.decode("latin-1")
                break
        if not req_id:
            req_id = uuid.uuid4().hex[:16]

        # 挂到 scope["state"] 供下游使用（兼容 FastAPI request.state.request_id）
        if "state" not in scope:
            scope["state"] = {}
        scope["state"]["request_id"] = req_id

        req_id_bytes = req_id.encode("latin-1")

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                message["headers"] = [*message["headers"], (_REQUEST_ID_HEADER, req_id_bytes)]
            await send(message)

        await self.app(scope, receive, send_wrapper)


__all__ = ["RequestIdMiddleware"]
