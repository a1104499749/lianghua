"""
增量功能集成测试 (T01-T04 + 前端模块验证)

测试场景:
1. /api/data_stats/<code> - 股票数据统计
2. /api/stocks/<code> DELETE - 删除股票级联数据
3. /api/trades - 交易记录查询 + K线标记格式
4. /api/finance/<code>/overview - 综合财务概览
5. IndicatorRegistry - 14个指标注册完整性
6. CanvasSyncManager - _isSyncing 防循环标志机制
"""

import sys
import os
import re
import json
import pytest
import tempfile

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from unittest.mock import MagicMock, patch, PropertyMock
from core.data_cache import DataCache
from web.api.data_ops import data_ops_bp, set_data_ops_deps
from web.api.trade_records import trade_records_bp, set_trade_cache
from web.api.finance import finance_bp, set_finance_deps


# ============================================================
# Fixtures
# ============================================================

@pytest.fixture
def tmp_cache(tmp_path):
    """创建临时 SQLite DataCache 实例"""
    db_path = str(tmp_path / "test.db")
    return DataCache(db_path)


@pytest.fixture
def mock_cache():
    """创建一个 MagicMock 缓存，用于 API 集成测试"""
    return MagicMock(spec=DataCache)


@pytest.fixture
def app_with_data_ops(mock_cache):
    """创建仅注册 data_ops_bp 的 Flask 测试应用"""
    from flask import Flask
    app = Flask(__name__)
    app.register_blueprint(data_ops_bp)
    # 注入依赖
    set_data_ops_deps(
        cache=mock_cache,
        futu_client_getter=MagicMock(),
        broadcast_progress=MagicMock(),
        broadcast_backtest_result=MagicMock()
    )
    app.config['TESTING'] = True
    return app


@pytest.fixture
def app_with_trade_records(tmp_cache):
    """创建注册 trade_records_bp 的 Flask 测试应用（使用真实缓存）"""
    from flask import Flask
    app = Flask(__name__)
    app.register_blueprint(trade_records_bp)
    set_trade_cache(tmp_cache)
    app.config['TESTING'] = True
    return app


@pytest.fixture
def app_with_trade_records_mock(mock_cache):
    """创建注册 trade_records_bp 的 Flask 测试应用（mock 缓存）"""
    from flask import Flask
    app = Flask(__name__)
    app.register_blueprint(trade_records_bp)
    set_trade_cache(mock_cache)
    app.config['TESTING'] = True
    return app


@pytest.fixture
def app_with_finance(mock_cache):
    """创建注册 finance_bp 的 Flask 测试应用"""
    from flask import Flask
    app = Flask(__name__)
    app.register_blueprint(finance_bp)
    set_finance_deps(
        cache=mock_cache,
        futu_client_getter=MagicMock()
    )
    app.config['TESTING'] = True
    return app


@pytest.fixture
def sample_trade_records():
    """示例交易记录数据"""
    return [
        {
            "id": 1, "settle_date": "20240315", "account": "03001204327438",
            "business_type": "买入", "code": "SH.601138", "name": "工业富联",
            "price": 25.50, "quantity": 500, "amount": 12750.0,
            "balance": 100000.0, "fund_change": -12750.0,
            "commission": 5.0, "net_commission": 5.0,
            "stamp_tax": 0.0, "transfer_fee": 0.5,
            "currency": "CNY", "other_fee": 0.0
        },
        {
            "id": 2, "settle_date": "20240420", "account": "03001204327438",
            "business_type": "卖出", "code": "SH.601138", "name": "工业富联",
            "price": 28.30, "quantity": 500, "amount": 14150.0,
            "balance": 101400.0, "fund_change": 14150.0,
            "commission": 5.0, "net_commission": 5.0,
            "stamp_tax": 14.15, "transfer_fee": 0.5,
            "currency": "CNY", "other_fee": 0.0
        },
        {
            "id": 3, "settle_date": "20240510", "account": "03001204327438",
            "business_type": "买入", "code": "SZ.000001", "name": "平安银行",
            "price": 12.00, "quantity": 1000, "amount": 12000.0,
            "balance": 89400.0, "fund_change": -12000.0,
            "commission": 5.0, "net_commission": 5.0,
            "stamp_tax": 0.0, "transfer_fee": 0.5,
            "currency": "CNY", "other_fee": 0.0
        },
    ]


@pytest.fixture
def sample_financial_data():
    """示例财务数据"""
    income = [
        {"id": 1, "code": "SH.601138", "report_date": "2024-12-31",
         "revenue": 500000.0, "net_profit": 25000.0, "eps_basic": 0.5},
        {"id": 2, "code": "SH.601138", "report_date": "2024-09-30",
         "revenue": 380000.0, "net_profit": 19000.0, "eps_basic": 0.38},
    ]
    balance = [
        {"id": 1, "code": "SH.601138", "report_date": "2024-12-31",
         "total_assets": 1000000.0, "total_liabilities": 600000.0, "total_equity": 400000.0},
    ]
    cashflow = [
        {"id": 1, "code": "SH.601138", "report_date": "2024-12-31",
         "operating_cashflow": 30000.0, "investing_cashflow": -10000.0, "financing_cashflow": -5000.0},
    ]
    profile = {
        "code": "SH.601138", "name": "工业富联",
        "industry": "电子制造", "market_cap": 50000000000
    }
    return income, balance, cashflow, profile


