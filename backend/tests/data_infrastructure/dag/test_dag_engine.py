"""
DAG 引擎实现测试（Phase 1）

验证 DAGEngineImpl 的完整行为：
- 基本提交和状态转换
- 依赖等待与自动执行
- 失效传播
- waiter 机制
- 优先级调度
- 取消与错误处理
- 循环依赖检测
- 并发安全
"""
from __future__ import annotations

import threading
import time
from typing import Callable, Optional

import pytest

from data_infrastructure.assets.base import AssetPriority, AssetStatus, AssetType, DataAsset
from data_infrastructure.dag.engine import DAGEngineImpl, _is_valid_transition
from data_infrastructure.dag.providers.base import DataProvider
from data_infrastructure.dag.providers.registry import ProviderRegistry
from event_bus import EventBus


# ────────── 测试辅助工具 ──────────


class FakeProvider(DataProvider):
    """模拟 Provider，可配置加载行为

    支持：
    - 自定义加载延迟（模拟耗时操作）
    - 自定义返回数据
    - 模拟加载失败
    - 记录调用次数和参数
    """

    def __init__(
        self,
        data: object = None,
        delay: float = 0.0,
        fail: bool = False,
        fail_message: str = "加载失败",
    ) -> None:
        self.data = data if data is not None else {"loaded": True}
        self.delay = delay
        self.fail = fail
        self.fail_message = fail_message
        self.calls: list[str] = []
        self.cancel_calls: list[str] = []
        self._cancel_flag: dict[str, bool] = {}
        self._progress: dict[str, float] = {}

    def load_asset(
        self,
        asset_id: str,
        on_progress: Optional[Callable[[float], None]] = None,
    ) -> object:
        self.calls.append(asset_id)
        self._cancel_flag[asset_id] = False

        if self.delay > 0:
            # 分段 sleep 以便可被取消
            total = self.delay
            step = 0.01
            elapsed = 0.0
            while elapsed < total and not self._cancel_flag.get(asset_id, False):
                time.sleep(min(step, total - elapsed))
                elapsed += step
                if on_progress:
                    on_progress(min(elapsed / total, 1.0))
                self._progress[asset_id] = min(elapsed / total, 1.0)

        if self._cancel_flag.get(asset_id, False):
            raise RuntimeError(f"{asset_id} 被取消")

        if self.fail:
            raise RuntimeError(self.fail_message)

        if on_progress:
            on_progress(1.0)
        self._progress[asset_id] = 1.0
        return self.data

    def cancel(self, asset_id: str) -> bool:
        self.cancel_calls.append(asset_id)
        self._cancel_flag[asset_id] = True
        return True

    def get_progress(self, asset_id: str) -> float:
        return self._progress.get(asset_id, 0.0)


@pytest.fixture
def providers() -> ProviderRegistry:
    """Provider 注册表 fixture"""
    reg = ProviderRegistry()
    reg.register("kline", FakeProvider(data={"kline": "data"}))
    reg.register("factor", FakeProvider(data={"factor": "value"}))
    reg.register("signal", FakeProvider(data={"signal": "buy"}))
    return reg


@pytest.fixture
def event_bus() -> EventBus:
    """独立的事件总线 fixture（避免影响全局）"""
    return EventBus()


@pytest.fixture
def engine(providers: ProviderRegistry, event_bus: EventBus) -> DAGEngineImpl:
    """DAG 引擎 fixture（自动启动和停止）"""
    eng = DAGEngineImpl(providers=providers, event_bus_instance=event_bus)
    yield eng
    eng.stop()


