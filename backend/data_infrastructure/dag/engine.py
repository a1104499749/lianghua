"""
DAG 调度引擎（Phase 1 实现）

实现数据资产依赖图的调度核心，负责：
- 资产加载任务的提交与取消
- 依赖关系的注册与管理（类型级 + 资产级）
- 优先级驱动的单线程后台调度
- 状态机管理（PENDING → LOADING → READY / ERROR / STALE）
- waiter 机制（快路径 + 慢路径，参考 TieredPrefetchService）
- 级联失效传播
- 状态变化回调与事件总线通知
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime
from typing import Callable, Dict, List, Optional, Protocol, Set

from data_infrastructure.assets.base import (
    AssetPriority,
    AssetStatus,
    AssetType,
    DataAsset,
)
from data_infrastructure.dag.priority_queue import PriorityQueueImpl
from data_infrastructure.dag.providers.registry import ProviderRegistry
from data_infrastructure.events.types import DataEvent, DataEventType
from event_bus import BaseEvent, EventBus, event_bus as global_event_bus

logger = logging.getLogger(__name__)


class DAGEngine(Protocol):
    """DAG 调度引擎接口

    管理数据资产的依赖图和加载调度。
    具体实现（同步/异步/线程池等）由 Phase 1+ 提供。
    """

    def submit(self, asset_id: str, priority: AssetPriority = AssetPriority.P2) -> str:
        """提交数据资产加载任务

        若资产已在队列中，根据 priority 决定是否提升优先级。

        Args:
            asset_id: 数据资产唯一标识
            priority: 加载优先级

        Returns:
            task_id: 任务 ID
        """
        ...

    def get_asset(self, asset_id: str) -> Optional[DataAsset]:
        """获取数据资产状态

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            DataAsset 实例，不存在则返回 None
        """
        ...

    def get_asset_data(self, asset_id: str) -> Optional[object]:
        """获取数据资产的实际数据

        从缓存或仓储中获取已就绪资产的数据内容。

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            数据内容（DataFrame / dict 等），未就绪则返回 None
        """
        ...

    def boost_priority(self, asset_id: str, priority: AssetPriority) -> None:
        """提升数据资产的优先级

        仅当新优先级高于当前优先级时生效。

        Args:
            asset_id: 数据资产唯一标识
            priority: 新的优先级
        """
        ...

    def cancel(self, asset_id: str) -> bool:
        """取消加载任务

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            是否成功取消（任务存在且未完成）
        """
        ...

    def invalidate(self, asset_id: str, cascade: bool = True) -> int:
        """标记数据资产为过期（STALE）

        cascade=True 时递归失效所有下游资产。
        通常在上游数据更新时调用。

        Args:
            asset_id: 数据资产唯一标识
            cascade: 是否级联失效下游资产

        Returns:
            失效的资产数量
        """
        ...

    def register_dependency(self, asset_type: str, depends_on_type: str) -> None:
        """注册资产类型之间的依赖关系

        用于构建 DAG 的类型级依赖模板。
        例如：register_dependency("factor", "kline") 表示因子依赖 K 线。

        Args:
            asset_type: 下游资产类型
            depends_on_type: 上游资产类型
        """
        ...

    def on_status_change(self, callback: Callable[[DataAsset], None]) -> None:
        """注册状态变化回调

        当任意资产状态变化时调用该回调。

        Args:
            callback: 状态变化回调函数，接收 DataAsset 参数
        """
        ...

    def wait_for_asset(self, asset_id: str, timeout: float = 10.0) -> bool:
        """等待数据资产就绪

        阻塞等待直到资产状态变为 READY 或 ERROR，或超时。

        Args:
            asset_id: 数据资产唯一标识
            timeout: 超时时间（秒）

        Returns:
            是否成功就绪（READY）
        """
        ...


# 合法状态转换表
_VALID_TRANSITIONS: Dict[AssetStatus, Set[AssetStatus]] = {
    AssetStatus.PENDING: {AssetStatus.LOADING, AssetStatus.ERROR},
    AssetStatus.LOADING: {AssetStatus.READY, AssetStatus.ERROR, AssetStatus.STALE},
    AssetStatus.READY: {AssetStatus.STALE, AssetStatus.LOADING},
    AssetStatus.STALE: {AssetStatus.PENDING, AssetStatus.LOADING},
    AssetStatus.ERROR: {AssetStatus.PENDING, AssetStatus.LOADING},
}

# 循环依赖检测：节点着色常量
_NODE_COLOR_WHITE = 0  # 未访问
_NODE_COLOR_GRAY = 1   # 访问中
_NODE_COLOR_BLACK = 2  # 已完成


def _is_valid_transition(from_status: AssetStatus, to_status: AssetStatus) -> bool:
    """检查状态转换是否合法

    Args:
        from_status: 源状态
        to_status: 目标状态

    Returns:
        是否合法
    """
    return to_status in _VALID_TRANSITIONS.get(from_status, set())


def _parse_asset_type(asset_id: str) -> str:
    """从 asset_id 解析资产类型

    asset_id 格式约定："<type>:<identifier...>"
    例如 "kline:SH.600519:K_DAY" → "kline"

    Args:
        asset_id: 数据资产唯一标识

    Returns:
        资产类型字符串
    """
    return asset_id.split(":", 1)[0] if ":" in asset_id else asset_id


class DAGEngineImpl:
    """DAG 调度引擎实现

    核心职责：
    1. 维护资产依赖图（邻接表）
    2. 管理所有资产的状态生命周期
    3. 单线程后台调度，按优先级执行可运行的任务
    4. 提供 waiter 机制供外部阻塞等待资产就绪
    5. 支持级联失效传播

    线程安全：所有公共方法均线程安全。调度循环在独立的 daemon 线程中运行。

    Attributes:
        _assets: 所有注册资产的状态字典 asset_id -> DataAsset
        _asset_data: 已就绪资产的数据字典 asset_id -> data
        _queue: 优先级队列（待调度任务）
        _waiting: 等待依赖满足的资产集合 asset_id -> priority
        _downstream: 反向依赖图 asset_id -> set(downstream_asset_ids)
        _type_deps: 类型级依赖图 downstream_type -> set(upstream_types)
        _reverse_type_deps: 反向类型依赖 upstream_type -> set(downstream_types)
        _providers: Provider 注册表
        _callbacks: 状态变化回调列表
        _waiters: waiter 注册表 asset_id -> list[threading.Event]
        _waiters_lock: waiter 注册表锁
        _lock: 主状态锁（RLock，支持重入）
        _scheduler_thread: 调度线程
        _scheduler_event: 调度唤醒事件
        _running: 调度线程运行标志
        _event_bus: 事件总线实例
    """

    def __init__(
        self,
        providers: Optional[ProviderRegistry] = None,
        event_bus_instance: Optional[EventBus] = None,
        lineage_tracker: Optional[object] = None,
        version_manager: Optional[object] = None,
    ) -> None:
        """初始化 DAG 引擎

        Args:
            providers: Provider 注册表，不传则创建空表
            event_bus_instance: 事件总线实例，不传则使用全局单例
            lineage_tracker: 血缘追踪器实例（Phase 2），不传则不记录血缘
            version_manager: 版本管理器实例（Phase 2），不传则不管理版本
        """
        # 资产状态
        self._assets: Dict[str, DataAsset] = {}
        self._asset_data: Dict[str, object] = {}

        # 调度相关
        self._queue = PriorityQueueImpl()
        self._waiting: Dict[str, AssetPriority] = {}  # 阻塞等待依赖的任务

        # 依赖图（资产级）
        self._downstream: Dict[str, Set[str]] = {}  # upstream -> set(downstream)

        # 依赖图（类型级）
        self._type_deps: Dict[str, Set[str]] = {}  # downstream_type -> set(upstream_types)
        self._reverse_type_deps: Dict[str, Set[str]] = {}  # upstream_type -> set(downstream_types)

        # Provider 与回调
        self._providers = providers or ProviderRegistry()
        self._callbacks: List[Callable[[DataAsset], None]] = []

        # waiter 机制（参考 TieredPrefetchService）
        self._waiters: Dict[str, List[threading.Event]] = {}
        self._waiters_lock = threading.Lock()

        # 线程同步
        self._lock = threading.RLock()
        self._scheduler_event = threading.Event()
        self._running = False
        self._scheduler_thread: Optional[threading.Thread] = None

        # 事件总线
        self._event_bus = event_bus_instance or global_event_bus

        # Phase 2: 血缘追踪器 + 版本管理器（可选注入）
        self._lineage_tracker = lineage_tracker
        self._version_manager = version_manager

        # 诊断计数器
        self._stats = {
            "submitted": 0,
            "completed": 0,
            "failed": 0,
            "invalidated": 0,
        }

    # ────────── 生命周期控制 ──────────

    def start(self) -> None:
        """启动调度线程

        若已启动则忽略。调度线程为 daemon 线程，随主进程退出而结束。
        """
        with self._lock:
            if self._running:
                return
            self._running = True
            self._scheduler_thread = threading.Thread(
                target=self._scheduler_loop,
                name="dag-engine-scheduler",
                daemon=True,
            )
            self._scheduler_thread.start()
            logger.debug("[dag-engine] 调度线程已启动")

    def stop(self) -> None:
        """停止调度线程

        设置停止标志并唤醒调度线程，等待其退出。
        """
        with self._lock:
            if not self._running:
                return
            self._running = False
            self._scheduler_event.set()

        if self._scheduler_thread is not None:
            self._scheduler_thread.join(timeout=5.0)
            self._scheduler_thread = None
            logger.debug("[dag-engine] 调度线程已停止")

    # ────────── 类型级依赖注册 ──────────

    def register_dependency(self, asset_type: str, depends_on_type: str) -> None:
        """注册资产类型之间的依赖关系

        用于构建 DAG 的类型级依赖模板。
        例如：register_dependency("factor", "kline") 表示因子依赖 K 线。

        Args:
            asset_type: 下游资产类型
            depends_on_type: 上游资产类型
        """
        with self._lock:
            self._type_deps.setdefault(asset_type, set()).add(depends_on_type)
            self._reverse_type_deps.setdefault(depends_on_type, set()).add(asset_type)
            logger.debug(
                f"[dag-engine] 注册类型依赖: {asset_type} depends_on {depends_on_type}"
            )

    # ────────── 资产注册与提交 ──────────

    def register_asset(
        self,
        asset_id: str,
        asset_type: Optional[str] = None,
        depends_on: Optional[List[str]] = None,
        priority: AssetPriority = AssetPriority.P2,
    ) -> DataAsset:
        """注册一个数据资产（不提交到调度队列）

        创建资产元数据并建立依赖关系，但不加入调度队列。
        后续可通过 submit() 提交加载。

        Args:
            asset_id: 数据资产唯一标识
            asset_type: 资产类型，不传则从 asset_id 解析
            depends_on: 上游资产 ID 列表
            priority: 默认优先级

        Returns:
            创建的 DataAsset 实例
        """
        if asset_type is None:
            asset_type = _parse_asset_type(asset_id)

        with self._lock:
            # 已存在则更新依赖
            existing = self._assets.get(asset_id)
            if existing is not None:
                if depends_on is not None:
                    self._update_deps(existing, depends_on)
                return existing

            # 创建新资产
            asset = DataAsset(
                asset_id=asset_id,
                asset_type=AssetType(asset_type) if asset_type in AssetType._value2member_map_ else AssetType.KLINE,
                depends_on=list(depends_on or []),
                status=AssetStatus.PENDING,
                priority=priority,
            )
            self._assets[asset_id] = asset

            # 建立反向依赖图
            for dep_id in asset.depends_on:
                self._downstream.setdefault(dep_id, set()).add(asset_id)
                # 确保上游资产也在 _assets 中有记录（如果不存在则创建占位）
                if dep_id not in self._assets:
                    dep_type = _parse_asset_type(dep_id)
                    self._assets[dep_id] = DataAsset(
                        asset_id=dep_id,
                        asset_type=AssetType(dep_type) if dep_type in AssetType._value2member_map_ else AssetType.KLINE,
                        depends_on=[],
                        status=AssetStatus.PENDING,
                        priority=priority,
                    )

            return asset

    def _update_deps(self, asset: DataAsset, new_deps: List[str]) -> None:
        """更新资产的依赖关系（内部方法，调用方需持锁）

        Args:
            asset: 要更新的资产
            new_deps: 新的上游依赖列表
        """
        old_deps = set(asset.depends_on)
        new_dep_set = set(new_deps)

        # 移除旧的反向依赖
        for dep_id in old_deps - new_dep_set:
            if dep_id in self._downstream:
                self._downstream[dep_id].discard(asset.asset_id)
                if not self._downstream[dep_id]:
                    del self._downstream[dep_id]

        # 添加新的反向依赖
        for dep_id in new_dep_set - old_deps:
            self._downstream.setdefault(dep_id, set()).add(asset.asset_id)
            # 确保上游资产存在
            if dep_id not in self._assets:
                dep_type = _parse_asset_type(dep_id)
                self._assets[dep_id] = DataAsset(
                    asset_id=dep_id,
                    asset_type=AssetType(dep_type) if dep_type in AssetType._value2member_map_ else AssetType.KLINE,
                    depends_on=[],
                    status=AssetStatus.PENDING,
                    priority=asset.priority,
                )

        asset.depends_on = list(new_deps)

    def submit(self, asset_id: str, priority: AssetPriority = AssetPriority.P2) -> str:
        """提交数据资产加载任务

        若资产不存在则创建；若已在队列中，根据 priority 决定是否提升优先级。

        Args:
            asset_id: 数据资产唯一标识
            priority: 加载优先级

        Returns:
            task_id: 任务 ID（即 asset_id）
        """
        with self._lock:
            # 确保资产已注册
            if asset_id not in self._assets:
                self.register_asset(asset_id, priority=priority)

            asset = self._assets[asset_id]

            # 根据当前状态决定如何处理
            if asset.status == AssetStatus.READY:
                # 已就绪，无需提交
                # 但若优先级更高，更新资产优先级
                if priority < asset.priority:
                    asset.priority = priority
                return asset_id

            if asset.status == AssetStatus.LOADING:
                # 加载中，只更新优先级
                if priority < asset.priority:
                    asset.priority = priority
                return asset_id

            # 更新资产优先级
            if priority < asset.priority:
                asset.priority = priority

            # 重置为 PENDING 状态
            if asset.status != AssetStatus.PENDING:
                self._transition_status(asset, AssetStatus.PENDING)

            # 检查是否在等待集合中
            if asset_id in self._waiting:
                # 更新等待中的优先级
                if priority < self._waiting[asset_id]:
                    self._waiting[asset_id] = priority
                return asset_id

            # 加入队列
            self._queue.push(asset_id, asset.priority)
            self._stats["submitted"] += 1

        # 唤醒调度线程
        self._scheduler_event.set()
        return asset_id

    # ────────── 资产查询 ──────────

    def get_asset(self, asset_id: str) -> Optional[DataAsset]:
        """获取数据资产状态

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            DataAsset 实例，不存在则返回 None
        """
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is None:
                return None
            # 返回副本，避免外部修改内部状态
            return DataAsset(
                asset_id=asset.asset_id,
                asset_type=asset.asset_type,
                symbol=asset.symbol,
                period=asset.period,
                depends_on=list(asset.depends_on),
                status=asset.status,
                version=asset.version,
                last_updated=asset.last_updated,
                priority=asset.priority,
                progress=asset.progress,
                error_message=asset.error_message,
            )

    def get_asset_data(self, asset_id: str) -> Optional[object]:
        """获取数据资产的实际数据

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            数据内容，未就绪则返回 None
        """
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is None or asset.status != AssetStatus.READY:
                return None
            return self._asset_data.get(asset_id)

    # ────────── 优先级调整 ──────────

    def boost_priority(self, asset_id: str, priority: AssetPriority) -> None:
        """提升数据资产的优先级

        仅当新优先级高于当前优先级时生效。

        Args:
            asset_id: 数据资产唯一标识
            priority: 新的优先级
        """
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is None:
                return

            if priority >= asset.priority:
                return  # 不高于当前优先级

            asset.priority = priority

            # 如果在队列中，提升队列中的优先级
            if self._queue.boost_priority(asset_id, priority):
                self._scheduler_event.set()

            # 如果在等待集合中，更新等待优先级
            if asset_id in self._waiting and priority < self._waiting[asset_id]:
                self._waiting[asset_id] = priority

    # ────────── 取消任务 ──────────

    def cancel(self, asset_id: str) -> bool:
        """取消加载任务

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            是否成功取消（任务存在且未完成）
        """
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is None:
                return False

            if asset.status in (AssetStatus.READY, AssetStatus.ERROR):
                return False  # 已完成或失败，不可取消

            # 从队列移除
            removed_from_queue = self._queue.remove(asset_id)

            # 从等待集合移除
            removed_from_waiting = asset_id in self._waiting
            if removed_from_waiting:
                del self._waiting[asset_id]

            if not removed_from_queue and not removed_from_waiting:
                if asset.status == AssetStatus.LOADING:
                    # 正在加载中，尝试取消 Provider
                    provider = self._providers.get(asset.asset_type.value)
                    if provider is not None:
                        return provider.cancel(asset_id)
                    return True  # 没有 provider，视为取消成功
                return False

            # 从队列/等待集合移除后保持 PENDING 状态，允许后续重新 submit
            return True

    # ────────── 失效传播 ──────────

    def invalidate(self, asset_id: str, cascade: bool = True) -> int:
        """标记数据资产为过期（STALE）

        cascade=True 时递归失效所有下游资产。

        Args:
            asset_id: 数据资产唯一标识
            cascade: 是否级联失效下游资产

        Returns:
            失效的资产数量
        """
        invalidated: Set[str] = set()

        with self._lock:
            self._invalidate_recursive(asset_id, invalidated, cascade)

        count = len(invalidated)
        if count > 0:
            self._stats["invalidated"] += count
            logger.debug(
                f"[dag-engine] 失效传播: {asset_id} cascade={cascade} "
                f"共失效 {count} 个资产"
            )

        return count

    def _invalidate_recursive(
        self,
        asset_id: str,
        invalidated: Set[str],
        cascade: bool,
    ) -> None:
        """递归失效资产（内部方法，调用方需持锁）

        Args:
            asset_id: 要失效的资产 ID
            invalidated: 已失效的资产集合（防止重复）
            cascade: 是否级联到下游
        """
        if asset_id in invalidated:
            return

        asset = self._assets.get(asset_id)
        if asset is None:
            return

        # 只有 READY/LOADING 状态的资产才需要标记为 STALE
        if asset.status in (AssetStatus.READY, AssetStatus.LOADING, AssetStatus.STALE):
            if asset.status != AssetStatus.STALE:
                self._transition_status(asset, AssetStatus.STALE)
            invalidated.add(asset_id)
        elif asset.status in (AssetStatus.PENDING, AssetStatus.ERROR):
            # PENDING/ERROR 状态的资产已经是"未就绪"，不需要标记 STALE
            # 但仍然计入，因为它们也需要重新加载（如果是下游的话）
            invalidated.add(asset_id)
            return  # 不需要状态转换
        else:
            return

        if not cascade:
            return

        # 递归失效所有下游
        downstream = self._downstream.get(asset_id, set())
        for ds_id in downstream:
            self._invalidate_recursive(ds_id, invalidated, cascade)

    # ────────── 状态变化回调 ──────────

    def on_status_change(self, callback: Callable[[DataAsset], None]) -> None:
        """注册状态变化回调

        当任意资产状态变化时调用该回调。

        Args:
            callback: 状态变化回调函数，接收 DataAsset 参数
        """
        with self._lock:
            self._callbacks.append(callback)

    # ────────── Waiter 机制 ──────────

    def wait_for_asset(self, asset_id: str, timeout: float = 10.0) -> bool:
        """等待数据资产就绪

        阻塞等待直到资产状态变为 READY 或 ERROR，或超时。
        参考 TieredPrefetchService 的 waiter 设计模式。

        工作流程：
        1. 快路径：资产已 READY → 立即返回 True
        2. 快路径：资产已 ERROR → 立即返回 False
        3. 慢路径：注册 threading.Event → event.wait(timeout)
        4. 唤醒路径：资产就绪 → _notify_waiters → event.set()
        5. 超时路径：返回 False

        Args:
            asset_id: 数据资产唯一标识
            timeout: 超时时间（秒）

        Returns:
            是否成功就绪（READY）
        """
        # 快路径：先检查状态（不加锁的快速检查，可能有 race，但慢路径会再次确认）
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is not None:
                if asset.status == AssetStatus.READY:
                    return True
                if asset.status == AssetStatus.ERROR:
                    return False

        # 慢路径：注册 Event 并等待
        event = threading.Event()
        with self._waiters_lock:
            self._waiters.setdefault(asset_id, []).append(event)

        logger.debug(f"[dag-engine.waiter] {asset_id} 注册 waiter")

        # 在锁外 wait（避免 notify 持锁时被阻塞）
        if not event.wait(timeout=timeout):
            # 超时：从注册表清理
            with self._waiters_lock:
                events = self._waiters.get(asset_id)
                if events and event in events:
                    events.remove(event)
                    if not events:
                        self._waiters.pop(asset_id, None)
            logger.warning(f"[dag-engine.waiter] {asset_id} waiter 超时 ({timeout}s)")
            return False

        # 唤醒后再次确认状态
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is not None and asset.status == AssetStatus.READY:
                return True
            return False

    def _notify_waiters(self, asset_id: str) -> None:
        """唤醒所有等待指定资产的 waiter（内部方法）

        参考 TieredPrefetchService.notify_kline_ready 的设计：
        - 一次性 pop（不重复触发）
        - 唤醒在锁外（避免 waiter 持锁回调时死锁）

        Args:
            asset_id: 数据资产唯一标识
        """
        with self._waiters_lock:
            events = self._waiters.pop(asset_id, None)

        if not events:
            return

        for ev in events:
            ev.set()

        logger.debug(
            f"[dag-engine.waiter] {asset_id} 就绪，唤醒 {len(events)} 个 waiter"
        )

    # ────────── 状态转换（内部） ──────────

    def _transition_status(
        self,
        asset: DataAsset,
        new_status: AssetStatus,
        error_message: Optional[str] = None,
    ) -> bool:
        """执行状态转换（内部方法，调用方需持锁）

        包含合法性检查、状态更新、回调通知、事件发布。

        Args:
            asset: 目标资产
            new_status: 目标状态
            error_message: 错误信息（ERROR 状态时）

        Returns:
            是否转换成功
        """
        old_status = asset.status
        if old_status == new_status:
            return True  # 已经是目标状态

        if not _is_valid_transition(old_status, new_status):
            logger.warning(
                f"[dag-engine] 非法状态转换: {asset.asset_id} "
                f"{old_status.value} → {new_status.value}"
            )
            return False

        asset.status = new_status
        if new_status == AssetStatus.READY:
            asset.last_updated = datetime.now()
            asset.version += 1
            asset.progress = 1.0
        elif new_status == AssetStatus.ERROR:
            asset.error_message = error_message
        elif new_status == AssetStatus.LOADING:
            asset.progress = 0.0
            asset.error_message = None
        elif new_status == AssetStatus.PENDING:
            asset.progress = 0.0
            asset.error_message = None

        logger.debug(
            f"[dag-engine] 状态转换: {asset.asset_id} "
            f"{old_status.value} → {new_status.value}"
        )

        # 通知回调
        self._notify_callbacks(asset)

        # 发布事件
        self._publish_event(asset, old_status, new_status)

        return True

    def _notify_callbacks(self, asset: DataAsset) -> None:
        """调用所有状态变化回调（内部方法，调用方需持锁）

        Args:
            asset: 状态变化的资产
        """
        # 创建副本传递给回调，避免外部修改内部状态
        asset_copy = DataAsset(
            asset_id=asset.asset_id,
            asset_type=asset.asset_type,
            symbol=asset.symbol,
            period=asset.period,
            depends_on=list(asset.depends_on),
            status=asset.status,
            version=asset.version,
            last_updated=asset.last_updated,
            priority=asset.priority,
            progress=asset.progress,
            error_message=asset.error_message,
        )
        for callback in self._callbacks:
            try:
                callback(asset_copy)
            except Exception as e:
                logger.warning(
                    f"[dag-engine] 状态回调异常: {asset.asset_id} - {e}"
                )

    def _publish_event(
        self,
        asset: DataAsset,
        old_status: AssetStatus,
        new_status: AssetStatus,
    ) -> None:
        """发布数据事件到事件总线（内部方法）

        Args:
            asset: 状态变化的资产
            old_status: 旧状态
            new_status: 新状态
        """
        event_type: Optional[DataEventType] = None
        details: Dict = {}

        if new_status == AssetStatus.READY:
            event_type = DataEventType.ASSET_READY
            details = {"version": asset.version}
        elif new_status == AssetStatus.STALE:
            event_type = DataEventType.ASSET_STALE
            details = {"old_status": old_status.value}
        elif new_status == AssetStatus.ERROR:
            event_type = DataEventType.ASSET_ERROR
            details = {"error_message": asset.error_message or ""}

        if event_type is None:
            return

        try:
            data_event = DataEvent(
                event_type=event_type,
                asset_id=asset.asset_id,
                asset_type=asset.asset_type.value,
                version=asset.version,
                details=details,
            )
            # 包装为 BaseEvent 发布到 event_bus
            base_event = BaseEvent(
                event_type=event_type.value,
                source="dag_engine",
                payload={
                    "asset_id": asset.asset_id,
                    "asset_type": asset.asset_type.value,
                    "version": asset.version,
                    "details": details,
                },
            )
            self._event_bus.publish(base_event)
        except Exception as e:
            logger.warning(f"[dag-engine] 事件发布失败: {asset.asset_id} - {e}")

    # ────────── 调度循环 ──────────

    def _scheduler_loop(self) -> None:
        """调度线程主循环

        持续从优先级队列取任务，检查依赖，执行加载。
        队列为空时阻塞等待唤醒信号。
        """
        logger.debug("[dag-engine] 调度循环开始")

        while True:
            # 检查是否停止
            with self._lock:
                if not self._running:
                    break

            # 尝试获取一个可执行的任务
            asset_id = self._pop_runnable_task()

            if asset_id is None:
                # 没有可执行任务，等待唤醒
                self._scheduler_event.wait(timeout=0.1)
                self._scheduler_event.clear()
                continue

            # 执行任务
            self._execute_task(asset_id)

        logger.debug("[dag-engine] 调度循环结束")

    def _pop_runnable_task(self) -> Optional[str]:
        """从队列中取出一个依赖满足的任务

        不满足依赖的任务会被移入 _waiting 集合。
        遍历队列直到找到可执行任务或队列为空。

        Returns:
            可执行的 asset_id，没有则返回 None
        """
        with self._lock:
            while True:
                asset_id = self._queue.pop()
                if asset_id is None:
                    return None

                asset = self._assets.get(asset_id)
                if asset is None:
                    continue  # 资产不存在，跳过

                if asset.status != AssetStatus.PENDING:
                    continue  # 非 PENDING 状态，跳过（可能已被取消/失效）

                # 检查依赖是否全部满足
                if self._deps_ready(asset):
                    return asset_id

                # 依赖不满足，移入等待集合
                self._waiting[asset_id] = asset.priority
                # 不返回，继续取下一个

    def _deps_ready(self, asset: DataAsset) -> bool:
        """检查资产的所有上游依赖是否都已就绪（内部方法，调用方需持锁）

        Args:
            asset: 要检查的资产

        Returns:
            True 表示所有上游都已 READY
        """
        for dep_id in asset.depends_on:
            dep = self._assets.get(dep_id)
            if dep is None or dep.status != AssetStatus.READY:
                return False
        return True

    def _execute_task(self, asset_id: str) -> None:
        """执行单个加载任务

        1. 状态转换为 LOADING
        2. 调用 Provider 加载数据（释放锁，避免阻塞其他操作）
        3. 成功则状态转为 READY，保存数据
        4. 失败则状态转为 ERROR

        Args:
            asset_id: 要执行的资产 ID
        """
        # Step 1: 状态转为 LOADING（持锁）
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is None or asset.status != AssetStatus.PENDING:
                return  # 资产不存在或状态已变，跳过

            if not self._deps_ready(asset):
                # 依赖又不满足了（可能被并发失效），放回等待集合
                self._waiting[asset_id] = asset.priority
                return

            self._transition_status(asset, AssetStatus.LOADING)
            asset_type = asset.asset_type.value

        # Step 2: 加载数据（释放锁）
        provider = self._providers.get(asset_type)
        data: object = None
        error_msg: Optional[str] = None
        success = False

        if provider is None:
            error_msg = f"未注册 {asset_type} 类型的 Provider"
            logger.warning(f"[dag-engine] {asset_id} 加载失败: {error_msg}")
        else:
            try:
                def on_progress(progress: float) -> None:
                    """进度回调（在加载线程中调用）"""
                    with self._lock:
                        a = self._assets.get(asset_id)
                        if a is not None:
                            a.progress = max(0.0, min(1.0, progress))

                data = provider.load_asset(asset_id, on_progress=on_progress)
                success = True
            except Exception as e:
                error_msg = str(e)
                logger.warning(
                    f"[dag-engine] {asset_id} 加载异常: {e}",
                    exc_info=True,
                )

        # Step 3: 更新最终状态（持锁）
        with self._lock:
            asset = self._assets.get(asset_id)
            if asset is None:
                return

            if asset.status != AssetStatus.LOADING:
                # 加载过程中状态被改变（如被失效），不覆盖状态
                logger.debug(
                    f"[dag-engine] {asset_id} 加载完成时状态已变为 "
                    f"{asset.status.value}，跳过状态更新"
                )
                return

            if success:
                self._asset_data[asset_id] = data
                self._transition_status(asset, AssetStatus.READY)
                self._stats["completed"] += 1

                # Phase 2: 记录版本数据（在持锁时同步保存版本数据）
                self._record_version(asset_id, data)

                # 唤醒等待该资产的 waiter
                self._notify_waiters(asset_id)
                # 检查下游是否有依赖满足的，移入队列
                self._wake_downstream(asset_id)

                # Phase 2: 记录血缘（在持锁状态外异步记录，避免阻塞）
                # 注意：血缘记录放在锁外，因为可能涉及较重的操作
            else:
                self._transition_status(asset, AssetStatus.ERROR, error_message=error_msg)
                self._stats["failed"] += 1
                # 错误也唤醒 waiter（让调用方快速失败）
                self._notify_waiters(asset_id)

        # Phase 2: 资产就绪后记录血缘（在锁外执行）
        if success:
            self._record_lineage(asset_id, data)

    # ────────── Phase 2: 血缘与版本集成 ──────────

    def _record_version(self, asset_id: str, data: object) -> None:
        """记录版本数据（内部方法，调用方需持锁）

        如果注入了 version_manager，则保存新版本数据。

        Args:
            asset_id: 资产 ID
            data: 资产数据
        """
        if self._version_manager is None:
            return

        try:
            # 获取当前版本号（资产对象中已更新 version）
            asset = self._assets.get(asset_id)
            version = asset.version if asset else 0

            save_method = getattr(self._version_manager, "save_version_data", None)
            if callable(save_method):
                save_method(asset_id, version, data)
        except Exception as e:
            logger.warning(f"[dag-engine] 版本记录失败 {asset_id}: {e}")

    def _record_lineage(self, asset_id: str, data: object) -> None:
        """记录血缘（内部方法，在锁外调用）

        如果注入了 lineage_tracker，则自动生成血缘记录。

        Args:
            asset_id: 资产 ID
            data: 资产数据
        """
        if self._lineage_tracker is None:
            return

        try:
            from data_infrastructure.lineage.tracker import LineageRecord

            # 获取资产信息（需加锁）
            with self._lock:
                asset = self._assets.get(asset_id)
                if asset is None:
                    return
                version = asset.version
                asset_type = asset.asset_type.value
                # 收集上游资产及其版本
                upstream_assets = []
                for dep_id in asset.depends_on:
                    dep = self._assets.get(dep_id)
                    if dep is not None:
                        upstream_assets.append((dep_id, dep.version))

            # 确定 source_type
            source_type = "computed" if upstream_assets else "raw_data"

            # 确定计算引擎（根据资产类型判断）
            compute_engine = None
            if asset_type == "factor":
                # 因子计算：尝试从 data 或 provider 获取引擎信息
                compute_engine = "talib"  # 默认假设
            elif asset_type == "kline":
                compute_engine = "database"

            # 构建处理步骤
            processing_steps = []

            # 估算数据量（用于质量评分）
            data_len = 0
            if hasattr(data, "__len__"):
                try:
                    data_len = len(data)
                except Exception:
                    pass

            # 质量评分（简单估算）
            quality_score = 1.0 if data_len > 0 else 0.0

            # 计算耗时（估算，基于 last_updated）
            compute_duration_ms = 0
            if asset.last_updated:
                compute_duration_ms = 0  # 简化，暂不精确计算

            record = LineageRecord(
                lineage_id="",  # 由 tracker 生成
                asset_id=asset_id,
                version=version,
                source_type=source_type,
                upstream_assets=upstream_assets,
                processing_steps=processing_steps,
                compute_engine=compute_engine,
                quality_score=quality_score,
            )

            record_method = getattr(self._lineage_tracker, "record_lineage", None)
            if callable(record_method):
                record_method(record)

        except Exception as e:
            logger.warning(f"[dag-engine] 血缘记录失败 {asset_id}: {e}")

    def _wake_downstream(self, asset_id: str) -> None:
        """检查并唤醒下游资产（内部方法，调用方需持锁）

        当一个资产就绪后，检查所有下游资产。如果某个下游资产的所有依赖
        现在都满足了，则将其从 _waiting 移入 _queue。

        Args:
            asset_id: 刚就绪的资产 ID
        """
        downstream = self._downstream.get(asset_id, set())
        for ds_id in downstream:
            if ds_id not in self._waiting:
                continue  # 不在等待集合中，可能已在队列或已完成

            ds_asset = self._assets.get(ds_id)
            if ds_asset is None:
                continue

            # 检查所有依赖是否都就绪
            if self._deps_ready(ds_asset):
                # 从等待集合移到队列
                priority = self._waiting.pop(ds_id)
                self._queue.push(ds_id, priority)

        # 唤醒调度线程
        self._scheduler_event.set()

    # ────────── 诊断与统计 ──────────

    def get_stats(self) -> Dict[str, int]:
        """获取引擎统计信息

        Returns:
            统计信息字典
        """
        with self._lock:
            return {
                **self._stats,
                "total_assets": len(self._assets),
                "pending": len(self._queue),
                "waiting": len(self._waiting),
                "ready": sum(
                    1 for a in self._assets.values()
                    if a.status == AssetStatus.READY
                ),
                "loading": sum(
                    1 for a in self._assets.values()
                    if a.status == AssetStatus.LOADING
                ),
                "error": sum(
                    1 for a in self._assets.values()
                    if a.status == AssetStatus.ERROR
                ),
                "stale": sum(
                    1 for a in self._assets.values()
                    if a.status == AssetStatus.STALE
                ),
            }

    # ────────── 循环依赖检测 ──────────

    def detect_cycle(self) -> Optional[List[str]]:
        """检测依赖图中是否存在循环

        使用 DFS 拓扑排序检测。

        Returns:
            存在循环则返回循环路径，否则返回 None
        """
        with self._lock:
            color: Dict[str, int] = {aid: _NODE_COLOR_WHITE for aid in self._assets}
            parent: Dict[str, Optional[str]] = {aid: None for aid in self._assets}

            def dfs(node: str) -> Optional[List[str]]:
                color[node] = _NODE_COLOR_GRAY
                for dep_id in self._assets[node].depends_on:
                    if dep_id not in color:
                        continue
                    if color[dep_id] == _NODE_COLOR_GRAY:
                        # 找到循环，回溯路径
                        cycle = [dep_id, node]
                        current = node
                        while parent[current] is not None and parent[current] != dep_id:
                            current = parent[current]  # type: ignore
                            cycle.append(current)
                        cycle.append(dep_id)
                        cycle.reverse()
                        return cycle
                    if color[dep_id] == _NODE_COLOR_WHITE:
                        parent[dep_id] = node
                        result = dfs(dep_id)
                        if result is not None:
                            return result
                color[node] = _NODE_COLOR_BLACK
                return None

            for aid in self._assets:
                if color[aid] == _NODE_COLOR_WHITE:
                    result = dfs(aid)
                    if result is not None:
                        return result

            return None