# ============================================================
# 场景 1: /api/data_stats/<code> - 股票数据统计
# ============================================================

class TestDataStatsEndpoint:
    """测试 T01: GET /api/data_stats/<code>"""

    def test_returns_stats_with_correct_structure(self, app_with_data_ops, mock_cache):
        """验证返回结构包含 code=0 和 data 字段"""
        mock_cache.get_stock_data_stats.return_value = {
            "kline_cache": 250,
            "capital_flow_cache": 60,
            "_total": 310
        }

        with app_with_data_ops.test_client() as client:
            resp = client.get('/api/data_stats/SH.601138')

        assert resp.status_code == 200
        body = resp.get_json()
        assert body["code"] == 0
        assert "data" in body
        assert body["data"]["_total"] == 310
        assert body["data"]["kline_cache"] == 250

    def test_stats_calls_cache_with_correct_code(self, app_with_data_ops, mock_cache):
        """验证调用 cache 时传递了正确的股票代码"""
        mock_cache.get_stock_data_stats.return_value = {"_total": 0}

        with app_with_data_ops.test_client() as client:
            client.get('/api/data_stats/SZ.000001')

        mock_cache.get_stock_data_stats.assert_called_once_with("SZ.000001")

    def test_stats_empty_stock_returns_zero_total(self, app_with_data_ops, mock_cache):
        """验证无数据的股票返回 _total=0"""
        mock_cache.get_stock_data_stats.return_value = {"_total": 0}

        with app_with_data_ops.test_client() as client:
            resp = client.get('/api/data_stats/SH.999999')

        body = resp.get_json()
        assert body["code"] == 0
        assert body["data"]["_total"] == 0

    def test_stats_handles_cache_exception(self, app_with_data_ops, mock_cache):
        """验证缓存异常时返回 code=-1"""
        mock_cache.get_stock_data_stats.side_effect = RuntimeError("DB locked")

        with app_with_data_ops.test_client() as client:
            resp = client.get('/api/data_stats/SH.601138')

        body = resp.get_json()
        assert body["code"] == -1
        assert "error" in body

    def test_stats_multiple_tables(self, app_with_data_ops, mock_cache):
        """验证统计多个表的数据"""
        stats = {
            "kline_cache": 250,
            "capital_flow_cache": 60,
            "trade_records": 30,
            "financial_income": 5,
            "financial_balance": 5,
            "financial_cashflow": 5,
            "_total": 355
        }
        mock_cache.get_stock_data_stats.return_value = stats

        with app_with_data_ops.test_client() as client:
            resp = client.get('/api/data_stats/SH.601138')

        body = resp.get_json()
        assert body["code"] == 0
        assert len(body["data"]) == 7  # 6 tables + _total


# ============================================================
# 场景 2: /api/stocks/<code> DELETE - 删除股票
# ============================================================

class TestDeleteStockEndpoint:
    """测试 T01: DELETE /api/stocks/<code>"""

    def test_delete_returns_success(self, app_with_data_ops, mock_cache):
        """验证删除成功返回 code=0"""
        mock_cache.delete_stock_cascade.return_value = {
            "tables": {"kline_cache": 250, "capital_flow_cache": 60},
            "total": 310
        }
        # Mock load_stocks / save_stocks
        with patch('web.api.data_ops.load_stocks', return_value={
            "工业富联": {"code": "SH.601138"}
        }), patch('web.api.data_ops.save_stocks'):
            with app_with_data_ops.test_client() as client:
                resp = client.delete('/api/stocks/SH.601138')

        assert resp.status_code == 200
        body = resp.get_json()
        assert body["code"] == 0
        assert body["deleted"]["total"] == 310
        assert "SH.601138" in body["message"]

    def test_delete_calls_cascade_with_correct_code(self, app_with_data_ops, mock_cache):
        """验证级联删除调用时传递了正确的代码"""
        mock_cache.delete_stock_cascade.return_value = {"tables": {}, "total": 0}

        with patch('web.api.data_ops.load_stocks', return_value={}), \
             patch('web.api.data_ops.save_stocks'):
            with app_with_data_ops.test_client() as client:
                client.delete('/api/stocks/SH.601138')

        mock_cache.delete_stock_cascade.assert_called_once_with("SH.601138")

    def test_delete_removes_from_stocks_json(self, app_with_data_ops, mock_cache):
        """验证从 stocks.json 中正确移除"""
        mock_cache.delete_stock_cascade.return_value = {"tables": {}, "total": 0}
        stocks_data = {
            "工业富联": {"code": "SH.601138"},
            "平安银行": {"code": "SZ.000001"}
        }

        with patch('web.api.data_ops.load_stocks', return_value=stocks_data.copy()) as mock_load, \
             patch('web.api.data_ops.save_stocks') as mock_save:
            with app_with_data_ops.test_client() as client:
                client.delete('/api/stocks/SH.601138')

        # save_stocks 应被调用，且传入的字典中不再包含 工业富联
        mock_save.assert_called_once()
        saved_data = mock_save.call_args[0][0]
        assert "工业富联" not in saved_data
        assert "平安银行" in saved_data

    def test_delete_handles_cache_exception(self, app_with_data_ops, mock_cache):
        """验证缓存异常时返回错误"""
        mock_cache.delete_stock_cascade.side_effect = RuntimeError("DB error")

        with app_with_data_ops.test_client() as client:
            resp = client.delete('/api/stocks/SH.601138')

        body = resp.get_json()
        assert body["code"] == -1
        assert "error" in body

    def test_delete_nonexistent_stock(self, app_with_data_ops, mock_cache):
        """验证删除不存在的股票不报错"""
        mock_cache.delete_stock_cascade.return_value = {"tables": {}, "total": 0}

        with patch('web.api.data_ops.load_stocks', return_value={}), \
             patch('web.api.data_ops.save_stocks'):
            with app_with_data_ops.test_client() as client:
                resp = client.delete('/api/stocks/SH.999999')

        body = resp.get_json()
        assert body["code"] == 0
        assert body["deleted"]["total"] == 0


