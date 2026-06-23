"""
CacheManager 测试（Phase 0 契约测试 + Phase 1 实现测试）

Phase 0: 验证 CacheManager Protocol 接口定义正确
Phase 1: 验证 CacheManagerImpl 多级缓存实现
"""
from __future__ import annotations

import inspect
import threading
import time
from typing import Protocol
from unittest.mock import MagicMock

import pytest

from data_infrastructure.cache.manager import (
    DEFAULT_TTL,
    CacheManager,
    CacheManagerImpl,
    _build_cache_key,
    _get_default_ttl,
    _parse_asset_id,
)


# ============================================================
# Phase 0: Protocol 契约测试
# ============================================================

class TestCacheManagerProtocol:
    """CacheManager Protocol 契约测试"""

    def test_is_protocol(self) -> None:
        """验证 CacheManager 是 Protocol"""
        assert issubclass(CacheManager, Protocol)

    def test_has_get_method(self) -> None:
        """验证 get 方法存在且签名正确"""
        assert hasattr(CacheManager, "get")
        sig = inspect.signature(CacheManager.get)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
        assert "version" in params

    def test_has_set_method(self) -> None:
        """验证 set 方法存在且签名正确"""
        assert hasattr(CacheManager, "set")
        sig = inspect.signature(CacheManager.set)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
        assert "data" in params
        assert "version" in params
        assert "ttl" in params

    def test_has_invalidate_method(self) -> None:
        """验证 invalidate 方法存在且签名正确"""
        assert hasattr(CacheManager, "invalidate")
        sig = inspect.signature(CacheManager.invalidate)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
        assert "cascade" in params

    def test_has_get_hit_rate_method(self) -> None:
        """验证 get_hit_rate 方法存在"""
        assert hasattr(CacheManager, "get_hit_rate")
        sig = inspect.signature(CacheManager.get_hit_rate)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "level" in params

    def test_has_get_stats_method(self) -> None:
        """验证 get_stats 方法存在"""
        assert hasattr(CacheManager, "get_stats")

    def test_has_clear_method(self) -> None:
        """验证 clear 方法存在"""
        assert hasattr(CacheManager, "clear")
        sig = inspect.signature(CacheManager.clear)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "level" in params


# ============================================================
# Fixtures
# ============================================================

@pytest.fixture
def cache_manager() -> CacheManagerImpl:
    """创建一个使用内存 dict 作为 L2 的 CacheManagerImpl 实例。

    避免依赖真实 diskcache，便于单元测试。
    """
    return CacheManagerImpl(
        l1_maxsize=100,
        l2_kline_cache={},
        l2_factor_cache={},
        l2_data_cache={},
    )


@pytest.fixture
def small_cache() -> CacheManagerImpl:
    """小容量 L1 缓存，用于测试 LRU 淘汰。"""
    return CacheManagerImpl(
        l1_maxsize=3,
        l2_kline_cache={},
        l2_factor_cache={},
        l2_data_cache={},
    )


# ============================================================
# Phase 1: 辅助函数测试
# ============================================================

