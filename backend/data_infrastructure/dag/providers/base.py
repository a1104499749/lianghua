"""
数据提供者基类（Phase 1）

所有数据资产加载器的基类，定义统一的加载、取消、进度查询接口。
每种资产类型（K线、因子、信号等）都有对应的 Provider 实现。

公共状态管理（取消标志、进度缓存、加载集合）由基类统一实现，
子类只需重写 `_do_load` 方法实现具体加载逻辑。
"""
from __future__ import annotations

import logging
import threading
from typing import Callable, Dict, Optional, Set

logger = logging.getLogger(__name__)


class DataProvider:
    """数据提供者基类

    负责具体的数据资产加载逻辑。DAG 引擎在调度时调用对应 Provider
    的 load_asset 方法执行实际的数据获取/计算。

    子类需要重写 `_do_load` 方法，可选重写 `_on_cancel` 和 `get_progress`。

    基类统一管理：
    - 取消标志（_cancel_flags）
    - 进度缓存（_progress_cache）
    - 加载中集合（_loading）
    - 线程锁（_lock）

    用法示例::

        class KLineProvider(DataProvider):
            def _do_load(self, asset_id, on_progress):
                data = fetch_kline(asset_id)
                if on_progress:
                    on_progress(1.0)
                return data
    """

    def __init__(self) -> None:
        """初始化 Provider 基类。"""
        # 进度缓存：asset_id -> 0.0~1.0
        self._progress_cache: Dict[str, float] = {}
        # 取消标志：asset_id -> Event（set 表示已取消）
        self._cancel_flags: Dict[str, threading.Event] = {}
        # 正在加载的 asset_id 集合
        self._loading: Set[str] = set()
        # 内部状态锁
        self._lock = threading.Lock()

    # ────────── 公共 API ──────────

    def load_asset(
        self,
        asset_id: str,
        on_progress: Optional[Callable[[float], None]] = None,
    ) -> object:
        """加载数据资产，返回数据

        基类统一管理取消标志初始化、进度初始化和状态清理。
        子类通过重写 `_do_load` 实现具体加载逻辑。

        Args:
            asset_id: 数据资产唯一标识
            on_progress: 进度回调函数，接收 0-1 的浮点数

        Returns:
            加载的数据（DataFrame / dict / 任意对象）

        Raises:
            NotImplementedError: 子类未实现 _do_load 时抛出
            RuntimeError: 加载被取消
            Exception: 加载失败时抛出，由 DAG 引擎捕获并标记为 ERROR
        """
        # 初始化取消标志与进度
        cancel_event = threading.Event()
        with self._lock:
            self._cancel_flags[asset_id] = cancel_event
            self._progress_cache[asset_id] = 0.0
            self._loading.add(asset_id)

        try:
            # 初始进度
            if on_progress:
                on_progress(0.0)

            # 快速失败：已取消
            if cancel_event.is_set():
                raise RuntimeError(f"加载已取消: {asset_id}")

            # 子类实现具体加载逻辑
            data = self._do_load(asset_id, on_progress, cancel_event)
            return data

        finally:
            # 清理状态
            with self._lock:
                self._loading.discard(asset_id)
                self._cancel_flags.pop(asset_id, None)

    def cancel(self, asset_id: str) -> bool:
        """取消加载

        设置取消标志，如果 asset_id 正在加载中则返回 True。
        子类可重写 `_on_cancel` 实现额外的取消逻辑。

        Args:
            asset_id: 数据资产 ID

        Returns:
            是否成功取消（即该资产正在加载中且被标记取消）
        """
        with self._lock:
            cancel_event = self._cancel_flags.get(asset_id)
            is_loading = asset_id in self._loading

        cancelled = False
        if cancel_event is not None and is_loading:
            cancel_event.set()
            cancelled = True

        # 子类可实现额外的取消逻辑
        if cancelled:
            self._on_cancel(asset_id)

        return cancelled

    def get_progress(self, asset_id: str) -> float:
        """获取加载进度

        优先从内部进度缓存读取。子类可重写以提供更精确的进度。

        Args:
            asset_id: 数据资产 ID

        Returns:
            进度值（0.0 ~ 1.0）
        """
        with self._lock:
            return self._progress_cache.get(asset_id, 0.0)

    # ────────── 子类可重写的方法 ──────────

    def _do_load(
        self,
        asset_id: str,
        on_progress: Optional[Callable[[float], None]],
        cancel_event: threading.Event,
    ) -> object:
        """执行具体的加载逻辑（子类必须重写）

        Args:
            asset_id: 数据资产唯一标识
            on_progress: 进度回调函数
            cancel_event: 取消事件，可通过 cancel_event.is_set() 检查是否被取消

        Returns:
            加载的数据

        Raises:
            NotImplementedError: 子类未实现时抛出
        """
        raise NotImplementedError(
            f"{self.__class__.__name__}._do_load 未实现"
        )

    def _on_cancel(self, asset_id: str) -> None:
        """取消时的额外处理（子类可选重写）

        基类已设置取消标志，子类可在此方法中实现额外的取消逻辑，
        如取消预取任务、中断网络请求等。

        Args:
            asset_id: 数据资产 ID
        """

    # ────────── 内部辅助方法 ──────────

    def _update_progress(self, asset_id: str, progress: float) -> None:
        """更新进度缓存（子类内部使用）

        Args:
            asset_id: 数据资产 ID
            progress: 进度值（0.0 ~ 1.0）
        """
        with self._lock:
            self._progress_cache[asset_id] = progress

    def _is_cancelled(self, asset_id: str) -> bool:
        """检查是否已取消（子类内部使用）

        Args:
            asset_id: 数据资产 ID

        Returns:
            是否已取消
        """
        with self._lock:
            cancel_event = self._cancel_flags.get(asset_id)
        return cancel_event is not None and cancel_event.is_set()