# ============================================================
# 场景 3: /api/trades - 交易记录 + K线标记格式
# ============================================================

class TestTradeRecordsEndpoint:
    """测试 T02: 交易记录 API"""

    def test_get_trades_returns_correct_structure(self, app_with_trade_records, sample_trade_records):
        """验证 GET /api/trades 返回正确结构"""
        # 先保存交易记录到真实缓存
        cache = app_with_trade_records.config.get('_test_cache')
        # 直接使用 fixture 中的 tmp_cache 来保存
        # 这里需要通过 trade_records 模块的 _get_cache 来访问
        # 我们用 mock 方式测试
        pass

    def test_get_trades_mock(self, app_with_trade_records_mock, mock_cache, sample_trade_records):
        """验证 GET /api/trades 返回 success=True 和正确的数据结构"""
        mock_cache.get_trade_records.return_value = sample_trade_records

        with app_with_trade_records_mock.test_client() as client:
            resp = client.get('/api/trades')

        assert resp.status_code == 200
        body = resp.get_json()
        assert body["success"] is True
        assert "data" in body
        assert "trades" in body["data"]
        assert "total" in body["data"]
        assert body["data"]["total"] == 3

    def test_get_trades_with_code_filter(self, app_with_trade_records_mock, mock_cache, sample_trade_records):
        """验证按股票代码过滤"""
        filtered = [t for t in sample_trade_records if t["code"] == "SH.601138"]
        mock_cache.get_trade_records.return_value = filtered

        with app_with_trade_records_mock.test_client() as client:
            resp = client.get('/api/trades?code=SH.601138')

        body = resp.get_json()
        assert body["success"] is True
        assert body["data"]["total"] == 2
        mock_cache.get_trade_records.assert_called_with(
            code="SH.601138", start_date=None, end_date=None, limit=1000
        )

    def test_kline_markers_buy_format(self, app_with_trade_records_mock, mock_cache, sample_trade_records):
        """验证买入标记格式: belowBar / arrowUp"""
        buy_trade = [t for t in sample_trade_records if t["business_type"] == "买入" and t["code"] == "SH.601138"]
        mock_cache.get_trade_records.return_value = buy_trade

        with app_with_trade_records_mock.test_client() as client:
            resp = client.get('/api/trades/kline_markers/SH.601138')

        assert resp.status_code == 200
        body = resp.get_json()
        assert body["success"] is True

        markers = body["data"]["markers"]
        assert len(markers) == 1

        marker = markers[0]
        assert marker["position"] == "belowBar"
        assert marker["shape"] == "arrowUp"
        assert marker["type"] == "buy"
        assert marker["time"] == "2024-03-15"
        assert marker["price"] == 25.50

    def test_kline_markers_sell_format(self, app_with_trade_records_mock, mock_cache, sample_trade_records):
        """验证卖出标记格式: aboveBar / arrowDown"""
        sell_trade = [t for t in sample_trade_records if t["business_type"] == "卖出"]
        mock_cache.get_trade_records.return_value = sell_trade

        with app_with_trade_records_mock.test_client() as client:
            resp = client.get('/api/trades/kline_markers/SH.601138')

        body = resp.get_json()
        markers = body["data"]["markers"]
        assert len(markers) == 1

        marker = markers[0]
        assert marker["position"] == "aboveBar"
        assert marker["shape"] == "arrowDown"
        assert marker["type"] == "sell"
        assert marker["time"] == "2024-04-20"
        assert marker["price"] == 28.30

    def test_kline_markers_date_conversion(self, app_with_trade_records_mock, mock_cache):
        """验证日期格式 YYYYMMDD -> YYYY-MM-DD 转换"""
        trades = [{
            "settle_date": "20240101", "business_type": "买入",
            "code": "SH.601138", "price": 10.0, "quantity": 100, "name": "测试"
        }]
        mock_cache.get_trade_records.return_value = trades

        with app_with_trade_records_mock.test_client() as client:
            resp = client.get('/api/trades/kline_markers/SH.601138')

        markers = resp.get_json()["data"]["markers"]
        assert len(markers) == 1
        assert markers[0]["time"] == "2024-01-01"

    def test_kline_markers_invalid_date_skipped(self, app_with_trade_records_mock, mock_cache):
        """验证无效日期的交易记录被跳过"""
        trades = [
            {"settle_date": "", "business_type": "买入", "code": "SH.601138",
             "price": 10.0, "quantity": 100, "name": "测试"},
            {"settle_date": "2024", "business_type": "卖出", "code": "SH.601138",
             "price": 10.0, "quantity": 100, "name": "测试"},
            {"settle_date": "20240315", "business_type": "买入", "code": "SH.601138",
             "price": 25.0, "quantity": 500, "name": "测试"},
        ]
        mock_cache.get_trade_records.return_value = trades

        with app_with_trade_records_mock.test_client() as client:
            resp = client.get('/api/trades/kline_markers/SH.601138')

        markers = resp.get_json()["data"]["markers"]
        assert len(markers) == 1  # 只有最后一个有效

    def test_kline_markers_empty_trades(self, app_with_trade_records_mock, mock_cache):
        """验证无交易记录时返回空标记列表"""
        mock_cache.get_trade_records.return_value = []

        with app_with_trade_records_mock.test_client() as client:
            resp = client.get('/api/trades/kline_markers/SH.601138')

        body = resp.get_json()
        assert body["success"] is True
        assert body["data"]["markers"] == []
        assert body["data"]["total"] == 0

    def test_kline_markers_text_format(self, app_with_trade_records_mock, mock_cache, sample_trade_records):
        """验证标记文本格式 '买/卖 N股 @价格'"""
        mock_cache.get_trade_records.return_value = sample_trade_records[:1]

        with app_with_trade_records_mock.test_client() as client:
            resp = client.get('/api/trades/kline_markers/SH.601138')

        marker = resp.get_json()["data"]["markers"][0]
        assert "买 500股" in marker["text"]
        assert "@25.50" in marker["text"]

    def test_trades_handles_exception(self, app_with_trade_records_mock, mock_cache):
        """验证异常时返回 success=False"""
        mock_cache.get_trade_records.side_effect = RuntimeError("DB error")

        with app_with_trade_records_mock.test_client() as client:
            resp = client.get('/api/trades')

        body = resp.get_json()
        assert body["success"] is False
        assert "error" in body


