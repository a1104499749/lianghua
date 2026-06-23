"""
FutuMarketDataRepository 并发获取测试（回归测试）

验证 v2.9 修复的竞态条件：
- 并发请求相同 (code, kline_type) 时，第二个请求等待第一个完成
- 超时时（30 秒）正确处理
- 正常流程（无并发）不受影响
- _acquire_fetch_lock / _wait_for_fetch / _release_fetch_lock 协同正确

使用真实 FutuMarketDataRepository + mock FutuClient 和 SQLite 缓存。
"""
from __future__ import annotations

import os
import sys
import threading
import time
from typing import Optional

import pandas as pd
import pytest

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from infrastructure.market_data.futu_repository import FutuMarketDataRepository


# ============================================================
# Mock 工具
# ============================================================

class MockFutuClient:
    """模拟 FutuClient，不依赖真实 OpenD"""
    def __init__(self):
        self.calls = []
        self._available = True
    
    def is_opend_available(self) -> bool:
        return self._available
    
    def get_history_kline(self, code, start=None, end=None, ktype="K_DAY", autype="qfq", max_count=1000):
        """模拟返回 K 线数据"""
        self.calls.append((code, ktype, start, end))
        df = pd.DataFrame([
            {"time_key": "2024-01-02", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5, "volume": 1000, "turnover": 10500},
            {"time_key": "2024-01-03", "open": 10.5, "high": 11.5, "low": 10.0, "close": 11.0, "volume": 1200, "turnover": 13200},
            {"time_key": "2024-01-04", "open": 11.0, "high": 12.0, "low": 10.5, "close": 11.8, "volume": 1100, "turnover": 12980},
        ])
        return True, df
    
    def get_market_snapshot(self, codes):
        return True, pd.DataFrame()
    
    def search_stock(self, keyword):
        return True, pd.DataFrame()


class InMemoryCacheRepo:
    """模拟 SQLiteMarketDataRepository（内存版，用于测试）"""
    def __init__(self):
        self._cache: dict = {}  # (code, kline_type, adjust) -> pd.DataFrame
    
    def get_kline(self, code, kline_type="K_DAY", start=None, end=None, adjust="NONE", count=0):
        key = (code, kline_type, adjust)
        df = self._cache.get(key)
        if df is None or df.empty:
            return pd.DataFrame()
        result = df.copy()
        if count > 0 and len(result) > count:
            result = result.tail(count).reset_index(drop=True)
        return result
    
    def save_kline(self, code, kline_type, df) -> int:
        # 从 df 中读取 adjust_type（如果有）
        adjust = "NONE"
        if "adjust_type" in df.columns:
            adjust = df["adjust_type"].iloc[0]
        key = (code, kline_type, adjust)
        self._cache[key] = df.copy()
        return len(df)
    
    def peek_kline_any_adjust(self, code, kline_type) -> bool:
        for (c, k, _) in self._cache:
            if c == code and k == kline_type:
                df = self._cache[(c, k, _)]
                if not df.empty:
                    return True
        return False
    
    def clear_kline(self, code=None, kline_type=None) -> int:
        if code is None and kline_type is None:
            self._cache.clear()
            return 999
        removed = 0
        keys_to_remove = []
        for (c, k, a) in self._cache:
            if (code is None or c == code) and (kline_type is None or k == kline_type):
                keys_to_remove.append((c, k, a))
        for key in keys_to_remove:
            del self._cache[key]
            removed += 1
        return removed


# ============================================================
# 测试固件
# ============================================================

@pytest.fixture
def repo():
    """创建 FutuMarketDataRepository（使用 mock）"""
    futu_client = MockFutuClient()
    cache_repo = InMemoryCacheRepo()
    return FutuMarketDataRepository(
        futu_client=futu_client,
        cache_repo=cache_repo,
        auto_fetch_on_cache_miss=True,
    )


# ============================================================
# 1. 正常流程测试（无并发）
# ============================================================

