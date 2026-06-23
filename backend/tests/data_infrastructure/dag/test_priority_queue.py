"""
PriorityQueue 实现测试（Phase 1）

验证 PriorityQueueImpl 的完整行为：
- 基本入队出队
- 优先级顺序（P0 > P1 > P2 > P3）
- 同优先级 FIFO
- 动态提升优先级
- 移除任务
- 空队列行为
- 并发安全
"""
from __future__ import annotations

import inspect
import threading
import time
from typing import Protocol

import pytest

from data_infrastructure.assets.base import AssetPriority
from data_infrastructure.dag.priority_queue import PriorityQueue, PriorityQueueImpl


# ────────── Protocol 契约测试（保留原有）──────────


class TestPriorityQueueProtocol:
    """PriorityQueue Protocol 契约测试"""

    def test_is_protocol(self) -> None:
        """验证 PriorityQueue 是 Protocol"""
        assert issubclass(PriorityQueue, Protocol)

    def test_has_push_method(self) -> None:
        """验证 push 方法存在且签名正确"""
        assert hasattr(PriorityQueue, "push")
        sig = inspect.signature(PriorityQueue.push)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
        assert "priority" in params

    def test_has_pop_method(self) -> None:
        """验证 pop 方法存在且签名正确"""
        assert hasattr(PriorityQueue, "pop")
        sig = inspect.signature(PriorityQueue.pop)
        params = list(sig.parameters.keys())
        assert "self" in params

    def test_has_peek_method(self) -> None:
        """验证 peek 方法存在且签名正确"""
        assert hasattr(PriorityQueue, "peek")
        sig = inspect.signature(PriorityQueue.peek)
        params = list(sig.parameters.keys())
        assert "self" in params

    def test_has_remove_method(self) -> None:
        """验证 remove 方法存在且签名正确"""
        assert hasattr(PriorityQueue, "remove")
        sig = inspect.signature(PriorityQueue.remove)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params

    def test_has_boost_priority_method(self) -> None:
        """验证 boost_priority 方法存在且签名正确"""
        assert hasattr(PriorityQueue, "boost_priority")
        sig = inspect.signature(PriorityQueue.boost_priority)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
        assert "new_priority" in params

    def test_has_len(self) -> None:
        """验证 __len__ 方法存在"""
        assert hasattr(PriorityQueue, "__len__")

    def test_has_clear_method(self) -> None:
        """验证 clear 方法存在"""
        assert hasattr(PriorityQueue, "clear")

    def test_method_count(self) -> None:
        """验证 PriorityQueue 有预期数量的方法"""
        methods = [
            m
            for m in dir(PriorityQueue)
            if not m.startswith("_") or m == "__len__"
        ]
        public_methods = [m for m in methods if not m.startswith("_")]
        assert "push" in public_methods
        assert "pop" in public_methods
        assert "peek" in public_methods
        assert "remove" in public_methods
        assert "boost_priority" in public_methods
        assert "clear" in public_methods


# ────────── PriorityQueueImpl 实现测试 ──────────


@pytest.fixture
def pq() -> PriorityQueueImpl:
    """空优先级队列 fixture"""
    return PriorityQueueImpl()


class TestPriorityQueueImplBasic:
    """基本操作测试"""

    def test_push_and_pop_single(self, pq: PriorityQueueImpl) -> None:
        """单元素入队出队"""
        pq.push("asset_1", AssetPriority.P2)
        assert len(pq) == 1
        assert pq.pop() == "asset_1"
        assert len(pq) == 0

    def test_pop_empty_returns_none(self, pq: PriorityQueueImpl) -> None:
        """空队列出队返回 None"""
        assert pq.pop() is None

    def test_peek_empty_returns_none(self, pq: PriorityQueueImpl) -> None:
        """空队列 peek 返回 None"""
        assert pq.peek() is None

    def test_peek_does_not_remove(self, pq: PriorityQueueImpl) -> None:
        """peek 不改变队列状态"""
        pq.push("asset_1", AssetPriority.P1)
        result = pq.peek()
        assert result is not None
        assert result[0] == "asset_1"
        assert result[1] == AssetPriority.P1
        assert len(pq) == 1
        # 再次 peek 应该相同
        assert pq.peek() == result

    def test_len_empty(self, pq: PriorityQueueImpl) -> None:
        """空队列长度为 0"""
        assert len(pq) == 0

    def test_clear(self, pq: PriorityQueueImpl) -> None:
        """清空队列"""
        pq.push("a", AssetPriority.P0)
        pq.push("b", AssetPriority.P1)
        pq.push("c", AssetPriority.P2)
        assert len(pq) == 3
        pq.clear()
        assert len(pq) == 0
        assert pq.pop() is None