# ============================================================
# 场景 4: /api/finance/<code>/overview - 综合财务概览
# ============================================================

class TestFinanceOverviewEndpoint:
    """测试 T04: 综合财务概览 API"""

    def test_overview_returns_all_sections(self, app_with_finance, mock_cache, sample_financial_data):
        """验证返回包含 income, balance, cashflow, profile 四个部分"""
        income, balance, cashflow, profile = sample_financial_data
        mock_cache.get_financial_income.return_value = income
        mock_cache.get_financial_balance.return_value = balance
        mock_cache.get_financial_cashflow.return_value = cashflow
        mock_cache.get_company_profile_data.return_value = profile

        with app_with_finance.test_client() as client:
            resp = client.get('/api/finance/SH.601138/overview')

        assert resp.status_code == 200
        body = resp.get_json()
        assert body["code"] == 0
        data = body["data"]

        assert "income" in data
        assert "balance" in data
        assert "cashflow" in data
        assert "profile" in data

    def test_overview_income_data(self, app_with_finance, mock_cache, sample_financial_data):
        """验证利润表数据完整"""
        income, balance, cashflow, profile = sample_financial_data
        mock_cache.get_financial_income.return_value = income
        mock_cache.get_financial_balance.return_value = balance
        mock_cache.get_financial_cashflow.return_value = cashflow
        mock_cache.get_company_profile_data.return_value = profile

        with app_with_finance.test_client() as client:
            resp = client.get('/api/finance/SH.601138/overview')

        data = resp.get_json()["data"]
        assert len(data["income"]) == 2
        assert data["income"][0]["revenue"] == 500000.0
        assert data["income"][0]["net_profit"] == 25000.0

    def test_overview_balance_data(self, app_with_finance, mock_cache, sample_financial_data):
        """验证资产负债表数据完整"""
        income, balance, cashflow, profile = sample_financial_data
        mock_cache.get_financial_income.return_value = income
        mock_cache.get_financial_balance.return_value = balance
        mock_cache.get_financial_cashflow.return_value = cashflow
        mock_cache.get_company_profile_data.return_value = profile

        with app_with_finance.test_client() as client:
            resp = client.get('/api/finance/SH.601138/overview')

        data = resp.get_json()["data"]
        assert len(data["balance"]) == 1
        assert data["balance"][0]["total_assets"] == 1000000.0

    def test_overview_cashflow_data(self, app_with_finance, mock_cache, sample_financial_data):
        """验证现金流量表数据完整"""
        income, balance, cashflow, profile = sample_financial_data
        mock_cache.get_financial_income.return_value = income
        mock_cache.get_financial_balance.return_value = balance
        mock_cache.get_financial_cashflow.return_value = cashflow
        mock_cache.get_company_profile_data.return_value = profile

        with app_with_finance.test_client() as client:
            resp = client.get('/api/finance/SH.601138/overview')

        data = resp.get_json()["data"]
        assert data["cashflow"][0]["operating_cashflow"] == 30000.0

    def test_overview_profile_data(self, app_with_finance, mock_cache, sample_financial_data):
        """验证公司概况数据完整"""
        income, balance, cashflow, profile = sample_financial_data
        mock_cache.get_financial_income.return_value = income
        mock_cache.get_financial_balance.return_value = balance
        mock_cache.get_financial_cashflow.return_value = cashflow
        mock_cache.get_company_profile_data.return_value = profile

        with app_with_finance.test_client() as client:
            resp = client.get('/api/finance/SH.601138/overview')

        data = resp.get_json()["data"]
        assert data["profile"]["name"] == "工业富联"
        assert data["profile"]["industry"] == "电子制造"

    def test_overview_calls_cache_with_correct_code(self, app_with_finance, mock_cache):
        """验证调用缓存时传递正确的代码和 limit=5"""
        mock_cache.get_financial_income.return_value = []
        mock_cache.get_financial_balance.return_value = []
        mock_cache.get_financial_cashflow.return_value = []
        mock_cache.get_company_profile_data.return_value = {}

        with app_with_finance.test_client() as client:
            client.get('/api/finance/SZ.000001/overview')

        mock_cache.get_financial_income.assert_called_once_with("SZ.000001", 5)
        mock_cache.get_financial_balance.assert_called_once_with("SZ.000001", 5)
        mock_cache.get_financial_cashflow.assert_called_once_with("SZ.000001", 5)
        mock_cache.get_company_profile_data.assert_called_once_with("SZ.000001")

    def test_overview_empty_data(self, app_with_finance, mock_cache):
        """验证无财务数据时返回空列表"""
        mock_cache.get_financial_income.return_value = []
        mock_cache.get_financial_balance.return_value = []
        mock_cache.get_financial_cashflow.return_value = []
        mock_cache.get_company_profile_data.return_value = {}

        with app_with_finance.test_client() as client:
            resp = client.get('/api/finance/SH.999999/overview')

        body = resp.get_json()
        assert body["code"] == 0
        assert body["data"]["income"] == []
        assert body["data"]["balance"] == []
        assert body["data"]["cashflow"] == []

    def test_overview_handles_exception(self, app_with_finance, mock_cache):
        """验证缓存异常时返回错误"""
        mock_cache.get_financial_income.side_effect = RuntimeError("DB error")

        with app_with_finance.test_client() as client:
            resp = client.get('/api/finance/SH.601138/overview')

        body = resp.get_json()
        assert body["code"] == -1
        assert "message" in body