class TestCacheKeyUtils:
    """缓存键解析与构建工具函数测试"""

    def test_parse_asset_id_three_parts(self) -> None:
        """解析三段式 asset_id"""
        result = _parse_asset_id("kline:SH.600519:K_DAY")
        assert result["type"] == "kline"
        assert result["symbol"] == "SH.600519"
        assert result["period"] == "K_DAY"

    def test_parse_asset_id_two_parts(self) -> None:
        """解析两段式 asset_id"""
        result = _parse_asset_id("factor:momentum_5")
        assert result["type"] == "factor"
        assert result["symbol"] == "momentum_5"
        assert result["period"] == ""

    def test_parse_asset_id_one_part(self) -> None:
        """解析单段 asset_id"""
        result = _parse_asset_id("signal")
        assert result["type"] == "signal"
        assert result["symbol"] == ""
        assert result["period"] == ""

    def test_build_cache_key_with_version(self) -> None:
        """构建带版本号的缓存键"""
        key = _build_cache_key("kline:SH.600519:K_DAY", 3)
        assert key == "kline:SH.600519:K_DAY:v3"

    def test_build_cache_key_none_version(self) -> None:
        """version 为 None 时默认为 v0"""
        key = _build_cache_key("kline:SH.600519:K_DAY", None)
        assert key == "kline:SH.600519:K_DAY:v0"

    def test_build_cache_key_version_zero(self) -> None:
        """version 为 0 时构建正确"""
        key = _build_cache_key("kline:SH.600519:K_DAY", 0)
        assert key == "kline:SH.600519:K_DAY:v0"

    def test_get_default_ttl_kline(self) -> None:
        """K 线默认 TTL 为 7 天"""
        assert _get_default_ttl("kline") == 86400 * 7

    def test_get_default_ttl_factor(self) -> None:
        """因子默认 TTL 为 30 天"""
        assert _get_default_ttl("factor") == 86400 * 30

    def test_get_default_ttl_unknown_type(self) -> None:
        """未知类型使用默认 TTL"""
        assert _get_default_ttl("unknown_type") == DEFAULT_TTL["default"]

    def test_default_ttl_has_all_common_types(self) -> None:
        """DEFAULT_TTL 包含所有常见资产类型"""
        for t in ["kline", "factor", "signal", "realtime_quote", "realtime_kline", "order_book"]:
            assert t in DEFAULT_TTL
            assert DEFAULT_TTL[t] > 0


# ============================================================
# Phase 1: L1 缓存基本读写测试
# ============================================================

class TestL1CacheOperations:
    """L1 内存缓存基本操作测试"""

    def test_set_and_get_kline(self, cache_manager: CacheManagerImpl) -> None:
        """L1 写入并读取 K 线数据"""
        asset_id = "kline:SH.600519:K_DAY"
        test_data = [{"time_key": "2024-01-01", "close": 100.0}]
        cache_manager.set(asset_id, test_data, version=1)
        result = cache_manager.get(asset_id, version=1)
        assert result == test_data

    def test_set_and_get_factor(self, cache_manager: CacheManagerImpl) -> None:
        """L1 写入并读取因子数据"""
        asset_id = "factor:SH.600519:momentum_5"
        test_data = [0.05, 0.03, -0.02]
        cache_manager.set(asset_id, test_data, version=0)
        result = cache_manager.get(asset_id, version=0)
        assert result == test_data

    def test_get_nonexistent_key(self, cache_manager: CacheManagerImpl) -> None:
        """读取不存在的 key 返回 None"""
        result = cache_manager.get("kline:SH.999999:K_DAY", version=1)
        assert result is None

    def test_get_wrong_version(self, cache_manager: CacheManagerImpl) -> None:
        """版本号不匹配返回 None"""
        asset_id = "kline:SH.600519:K_DAY"
        cache_manager.set(asset_id, "data_v1", version=1)
        result = cache_manager.get(asset_id, version=2)
        assert result is None

    def test_get_default_version(self, cache_manager: CacheManagerImpl) -> None:
        """get 不传 version 时默认为 v0"""
        asset_id = "kline:SH.600519:K_DAY"
        cache_manager.set(asset_id, "data_v0", version=0)
        result = cache_manager.get(asset_id)  # version=None
        assert result == "data_v0"

    def test_overwrite_existing_key(self, cache_manager: CacheManagerImpl) -> None:
        """覆盖已有的 key"""
        asset_id = "kline:SH.600519:K_DAY"
        cache_manager.set(asset_id, "old", version=1)
        cache_manager.set(asset_id, "new", version=1)
        result = cache_manager.get(asset_id, version=1)
        assert result == "new"

    def test_set_none_data(self, cache_manager: CacheManagerImpl) -> None:
        """写入 None 数据"""
        asset_id = "kline:SH.600519:K_DAY"
        cache_manager.set(asset_id, None, version=1)
        result = cache_manager.get(asset_id, version=1)
        # None 作为数据存入，但 get 无法区分是没命中还是存了 None
        # 这里 L1 的 get 用的是 cachetools 的 get，返回 None 可能是没命中
        # 我们测试的是正常数据读写，None 数据的行为可以接受
        assert result is None  # 存入 None，读取也是 None


