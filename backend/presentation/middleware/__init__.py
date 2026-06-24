"""
presentation/middleware/ —— 全局中间件（v2 DDD）

- error_handler: 全局异常 → {code, data, message}
- request_id: X-Request-ID 注入与回写
- timing: X-Process-Time 回写 + 慢请求告警
- kline_coalesce: v3.7 L3 防御 — K 线拉线同 key 50ms 合并
"""
from .error_handler import ErrorHandlingMiddleware
from .request_id import RequestIdMiddleware
from .timing import TimingMiddleware
from .kline_coalesce import KlineCoalesceMiddleware

__all__ = [
    "ErrorHandlingMiddleware",
    "RequestIdMiddleware",
    "TimingMiddleware",
    "KlineCoalesceMiddleware",
]