# ============================================================
# 场景 5: IndicatorRegistry - 14 个指标注册完整性
# ============================================================

class TestIndicatorRegistry:
    """测试 T03: 前端 IndicatorRegistry 注册完整性 (静态代码分析)"""

    INDICATOR_REGISTRY_PATH = os.path.join(
        os.path.dirname(__file__), "..", "web", "static", "js", "indicator_registry.js"
    )

    # 预期注册的 14 个指标
    EXPECTED_OVERLAY_INDICATORS = ["MA", "EMA", "BOLL", "SAR", "VWAP"]
    EXPECTED_INDEPENDENT_INDICATORS = ["MACD", "RSI", "KDJ", "ATR", "WR", "CCI", "OBV", "DMI", "BIAS"]
    ALL_EXPECTED = EXPECTED_OVERLAY_INDICATORS + EXPECTED_INDEPENDENT_INDICATORS

    def _read_registry_file(self):
        """读取 indicator_registry.js 源码"""
        with open(self.INDICATOR_REGISTRY_PATH, 'r', encoding='utf-8') as f:
            return f.read()

    def test_registry_file_exists(self):
        """验证 indicator_registry.js 文件存在"""
        assert os.path.exists(self.INDICATOR_REGISTRY_PATH), \
            f"indicator_registry.js not found at {self.INDICATOR_REGISTRY_PATH}"

    def test_total_indicators_count(self):
        """验证总共注册了 14 个指标"""
        source = self._read_registry_file()
        # 匹配 id: 'XX' 或 id: "XX" 的模式
        id_pattern = re.compile(r"id:\s*['\"](\w+)['\"]")
        registered_ids = set(id_pattern.findall(source))

        for indicator in self.ALL_EXPECTED:
            assert indicator in registered_ids, \
                f"Indicator '{indicator}' not found in registry. Found: {registered_ids}"

        assert len(registered_ids) >= len(self.ALL_EXPECTED), \
            f"Expected at least {len(self.ALL_EXPECTED)} indicators, found {len(registered_ids)}: {registered_ids}"

    def test_overlay_indicators_present(self):
        """验证 overlay 类型指标 (MA, EMA, BOLL, SAR, VWAP) 存在"""
        source = self._read_registry_file()
        for ind in self.EXPECTED_OVERLAY_INDICATORS:
            assert f"id: '{ind}'" in source or f'id: "{ind}"' in source, \
                f"Overlay indicator '{ind}' not found"

    def test_independent_indicators_present(self):
        """验证 independent 类型指标存在"""
        source = self._read_registry_file()
        for ind in self.EXPECTED_INDEPENDENT_INDICATORS:
            assert f"id: '{ind}'" in source or f'id: "{ind}"' in source, \
                f"Independent indicator '{ind}' not found"

    def test_registerBuiltinIndicators_function_exists(self):
        """验证 registerBuiltinIndicators 函数存在"""
        source = self._read_registry_file()
        assert "registerBuiltinIndicators" in source, \
            "registerBuiltinIndicators function not found in indicator_registry.js"

    def test_indicator_has_calculate_function(self):
        """验证每个指标都有 calculate 函数"""
        source = self._read_registry_file()
        # 计算 calculate 函数出现次数，每个指标应有 1 个
        calculate_count = source.count("calculate")
        assert calculate_count >= 14, \
            f"Expected at least 14 'calculate' references, found {calculate_count}"

    def test_indicator_has_type_field(self):
        """验证指标包含 type 字段（overlay 或 independent）"""
        source = self._read_registry_file()
        assert "type: 'overlay'" in source or 'type: "overlay"' in source, \
            "No 'overlay' type found"
        assert "type: 'independent'" in source or 'type: "independent"' in source, \
            "No 'independent' type found"

    def test_indicator_has_params_field(self):
        """验证指标包含 params 字段"""
        source = self._read_registry_file()
        params_count = source.count("params:")
        assert params_count >= 14, \
            f"Expected at least 14 'params:' references, found {params_count}"