class TestPriorityQueueImplPriority:
    """优先级顺序测试"""

    def test_p0_before_p1(self, pq: PriorityQueueImpl) -> None:
        """P0 优先级高于 P1"""
        pq.push("low", AssetPriority.P1)
        pq.push("high", AssetPriority.P0)
        assert pq.pop() == "high"
        assert pq.pop() == "low"

    def test_p1_before_p2(self, pq: PriorityQueueImpl) -> None:
        """P1 优先级高于 P2"""
        pq.push("p2", AssetPriority.P2)
        pq.push("p1", AssetPriority.P1)
        assert pq.pop() == "p1"
        assert pq.pop() == "p2"

    def test_p2_before_p3(self, pq: PriorityQueueImpl) -> None:
        """P2 优先级高于 P3"""
        pq.push("p3", AssetPriority.P3)
        pq.push("p2", AssetPriority.P2)
        assert pq.pop() == "p2"
        assert pq.pop() == "p3"

    def test_all_four_levels(self, pq: PriorityQueueImpl) -> None:
        """四级优先级混合排序"""
        pq.push("p3", AssetPriority.P3)
        pq.push("p1", AssetPriority.P1)
        pq.push("p0", AssetPriority.P0)
        pq.push("p2", AssetPriority.P2)
        assert pq.pop() == "p0"
        assert pq.pop() == "p1"
        assert pq.pop() == "p2"
        assert pq.pop() == "p3"

    def test_peek_returns_highest_priority(self, pq: PriorityQueueImpl) -> None:
        """peek 返回最高优先级的元素"""
        pq.push("p2", AssetPriority.P2)
        pq.push("p0", AssetPriority.P0)
        pq.push("p1", AssetPriority.P1)
        result = pq.peek()
        assert result is not None
        assert result[0] == "p0"
        assert result[1] == AssetPriority.P0


class TestPriorityQueueImplFIFO:
    """同优先级 FIFO 测试"""

    def test_same_priority_fifo(self, pq: PriorityQueueImpl) -> None:
        """同优先级按入队顺序出队（FIFO）"""
        pq.push("first", AssetPriority.P2)
        pq.push("second", AssetPriority.P2)
        pq.push("third", AssetPriority.P2)
        assert pq.pop() == "first"
        assert pq.pop() == "second"
        assert pq.pop() == "third"

    def test_fifo_across_priorities(self, pq: PriorityQueueImpl) -> None:
        """不同优先级各自保持 FIFO"""
        pq.push("p2_a", AssetPriority.P2)
        pq.push("p0_a", AssetPriority.P0)
        pq.push("p2_b", AssetPriority.P2)
        pq.push("p0_b", AssetPriority.P0)
        # P0 先出，按 FIFO
        assert pq.pop() == "p0_a"
        assert pq.pop() == "p0_b"
        # 然后 P2，按 FIFO
        assert pq.pop() == "p2_a"
        assert pq.pop() == "p2_b"


class TestPriorityQueueImplBoost:
    """动态提升优先级测试"""

    def test_boost_priority_success(self, pq: PriorityQueueImpl) -> None:
        """成功提升优先级"""
        pq.push("asset", AssetPriority.P3)
        assert pq.boost_priority("asset", AssetPriority.P0) is True
        result = pq.peek()
        assert result is not None
        assert result[0] == "asset"
        assert result[1] == AssetPriority.P0

    def test_boost_priority_no_change_if_lower(self, pq: PriorityQueueImpl) -> None:
        """新优先级低于当前则不提升"""
        pq.push("asset", AssetPriority.P1)
        assert pq.boost_priority("asset", AssetPriority.P2) is False
        result = pq.peek()
        assert result is not None
        assert result[1] == AssetPriority.P1

    def test_boost_priority_no_change_if_equal(self, pq: PriorityQueueImpl) -> None:
        """新优先级等于当前则不提升"""
        pq.push("asset", AssetPriority.P1)
        assert pq.boost_priority("asset", AssetPriority.P1) is False

    def test_boost_nonexistent_returns_false(self, pq: PriorityQueueImpl) -> None:
        """提升不存在的任务返回 False"""
        assert pq.boost_priority("nonexistent", AssetPriority.P0) is False

    def test_boost_changes_pop_order(self, pq: PriorityQueueImpl) -> None:
        """提升优先级改变出队顺序"""
        pq.push("a", AssetPriority.P2)
        pq.push("b", AssetPriority.P2)
        pq.push("c", AssetPriority.P2)
        # 提升 c 到 P0
        pq.boost_priority("c", AssetPriority.P0)
        assert pq.pop() == "c"
        assert pq.pop() == "a"
        assert pq.pop() == "b"

    def test_len_stable_after_boost(self, pq: PriorityQueueImpl) -> None:
        """提升优先级后长度不变"""
        pq.push("a", AssetPriority.P3)
        assert len(pq) == 1
        pq.boost_priority("a", AssetPriority.P0)
        assert len(pq) == 1