class TestNormalFlow:
    """验证无并发时，正常流程不受影响"""
    
    def test_first_fetch_returns_data(self, repo):
        """首次获取：缓存缺失 → 回源 futu-api → 返回数据"""
        df = repo.get_kline("SZ.300450", "K_DAY", adjust="NONE", count=218)
        
        assert not df.empty
        assert len(df) == 3  # Mock 返回 3 条
        assert "time_key" in df.columns
        assert "close" in df.columns
    
    def test_second_fetch_uses_cache(self, repo):
        """第二次获取：缓存命中 → 直接返回缓存（去重保护）"""
        # 第一次：回源
        df1 = repo.get_kline("SZ.300450", "K_DAY", adjust="NONE", count=218)
        assert not df1.empty
        
        # 等待去重标记生效（模拟时间流逝）
        time.sleep(1)
        
        # 第二次：应该命中 5 分钟去重，走缓存
        df2 = repo.get_kline("SZ.300450", "K_DAY", adjust="NONE", count=218)
        # 去重后会返回缓存数据
        assert not df2.empty
    
    def test_fetch_lock_released_after_success(self, repo):
        """验证 fetch 锁在成功后被释放"""
        key = ("SZ.300450", "K_DAY")
        
        # 获取前：锁不存在
        assert key not in repo._fetch_locks
        
        # 获取 K 线
        df = repo.get_kline("SZ.300450", "K_DAY")
        
        assert not df.empty
        # 获取后：锁应该被释放
        assert key not in repo._fetch_locks


# ============================================================
# 2. 并发获取测试（核心回归测试）
# ============================================================

