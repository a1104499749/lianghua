"""
全局异常处理中间件（v2 DDD presentation/middleware/error_handler.py）

将未捕获异常统一转换为 {code, data, message} 响应格式。
"""
from __future__ import annotations

import logging
import time
from typing import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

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


class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    """全局异常处理中间件：领域异常 → JSON，未捕获异常 → 500"""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        try:
            return await call_next(request)
        except DomainError as e:
            code, status = _DOMAIN_ERROR_MAP.get(type(e), (ApiErrorCode.BUSINESS_ERROR, 400))
            logger.warning("domain error: %s (code=%s)", e, e.code)
            return JSONResponse(
                status_code=status,
                content=api_error(code, str(e)),
            )
        except Exception as e:
            logger.exception("unhandled error: %s", e)
            return JSONResponse(
                status_code=500,
                content=api_error(ApiErrorCode.INTERNAL_ERROR, f"内部错误: {e}"),
            )
