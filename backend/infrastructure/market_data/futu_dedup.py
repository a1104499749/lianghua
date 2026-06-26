"""futu-api 调用去重（v3.5 提取，v3.9 修复 adjust 维度）

职责：单一职责 — 5 分钟内 (code, kline_type, adjust) 重复请求去重。

设计原则（v3.5 严格 DDD 重构）：
- 独立组件，不混入 FutuRepository
- 线程安全（threading.Lock）
- LRU 淘汰（OrderedDict + max_entries）
- 用 time.monotonic()（不受系统时钟影响）

v3.9 修复：dedup key 增加 adjust 维度。原设计 key=(code, kline_type) 不区分
复权类型，导致"先拉 QFQ 再请求 NONE"时 NONE 被误判为"最近已 fetch"而直接
返回空 DataFrame（因子计算等待 K 线超时的根因之一）。

官方限制（API_LIMITS.md）：
- 历史 K 线额度：30 天内每请求 1 只股票占用 1 个额度，相同股票不重复计
- → 不同 adjust 属于同一只股票的额外拉取，不重复占用额度，因此按
  (code, kline_type, adjust) 粒度去重在配额上是安全的。
"""
from __future__ import annotations

import threading
import time
from collections import OrderedDict
from typing import Tuple, Optional

_KlineKey = Tuple[str, str, str]  # (code, kline_type, adjust)


class FutuDedup:
    """futu-api 调用去重（5 分钟 TTL + LRU 淘汰）

    v3.5：原 FutuMarketDataRepository._recent_fetches 类级 mutable dict
    改为独立类，逻辑更清晰 + 线程安全 + 内存可控。
    v3.9：key 增加 adjust 参数，修复跨 adjust 误判问题。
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

    @staticmethod
    def _normalize_adjust(adjust: Optional[str]) -> str:
        if adjust is None:
            return "NONE"
        return adjust.upper()

    def is_recent(self, code: str, kline_type: str, adjust: Optional[str] = None) -> bool:
        """(code, kline_type, adjust) 是否在 TTL 内已 fetch 过"""
        key = (code, kline_type, self._normalize_adjust(adjust))
        with self._lock:
            ts = self._entries.get(key)
            if ts is None:
                return False
            if time.monotonic() - ts > self._ttl:
                self._entries.pop(key, None)
                return False
            return True

    def mark(self, code: str, kline_type: str, adjust: Optional[str] = None) -> None:
        """标记 (code, kline_type, adjust) 已成功 fetch（5 分钟内不再调 futu）"""
        key = (code, kline_type, self._normalize_adjust(adjust))
        with self._lock:
            if key in self._entries:
                self._entries.move_to_end(key)
            self._entries[key] = time.monotonic()
            while len(self._entries) > self._max:
                self._entries.popitem(last=False)

    def clear(self) -> None:
        """清空缓存（测试用）"""
        with self._lock:
            self._entries.clear()

    def invalidate(self, code: str, kline_type: str) -> int:
        """失效指定 (code, kline_type) 所有 adjust 的 dedup 标记。

        当缓存被 clear_kline 清空时调用，确保后续 get_kline 能重新回源，
        而不会被陈旧的 dedup 标记阻止。

        Returns:
            被清除的条目数
        """
        prefix = (code, kline_type)
        with self._lock:
            keys_to_remove = [k for k in self._entries if k[0] == code and k[1] == kline_type]
            for k in keys_to_remove:
                self._entries.pop(k, None)
            return len(keys_to_remove)
