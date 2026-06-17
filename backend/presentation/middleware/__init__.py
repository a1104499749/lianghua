"""
presentation/middleware/ —— 全局中间件（v2 DDD）

- error_handler: 全局异常 → {code, data, message}
- request_id: X-Request-ID 注入与回写
- timing: X-Process-Time 回写 + 慢请求告警
"""
from .error_handler import ErrorHandlingMiddleware
from .request_id import RequestIdMiddleware
from .timing import TimingMiddleware

__all__ = [
    "ErrorHandlingMiddleware",
    "RequestIdMiddleware",
    "TimingMiddleware",
]
