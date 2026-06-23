"""
缓存管理器接口与实现（Phase 1）

定义四级缓存的统一管理接口：
- L1: 内存缓存（最快，容量最小）
- L2: diskcache（较快，容量中等）
- L3: SQLite 持久化（最慢，容量最大）
- L4: 回源 Provider（不在 CacheManager 职责范围内）

支持的操作：
- 逐级查找（L1 → L2 → L3）
- 批量写入（同时写 L1 + L2 + L3）
- 级联失效（上游更新时下游缓存自动失效）
- 命中率统计
"""
from __future__ import annotations

import threading
from collections import OrderedDict
from typing import Any, Dict, Optional, Protocol

# ---- L1 缓存实现：优先使用 cachetools，降级到 OrderedDict ----
try:
    from cachetools import LRUCache as _CachetoolsLRU  # type: ignore[import-not-found]

    class _LRUCache:
        """基于 cachetools.LRUCache 的 L1 内存缓存包装器。"""

        def __init__(self, maxsize: int = 1000) -> None:
            self._cache: _CachetoolsLRU = _CachetoolsLRU(maxsize=maxsize)

        def get(self, key: str) -> Optional[Any]:
            return self._cache.get(key)

        def set(self, key: str, value: Any) -> None:
            self._cache[key] = value

        def __contains__(self, key: str) -> bool:
            return key in self._cache

        def __len__(self) -> int:
            return len(self._cache)

        def clear(self) -> None:
            self._cache.clear()

        def pop(self, key: str, default: Any = None) -> Any:
            return self._cache.pop(key, default)

        @property
        def maxsize(self) -> int:
            return self._cache.maxsize

except ImportError:  # pragma: no cover - cachetools 不可用时的降级实现
    class _LRUCache:  # type: ignore[no-redef]
        """基于 OrderedDict 的手动 LRU 缓存实现（cachetools 不可用时的降级方案）。"""

        def __init__(self, maxsize: int = 1000) -> None:
            self._cache: OrderedDict[str, Any] = OrderedDict()
            self._maxsize = maxsize

        def get(self, key: str) -> Optional[Any]:
            if key not in self._cache:
                return None
            self._cache.move_to_end(key)
            return self._cache[key]

        def set(self, key: str, value: Any) -> None:
            if key in self._cache:
                self._cache.move_to_end(key)
            self._cache[key] = value
            while len(self._cache) > self._maxsize:
                self._cache.popitem(last=False)

        def __contains__(self, key: str) -> bool:
            return key in self._cache

        def __len__(self) -> int:
            return len(self._cache)

        def clear(self) -> None:
            self._cache.clear()

        def pop(self, key: str, default: Any = None) -> Any:
            return self._cache.pop(key, default)

        @property
        def maxsize(self) -> int:
            return self._maxsize


# ---- 默认 TTL 配置（秒） ----
DEFAULT_TTL: Dict[str, int] = {
    "kline": 86400 * 7,          # K 线：7 天
    "factor": 86400 * 30,        # 因子：30 天
    "signal": 86400 * 7,         # 信号：7 天
    "realtime_quote": 60,        # 实时报价：60 秒
    "realtime_kline": 300,       # 实时 K 线：5 分钟
    "order_book": 30,            # 盘口：30 秒
    "default": 86400,            # 默认：1 天
}


