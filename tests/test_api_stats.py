"""
Stats + Annotations API 深度测试（14 端点）

覆盖:
- 股票统计（日/分钟/自定义粒度）
- 标注管理（增删查）
- 数据摘要、抓取日志
- 支撑阻力、放量回测、日内分层

运行:
    python -m pytest tests/test_api_stats.py -v
"""
import pytest

from conftest import SAMPLE_STOCK, assert_unified_response, OK_STATUS_CODES

_CODE = SAMPLE_STOCK


class TestStockStats:
    """股票统计"""

    @pytest.mark.integration
    def test_stats_basic(self, client):
        """GET /api/stats/{code}"""
        resp = client.get(f"/api/stats/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_stats_with_granularity(self, client):
        """GET /api/stats/{code}?granularity=day"""
        resp = client.get(f"/api/stats/{_CODE}?granularity=day")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_stats_intraday(self, client):
        """GET /api/stats/{code}/intraday"""
        resp = client.get(f"/api/stats/{_CODE}/intraday")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_stats_custom(self, client):
        """POST /api/stats/{code}/custom"""
        resp = client.post(f"/api/stats/{_CODE}/custom", json={})
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_stats_granularity(self, client):
        """GET /api/stats/{code}/granularity"""
        resp = client.get(f"/api/stats/{_CODE}/granularity")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestAnnotations:
    """标注管理"""

    @pytest.mark.integration
    def test_get_annotations(self, client):
        """GET /api/annotations/{code}"""
        resp = client.get(f"/api/annotations/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_add_annotation(self, client):
        """POST /api/annotations/{code}"""
        payload = {"type": "test", "text": "pytest annotation", "date": "2024-01-01"}
        resp = client.post(f"/api/annotations/{_CODE}", json=payload)
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_delete_annotation(self, client):
        """DELETE /api/annotations/{code}/{ann_id}"""
        resp = client.delete(f"/api/annotations/{_CODE}/99999")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body


class TestDataSummary:
    """数据摘要 + 日志"""

    @pytest.mark.integration
    def test_data_summary(self, client):
        """GET /api/data_summary"""
        resp = client.get("/api/data_summary")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_fetch_log(self, client):
        """GET /api/fetch_log"""
        resp = client.get("/api/fetch_log")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_fetch_log_with_params(self, client):
        """GET /api/fetch_log?code=...&limit=10"""
        resp = client.get(f"/api/fetch_log?code={_CODE}&limit=10")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)


class TestAdvancedStats:
    """高级统计功能"""

    @pytest.mark.integration
    def test_support_resistance(self, client):
        """GET /api/stats/{code}/support_resistance"""
        resp = client.get(f"/api/stats/{_CODE}/support_resistance")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_volume_spike_backtest(self, client):
        """GET /api/stats/{code}/volume_spike_backtest"""
        resp = client.get(f"/api/stats/{_CODE}/volume_spike_backtest")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_intraday_layered(self, client):
        """GET /api/stats/{code}/intraday_layered"""
        resp = client.get(f"/api/stats/{_CODE}/intraday_layered")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_clear_stats(self, client):
        """DELETE /api/stats/{code}/clear"""
        resp = client.delete(f"/api/stats/{_CODE}/clear")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_recalculate_stats(self, client):
        """POST /api/stats/{code}/recalculate"""
        resp = client.post(f"/api/stats/{_CODE}/recalculate", json={})
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)
