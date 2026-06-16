"""
Finance API 深度测试（6 端点）

覆盖:
- 财务报表（收入/资产负债/现金流）
- 公司档案、同步数据、综合概览

运行:
    python -m pytest tests/test_api_finance.py -v
"""
import pytest

from conftest import SAMPLE_STOCK, assert_unified_response, OK_STATUS_CODES

_CODE = SAMPLE_STOCK


class TestFinancialStatements:
    """财务报表"""

    @pytest.mark.integration
    def test_income_statement(self, client):
        """GET /api/finance/{code}/income"""
        resp = client.get(f"/api/finance/{_CODE}/income")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_income_with_limit(self, client):
        """GET /api/finance/{code}/income?limit=5"""
        resp = client.get(f"/api/finance/{_CODE}/income?limit=5")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_balance_sheet(self, client):
        """GET /api/finance/{code}/balance"""
        resp = client.get(f"/api/finance/{_CODE}/balance")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_cashflow(self, client):
        """GET /api/finance/{code}/cashflow"""
        resp = client.get(f"/api/finance/{_CODE}/cashflow")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestCompanyProfile:
    """公司档案"""

    @pytest.mark.integration
    def test_profile(self, client):
        """GET /api/finance/{code}/profile"""
        resp = client.get(f"/api/finance/{_CODE}/profile")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_profile_invalid_code(self, client):
        """无效股票代码应优雅降级"""
        resp = client.get("/api/finance/INVALID.CODE/profile")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body


class TestFinanceOperations:
    """财务操作"""

    @pytest.mark.integration
    def test_sync_financials(self, client):
        """POST /api/finance/{code}/sync"""
        resp = client.post(f"/api/finance/{_CODE}/sync")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_overview(self, client):
        """GET /api/finance/{code}/overview"""
        resp = client.get(f"/api/finance/{_CODE}/overview")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestFinanceResponseFormat:
    """财务 API 响应格式一致性"""

    @pytest.mark.smoke
    @pytest.mark.parametrize("path", [
        f"/api/finance/{SAMPLE_STOCK}/income",
        f"/api/finance/{SAMPLE_STOCK}/balance",
        f"/api/finance/{SAMPLE_STOCK}/cashflow",
        f"/api/finance/{SAMPLE_STOCK}/profile",
        f"/api/finance/{SAMPLE_STOCK}/overview",
    ])
    def test_response_format(self, client, path):
        resp = client.get(path)
        assert_unified_response(resp)
