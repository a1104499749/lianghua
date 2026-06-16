"""
tenacity 重试装饰器集合。

按场景提供 3 个开箱即用的装饰器：
    futu_retry      — 富途 API 调用（ConnectionError / TimeoutError）
    network_retry   — 通用 HTTP/网络
    db_retry        — SQLite/DuckDB 偶发锁冲突

调用：
    from core.utils.retry import futu_retry

    @futu_retry()
    def get_quote(ctx, code):
        return ctx.get_market_snapshot([code])

    @futu_retry(max_attempts=5, max_wait=30)
    def place_order(...):
        ...
"""
from __future__ import annotations

import functools
from typing import Any, Callable, Tuple, Type, TypeVar

from tenacity import (
    Retrying,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
    wait_random_exponential,
    before_sleep_log,
)

from .logger import logger

F = TypeVar("F", bound=Callable[..., Any])

# 富途 API 常见的可重试异常
FUTU_RETRY_EXCEPTIONS: Tuple[Type[BaseException], ...] = (
    ConnectionError,
    TimeoutError,
    OSError,  # 网络层
)

# SQLite 偶发锁/IO 错误
DB_RETRY_EXCEPTIONS: Tuple[Type[BaseException], ...] = (
    ConnectionError,
    TimeoutError,
    OSError,
)


def futu_retry(
    max_attempts: int = 3,
    min_wait: float = 1.0,
    max_wait: float = 10.0,
):
    """富途 API 重试装饰器。

    策略：指数退避 + 随机抖动，最多 3 次。
    重试：ConnectionError / TimeoutError / OSError。
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            from tenacity import RetryError  # 延迟导入避免循环
            try:
                # 直接调用 Retrying（不能用 @retry 装饰器，否则 tenacity 1.x
                # 会要求异常类必须 raise 才能触发，懒调用方式更灵活）
                for attempt in Retrying(
                    stop=stop_after_attempt(max_attempts),
                    wait=wait_random_exponential(multiplier=min_wait, max=max_wait),
                    retry=retry_if_exception_type(FUTU_RETRY_EXCEPTIONS),
                    reraise=True,
                    before_sleep=lambda rs: logger.warning(
                        "富途 API 重试 #{} ({}), 等待 {}s 后重试: {}",
                        rs.attempt_number,
                        rs.outcome.exception().__class__.__name__,
                        rs.idle_for,
                        rs.fn.__name__ if hasattr(rs, "fn") else "?",
                    ),
                ):
                    with attempt:
                        return func(*args, **kwargs)
            except RetryError as e:
                logger.error("富途 API 重试 {} 次后仍失败: {}", max_attempts, e)
                raise
        return wrapper

    return decorator


def network_retry(
    max_attempts: int = 3,
    min_wait: float = 0.5,
    max_wait: float = 5.0,
):
    """通用网络重试装饰器。"""

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in Retrying(
                stop=stop_after_attempt(max_attempts),
                wait=wait_exponential(multiplier=min_wait, max=max_wait),
                retry=retry_if_exception_type((ConnectionError, TimeoutError)),
                reraise=True,
                before_sleep=lambda rs: logger.warning(
                    "网络重试 #{}/{} ({})",
                    rs.attempt_number,
                    max_attempts,
                    rs.outcome.exception().__class__.__name__,
                ),
            ):
                with attempt:
                    return func(*args, **kwargs)
        return wrapper

    return decorator


def db_retry(
    max_attempts: int = 3,
    min_wait: float = 0.1,
    max_wait: float = 2.0,
):
    """数据库锁/IO 偶发错误重试。"""

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in Retrying(
                stop=stop_after_attempt(max_attempts),
                wait=wait_exponential(multiplier=min_wait, max=max_wait),
                retry=retry_if_exception_type(DB_RETRY_EXCEPTIONS),
                reraise=True,
                before_sleep=lambda rs: logger.warning(
                    "DB 重试 #{}/{} ({})",
                    rs.attempt_number,
                    max_attempts,
                    rs.outcome.exception().__class__.__name__,
                ),
            ):
                with attempt:
                    return func(*args, **kwargs)
        return wrapper

    return decorator
