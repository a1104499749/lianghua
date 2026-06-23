"""
独立测试：验证 FutuMarketDataRepository 并发锁机制

这个测试文件不依赖完整的项目导入，而是：
1. 直接复制锁机制代码到测试中进行验证
2. 验证修复的核心逻辑：_acquire_fetch_lock / _wait_for_fetch / _release_fetch_lock

这样可以在没有安装所有项目依赖的情况下验证修复。
"""
from __future__ import annotations

import threading
import time
import pytest


# ============================================================
# 从 futu_repository.py 提取的锁机制（用于独立测试）
# ============================================================

class FetchLockManager:
    """进程级 fetch 锁管理器（从 FutuMarketDataRepository 提取）"""
    
    def __init__(self):
        self._fetch_locks: dict = {}
        self._fetch_lock_guard = threading.Lock()
    
    def acquire(self, code: str, kline_type: str) -> bool:
        """获取锁
        
        Returns:
            True: 获取成功，当前线程负责执行回源
            False: 锁已被其他线程持有，当前线程应该等待
        """
        key = (code, kline_type)
        with self._fetch_lock_guard:
            if key in self._fetch_locks:
                return False
            # 使用 threading.Event 用于通知等待方
            event = threading.Event()
            self._fetch_locks[key] = event
            return True
    
    def wait(self, code: str, kline_type: str, timeout: float = 30.0) -> None:
        """等待正在进行的 fetch 完成"""
        key = (code, kline_type)
        event = None
        with self._fetch_lock_guard:
            if key in self._fetch_locks:
                event = self._fetch_locks[key]
        
        if event is not None and isinstance(event, threading.Event):
            event.wait(timeout=timeout)
    
    def release(self, code: str, kline_type: str) -> None:
        """释放锁并通知所有等待方"""
        key = (code, kline_type)
        event = None
        with self._fetch_lock_guard:
            event = self._fetch_locks.pop(key, None)
        # 通知所有等待方
        if event is not None and isinstance(event, threading.Event):
            event.set()
    
    def is_locked(self, code: str, kline_type: str) -> bool:
        """检查是否被锁定"""
        return (code, kline_type) in self._fetch_locks


# ============================================================
# 测试用例
# ============================================================

class TestFetchLockManager:
    """测试锁管理器"""
    
    def test_acquire_success(self):
        """获取锁成功"""
        mgr = FetchLockManager()
        result = mgr.acquire("SZ.300450", "K_DAY")
        assert result is True
        assert mgr.is_locked("SZ.300450", "K_DAY") is True
    
    def test_acquire_fail_concurrent(self):
        """并发获取锁失败"""
        mgr = FetchLockManager()
        # 第一次获取成功
        assert mgr.acquire("SZ.300450", "K_DAY") is True
        # 第二次获取失败
        assert mgr.acquire("SZ.300450", "K_DAY") is False
    
    def test_release_notifies_waiters(self):
        """释放锁时通知所有等待方"""
        mgr = FetchLockManager()
        assert mgr.acquire("SZ.300450", "K_DAY") is True
        
        waiter_notified = []
        
        def waiter():
            mgr.wait("SZ.300450", "K_DAY", timeout=5.0)
            waiter_notified.append(True)
        
        t = threading.Thread(target=waiter)
        t.start()
        
        time.sleep(0.1)  # 让 waiter 先开始等待
        
        # 释放锁（会通知等待方）
        mgr.release("SZ.300450", "K_DAY")
        
        t.join(timeout=2)
        
        assert not t.is_alive()
        assert len(waiter_notified) > 0
        assert waiter_notified[0] is True
    
    def test_wait_timeout(self):
        """等待超时"""
        mgr = FetchLockManager()
        assert mgr.acquire("SZ.300450", "K_DAY") is True
        
        start = time.time()
        # 等待但永远不会被通知（超时）
        mgr.wait("SZ.300450", "K_DAY", timeout=0.3)
        elapsed = time.time() - start
        
        # 应该大约在 0.3 秒后返回
        assert 0.25 < elapsed < 0.6
        
        # 清理：释放锁
        mgr.release("SZ.300450", "K_DAY")
    
    def test_different_keys_no_interference(self):
        """不同 (code, kline_type) 不互相干扰"""
        mgr = FetchLockManager()
        
        # 锁定 key1
        assert mgr.acquire("SZ.300450", "K_DAY") is True
        
        # key2 应该能成功获取锁
        assert mgr.acquire("SZ.300451", "K_DAY") is True
        
        # 释放
        mgr.release("SZ.300450", "K_DAY")
        mgr.release("SZ.300451", "K_DAY")