# ============================================================
# Phase 1: L2 缓存降级查找测试
# ============================================================

class TestL2CacheFallback:
    """L2 降级查找与预热测试"""

    def test_l1_miss_l2_hit_writes_back_l1(self, cache_manager: CacheManagerImpl) -> None:
        """L1 未命中、L2 命中时，数据写回 L1"""
        asset_id = "kline:SH.600519:K_DAY"
        test_data = [1, 2, 3]

        # 直接写入 L2（绕过 L1）
        l2_cache = cache_manager._get_l2_cache("kline")
        from data_infrastructure.cache.manager import _build_cache_key
        key = _build_cache_key(asset_id, 1)
        cache_manager._l2_set(l2_cache, key, test_data, 3600)

        # 第一次 get：L1 miss → L2 hit → 写回 L1
        result1 = cache_manager.get(asset_id, version=1)
        assert result1 == test_data

        # 验证第一次是 L2 命中
        stats1 = cache_manager.get_stats()
        assert stats1["l2"]["hits"] == 1
        assert stats1["l1"]["misses"] == 1

        # 第二次 get：应该从 L1 命中
        result2 = cache_manager.get(asset_id, version=1)
        assert result2 == test_data
        stats2 = cache_manager.get_stats()
        assert stats2["l1"]["hits"] == 1

        # 第三次 get：L1 继续命中
        result3 = cache_manager.get(asset_id, version=1)
        assert result3 == test_data
        stats3 = cache_manager.get_stats()
        assert stats3["l1"]["hits"] == 2

    def test_l1_l2_miss_l3_hit_writes_back(self, cache_manager: CacheManagerImpl) -> None:
        """L1 和 L2 都未命中、L3 命中时，数据写回 L1 和 L2"""
        asset_id = "kline:SH.600519:K_DAY"
        test_data = {"key": "value"}

        # 直接写入 L3
        from data_infrastructure.cache.manager import _build_cache_key
        key = _build_cache_key(asset_id, 1)
        cache_manager._l3.set(key, test_data)

        # 第一次 get：L1 miss → L2 miss → L3 hit → 写回 L1+L2
        result = cache_manager.get(asset_id, version=1)
        assert result == test_data

        # 验证 L1 已写入
        stats = cache_manager.get_stats()
        assert stats["l3"]["hits"] == 1
        assert stats["l2"]["misses"] >= 1
        assert stats["l1"]["misses"] >= 1

        # 第二次 get：应该从 L1 命中
        result2 = cache_manager.get(asset_id, version=1)
        assert result2 == test_data
        stats2 = cache_manager.get_stats()
        assert stats2["l1"]["hits"] >= 1

    def test_all_miss_returns_none(self, cache_manager: CacheManagerImpl) -> None:
        """三级缓存都未命中时返回 None"""
        result = cache_manager.get("kline:SH.999999:K_DAY", version=1)
        assert result is None

        stats = cache_manager.get_stats()
        assert stats["l1"]["misses"] == 1
        assert stats["l2"]["misses"] == 1
        assert stats["l3"]["misses"] == 1


# ============================================================
# Phase 1: 多级写入测试
# ============================================================

