"""
loguru 封装 + stdlib logging 桥接（DDD 共享基础设施层）。

特性：
1. 默认输出到 stderr（彩色，按级别着色）
2. 文件输出到 data/logs/，按 100MB 滚动，保留 30 天
3. 通过 InterceptHandler 把 stdlib logging.getLogger() 的输出
   桥接到 loguru，使现有 13 个 core/*.py 的 stdlib logger 无需修改

调用：
    from shared.infrastructure.logging import logger
    logger.info("xxx")
    logger.bind(user="alice").info("用户登录")   # 上下文
    logger.exception("崩溃了")                  # 自动 traceback
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import loguru  # noqa: F401  显式 import 避免被 alias 遮蔽

# 路径解析：backend/shared/infrastructure/logging.py → 根目录 data/logs/
_ROOT = Path(__file__).resolve().parents[3]
LOG_DIR = _ROOT / "data" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

# 全局标记，避免重复初始化
_INITIALIZED = False

# stdlib 级别到 loguru 级别的映射
_STDLIB_TO_LOGURU = {
    logging.CRITICAL: "CRITICAL",
    logging.ERROR: "ERROR",
    logging.WARNING: "WARNING",
    logging.INFO: "INFO",
    logging.DEBUG: "DEBUG",
    logging.NOTSET: "DEBUG",
}


class InterceptHandler(logging.Handler):
    """把 stdlib logging 的记录转发给 loguru。"""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level = _STDLIB_TO_LOGURU.get(record.levelno, "INFO")
            # 用 loguru 自己的 depth 参数避免重复计入 stack frame
            loguru.logger.opt(depth=6, exception=record.exc_info).log(
                level, record.getMessage()
            )
        except Exception:  # noqa: BLE001 — 日志器自身永远不能抛异常
            self.handleError(record)


def init_logging(level: str = "INFO") -> None:
    """初始化 loguru 输出 + 接管 stdlib logging。

    应在 start.py 启动早期调用一次。
    重复调用安全（幂等）。
    """
    global _INITIALIZED
    if _INITIALIZED:
        return

    # 1. 移除 loguru 默认 handler
    loguru.logger.remove()

    # 2. stderr 彩色输出（开发期友好）
    loguru.logger.add(
        sys.stderr,
        level=level,
        colorize=True,
        format=(
            "<green>{time:HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        ),
        backtrace=True,
        diagnose=False,  # 关闭 diagnose 避免泄漏变量值（商业交付）
    )

    # 3. 文件输出（按天滚动 + 100MB 大小兜底）
    loguru.logger.add(
        LOG_DIR / "app_{time:YYYY-MM-DD}.log",
        rotation="100 MB",
        retention="30 days",
        level="DEBUG",
        encoding="utf-8",
        enqueue=True,  # 异步写入，进程崩溃也不丢日志
        backtrace=True,
        diagnose=False,
    )

    # 4. 把 stdlib logging 桥接到 loguru
    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)

    # 5. 静默特定 noisy logger
    for noisy in ("futu", "urllib3", "asyncio"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    _INITIALIZED = True


# 提供对外的 logger 别名（业务代码用这个）
logger = loguru.logger

# 重要：模块 import 时即自动初始化，让 stdlib logging 立即被桥接
# 这意味着 13 个 core/*.py 的 stdlib logger 也会走 loguru 格式
init_logging(level=os.getenv("LOG_LEVEL", "INFO"))
