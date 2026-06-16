"""
Trades API 深度测试（6 端点）

覆盖:
- 交易记录查询
- 交易摘要
- 个股交易
- 持仓查询
- K线标记
- 交易同步

运行:
    python -m pytest tests/test_api_trades.py -v
"""
import pytest

from conftest import SAMPLE_STOCK, assert_unified_response, OK_STATUS_CODES

_CODE = SAMPLE_STOCK


class TestTradeQueries:
    """交易记录查询"""

    @pytest.mark.integration
    def test_get_trades(self, client):
        """GET /api/trades"""
        resp = client.get("/api/trades")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_get_trades_with_filters(self, client):
        """GET /api/trades?code=...&limit=10"""
        resp = client.get(f"/api/trades?code={_CODE}&limit=10")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_trade_summary(self, client):
        """GET /api/trades/summary 交易摘要"""
        resp = client.get("/api/trades/summary")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_stock_trades(self, client):
        """GET /api/trades/stock/{code}"""
        resp = client.get(f"/api/trades/stock/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestHoldingsAndMarkers:
    """持仓 + K线标记"""

    @pytest.mark.integration
    def test_holdings(self, client):
        """GET /api/trades/holdings"""
        resp = client.get("/api/trades/holdings")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_holdings_with_date(self, client):
        """GET /api/trades/holdings?snapshot_date=2024-01-01"""
        resp = client.get("/api/trades/holdings?snapshot_date=2024-01-01")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_kline_markers(self, client):
        """GET /api/trades/kline_markers/{code}"""
        resp = client.get(f"/api/trades/kline_markers/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestTradeSync:
    """交易同步"""

    @pytest.mark.integration
    def test_sync_trades(self, client):
        """POST /api/trades/sync"""
        resp = client.post("/api/trades/sync")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestTradesResponseFormat:
    """交易 API 响应格式一致性"""

    @pytest.mark.smoke
    @pytest.mark.parametrize("path", [
        "/api/trades",
        "/api/trades/summary",
        f"/api/trades/stock/{SAMPLE_STOCK}",
        "/api/trades/holdings",
        f"/api/trades/kline_markers/{SAMPLE_STOCK}",
    ])
    def test_response_format(self, client, path):
        resp = client.get(path)
        assert_unified_response(resp)