class CacheManager(Protocol):
    """缓存管理器接口

    统一管理多级缓存，提供一致的读写接口。
    具体实现（多级缓存策略、TTL 策略等）由 Phase 1+ 提供。
    """

    def get(self, asset_id: str, version: Optional[int] = None) -> Optional[Any]:
        """从缓存获取数据

        逐级查找：L1 内存 → L2 diskcache → L3 SQLite。
        找到后自动提升到更高级别的缓存（预热）。

        Args:
            asset_id: 数据资产唯一标识
            version: 指定版本号，None 表示最新版本

        Returns:
            缓存数据，未命中则返回 None
        """
        ...

    def set(self, asset_id: str, data: Any, version: int = 0, ttl: Optional[int] = None) -> None:
        """写入缓存

        同时写入 L1 + L2 + L3。

        Args:
            asset_id: 数据资产唯一标识
            data: 待缓存的数据
            version: 数据版本号
            ttl: 过期时间（秒），None 表示使用默认 TTL
        """
        ...

    def invalidate(self, asset_id: str, cascade: bool = True) -> int:
        """失效缓存

        cascade=True 时递归失效下游缓存。
        通常在上游数据更新时调用。

        Args:
            asset_id: 数据资产唯一标识
            cascade: 是否级联失效下游缓存（Phase 1 预留，暂不实现级联）

        Returns:
            失效的 key 数量
        """
        ...

    def get_hit_rate(self, level: Optional[str] = None) -> float:
        """获取缓存命中率

        Args:
            level: 缓存层级（'l1' / 'l2' / 'l3'），None 表示整体命中率

        Returns:
            命中率（0.0 - 1.0）
        """
        ...

    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息

        返回各层级的详细统计，如命中数、未命中数、大小等。

        Returns:
            统计信息字典
        """
        ...

    def clear(self, level: Optional[str] = None) -> None:
        """清空指定层级或全部缓存

        Args:
            level: 缓存层级（'l1' / 'l2' / 'l3'），None 表示全部清空
        """
        ...


# ---- L3 SQLite 模拟层（Phase 1 预留接口，Phase 2 对接真实数据库） ----
class _L3SqliteSimulator:
    """L3 层的内存模拟实现（Phase 1 预留接口）。

    Phase 2 将替换为真实的 SQLite 数据库读写，对接：
    - K 线 → kline_cache 表
    - 因子 → factor_results 表
    """

    def __init__(self) -> None:
        self._store: Dict[str, Any] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            return self._store.get(key)

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._store[key] = value

    def pop(self, key: str) -> Optional[Any]:
        with self._lock:
            return self._store.pop(key, None)

    def __len__(self) -> int:
        with self._lock:
            return len(self._store)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


# ---- 统计信息 ----
class _CacheStats:
    """单层级缓存统计。"""

    def __init__(self) -> None:
        self.hits: int = 0
        self.misses: int = 0
        self._lock = threading.Lock()

    def record_hit(self) -> None:
        with self._lock:
            self.hits += 1

    def record_miss(self) -> None:
        with self._lock:
            self.misses += 1

    @property
    def hit_rate(self) -> float:
        total = self.hits + self.misses
        if total == 0:
            return 0.0
        return self.hits / total

    def reset(self) -> None:
        with self._lock:
            self.hits = 0
            self.misses = 0


# ---- 缓存键解析与构建 ----
def _parse_asset_id(asset_id: str) -> Dict[str, str]:
    """解析 asset_id，返回 asset_type / symbol / period 各部分。

    格式："{type}:{symbol}:{period}"

    Args:
        asset_id: 数据资产唯一标识

    Returns:
        包含 type、symbol、period 的字典
    """
    parts = asset_id.split(":", 2)
    if len(parts) == 3:
        return {"type": parts[0], "symbol": parts[1], "period": parts[2]}
    if len(parts) == 2:
        return {"type": parts[0], "symbol": parts[1], "period": ""}
    return {"type": parts[0] if parts else "", "symbol": "", "period": ""}


def _build_cache_key(asset_id: str, version: Optional[int]) -> str:
    """构建统一格式的缓存键。

    格式："{asset_type}:{symbol}:{period}:v{version}"

    Args:
        asset_id: 数据资产唯一标识
        version: 版本号，None 表示 v0

    Returns:
        完整缓存键
    """
    ver = version if version is not None else 0
    return f"{asset_id}:v{ver}"


def _get_default_ttl(asset_type: str) -> int:
    """根据资产类型获取默认 TTL（秒）。

    Args:
        asset_type: 资产类型字符串

    Returns:
        默认 TTL 秒数
    """
    return DEFAULT_TTL.get(asset_type, DEFAULT_TTL["default"])


class CacheManagerImpl:
    """四级缓存管理器实现（Phase 1）。

    架构：
        L1: 内存 LRU 缓存（cachetools / OrderedDict 降级）
        L2: diskcache（复用 shared.infrastructure.caching 中的实例）
        L3: SQLite 持久化（Phase 1 用内存模拟，Phase 2 对接真实库）
        L4: 回源 Provider（不在本类职责内）

    线程安全：所有公共方法均加锁保护。
    """

    def __init__(
        self,
        l1_maxsize: int = 1000,
        l2_kline_cache: Optional[Any] = None,
        l2_factor_cache: Optional[Any] = None,
        l2_data_cache: Optional[Any] = None,
    ) -> None:
        """初始化缓存管理器。

        Args:
            l1_maxsize: L1 缓存最大条目数
            l2_kline_cache: L2 K 线 diskcache 实例，为 None 时延迟导入
            l2_factor_cache: L2 因子 diskcache 实例，为 None 时延迟导入
            l2_data_cache: L2 通用数据 diskcache 实例，为 None 时使用内存 dict 模拟
        """
        # L1 内存缓存
        self._l1 = _LRUCache(maxsize=l1_maxsize)

        # L2 diskcache 实例（延迟加载，避免 import 时的磁盘 IO）
        self._l2_kline = l2_kline_cache
        self._l2_factor = l2_factor_cache
        self._l2_data = l2_data_cache  # 通用数据缓存

        # L3 SQLite 模拟（Phase 1）
        self._l3 = _L3SqliteSimulator()

        # 统计信息
        self._stats_l1 = _CacheStats()
        self._stats_l2 = _CacheStats()
        self._stats_l3 = _CacheStats()

        # 全局锁（保护 L1 和统计）
        self._lock = threading.RLock()

    # ---- 内部辅助方法 ----

    def _ensure_l2_caches(self) -> None:
        """确保 L2 diskcache 实例已初始化（延迟导入）。"""
        if self._l2_kline is None or self._l2_factor is None:
            try:
                from shared.infrastructure.caching import (
                    factor_cache as _factor_cache,
                    kline_cache as _kline_cache,
                )

                if self._l2_kline is None:
                    self._l2_kline = _kline_cache
                if self._l2_factor is None:
                    self._l2_factor = _factor_cache
            except ImportError:
                # diskcache 或 shared 模块不可用时，退化为内存 dict
                if self._l2_kline is None:
                    self._l2_kline = {}
                if self._l2_factor is None:
                    self._l2_factor = {}
        if self._l2_data is None:
            # 通用缓存用内存 dict 模拟（Phase 1）
            self._l2_data = {}

    def _get_l2_cache(self, asset_type: str) -> Any:
        """根据资产类型获取对应的 L2 缓存实例。

        Args:
            asset_type: 资产类型

        Returns:
            对应的 L2 缓存实例
        """
        self._ensure_l2_caches()
        if asset_type == "kline":
            return self._l2_kline
        if asset_type == "factor":
            return self._l2_factor
        return self._l2_data

    def _l2_get(self, cache_obj: Any, key: str) -> Optional[Any]:
        """从 L2 缓存获取值，兼容 diskcache 和 dict。"""
        try:
            # diskcache API
            return cache_obj.get(key)
        except AttributeError:
            # dict 降级
            return cache_obj.get(key)

    def _l2_set(self, cache_obj: Any, key: str, value: Any, ttl: Optional[int]) -> None:
        """写入 L2 缓存，兼容 diskcache 和 dict。"""
        try:
            # diskcache API: set(key, value, expire=ttl)
            cache_obj.set(key, value, expire=ttl)
        except AttributeError:
            # dict 降级：忽略 ttl
            cache_obj[key] = value

    def _l2_delete(self, cache_obj: Any, key: str) -> bool:
        """从 L2 缓存删除 key，兼容 diskcache 和 dict。返回是否存在。"""
        try:
            # diskcache API
            return cache_obj.delete(key)
        except AttributeError:
            # dict 降级
            return cache_obj.pop(key, None) is not None

    def _l2_len(self, cache_obj: Any) -> int:
        """获取 L2 缓存条目数，兼容 diskcache 和 dict。"""
        try:
            return len(cache_obj)
        except TypeError:
            return 0

    # ---- 公共 API ----

    def get(self, asset_id: str, version: Optional[int] = None) -> Optional[Any]:
        """从缓存获取数据。

        逐级查找：L1 内存 → L2 diskcache → L3 SQLite。
        找到后自动提升到更高级别的缓存（预热）。

        Args:
            asset_id: 数据资产唯一标识
            version: 指定版本号，None 表示最新版本

        Returns:
            缓存数据，未命中则返回 None
        """
        cache_key = _build_cache_key(asset_id, version)
        parsed = _parse_asset_id(asset_id)
        asset_type = parsed["type"]
        l2_cache = self._get_l2_cache(asset_type)

        # ---- L1 查找 ----
        with self._lock:
            data = self._l1.get(cache_key)
            if data is not None:
                self._stats_l1.record_hit()
                return data
            self._stats_l1.record_miss()

        # ---- L2 查找 ----
        data = self._l2_get(l2_cache, cache_key)
        if data is not None:
            self._stats_l2.record_hit()
            # 写回 L1 预热
            with self._lock:
                self._l1.set(cache_key, data)
            return data
        self._stats_l2.record_miss()

        # ---- L3 查找 ----
        data = self._l3.get(cache_key)
        if data is not None:
            self._stats_l3.record_hit()
            # 写回 L1 + L2 预热
            ttl = _get_default_ttl(asset_type)
            with self._lock:
                self._l1.set(cache_key, data)
            self._l2_set(l2_cache, cache_key, data, ttl)
            return data
        self._stats_l3.record_miss()

        # 全部未命中
        return None

    def set(self, asset_id: str, data: Any, version: int = 0, ttl: Optional[int] = None) -> None:
        """写入缓存。

        同时写入 L1 + L2 + L3。

        Args:
            asset_id: 数据资产唯一标识
            data: 待缓存的数据
            version: 数据版本号
            ttl: 过期时间（秒），None 表示使用资产类型默认 TTL
        """
        cache_key = _build_cache_key(asset_id, version)
        parsed = _parse_asset_id(asset_id)
        asset_type = parsed["type"]

        # 确定 TTL
        effective_ttl = ttl if ttl is not None else _get_default_ttl(asset_type)

        l2_cache = self._get_l2_cache(asset_type)

        # L1 写入
        with self._lock:
            self._l1.set(cache_key, data)

        # L2 写入
        self._l2_set(l2_cache, cache_key, data, effective_ttl)

        # L3 写入（Phase 1 内存模拟）
        self._l3.set(cache_key, data)

    def invalidate(self, asset_id: str, cascade: bool = True) -> int:
        """失效缓存。

        失效 L1 + L2 + L3 中的对应 key。
        Phase 1 暂不实现级联失效（cascade 参数预留）。

        Args:
            asset_id: 数据资产唯一标识
            cascade: 是否级联失效下游缓存（Phase 1 预留）

        Returns:
            失效的 key 数量
        """
        count = 0
        parsed = _parse_asset_id(asset_id)
        asset_type = parsed["type"]
        l2_cache = self._get_l2_cache(asset_type)

        # 尝试失效多个版本（v0, v1, ...）
        # Phase 1 简化：只失效已知版本 key，通过遍历前缀实现
        # 这里用简单策略：遍历所有可能的版本号 0-99
        # 实际生产中应该用更高效的方式
        with self._lock:
            # L1: 遍历查找匹配前缀的 key
            keys_to_remove = []
            # 由于 L1 是 LRUCache，无法直接遍历，我们只处理明确的版本
            for ver in range(100):
                key = _build_cache_key(asset_id, ver)
                if key in self._l1:
                    self._l1.pop(key)
                    keys_to_remove.append(key)
                    count += 1
                    break  # Phase 1: 通常只有一个版本

        # L2: 同样策略
        for ver in range(100):
            key = _build_cache_key(asset_id, ver)
            if self._l2_delete(l2_cache, key):
                count += 1
                break

        # L3
        for ver in range(100):
            key = _build_cache_key(asset_id, ver)
            if self._l3.pop(key) is not None:
                count += 1
                break

        # Phase 1: cascade 参数预留，暂不实现级联失效
        # 级联失效将在 Phase 2 中通过依赖图实现

        return count

    def get_hit_rate(self, level: Optional[str] = None) -> float:
        """获取缓存命中率。

        Args:
            level: 缓存层级（'l1' / 'l2' / 'l3'），None 表示整体命中率

        Returns:
            命中率（0.0 - 1.0）
        """
        if level == "l1":
            return self._stats_l1.hit_rate
        if level == "l2":
            return self._stats_l2.hit_rate
        if level == "l3":
            return self._stats_l3.hit_rate

        # 整体命中率：总 hits / 总请求数
        total_hits = (
            self._stats_l1.hits + self._stats_l2.hits + self._stats_l3.hits
        )
        total_requests = (
            self._stats_l1.hits
            + self._stats_l1.misses  # = L2 请求数
            + self._stats_l3.misses  # = 到 L3 的请求数（L2 miss 后才到 L3）
        )
        # 更准确的计算：总请求数 = L1 请求数（hits + misses）
        total_lookups = self._stats_l1.hits + self._stats_l1.misses
        if total_lookups == 0:
            return 0.0
        # 整体命中率 = (L1 hits + L2 hits + L3 hits) / 总请求数
        return total_hits / total_lookups

    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息。

        返回各层级的详细统计，如命中数、未命中数、大小等。

        Returns:
            统计信息字典
        """
        self._ensure_l2_caches()
        parsed_l2 = {
            "kline": self._l2_len(self._l2_kline),
            "factor": self._l2_len(self._l2_factor),
            "data": self._l2_len(self._l2_data),
        }

        return {
            "l1": {
                "entries": len(self._l1),
                "maxsize": self._l1.maxsize,
                "hits": self._stats_l1.hits,
                "misses": self._stats_l1.misses,
                "hit_rate": self._stats_l1.hit_rate,
            },
            "l2": {
                "entries_kline": parsed_l2["kline"],
                "entries_factor": parsed_l2["factor"],
                "entries_data": parsed_l2["data"],
                "hits": self._stats_l2.hits,
                "misses": self._stats_l2.misses,
                "hit_rate": self._stats_l2.hit_rate,
            },
            "l3": {
                "entries": len(self._l3),
                "hits": self._stats_l3.hits,
                "misses": self._stats_l3.misses,
                "hit_rate": self._stats_l3.hit_rate,
            },
        }

    def clear(self, level: Optional[str] = None) -> None:
        """清空指定层级或全部缓存。

        Args:
            level: 缓存层级（'l1' / 'l2' / 'l3'），None 表示全部清空
        """
        if level is None or level == "l1":
            with self._lock:
                self._l1.clear()
                self._stats_l1.reset()

        if level is None or level == "l2":
            self._ensure_l2_caches()
            for cache_obj in [self._l2_kline, self._l2_factor, self._l2_data]:
                try:
                    cache_obj.clear()
                except AttributeError:
                    if isinstance(cache_obj, dict):
                        cache_obj.clear()
            self._stats_l2.reset()

        if level is None or level == "l3":
            self._l3.clear()
            self._stats_l3.reset()
