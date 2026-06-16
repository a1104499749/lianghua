"""
Trace API 深度测试（6 端点）+ Cache Health

覆盖:
- 事件追踪（evaluation/log）
- 因子值追踪
- K线追踪
- 通用追踪
- 缓存健康检查

运行:
    python -m pytest tests/test_api_trace.py -v
"""
import pytest

from conftest import SAMPLE_STOCK, assert_unified_response, OK_STATUS_CODES

_CODE = SAMPLE_STOCK


class TestEventTrace:
    """事件追踪"""

    @pytest.mark.integration
    def test_trace_event_evaluation(self, client):
        """GET /api/trace/event_evaluation/{evaluation_id}"""
        resp = client.get("/api/trace/event_evaluation/test_eval_001")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_trace_event_log(self, client):
        """GET /api/trace/event_log/{event_id}"""
        resp = client.get("/api/trace/event_log/test_log_001")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestFactorTrace:
    """因子值追踪"""

    @pytest.mark.integration
    def test_trace_factor_value(self, client):
        """GET /api/trace/factor_value/{code}/{factor_id}/{time_key}"""
        resp = client.get(f"/api/trace/factor_value/{_CODE}/ma5/2024-01-01")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_trace_factor_value_with_params(self, client):
        """带 kline_type 和 params_hash 查询参数"""
        resp = client.get(
            f"/api/trace/factor_value/{_CODE}/rsi/2024-01-01?kline_type=day"
        )
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)


class TestKlineTrace:
    """K线追踪"""

    @pytest.mark.integration
    def test_trace_kline(self, client):
        """GET /api/trace/kline/{code}/{time_key}"""
        resp = client.get(f"/api/trace/kline/{_CODE}/2024-01-01")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestGenericTrace:
    """通用追踪 + 缓存健康"""

    @pytest.mark.integration
    def test_trace_generic(self, client):
        """GET /api/trace/{table}/{row_id}"""
        resp = client.get("/api/trace/kline_cache/1")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_cache_health(self, client):
        """GET /api/trace/cache/health 缓存健康检查"""
        resp = client.get("/api/trace/cache/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        assert "data" in body


class TestTraceResponseFormat:
    """Trace API 响应格式一致性"""

    @pytest.mark.smoke
    @pytest.mark.parametrize("path", [
        "/api/trace/event_evaluation/test",
        "/api/trace/event_log/test",
        f"/api/trace/factor_value/{_CODE}/test/2024-01-01",
        f"/api/trace/kline/{_CODE}/2024-01-01",
        "/api/trace/kline_cache/1",
        "/api/trace/cache/health",
    ])
    def test_response_format(self, client, path):
        resp = client.get(path)
        assert_unified_response(resp)
