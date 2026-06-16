"""
shared.infrastructure — DDD 共享基础设施层。

按 V2 架构调整：所有跨域复用的基础设施代码放这里。
- caching: diskcache 抽象（kline/factor/trade 三个 cache 实例）
- logging: loguru 封装 + stdlib logging 桥接
- retry: tenacity 重试装饰器（futu/network/db）
- env: dotenv 加载
- database: SQLite + DuckDB 双库引擎（DuckDB 不可用时回退 SQLite）
"""
from .caching import (
    kline_cache,
    factor_cache,
    trade_cache,
    get_cache_stats,
    clear_all_caches,
    CACHE_DIR,
)
from .logging import logger, init_logging, InterceptHandler
from .retry import futu_retry, network_retry, db_retry, FUTU_RETRY_EXCEPTIONS, DB_RETRY_EXCEPTIONS
from .env import get_env, load_env
from .database import AnalyticsDB, get_analytics_db
from .scheduler import TaskScheduler, TaskConfig, scheduler

__all__ = [
    # caching
    "kline_cache",
    "factor_cache",
    "trade_cache",
    "get_cache_stats",
    "clear_all_caches",
    "CACHE_DIR",
    # logging
    "logger",
    "init_logging",
    "InterceptHandler",
    # retry
    "futu_retry",
    "network_retry",
    "db_retry",
    "FUTU_RETRY_EXCEPTIONS",
    "DB_RETRY_EXCEPTIONS",
    # env
    "get_env",
    "load_env",
    # database
    "AnalyticsDB",
    "get_analytics_db",
    # scheduler
    "TaskScheduler",
    "TaskConfig",
    "scheduler",
]
