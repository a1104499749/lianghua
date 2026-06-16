"""
Data Ops API 深度测试 — 验证依赖注入修复（12 端点）

关键回归测试:
- main.py 中 set_data_ops_deps() 调用缺失曾导致所有 data_ops 端点崩溃
- 此文件确保修复后所有端点可正常访问

运行:
    python -m pytest tests/test_api_data_ops.py -v
"""
import pytest

from conftest import SAMPLE_STOCK, assert_unified_response, OK_STATUS_CODES

_CODE = SAMPLE_STOCK


class TestFetchOperations:
    """数据抓取操作"""

    @pytest.mark.integration
    def test_fetch_stock(self, client):
        """POST /api/fetch_stock 抓取单只股票"""
        resp = client.post("/api/fetch_stock", json={"code": _CODE})
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_fetch_all(self, client):
        """POST /api/fetch_all 抓取全部"""
        resp = client.post("/api/fetch_all", json={})
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_fetch_status(self, client):
        """GET /api/fetch_status 抓取状态"""
        resp = client.get("/api/fetch_status")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        assert "data" in body

    @pytest.mark.integration
    def test_fetch_cancel(self, client):
        """POST /api/fetch_cancel 取消抓取"""
        resp = client.post("/api/fetch_cancel")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestBacktestOps:
    """回测操作"""

    @pytest.mark.integration
    def test_backtest_all(self, client):
        """POST /api/backtest_all 批量回测"""
        resp = client.post("/api/backtest_all", json={})
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_backtest_status(self, client):
        """GET /api/backtest_status 回测状态"""
        resp = client.get("/api/backtest_status")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_backtest_results(self, client):
        """GET /api/backtest_results 回测结果"""
        resp = client.get("/api/backtest_results")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_backtest_results_with_filter(self, client):
        """GET /api/backtest_results?code=...&strategy=..."""
        resp = client.get(f"/api/backtest_results?code={_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)


class TestDataQueries:
    """数据查询"""

    @pytest.mark.integration
    def test_data_coverage(self, client):
        """GET /api/data_coverage 数据覆盖度"""
        resp = client.get(f"/api/data_coverage?code={_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_kline_types(self, client):
        """GET /api/kline_types K线类型列表"""
        resp = client.get("/api/kline_types")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        assert "data" in body

    @pytest.mark.integration
    def test_search_stocks(self, client):
        """GET /api/search_stocks?q=..."""
        resp = client.get("/api/search_stocks?q=601")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_data_stats(self, client):
        """GET /api/data_stats/{code}"""
        resp = client.get(f"/api/data_stats/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_delete_stock(self, client):
        """DELETE /api/stocks/{code}"""
        resp = client.delete(f"/api/stocks/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestDataOpsDependencyInjection:
    """依赖注入回归测试

    修复前: main.py lifespan 未调用 set_data_ops_deps()，
    导致所有 data_ops 端点的 _cache / _get_client 等为 None，
    请求时会抛 AttributeError。
    """

    @pytest.mark.integration
    def test_fetch_status_no_crash(self, client):
        """fetch_status 不应因依赖未注入而崩溃"""
        resp = client.get("/api/fetch_status")
        # 如果是 500 且 message 含 NoneType/AttributeError，说明注入失败
        if resp.status_code == 500:
            body = resp.json()
            msg = body.get("message", "")
            assert "NoneType" not in msg, f"依赖注入失败: {msg}"
            assert "not defined" not in msg, f"变量未定义: {msg}"

    @pytest.mark.integration
    def test_kline_types_no_crash(self, client):
        """kline_types 不应因依赖未注入而崩溃"""
        resp = client.get("/api/kline_types")
        if resp.status_code == 500:
            body = resp.json()
            msg = body.get("message", "")
            assert "NoneType" not in msg, f"依赖注入失败: {msg}"

    @pytest.mark.integration
    def test_backtest_status_no_crash(self, client):
        """backtest_status 不应因依赖未注入而崩溃"""
        resp = client.get("/api/backtest_status")
        if resp.status_code == 500:
            body = resp.json()
            msg = body.get("message", "")
            assert "NoneType" not in msg, f"依赖注入失败: {msg}"