def _wait_until(condition: Callable[[], bool], timeout: float = 5.0, interval: float = 0.01) -> bool:
    """等待条件满足"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if condition():
            return True
        time.sleep(interval)
    return False


# ────────── 状态转换合法性测试 ──────────


class TestValidTransitions:
    """状态转换合法性测试"""

    def test_pending_to_loading(self) -> None:
        assert _is_valid_transition(AssetStatus.PENDING, AssetStatus.LOADING) is True

    def test_pending_to_error(self) -> None:
        assert _is_valid_transition(AssetStatus.PENDING, AssetStatus.ERROR) is True

    def test_pending_to_ready_invalid(self) -> None:
        assert _is_valid_transition(AssetStatus.PENDING, AssetStatus.READY) is False

    def test_loading_to_ready(self) -> None:
        assert _is_valid_transition(AssetStatus.LOADING, AssetStatus.READY) is True

    def test_loading_to_error(self) -> None:
        assert _is_valid_transition(AssetStatus.LOADING, AssetStatus.ERROR) is True

    def test_loading_to_stale(self) -> None:
        assert _is_valid_transition(AssetStatus.LOADING, AssetStatus.STALE) is True

    def test_ready_to_stale(self) -> None:
        assert _is_valid_transition(AssetStatus.READY, AssetStatus.STALE) is True

    def test_ready_to_loading(self) -> None:
        assert _is_valid_transition(AssetStatus.READY, AssetStatus.LOADING) is True

    def test_stale_to_pending(self) -> None:
        assert _is_valid_transition(AssetStatus.STALE, AssetStatus.PENDING) is True

    def test_stale_to_loading(self) -> None:
        assert _is_valid_transition(AssetStatus.STALE, AssetStatus.LOADING) is True

    def test_error_to_pending(self) -> None:
        assert _is_valid_transition(AssetStatus.ERROR, AssetStatus.PENDING) is True

    def test_ready_to_pending_invalid(self) -> None:
        assert _is_valid_transition(AssetStatus.READY, AssetStatus.PENDING) is False

    def test_stale_to_ready_invalid(self) -> None:
        assert _is_valid_transition(AssetStatus.STALE, AssetStatus.READY) is False


# ────────── 基本提交与状态转换 ──────────


class TestBasicSubmit:
    """基本提交和状态转换测试"""

    def test_submit_creates_asset(self, engine: DAGEngineImpl) -> None:
        """提交任务创建资产记录"""
        engine.start()
        task_id = engine.submit("kline:SH.600519:K_DAY")
        assert task_id == "kline:SH.600519:K_DAY"
        asset = engine.get_asset("kline:SH.600519:K_DAY")
        assert asset is not None
        assert asset.asset_id == "kline:SH.600519:K_DAY"
        assert asset.asset_type == AssetType.KLINE

    def test_submit_completes_to_ready(self, engine: DAGEngineImpl) -> None:
        """提交后资产状态变为 READY"""
        engine.start()
        engine.submit("kline:SH.600519:K_DAY")
        assert _wait_until(
            lambda: engine.get_asset("kline:SH.600519:K_DAY") is not None
            and engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.READY
        )
        asset = engine.get_asset("kline:SH.600519:K_DAY")
        assert asset is not None
        assert asset.status == AssetStatus.READY
        assert asset.version == 1

    def test_submit_returns_task_id(self, engine: DAGEngineImpl) -> None:
        """submit 返回 task_id"""
        engine.start()
        task_id = engine.submit("kline:SH.600519:K_DAY")
        assert task_id == "kline:SH.600519:K_DAY"

    def test_get_asset_data_returns_data(self, engine: DAGEngineImpl) -> None:
        """get_asset_data 返回加载的数据"""
        engine.start()
        engine.submit("kline:SH.600519:K_DAY")
        assert _wait_until(
            lambda: engine.get_asset_data("kline:SH.600519:K_DAY") is not None
        )
        data = engine.get_asset_data("kline:SH.600519:K_DAY")
        assert data == {"kline": "data"}

    def test_get_asset_nonexistent_returns_none(self, engine: DAGEngineImpl) -> None:
        """查询不存在的资产返回 None"""
        assert engine.get_asset("nonexistent") is None

    def test_get_asset_data_not_ready_returns_none(self, engine: DAGEngineImpl) -> None:
        """未就绪资产的数据返回 None"""
        engine.register_asset("kline:SH.600519:K_DAY")
        assert engine.get_asset_data("kline:SH.600519:K_DAY") is None

    def test_default_priority_is_p2(self, engine: DAGEngineImpl) -> None:
        """默认优先级为 P2"""
        engine.register_asset("kline:SH.600519:K_DAY")
        asset = engine.get_asset("kline:SH.600519:K_DAY")
        assert asset is not None
        assert asset.priority == AssetPriority.P2

    def test_register_asset_with_deps(self, engine: DAGEngineImpl) -> None:
        """注册带依赖的资产"""
        engine.register_asset(
            "factor:SH.600519:ma5",
            depends_on=["kline:SH.600519:K_DAY"],
        )
        asset = engine.get_asset("factor:SH.600519:ma5")
        assert asset is not None
        assert asset.depends_on == ["kline:SH.600519:K_DAY"]
        # 上游资产也被自动创建
        assert engine.get_asset("kline:SH.600519:K_DAY") is not None


# ────────── 依赖等待测试 ──────────


class TestDependencyWaiting:
    """依赖等待与自动执行测试"""

    def test_single_dependency_wait(self, engine: DAGEngineImpl) -> None:
        """单依赖等待：上游就绪后下游自动执行"""
        engine.start()

        # 注册依赖关系
        engine.register_asset(
            "factor:SH.600519:ma5",
            depends_on=["kline:SH.600519:K_DAY"],
        )

        # 先提交下游
        engine.submit("factor:SH.600519:ma5", AssetPriority.P1)
        # 短暂等待，确认下游还在等待
        time.sleep(0.05)
        asset = engine.get_asset("factor:SH.600519:ma5")
        assert asset is not None
        # 下游应该还是 PENDING 或在等待
        assert asset.status in (AssetStatus.PENDING,)

        # 提交上游
        engine.submit("kline:SH.600519:K_DAY", AssetPriority.P0)

        # 等待上游就绪
        assert _wait_until(
            lambda: engine.get_asset("kline:SH.600519:K_DAY") is not None
            and engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.READY
        )

        # 等待下游也就绪
        assert _wait_until(
            lambda: engine.get_asset("factor:SH.600519:ma5") is not None
            and engine.get_asset("factor:SH.600519:ma5").status == AssetStatus.READY
        )

    def test_multiple_dependencies_wait(self, engine: DAGEngineImpl) -> None:
        """多依赖等待：所有上游就绪后下游才执行"""
        engine.start()

        # 下游依赖两个上游
        engine.register_asset(
            "signal:SH.600519:macd",
            depends_on=[
                "factor:SH.600519:ma5",
                "factor:SH.600519:ma10",
            ],
        )
        engine.register_asset("factor:SH.600519:ma5")
        engine.register_asset("factor:SH.600519:ma10")

        # 提交下游
        engine.submit("signal:SH.600519:macd")

        # 只提交第一个上游
        engine.submit("factor:SH.600519:ma5", AssetPriority.P0)
        assert _wait_until(
            lambda: engine.get_asset("factor:SH.600519:ma5") is not None
            and engine.get_asset("factor:SH.600519:ma5").status == AssetStatus.READY
        )

        # 第一个上游就绪后，下游应该还没执行
        time.sleep(0.1)
        signal_asset = engine.get_asset("signal:SH.600519:macd")
        assert signal_asset is not None
        assert signal_asset.status == AssetStatus.PENDING

        # 提交第二个上游
        engine.submit("factor:SH.600519:ma10", AssetPriority.P0)
        assert _wait_until(
            lambda: engine.get_asset("factor:SH.600519:ma10") is not None
            and engine.get_asset("factor:SH.600519:ma10").status == AssetStatus.READY
        )

        # 两个上游都就绪后，下游应该执行完成
        assert _wait_until(
            lambda: engine.get_asset("signal:SH.600519:macd") is not None
            and engine.get_asset("signal:SH.600519:macd").status == AssetStatus.READY
        )

    def test_dependency_chain(self, engine: DAGEngineImpl) -> None:
        """依赖链：三级依赖逐级就绪"""
        engine.start()

        # kline -> factor -> signal
        engine.register_asset(
            "signal:SH.600519:macd",
            depends_on=["factor:SH.600519:ma5"],
        )
        engine.register_asset(
            "factor:SH.600519:ma5",
            depends_on=["kline:SH.600519:K_DAY"],
        )
        engine.register_asset("kline:SH.600519:K_DAY")

        # 同时提交所有
        engine.submit("signal:SH.600519:macd", AssetPriority.P1)
        engine.submit("factor:SH.600519:ma5", AssetPriority.P1)
        engine.submit("kline:SH.600519:K_DAY", AssetPriority.P1)

        # 等待所有就绪
        assert _wait_until(
            lambda: engine.get_asset("signal:SH.600519:macd") is not None
            and engine.get_asset("signal:SH.600519:macd").status == AssetStatus.READY,
            timeout=5.0,
        )

        kline = engine.get_asset("kline:SH.600519:K_DAY")
        factor = engine.get_asset("factor:SH.600519:ma5")
        signal = engine.get_asset("signal:SH.600519:macd")
        assert kline is not None and kline.status == AssetStatus.READY
        assert factor is not None and factor.status == AssetStatus.READY
        assert signal is not None and signal.status == AssetStatus.READY


# ────────── 失效传播测试 ──────────


class TestInvalidation:
    """失效传播测试"""

    def test_single_invalidate(self, engine: DAGEngineImpl) -> None:
        """单资产失效：READY -> STALE"""
        engine.start()
        engine.submit("kline:SH.600519:K_DAY")
        assert _wait_until(
            lambda: engine.get_asset("kline:SH.600519:K_DAY") is not None
            and engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.READY
        )

        count = engine.invalidate("kline:SH.600519:K_DAY", cascade=False)
        assert count == 1

        asset = engine.get_asset("kline:SH.600519:K_DAY")
        assert asset is not None
        assert asset.status == AssetStatus.STALE

    def test_cascade_invalidation(self, engine: DAGEngineImpl) -> None:
        """级联失效：上游失效导致下游也失效"""
        engine.start()

        # 建立依赖链
        engine.register_asset(
            "factor:SH.600519:ma5",
            depends_on=["kline:SH.600519:K_DAY"],
        )
        engine.register_asset(
            "signal:SH.600519:macd",
            depends_on=["factor:SH.600519:ma5"],
        )

        # 让所有资产就绪
        engine.submit("kline:SH.600519:K_DAY", AssetPriority.P0)
        engine.submit("factor:SH.600519:ma5", AssetPriority.P0)
        engine.submit("signal:SH.600519:macd", AssetPriority.P0)

        assert _wait_until(
            lambda: engine.get_asset("signal:SH.600519:macd") is not None
            and engine.get_asset("signal:SH.600519:macd").status == AssetStatus.READY,
            timeout=5.0,
        )

        # 失效最上游
        count = engine.invalidate("kline:SH.600519:K_DAY", cascade=True)
        assert count == 3  # kline + factor + signal

        assert engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.STALE
        assert engine.get_asset("factor:SH.600519:ma5").status == AssetStatus.STALE
        assert engine.get_asset("signal:SH.600519:macd").status == AssetStatus.STALE

    def test_no_cascade_invalidation(self, engine: DAGEngineImpl) -> None:
        """不级联失效：只影响指定资产"""
        engine.start()

        engine.register_asset(
            "factor:SH.600519:ma5",
            depends_on=["kline:SH.600519:K_DAY"],
        )

        engine.submit("kline:SH.600519:K_DAY", AssetPriority.P0)
        engine.submit("factor:SH.600519:ma5", AssetPriority.P0)

        assert _wait_until(
            lambda: engine.get_asset("factor:SH.600519:ma5") is not None
            and engine.get_asset("factor:SH.600519:ma5").status == AssetStatus.READY
        )

        count = engine.invalidate("kline:SH.600519:K_DAY", cascade=False)
        assert count == 1

        # 上游 STALE，下游仍 READY
        assert engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.STALE
        assert engine.get_asset("factor:SH.600519:ma5").status == AssetStatus.READY

    def test_invalidate_nonexistent_returns_zero(self, engine: DAGEngineImpl) -> None:
        """失效不存在的资产返回 0"""
        assert engine.invalidate("nonexistent") == 0

    def test_invalidate_pending_asset(self, engine: DAGEngineImpl) -> None:
        """失效 PENDING 状态的资产"""
        engine.register_asset("kline:SH.600519:K_DAY")
        count = engine.invalidate("kline:SH.600519:K_DAY")
        # PENDING 资产也计入失效数
        assert count == 1


# ────────── Waiter 机制测试 ──────────


class TestWaiterMechanism:
    """Waiter 机制测试"""

    def test_wait_fast_path_ready(self, engine: DAGEngineImpl) -> None:
        """waiter 快路径：资产已 READY 立即返回 True"""
        engine.start()
        engine.submit("kline:SH.600519:K_DAY")
        assert _wait_until(
            lambda: engine.get_asset("kline:SH.600519:K_DAY") is not None
            and engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.READY
        )
        # 已就绪，应该立即返回
        result = engine.wait_for_asset("kline:SH.600519:K_DAY", timeout=5.0)
        assert result is True

    def test_wait_slow_path(self, engine: DAGEngineImpl) -> None:
        """waiter 慢路径：等待后返回 True"""
        engine.start()

        # 在另一个线程中等待
        wait_result: dict[str, bool] = {"value": False}

        def waiter() -> None:
            wait_result["value"] = engine.wait_for_asset("kline:SH.600519:K_DAY", timeout=5.0)

        t = threading.Thread(target=waiter)
        t.start()

        # 确保 waiter 已注册
        time.sleep(0.05)

        # 提交加载
        engine.submit("kline:SH.600519:K_DAY", AssetPriority.P0)

        t.join(timeout=5.0)
        assert not t.is_alive()
        assert wait_result["value"] is True

    def test_wait_timeout(self, engine: DAGEngineImpl) -> None:
        """waiter 超时返回 False"""
        engine.start()
        # 注册但不提交，资产永远不会就绪
        engine.register_asset("kline:SH.600519:K_DAY")
        start = time.time()
        result = engine.wait_for_asset("kline:SH.600519:K_DAY", timeout=0.2)
        elapsed = time.time() - start
        assert result is False
        assert elapsed >= 0.15  # 接近超时时间

    def test_multiple_waiters_wake_up(self, engine: DAGEngineImpl) -> None:
        """多个 waiter 同时被唤醒"""
        engine.start()
        engine.register_asset("kline:SH.600519:K_DAY")

        results: list[bool] = []
        results_lock = threading.Lock()

        def waiter() -> None:
            r = engine.wait_for_asset("kline:SH.600519:K_DAY", timeout=5.0)
            with results_lock:
                results.append(r)

        # 启动 5 个 waiter
        threads = [threading.Thread(target=waiter) for _ in range(5)]
        for t in threads:
            t.start()

        # 确保所有 waiter 都已注册
        time.sleep(0.1)

        # 提交任务，触发就绪
        engine.submit("kline:SH.600519:K_DAY", AssetPriority.P0)

        for t in threads:
            t.join(timeout=5.0)
            assert not t.is_alive()

        assert len(results) == 5
        assert all(results)

    def test_wait_error_returns_false(self, engine: DAGEngineImpl, providers: ProviderRegistry) -> None:
        """资产加载失败时 waiter 返回 False"""
        engine.start()
        # 替换为会失败的 provider
        providers.register("kline", FakeProvider(fail=True, fail_message="网络错误"))
        engine.submit("kline:SH.600519:K_DAY")

        result = engine.wait_for_asset("kline:SH.600519:K_DAY", timeout=5.0)
        assert result is False

        asset = engine.get_asset("kline:SH.600519:K_DAY")
        assert asset is not None
        assert asset.status == AssetStatus.ERROR
        assert "网络错误" in (asset.error_message or "")


# ────────── 优先级调度测试 ──────────


class TestPriorityScheduling:
    """优先级调度测试"""

    def test_higher_priority_executes_first(
        self, engine: DAGEngineImpl, providers: ProviderRegistry
    ) -> None:
        """高优先级任务先执行"""
        # 使用带延迟的 provider，确保能观察到执行顺序
        slow_provider = FakeProvider(data={"slow": True}, delay=0.05)
        providers.register("kline", slow_provider)

        # 不启动调度器，先都入队
        # 先提交低优先级，再提交高优先级
        engine.submit("kline:low", AssetPriority.P3)
        engine.submit("kline:high", AssetPriority.P0)

        # 然后启动
        engine.start()

        # 等待全部完成
        assert _wait_until(lambda: len(slow_provider.calls) == 2, timeout=5.0)

        # 高优先级应该先执行
        assert slow_provider.calls[0] == "kline:high"
        assert slow_provider.calls[1] == "kline:low"

    def test_boost_priority_changes_order(
        self, engine: DAGEngineImpl, providers: ProviderRegistry
    ) -> None:
        """提升优先级改变执行顺序"""
        slow_provider = FakeProvider(data={"slow": True}, delay=0.05)
        providers.register("kline", slow_provider)

        # 先入队两个 P3 任务
        engine.submit("kline:a", AssetPriority.P3)
        engine.submit("kline:b", AssetPriority.P3)

        # 提升 b 到 P0
        engine.boost_priority("kline:b", AssetPriority.P0)

        engine.start()

        assert _wait_until(lambda: len(slow_provider.calls) == 2, timeout=5.0)

        # b 应该先执行
        assert slow_provider.calls[0] == "kline:b"
        assert slow_provider.calls[1] == "kline:a"

    def test_boost_priority_nonexistent_noop(self, engine: DAGEngineImpl) -> None:
        """提升不存在的资产优先级不报错"""
        engine.boost_priority("nonexistent", AssetPriority.P0)
        # 不抛异常即可


# ────────── 取消任务测试 ──────────


class TestCancelTask:
    """取消任务测试"""

    def test_cancel_pending_task(self, engine: DAGEngineImpl) -> None:
        """取消 PENDING 状态的任务"""
        engine.register_asset("kline:SH.600519:K_DAY")
        engine.submit("kline:SH.600519:K_DAY")
        # 不启动调度器，任务保持 PENDING
        result = engine.cancel("kline:SH.600519:K_DAY")
        assert result is True

    def test_cancel_nonexistent_returns_false(self, engine: DAGEngineImpl) -> None:
        """取消不存在的任务返回 False"""
        assert engine.cancel("nonexistent") is False

    def test_cancel_ready_returns_false(self, engine: DAGEngineImpl) -> None:
        """取消已就绪的任务返回 False"""
        engine.start()
        engine.submit("kline:SH.600519:K_DAY")
        assert _wait_until(
            lambda: engine.get_asset("kline:SH.600519:K_DAY") is not None
            and engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.READY
        )
        assert engine.cancel("kline:SH.600519:K_DAY") is False

    def test_cancel_loading_task(
        self, engine: DAGEngineImpl, providers: ProviderRegistry
    ) -> None:
        """取消加载中的任务"""
        slow_provider = FakeProvider(data={"slow": True}, delay=2.0)
        providers.register("kline", slow_provider)
        engine.start()

        engine.submit("kline:SH.600519:K_DAY", AssetPriority.P0)

        # 等待进入 LOADING 状态
        assert _wait_until(
            lambda: engine.get_asset("kline:SH.600519:K_DAY") is not None
            and engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.LOADING,
            timeout=2.0,
        )

        result = engine.cancel("kline:SH.600519:K_DAY")
        assert result is True
        assert len(slow_provider.cancel_calls) == 1


# ────────── 错误处理测试 ──────────


class TestErrorHandling:
    """错误处理测试"""

    def test_load_failure_sets_error_status(
        self, engine: DAGEngineImpl, providers: ProviderRegistry
    ) -> None:
        """加载失败时状态变为 ERROR"""
        providers.register("kline", FakeProvider(fail=True, fail_message="测试错误"))
        engine.start()
        engine.submit("kline:SH.600519:K_DAY")

        assert _wait_until(
            lambda: engine.get_asset("kline:SH.600519:K_DAY") is not None
            and engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.ERROR
        )

        asset = engine.get_asset("kline:SH.600519:K_DAY")
        assert asset is not None
        assert asset.error_message == "测试错误"

    def test_missing_provider_sets_error(
        self, engine: DAGEngineImpl, providers: ProviderRegistry
    ) -> None:
        """未注册 Provider 时加载失败"""
        # 使用未注册 Provider 的资产类型（position 是合法 AssetType 但未注册 provider）
        engine.start()
        engine.submit("position:test:id")

        assert _wait_until(
            lambda: engine.get_asset("position:test:id") is not None
            and engine.get_asset("position:test:id").status == AssetStatus.ERROR,
            timeout=3.0,
        )

        asset = engine.get_asset("position:test:id")
        assert asset is not None
        assert "未注册" in (asset.error_message or "")

    def test_error_task_can_be_resubmitted(
        self, engine: DAGEngineImpl, providers: ProviderRegistry
    ) -> None:
        """失败的任务可以重新提交"""
        fail_provider = FakeProvider(fail=True)
        providers.register("kline", fail_provider)
        engine.start()

        engine.submit("kline:SH.600519:K_DAY")
        assert _wait_until(
            lambda: engine.get_asset("kline:SH.600519:K_DAY") is not None
            and engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.ERROR
        )

        # 替换为成功的 provider 并重试
        providers.register("kline", FakeProvider(data={"ok": True}))
        engine.submit("kline:SH.600519:K_DAY")

        assert _wait_until(
            lambda: engine.get_asset("kline:SH.600519:K_DAY") is not None
            and engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.READY,
            timeout=3.0,
        )


# ────────── 循环依赖检测测试 ──────────


class TestCycleDetection:
    """循环依赖检测测试"""

    def test_no_cycle_returns_none(self, engine: DAGEngineImpl) -> None:
        """无环图返回 None"""
        engine.register_asset("a")
        engine.register_asset("b", depends_on=["a"])
        engine.register_asset("c", depends_on=["b"])
        assert engine.detect_cycle() is None

    def test_simple_cycle_detected(self, engine: DAGEngineImpl) -> None:
        """检测简单循环"""
        engine.register_asset("a", depends_on=["b"])
        engine.register_asset("b", depends_on=["a"])
        cycle = engine.detect_cycle()
        assert cycle is not None
        assert len(cycle) >= 2
        # 循环的起点和终点相同
        assert cycle[0] == cycle[-1]

    def test_three_node_cycle(self, engine: DAGEngineImpl) -> None:
        """检测三节点循环"""
        engine.register_asset("a", depends_on=["c"])
        engine.register_asset("b", depends_on=["a"])
        engine.register_asset("c", depends_on=["b"])
        cycle = engine.detect_cycle()
        assert cycle is not None
        assert len(cycle) >= 3
        assert cycle[0] == cycle[-1]

    def test_independent_nodes_no_cycle(self, engine: DAGEngineImpl) -> None:
        """独立节点无环"""
        engine.register_asset("a")
        engine.register_asset("b")
        engine.register_asset("c")
        assert engine.detect_cycle() is None


# ────────── 状态变化回调与事件测试 ──────────


class TestCallbacksAndEvents:
    """状态变化回调与事件总线测试"""

    def test_status_change_callback(self, engine: DAGEngineImpl) -> None:
        """状态变化时调用回调"""
        changes: list[DataAsset] = []

        def callback(asset: DataAsset) -> None:
            changes.append(asset)

        engine.on_status_change(callback)
        engine.start()
        engine.submit("kline:SH.600519:K_DAY")

        assert _wait_until(
            lambda: any(a.status == AssetStatus.READY for a in changes),
            timeout=3.0,
        )

        # 至少有 PENDING->LOADING 和 LOADING->READY 两次变化
        statuses = [a.status for a in changes]
        assert AssetStatus.LOADING in statuses
        assert AssetStatus.READY in statuses

    def test_event_bus_publishes_ready(
        self, engine: DAGEngineImpl, event_bus: EventBus
    ) -> None:
        """资产就绪时发布事件"""
        received_events: list = []

        def handler(event):
            received_events.append(event)

        event_bus.subscribe("asset_ready", handler)

        engine.start()
        engine.submit("kline:SH.600519:K_DAY")

        assert _wait_until(lambda: len(received_events) > 0, timeout=3.0)
        assert received_events[0].event_type == "asset_ready"
        assert received_events[0].payload["asset_id"] == "kline:SH.600519:K_DAY"

    def test_event_bus_publishes_stale(
        self, engine: DAGEngineImpl, event_bus: EventBus
    ) -> None:
        """资产失效时发布事件"""
        received_events: list = []

        def handler(event):
            received_events.append(event)

        event_bus.subscribe("asset_stale", handler)

        engine.start()
        engine.submit("kline:SH.600519:K_DAY")
        assert _wait_until(
            lambda: engine.get_asset("kline:SH.600519:K_DAY") is not None
            and engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.READY
        )

        engine.invalidate("kline:SH.600519:K_DAY", cascade=False)

        assert _wait_until(lambda: len(received_events) > 0, timeout=3.0)
        assert received_events[0].event_type == "asset_stale"


# ────────── 类型级依赖测试 ──────────


class TestTypeDependency:
    """类型级依赖注册测试"""

    def test_register_type_dependency(self, engine: DAGEngineImpl) -> None:
        """注册类型级依赖关系"""
        engine.register_dependency("factor", "kline")
        # 不抛异常即可，类型级依赖目前仅作元数据存储

    def test_register_multiple_deps(self, engine: DAGEngineImpl) -> None:
        """注册多个类型依赖"""
        engine.register_dependency("factor", "kline")
        engine.register_dependency("signal", "factor")
        engine.register_dependency("signal", "kline")


# ────────── 统计信息测试 ──────────


class TestStats:
    """统计信息测试"""

    def test_initial_stats(self, engine: DAGEngineImpl) -> None:
        """初始统计信息"""
        stats = engine.get_stats()
        assert stats["total_assets"] == 0
        assert stats["pending"] == 0
        assert stats["ready"] == 0
        assert stats["error"] == 0
        assert stats["submitted"] == 0

    def test_stats_after_submit_and_complete(self, engine: DAGEngineImpl) -> None:
        """提交和完成后统计信息更新"""
        engine.start()
        engine.submit("kline:SH.600519:K_DAY")
        assert _wait_until(
            lambda: engine.get_stats()["completed"] >= 1,
            timeout=3.0,
        )
        stats = engine.get_stats()
        assert stats["completed"] == 1
        assert stats["ready"] == 1
        assert stats["submitted"] >= 1


# ────────── 并发安全测试 ──────────


class TestConcurrency:
    """并发安全测试"""

    def test_concurrent_submit(self, engine: DAGEngineImpl) -> None:
        """多线程并发提交任务"""
        engine.start()
        errors: list[Exception] = []
        num_threads = 10
        per_thread = 20

        def worker(tid: int) -> None:
            try:
                for i in range(per_thread):
                    engine.submit(f"kline:SH.600{tid:02d}_{i}:K_DAY", AssetPriority.P2)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=worker, args=(t,)) for t in range(num_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"并发提交出错: {errors}"
        stats = engine.get_stats()
        assert stats["total_assets"] == num_threads * per_thread

        # 等待全部完成
        assert _wait_until(
            lambda: engine.get_stats()["completed"] == num_threads * per_thread,
            timeout=10.0,
        )

    def test_concurrent_wait_and_submit(self, engine: DAGEngineImpl) -> None:
        """并发 wait 和 submit 不发生死锁"""
        engine.start()

        errors: list[Exception] = []
        results: list[bool] = []

        def waiter() -> None:
            try:
                r = engine.wait_for_asset("kline:concurrent:test", timeout=3.0)
                results.append(r)
            except Exception as e:
                errors.append(e)

        def submitter() -> None:
            try:
                time.sleep(0.1)
                engine.submit("kline:concurrent:test", AssetPriority.P0)
            except Exception as e:
                errors.append(e)

        t1 = threading.Thread(target=waiter)
        t2 = threading.Thread(target=submitter)

        t1.start()
        t2.start()
        t1.join(timeout=5.0)
        t2.join(timeout=5.0)

        assert not errors, f"并发操作出错: {errors}"
        assert len(results) == 1
        assert results[0] is True

    def test_concurrent_invalidate(self, engine: DAGEngineImpl) -> None:
        """并发失效操作不崩溃"""
        engine.start()

        # 建立依赖
        engine.register_asset("b", depends_on=["a"])
        engine.register_asset("c", depends_on=["b"])

        engine.submit("a", AssetPriority.P0)
        engine.submit("b", AssetPriority.P0)
        engine.submit("c", AssetPriority.P0)

        assert _wait_until(
            lambda: engine.get_asset("c") is not None
            and engine.get_asset("c").status == AssetStatus.READY,
            timeout=3.0,
        )

        errors: list[Exception] = []

        def invalidator() -> None:
            try:
                for _ in range(10):
                    engine.invalidate("a", cascade=True)
                    # 重新提交
                    engine.submit("a", AssetPriority.P0)
                    engine.submit("b", AssetPriority.P0)
                    engine.submit("c", AssetPriority.P0)
                    time.sleep(0.01)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=invalidator) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10.0)

        assert not errors, f"并发失效出错: {errors}"


# ────────── 状态转换非法拒绝测试 ──────────


class TestIllegalTransition:
    """非法状态转换拒绝测试"""

    def test_ready_to_pending_illegal(self, engine: DAGEngineImpl) -> None:
        """READY 不能直接转为 PENDING"""
        engine.start()
        engine.submit("kline:SH.600519:K_DAY")
        assert _wait_until(
            lambda: engine.get_asset("kline:SH.600519:K_DAY") is not None
            and engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.READY
        )

        # 直接尝试重新提交（内部会尝试状态转换）
        # READY -> PENDING 是非法的，所以 submit 应该不改变状态
        asset_before = engine.get_asset("kline:SH.600519:K_DAY")
        engine.submit("kline:SH.600519:K_DAY")
        asset_after = engine.get_asset("kline:SH.600519:K_DAY")
        # 状态不变（还是 READY）
        assert asset_after is not None
        assert asset_after.status == AssetStatus.READY

    def test_stale_to_ready_illegal(self, engine: DAGEngineImpl) -> None:
        """STALE 不能直接转为 READY"""
        # 这是通过内部机制保证的：STALE 必须先回到 PENDING 再走 LOADING -> READY
        # 验证 STALE 资产重新 submit 后能正常加载
        engine.start()
        engine.submit("kline:SH.600519:K_DAY")
        assert _wait_until(
            lambda: engine.get_asset("kline:SH.600519:K_DAY") is not None
            and engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.READY
        )

        engine.invalidate("kline:SH.600519:K_DAY", cascade=False)
        asset = engine.get_asset("kline:SH.600519:K_DAY")
        assert asset is not None
        assert asset.status == AssetStatus.STALE

        # 重新提交（STALE -> PENDING -> LOADING -> READY）
        engine.submit("kline:SH.600519:K_DAY")
        assert _wait_until(
            lambda: engine.get_asset("kline:SH.600519:K_DAY") is not None
            and engine.get_asset("kline:SH.600519:K_DAY").status == AssetStatus.READY,
            timeout=3.0,
        )
        # 版本号应该增加
        assert engine.get_asset("kline:SH.600519:K_DAY").version == 2