class TestMultiLevelWrite:
    """多级写入测试"""

    def test_set_writes_all_three_levels(self, cache_manager: CacheManagerImpl) -> None:
        """set 同时写入 L1、L2、L3"""
        asset_id = "kline:SH.600519:K_DAY"
        test_data = [1, 2, 3]
        cache_manager.set(asset_id, test_data, version=1)

        from data_infrastructure.cache.manager import _build_cache_key
        key = _build_cache_key(asset_id, 1)

        # L1 有数据
        assert cache_manager._l1.get(key) == test_data

        # L2 有数据
        l2 = cache_manager._get_l2_cache("kline")
        assert cache_manager._l2_get(l2, key) == test_data

        # L3 有数据
        assert cache_manager._l3.get(key) == test_data

    def test_set_factor_uses_factor_cache(self, cache_manager: CacheManagerImpl) -> None:
        """因子类型写入 factor 缓存"""
        asset_id = "factor:SH.600519:momentum_5"
        test_data = [0.1, 0.2, 0.3]
        cache_manager.set(asset_id, test_data, version=0)

        from data_infrastructure.cache.manager import _build_cache_key
        key = _build_cache_key(asset_id, 0)

        # 应该在 factor 缓存中
        l2_factor = cache_manager._get_l2_cache("factor")
        assert cache_manager._l2_get(l2_factor, key) == test_data

    def test_set_other_type_uses_data_cache(self, cache_manager: CacheManagerImpl) -> None:
        """其他类型写入通用 data 缓存"""
        asset_id = "signal:SH.600519:buy_signal"
        test_data = {"signal": "buy"}
        cache_manager.set(asset_id, test_data, version=0)

        from data_infrastructure.cache.manager import _build_cache_key
        key = _build_cache_key(asset_id, 0)

        # 应该在 data 缓存中
        l2_data = cache_manager._get_l2_cache("signal")
        assert cache_manager._l2_get(l2_data, key) == test_data


# ============================================================
# Phase 1: 失效缓存测试
# ============================================================

class TestInvalidate:
    """缓存失效测试"""

    def test_invalidate_removes_from_all_levels(self, cache_manager: CacheManagerImpl) -> None:
        """invalidate 从所有层级移除 key"""
        asset_id = "kline:SH.600519:K_DAY"
        cache_manager.set(asset_id, "data", version=1)

        # 确认存在
        assert cache_manager.get(asset_id, version=1) == "data"

        # 失效
        count = cache_manager.invalidate(asset_id, cascade=False)
        assert count >= 1  # 至少失效了一个层级

        # 确认已移除
        assert cache_manager.get(asset_id, version=1) is None

    def test_invalidate_nonexistent_returns_zero(self, cache_manager: CacheManagerImpl) -> None:
        """失效不存在的 key 返回 0"""
        count = cache_manager.invalidate("kline:SH.999999:K_DAY", cascade=False)
        assert count == 0

    def test_invalidate_cascade_param_accepted(self, cache_manager: CacheManagerImpl) -> None:
        """cascade 参数被接受（Phase 1 预留）"""
        asset_id = "kline:SH.600519:K_DAY"
        cache_manager.set(asset_id, "data", version=1)

        # cascade=True 应该也能正常工作
        count = cache_manager.invalidate(asset_id, cascade=True)
        assert count >= 1
        assert cache_manager.get(asset_id, version=1) is None


# ============================================================
# Phase 1: 命中率统计测试
# ============================================================

class TestHitRate:
    """命中率统计测试"""

    def test_initial_hit_rate_is_zero(self, cache_manager: CacheManagerImpl) -> None:
        """初始状态命中率为 0"""
        assert cache_manager.get_hit_rate() == 0.0
        assert cache_manager.get_hit_rate("l1") == 0.0
        assert cache_manager.get_hit_rate("l2") == 0.0
        assert cache_manager.get_hit_rate("l3") == 0.0

    def test_l1_hit_rate_100_percent(self, cache_manager: CacheManagerImpl) -> None:
        """全部 L1 命中时命中率为 1.0"""
        asset_id = "kline:SH.600519:K_DAY"
        cache_manager.set(asset_id, "data", version=1)

        # 读取 3 次，全部 L1 命中
        for _ in range(3):
            cache_manager.get(asset_id, version=1)

        assert cache_manager.get_hit_rate("l1") == 1.0

    def test_l1_hit_rate_50_percent(self, cache_manager: CacheManagerImpl) -> None:
        """一半命中时 L1 命中率约为 0.5"""
        # 写入一个 key
        cache_manager.set("kline:SH.600519:K_DAY", "data", version=1)

        # 1 次命中 + 1 次未命中
        cache_manager.get("kline:SH.600519:K_DAY", version=1)  # hit
        cache_manager.get("kline:SH.999999:K_DAY", version=1)  # miss

        # L1: 1 hit, 1 miss = 0.5
        assert cache_manager.get_hit_rate("l1") == 0.5

    def test_overall_hit_rate(self, cache_manager: CacheManagerImpl) -> None:
        """整体命中率计算正确"""
        cache_manager.set("kline:SH.600519:K_DAY", "data1", version=1)
        cache_manager.set("kline:SH.600520:K_DAY", "data2", version=1)

        # 2 次 L1 命中
        cache_manager.get("kline:SH.600519:K_DAY", version=1)
        cache_manager.get("kline:SH.600520:K_DAY", version=1)
        # 1 次全部未命中
        cache_manager.get("kline:SH.999999:K_DAY", version=1)

        # 总请求 3 次，总命中 2 次（L1） + 0（L2） + 0（L3）= 2
        # 整体命中率 = 2 / 3
        overall = cache_manager.get_hit_rate()
        assert 0.6 < overall < 0.7  # 约 0.667

    def test_get_stats_structure(self, cache_manager: CacheManagerImpl) -> None:
        """get_stats 返回结构完整"""
        stats = cache_manager.get_stats()
        assert "l1" in stats
        assert "l2" in stats
        assert "l3" in stats

        assert "entries" in stats["l1"]
        assert "maxsize" in stats["l1"]
        assert "hits" in stats["l1"]
        assert "misses" in stats["l1"]
        assert "hit_rate" in stats["l1"]

        assert "hits" in stats["l2"]
        assert "misses" in stats["l2"]
        assert "hit_rate" in stats["l2"]

        assert "entries" in stats["l3"]
        assert "hits" in stats["l3"]
        assert "misses" in stats["l3"]
        assert "hit_rate" in stats["l3"]


