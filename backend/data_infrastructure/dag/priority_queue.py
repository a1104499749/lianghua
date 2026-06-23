"""
优先级队列（Phase 1 实现）

DAG 引擎使用的底层任务队列，支持：
- 按优先级出队（P0 > P1 > P2 > P3）
- 动态提升优先级
- 移除指定任务
- 同优先级 FIFO
- 线程安全

实现细节：
- 基于 heapq 实现最小堆
- 使用计数器（sequence number）保证同优先级 FIFO
- 使用懒删除（lazy deletion）处理移除和优先级提升
- threading.Lock 保证线程安全
"""
from __future__ import annotations

import heapq
import itertools
import threading
from typing import Dict, List, Optional, Protocol, Tuple

from data_infrastructure.assets.base import AssetPriority


class PriorityQueue(Protocol):
    """优先级队列接口

    用于 DAG 引擎的任务调度队列。
    优先级数值越小优先级越高（P0 > P1 > P2 > P3）。
    具体实现（heapq / 多队列 / 线程安全版等）由 Phase 1+ 提供。
    """

    def push(self, asset_id: str, priority: AssetPriority) -> None:
        """入队

        若 asset_id 已在队列中且新优先级更高，则提升优先级。

        Args:
            asset_id: 数据资产唯一标识
            priority: 任务优先级
        """
        ...

    def pop(self) -> Optional[str]:
        """出队（优先级最高的）

        Returns:
            asset_id，队列为空则返回 None
        """
        ...

    def peek(self) -> Optional[Tuple[str, AssetPriority]]:
        """查看队首但不出队

        Returns:
            (asset_id, priority) 元组，队列为空则返回 None
        """
        ...

    def remove(self, asset_id: str) -> bool:
        """移除指定任务

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            是否成功移除（任务存在）
        """
        ...

    def boost_priority(self, asset_id: str, new_priority: AssetPriority) -> bool:
        """提升任务优先级

        仅当新优先级高于当前优先级时生效。

        Args:
            asset_id: 数据资产唯一标识
            new_priority: 新的优先级

        Returns:
            是否提升成功（任务存在且新优先级更高）
        """
        ...

    def __len__(self) -> int:
        """队列长度

        Returns:
            队列中的任务数量
        """
        ...

    def clear(self) -> None:
        """清空队列

        移除所有待处理任务。
        """
        ...


# 标记已删除/已替换的哨兵值
_REMOVED = object()