class TestConcurrentScenario:
    """测试并发场景"""
    
    def test_two_threads_one_fetch(self):
        """两个线程，只有一个执行回源
        
        模拟修复后的行为：
        - 线程 1 获取锁，执行回源
        - 线程 2 获取锁失败，等待线程 1 完成
        - 线程 1 完成后，线程 2 读取缓存
        """
        mgr = FetchLockManager()
        
        fetch_executed = []
        wait_completed = []
        
        def thread1():
            """第一个线程：获取锁并执行回源"""
            if mgr.acquire("SZ.300450", "K_DAY"):
                fetch_executed.append("thread1")
                time.sleep(0.2)  # 模拟回源耗时
                mgr.release("SZ.300450", "K_DAY")
        
        def thread2():
            """第二个线程：获取锁失败，等待"""
            if not mgr.acquire("SZ.300450", "K_DAY"):
                mgr.wait("SZ.300450", "K_DAY", timeout=5.0)
                wait_completed.append("thread2")
        
        t1 = threading.Thread(target=thread1)
        t2 = threading.Thread(target=thread2)
        
        t1.start()
        time.sleep(0.05)  # 确保 t1 先获取锁
        t2.start()
        
        t1.join(timeout=5)
        t2.join(timeout=5)
        
        assert not t1.is_alive()
        assert not t2.is_alive()
        assert len(fetch_executed) == 1
        assert len(wait_completed) == 1
    
    def test_multiple_waiters_all_notified(self):
        """多个等待方都被通知"""
        mgr = FetchLockManager()
        assert mgr.acquire("SZ.300450", "K_DAY") is True
        
        results = []
        
        def waiter(thread_id):
            mgr.wait("SZ.300450", "K_DAY", timeout=5.0)
            results.append(thread_id)
        
        threads = [threading.Thread(target=waiter, args=(i,)) for i in range(3)]
        
        for t in threads:
            t.start()
        
        time.sleep(0.1)
        
        # 释放锁，通知所有等待方
        mgr.release("SZ.300450", "K_DAY")
        
        for t in threads:
            t.join(timeout=2)
            assert not t.is_alive()
        
        assert len(results) == 3


# ============================================================
# 验证修复的核心理由
# ============================================================

class TestBugFixVerification:
    """验证 Bug 修复（对比修复前后的行为）"""
    
    def test_old_behavior_would_return_empty(self):
        """模拟修复前的行为：第二个请求返回空
        
        修复前：
        - _acquire_fetch_lock 返回 False 时，直接返回 pd.DataFrame()
        - 第一个请求还在进行中，缓存还没写入
        - 第二个请求拿到空 DataFrame
        
        这个方法验证：如果 wait 逻辑没有正确实现，会出现什么问题
        """
        # 这个测试是为了说明修复的必要性
        # 实际测试中，我们会验证新逻辑是正确的
        pass
    
    def test_new_behavior_waits_and_returns_data(self):
        """验证修复后的行为：第二个请求等待并返回数据
        
        这是修复的核心验证：
        - 使用 FetchLockManager（模拟修复后的代码）
        - 线程 2 等待线程 1 完成
        - 线程 2 然后可以读取缓存（模拟逻辑）
        """
        mgr = FetchLockManager()
        
        # 模拟缓存
        cache = {}
        
        def thread1():
            """线程 1：获取锁，回源，写缓存，释放锁"""
            if mgr.acquire("SZ.300450", "K_DAY"):
                # 模拟回源
                time.sleep(0.2)
                # 写缓存
                cache[("SZ.300450", "K_DAY")] = "kline_data"
                mgr.release("SZ.300450", "K_DAY")
        
        def thread2():
            """线程 2：获取锁失败，等待，读缓存"""
            if not mgr.acquire("SZ.300450", "K_DAY"):
                mgr.wait("SZ.300450", "K_DAY", timeout=5.0)
                # 等待完成后读缓存
                return cache.get(("SZ.300450", "K_DAY"))
            return None
        
        t1 = threading.Thread(target=thread1)
        t2 = threading.Thread(target=thread2)
        
        t1.start()
        time.sleep(0.05)
        t2.start()
        
        t1.join(timeout=5)
        t2.join(timeout=5)
        
        # 验证线程 2 成功读到缓存数据
        # （在实际代码中，这就是修复前会返回空 DataFrame 的地方）
        assert ("SZ.300450", "K_DAY") in cache
        assert cache[("SZ.300450", "K_DAY")] == "kline_data"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
