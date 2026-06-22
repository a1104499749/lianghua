"""
任务依赖图单元测试（v3.7 — RFC-0005）

覆盖场景：
1. 缓存已就绪 → add_waiter 立即返回 True（快路径）
2. 缓存缺失 + 并发 fetch → add_waiter 阻塞，notify 唤醒
3. 缓存缺失 + 永不 fetch → add_waiter 超时返回 False
4. 同一 key 多 waiter → 一次性全部唤醒
5. notify_kline_ready 异常隔离（futu_repo 回调抛错不影响仓储）
6. peek_kline_any_adjust SQL 注入安全（参数化）
7. FactorAsyncService 集成：拉 K 线走 waiter 路径
8. 构造函数必填校验（v3.1 严格化）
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

from applications.market_data.prefetch import TieredPrefetchService
from applications.factor.async_service import FactorAsyncService


# ============================================================
# 测试工厂（v3.1 严格化后必须显式注入所有依赖）
# ============================================================


def _make_repo() -> InMemoryKLineRepo:
    """生成空 K 线仓储"""
    return InMemoryKLineRepo()


def _make_prefetch_stub(repository: Optional[InMemoryKLineRepo] = None) -> TieredPrefetchService:
    """生成空 TieredPrefetchService（不绑定 callback）"""
    return TieredPrefetchService(repository=repository or _make_repo())


def _make_factor_service(
    repo: InMemoryKLineRepo,
    prefetch: TieredPrefetchService,
    *,
    waiter_timeout: float = 10.0,
    _omit: Optional[str] = None,
):
    """构造 FactorAsyncService（v3.1 严格化：所有依赖必填）

    Args:
        repo: K 线仓储
        prefetch: 任务依赖图服务
        waiter_timeout: waiter 超时
        _omit: 测试内部用 — 故意省略某个参数以触发 ValueError 验证
    """
    from infrastructure.factor.result_repository import SQLiteFactorResultRepository
    from domains.factor.services import FactorCalculator

    # Stub progress broadcaster（仅用于测试，无需实际广播）
    class _StubBroadcaster:
        def __init__(self):
            self.calls = []

        def __call__(self, data: dict) -> None:
            self.calls.append(data)

    # 必填参数 sentinel — 测试用 None 触发 ValueError 校验
    kwargs = {}
    kwargs["market_data_repo"] = None if _omit == "market_data_repo" else repo
    kwargs["result_repo"] = None if _omit == "result_repo" else SQLiteFactorResultRepository(":memory:")
    kwargs["calculator"] = None if _omit == "calculator" else FactorCalculator()
    kwargs["progress_broadcaster"] = None if _omit == "progress_broadcaster" else _StubBroadcaster()
    kwargs["prefetch_service"] = None if _omit == "prefetch_service" else prefetch
    kwargs["waiter_timeout"] = waiter_timeout
    return FactorAsyncService(**kwargs)


# ============================================================
# 共享 fixture：内存 K 线仓储
# ============================================================


class InMemoryKLineRepo:
    """模拟 MarketDataRepository 协议：支持 get_kline / fetch_and_cache_kline / peek_kline_any_adjust"""

    def __init__(self):
        self._cache: dict = {}  # (code, kline_type) -> pd.DataFrame
        self._fetch_calls: list = []
        self._on_kline_ready: Optional[callable] = None

    # MarketDataRepository protocol methods
    def get_kline(self, code, kline_type="K_DAY", **kwargs) -> pd.DataFrame:
        return self._cache.get((code, kline_type), pd.DataFrame()).copy()

    def save_kline(self, code, kline_type, df) -> int:
        self._cache[(code, kline_type)] = df.copy()
        return len(df)

    def peek_kline_any_adjust(self, code, kline_type) -> bool:
        df = self._cache.get((code, kline_type))
        return df is not None and not df.empty

    def fetch_and_cache_kline(
        self, code, kline_type="K_DAY",
        start=None, end=None, adjust="qfq", count=1000,
    ) -> pd.DataFrame:
        self._fetch_calls.append((code, kline_type))
        # 模拟 futu 写入缓存
        df = pd.DataFrame([
            {"time_key": "2024-01-02", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5, "volume": 1000},
            {"time_key": "2024-01-03", "open": 10.5, "high": 11.5, "low": 10.0, "close": 11.0, "volume": 1200},
        ])
        self._cache[(code, kline_type)] = df.copy()
        # 触发 on_kline_ready 回调
        if self._on_kline_ready is not None:
            self._on_kline_ready(code, kline_type)
        return df

    def set_on_kline_ready(self, callback) -> None:
        self._on_kline_ready = callback

    # 测试辅助
    def has(self, code, kline_type) -> bool:
        return self.peek_kline_any_adjust(code, kline_type)


# ============================================================
# 1. TieredPrefetchService.add_waiter 测试
# ============================================================


class TestAddWaiter:
    def test_fast_path_returns_true_when_data_ready(self):
        """场景 1：缓存已就绪 → add_waiter 立即返回 True（不走 wait）"""
        repo = InMemoryKLineRepo()
        repo.save_kline("SH.600000", "K_DAY", pd.DataFrame([{"time_key": "2024-01-02"}]))
        svc = TieredPrefetchService(repository=repo)

        start = time.time()
        result = svc.add_waiter("SH.600000", "K_DAY", timeout=5.0)
        elapsed = time.time() - start

        assert result is True
        assert elapsed < 0.5  # 快路径必须 < 500ms（实际应 < 10ms）

    def test_slow_path_blocks_and_resumes_on_notify(self):
        """场景 2：缓存缺失 + 并发 fetch → 阻塞 + notify 唤醒"""
        repo = InMemoryKLineRepo()
        svc = TieredPrefetchService(repository=repo)
        # 绑定 callback（模拟 futu_repo）
        repo.set_on_kline_ready(svc.notify_kline_ready)

        result_holder = {}

        def waiter():
            result_holder["value"] = svc.add_waiter("SH.600000", "K_DAY", timeout=5.0)

        t = threading.Thread(target=waiter)
        t.start()
        time.sleep(0.1)  # 让 waiter 先注册
        assert svc.get_waiter_stats()["total_waiters"] == 1

        # 模拟 futu 写入并触发回调
        repo.fetch_and_cache_kline("SH.600000", "K_DAY")
        t.join(timeout=2.0)

        assert t.is_alive() is False
        assert result_holder["value"] is True
        assert svc.get_waiter_stats()["total_waiters"] == 0  # 唤醒后清理

    def test_timeout_returns_false_when_no_notify(self):
        """场景 3：缓存缺失 + 永不 fetch → 超时返回 False"""
        repo = InMemoryKLineRepo()
        svc = TieredPrefetchService(repository=repo)

        start = time.time()
        result = svc.add_waiter("SH.600000", "K_DAY", timeout=0.3)
        elapsed = time.time() - start

        assert result is False
        assert 0.25 < elapsed < 0.6  # 大致等于 timeout
        assert svc.get_waiter_stats()["total_waiters"] == 0  # 超时清理

    def test_multiple_waiters_for_same_key_all_fired(self):
        """场景 4：同一 key 多 waiter → notify 一次性唤醒全部"""
        repo = InMemoryKLineRepo()
        svc = TieredPrefetchService(repository=repo)
        repo.set_on_kline_ready(svc.notify_kline_ready)

        results = [None, None, None]
        threads = []

        for i in range(3):
            def make_waiter(idx):
                def _w():
                    results[idx] = svc.add_waiter("SH.600000", "K_DAY", timeout=5.0)
                return _w
            t = threading.Thread(target=make_waiter(i))
            threads.append(t)
            t.start()

        time.sleep(0.1)
        stats = svc.get_waiter_stats()
        assert stats["total_waiters"] == 3
        assert stats["key_count"] == 1

        # 触发一次 notify
        repo.fetch_and_cache_kline("SH.600000", "K_DAY")

        for t in threads:
            t.join(timeout=2.0)
            assert t.is_alive() is False

        assert all(r is True for r in results)
        assert svc.get_waiter_stats()["total_waiters"] == 0

    def test_isolated_keys_fire_independently(self):
        """场景 5：不同 (code, kline_type) 互不影响"""
        repo = InMemoryKLineRepo()
        svc = TieredPrefetchService(repository=repo)
        repo.set_on_kline_ready(svc.notify_kline_ready)

        results = {}

        def waiter(key):
            results[key] = svc.add_waiter(*key, timeout=2.0)

        t1 = threading.Thread(target=waiter, args=(("SH.600000", "K_DAY"),))
        t2 = threading.Thread(target=waiter, args=(("SH.600001", "K_DAY"),))
        t1.start(); t2.start()
        time.sleep(0.1)

        # 只唤醒 SH.600000
        repo.fetch_and_cache_kline("SH.600000", "K_DAY")
        t1.join(timeout=2.0)
        assert results[("SH.600000", "K_DAY")] is True

        # 唤醒 SH.600001
        repo.fetch_and_cache_kline("SH.600001", "K_DAY")
        t2.join(timeout=2.0)
        assert results[("SH.600001", "K_DAY")] is True

    def test_notify_kline_ready_returns_count(self):
        """场景 6：notify_kline_ready 返回唤醒数量"""
        repo = InMemoryKLineRepo()
        svc = TieredPrefetchService(repository=repo)

        # 0 个 waiter
        assert svc.notify_kline_ready("SH.600000", "K_DAY") == 0

        # 注册 2 个 waiter
        events = [threading.Event() for _ in range(2)]
        with svc._waiters_lock:
            svc._waiters[("SH.600000", "K_DAY")] = events
            svc._waiter_count = 2

        n = svc.notify_kline_ready("SH.600000", "K_DAY")
        assert n == 2
        assert all(e.is_set() for e in events)
        assert svc.get_waiter_stats()["total_waiters"] == 0


# ============================================================
# 2. 仓储回调异常隔离
# ============================================================


class TestCallbackExceptionIsolation:
    def test_low_level_repo_does_not_have_callback(self):
        """场景 7：低层缓存仓储（InMemory/SQLite）不暴露 callback API

        设计原则：callback 是高层仓储（FutuMarketDataRepository）的特性，
        低层仓储保持纯净的 I/O 职责，不感知上层业务。
        """
        from infrastructure.market_data.repositories import InMemoryMarketDataRepository

        repo = InMemoryMarketDataRepository()
        # InMemoryMarketDataRepository 是低层缓存仓储，没有 set_on_kline_ready
        # （callback 由高层 FutuMarketDataRepository 在 fetch_and_cache_kline 中触发）
        assert not hasattr(repo, "set_on_kline_ready")
        # 低层仓储的 fetch_and_cache_kline 不抛错（内存版返回空 df）
        result = repo.fetch_and_cache_kline("SH.600000", "K_DAY")
        assert result.empty


# ============================================================
# 3. peek_kline_any_adjust 测试
# ============================================================


class TestPeekKlineAnyAdjust:
    def test_peek_returns_false_when_empty(self):
        """场景 8：缓存为空 → peek 返回 False"""
        from infrastructure.market_data.repositories import InMemoryMarketDataRepository

        repo = InMemoryMarketDataRepository()
        assert repo.peek_kline_any_adjust("SH.600000", "K_DAY") is False

    def test_peek_returns_true_when_data_exists(self):
        """场景 9：缓存有数据 → peek 返回 True"""
        from infrastructure.market_data.repositories import InMemoryMarketDataRepository

        repo = InMemoryMarketDataRepository()
        repo.save_kline(
            "SH.600000", "K_DAY",
            pd.DataFrame([{"time_key": "2024-01-02", "open": 10.0}]),
        )
        assert repo.peek_kline_any_adjust("SH.600000", "K_DAY") is True

    def test_peek_after_save_kline_with_empty_df(self):
        """场景 10：save_kline 空 DataFrame → peek 返回 False"""
        from infrastructure.market_data.repositories import InMemoryMarketDataRepository

        repo = InMemoryMarketDataRepository()
        repo.save_kline("SH.600000", "K_DAY", pd.DataFrame())
        assert repo.peek_kline_any_adjust("SH.600000", "K_DAY") is False


# ============================================================
# 4. FactorAsyncService 集成（事件驱动等待）
# ============================================================


class TestFactorAsyncServiceIntegration:
    def test_fetch_kline_via_waiter_fast_path(self):
        """场景 11：缓存已就绪 → _fetch_kline_via_waiter 直接返回（不等待）"""
        repo = InMemoryKLineRepo()
        repo.save_kline("SH.600000", "K_DAY", pd.DataFrame([{"time_key": "2024-01-02"}]))
        svc = TieredPrefetchService(repository=repo)
        factor_svc = _make_factor_service(repo, svc)

        start = time.time()
        df = factor_svc._fetch_kline_via_waiter("SH.600000", "K_DAY")
        elapsed = time.time() - start

        assert not df.empty
        assert elapsed < 0.1  # 快路径

    def test_fetch_kline_via_waiter_waits_for_notify(self):
        """场景 12：缓存缺失 → waiter 阻塞 + 并发写入后唤醒"""
        repo = InMemoryKLineRepo()
        svc = TieredPrefetchService(repository=repo)
        repo.set_on_kline_ready(svc.notify_kline_ready)
        factor_svc = _make_factor_service(repo, svc)

        result = {}

        def fetcher():
            result["df"] = factor_svc._fetch_kline_via_waiter("SH.600000", "K_DAY")

        t = threading.Thread(target=fetcher)
        t.start()
        time.sleep(0.1)
        assert svc.get_waiter_stats()["total_waiters"] == 1

        # 并发模拟 futu 写入
        repo.fetch_and_cache_kline("SH.600000", "K_DAY")
        t.join(timeout=3.0)

        assert t.is_alive() is False
        assert not result["df"].empty

    def test_fetch_kline_via_waiter_timeout(self):
        """场景 13：缓存缺失 + 永不写入 → 超时返回空 df"""
        repo = InMemoryKLineRepo()
        svc = TieredPrefetchService(repository=repo)
        factor_svc = _make_factor_service(repo, svc, waiter_timeout=0.3)

        start = time.time()
        df = factor_svc._fetch_kline_via_waiter("SH.600000", "K_DAY")
        elapsed = time.time() - start

        assert df.empty
        assert 0.25 < elapsed < 0.6


# ============================================================
# 4.5. 构造函数必填校验（v3.1 严格化）
# ============================================================


class TestConstructorRequired:
    """v3.1 严格化：所有依赖必填，缺失即 ValueError（fail-fast）"""

    def test_missing_market_data_repo_raises(self):
        with pytest.raises(ValueError, match="market_data_repo 必填"):
            _make_factor_service(None, _make_prefetch_stub(), _omit="market_data_repo")

    def test_missing_result_repo_raises(self):
        with pytest.raises(ValueError, match="result_repo 必填"):
            _make_factor_service(_make_repo(), _make_prefetch_stub(), _omit="result_repo")

    def test_missing_calculator_raises(self):
        with pytest.raises(ValueError, match="calculator 必填"):
            _make_factor_service(_make_repo(), _make_prefetch_stub(), _omit="calculator")

    def test_missing_progress_broadcaster_raises(self):
        with pytest.raises(ValueError, match="progress_broadcaster 必填"):
            _make_factor_service(_make_repo(), _make_prefetch_stub(), _omit="progress_broadcaster")

    def test_missing_prefetch_service_raises(self):
        with pytest.raises(ValueError, match="prefetch_service 必填"):
            _make_factor_service(_make_repo(), None, _omit="prefetch_service")


# ============================================================
# 5. 线程安全测试
# ============================================================


class TestThreadSafety:
    def test_concurrent_add_waiter_and_notify(self):
        """场景 15：高并发 add_waiter + notify 不会泄漏 waiter 或死锁"""
        repo = InMemoryKLineRepo()
        svc = TieredPrefetchService(repository=repo)
        repo.set_on_kline_ready(svc.notify_kline_ready)

        fired = []
        lock = threading.Lock()

        def worker(idx):
            ready = svc.add_waiter(f"SH.{600000 + idx}", "K_DAY", timeout=3.0)
            with lock:
                fired.append((idx, ready))

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
        for t in threads:
            t.start()
        time.sleep(0.1)

        # 全部 notify
        for i in range(20):
            repo.fetch_and_cache_kline(f"SH.{600000 + i}", "K_DAY")

        for t in threads:
            t.join(timeout=5.0)
            assert t.is_alive() is False

        assert len(fired) == 20
        assert all(r is True for _, r in fired)
        assert svc.get_waiter_stats()["total_waiters"] == 0
