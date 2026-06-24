"""优先级资产队列。

基于 heapq 实现的线程安全优先级队列，支持：
1. P0-P3 四级优先级（数值越大越优先）
2. 同优先级 FIFO（插入序号保证）
3. 动态调整优先级（boost_priority）
4. 取消任务
"""
from __future__ import annotations

import heapq
import itertools
import threading
from dataclasses import dataclass, field
from typing import Optional

from data_infrastructure.assets.base import Priority


@dataclass(order=True)
class _QueueItem:
    """队列项，按 (priority, sequence) 排序。

    priority 取负值使大值优先（heapq 是最小堆）。
    sequence 保证同优先级 FIFO。
    """

    sort_key: tuple  # (-priority, sequence)
    asset_id: str = field(compare=False)
    priority: Priority = field(compare=False, default=Priority.P2)
    sequence: int = field(compare=False, default=0)
    cancelled: bool = field(compare=False, default=False)


class PriorityAssetQueue:
    """线程安全的优先级资产队列。

    用法：
        q = PriorityAssetQueue()
        q.put("kline:SH.600519:K_DAY", Priority.P1)
        item = q.get()  # 阻塞，返回 asset_id
        q.boost("kline:SH.600519:K_DAY", Priority.P0)
    """

    def __init__(self) -> None:
        self._heap: list[_QueueItem] = []
        self._counter = itertools.count()
        self._lock = threading.Lock()
        self._not_empty = threading.Condition(self._lock)
        # asset_id -> _QueueItem（用于 boost / cancel 查找）
        self._index: dict[str, _QueueItem] = {}

    def put(self, asset_id: str, priority: Priority = Priority.P2) -> None:
        """入队一个资产。若已存在则更新优先级。"""
        with self._lock:
            # 已存在则移除旧的（标记取消，惰性清理）
            if asset_id in self._index:
                old = self._index[asset_id]
                old.cancelled = True

            seq = next(self._counter)
            item = _QueueItem(
                sort_key=(-int(priority), seq),
                asset_id=asset_id,
                priority=priority,
                sequence=seq,
            )
            heapq.heappush(self._heap, item)
            self._index[asset_id] = item
            self._not_empty.notify()

    def get(self, timeout: Optional[float] = None) -> Optional[str]:
        """出队优先级最高的资产。阻塞直到有可用项或超时。

        Returns:
            asset_id，超时返回 None
        """
        with self._not_empty:
            while True:
                # 清理已取消的栈顶
                while self._heap and self._heap[0].cancelled:
                    cancelled_item = heapq.heappop(self._heap)
                    self._index.pop(cancelled_item.asset_id, None)

                if self._heap:
                    item = heapq.heappop(self._heap)
                    self._index.pop(item.asset_id, None)
                    return item.asset_id

                if not self._not_empty.wait(timeout):
                    return None

    def boost(self, asset_id: str, priority: Priority) -> bool:
        """提升资产优先级。若资产不在队列中则忽略。

        Returns:
            True 表示成功提升
        """
        with self._lock:
            item = self._index.get(asset_id)
            if item is None or item.cancelled:
                return False
            if int(priority) <= int(item.priority):
                return False
            # 标记旧项取消，重新入队
            item.cancelled = True
            seq = next(self._counter)
            new_item = _QueueItem(
                sort_key=(-int(priority), seq),
                asset_id=asset_id,
                priority=priority,
                sequence=seq,
            )
            heapq.heappush(self._heap, new_item)
            self._index[asset_id] = new_item
            self._not_empty.notify()
            return True

    def cancel(self, asset_id: str) -> bool:
        """取消队列中的资产。

        Returns:
            True 表示成功取消
        """
        with self._lock:
            item = self._index.get(asset_id)
            if item is None or item.cancelled:
                return False
            item.cancelled = True
            self._index.pop(asset_id, None)
            return True

    def __len__(self) -> int:
        with self._lock:
            return sum(1 for item in self._heap if not item.cancelled)

    def peek_all(self) -> list[tuple[str, Priority]]:
        """返回队列中所有有效项（调试用，不保证顺序）。"""
        with self._lock:
            return [
                (item.asset_id, item.priority)
                for item in self._heap
                if not item.cancelled
            ]
