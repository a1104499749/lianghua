---
alwaysApply: false
globs: tests/**/*.py
description: 编写或运行测试代码时生效
---

# 测试开发规范

> **适用范围**：`tests/**/*.py`  
> **测试框架**：pytest + httpx（FastAPI）/ Flask test client

## 1. 测试文件组织

```
tests/
├── conftest.py           # 全局 fixtures
├── test_api/             # API 接口测试
│   ├── test_alerts.py
│   ├── test_data_ops.py
│   ├── test_events.py
│   └── ...
├── test_core/            # 核心引擎单元测试
│   ├── test_backtest_engine.py
│   ├── test_data_cache.py
│   └── ...
└── test_integration/     # 集成测试
    └── test_e2e.py
```

## 2. API 测试模板

### Flask 版本（当前）

```python
import pytest
from backend.web.app import app

@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


class TestAlertAPI:
    """预警 API 测试"""
    
    def test_get_rules_empty(self, client):
        resp = client.get('/api/alert/rules')
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['code'] == 0
        assert 'rules' in data['data']
    
    def test_create_rule_missing_code(self, client):
        resp = client.post('/api/alert/rule', json={})
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['code'] != 0  # 应返回错误码
```

### FastAPI 版本（迁移后）

```python
import pytest
from httpx import AsyncClient, ASGITransport
from backend_fastapi.main import app


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


class TestAlertAPI:
    """预警 API 测试"""
    
    async def test_get_rules(self, client: AsyncClient):
        resp = await client.get('/api/alert/rules')
        assert resp.status_code == 200
        data = resp.json()
        assert data['code'] == 0
    
    async def test_create_rule_validation_error(self, client: AsyncClient):
        resp = await client.post('/api/alert/rule', json={})
        assert resp.status_code == 422  # FastAPI 自动校验失败返回 422
```

## 3. 核心引擎测试模板

```python
import pytest
import pandas as pd
from core.backtest_engine import BacktestEngine


class TestBacktestEngine:
    """回测引擎测试"""
    
    @pytest.fixture
    def sample_kline(self):
        """构造示例 K 线数据"""
        dates = pd.date_range('2024-01-01', periods=100)
        return pd.DataFrame({
            'time_key': dates.strftime('%Y-%m-%d'),
            'open': [10 + i * 0.1 for i in range(100)],
            'high': [10.5 + i * 0.1 for i in range(100)],
            'low': [9.5 + i * 0.1 for i in range(100)],
            'close': [10.2 + i * 0.1 for i in range(100)],
            'volume': [1000000] * 100,
        })
    
    def test_basic_backtest(self, sample_kline):
        engine = BacktestEngine()
        result = engine.run(sample_kline, {})
        assert 'total_trades' in result
        assert 'total_return' in result
    
    def test_empty_data_returns_no_trades(self):
        engine = BacktestEngine()
        empty_df = pd.DataFrame()
        result = engine.run(empty_df, {})
        assert result['total_trades'] == 0
```

## 4. 测试命名规范

| 规范 | 示例 |
|------|------|
| 测试类 | `Test{模块名}API` / `Test{类名}` |
| 测试方法 | `test_{场景}_{预期结果}` | 
| Fixture | `{描述性名称}`（snake_case） |

**正确示例**：
- `test_get_rules_returns_list` ✅
- `test_create_rule_missing_code_returns_error` ✅
- `test_empty_dataframe_produces_zero_trades` ✅

**错误示例**：
- `test1` ❌（无意义）
- `testAlertRules` ❌（应使用 snake_case）
- `test_it_works` ❌（太模糊）

## 5. 测试原则

- 每个测试只验证一个行为点
- 使用 fixture 共享数据，避免重复构建
- 不依赖外部服务（富途 API、数据库）→ 使用 mock
- 集成测试使用真实 SQLite 内存数据库
- API 测试必须验证响应格式 `{code, data, message}`
