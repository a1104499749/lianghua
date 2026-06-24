"""优先级队列测试。"""
from __future__ import annotations

import threading
import time

import pytest

from data_infrastructure.assets.base import Priority
from data_infrastructure.dag.priority_queue import PriorityAssetQueue


class TestPriorityAssetQueue:
    """优先级队列测试。"""

    def test_put_get_basic(self) -> None:
        """基本入队出队。"""
        q = PriorityAssetQueue()
        q.put("a", Priority.P2)
        assert q.get(timeout=1.0) == "a"

    def test_priority_order(self) -> None:
        """高优先级先出队。"""
        q = PriorityAssetQueue()
        q.put("low", Priority.P3)
        q.put("high", Priority.P0)
        q.put("mid", Priority.P1)

        assert q.get(timeout=1.0) == "high"
        assert q.get(timeout=1.0) == "mid"
        assert q.get(timeout=1.0) == "low"

    def test_fifo_same_priority(self) -> None:
        """同优先级 FIFO。"""
        q = PriorityAssetQueue()
        q.put("first", Priority.P2)
        q.put("second", Priority.P2)
        q.put("third", Priority.P2)

        assert q.get(timeout=1.0) == "first"
        assert q.get(timeout=1.0) == "second"
        assert q.get(timeout=1.0) == "third"

    def test_boost_priority(self) -> None:
        """提升优先级。"""
        q = PriorityAssetQueue()
        q.put("a", Priority.P3)
        q.put("b", Priority.P2)
        q.put("c", Priority.P2)

        # 提升 a 到 P0
        assert q.boost("a", Priority.P0) is True
        assert q.get(timeout=1.0) == "a"

    def test_cancel(self) -> None:
        """取消任务。"""
        q = PriorityAssetQueue()
        q.put("a", Priority.P2)
        assert q.cancel("a") is True
        assert len(q) == 0

    def test_get_timeout(self) -> None:
        """超时返回 None。"""
        q = PriorityAssetQueue()
        assert q.get(timeout=0.1) is None

    def test_blocking_get(self) -> None:
        """阻塞等待。"""
        q = PriorityAssetQueue()
        result: list = []

        def consumer() -> None:
            item = q.get(timeout=2.0)
            result.append(item)

        t = threading.Thread(target=consumer)
        t.start()
        time.sleep(0.1)
        q.put("data", Priority.P1)
        t.join(timeout=2.0)

        assert result == ["data"]

    def test_duplicate_put_updates_priority(self) -> None:
        """重复入队更新优先级。"""
        q = PriorityAssetQueue()
        q.put("a", Priority.P3)
        q.put("b", Priority.P2)
        # 重新入队 a 为高优先级
        q.put("a", Priority.P0)

        assert q.get(timeout=1.0) == "a"
        assert q.get(timeout=1.0) == "b"

    def test_len(self) -> None:
        """队列长度。"""
        q = PriorityAssetQueue()
        assert len(q) == 0
        q.put("a", Priority.P2)
        q.put("b", Priority.P2)
        assert len(q) == 2
        q.get(timeout=1.0)
        assert len(q) == 1
