"""
请求耗时中间件（v2 DDD presentation/middleware/timing.py）

记录请求处理耗时，回写 X-Process-Time 头（毫秒）。
"""
from __future__ import annotations

import logging
import time
from typing import Awaitable, Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)
_PROCESS_TIME_HEADER = "X-Process-Time"


class TimingMiddleware(BaseHTTPMiddleware):
    """耗时中间件：记录 + 回写 X-Process-Time（毫秒）"""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        response.headers[_PROCESS_TIME_HEADER] = f"{elapsed_ms:.2f}ms"
        # 慢请求告警（> 1s）
        if elapsed_ms > 1000:
            logger.warning(
                "slow request: %s %s %.2fms (req_id=%s)",
                request.method, request.url.path, elapsed_ms,
                getattr(request.state, "request_id", "-"),
            )
        return response