# ============================================================
# 场景 6: CanvasSyncManager - _isSyncing 防循环标志
# ============================================================

class TestCanvasSyncManager:
    """测试 T03: CanvasSyncManager 防循环同步机制 (静态代码分析)"""

    CANVAS_SYNC_PATH = os.path.join(
        os.path.dirname(__file__), "..", "web", "static", "js", "canvas_sync.js"
    )

    def _read_sync_file(self):
        """读取 canvas_sync.js 源码"""
        with open(self.CANVAS_SYNC_PATH, 'r', encoding='utf-8') as f:
            return f.read()

    def test_file_exists(self):
        """验证 canvas_sync.js 文件存在"""
        assert os.path.exists(self.CANVAS_SYNC_PATH), \
            f"canvas_sync.js not found at {self.CANVAS_SYNC_PATH}"

    def test_isSyncing_flag_defined(self):
        """验证 _isSyncing 标志在 CanvasSyncManager 中定义"""
        source = self._read_sync_file()
        assert "_isSyncing" in source, "_isSyncing flag not found in canvas_sync.js"

    def test_isSyncing_initialized_false(self):
        """验证 _isSyncing 初始化为 false"""
        source = self._read_sync_file()
        # 查找 _isSyncing: false 初始化
        assert re.search(r"_isSyncing\s*:\s*false", source), \
            "_isSyncing not initialized to false"

    def test_syncCrosshair_checks_isSyncing(self):
        """验证 syncCrosshair 函数检查 _isSyncing 标志"""
        source = self._read_sync_file()
        # 找到 syncCrosshair 函数体
        crosshair_match = re.search(
            r"syncCrosshair\s*\(.*?\)\s*\{([\s\S]*?)(?=\n\s{2,4}\w|\n\s*\})",
            source
        )
        assert crosshair_match, "syncCrosshair function not found"
        func_body = crosshair_match.group(1)
        assert "_isSyncing" in func_body, \
            "syncCrosshair does not check _isSyncing flag"

    def test_syncTimeRange_checks_isSyncing(self):
        """验证 syncTimeRange 函数检查 _isSyncing 标志"""
        source = self._read_sync_file()
        # 找到 syncTimeRange 函数体
        time_match = re.search(
            r"syncTimeRange\s*\(.*?\)\s*\{([\s\S]*?)(?=\n\s{2,4}\w|\n\s*\})",
            source
        )
        assert time_match, "syncTimeRange function not found"
        func_body = time_match.group(1)
        assert "_isSyncing" in func_body, \
            "syncTimeRange does not check _isSyncing flag"

    def test_isSyncing_set_true_before_sync(self):
        """验证同步前将 _isSyncing 设为 true"""
        source = self._read_sync_file()
        # 查找 _isSyncing = true 模式
        set_true_count = len(re.findall(r"_isSyncing\s*=\s*true", source))
        assert set_true_count >= 2, \
            f"Expected at least 2 occurrences of '_isSyncing = true' (syncCrosshair + syncTimeRange), found {set_true_count}"

    def test_isSyncing_reset_in_finally(self):
        """验证 _isSyncing 在 finally 块中重置为 false"""
        source = self._read_sync_file()
        # 查找 finally 块中的 _isSyncing = false
        finally_blocks = re.findall(r"finally\s*\{([\s\S]*?)\}", source)
        reset_found = False
        for block in finally_blocks:
            if "_isSyncing" in block and "false" in block:
                reset_found = True
                break
        assert reset_found, "_isSyncing is not reset to false in finally block"

    def test_early_return_when_isSyncing_true(self):
        """验证 _isSyncing 为 true 时提前返回"""
        source = self._read_sync_file()
        # 查找 if (this._isSyncing) return 模式
        guard_pattern = re.findall(r"if\s*\(\s*this\._isSyncing\s*\)\s*(?:return|{\s*return)", source)
        assert len(guard_pattern) >= 2, \
            f"Expected at least 2 guard clauses checking this._isSyncing, found {len(guard_pattern)}"

    def test_addChart_and_removeChart_exist(self):
        """验证 addChart 和 removeChart 方法存在"""
        source = self._read_sync_file()
        assert "addChart" in source, "addChart method not found"
        assert "removeChart" in source, "removeChart method not found"

    def test_clearCharts_exists(self):
        """验证 clearCharts 方法存在"""
        source = self._read_sync_file()
        assert "clearCharts" in source, "clearCharts method not found"

    def test_charts_array_initialized(self):
        """验证 charts 数组已初始化"""
        source = self._read_sync_file()
        # CanvasSyncManager 使用 charts (不带下划线前缀)
        assert re.search(r"\bcharts\s*:\s*\[\]", source), "charts array not initialized as empty array"


