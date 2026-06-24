"""缓存管理器测试。"""
from __future__ import annotations

import pytest

from data_infrastructure.cache.manager import CacheLevel, CacheManagerImpl


class TestCacheManager:
    """缓存管理器测试。"""

    def test_l1_get_set(self) -> None:
        """L1 内存缓存读写。"""
        cm = CacheManagerImpl()
        cm.set("key1", "value1")
        assert cm.get("key1") == "value1"

    def test_l1_miss(self) -> None:
        """缓存未命中。"""
        cm = CacheManagerImpl()
        assert cm.get("nonexistent") is None

    def test_invalidate(self) -> None:
        """失效缓存。"""
        cm = CacheManagerImpl()
        cm.set("key1", "value1")
        count = cm.invalidate("key1")
        assert count >= 1
        assert cm.get("key1") is None

    def test_cascade_invalidate(self) -> None:
        """级联失效。"""
        cm = CacheManagerImpl()
        cm.set("kline:SH.600519", "data")
        cm.set("factor:SH.600519:rsi", "factor_data")
        cm.register_cascade("kline:SH.600519", ["factor:SH.600519:rsi"])

        count = cm.invalidate("kline:SH.600519", cascade=True)
        assert count >= 2
        assert cm.get("kline:SH.600519") is None
        assert cm.get("factor:SH.600519:rsi") is None

    def test_hit_rate(self) -> None:
        """命中率统计。"""
        cm = CacheManagerImpl()
        cm.set("key1", "value1")
        cm.get("key1")  # 命中
        cm.get("key2")  # 未命中

        rate = cm.get_hit_rate()
        assert 0 < rate < 1

    def test_l1_lru_eviction(self) -> None:
        """LRU 淘汰。"""
        cm = CacheManagerImpl(l1_size=3)
        cm.set("a", 1)
        cm.set("b", 2)
        cm.set("c", 3)
        cm.set("d", 4)  # 淘汰 a

        assert cm.get("a") is None
        assert cm.get("d") == 4
