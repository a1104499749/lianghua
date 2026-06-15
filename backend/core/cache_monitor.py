"""
Cache Monitor - 缓存命中率监控 (V2 §2.11.4)

监控指标：
- factor_results 命中率 ≥ 90%
- stat_results 命中率 ≥ 60%
- realtime_factor 命中率 ≥ 50%
- factor_value 命中率 ≥ 80%
"""
from __future__ import annotations

import threading
import time
import logging
from typing import Dict, Tuple
from collections import defaultdict

logger = logging.getLogger(__name__)


class CacheMonitor:
    """缓存命中率监控（线程安全）"""

    def __init__(self):
        # 使用 RLock 以避免 get_stats -> get_hit_rate 嵌套调用造成的死锁
        self._lock = threading.RLock()
        # 字典：table -> {"hit": int, "miss": int, "last_reset": float}
        self._stats: Dict[str, Dict[str, float]] = defaultdict(
            lambda: {"hit": 0, "miss": 0, "last_reset": time.time()}
        )

    def record(self, table: str, hit: bool) -> None:
        """每次缓存访问打点

        Args:
            table: 表名（factor_value / factor_results / stat_results / realtime_factor）
            hit: True=命中，False=未命中
        """
        with self._lock:
            key = "hit" if hit else "miss"
            self._stats[table][key] += 1

    def record_hit(self, table: str) -> None:
        """记录缓存命中"""
        self.record(table, True)

    def record_miss(self, table: str) -> None:
        """记录缓存未命中"""
        self.record(table, False)

    def get_hit_rate(self, table: str) -> float:
        """返回某张表的命中率（0.0 - 1.0）

        注意：本方法可在已持有锁的情况下被调用（如 get_stats 内部），
        因此实现为 RLock 安全的同步版本。
        """
        # 避免在锁内二次获取，这里手动读取
        if self._lock.acquire(blocking=True):
            try:
                stats = self._stats[table]
                total = stats["hit"] + stats["miss"]
                if total == 0:
                    return 0.0
                return stats["hit"] / total
            finally:
                self._lock.release()

    def get_stats(self, table: str) -> Dict[str, float]:
        """获取某张表的详细统计"""
        with self._lock:
            stats = dict(self._stats[table])
            total = stats["hit"] + stats["miss"]
            stats["total"] = total
            # 锁内直接计算命中率（避免 get_hit_rate 再次请求锁）
            stats["hit_rate"] = (stats["hit"] / total) if total > 0 else 0.0
            stats["uptime_seconds"] = time.time() - stats["last_reset"]
            return stats

    def get_all_stats(self) -> Dict[str, Dict[str, float]]:
        """获取所有表的统计"""
        with self._lock:
            return {table: self.get_stats(table) for table in self._stats}

    def reset(self, table: str = None) -> None:
        """重置监控数据"""
        with self._lock:
            if table:
                self._stats[table] = {
                    "hit": 0, "miss": 0, "last_reset": time.time()
                }
            else:
                self._stats.clear()

    def check_target(self, table: str, target: float) -> Tuple[bool, float]:
        """检查命中率是否达到目标

        Returns:
            (是否达标, 当前命中率)
        """
        hit_rate = self.get_hit_rate(table)
        return (hit_rate >= target, hit_rate)

    def health_check(self) -> Dict[str, dict]:
        """健康检查所有表

        Returns:
            各表的达标情况
        """
        targets = {
            "factor_value": 0.80,
            "factor_results": 0.90,
            "stat_results": 0.60,
            "realtime_factor": 0.50,
        }
        result = {}
        for table, target in targets.items():
            hit_rate = self.get_hit_rate(table)
            result[table] = {
                "hit_rate": hit_rate,
                "target": target,
                "passed": hit_rate >= target,
                "stats": self.get_stats(table),
            }
        return result


class IndicatorCacheMonitor:
    """专用于 indicator 缓存命中率的监控（V2 §2.4.2）"""
    def __init__(self):
        self.hit_count = 0
        self.miss_count = 0
        self._lock = threading.Lock()
        self.by_indicator: Dict[str, Dict[str, int]] = defaultdict(
            lambda: {"hit": 0, "miss": 0}
        )

    def record_hit(self, indicator: str = "") -> None:
        with self._lock:
            self.hit_count += 1
            if indicator:
                self.by_indicator[indicator]["hit"] += 1

    def record_miss(self, indicator: str = "") -> None:
        with self._lock:
            self.miss_count += 1
            if indicator:
                self.by_indicator[indicator]["miss"] += 1

    def reset(self) -> None:
        """重置所有监控数据"""
        with self._lock:
            self.hit_count = 0
            self.miss_count = 0
            self.by_indicator.clear()

    @property
    def hit_rate(self) -> float:
        total = self.hit_count + self.miss_count
        return self.hit_count / total if total > 0 else 0.0

    def get_report(self) -> dict:
        """获取缓存监控报告"""
        with self._lock:
            return {
                "total_hit": self.hit_count,
                "total_miss": self.miss_count,
                "total": self.hit_count + self.miss_count,
                "hit_rate": self.hit_rate,
                "by_indicator": dict(self.by_indicator),
            }


# 全局单例
_global_cache_monitor: CacheMonitor = None
_global_indicator_monitor: IndicatorCacheMonitor = None


def get_cache_monitor() -> CacheMonitor:
    """获取全局 CacheMonitor 单例"""
    global _global_cache_monitor
    if _global_cache_monitor is None:
        _global_cache_monitor = CacheMonitor()
    return _global_cache_monitor


def get_indicator_cache_monitor() -> IndicatorCacheMonitor:
    """获取全局 IndicatorCacheMonitor 单例"""
    global _global_indicator_monitor
    if _global_indicator_monitor is None:
        _global_indicator_monitor = IndicatorCacheMonitor()
    return _global_indicator_monitor
