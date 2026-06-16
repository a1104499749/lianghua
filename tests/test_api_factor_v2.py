"""
Factor V2 API 深度测试（17 端点）

覆盖:
- K线批量获取
- 因子批量计算
- 实时因子
- 组合管理 CRUD（Portfolio）
- 因子值批量写入
- 聚合任务
- 调度器任务
- 缓存健康

运行:
    python -m pytest tests/test_api_factor_v2.py -v
"""
import pytest

from conftest import SAMPLE_STOCK, SAMPLE_STOCKS, assert_unified_response, OK_STATUS_CODES

_CODE = SAMPLE_STOCK


class TestKlineBatch:
    """K线批量获取"""

    @pytest.mark.integration
    def test_kline_batch(self, client):
        """GET /api/factor_v2/kline/batch?codes=..."""
        codes = ",".join(SAMPLE_STOCKS)
        resp = client.get(f"/api/factor_v2/kline/batch?codes={codes}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_kline_batch_single_code(self, client):
        """单只股票批量获取"""
        resp = client.get(f"/api/factor_v2/kline/batch?codes={_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)


class TestFactorsBatch:
    """因子批量计算"""

    @pytest.mark.integration
    def test_factors_batch(self, client):
        """POST /api/factor_v2/factors/batch"""
        payload = {"codes": SAMPLE_STOCKS, "factors": ["ma5"]}
        resp = client.post("/api/factor_v2/factors/batch", json=payload)
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_factors_batch_empty(self, client):
        """空 body 应优雅降级"""
        resp = client.post("/api/factor_v2/factors/batch", json={})
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)


class TestRealtimeFactor:
    """实时因子"""

    @pytest.mark.integration
    def test_realtime_factor(self, client):
        """GET /api/factor_v2/realtime_factor/{code}"""
        resp = client.get(f"/api/factor_v2/realtime_factor/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_realtime_factor_cleanup(self, client):
        """POST /api/factor_v2/realtime_factor/cleanup"""
        resp = client.post("/api/factor_v2/realtime_factor/cleanup")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestPortfolioCRUD:
    """组合管理 CRUD"""

    @pytest.mark.integration
    def test_portfolio_list(self, client):
        """GET /api/factor_v2/portfolio"""
        resp = client.get("/api/factor_v2/portfolio")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_portfolio_create(self, client):
        """POST /api/factor_v2/portfolio"""
        payload = {"name": "pytest_portfolio", "codes": SAMPLE_STOCKS}
        resp = client.post("/api/factor_v2/portfolio", json=payload)
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_portfolio_get(self, client):
        """GET /api/factor_v2/portfolio/{portfolio_id}"""
        resp = client.get("/api/factor_v2/portfolio/999")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_portfolio_update(self, client):
        """PUT /api/factor_v2/portfolio/{portfolio_id}"""
        resp = client.put("/api/factor_v2/portfolio/999", json={"name": "updated"})
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_portfolio_delete(self, client):
        """DELETE /api/factor_v2/portfolio/{portfolio_id}"""
        resp = client.delete("/api/factor_v2/portfolio/999")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_portfolio_events(self, client):
        """GET /api/factor_v2/portfolio/{portfolio_id}/events"""
        resp = client.get("/api/factor_v2/portfolio/999/events")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_portfolio_compute_factors(self, client):
        """POST /api/factor_v2/portfolio/{portfolio_id}/compute_factors"""
        resp = client.post("/api/factor_v2/portfolio/999/compute_factors")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestFactorValueBatch:
    """因子值批量写入"""

    @pytest.mark.integration
    def test_factor_value_batch(self, client):
        """POST /api/factor_v2/factor_value/batch"""
        resp = client.post("/api/factor_v2/factor_value/batch", json={})
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestAggregation:
    """聚合任务"""

    @pytest.mark.integration
    def test_aggregation_run(self, client):
        """POST /api/factor_v2/aggregation/run"""
        resp = client.post("/api/factor_v2/aggregation/run")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_aggregation_last(self, client):
        """GET /api/factor_v2/aggregation/last"""
        resp = client.get("/api/factor_v2/aggregation/last")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_aggregation_stats(self, client):
        """GET /api/factor_v2/aggregation/stats"""
        resp = client.get("/api/factor_v2/aggregation/stats")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestSchedulerAndHealth:
    """调度器 + 健康检查"""

    @pytest.mark.integration
    def test_scheduler_tasks(self, client):
        """GET /api/factor_v2/scheduler/tasks"""
        resp = client.get("/api/factor_v2/scheduler/tasks")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_cache_health(self, client):
        """GET /api/factor_v2/cache/health"""
        resp = client.get("/api/factor_v2/cache/health")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body