class TestConcurrentFetch:
    """验证并发请求时，第二个请求等待第一个完成"""
    
    def test_concurrent_requests_second_waits_for_first(self):
        """场景 1：两个并发请求相同 (code, kline_type)
        
        预期行为（修复后）：
        - 请求 1 获取锁，执行回源
        - 请求 2 获取锁失败，等待请求 1 完成
        - 请求 1 完成後，请求 2 读取缓存并返回数据
        """
        futu_client = MockFutuClient()
        cache_repo = InMemoryCacheRepo()
        repo = FutuMarketDataRepository(
            futu_client=futu_client,
            cache_repo=cache_repo,
            auto_fetch_on_cache_miss=True,
        )
        
        results = {}
        errors = {}
        
        def fetch_kline(thread_id):
            try:
                df = repo.get_kline("SZ.300450", "K_DAY", adjust="NONE", count=218)
                results[thread_id] = df
            except Exception as e:
                errors[thread_id] = str(e)
        
        # 创建两个线程同时请求
        t1 = threading.Thread(target=fetch_kline, args=(1,))
        t2 = threading.Thread(target=fetch_kline, args=(2,))
        
        start = time.time()
        t1.start()
        t2.start()
        
        t1.join(timeout=10)
        t2.join(timeout=10)
        
        elapsed = time.time() - start
        
        # 验证：
        # 1. 两个线程都完成
        assert not t1.is_alive(), "Thread 1 timed out"
        assert not t2.is_alive(), "Thread 2 timed out"
        
        # 2. 没有错误
        assert 1 not in errors, f"Thread 1 error: {errors.get(1)}"
        assert 2 not in errors, f"Thread 2 error: {errors.get(2)}"
        
        # 3. 两个请求都返回数据（修复前，第二个请求会返回空 DataFrame）
        assert 1 in results, "Thread 1 should have a result"
        assert 2 in results, "Thread 2 should have a result"
        assert not results[1].empty, "Thread 1 should return data"
        assert not results[2].empty, "Thread 2 should return data (THIS WAS THE BUG)"
        
        # 4. futu-api 只被调用一次（第二个请求走缓存）
        assert len(futu_client.calls) == 1, \
            f"Futu API should be called only once, but was called {len(futu_client.calls)} times"
        
        print(f"✓ Concurrent test passed in {elapsed:.2f}s, futu calls: {len(futu_client.calls)}")
    
    def test_three_concurrent_requests_all_succeed(self):
        """场景 2：三个并发请求，全部成功返回数据"""
        futu_client = MockFutuClient()
        cache_repo = InMemoryCacheRepo()
        repo = FutuMarketDataRepository(
            futu_client=futu_client,
            cache_repo=cache_repo,
            auto_fetch_on_cache_miss=True,
        )
        
        results = {}
        errors = {}
        
        def fetch_kline(thread_id):
            try:
                df = repo.get_kline("SZ.300450", "K_DAY", adjust="NONE", count=218)
                results[thread_id] = df
            except Exception as e:
                errors[thread_id] = str(e)
        
        threads = [threading.Thread(target=fetch_kline, args=(i,)) for i in range(3)]
        
        for t in threads:
            t.start()
        
        for t in threads:
            t.join(timeout=10)
        
        # 验证所有线程都成功
        for i in range(3):
            assert not threads[i].is_alive(), f"Thread {i} timed out"
            assert i in results, f"Thread {i} should have a result"
            assert not results[i].empty, f"Thread {i} should return data"
        
        # futu-api 只被调用一次
        assert len(futu_client.calls) == 1, \
            f"Expected 1 futu call, got {len(futu_client.calls)}"
    
    def test_different_keys_no_wait(self):
        """场景 3：不同 (code, kline_type) 不互相等待"""
        futu_client = MockFutuClient()
        cache_repo = InMemoryCacheRepo()
        repo = FutuMarketDataRepository(
            futu_client=futu_client,
            cache_repo=cache_repo,
            auto_fetch_on_cache_miss=True,
        )
        
        results = {}
        
        def fetch_kline(code, thread_id):
            df = repo.get_kline(code, "K_DAY", adjust="NONE", count=218)
            results[thread_id] = df
        
        # 两个不同股票代码
        t1 = threading.Thread(target=fetch_kline, args=("SZ.300450", 1))
        t2 = threading.Thread(target=fetch_kline, args=("SZ.300451", 2))
        
        t1.start()
        t2.start()
        
        t1.join(timeout=10)
        t2.join(timeout=10)
        
        assert not t1.is_alive()
        assert not t2.is_alive()
        assert not results[1].empty
        assert not results[2].empty
        
        # 两个不同代码应该分别调用 futu-api
        assert len(futu_client.calls) == 2, \
            f"Expected 2 futu calls for different codes, got {len(futu_client.calls)}"


# ============================================================
# 3. 锁机制单元测试
# ============================================================