class PriorityQueueImpl:
    """基于 heapq 的线程安全优先级队列实现

    核心设计：
    - 使用最小堆：(priority_value, sequence, asset_id)
    - 同优先级 FIFO：通过单调递增的 sequence 计数器实现
    - 懒删除：remove/boost 时仅标记旧条目无效，pop 时跳过已失效条目
    - 线程安全：所有公共方法用 threading.Lock 保护

    Attributes:
        _heap: 堆数组，元素为 (priority_value, sequence, asset_id)
        _entry_map: asset_id -> [priority_value, sequence, asset_id] 引用，
            用于快速查找和懒删除标记
        _counter: 单调递增计数器，用于保证 FIFO 顺序
        _lock: 线程锁
        _size: 有效元素数量（不等于 len(_heap)，因为堆中有懒删除的僵尸条目）
    """

    def __init__(self) -> None:
        """初始化优先级队列"""
        self._heap: List[Tuple[int, int, str, object]] = []
        # asset_id -> [priority_value, seq, asset_id, _REMOVED_sentinel_or_asset_id]
        self._entry_map: Dict[str, List] = {}
        self._counter = itertools.count()
        self._lock = threading.Lock()
        self._size: int = 0

    def push(self, asset_id: str, priority: AssetPriority) -> None:
        """入队

        若 asset_id 已在队列中且新优先级更高，则提升优先级；
        若优先级相同或更低，则不做任何操作。

        Args:
            asset_id: 数据资产唯一标识
            priority: 任务优先级
        """
        with self._lock:
            self._push_unlocked(asset_id, priority)

    def _push_unlocked(self, asset_id: str, priority: AssetPriority) -> None:
        """内部：不加锁的入队（调用方需自行持有 _lock）"""
        entry = self._entry_map.get(asset_id)
        if entry is not None and entry[3] is not _REMOVED:
            # 已存在且有效
            current_priority = AssetPriority(entry[0])
            if priority < current_priority:
                # 新优先级更高，标记旧条目失效，推入新条目
                entry[3] = _REMOVED
                self._size -= 1
            else:
                # 优先级相同或更低，不做操作
                return

        seq = next(self._counter)
        new_entry = [priority.value, seq, asset_id, asset_id]
        self._entry_map[asset_id] = new_entry
        heapq.heappush(self._heap, (priority.value, seq, asset_id, new_entry))
        self._size += 1

    def pop(self) -> Optional[str]:
        """出队（优先级最高的任务）

        跳过所有已标记为删除的僵尸条目。

        Returns:
            asset_id，队列为空则返回 None
        """
        with self._lock:
            while self._heap:
                priority_val, seq, asset_id, entry = self._heap[0]
                if entry[3] is _REMOVED:
                    # 僵尸条目，弹出并跳过
                    heapq.heappop(self._heap)
                    continue
                # 有效条目，弹出
                heapq.heappop(self._heap)
                entry[3] = _REMOVED
                self._entry_map.pop(asset_id, None)
                self._size -= 1
                return asset_id
            return None

    def peek(self) -> Optional[Tuple[str, AssetPriority]]:
        """查看队首但不出队

        跳过所有已标记为删除的僵尸条目。

        Returns:
            (asset_id, priority) 元组，队列为空则返回 None
        """
        with self._lock:
            # 清理堆顶的僵尸条目
            while self._heap:
                priority_val, seq, asset_id, entry = self._heap[0]
                if entry[3] is _REMOVED:
                    heapq.heappop(self._heap)
                    continue
                return (asset_id, AssetPriority(priority_val))
            return None

    def remove(self, asset_id: str) -> bool:
        """移除指定任务

        使用懒删除：标记条目失效，实际在 pop/peek 时清理。

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            是否成功移除（任务存在）
        """
        with self._lock:
            entry = self._entry_map.get(asset_id)
            if entry is None or entry[3] is _REMOVED:
                return False
            entry[3] = _REMOVED
            self._entry_map.pop(asset_id, None)
            self._size -= 1
            return True

    def boost_priority(self, asset_id: str, new_priority: AssetPriority) -> bool:
        """提升任务优先级

        仅当新优先级高于当前优先级时生效。

        Args:
            asset_id: 数据资产唯一标识
            new_priority: 新的优先级

        Returns:
            是否提升成功（任务存在且新优先级更高）
        """
        with self._lock:
            entry = self._entry_map.get(asset_id)
            if entry is None or entry[3] is _REMOVED:
                return False

            current_priority_val = entry[0]
            if new_priority.value >= current_priority_val:
                # 新优先级不高于当前，不提升
                return False

            # 标记旧条目失效
            entry[3] = _REMOVED
            self._size -= 1

            # 推入新条目（更高优先级）
            seq = next(self._counter)
            new_entry = [new_priority.value, seq, asset_id, asset_id]
            self._entry_map[asset_id] = new_entry
            heapq.heappush(self._heap, (new_priority.value, seq, asset_id, new_entry))
            self._size += 1
            return True

    def __len__(self) -> int:
        """队列长度（有效元素数量）

        Returns:
            队列中的有效任务数量
        """
        with self._lock:
            return self._size

    def clear(self) -> None:
        """清空队列

        移除所有待处理任务。
        """
        with self._lock:
            self._heap.clear()
            self._entry_map.clear()
            self._size = 0
            # 不重置 counter，保持单调递增以避免潜在的序号冲突
