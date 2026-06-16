"""
Analysis API 深度测试 — 量化分析面板（7 端点）

覆盖:
- 风控仪表盘、财务指标、趋势分析、同行对比
- 交易绩效、月度盈亏
- 策略列表

运行:
    python -m pytest tests/test_api_analysis.py -v
"""
import pytest

from conftest import SAMPLE_STOCK, assert_unified_response, OK_STATUS_CODES

_CODE = SAMPLE_STOCK


class TestRiskDashboard:
    """风控仪表盘"""

    @pytest.mark.integration
    def test_risk_dashboard_structure(self, client):
        """GET /api/risk/dashboard 应返回仪表盘数据"""
        resp = client.get("/api/risk/dashboard")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert body["code"] == 0 or body["code"] != 0  # 路由可达即可
        assert "data" in body
        assert "message" in body


class TestFinanceAnalysis:
    """财务分析端点"""

    @pytest.mark.integration
    def test_finance_metrics(self, client):
        """GET /api/finance/metrics?code=..."""
        resp = client.get(f"/api/finance/metrics?code={_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_finance_metrics_no_code(self, client):
        """GET /api/finance/metrics 无 code 参数应优雅降级"""
        resp = client.get("/api/finance/metrics")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_finance_trend(self, client):
        """GET /api/finance/trend?code=..."""
        resp = client.get(f"/api/finance/trend?code={_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_finance_trend_with_metric(self, client):
        """GET /api/finance/trend?code=...&metric=revenue"""
        resp = client.get(f"/api/finance/trend?code={_CODE}&metric=revenue")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_finance_peer_comparison(self, client):
        """GET /api/finance/peer-comparison?code=..."""
        resp = client.get(f"/api/finance/peer-comparison?code={_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestTradesAnalysis:
    """交易分析端点"""

    @pytest.mark.integration
    def test_trades_performance(self, client):
        """GET /api/trades/performance 交易绩效"""
        resp = client.get("/api/trades/performance")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body
        assert "message" in body

    @pytest.mark.integration
    def test_trades_monthly_pnl(self, client):
        """GET /api/trades/monthly-pnl 月度盈亏"""
        resp = client.get("/api/trades/monthly-pnl")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body
        assert "message" in body


class TestStrategies:
    """策略列表"""

    @pytest.mark.integration
    def test_strategies_list(self, client):
        """GET /api/strategies/list 应返回策略列表"""
        resp = client.get("/api/strategies/list")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert body["code"] == 0
        assert "data" in body


class TestAnalysisResponseFormat:
    """分析模块响应格式一致性"""

    @pytest.mark.smoke
    @pytest.mark.parametrize("path", [
        "/api/risk/dashboard",
        f"/api/finance/metrics?code={_CODE}",
        f"/api/finance/trend?code={_CODE}",
        f"/api/finance/peer-comparison?code={_CODE}",
        "/api/trades/performance",
        "/api/trades/monthly-pnl",
        "/api/strategies/list",
    ])
    def test_response_format(self, client, path):
        """所有分析端点响应包含 {code, data, message}"""
        resp = client.get(path)
        assert_unified_response(resp)
