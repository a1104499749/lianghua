"""
K 线分层异步预取服务（v3.7 — 任务依赖图 RFC-0005）

策略：
1. 优先拉取日线级别及以上数据，确保 K 线面板能立即渲染基础图表。
2. 随后按年度分段拉取分钟级数据，逐段写入缓存，避免一次性数万条阻塞。
3. 进度持久化到本地 SQLite 任务表，应用重启或网络中断后可恢复。
4. v3.7 新增：任务依赖图注册表 — 下游 consumer（因子/回测）注册 waiter 等待
   (code, kline_type) K 线就绪，仓储 fetch_and_cache_kline 完成后通过回调通知
   本服务，再由本服务唤醒所有 waiter。

所有耗时操作均通过 FastAPI BackgroundTasks 在后台执行，HTTP 端点立即返回
任务 ID 与已就绪的日线数据。
"""
from __future__ import annotations

import logging
import threading
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Set, Tuple

import pandas as pd

from domains.market_data.entities import PrefetchStatus, TieredPrefetchTask
from domains.market_data.repositories import PrefetchTaskRepository
from shared.domain.broadcasting import ProgressBroadcaster

logger = logging.getLogger(__name__)

# 任务依赖图：waiter key = (code, kline_type)
WaitKey = Tuple[str, str]
# 默认 waiter 超时（秒）— 10s 覆盖 99% 场景
DEFAULT_WAITER_TIMEOUT = 10.0


