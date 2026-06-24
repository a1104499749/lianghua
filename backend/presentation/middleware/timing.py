"""请求耗时中间件（纯 ASGI 版本）

记录请求处理耗时，回写 X-Process-Time 头（毫秒）。
纯 ASGI 实现：不继承 BaseHTTPMiddleware，避免 7 个中间对象/请求的开销。
"""
from __future__ import annotations

import logging
import time

from starlette.types import ASGIApp, Receive, Scope, Send

logger = logging.getLogger(__name__)
_PROCESS_TIME_HEADER = b"x-process-time"


class TimingMiddleware:
    """耗时中间件：记录 + 回写 X-Process-Time（毫秒）"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        start = time.perf_counter()
        method = scope.get("method", "")
        path = scope.get("path", "")

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                elapsed_str = f"{elapsed_ms:.2f}ms".encode("latin-1")
                message["headers"] = [*message["headers"], (_PROCESS_TIME_HEADER, elapsed_str)]
                if elapsed_ms > 1000:
                    req_id = scope.get("state", {}).get("request_id", "-")
                    logger.warning("slow request: %s %s %.2fms (req_id=%s)", method, path, elapsed_ms, req_id)
            await send(message)

        await self.app(scope, receive, send_wrapper)


__all__ = ["TimingMiddleware"]
