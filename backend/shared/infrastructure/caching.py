"""
diskcache 本地缓存实例（DDD 共享基础设施层）。

定位：data/cache/ 下的纯内存加速层，**不替代** SQLite 业务缓存。
- kline_cache: K 线重复请求的快速命中（7 天 TTL）
- factor_cache: 因子计算中间结果（30 天 TTL）
- trade_cache: 交易标记（K 线买卖点，1 年 TTL）

调用：
    from shared.infrastructure.caching import kline_cache
    kline_cache.set("SH.601138:DAY:2024-01-01", df_dict, expire=86400)
    cached = kline_cache.get("SH.601138:DAY:2024-01-01")
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import diskcache as dc

# 路径解析
_ROOT = Path(__file__).resolve().parents[3]
CACHE_DIR = _ROOT / "data" / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _make_cache(name: str, default_expire: int) -> dc.Cache:
    """创建 diskcache 实例，目录不存在自动建。"""
    sub = CACHE_DIR / name
    sub.mkdir(parents=True, exist_ok=True)
    return dc.Cache(str(sub), expire=default_expire, size_limit=int(1e9))  # 1GB 上限


# ===== 业务缓存实例 =====

# K 线：7 天（重复请求的快速命中）
kline_cache: dc.Cache = _make_cache("kline", default_expire=86400 * 7)

# 因子：30 天（计算昂贵，跨 session 缓存）
factor_cache: dc.Cache = _make_cache("factor", default_expire=86400 * 30)

# 交易标记：1 年（用于回放/可视化）
trade_cache: dc.Cache = _make_cache("trade", default_expire=86400 * 365)


def get_cache_stats() -> dict:
    """返回所有缓存的统计信息（用于调试/监控）。"""
    stats = {}
    for name, cache_obj in [
        ("kline", kline_cache),
        ("factor", factor_cache),
        ("trade", trade_cache),
    ]:
        try:
            hits, misses = cache_obj.stats(enable=True, reset=False)
        except TypeError:
            # 旧版 diskcache 兼容：context manager 形式
            with cache_obj.stats(enable=False) as s:  # type: ignore[attr-defined]
                hits, misses = s
        stats[name] = {
            "entries": len(cache_obj),
            "size_bytes": cache_obj.volume(),
            "directory": str(cache_obj.directory),
            "hits": int(hits),
            "misses": int(misses),
        }
    return stats


def clear_all_caches() -> None:
    """清空所有缓存（开发期使用，生产慎用）。"""
    kline_cache.clear()
    factor_cache.clear()
    trade_cache.clear()
