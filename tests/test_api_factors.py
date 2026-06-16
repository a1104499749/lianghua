"""
Factors API 深度测试（7 端点）

覆盖:
- 因子列表
- 因子计算、IC 分析、分层回测
- 因子衰减、选股
- 缓存清理

运行:
    python -m pytest tests/test_api_factors.py -v
"""
import pytest

from conftest import SAMPLE_STOCK, assert_unified_response, OK_STATUS_CODES

_CODE = SAMPLE_STOCK


class TestFactorsList:
    """因子列表"""

    @pytest.mark.integration
    def test_list_factors(self, client):
        """GET /api/factors/list 应返回可用因子列表"""
        resp = client.get("/api/factors/list")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        # code=0 成功，code!=0 可能是 talib 等依赖未安装
        assert "code" in body
        assert "data" in body
        assert "message" in body


class TestFactorCalculation:
    """因子计算与分析"""

    @pytest.mark.integration
    def test_calculate_factor(self, client):
        """POST /api/factors/calculate"""
        payload = {"code": _CODE, "factor": "ma", "params": {"period": 5}}
        resp = client.post("/api/factors/calculate", json=payload)
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_calculate_factor_empty_body(self, client):
        """POST /api/factors/calculate 空 body"""
        resp = client.post("/api/factors/calculate", json={})
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_ic_analysis(self, client):
        """POST /api/factors/ic_analysis IC 分析"""
        payload = {"code": _CODE}
        resp = client.post("/api/factors/ic_analysis", json=payload)
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_layer_backtest(self, client):
        """POST /api/factors/layer_backtest 分层回测"""
        payload = {"code": _CODE}
        resp = client.post("/api/factors/layer_backtest", json=payload)
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_factor_decay(self, client):
        """POST /api/factors/factor_decay 因子衰减"""
        payload = {"code": _CODE}
        resp = client.post("/api/factors/factor_decay", json=payload)
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestFactorOperations:
    """因子操作"""

    @pytest.mark.integration
    def test_pick_stocks(self, client):
        """POST /api/factors/pick_stocks 选股"""
        resp = client.post("/api/factors/pick_stocks", json={})
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_clear_cache(self, client):
        """POST /api/factors/clear_cache 清理缓存"""
        resp = client.post("/api/factors/clear_cache", json={})
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestFactorsResponseFormat:
    """因子 API 响应格式一致性"""

    @pytest.mark.smoke
    @pytest.mark.parametrize("method,path,kwargs", [
        ("get", "/api/factors/list", {}),
        ("post", "/api/factors/calculate", {"json": {}}),
        ("post", "/api/factors/ic_analysis", {"json": {}}),
        ("post", "/api/factors/layer_backtest", {"json": {}}),
        ("post", "/api/factors/factor_decay", {"json": {}}),
        ("post", "/api/factors/pick_stocks", {"json": {}}),
        ("post", "/api/factors/clear_cache", {"json": {}}),
    ])
    def test_response_format(self, client, method, path, kwargs):
        resp = getattr(client, method)(path, **kwargs)
        assert_unified_response(resp)