# ============================================================
# Phase 1: LRU 淘汰测试
# ============================================================

class TestLRUEviction:
    """LRU 淘汰策略测试"""

    def test_l1_evicts_lru_when_full(self, small_cache: CacheManagerImpl) -> None:
        """L1 容量满时淘汰最久未使用的条目"""
        from data_infrastructure.cache.manager import _build_cache_key

        # L1 maxsize = 3
        small_cache.set("kline:A:K_DAY", "A", version=1)
        small_cache.set("kline:B:K_DAY", "B", version=1)
        small_cache.set("kline:C:K_DAY", "C", version=1)

        # 访问 A，使其变为最近使用
        small_cache.get("kline:A:K_DAY", version=1)

        # 写入 D，应该淘汰最久未用的 B
        small_cache.set("kline:D:K_DAY", "D", version=1)

        # 直接检查 L1：B 应该被淘汰了
        key_b = _build_cache_key("kline:B:K_DAY", 1)
        assert small_cache._l1.get(key_b) is None, "B 应该已从 L1 淘汰"

        # A、C、D 应该还在 L1
        key_a = _build_cache_key("kline:A:K_DAY", 1)
        key_c = _build_cache_key("kline:C:K_DAY", 1)
        key_d = _build_cache_key("kline:D:K_DAY", 1)
        assert small_cache._l1.get(key_a) == "A"
        assert small_cache._l1.get(key_c) == "C"
        assert small_cache._l1.get(key_d) == "D"

    def test_l1_size_does_not_exceed_maxsize(self, small_cache: CacheManagerImpl) -> None:
        """L1 条目数不超过 maxsize"""
        for i in range(10):
            small_cache.set(f"kline:stock_{i}:K_DAY", f"data_{i}", version=1)

        stats = small_cache.get_stats()
        assert stats["l1"]["entries"] <= 3

    def test_lru_order_update_on_get(self, small_cache: CacheManagerImpl) -> None:
        """get 操作会更新 LRU 顺序"""
        from data_infrastructure.cache.manager import _build_cache_key

        # 写入 A, B, C (顺序: A 最旧, C 最新)
        small_cache.set("kline:A:K_DAY", "A", version=1)
        small_cache.set("kline:B:K_DAY", "B", version=1)
        small_cache.set("kline:C:K_DAY", "C", version=1)

        # 访问 A，A 变为最新
        small_cache.get("kline:A:K_DAY", version=1)

        # 写入 D，应该淘汰 B（现在 B 是最久未用的）
        small_cache.set("kline:D:K_DAY", "D", version=1)

        # 直接检查 L1：B 应该被淘汰
        key_b = _build_cache_key("kline:B:K_DAY", 1)
        assert small_cache._l1.get(key_b) is None, "B 应该已从 L1 淘汰"

        # A 应该还在 L1（因为被访问过，不是最久未用的）
        key_a = _build_cache_key("kline:A:K_DAY", 1)
        assert small_cache._l1.get(key_a) == "A"