class TieredPrefetchService:
    """分层异步预取服务 + 任务依赖图注册表（v3.7）

    内存中维护：
    - 任务状态：Dict[task_id, TieredPrefetchTask]（同时通过 PrefetchTaskRepository
      持久化到 SQLite，支持应用重启后恢复未完成的分钟数据拉取）
    - 任务依赖图：Dict[WaitKey, List[threading.Event]]
      - producer: FutuMarketDataRepository.fetch_and_cache_kline 完成 → on_kline_ready 回调
      - consumer: FactorAsyncService / BacktestEngine 注册 waiter（add_waiter）阻塞等待
    """

    # 分钟级周期 -> 单段时长（按自然年）
    MINUTE_PERIODS = {"K_1M", "K_3M", "K_5M", "K_10M", "K_15M", "K_30M", "K_60M", "K_120M"}

    def __init__(
        self,
        repository: Optional[object] = None,
        task_repository: Optional[PrefetchTaskRepository] = None,
        progress_broadcaster: Optional[ProgressBroadcaster] = None,
    ):
        """分层预取服务（构造函数注入，禁止 setter）

        Args:
            repository: K 线仓储（实现 MarketDataRepository 协议），用于 peek_kline_any_adjust 委托
            task_repository: 任务持久化仓储，用于 recover_running_tasks
            progress_broadcaster: WebSocket 进度广播器
        """
        self._repo = repository
        self._task_repo = task_repository
        self._progress_broadcaster = progress_broadcaster
        self._tasks: Dict[str, TieredPrefetchTask] = {}
        # v3.7：任务依赖图注册表（RFC-0005）
        self._waiters: Dict[WaitKey, List[threading.Event]] = {}
        self._waiters_lock = threading.Lock()
        # v3.7：诊断用 — 当前所有 key 上的 waiter 总数
        # 通过 get_waiter_stats() 暴露给运维/监控
        self._waiter_count: int = 0

    # ---------- 任务依赖图（v3.7 — RFC-0005）----------

    def add_waiter(
        self,
        code: str,
        kline_type: str,
        timeout: float = DEFAULT_WAITER_TIMEOUT,
    ) -> bool:
        """注册 waiter：等待 (code, kline_type) K 线缓存就绪（v3.8 — RFC-0005）

        v3.8 重构：删除 adjust 参数。原 v3.7 设计带 adjust="NONE" 是导致 K 线任务
        超时失败的根因（RFC-0005 实战暴露）— 仓储 fetch_and_cache_kline 默认
        adjust="qfq"（写入 adjust_type="QFQ"），而本方法默认 adjust="NONE"，导致
        快路径 peek_kline(adjust="NONE") 在缓存 adjust_type="QFQ" 时永远查不到数据，
        错误走慢路径并超时失败。

        v3.8 修正：任务依赖图只关心"任何 adjust 是否就绪"。具体 adjust 由调用方
        后续 get_kline 决定。

        工作流程：
        1. 快路径：peek_kline_any_adjust 查询缓存是否已有数据 → 立即返回 True
        2. 慢路径：注册 threading.Event → event.wait(timeout)
        3. 唤醒路径：futu_repository.fetch_and_cache_kline → on_kline_ready
           → notify_kline_ready → event.set() → 所有 waiter 继续
        4. 超时路径：返回 False，调用方决定如何处理（通常 fail-fast）

        线程安全：注册与唤醒都在 _waiters_lock 保护下；wait 在锁外避免死锁。

        Args:
            code: 股票代码
            kline_type: K线周期
            timeout: 最长等待时间（秒）

        Returns:
            True = K 线已就绪，False = 超时
        """
        key = (code, kline_type)
        # 快路径：缓存已命中（任意 adjust_type）
        if self._is_kline_ready(code, kline_type):
            return True
        # 慢路径：注册 Event 并等待
        event = threading.Event()
        with self._waiters_lock:
            self._waiters.setdefault(key, []).append(event)
            self._waiter_count += 1
        logger.debug(
            "[prefetch.waiter] %s %s 注册 waiter (当前 key=%d, total=%d)",
            code, kline_type,
            len(self._waiters.get(key, [])),
            self._waiter_count,
        )
        # 在锁外 wait（避免 notify 持锁时被阻塞）
        if not event.wait(timeout=timeout):
            # 超时：从注册表清理
            with self._waiters_lock:
                events = self._waiters.get(key)
                if events and event in events:
                    events.remove(event)
                    if not events:
                        self._waiters.pop(key, None)
                self._waiter_count = max(0, self._waiter_count - 1)
            logger.warning(
                "[prefetch.waiter] %s %s waiter 超时 (%ss)", code, kline_type, timeout
            )
            return False
        # 唤醒后再次确认（防御性，避免 race）
        return self._is_kline_ready(code, kline_type)

    def notify_kline_ready(self, code: str, kline_type: str) -> int:
        """唤醒所有等待 (code, kline_type) 的 waiter（v3.7 — RFC-0005）

        由 futu_repository.fetch_and_cache_kline 写入缓存后通过
        on_kline_ready 回调调用。本方法：
        1. 从 _waiters 弹出该 key 的所有 Event
        2. 依次 set() 唤醒所有 waiter
        3. 返回被唤醒的 waiter 数量（供诊断/日志）

        设计原则：
        - 一次性 pop（不重复触发）
        - 唤醒在锁外（避免 waiter 持锁回调时死锁）
        - 失败容忍：waiter 数量为 0 时是正常情况（已被 notify 唤醒过）

        Args:
            code: 股票代码
            kline_type: K线周期

        Returns:
            被唤醒的 waiter 数量
        """
        key = (code, kline_type)
        with self._waiters_lock:
            events = self._waiters.pop(key, None)
            if events:
                self._waiter_count = max(0, self._waiter_count - len(events))
        if not events:
            return 0
        for ev in events:
            ev.set()
        logger.info(
            "[prefetch.waiter] %s %s K线就绪，唤醒 %d waiter",
            code, kline_type, len(events),
        )
        return len(events)

    def get_waiter_stats(self) -> Dict[str, int]:
        """诊断用：返回 waiter 注册表统计信息（v3.7）"""
        with self._waiters_lock:
            return {
                "key_count": len(self._waiters),
                "total_waiters": self._waiter_count,
            }

    def _is_kline_ready(self, code: str, kline_type: str) -> bool:
        """内部：K 线缓存是否已就绪（v3.8 — 任意 adjust_type）

        v3.8 修正：删除 adjust 参数。任务依赖图只关心"是否就绪"，与 adjust 无关。
        委托仓储 peek_kline_any_adjust（v3.8 协议扩展）。
        """
        if self._repo is None:
            return False
        peek = getattr(self._repo, "peek_kline_any_adjust", None)
        if not callable(peek):
            return False
        try:
            return bool(peek(code, kline_type))
        except Exception as e:
            logger.debug("[prefetch] peek_kline_any_adjust %s %s 异常: %s", code, kline_type, e)
            return False

    # ---------- 任务持久化 ----------

    def _broadcast_kline_progress(self, task: TieredPrefetchTask) -> None:
        """通过 WebSocket 推送 K 线拉取进度"""
        if self._progress_broadcaster is None:
            return
        try:
            self._progress_broadcaster({
                "type": "kline_fetch_progress",
                "task_id": task.task_id,
                "code": task.code,
                "kline_type": task.target_kline_type,
                "status": task.status.value,
                "progress": task.progress,
                "message": task.message,
                "segments_done": task.segments_done,
                "segments_total": task.segments_total,
                "minute_total_rows": task.minute_total_rows,
                "daily_rows": task.daily_rows,
            })
        except Exception as e:
            logger.debug("[prefetch] WS broadcast failed: %s", e)

    def _persist(self, task: TieredPrefetchTask) -> None:
        """持久化任务状态，失败时只记录日志不抛异常。"""
        if self._task_repo is None:
            return
        try:
            task.updated_at = datetime.now().isoformat()
            self._task_repo.save(task)
        except Exception as e:
            logger.warning("[prefetch] 任务状态持久化失败 %s: %s", task.task_id, e)

    def submit(
        self,
        code: str,
        target_kline_type: str = "K_1M",
        adjust: str = "QFQ",
    ) -> TieredPrefetchTask:
        """提交分层预取任务，返回任务对象（日线数据立即填充）。"""
        task_id = str(uuid.uuid4())
        task = TieredPrefetchTask(
            task_id=task_id,
            code=code,
            target_kline_type=target_kline_type,
            adjust=adjust,
            status=PrefetchStatus.PENDING,
        )
        self._tasks[task_id] = task
        self._persist(task)
        return task

    def get_task(self, task_id: str) -> Optional[TieredPrefetchTask]:
        task = self._tasks.get(task_id)
        if task is not None:
            return task
        if self._task_repo is None:
            return None
        try:
            task = self._task_repo.get(task_id)
            if task is not None:
                self._tasks[task_id] = task
            return task
        except Exception as e:
            logger.warning("[prefetch] 读取任务 %s 失败: %s", task_id, e)
            return None

    def list_tasks(self, code: Optional[str] = None) -> List[TieredPrefetchTask]:
        tasks = list(self._tasks.values())
        if code:
            tasks = [t for t in tasks if t.code == code]
        return tasks

    def list_tasks_by_code(
        self, code: str, status: Optional[str] = None
    ) -> List[TieredPrefetchTask]:
        """按股票代码列出任务，优先从持久化查询，再合并内存缓存。"""
        if self._task_repo is not None:
            try:
                persisted = self._task_repo.list_by_code(code, status=status)
                for task in persisted:
                    self._tasks[task.task_id] = task
                return persisted
            except Exception as e:
                logger.warning("[prefetch] 按代码查询任务失败 %s: %s", code, e)
        tasks = [t for t in self._tasks.values() if t.code == code]
        if status:
            tasks = [t for t in tasks if t.status.value == status]
        return tasks

    def recover_running_tasks(self) -> List[TieredPrefetchTask]:
        """应用启动时恢复未完成的任务。

        返回需要重新启动后台拉取的任务列表。
        """
        if self._task_repo is None:
            return []
        try:
            running = self._task_repo.list_running()
            for task in running:
                self._tasks[task.task_id] = task
                logger.info(
                    "[prefetch] 恢复未完成任务 %s (%s %s %d/%d)",
                    task.task_id, task.code, task.target_kline_type,
                    task.segments_done, task.segments_total,
                )
            return running
        except Exception as e:
            logger.warning("[prefetch] 恢复任务失败: %s", e)
            return []

    def run_sync_initial(
        self,
        task_id: str,
    ) -> Optional[pd.DataFrame]:
        """同步拉取日线数据并更新任务状态。返回日线 DataFrame。"""
        task = self._tasks.get(task_id)
        if task is None or self._repo is None:
            return None

        try:
            df_daily = self._repo.get_kline(
                code=task.code,
                kline_type="K_DAY",
                adjust=task.adjust,
            )
            task.daily_rows = len(df_daily)
            task.status = PrefetchStatus.RUNNING
            task.message = "日线已就绪，开始分段拉取分钟数据"
            task.updated_at = datetime.now().isoformat()
            self._persist(task)
            self._broadcast_kline_progress(task)
            return df_daily
        except Exception as e:
            logger.error("[prefetch] 日线拉取失败 %s: %s", task.code, e)
            task.status = PrefetchStatus.FAILED
            task.error = str(e)
            task.updated_at = datetime.now().isoformat()
            self._persist(task)
            self._broadcast_kline_progress(task)
            return None

    def run_async_minute_segments(self, task_id: str) -> None:
        """后台执行：按年度分段拉取分钟数据并缓存。"""
        task = self._tasks.get(task_id)
        if task is None or self._repo is None:
            return

        try:
            segments = self._build_year_segments()
            task.segments_total = len(segments)
            task.status = PrefetchStatus.RUNNING
            task.updated_at = datetime.now().isoformat()
            self._persist(task)
            self._broadcast_kline_progress(task)

            total_rows = task.minute_total_rows
            start_idx = max(0, task.segments_done)
            for idx, (start, end) in enumerate(segments[start_idx:], start=start_idx + 1):
                try:
                    df = self._repo.fetch_and_cache_kline(
                        code=task.code,
                        kline_type=task.target_kline_type,
                        start=start,
                        end=end,
                        adjust=task.adjust,
                        count=1000,
                    )
                    total_rows += len(df)
                    task.minute_total_rows = total_rows
                    task.segments_done = idx
                    task.progress = round(idx / len(segments), 4)
                    task.message = f"分钟数据 {idx}/{len(segments)} 段已缓存"
                    task.updated_at = datetime.now().isoformat()
                    self._persist(task)
                    self._broadcast_kline_progress(task)
                except Exception as seg_err:
                    logger.warning("[prefetch] 分段拉取失败 %s %s~%s: %s", task.code, start, end, seg_err)
                    task.segments_done = idx
                    task.progress = round(idx / len(segments), 4)
                    task.updated_at = datetime.now().isoformat()
                    self._persist(task)
                    self._broadcast_kline_progress(task)

            task.status = PrefetchStatus.DONE
            task.progress = 1.0
            task.message = f"分钟数据预取完成，共 {total_rows} 条"
            task.updated_at = datetime.now().isoformat()
            self._persist(task)
            self._broadcast_kline_progress(task)
        except Exception as e:
            logger.error("[prefetch] 分钟分段拉取失败 %s: %s", task.code, e)
            task.status = PrefetchStatus.FAILED
            task.error = str(e)
            task.updated_at = datetime.now().isoformat()
            self._persist(task)
            self._broadcast_kline_progress(task)

    @staticmethod
    def _build_year_segments() -> List[tuple[str, str]]:
        """构造从 2015 年到今年的年度分段（可根据实际需求扩展）。"""
        current_year = datetime.now().year
        start_year = 2015
        segments: List[tuple[str, str]] = []
        for year in range(start_year, current_year + 1):
            segments.append((f"{year}-01-01", f"{year}-12-31"))
        return segments

    @staticmethod
    def is_minute_period(kline_type: str) -> bool:
        return kline_type in TieredPrefetchService.MINUTE_PERIODS
