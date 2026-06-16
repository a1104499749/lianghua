"""
Indicators API 深度测试 — 验证依赖注入修复（1 端点）

关键回归测试:
- main.py 中 set_indicators_cache() 调用缺失曾导致此端点崩溃
- 修复后确保 /api/indicator/{code} 可正常访问

运行:
    python -m pytest tests/test_api_indicators.py -v
"""
import pytest

from conftest import SAMPLE_STOCK, assert_unified_response, OK_STATUS_CODES

_CODE = SAMPLE_STOCK


class TestIndicators:
    """技术指标端点"""

    @pytest.mark.integration
    def test_get_indicators_basic(self, client):
        """GET /api/indicator/{code} 基础调用"""
        resp = client.get(f"/api/indicator/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body
        assert "message" in body

    @pytest.mark.integration
    def test_get_indicators_with_type(self, client):
        """GET /api/indicator/{code}?type=day"""
        resp = client.get(f"/api/indicator/{_CODE}?type=day")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_get_indicators_with_specific(self, client):
        """GET /api/indicator/{code}?indicators=ma,rsi"""
        resp = client.get(f"/api/indicator/{_CODE}?indicators=ma,rsi")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_get_indicators_invalid_code(self, client):
        """无效股票代码应优雅降级"""
        resp = client.get("/api/indicator/INVALID.CODE")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body


class TestIndicatorsDependencyInjection:
    """依赖注入回归测试

    修复前: main.py lifespan 未调用 set_cache()（indicators 模块），
    导致 _cache 为 None，请求时抛 AttributeError。
    """

    @pytest.mark.integration
    def test_no_none_type_error(self, client):
        """请求不应因 _cache=None 而抛 NoneType 错误"""
        resp = client.get(f"/api/indicator/{_CODE}")
        if resp.status_code == 500:
            body = resp.json()
            msg = body.get("message", "")
            assert "NoneType" not in msg, f"依赖注入失败: {msg}"
            assert "'NoneType'" not in msg, f"依赖注入失败: {msg}"