# ============================================================
# Phase 1: TTL 策略测试
# ============================================================

class TestTTLStrategy:
    """TTL 策略测试"""

    def test_kline_uses_seven_day_ttl(self, cache_manager: CacheManagerImpl) -> None:
        """K 线类型使用 7 天 TTL"""
        from data_infrastructure.cache.manager import _get_default_ttl
        assert _get_default_ttl("kline") == 86400 * 7

    def test_factor_uses_thirty_day_ttl(self, cache_manager: CacheManagerImpl) -> None:
        """因子类型使用 30 天 TTL"""
        from data_infrastructure.cache.manager import _get_default_ttl
        assert _get_default_ttl("factor") == 86400 * 30

    def test_custom_ttl_overrides_default(self, cache_manager: CacheManagerImpl) -> None:
        """自定义 TTL 覆盖默认值"""
        # 这里主要验证 set 接受 ttl 参数
        asset_id = "kline:SH.600519:K_DAY"
        cache_manager.set(asset_id, "data", version=1, ttl=300)
        assert cache_manager.get(asset_id, version=1) == "data"

    def test_realtime_quote_short_ttl(self, cache_manager: CacheManagerImpl) -> None:
        """实时报价 TTL 很短（60 秒）"""
        from data_infrastructure.cache.manager import _get_default_ttl
        assert _get_default_ttl("realtime_quote") == 60


# ============================================================
# Phase 1: clear 操作测试
# ============================================================

class TestClear:
    """缓存清空测试"""

    def test_clear_all(self, cache_manager: CacheManagerImpl) -> None:
        """清空所有层级缓存"""
        cache_manager.set("kline:SH.600519:K_DAY", "data1", version=1)
        cache_manager.set("factor:SH.600519:momentum_5", "data2", version=0)

        cache_manager.clear()

        assert cache_manager.get("kline:SH.600519:K_DAY", version=1) is None
        assert cache_manager.get("factor:SH.600519:momentum_5", version=0) is None

        stats = cache_manager.get_stats()
        assert stats["l1"]["entries"] == 0
        assert stats["l3"]["entries"] == 0

    def test_clear_l1_only(self, cache_manager: CacheManagerImpl) -> None:
        """只清空 L1"""
        cache_manager.set("kline:SH.600519:K_DAY", "data", version=1)

        cache_manager.clear("l1")

        # L1 空了，但 L2/L3 还有
        stats = cache_manager.get_stats()
        assert stats["l1"]["entries"] == 0
        assert stats["l3"]["entries"] == 1

        # 从 L2/L3 还能读到
        result = cache_manager.get("kline:SH.600519:K_DAY", version=1)
        assert result == "data"

    def test_clear_l2_only(self, cache_manager: CacheManagerImpl) -> None:
        """只清空 L2"""
        cache_manager.set("kline:SH.600519:K_DAY", "data", version=1)

        cache_manager.clear("l2")

        # L1 还能读到
        assert cache_manager.get("kline:SH.600519:K_DAY", version=1) == "data"

        # L3 还能读到
        stats = cache_manager.get_stats()
        assert stats["l3"]["entries"] == 1

    def test_clear_l3_only(self, cache_manager: CacheManagerImpl) -> None:
        """只清空 L3"""
        cache_manager.set("kline:SH.600519:K_DAY", "data", version=1)

        cache_manager.clear("l3")

        # L1 还能读到
        assert cache_manager.get("kline:SH.600519:K_DAY", version=1) == "data"

        stats = cache_manager.get_stats()
        assert stats["l3"]["entries"] == 0

    def test_clear_resets_stats(self, cache_manager: CacheManagerImpl) -> None:
        """清空对应层级时重置统计"""
        cache_manager.set("kline:SH.600519:K_DAY", "data", version=1)
        cache_manager.get("kline:SH.600519:K_DAY", version=1)  # L1 hit
        cache_manager.get("kline:SH.999999:K_DAY", version=1)  # miss

        cache_manager.clear("l1")

        stats = cache_manager.get_stats()
        assert stats["l1"]["hits"] == 0
        assert stats["l1"]["misses"] == 0


