"""futu-api 限流器（v3.5 提取）

职责：单一职责 — 30s/60 次令牌桶限流。

设计原则（v3.5 严格 DDD 重构）：
- 独立组件，不混入 FutuClient
- 线程安全（threading.Lock）
- 用 time.monotonic()（不受系统时钟影响）
- 用 deque 自动清理窗口外时间戳

官方限制（API_LIMITS.md）：
- 限频规则：30 秒内最多 n 次，第 1 次和第 n+1 次的间隔需大于 30 秒
- 批量操作注意：循环调用受限频接口时必须 time.sleep 间隔

调用方应在调用 futu 接口前调 acquire()，超限会自动 sleep 等待最老请求出窗。
"""
from __future__ import annotations

import logging
import threading
import time
from collections import deque
from typing import Deque

logger = logging.getLogger(__name__)


class FutuRateLimiter:
    """futu-api 令牌桶限流器（30s/60 次）

    v3.5：原 FutuClient._bucket_calls 全局 mutable dict 改为独立类。
    """

    def __init__(self, window_seconds: float = 30.0, max_calls: int = 60):
        self._window = window_seconds
        self._max = max_calls
        self._calls: Deque[float] = deque()
        self._lock = threading.Lock()

    def acquire(self) -> None:
        """获取令牌；超限则 sleep 等待最老请求出窗（不返 ERROR）"""
        with self._lock:
            now = time.monotonic()
            # 清理窗口外的旧时间戳
            while self._calls and (now - self._calls[0]) >= self._window:
                self._calls.popleft()
            # 已用满 → sleep 等最老请求出窗
            if len(self._calls) >= self._max:
                sleep_s = self._window - (now - self._calls[0]) + 0.05
                if sleep_s > 0:
                    logger.info(
                        f"futu 限流：{self._window:.0f}s 已用满 {self._max} 次，"
                        f"sleep {sleep_s:.2f}s 等最老请求出窗"
                    )
                    time.sleep(sleep_s)
                    # 重新清理
                    now = time.monotonic()
                    while self._calls and (now - self._calls[0]) >= self._window:
                        self._calls.popleft()
            # 记录本次
            self._calls.append(now)