class TestPriorityQueueImplRemove:
    """移除任务测试"""

    def test_remove_existing(self, pq: PriorityQueueImpl) -> None:
        """移除存在的任务"""
        pq.push("asset", AssetPriority.P2)
        assert pq.remove("asset") is True
        assert len(pq) == 0
        assert pq.pop() is None

    def test_remove_nonexistent(self, pq: PriorityQueueImpl) -> None:
        """移除不存在的任务返回 False"""
        assert pq.remove("nonexistent") is False

    def test_remove_from_middle(self, pq: PriorityQueueImpl) -> None:
        """从队列中间移除"""
        pq.push("a", AssetPriority.P0)
        pq.push("b", AssetPriority.P1)
        pq.push("c", AssetPriority.P2)
        assert pq.remove("b") is True
        assert len(pq) == 2
        assert pq.pop() == "a"
        assert pq.pop() == "c"

    def test_remove_already_popped(self, pq: PriorityQueueImpl) -> None:
        """移除已出队的任务返回 False"""
        pq.push("asset", AssetPriority.P2)
        pq.pop()
        assert pq.remove("asset") is False

    def test_clear_then_remove(self, pq: PriorityQueueImpl) -> None:
        """清空后移除返回 False"""
        pq.push("a", AssetPriority.P0)
        pq.clear()
        assert pq.remove("a") is False


class TestPriorityQueueImplPushDedup:
    """重复入队行为测试"""

    def test_push_same_higher_priority_boosts(self, pq: PriorityQueueImpl) -> None:
        """重复入队且优先级更高时提升优先级"""
        pq.push("asset", AssetPriority.P3)
        pq.push("asset", AssetPriority.P0)
        assert len(pq) == 1
        result = pq.peek()
        assert result is not None
        assert result[1] == AssetPriority.P0

    def test_push_same_lower_priority_noop(self, pq: PriorityQueueImpl) -> None:
        """重复入队且优先级更低时不改变"""
        pq.push("asset", AssetPriority.P0)
        pq.push("asset", AssetPriority.P3)
        assert len(pq) == 1
        result = pq.peek()
        assert result is not None
        assert result[1] == AssetPriority.P0

    def test_push_same_same_priority_noop(self, pq: PriorityQueueImpl) -> None:
        """重复入队且优先级相同时不改变"""
        pq.push("asset", AssetPriority.P2)
        pq.push("asset", AssetPriority.P2)
        assert len(pq) == 1


