"""
K 线分层异步预取服务测试（v3.0）

验证 TieredPrefetchService 的任务提交、日线同步拉取、分钟分段拉取及进度查询。
"""
from __future__ import annotations

import os
import sys
import pandas as pd
import pytest

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from applications.market_data.prefetch import TieredPrefetchService
from domains.market_data.entities import PrefetchStatus
from infrastructure.market_data.repositories import InMemoryPrefetchTaskRepository


class FakeKLineRepository:
    """模拟 K 线仓储：支持日线拉取与分钟分段缓存。"""

    def __init__(self):
        self.calls = []

    def get_kline(self, code: str, kline_type: str, adjust: str = "QFQ") -> pd.DataFrame:
        self.calls.append(("get_kline", code, kline_type, adjust))
        return pd.DataFrame([
            {"time_key": "2024-01-02", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5, "volume": 1000},
            {"time_key": "2024-01-03", "open": 10.5, "high": 11.5, "low": 10.0, "close": 11.0, "volume": 1200},
        ])

    def fetch_and_cache_kline(
        self,
        code: str,
        kline_type: str,
        start: str,
        end: str,
        adjust: str = "QFQ",
        count: int = 1000,
    ) -> pd.DataFrame:
        self.calls.append(("fetch_and_cache_kline", code, kline_type, start, end, adjust, count))
        return pd.DataFrame([
            {"time_key": f"{start} 09:30:00", "open": 10.0, "high": 10.1, "low": 9.9, "close": 10.0, "volume": 100},
        ])


class TestTieredPrefetchService:
    def test_submit_creates_pending_task(self):
        svc = TieredPrefetchService()
        task = svc.submit("SH.600000", "K_1M", "QFQ")

        assert task.code == "SH.600000"
        assert task.target_kline_type == "K_1M"
        assert task.adjust == "QFQ"
        assert task.status == PrefetchStatus.PENDING
        assert task.task_id
        assert svc.get_task(task.task_id) is task

    def test_is_minute_period(self):
        assert TieredPrefetchService.is_minute_period("K_1M") is True
        assert TieredPrefetchService.is_minute_period("K_5M") is True
        assert TieredPrefetchService.is_minute_period("K_DAY") is False
        assert TieredPrefetchService.is_minute_period("K_WEEK") is False

    def test_run_sync_initial_populates_daily_rows(self):
        repo = FakeKLineRepository()
        svc = TieredPrefetchService(repository=repo)
        task = svc.submit("SH.600000", "K_1M", "QFQ")

        df = svc.run_sync_initial(task.task_id)

        assert df is not None
        assert len(df) == 2
        assert task.daily_rows == 2
        assert task.status == PrefetchStatus.RUNNING
        assert "日线已就绪" in task.message
        assert repo.calls[0] == ("get_kline", "SH.600000", "K_DAY", "QFQ")

    def test_run_sync_initial_returns_none_when_task_missing(self):
        svc = TieredPrefetchService(repository=FakeKLineRepository())
        assert svc.run_sync_initial("non-existent") is None

    def test_run_async_minute_segments_updates_progress_and_done(self):
        repo = FakeKLineRepository()
        svc = TieredPrefetchService(repository=repo)
        task = svc.submit("SH.600000", "K_1M", "QFQ")
        svc.run_sync_initial(task.task_id)

        svc.run_async_minute_segments(task.task_id)

        assert task.status == PrefetchStatus.DONE
        assert task.progress == 1.0
        assert task.segments_done == task.segments_total
        assert task.minute_total_rows == task.segments_total
        assert "分钟数据预取完成" in task.message
        # 验证按年度分段调用
        assert sum(1 for c in repo.calls if c[0] == "fetch_and_cache_kline") == task.segments_total

    def test_to_dict_serializes_status(self):
        svc = TieredPrefetchService()
        task = svc.submit("SH.600000")
        d = task.to_dict()
        assert d["status"] == "pending"
        assert d["task_id"] == task.task_id
        assert "progress" in d

    def test_task_persisted_on_submit(self):
        task_repo = InMemoryPrefetchTaskRepository()
        svc = TieredPrefetchService(task_repository=task_repo)
        task = svc.submit("SH.600000", "K_1M", "QFQ")

        persisted = task_repo.get(task.task_id)
        assert persisted is not None
        assert persisted.status == PrefetchStatus.PENDING

    def test_recover_running_tasks_resumes_progress(self):
        task_repo = InMemoryPrefetchTaskRepository()
        # 模拟应用重启前有一个 running 任务并已保存
        from domains.market_data.entities import TieredPrefetchTask
        from datetime import datetime

        task = TieredPrefetchTask(
            task_id="recovered-task-1",
            code="SH.600000",
            target_kline_type="K_1M",
            adjust="QFQ",
            status=PrefetchStatus.RUNNING,
            progress=0.4,
            segments_done=4,
            created_at=datetime.now().isoformat(),
            updated_at=datetime.now().isoformat(),
        )
        task_repo.save(task)

        svc = TieredPrefetchService(task_repository=task_repo)
        recovered = svc.recover_running_tasks()

        assert len(recovered) == 1
        assert recovered[0].task_id == task.task_id
        assert recovered[0].progress == 0.4
        assert svc.get_task(task.task_id) is not None

    def test_list_tasks_by_code_returns_persisted(self):
        task_repo = InMemoryPrefetchTaskRepository()
        svc = TieredPrefetchService(task_repository=task_repo)
        svc.submit("SH.600000", "K_1M", "QFQ")
        svc.submit("SZ.000001", "K_1M", "QFQ")

        tasks = svc.list_tasks_by_code("SH.600000")
        assert len(tasks) == 1
        assert tasks[0].code == "SH.600000"