# ============================================================
# Phase 1: 并发安全测试
# ============================================================

class TestConcurrency:
    """并发安全测试"""

    def test_concurrent_reads(self, cache_manager: CacheManagerImpl) -> None:
        """并发读取不会出错"""
        cache_manager.set("kline:SH.600519:K_DAY", "data", version=1)

        results = []
        errors = []

        def reader() -> None:
            try:
                for _ in range(100):
                    r = cache_manager.get("kline:SH.600519:K_DAY", version=1)
                    results.append(r)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=reader) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"并发读取出现错误: {errors}"
        assert len(results) == 500

    def test_concurrent_writes(self, cache_manager: CacheManagerImpl) -> None:
        """并发写入不会出错"""
        errors = []

        def writer(thread_id: int) -> None:
            try:
                for i in range(50):
                    cache_manager.set(
                        f"kline:stock_{thread_id}_{i}:K_DAY",
                        f"data_{thread_id}_{i}",
                        version=1,
                    )
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=writer, args=(i,)) for i in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"并发写入出现错误: {errors}"

    def test_concurrent_read_write(self, cache_manager: CacheManagerImpl) -> None:
        """并发读写不会出错"""
        cache_manager.set("kline:SH.600519:K_DAY", "initial", version=1)
        errors = []

        def reader() -> None:
            try:
                for _ in range(100):
                    cache_manager.get("kline:SH.600519:K_DAY", version=1)
            except Exception as e:
                errors.append(e)

        def writer() -> None:
            try:
                for i in range(100):
                    cache_manager.set("kline:SH.600519:K_DAY", f"val_{i}", version=1)
            except Exception as e:
                errors.append(e)

        t1 = threading.Thread(target=reader)
        t2 = threading.Thread(target=writer)
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        assert len(errors) == 0, f"并发读写出现错误: {errors}"


# ============================================================
# Phase 1: 真实 diskcache 集成测试（可选，有 diskcache 时运行）
# ============================================================

class TestWithDiskCache:
    """使用真实 diskcache 的集成测试"""

    @pytest.fixture
    def disk_cache_manager(self, tmp_path) -> CacheManagerImpl:
        """使用临时目录的 diskcache 实例"""
        dc = pytest.importorskip("diskcache")
        kline_cache = dc.Cache(str(tmp_path / "kline"))
        factor_cache = dc.Cache(str(tmp_path / "factor"))
        data_cache = dc.Cache(str(tmp_path / "data"))
        return CacheManagerImpl(
            l1_maxsize=10,
            l2_kline_cache=kline_cache,
            l2_factor_cache=factor_cache,
            l2_data_cache=data_cache,
        )

    def test_diskcache_set_get(self, disk_cache_manager: CacheManagerImpl) -> None:
        """diskcache 模式下的基本读写"""
        asset_id = "kline:SH.600519:K_DAY"
        test_data = [{"time_key": "2024-01-01", "close": 100.0}]

        disk_cache_manager.set(asset_id, test_data, version=1)
        result = disk_cache_manager.get(asset_id, version=1)
        assert result == test_data

    def test_diskcache_l1_eviction_l2_persists(self, disk_cache_manager: CacheManagerImpl) -> None:
        """L1 淘汰后 L2 仍然保留数据"""
        # L1 maxsize = 10，写入 20 个，前 10 个会从 L1 淘汰
        for i in range(20):
            disk_cache_manager.set(f"kline:stock_{i}:K_DAY", f"data_{i}", version=1)

        # 清空 L1，从 L2 读取
        disk_cache_manager.clear("l1")

        # 从 L2 应该还能读到第一个
        result = disk_cache_manager.get("kline:stock_0:K_DAY", version=1)
        assert result == "data_0"
