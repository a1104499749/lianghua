"""缓存管理器接口与实现。

四级缓存架构：
- L1：进程内 LRU（纳秒级，MB 容量）
- L2：diskcache（微秒级，GB 容量）— 复用 shared/infrastructure/caching.py
- L3：SQLite/DuckDB（毫秒级，TB 容量）— 复用现有 kline_cache/factor_results 表
- L4：富途 OpenD（百毫秒~秒级）— 由 Provider 负责回源

缓存管理器只管 L1/L2，L3 由 Repository 实现负责，L4 由 Provider 负责。
统一 get/set/invalidate 接口，支持级联失效。
"""
from __future__ import annotations

import logging
import threading
from collections import OrderedDict
from enum import IntEnum
from typing import Any, Optional, Protocol

logger = logging.getLogger(__name__)


class CacheLevel(IntEnum):
    """缓存层级。"""

    L1_MEMORY = 1   # 进程内 LRU
    L2_DISK = 2     # diskcache
    L3_STORAGE = 3  # SQLite/DuckDB（由 Repository 管，不在 CacheManager 内）
    L4_SOURCE = 4   # 富途 OpenD（由 Provider 管）


class CacheManager(Protocol):
    """缓存管理器接口。"""

    def get(self, key: str) -> Optional[Any]:
        """读取缓存（L1 → L2）"""
        ...

    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> None:
        """写入缓存（L1 + L2）"""
        ...

    def invalidate(self, key: str, cascade: bool = False) -> int:
        """失效缓存。cascade=True 时失效下游（需下游关系注册）"""
        ...

    def get_hit_rate(self, level: Optional[CacheLevel] = None) -> float:
        """获取命中率"""
        ...

    def register_cascade(
        self, upstream_key: str, downstream_keys: list[str]
    ) -> None:
        """注册级联失效关系"""
        ...


class _LRUCache:
    """线程安全的 LRU 内存缓存。"""

    def __init__(self, max_size: int = 200) -> None:
        self._data: OrderedDict[str, Any] = OrderedDict()
        self._max_size = max_size
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            if key not in self._data:
                return None
            self._data.move_to_end(key)
            return self._data[key]

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            if key in self._data:
                self._data.move_to_end(key)
            self._data[key] = value
            while len(self._data) > self._max_size:
                self._data.popitem(last=False)

    def remove(self, key: str) -> bool:
        with self._lock:
            if key in self._data:
                self._data.pop(key)
                return True
            return False

    def clear(self) -> int:
        with self._lock:
            count = len(self._data)
            self._data.clear()
            return count

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)


class CacheManagerImpl:
    """缓存管理器实现。

    L1 用 _LRUCache，L2 复用 shared/infrastructure/caching.py 的 diskcache。
    """

    def __init__(
        self,
        l1_size: int = 200,
        l2_cache: Optional[Any] = None,
    ) -> None:
        self._l1 = _LRUCache(max_size=l1_size)
        self._l2 = l2_cache  # diskcache 实例（延迟注入）
        self._cascade_map: dict[str, list[str]] = {}
        self._lock = threading.Lock()
        # 命中统计
        self._hits = {CacheLevel.L1_MEMORY: 0, CacheLevel.L2_DISK: 0}
        self._misses = 0

    def set_l2(self, l2_cache: Any) -> None:
        """注入 L2 diskcache 实例。"""
        self._l2 = l2_cache

    def get(self, key: str) -> Optional[Any]:
        # L1
        value = self._l1.get(key)
        if value is not None:
            self._hits[CacheLevel.L1_MEMORY] += 1
            return value

        # L2
        if self._l2 is not None:
            try:
                value = self._l2.get(key)
                if value is not None:
                    self._hits[CacheLevel.L2_DISK] += 1
                    # 回填 L1
                    self._l1.set(key, value)
                    return value
            except Exception as e:  # noqa: BLE001
                logger.debug("[cache] L2 读取失败: %s", e)

        self._misses += 1
        return None

    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> None:
        self._l1.set(key, value)
        if self._l2 is not None:
            try:
                if ttl is not None:
                    self._l2.set(key, value, expire=ttl)
                else:
                    self._l2.set(key, value)
            except Exception as e:  # noqa: BLE001
                logger.debug("[cache] L2 写入失败: %s", e)

    def invalidate(self, key: str, cascade: bool = False) -> int:
        count = 0
        if self._l1.remove(key):
            count += 1
        if self._l2 is not None:
            try:
                if self._l2.delete(key):
                    count += 1
            except Exception as e:  # noqa: BLE001
                logger.debug("[cache] L2 失效失败 key=%s: %s", key, e)

        if cascade:
            with self._lock:
                downstream = self._cascade_map.get(key, [])
            for dk in downstream:
                count += self.invalidate(dk, cascade=True)

        return count

    def get_hit_rate(self, level: Optional[CacheLevel] = None) -> float:
        if level == CacheLevel.L1_MEMORY:
            total = self._hits[CacheLevel.L1_MEMORY] + self._misses
            return self._hits[CacheLevel.L1_MEMORY] / total if total > 0 else 0.0
        if level == CacheLevel.L2_DISK:
            total = self._hits[CacheLevel.L2_DISK] + self._misses
            return self._hits[CacheLevel.L2_DISK] / total if total > 0 else 0.0
        # 整体
        total_hits = sum(self._hits.values())
        total = total_hits + self._misses
        return total_hits / total if total > 0 else 0.0

    def register_cascade(
        self, upstream_key: str, downstream_keys: list[str]
    ) -> None:
        with self._lock:
            self._cascade_map.setdefault(upstream_key, []).extend(
                downstream_keys
            )

    def reset_stats(self) -> None:
        self._hits = {CacheLevel.L1_MEMORY: 0, CacheLevel.L2_DISK: 0}
        self._misses = 0