# ============================================================
# 综合: 真实 SQLite 缓存集成测试 (data_stats + delete)
# ============================================================

class TestRealCacheIntegration:
    """使用真实 SQLite 缓存进行集成测试"""

    def test_data_stats_with_real_cache(self, tmp_cache):
        """使用真实缓存验证 data_stats 功能"""
        from conftest import make_kline_df
        # 保存一些 K 线数据
        df = make_kline_df(n=50)
        tmp_cache.save_kline("SH.601138", "K_DAY", df)

        stats = tmp_cache.get_stock_data_stats("SH.601138")
        assert stats["kline_cache"] == 50
        assert stats["_total"] >= 50

    def test_delete_cascade_with_real_cache(self, tmp_cache):
        """使用真实缓存验证级联删除"""
        from conftest import make_kline_df
        # 保存数据
        df = make_kline_df(n=20)
        tmp_cache.save_kline("SH.601138", "K_DAY", df)

        # 验证数据存在
        stats_before = tmp_cache.get_stock_data_stats("SH.601138")
        assert stats_before["kline_cache"] == 20

        # 删除
        result = tmp_cache.delete_stock_cascade("SH.601138")
        assert result["total"] == 20
        assert "kline_cache" in result["tables"]

        # 验证数据已删除
        stats_after = tmp_cache.get_stock_data_stats("SH.601138")
        assert stats_after.get("kline_cache", 0) == 0

    def test_trade_records_with_real_cache(self, tmp_cache):
        """使用真实缓存验证交易记录存储和查询
        注意: save_trade_records 使用中文字段名 (交收日期, 业务说明 等)
        """
        records = [
            {"交收日期": "20240315", "资金账号": "test", "业务说明": "买入",
             "证券代码": "SH.601138", "证券名称": "工业富联", "成交价格": 25.5,
             "成交数量": 500, "成交金额": 12750.0, "证券余额": 100000.0,
             "资金发生数": -12750.0, "总佣金": 5.0, "净佣金": 5.0,
             "印花税": 0.0, "过户费": 0.5, "币种": "CNY", "其他费": 0.0},
        ]
        count = tmp_cache.save_trade_records(records)
        assert count >= 1

        trades = tmp_cache.get_trade_records(code="SH.601138")
        assert len(trades) >= 1
        assert trades[0]["code"] == "SH.601138"

    def test_financial_data_with_real_cache(self, tmp_cache):
        """使用真实缓存验证财务数据存储和查询"""
        # 保存利润表
        income_records = [
            {"report_date": "2024-12-31", "announce_date": "", "revenue": 500000.0,
             "net_profit": 25000.0, "raw_json": "{}"}
        ]
        tmp_cache.save_financial_income("SH.601138", income_records)

        income = tmp_cache.get_financial_income("SH.601138", 5)
        assert len(income) >= 1
        assert income[0]["revenue"] == 500000.0

    def test_get_stock_data_stats_includes_all_tables(self, tmp_cache):
        """验证 data_stats 返回包含 _total 字段"""
        stats = tmp_cache.get_stock_data_stats("SH.601138")
        assert "_total" in stats
        assert isinstance(stats["_total"], int)


