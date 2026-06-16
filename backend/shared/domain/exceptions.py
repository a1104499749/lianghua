"""
shared.domain.exceptions — DDD 共享领域异常。

按 V2 架构调整：统一所有自定义异常，便于 FastAPI 全局处理器捕获。
- DomainError: 所有领域异常基类
- ResourceNotFound: 资源不存在（对应 ApiErrorCode.NOT_FOUND=3001）
- ValidationFailed: 校验失败（对应 INVALID_PARAMS=2001）
- ExternalServiceError: 外部服务失败（对应 FUTU_API_ERROR=6001）
- DatabaseError: 数据库错误（对应 DATABASE_ERROR=1004）
- BusinessRuleViolation: 业务规则违反（对应 BUSINESS_ERROR=4001）
"""
from __future__ import annotations

from typing import Any, Optional


class DomainError(Exception):
    """所有领域异常的基类。"""

    code: int = 1001  # 默认 UNKNOWN
    error_code_name: str = "UNKNOWN"

    def __init__(self, message: str, *, details: Optional[dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "error": self.error_code_name,
            "message": self.message,
            "details": self.details,
        }


class ResourceNotFound(DomainError):
    """资源不存在。"""

    code = 3001
    error_code_name = "NOT_FOUND"


class StockNotFound(ResourceNotFound):
    """股票不存在。"""

    code = 3002
    error_code_name = "STOCK_NOT_FOUND"


class ValidationFailed(DomainError):
    """参数/数据校验失败。"""

    code = 2001
    error_code_name = "INVALID_PARAMS"


class ExternalServiceError(DomainError):
    """外部服务（futu/网络）失败。"""

    code = 6001
    error_code_name = "FUTU_API_ERROR"


class DatabaseError(DomainError):
    """数据库错误。"""

    code = 1004
    error_code_name = "DATABASE_ERROR"


class BusinessRuleViolation(DomainError):
    """业务规则违反。"""

    code = 4001
    error_code_name = "BUSINESS_ERROR"


class TaskAlreadyRunning(BusinessRuleViolation):
    """任务已在运行。"""

    code = 4002
    error_code_name = "TASK_ALREADY_RUNNING"


class Unauthorized(DomainError):
    """未授权。"""

    code = 5001
    error_code_name = "UNAUTHORIZED"


__all__ = [
    "DomainError",
    "ResourceNotFound",
    "StockNotFound",
    "ValidationFailed",
    "ExternalServiceError",
    "DatabaseError",
    "BusinessRuleViolation",
    "TaskAlreadyRunning",
    "Unauthorized",
]
