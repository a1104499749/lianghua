"""
K 线分层预取进度 API 测试（v3.0）

验证 GET /api/v1/market-data/kline/fetch-progress/{task_id}
"""
from __future__ import annotations

import os
import sys

import pytest

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from fastapi.testclient import TestClient

from applications.market_data.prefetch import TieredPrefetchService
from domains.market_data.entities import PrefetchStatus
from presentation.deps import get_tiered_prefetch_service
from presentation.main import app


@pytest.fixture
def client():
    svc = TieredPrefetchService()
    app.dependency_overrides[get_tiered_prefetch_service] = lambda: svc
    with TestClient(app) as tc:
        yield tc, svc
    app.dependency_overrides.clear()


class TestKLineFetchProgress:
    def test_get_progress_returns_task(self, client):
        tc, svc = client
        task = svc.submit("SH.600000", "K_1M", "QFQ")
        task.status = PrefetchStatus.RUNNING
        task.progress = 0.35
        task.message = "分钟数据 3/10 段已缓存"

        resp = tc.get(f"/api/v1/market-data/kline/fetch-progress/{task.task_id}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        data = body["data"]
        assert data["task_id"] == task.task_id
        assert data["code"] == "SH.600000"
        assert data["status"] == "running"
        assert data["progress"] == 0.35
        assert data["message"] == "分钟数据 3/10 段已缓存"

    def test_get_progress_not_found(self, client):
        tc, _svc = client
        resp = tc.get("/api/v1/market-data/kline/fetch-progress/not-exist")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] != 0
        assert "任务不存在" in body["message"]

    def test_list_tasks_by_code_endpoint(self, client):
        tc, svc = client
        svc.submit("SH.600000", "K_1M", "QFQ")
        svc.submit("SH.600000", "K_1M", "QFQ")
        svc.submit("SZ.000001", "K_1M", "QFQ")

        resp = tc.get("/api/v1/market-data/kline/fetch-tasks/SH.600000")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        data = body["data"]
        assert data["code"] == "SH.600000"
        assert data["count"] == 2
        assert len(data["tasks"]) == 2
