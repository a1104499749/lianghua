"""
Events API 深度测试（12 端点）

覆盖:
- 事件列表、评估、订阅管理
- 预设方案、预计算
- 因子值查询、最新事件检测

运行:
    python -m pytest tests/test_api_events.py -v
"""
import pytest

from conftest import SAMPLE_STOCK, assert_unified_response, OK_STATUS_CODES

_CODE = SAMPLE_STOCK


class TestEventQueries:
    """事件查询"""

    @pytest.mark.integration
    def test_list_events(self, client):
        """GET /api/events?code=..."""
        resp = client.get(f"/api/events?code={_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_list_events_with_filters(self, client):
        """GET /api/events 带多种过滤参数"""
        resp = client.get(f"/api/events?code={_CODE}&limit=10")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_get_evaluation(self, client):
        """GET /api/events/evaluation?code=..."""
        resp = client.get(f"/api/events/evaluation?code={_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_event_features(self, client):
        """GET /api/events/features"""
        resp = client.get("/api/events/features")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_events_latest(self, client):
        """GET /api/events/latest?code=..."""
        resp = client.get(f"/api/events/latest?code={_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestSubscriptions:
    """事件订阅管理"""

    @pytest.mark.integration
    def test_list_subscriptions(self, client):
        """GET /api/events/subscriptions"""
        resp = client.get("/api/events/subscriptions")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_subscribe(self, client):
        """POST /api/events/subscribe"""
        payload = {"code": _CODE, "feature": "volume_spike"}
        resp = client.post("/api/events/subscribe", json=payload)
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_unsubscribe(self, client):
        """DELETE /api/events/subscribe/{sub_id}"""
        resp = client.delete("/api/events/subscribe/999")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body


class TestPresets:
    """预设方案"""

    @pytest.mark.integration
    def test_list_presets(self, client):
        """GET /api/events/presets"""
        resp = client.get("/api/events/presets")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_apply_preset(self, client):
        """POST /api/events/apply_preset"""
        resp = client.post("/api/events/apply_preset", json={})
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestPrecompute:
    """预计算"""

    @pytest.mark.integration
    def test_trigger_precompute(self, client):
        """POST /api/events/precompute"""
        resp = client.post("/api/events/precompute", json={})
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_task_status(self, client):
        """GET /api/events/task/{task_id}"""
        resp = client.get("/api/events/task/test_task_001")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestFactorValues:
    """因子值查询"""

    @pytest.mark.integration
    def test_factor_values(self, client):
        """GET /api/factors/values?code=...&factor_id=..."""
        resp = client.get(f"/api/factors/values?code={_CODE}&factor_id=ma5")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body
