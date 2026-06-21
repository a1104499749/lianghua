"""futu-api 调用去重（v3.5 提取）

职责：单一职责 — 5 分钟内 (code, kline_type) 重复请求去重。

设计原则（v3.5 严格 DDD 重构）：
- 独立组件，不混入 FutuRepository
- 线程安全（threading.Lock）
- LRU 淘汰（OrderedDict + max_entries）
- 用 time.monotonic()（不受系统时钟影响）

官方限制（API_LIMITS.md）：
- 历史 K 线额度：30 天内每请求 1 只股票占用 1 个额度，相同股票不重复计
- → 5 分钟去重比官方 30 天更激进，节省 quota + 避免限流
- 同一股票不同周期的 K 线只占 1 个额度 → 5 分钟去重同样按 (code, kline_type) 粒度
"""
from __future__ import annotations

import threading
import time
from collections import OrderedDict
from typing import Tuple

# 类型别名
_KlineKey = Tuple[str, str]  # (code, kline_type)


class FutuDedup:
    """futu-api 调用去重（5 分钟 TTL + LRU 淘汰）

    v3.5：原 FutuMarketDataRepository._recent_fetches 类级 mutable dict
    改为独立类，逻辑更清晰 + 线程安全 + 内存可控。
    """

    def __init__(self, ttl_seconds: float = 300.0, max_entries: int = 10000):
        """Args:
            ttl_seconds: 去重 TTL（默认 5 分钟）
            max_entries: 最大缓存条目数（LRU 淘汰，默认 10000 ≈ 5 年数据量级）
        """
        self._ttl = ttl_seconds
        self._max = max_entries
        self._entries: "OrderedDict[_KlineKey, float]" = OrderedDict()
        self._lock = threading.Lock()

    def is_recent(self, code: str, kline_type: str) -> bool:
        """(code, kline_type) 是否在 TTL 内已 fetch 过"""
        key = (code, kline_type)
        with self._lock:
            ts = self._entries.get(key)
            if ts is None:
                return False
            if time.monotonic() - ts > self._ttl:
                self._entries.pop(key, None)
                return False
            return True

    def mark(self, code: str, kline_type: str) -> None:
        """标记 (code, kline_type) 已成功 fetch（5 分钟内不再调 futu）"""
        key = (code, kline_type)
        with self._lock:
            # LRU：移到末尾
            if key in self._entries:
                self._entries.move_to_end(key)
            self._entries[key] = time.monotonic()
            # 超过 max_entries 淘汰最早的
            while len(self._entries) > self._max:
                self._entries.popitem(last=False)

    def clear(self) -> None:
        """清空缓存（测试用）"""
        with self._lock:
            self._entries.clear()