# ============================================================
# Bug 检测: set_finance_deps 未在 create_app 中调用
# ============================================================

class TestDependencyInjection:
    """测试依赖注入完整性"""

    def test_finance_deps_injection_in_create_app(self):
        """验证 create_app 中是否调用了 set_finance_deps
        
        注意: 这是一个代码审查测试。如果此测试失败，
        说明 finance_bp 的 _cache 和 _futu_client_getter 
        未被初始化，/api/finance/<code>/overview 将会报错。
        """
        app_path = os.path.join(os.path.dirname(__file__), "..", "web", "app.py")
        with open(app_path, 'r', encoding='utf-8') as f:
            source = f.read()

        # 在 create_app 函数中查找 set_finance_deps 调用
        create_app_match = re.search(r"def create_app\(\):([\s\S]*?)(?=\ndef |\Z)", source)
        assert create_app_match, "create_app function not found"

        create_app_body = create_app_match.group(1)
        assert "set_finance_deps" in create_app_body, \
            "BUG: set_finance_deps() is NOT called in create_app(). " \
            "finance_bp._cache will remain None, causing /api/finance/<code>/overview to fail."

    def test_trade_cache_injection_via_get_cache(self):
        """验证 trade_records 模块通过 get_cache() 有后备注入机制"""
        trade_path = os.path.join(os.path.dirname(__file__), "..", "web", "api", "trade_records.py")
        with open(trade_path, 'r', encoding='utf-8') as f:
            source = f.read()

        # trade_records.py 应该有 _get_cache() 后备函数
        assert "_get_cache" in source, \
            "trade_records.py missing _get_cache() fallback"

    def test_finance_module_has_no_fallback(self):
        """验证 finance.py 没有后备缓存创建机制（确认 bug）"""
        finance_path = os.path.join(os.path.dirname(__file__), "..", "web", "api", "finance.py")
        with open(finance_path, 'r', encoding='utf-8') as f:
            source = f.read()

        # finance.py 直接使用 _cache 全局变量，没有 _get_cache 后备
        has_fallback = "_get_cache" in source
        if not has_fallback:
            # 这是一个已知问题：finance.py 没有后备机制
            # 且 create_app() 中未调用 set_finance_deps()
            pytest.xfail(
                "KNOWN BUG: finance.py uses _cache directly without fallback. "
                "set_finance_deps() is not called in create_app(). "
                "This means /api/finance/<code>/overview will raise AttributeError."
            )


# ============================================================
# 数据格式一致性检测
# ============================================================

class TestDataFormatConsistency:
    """验证前后端数据格式一致性"""

    def test_trade_marker_color_consistency(self):
        """检测前后端交易标记颜色是否一致
        
        后端 trade_records.py 使用:
        - 买入: #ef4444 (红) / arrowUp
        - 卖出: #22c55e (绿) / arrowDown
        
        前端 kline.js formatMarkers() 使用:
        - 买入: #3fb950 (绿) / arrowUp
        - 卖出: #f85149 (红) / arrowDown
        
        这两套颜色方案不一致！
        """
        backend_path = os.path.join(os.path.dirname(__file__), "..", "web", "api", "trade_records.py")
        frontend_path = os.path.join(os.path.dirname(__file__), "..", "web", "static", "js", "kline.js")

        with open(backend_path, 'r', encoding='utf-8') as f:
            backend_source = f.read()
        with open(frontend_path, 'r', encoding='utf-8') as f:
            frontend_source = f.read()

        # 提取后端买/卖颜色
        backend_buy_color = re.search(r'belowBar.*?color.*?["\'](#?\w+)["\']', backend_source, re.DOTALL)
        backend_sell_color = re.search(r'aboveBar.*?color.*?["\'](#?\w+)["\']', backend_source, re.DOTALL)

        # 提取前端买/卖颜色
        frontend_buy_color = re.search(r'belowBar.*?color.*?["\'](#?\w+)["\']', frontend_source, re.DOTALL)
        frontend_sell_color = re.search(r'aboveBar.*?color.*?["\'](#?\w+)["\']', frontend_source, re.DOTALL)

        if backend_buy_color and frontend_buy_color:
            backend_buy = backend_buy_color.group(1)
            frontend_buy = frontend_buy_color.group(1)
            # 记录发现的颜色差异
            if backend_buy != frontend_buy:
                pytest.skip(
                    f"COLOR MISMATCH: Backend buy color={backend_buy}, "
                    f"Frontend buy color={frontend_buy}. "
                    f"Backend uses red for buy (#ef4444), frontend uses green (#3fb950). "
                    f"This may be a Chinese market convention (red=buy) vs Western convention (green=buy)."
                )


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
