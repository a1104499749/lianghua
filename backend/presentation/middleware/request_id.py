"""
请求 ID 中间件（v2 DDD presentation/middleware/request_id.py）

为每个请求注入 X-Request-ID（缺失时自动生成），便于日志追踪。
"""
from __future__ import annotations

import uuid
from typing import Awaitable, Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

_REQUEST_ID_HEADER = "X-Request-ID"


class RequestIdMiddleware(BaseHTTPMiddleware):
    """请求 ID 中间件：注入 + 回写 X-Request-ID"""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        req_id = request.headers.get(_REQUEST_ID_HEADER) or uuid.uuid4().hex[:16]
        # 将 request_id 挂到 state 上，供日志/业务使用
        request.state.request_id = req_id
        response = await call_next(request)
        response.headers[_REQUEST_ID_HEADER] = req_id
        return response
