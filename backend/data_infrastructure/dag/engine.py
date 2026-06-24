"""DAG 调度引擎接口与实现。

DAG 引擎是数据基础设施层的"大脑"：
1. 管理数据资产的依赖关系（依赖图）
2. 按优先级调度加载（优先级队列）
3. 失效传播（上游更新 → 下游 STALE）
4. 按需计算（请求时检查依赖是否就绪）

设计要点：
- 调度对象是"数据资产"而非"任务"——思维方式从"何时执行任务"变为"数据何时就绪"
- Provider 负责具体加载逻辑，DAG 只管调度与依赖
- 通过 event_bus 发布数据事件，解耦 DAG 与消费者
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime
from typing import Any, Callable, Optional, Protocol

from data_infrastructure.assets.base import (
    AssetStatus,
    AssetType,
    DataAsset,
    Priority,
    make_asset_id,
)
from data_infrastructure.dag.priority_queue import PriorityAssetQueue
from data_infrastructure.events.types import (
    AssetErrorEvent,
    AssetReadyEvent,
    AssetStaleEvent,
)
from event_bus.bus import event_bus

logger = logging.getLogger(__name__)


class DataProvider(Protocol):
    """数据资产提供者接口。

    每种 AssetType 对应一个 Provider，负责具体的加载逻辑：
    - KLineProvider：从富途拉取 / SQLite 缓存读取
    - FactorProvider：调用 FactorCalculator 计算
    - SignalProvider：调用信号引擎生成

    Provider 只关心"如何加载这一份数据"，不关心依赖关系和调度。
    """

    @property
    def asset_type(self) -> AssetType:
        """此 Provider 负责的资产类型"""
        ...

    def load_asset(self, asset: DataAsset) -> Any:
        """加载数据资产，返回数据内容。

        Args:
            asset: 数据资产描述（含 symbol/period/metadata）

        Returns:
            数据内容（DataFrame / dict / 等）

        Raises:
            Exception: 加载失败时抛出，DAG 引擎会捕获并标记 ERROR
        """
        ...

    def get_progress(self, asset_id: str) -> float:
        """获取加载进度（0.0 ~ 1.0），不支持进度则返回 0.0"""
        ...

    def cancel(self, asset_id: str) -> None:
        """取消加载（尽力而为）"""
        ...


# 依赖类型规则：哪种资产类型依赖哪种
# 例如 FACTOR depends_on KLINE, SIGNAL depends_on FACTOR
_DEPENDENCY_RULES: dict[AssetType, list[AssetType]] = {
    AssetType.FACTOR: [AssetType.KLINE],
    AssetType.SIGNAL: [AssetType.FACTOR],
    AssetType.RISK: [AssetType.POSITION, AssetType.KLINE, AssetType.FACTOR],
    AssetType.ALERT: [AssetType.SIGNAL, AssetType.REALTIME_QUOTE],
    AssetType.BACKTEST: [AssetType.KLINE, AssetType.FACTOR],
}


class DAGEngine(Protocol):
    """DAG 调度引擎接口（Protocol 风格，无 I 前缀）。

    用法：
        engine = DAGEngineImpl()
        engine.register_provider(AssetType.KLINE, kline_provider)
        engine.register_asset(asset)
        engine.submit("kline:SH.600519:K_DAY", Priority.P1)
        data = engine.get_asset("kline:SH.600519:K_DAY")
    """

    def register_provider(
        self, asset_type: AssetType, provider: DataProvider
    ) -> None:
        """注册资产类型对应的 Provider"""
        ...

    def register_asset(self, asset: DataAsset) -> None:
        """注册数据资产到依赖图"""
        ...

    def submit(self, asset_id: str, priority: Priority = Priority.P2) -> None:
        """提交资产加载请求"""
        ...

    def get_asset(self, asset_id: str, timeout: Optional[float] = None) -> Any:
        """获取资产数据（阻塞直到就绪或超时）"""
        ...

    def get_asset_status(self, asset_id: str) -> Optional[AssetStatus]:
        """查询资产状态"""
        ...

    def boost_priority(self, asset_id: str, priority: Priority) -> bool:
        """提升资产优先级"""
        ...

    def cancel(self, asset_id: str) -> bool:
        """取消加载"""
        ...

    def invalidate(self, asset_id: str) -> int:
        """失效资产及其所有下游（返回被标记 STALE 的数量）"""
        ...

    def get_downstream(self, asset_id: str) -> list[str]:
        """获取直接下游资产 ID 列表"""
        ...

    def get_task_stats(self) -> dict[str, int]:
        """获取任务统计数据（total/success/failed/pending）"""
        ...

    def shutdown(self) -> None:
        """关闭引擎，停止所有工作线程"""
        ...


class DAGEngineImpl:
    """DAG 引擎实现。

    线程模型：
    - 主线程调用 submit/get_asset/invalidate 等 API
    - 后台工作线程从优先级队列取资产，调用 Provider 加载
    - 通过 event_bus 发布数据事件

    依赖检查：
    - 加载资产前检查所有 depends_on 是否 READY
    - 未就绪则等待（阻塞在工作线程，不影响主线程）
    """

    def __init__(
        self,
        num_workers: int = 2,
        dependency_rules: Optional[dict[AssetType, list[AssetType]]] = None,
    ) -> None:
        self._providers: dict[AssetType, DataProvider] = {}
        self._assets: dict[str, DataAsset] = {}
        self._data: dict[str, Any] = {}
        self._downstream: dict[str, list[str]] = {}  # asset_id -> 下游列表
        self._lock = threading.RLock()
        self._queue = PriorityAssetQueue()
        self._ready_events: dict[str, threading.Event] = {}
        self._rules = dependency_rules or _DEPENDENCY_RULES
        self._num_workers = num_workers
        self._workers: list[threading.Thread] = []
        self._running = False
        self._errors: dict[str, str] = {}

    def register_provider(
        self, asset_type: AssetType, provider: DataProvider
    ) -> None:
        with self._lock:
            self._providers[asset_type] = provider
            logger.info(
                "[dag] 注册 Provider: %s -> %s",
                asset_type.value,
                type(provider).__name__,
            )

    def register_asset(self, asset: DataAsset) -> None:
        """注册数据资产到依赖图。

        自动根据 _rules 推导依赖关系。例如注册一个 FACTOR 资产时，
        自动添加对同 symbol/period 的 KLINE 资产的依赖。
        """
        with self._lock:
            self._assets[asset.asset_id] = asset
            self._ready_events.setdefault(asset.asset_id, threading.Event())

            # 自动推导依赖
            upstream_types = self._rules.get(asset.asset_type, [])
            for upstream_type in upstream_types:
                upstream_id = make_asset_id(
                    upstream_type,
                    symbol=asset.symbol,
                    period=asset.period,
                )
                if upstream_id not in asset.depends_on:
                    asset.depends_on.append(upstream_id)
                # 注册下游关系
                self._downstream.setdefault(upstream_id, []).append(
                    asset.asset_id
                )

            logger.debug(
                "[dag] 注册资产 %s, depends_on=%s",
                asset.asset_id,
                asset.depends_on,
            )

    def submit(self, asset_id: str, priority: Priority = Priority.P2) -> None:
        """提交资产加载请求。

        若资产已 READY 则直接返回；若已 LOADING 则仅提升优先级；
        否则入队等待工作线程处理。
        """
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is None:
                raise ValueError(f"未注册的资产: {asset_id}")

            if asset.status == AssetStatus.READY:
                self._ready_events.get(asset_id, threading.Event()).set()
                return

            if asset.status == AssetStatus.LOADING:
                self._queue.boost(asset_id, priority)
                return

            asset.status = AssetStatus.PENDING
            asset.priority = priority
            self._queue.put(asset_id, priority)

    def get_asset(
        self, asset_id: str, timeout: Optional[float] = None
    ) -> Any:
        """获取资产数据。

        若资产已 READY 直接返回；否则触发加载并阻塞等待。
        超时返回 None。
        """
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is None:
                raise ValueError(f"未注册的资产: {asset_id}")

            if asset.status == AssetStatus.READY:
                return self._data.get(asset_id)

            if asset.status in (AssetStatus.PENDING, AssetStatus.STALE, AssetStatus.ERROR):
                # 触发加载
                self.submit(asset_id, Priority.P1)

            ready_event = self._ready_events.setdefault(
                asset_id, threading.Event()
            )

        # 在锁外等待，避免死锁
        if not ready_event.wait(timeout=timeout):
            return None

        with self._lock:
            return self._data.get(asset_id)

    def get_asset_status(self, asset_id: str) -> Optional[AssetStatus]:
        with self._lock:
            asset = self._assets.get(asset_id)
            return asset.status if asset else None

    def boost_priority(self, asset_id: str, priority: Priority) -> bool:
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is None:
                return False
            if asset.status == AssetStatus.LOADING:
                return self._queue.boost(asset_id, priority)
            if asset.status == AssetStatus.PENDING:
                return self._queue.boost(asset_id, priority)
            return False

    def cancel(self, asset_id: str) -> bool:
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is None:
                return False
            self._queue.cancel(asset_id)
            provider = self._providers.get(asset.asset_type)
            if provider:
                try:
                    provider.cancel(asset_id)
                except Exception:  # noqa: BLE001
                    logger.debug("[dag] provider cancel 失败: %s", asset_id)
            return True

    def invalidate(self, asset_id: str) -> int:
        """失效资产及所有下游。

        将该资产和所有递归下游标记为 STALE，发布 AssetStaleEvent。
        下次访问时自动重新加载。
        """
        with self._lock:
            stale_count = 0
            to_invalidate = [asset_id]
            visited: set[str] = set()

            while to_invalidate:
                current_id = to_invalidate.pop()
                if current_id in visited:
                    continue
                visited.add(current_id)

                asset = self._assets.get(current_id)
                if asset is None:
                    continue

                if asset.status == AssetStatus.READY:
                    asset.status = AssetStatus.STALE
                    stale_count += 1
                    self._ready_events.get(current_id, threading.Event()).clear()

                    # 发布过期事件
                    event_bus.publish(
                        AssetStaleEvent(
                            asset_id=current_id,
                            upstream_asset_id=asset_id,
                        )
                    )

                # 递归失效下游
                to_invalidate.extend(self._downstream.get(current_id, []))

            logger.info(
                "[dag] 失效 %s 及下游，共标记 %d 个资产 STALE",
                asset_id,
                stale_count,
            )
            return stale_count

    def get_downstream(self, asset_id: str) -> list[str]:
        with self._lock:
            return list(self._downstream.get(asset_id, []))

    def get_task_stats(self) -> dict[str, int]:
        """获取任务统计数据。

        Returns:
            包含 total/success/failed/pending 计数的字典：
            - total: 已注册的资产总数
            - success: READY 状态的资产数
            - failed: ERROR 状态的资产数
            - pending: PENDING/LOADING/STALE 状态的资产数
        """
        with self._lock:
            total = len(self._assets)
            success = 0
            failed = 0
            pending = 0
            for asset in self._assets.values():
                if asset.status == AssetStatus.READY:
                    success += 1
                elif asset.status == AssetStatus.ERROR:
                    failed += 1
                elif asset.status in (
                    AssetStatus.PENDING,
                    AssetStatus.LOADING,
                    AssetStatus.STALE,
                ):
                    pending += 1
            return {
                "total": total,
                "success": success,
                "failed": failed,
                "pending": pending,
            }

    def start(self) -> None:
        """启动工作线程。"""
        if self._running:
            return
        self._running = True
        for i in range(self._num_workers):
            t = threading.Thread(
                target=self._worker_loop,
                name=f"dag-worker-{i}",
                daemon=True,
            )
            t.start()
            self._workers.append(t)
        logger.info("[dag] 启动 %d 个工作线程", self._num_workers)

    def shutdown(self) -> None:
        """关闭引擎。"""
        self._running = False
        # 唤醒所有阻塞在 get() 的工作线程
        for _ in self._workers:
            self._queue.put("__shutdown__", Priority.P3)
        for t in self._workers:
            t.join(timeout=2.0)
        self._workers.clear()
        logger.info("[dag] 引擎已关闭")

    def _worker_loop(self) -> None:
        """工作线程主循环。"""
        while self._running:
            asset_id = self._queue.get(timeout=1.0)
            if asset_id is None:
                continue
            if asset_id == "__shutdown__":
                break
            try:
                self._process_asset(asset_id)
            except Exception as e:  # noqa: BLE001
                logger.exception("[dag] 处理资产 %s 失败: %s", asset_id, e)

    def _process_asset(self, asset_id: str) -> None:
        """处理单个资产：检查依赖 → 调用 Provider → 标记就绪。"""
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is None:
                return
            # 跳过已就绪的
            if asset.status == AssetStatus.READY:
                self._ready_events.get(asset_id, threading.Event()).set()
                return

            asset.status = AssetStatus.LOADING
            provider = self._providers.get(asset.asset_type)
            if provider is None:
                self._mark_error(asset_id, f"无 {asset.asset_type.value} 的 Provider")
                return

            deps = list(asset.depends_on)

        # 等待依赖就绪（在锁外，避免阻塞其他资产）
        for dep_id in deps:
            self._wait_for_dependency(dep_id, asset_id)

        # 再次检查状态（可能在等待期间被取消或失效）
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is None or asset.status != AssetStatus.LOADING:
                return

        # 调用 Provider 加载
        try:
            data = provider.load_asset(asset)
            with self._lock:
                asset.status = AssetStatus.READY
                asset.version += 1
                asset.last_updated = datetime.now()
                self._data[asset_id] = data
                self._errors.pop(asset_id, None)
                ready_event = self._ready_events.setdefault(
                    asset_id, threading.Event()
                )
                ready_event.set()

            # 发布就绪事件
            event_bus.publish(
                AssetReadyEvent(
                    asset_id=asset_id,
                    asset_type=asset.asset_type.value,
                    symbol=asset.symbol,
                    version=asset.version,
                )
            )
            logger.debug(
                "[dag] 资产就绪: %s v%d", asset_id, asset.version
            )

        except Exception as e:  # noqa: BLE001
            self._mark_error(asset_id, str(e))

    def _wait_for_dependency(
        self, dep_id: str, requester_id: str, timeout: float = 30.0
    ) -> None:
        """等待依赖资产就绪。"""
        with self._lock:
            dep_asset = self._assets.get(dep_id)
            if dep_asset is None:
                # 依赖未注册，可能是上游类型，自动提交加载
                logger.debug(
                    "[dag] 依赖 %s 未注册，跳过等待（requester=%s）",
                    dep_id,
                    requester_id,
                )
                return
            if dep_asset.status == AssetStatus.READY:
                return
            # 触发依赖加载
            if dep_asset.status in (
                AssetStatus.PENDING,
                AssetStatus.STALE,
                AssetStatus.ERROR,
            ):
                self.submit(dep_id, Priority.P1)
            dep_event = self._ready_events.setdefault(
                dep_id, threading.Event()
            )

        # 锁外等待
        if not dep_event.wait(timeout=timeout):
            logger.warning(
                "[dag] 等待依赖 %s 超时（requester=%s）",
                dep_id,
                requester_id,
            )

    def _mark_error(self, asset_id: str, message: str) -> None:
        """标记资产为错误状态。"""
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is None:
                return
            asset.status = AssetStatus.ERROR
            self._errors[asset_id] = message

        event_bus.publish(
            AssetErrorEvent(
                asset_id=asset_id,
                error_message=message,
            )
        )
        logger.error("[dag] 资产加载失败: %s — %s", asset_id, message)
