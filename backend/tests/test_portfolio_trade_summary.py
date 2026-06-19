"""
portfolio 成交记录摘要 API 测试（v3.0）

验证 GET /api/v1/portfolio/trades/summary 的汇总逻辑。
"""
from __future__ import annotations

import os
import sys

import pytest

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from fastapi.testclient import TestClient

from presentation.deps import get_portfolio_app_service
from presentation.main import app


class FakePortfolioAppService:
    """模拟 PortfolioApplicationService，返回固定成交记录。"""

    def __init__(self, trades):
        self._trades = trades

    def list_trades(self, limit: int = 10000):
        return self._trades[:limit]


@pytest.fixture
def client():
    trades = [
        {
            "code": "SH.600000",
            "name": "浦发银行",
            "side": "buy",
            "amount": 10000.0,
            "business_type": "证券买入",
            "settle_date": "2024-01-10",
        },
        {
            "code": "SH.600000",
            "name": "浦发银行",
            "side": "sell",
            "amount": 11000.0,
            "business_type": "证券卖出",
            "settle_date": "2024-06-15",
        },
        {
            "code": "SZ.000001",
            "name": "平安银行",
            "side": "buy",
            "amount": 5000.0,
            "business_type": "证券买入",
            "settle_date": "2024-03-20",
        },
    ]
    app.dependency_overrides[get_portfolio_app_service] = lambda: FakePortfolioAppService(trades)
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


class TestTradesSummary:
    def test_summary_returns_total_and_aggregations(self, client):
        resp = client.get("/api/v1/portfolio/trades/summary")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        data = body["data"]

        assert data["total_count"] == 3
        assert data["date_range"]["start"] == "2024-01-10"
        assert data["date_range"]["end"] == "2024-06-15"

        by_type = {item["type"]: item["count"] for item in data["by_type"]}
        assert by_type.get("证券买入") == 2
        assert by_type.get("证券卖出") == 1

        by_stock = {item["code"]: item for item in data["by_stock"]}
        assert len(by_stock) == 2
        assert by_stock["SH.600000"]["count"] == 2
        assert by_stock["SH.600000"]["buy_amount"] == 10000.0
        assert by_stock["SH.600000"]["sell_amount"] == 11000.0
        assert by_stock["SZ.000001"]["buy_amount"] == 5000.0
        assert by_stock["SZ.000001"]["sell_amount"] == 0.0

    def test_summary_empty_trades(self, client):
        app.dependency_overrides[get_portfolio_app_service] = lambda: FakePortfolioAppService([])
        resp = client.get("/api/v1/portfolio/trades/summary")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        data = body["data"]
        assert data["total_count"] == 0
        assert data["by_type"] == []
        assert data["by_stock"] == []
        assert data["date_range"]["start"] == ""
        assert data["date_range"]["end"] == ""