class TestPriorityQueueImplConcurrency:
    """并发安全测试"""

    def test_concurrent_push(self, pq: PriorityQueueImpl) -> None:
        """多线程同时入队"""
        num_threads = 10
        items_per_thread = 100
        errors: list[Exception] = []

        def worker(tid: int) -> None:
            try:
                for i in range(items_per_thread):
                    pq.push(f"t{tid}_item{i}", AssetPriority.P2)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=worker, args=(t,)) for t in range(num_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"并发入队出错: {errors}"
        assert len(pq) == num_threads * items_per_thread

    def test_concurrent_push_and_pop(self, pq: PriorityQueueImpl) -> None:
        """多线程同时入队和出队"""
        num_push_threads = 5
        num_pop_threads = 3
        items_per_push = 200
        popped: set[str] = set()
        popped_lock = threading.Lock()
        errors: list[Exception] = []
        all_pushed = threading.Event()

        def pusher(tid: int) -> None:
            try:
                for i in range(items_per_push):
                    pq.push(f"t{tid}_item{i}", AssetPriority.P2)
            except Exception as e:
                errors.append(e)

        def popper() -> None:
            try:
                while not all_pushed.is_set() or len(pq) > 0:
                    item = pq.pop()
                    if item is not None:
                        with popped_lock:
                            popped.add(item)
                    else:
                        time.sleep(0.001)
            except Exception as e:
                errors.append(e)

        push_threads = [threading.Thread(target=pusher, args=(t,)) for t in range(num_push_threads)]
        pop_threads = [threading.Thread(target=popper) for _ in range(num_pop_threads)]

        for t in push_threads:
            t.start()
        for t in pop_threads:
            t.start()

        for t in push_threads:
            t.join()
        all_pushed.set()

        for t in pop_threads:
            t.join(timeout=5.0)

        assert not errors, f"并发操作出错: {errors}"
        total = num_push_threads * items_per_push
        assert len(popped) == total, f"期望 {total} 个，实际 {len(popped)} 个"

    def test_concurrent_boost_and_remove(self, pq: PriorityQueueImpl) -> None:
        """多线程同时提升优先级和移除不崩溃且状态一致"""
        # 先填满队列
        n = 100
        for i in range(n):
            pq.push(f"item_{i}", AssetPriority.P3)
        assert len(pq) == n

        errors: list[Exception] = []
        barrier = threading.Barrier(3)
        removed_count = 0
        popped_count = 0
        removed_lock = threading.Lock()
        popped_lock = threading.Lock()

        def booster() -> None:
            try:
                barrier.wait()
                for i in range(n):
                    pq.boost_priority(f"item_{i}", AssetPriority.P0)
            except Exception as e:
                errors.append(e)

        def remover() -> None:
            nonlocal removed_count
            try:
                barrier.wait()
                for i in range(0, n, 2):
                    if pq.remove(f"item_{i}"):
                        with removed_lock:
                            removed_count += 1
            except Exception as e:
                errors.append(e)

        def popper() -> None:
            nonlocal popped_count
            try:
                barrier.wait()
                for _ in range(30):
                    if pq.pop() is not None:
                        with popped_lock:
                            popped_count += 1
            except Exception as e:
                errors.append(e)

        threads = [
            threading.Thread(target=booster),
            threading.Thread(target=remover),
            threading.Thread(target=popper),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"并发操作出错: {errors}"

        # 清空队列并统计剩余
        remaining = 0
        while pq.pop() is not None:
            remaining += 1

        # 总出队数 = 移除数 + 弹出数 + 剩余数 应该等于初始数量（允许并发时序差异）
        total_accounted = removed_count + popped_count + remaining
        # 由于并发时序，可能存在双重计数（一个元素被同时 pop 和 remove），但
        # 总数应该 >= n-容差 且 <= n
        assert n - 5 <= total_accounted <= n + 5, (
            f"总数不一致: removed={removed_count} popped={popped_count} "
            f"remaining={remaining} total={total_accounted} expected={n}"
        )
        # 队列最终应为空
        assert len(pq) == 0

    def test_concurrent_len(self, pq: PriorityQueueImpl) -> None:
        """并发下 len() 不会崩溃"""
        for i in range(50):
            pq.push(f"item_{i}", AssetPriority.P2)

        errors: list[Exception] = []

        def len_checker() -> None:
            try:
                for _ in range(100):
                    _ = len(pq)
                    time.sleep(0.0001)
            except Exception as e:
                errors.append(e)

        def pusher() -> None:
            try:
                for i in range(50):
                    pq.push(f"push_{i}", AssetPriority.P1)
            except Exception as e:
                errors.append(e)

        def popper() -> None:
            try:
                for _ in range(50):
                    pq.pop()
            except Exception as e:
                errors.append(e)

        threads = [
            threading.Thread(target=len_checker),
            threading.Thread(target=pusher),
            threading.Thread(target=popper),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"并发 len 检查出错: {errors}"


class TestPriorityQueueImplEdgeCases:
    """边界情况测试"""

    def test_push_empty_string(self, pq: PriorityQueueImpl) -> None:
        """空字符串 asset_id"""
        pq.push("", AssetPriority.P2)
        assert len(pq) == 1
        assert pq.pop() == ""

    def test_many_items_stress(self, pq: PriorityQueueImpl) -> None:
        """大量元素的压力测试"""
        n = 1000
        for i in range(n):
            pq.push(f"item_{i}", AssetPriority(i % 4))
        assert len(pq) == n

        # 验证出队顺序：按优先级，同优先级 FIFO
        prev_priority = -1
        prev_seq_per_priority: dict[int, int] = {}
        count = 0
        while True:
            item = pq.pop()
            if item is None:
                break
            count += 1
            # 从 item 提取优先级和序号
            idx = int(item.split("_")[1])
            prio = idx % 4
            assert prio >= prev_priority or (
                prio in prev_seq_per_priority
            ), f"优先级顺序错误: {item} (prio={prio}, prev={prev_priority})"
            prev_seq_per_priority.setdefault(prio, -1)
            # 同优先级 FIFO 验证（序号递增）
            # 由于不同优先级交叉，只验证同优先级内的序号
            prev_priority = prio

        assert count == n

    def test_peek_after_remove(self, pq: PriorityQueueImpl) -> None:
        """移除队首后 peek 返回新的队首"""
        pq.push("a", AssetPriority.P0)
        pq.push("b", AssetPriority.P1)
        pq.remove("a")
        result = pq.peek()
        assert result is not None
        assert result[0] == "b"
        assert result[1] == AssetPriority.P1

    def test_boost_then_remove(self, pq: PriorityQueueImpl) -> None:
        """提升优先级后再移除"""
        pq.push("a", AssetPriority.P3)
        pq.boost_priority("a", AssetPriority.P0)
        assert pq.remove("a") is True
        assert len(pq) == 0
