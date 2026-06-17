"""
K 线缓存实现（v2.7 DDD infrastructure/market_data/cache.py）

提供 K 线数据的内存 LRU 缓存 + 磁盘 parquet 缓存。
- 内存缓存：进程内 LRU，命中 < 1ms
- 磁盘缓存：parquet 文件，跨进程持久化

缓存 key：`(code, kline_type, adjust)`
"""
from __future__ import annotations

import os
from collections import OrderedDict
from pathlib import Path
from typing import Optional, Tuple

import pandas as pd


class KLineCache:
    """K 线缓存（内存 LRU + 磁盘 parquet）"""

    def __init__(
        self,
        cache_dir: str = "data/kline_cache",
        max_memory_items: int = 100,
    ):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._memory: OrderedDict[Tuple[str, str, str], pd.DataFrame] = OrderedDict()
        self._max_memory = max_memory_items

    def get(
        self,
        code: str,
        kline_type: str,
        adjust: str = "qfq",
    ) -> Optional[pd.DataFrame]:
        """读缓存：内存优先 → 磁盘"""
        key = (code, kline_type, adjust)
        # 内存命中
        if key in self._memory:
            self._memory.move_to_end(key)
            return self._memory[key].copy()
        # 磁盘命中
        disk_path = self._disk_path(code, kline_type, adjust)
        if disk_path.exists():
            df = pd.read_parquet(disk_path)
            self._set_memory(key, df)
            return df.copy()
        return None

    def set(
        self,
        code: str,
        kline_type: str,
        adjust: str,
        df: pd.DataFrame,
        persist: bool = True,
    ) -> None:
        """写缓存：内存 + 磁盘（可选）"""
        key = (code, kline_type, adjust)
        self._set_memory(key, df)
        if persist and not df.empty:
            disk_path = self._disk_path(code, kline_type, adjust)
            df.to_parquet(disk_path, index=False)

    def invalidate(
        self,
        code: str,
        kline_type: str,
        adjust: str = "qfq",
    ) -> None:
        """失效缓存"""
        key = (code, kline_type, adjust)
        self._memory.pop(key, None)
        disk_path = self._disk_path(code, kline_type, adjust)
        if disk_path.exists():
            disk_path.unlink()

    def clear(self) -> None:
        """清空所有缓存"""
        self._memory.clear()
        for f in self.cache_dir.glob("*.parquet"):
            f.unlink()

    def stats(self) -> dict:
        """缓存统计"""
        disk_files = list(self.cache_dir.glob("*.parquet"))
        disk_size = sum(f.stat().st_size for f in disk_files)
        return {
            "memory_items": len(self._memory),
            "disk_files": len(disk_files),
            "disk_size_mb": round(disk_size / 1024 / 1024, 2),
        }

    def _set_memory(self, key: Tuple[str, str, str], df: pd.DataFrame) -> None:
        self._memory[key] = df
        self._memory.move_to_end(key)
        while len(self._memory) > self._max_memory:
            self._memory.popitem(last=False)

    def _disk_path(self, code: str, kline_type: str, adjust: str) -> Path:
        """磁盘缓存路径：data/kline_cache/{code}_{kline_type}_{adjust}.parquet"""
        safe_code = code.replace(".", "_")
        return self.cache_dir / f"{safe_code}_{kline_type}_{adjust}.parquet"
