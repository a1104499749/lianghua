"""
K 线分层异步预取服务（v3.1）

策略：
1. 优先拉取日线级别及以上数据，确保 K 线面板能立即渲染基础图表。
2. 随后按年度分段拉取分钟级数据，逐段写入缓存，避免一次性数万条阻塞。
3. 进度持久化到本地 SQLite 任务表，应用重启或网络中断后可恢复。

所有耗时操作均通过 FastAPI BackgroundTasks 在后台执行，HTTP 端点立即返回
任务 ID 与已就绪的日线数据。
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Dict, List, Optional

import pandas as pd

from domains.market_data.entities import PrefetchStatus, TieredPrefetchTask
from domains.market_data.repositories import IPrefetchTaskRepository

logger = logging.getLogger(__name__)


class TieredPrefetchService:
    """分层异步预取服务。

    内存中维护任务状态；同时通过 IPrefetchTaskRepository 持久化到 SQLite，
    支持应用重启后恢复未完成的分钟数据拉取。
    """

    # 分钟级周期 -> 单段时长（按自然年）
    MINUTE_PERIODS = {"K_1M", "K_3M", "K_5M", "K_10M", "K_15M", "K_30M", "K_60M", "K_120M"}

    def __init__(
        self,
        repository: Optional[object] = None,
        task_repository: Optional[IPrefetchTaskRepository] = None,
    ):
        self._repo = repository
        self._task_repo = task_repository
        self._tasks: Dict[str, TieredPrefetchTask] = {}

    def set_repository(self, repository: object) -> None:
        self._repo = repository

    def set_task_repository(self, task_repository: IPrefetchTaskRepository) -> None:
        self._task_repo = task_repository

    def _persist(self, task: TieredPrefetchTask) -> None:
        """持久化任务状态，失败时只记录日志不抛异常。"""
        if self._task_repo is None:
            return
        try:
            task.updated_at = datetime.now().isoformat()
            self._task_repo.save(task)
        except Exception as e:
            logger.warning(f"[prefetch] 任务状态持久化失败 {task.task_id}: {e}")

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
            logger.warning(f"[prefetch] 读取任务 {task_id} 失败: {e}")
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
                logger.warning(f"[prefetch] 按代码查询任务失败 {code}: {e}")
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
                    f"[prefetch] 恢复未完成任务 {task.task_id} "
                    f"({task.code} {task.target_kline_type} {task.segments_done}/{task.segments_total})"
                )
            return running
        except Exception as e:
            logger.warning(f"[prefetch] 恢复任务失败: {e}")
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
            return df_daily
        except Exception as e:
            logger.error(f"[prefetch] 日线拉取失败 {task.code}: {e}")
            task.status = PrefetchStatus.FAILED
            task.error = str(e)
            task.updated_at = datetime.now().isoformat()
            self._persist(task)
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
                except Exception as seg_err:
                    logger.warning(f"[prefetch] 分段拉取失败 {task.code} {start}~{end}: {seg_err}")
                    task.segments_done = idx
                    task.progress = round(idx / len(segments), 4)
                    task.updated_at = datetime.now().isoformat()
                    self._persist(task)

            task.status = PrefetchStatus.DONE
            task.progress = 1.0
            task.message = f"分钟数据预取完成，共 {total_rows} 条"
            task.updated_at = datetime.now().isoformat()
            self._persist(task)
        except Exception as e:
            logger.error(f"[prefetch] 分钟分段拉取失败 {task.code}: {e}")
            task.status = PrefetchStatus.FAILED
            task.error = str(e)
            task.updated_at = datetime.now().isoformat()
            self._persist(task)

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