class TestFetchLockMechanism:
    """测试 _acquire_fetch_lock / _wait_for_fetch / _release_fetch_lock"""
    
    def test_acquire_lock_success(self, repo):
        """获取锁成功"""
        result = repo._acquire_fetch_lock("SZ.300450", "K_DAY")
        assert result is True
        assert ("SZ.300450", "K_DAY") in repo._fetch_locks
    
    def test_acquire_lock_fail_concurrent(self, repo):
        """并发获取锁失败"""
        # 第一次获取成功
        assert repo._acquire_fetch_lock("SZ.300450", "K_DAY") is True
        
        # 第二次获取失败
        assert repo._acquire_fetch_lock("SZ.300450", "K_DAY") is False
    
    def test_wait_for_fetch_success(self, repo):
        """等待 fetch 完成"""
        # 获取锁
        assert repo._acquire_fetch_lock("SZ.300450", "K_DAY") is True
        
        result = {}
        
        def waiter():
            # 等待 fetch 完成
            repo._wait_for_fetch("SZ.300450", "K_DAY", timeout=5.0)
            result["waited"] = True
        
        t = threading.Thread(target=waiter)
        t.start()
        
        time.sleep(0.1)  # 让 waiter 先开始等待
        
        # 释放锁（会通知所有等待方）
        repo._release_fetch_lock("SZ.300450", "K_DAY")
        
        t.join(timeout=2)
        
        assert not t.is_alive()
        assert result.get("waited") is True
    
    def test_wait_for_fetch_timeout(self, repo):
        """等待超时"""
        # 获取锁但不释放
        assert repo._acquire_fetch_lock("SZ.300450", "K_DAY") is True
        
        start = time.time()
        # 等待但永远不会被通知（超时）
        repo._wait_for_fetch("SZ.300450", "K_DAY", timeout=0.3)
        elapsed = time.time() - start
        
        # 应该大约在 0.3 秒后返回
        assert 0.25 < elapsed < 0.6
        
        # 清理：释放锁
        repo._release_fetch_lock("SZ.300450", "K_DAY")
    
    def test_release_lock_notifies_waiters(self, repo):
        """释放锁时通知所有等待方"""
        assert repo._acquire_fetch_lock("SZ.300450", "K_DAY") is True
        
        event_was_set = []
        
        def waiter():
            # 检查 event 是否被 set
            key = ("SZ.300450", "K_DAY")
            with repo._fetch_lock_guard:
                event = repo._fetch_locks.get(key)
            if event:
                event.wait(timeout=5.0)
                event_was_set.append(event.is_set())
        
        t = threading.Thread(target=waiter)
        t.start()
        
        time.sleep(0.1)
        
        # 释放锁
        repo._release_fetch_lock("SZ.300450", "K_DAY")
        
        t.join(timeout=2)
        
        assert not t.is_alive()
        assert len(event_was_set) > 0
        assert event_was_set[0] is True


# ============================================================
# 4. 集成测试：模拟真实回源流程
# ============================================================

class TestIntegration:
    """集成测试：验证完整的 get_kline 流程"""
    
    def test_cache_miss_then_hit_in_concurrent_scenario(self):
        """场景：并发请求，第一个回源写入缓存，第二个读缓存
        
        这是修复的核心场景：
        修复前：第二个请求返回空 DataFrame
        修复后：第二个请求等待第一个完成，然后读缓存返回数据
        """
        futu_client = MockFutuClient()
        cache_repo = InMemoryCacheRepo()
        repo = FutuMarketDataRepository(
            futu_client=futu_client,
            cache_repo=cache_repo,
            auto_fetch_on_cache_miss=True,
        )
        
        # 验证初始状态：缓存为空
        df_initial = cache_repo.get_kline("SZ.300450", "K_DAY", adjust="NONE")
        assert df_initial.empty
        
        fetch_order = []
        
        def tracked_fetch(thread_id):
            fetch_order.append(f"start-{thread_id}")
            df = repo.get_kline("SZ.300450", "K_DAY", adjust="NONE", count=218)
            fetch_order.append(f"end-{thread_id}")
            return df
        
        results = {}
        
        def fetch_and_record(thread_id):
            df = tracked_fetch(thread_id)
            results[thread_id] = df
        
        # 并发请求
        t1 = threading.Thread(target=fetch_and_record, args=(1,))
        t2 = threading.Thread(target=fetch_and_record, args=(2,))
        
        t1.start()
        time.sleep(0.05)  # 确保 t1 先获取锁
        t2.start()
        
        t1.join(timeout=10)
        t2.join(timeout=10)
        
        # 验证：
        # 1. 两个请求都返回数据
        assert not results[1].empty, "Thread 1 should return data"
        assert not results[2].empty, "Thread 2 should return data"
        
        # 2. 缓存现在非空
        df_cached = cache_repo.get_kline("SZ.300450", "K_DAY", adjust="NONE")
        assert not df_cached.empty, "Cache should be populated after first fetch"
        
        # 3. futu-api 只调用一次
        assert len(futu_client.calls) == 1, \
            f"Futu API should be called once, got {len(futu_client.calls)} calls"
        
        print(f"✓ Integration test passed. Fetch order: {fetch_order}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
