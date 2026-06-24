"""全局异常处理中间件（纯 ASGI 版本）

将未捕获异常统一转换为 {code, data, message} 响应格式。
纯 ASGI 实现：不继承 BaseHTTPMiddleware，避免 7 个中间对象/请求的开销。
"""
from __future__ import annotations

import json
import logging

from starlette.types import ASGIApp, Receive, Scope, Send

from shared.domain.exceptions import (
    DomainError,
    ResourceNotFound,
    ValidationFailed,
    ExternalServiceError,
    DatabaseError,
    BusinessRuleViolation,
)
from presentation.api.v1.api_utils import api_error, ApiErrorCode

logger = logging.getLogger(__name__)

# 领域异常 → API 错误码映射
_DOMAIN_ERROR_MAP = {
    ResourceNotFound: (ApiErrorCode.NOT_FOUND, 404),
    ValidationFailed: (ApiErrorCode.INVALID_PARAMS, 422),
    ExternalServiceError: (ApiErrorCode.EXTERNAL_SERVICE_ERROR, 502),
    DatabaseError: (ApiErrorCode.DATABASE_ERROR, 500),
    BusinessRuleViolation: (ApiErrorCode.BUSINESS_ERROR, 400),
}


class ErrorHandlingMiddleware:
    """全局异常处理中间件：领域异常 → JSON，未捕获异常 → 500"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        try:
            await self.app(scope, receive, send)
        except DomainError as e:
            code, status = _DOMAIN_ERROR_MAP.get(type(e), (ApiErrorCode.BUSINESS_ERROR, 400))
            logger.warning("domain error: %s (code=%s)", e, e.code)
            await self._send_error(send, status, code, str(e))
        except Exception as e:
            logger.exception("unhandled error: %s", e)
            await self._send_error(send, 500, ApiErrorCode.INTERNAL_ERROR, f"内部错误: {e}")

    @staticmethod
    async def _send_error(send: Send, status_code: int, error_code, message: str) -> None:
        """发送统一格式的错误响应"""
        payload = api_error(error_code, message)
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        await send({
            "type": "http.response.start",
            "status": status_code,
            "headers": [
                (b"content-type", b"application/json; charset=utf-8"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        })
        await send({"type": "http.response.body", "body": body, "more_body": False})


__all__ = ["ErrorHandlingMiddleware"]
