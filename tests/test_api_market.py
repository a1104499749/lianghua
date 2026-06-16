"""
Market API 深度测试 — K线、回测、行情分析（16 端点）

覆盖:
- 股票列表、K线数据、带均线K线
- 回测（GET + POST）
- 异常检测、资金流、行业分析
- 多周期分析、策略优化
- 市场快照

运行:
    python -m pytest tests/test_api_market.py -v
"""
import pytest

from conftest import SAMPLE_STOCK, assert_unified_response, OK_STATUS_CODES

_CODE = SAMPLE_STOCK


class TestStocksAndKline:
    """股票列表 + K线数据"""

    @pytest.mark.integration
    def test_stocks_list_returns_array(self, client):
        """GET /api/stocks 应返回股票列表"""
        resp = client.get("/api/stocks")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        data = body["data"]
        assert isinstance(data, (list, dict)), f"stocks 数据格式异常: {type(data)}"

    @pytest.mark.integration
    def test_kline_basic(self, client):
        """GET /api/kline/{code} 应返回 K 线数据"""
        resp = client.get(f"/api/kline/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_kline_with_query_params(self, client):
        """GET /api/kline/{code} 带查询参数"""
        resp = client.get(f"/api/kline/{_CODE}?type=day&start=2024-01-01&end=2024-06-01")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_kline_with_ma(self, client):
        """GET /api/kline/{code}/with_ma 应返回带均线的 K 线"""
        resp = client.get(f"/api/kline/{_CODE}/with_ma")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_kline_with_ma_custom_periods(self, client):
        """GET /api/kline/{code}/with_ma 自定义均线周期"""
        resp = client.get(f"/api/kline/{_CODE}/with_ma?periods=5,10,20")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_kline_invalid_stock(self, client):
        """GET /api/kline/{code} 无效股票代码应优雅降级"""
        resp = client.get("/api/kline/INVALID.CODE")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body


class TestBacktest:
    """回测端点（GET + POST）"""

    @pytest.mark.integration
    @pytest.mark.slow
    def test_backtest_get(self, client):
        """GET /api/backtest/{code} 基础回测"""
        resp = client.get(f"/api/backtest/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    @pytest.mark.slow
    def test_backtest_get_with_strategy(self, client):
        """GET /api/backtest/{code}?strategy=macd"""
        resp = client.get(f"/api/backtest/{_CODE}?strategy=macd")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    @pytest.mark.slow
    def test_backtest_post(self, client):
        """POST /api/backtest/{code} JSON body 回测"""
        payload = {"strategy": "ma_cross", "type": "day"}
        resp = client.post(f"/api/backtest/{_CODE}", json=payload)
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_backtest_post_empty_body(self, client):
        """POST /api/backtest/{code} 空 body 应使用默认参数"""
        resp = client.post(f"/api/backtest/{_CODE}", json={})
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)


class TestAnomalyAndCapitalFlow:
    """异常检测 + 资金流"""

    @pytest.mark.integration
    def test_anomaly_detection(self, client):
        """GET /api/anomaly/{code} 异常检测"""
        resp = client.get(f"/api/anomaly/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_anomaly_with_params(self, client):
        """GET /api/anomaly/{code} 带参数"""
        resp = client.get(f"/api/anomaly/{_CODE}?type=day&vol_mult=3.0")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_anomaly_detail(self, client):
        """GET /api/anomaly_detail/{code} 异常详情"""
        resp = client.get(f"/api/anomaly_detail/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_capital_flow(self, client):
        """GET /api/capital_flow/{code} 资金流"""
        resp = client.get(f"/api/capital_flow/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_capital_flow_with_period(self, client):
        """GET /api/capital_flow/{code}?period=5"""
        resp = client.get(f"/api/capital_flow/{_CODE}?period=5")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)


class TestIndustry:
    """行业分析（3 端点）"""

    @pytest.mark.integration
    def test_industry_basic(self, client):
        """GET /api/industry/{code} 行业板块信息"""
        resp = client.get(f"/api/industry/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_industry_analysis(self, client):
        """GET /api/industry/{code}/analysis 龙头/跟随分析"""
        resp = client.get(f"/api/industry/{_CODE}/analysis")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_industry_volume(self, client):
        """GET /api/industry/{code}/volume 板块放量对比"""
        resp = client.get(f"/api/industry/{_CODE}/volume")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestMultiPeriodAndOptimize:
    """多周期 + 策略优化"""

    @pytest.mark.integration
    @pytest.mark.slow
    def test_multi_period(self, client):
        """GET /api/multi_period/{code} 多周期联合分析"""
        resp = client.get(f"/api/multi_period/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    @pytest.mark.slow
    def test_optimize_get(self, client):
        """GET /api/optimize/{code} 策略参数优化"""
        resp = client.get(f"/api/optimize/{_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    @pytest.mark.slow
    def test_optimize_post(self, client):
        """POST /api/optimize/{code} JSON body 优化"""
        resp = client.post(f"/api/optimize/{_CODE}", json={})
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)


class TestMarketSnapshot:
    """市场快照（GET + POST）"""

    @pytest.mark.integration
    def test_snapshot_get(self, client):
        """GET /api/market_snapshot?codes=..."""
        resp = client.get(f"/api/market_snapshot?codes={_CODE}")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_snapshot_post(self, client):
        """POST /api/market_snapshot JSON body"""
        resp = client.post("/api/market_snapshot", json={"codes": [_CODE]})
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    @pytest.mark.integration
    def test_snapshot_post_empty(self, client):
        """POST /api/market_snapshot 空 codes"""
        resp = client.post("/api/market_snapshot", json={"codes": []})
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)
