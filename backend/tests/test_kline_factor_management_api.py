"""
K 线/因子数据管理 API 测试（v3.9）

验证：
1. POST /api/v1/market-data/kline/clear
2. POST /api/v1/market-data/kline/refetch
3. POST /api/v1/factor/clear
4. POST /api/v1/factor/recalc
"""
from __future__ import annotations

import os
import sys
from unittest.mock import MagicMock

import pandas as pd
import pytest

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from fastapi.testclient import TestClient

from applications.factor.async_service import FactorAsyncService
from data_infrastructure.container import (
    reset_data_infrastructure,
)
from infrastructure.market_data.repositories import InMemoryMarketDataRepository
from presentation.deps import get_data_infrastructure, get_factor_async_service, get_market_data_repository
from presentation.main import app


class _MockInfra:
    """测试用最小 infra mock，支持 refetch_kline 所需的 get_kline 和 dag.invalidate。"""

    def __init__(self, repo):
        self._repo = repo
        self.invalidated: list[str] = []

    def get_kline(self, code, kline_type="K_DAY", priority=None, timeout=None, adjust="qfq", force_refresh=False):
        return self._repo.get_kline(code=code, kline_type=kline_type, adjust=adjust)

    @property
    def dag(self):
        return self

    def invalidate(self, asset_id: str) -> None:
        self.invalidated.append(asset_id)


class _MockRepo(InMemoryMarketDataRepository):
    """内存版 MarketDataRepository，get_kline 返回固定的新数据，用于测试 refetch。"""

    def get_kline(self, code, kline_type="K_DAY", start=None, end=None, adjust="NONE", count=0):
        df = pd.DataFrame({
            "time_key": ["2024-01-03", "2024-01-04"],
            "open": [12.0, 13.0],
            "high": [13.0, 14.0],
            "low": [11.0, 12.0],
            "close": [12.5, 13.5],
            "volume": [3000, 4000],
            "turnover": [36000, 52000],
            "adjust_type": adjust,
        })
        return df


@pytest.fixture
def client():
    reset_data_infrastructure()

    mock_repo = _MockRepo()
    mock_repo.save_kline(
        "SH.600000",
        "K_DAY",
        pd.DataFrame({
            "time_key": ["2024-01-01", "2024-01-02"],
            "open": [10.0, 11.0],
            "high": [11.0, 12.0],
            "low": [9.0, 10.0],
            "close": [10.5, 11.5],
            "volume": [1000, 2000],
            "turnover": [10000, 22000],
            "adjust_type": "NONE",
        }),
    )
    app.dependency_overrides[get_market_data_repository] = lambda: mock_repo

    mock_results = MagicMock()
    mock_results.clear.return_value = 42
    mock_factor_svc = MagicMock(spec=FactorAsyncService)
    mock_factor_svc._results = mock_results
    task = MagicMock()
    task.to_dict.return_value = {
        "task_id": "factor-test-001",
        "code": "SH.600000",
        "kline_type": "K_DAY",
        "status": "pending",
    }
    mock_factor_svc.submit.return_value = task
    app.dependency_overrides[get_factor_async_service] = lambda: mock_factor_svc

    mock_infra = _MockInfra(mock_repo)
    app.dependency_overrides[get_data_infrastructure] = lambda: mock_infra

    with TestClient(app) as tc:
        yield tc, mock_repo, mock_factor_svc

    app.dependency_overrides.clear()
    reset_data_infrastructure()


class TestKLineManagement:
    def test_clear_kline_all(self, client):
        tc, repo, _ = client
        # Verify data exists
        assert not repo.get_kline("SH.600000", "K_DAY").empty

        resp = tc.post("/api/v1/market-data/kline/clear", json={})
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        assert body["data"]["deleted_rows"] >= 1

    def test_clear_kline_by_code(self, client):
        tc, repo, _ = client
        resp = tc.post("/api/v1/market-data/kline/clear", json={"code": "SH.600000"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        assert body["data"]["deleted_rows"] >= 1

    def test_refetch_kline(self, client):
        tc, repo, _ = client
        resp = tc.post("/api/v1/market-data/kline/refetch", json={
            "code": "SH.600000",
            "kline_type": "K_DAY",
            "adjust": "QFQ",
            "count": 1000,
        })
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        data = body["data"]
        assert data["code"] == "SH.600000"
        assert data["kline_type"] == "K_DAY"
        assert data["count"] == 2
        assert len(data["rows"]) == 2

    def test_refetch_kline_missing_code(self, client):
        tc, _repo, _ = client
        resp = tc.post("/api/v1/market-data/kline/refetch", json={})
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] != 0


class TestFactorManagement:
    def test_clear_factor_all(self, client):
        tc, _repo, factor_svc = client
        resp = tc.post("/api/v1/factor/clear", json={})
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        assert body["data"]["deleted_rows"] == 42
        factor_svc._results.clear.assert_called_once_with(code=None, kline_type=None)

    def test_clear_factor_by_code_and_type(self, client):
        tc, _repo, factor_svc = client
        resp = tc.post("/api/v1/factor/clear", json={"code": "SH.600000", "kline_type": "K_DAY"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        factor_svc._results.clear.assert_called_with(code="SH.600000", kline_type="K_DAY")

    def test_recalc_factors(self, client):
        tc, _repo, factor_svc = client
        resp = tc.post("/api/v1/factor/recalc", json={
            "code": "SH.600000",
            "kline_type": "K_DAY",
        })
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        data = body["data"]
        assert data["task_id"] == "factor-test-001"
        factor_svc._results.clear.assert_called_with(code="SH.600000", kline_type="K_DAY")
        factor_svc.submit.assert_called_once()

    def test_recalc_factors_missing_code(self, client):
        tc, _repo, _factor_svc = client
        resp = tc.post("/api/v1/factor/recalc", json={})
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] != 0
