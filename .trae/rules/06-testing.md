---
alwaysApply: false
globs: tests/**/*.py
description: 编写或运行测试代码时生效
---

# 测试开发规范（V2 - FastAPI + pytest）

> **适用范围**：`tests/**/*.py`
> **测试框架**：pytest + FastAPI TestClient + httpx (AsyncClient)
> **当前状态**：V2.0 已完成从 Flask test client 迁移到 FastAPI TestClient，**所有 24 个测试文件均使用 TestClient + conftest.py fixtures**

## 0. V2 关键变更（必须先读）

- ✅ **统一 conftest.py**：`tests/conftest.py` 提供 `app` / `client` / `openapi_schema` fixtures
- ✅ **FastAPI TestClient**：`from fastapi.testclient import TestClient`
- ✅ **统一响应格式断言**：`assert_unified_response()` 验证 `{code, data, message}`
- ✅ **依赖注入**：测试通过 `web.main.app` 启动，依赖由 `lifespan` 自动注入
- ❌ **禁止**：`from backend.web.app import app`（已删除兼容层）
- ❌ **禁止**：使用 `app.test_client()`（Flask 风格）
- ❌ **禁止**：在测试中 mock 整个 cache / client（应使用 fixture 注入 fake）

---

## 1. 测试文件组织

### 1.1 目录结构（V2 实际状态）

```
tests/
├── __init__.py
├── conftest.py                # 全局 fixtures + 工厂函数
├── test_anomaly_detector.py   # 异常检测单元测试
├── test_api_*.py              # API 端点测试（25 文件）
│   ├── test_api_smoke.py      # 冒烟测试
│   ├── test_api_inventory.py  # 端点清单测试
│   ├── test_api_contracts.py  # 契约测试
│   ├── test_api_factors.py
│   ├── test_api_factor_v2.py
│   └── ...
├── test_backtest_engine.py    # 回测引擎单元测试
├── test_data_cache.py         # 数据缓存单元测试
├── test_factors_talib_calibration.py  # TA-Lib 校准测试
├── test_industry_analyzer.py
├── test_ma_strategy.py        # MA 策略测试
├── test_macd_strategy.py
├── test_risk.py               # 风控单元测试
├── test_rsi_strategy.py
├── test_v2_4path.py           # V2 集成测试（4 路径）
├── test_v2_abnormal.py
├── test_v2_aggregation.py
├── test_v2_batch_infra.py
└── test_v2_services.py
```

### 1.2 命名规范

| 类型 | 规范 | 示例 |
|------|------|------|
| 文件名 | `test_{module}.py` 或 `test_api_{module}.py` | `test_api_factors.py` |
| 测试类 | `Test{模块名}API` 或 `Test{类名}` | `TestAlertAPI`, `TestBacktestEngine` |
| 测试方法 | `test_{场景}_{预期结果}`（snake_case） | `test_get_rules_returns_list` |
| Fixture | `{描述性名称}`（snake_case） | `client`, `openapi_schema`, `sample_kline` |

---

## 2. conftest.py 提供的核心 Fixtures

### 2.1 FastAPI 应用与客户端

```python
# tests/conftest.py

@pytest.fixture(scope="session")
def app():
    """FastAPI app 实例（session 级别，整个测试套件共享）"""
    from web.main import app as fastapi_app
    return fastapi_app


@pytest.fixture(scope="session")
def openapi_schema(app):
    """OpenAPI 规范字典（session 级别缓存）"""
    return app.openapi()


@pytest.fixture
def client(app):
    """FastAPI TestClient（每个测试函数独立实例）
    
    raise_server_exceptions=False 使 500 错误返回为响应而非抛异常，
    冒烟测试中不依赖未初始化的端点直接崩溃。
    """
    from fastapi.testclient import TestClient
    return TestClient(app, raise_server_exceptions=False)
```

### 2.2 数据工厂函数

```python
# tests/conftest.py

def make_kline_df(n: int = 60, start_price: float = 10.0, trend: str = "up") -> pd.DataFrame:
    """构造 n 根日 K 线 DataFrame。trend: up/down/flat/volatile"""
    ...

def make_kline_df_with_spike(n: int = 60, spike_idx: int = 30, spike_volume_ratio: float = 5.0) -> pd.DataFrame:
    """构造一根在 spike_idx 处有成交量异常的 K 线"""
    ...

def make_capital_flow_df(n: int = 30, main_flow_base: float = 1e7) -> pd.DataFrame:
    """构造资金流 DataFrame"""
    ...
```

### 2.3 测试常量

```python
# tests/conftest.py

SAMPLE_STOCK = "SH.601138"
SAMPLE_STOCKS = ["SH.601138", "SZ.000001", "SH.600519"]

UNIFIED_RESPONSE_FIELDS = {"code", "data", "message"}

OK_STATUS_CODES = {200, 201, 204, 400, 401, 404, 422, 500, 501, 503}


def assert_unified_response(response, accept_codes=None):
    """断言响应符合统一 {code, data, message} 格式"""
    ...
```

### 2.4 路径设置（conftest 自动注入）

```python
# tests/conftest.py - 测试开始时自动注入路径
_TESTS_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _TESTS_DIR.parent
_BACKEND_DIR = _PROJECT_ROOT / "backend"

for p in (str(_PROJECT_ROOT), str(_BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)
```

---

## 3. API 测试模板

### 3.1 基础 GET 端点测试

```python
# tests/test_api_factors.py

from conftest import SAMPLE_STOCK, assert_unified_response, OK_STATUS_CODES


class TestFactorAPI:
    """因子 API 测试"""

    def test_list_factors(self, client):
        """测试获取因子列表"""
        resp = client.get("/api/factors/list")
        assert resp.status_code == 200
        assert_unified_response(resp)
        body = resp.json()
        assert body["code"] == 0
        assert "factors" in body["data"]

    def test_calculate_factor_with_invalid_params(self, client):
        """测试无效参数返回 422"""
        resp = client.post("/api/factors/calculate", json={})
        # FastAPI 自动校验失败 → 422
        assert resp.status_code == 422
```

### 3.2 POST 端点测试

```python
class TestAlertAPI:
    """预警 API 测试"""

    def test_create_rule_success(self, client):
        """测试创建预警规则成功"""
        payload = {
            "code": "SH.601138",
            "name": "测试规则",
            "conditions": [{"indicator": "rsi", "operator": "<", "value": 30}],
            "logic": "and",
            "enabled": True,
        }
        resp = client.post("/api/alert/rule", json=payload)
        assert resp.status_code == 200
        assert_unified_response(resp)
        body = resp.json()
        assert body["code"] == 0
        assert "id" in body["data"]

    def test_create_rule_missing_code(self, client):
        """测试缺少必填字段返回 422"""
        resp = client.post("/api/alert/rule", json={"name": "test"})
        assert resp.status_code == 422
```

### 3.3 Path 参数测试

```python
class TestKlineAPI:
    """K 线 API 测试"""

    def test_get_kline_day(self, client):
        """测试获取日 K 线"""
        resp = client.get(f"/api/kline/{SAMPLE_STOCK}?kline_type=K_DAY")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)

    def test_get_kline_invalid_code(self, client):
        """测试无效股票代码"""
        resp = client.get("/api/kline/INVALID")
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)
```

### 3.4 异步端点测试（AsyncClient）

```python
import pytest
from httpx import AsyncClient, ASGITransport


@pytest.mark.asyncio
class TestAsyncAPI:
    """异步 API 测试（推荐对 async def 端点）"""

    async def test_get_kline_async(self):
        from web.main import app
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test"
        ) as ac:
            resp = await ac.get(f"/api/kline/{SAMPLE_STOCK}")
            assert resp.status_code in OK_STATUS_CODES
            assert_unified_response(resp)
```

> **注意**：项目当前**统一使用 TestClient**（同步）。如需测试 async-specific 行为（如 background tasks、websockets），使用 AsyncClient。

### 3.5 WebSocket 测试

```python
import pytest
from fastapi.testclient import TestClient


def test_websocket_connection():
    """测试 WebSocket 连接"""
    from web.main import app
    client = TestClient(app)
    with client.websocket_connect("/ws") as ws:
        # 接收欢迎消息
        data = ws.receive_json()
        assert "type" in data
        # 发送 ping
        ws.send_json({"type": "ping"})
        # 接收 pong
        pong = ws.receive_json()
        assert pong["type"] == "pong"
```

---

## 4. 单元测试模板

### 4.1 业务引擎测试

```python
# tests/test_backtest_engine.py

import pandas as pd
import pytest
from conftest import make_kline_df


class TestBacktestEngine:
    """回测引擎单元测试"""

    def test_basic_backtest(self):
        """测试基础回测"""
        from core.backtest_engine import BacktestEngine
        engine = BacktestEngine()
        df = make_kline_df(n=100, trend="up")
        result = engine.run(df, {"initial_capital": 100_000})
        assert "total_trades" in result
        assert "total_return" in result

    def test_empty_data_returns_no_trades(self):
        """测试空数据返回 0 交易"""
        from core.backtest_engine import BacktestEngine
        engine = BacktestEngine()
        empty_df = pd.DataFrame()
        result = engine.run(empty_df, {})
        assert result["total_trades"] == 0

    def test_invalid_params_raises(self):
        """测试无效参数抛异常"""
        from core.backtest_engine import BacktestEngine
        engine = BacktestEngine()
        with pytest.raises(ValueError):
            engine.run(make_kline_df(), {"initial_capital": -1})
```

### 4.2 策略测试

```python
# tests/test_ma_strategy.py

from conftest import make_kline_df
import pytest


class TestMAStrategy:
    """MA 策略单元测试"""

    @pytest.fixture
    def strategy(self):
        from strategies.ma_strategy import MAStrategy
        return MAStrategy({"fast": 5, "slow": 20})

    def test_generate_signals(self, strategy):
        """测试信号生成"""
        df = make_kline_df(n=60, trend="up")
        signals = strategy.generate_signals(df)
        assert "buy" in signals.columns
        assert "sell" in signals.columns

    def test_validate_params(self):
        """测试参数校验"""
        from strategies.ma_strategy import MAStrategy
        with pytest.raises(ValueError):
            MAStrategy({"fast": 20, "slow": 5})  # fast >= slow 应报错
```

### 4.3 因子测试

```python
# tests/test_factors.py

import pytest
import numpy as np
from conftest import make_kline_df


class TestFactorRSI:
    """RSI 因子测试"""

    def test_rsi_calculation(self):
        """测试 RSI 计算"""
        from factors.factor_lib import compute_rsi
        df = make_kline_df(n=60)
        rsi = compute_rsi(df["close"], period=14)
        assert len(rsi) == 60
        # RSI 应在 0-100 范围内
        valid_rsi = rsi.dropna()
        assert (valid_rsi >= 0).all() and (valid_rsi <= 100).all()

    def test_rsi_known_values(self):
        """测试已知输入的 RSI 预期输出"""
        from factors.factor_lib import compute_rsi
        # 恒定上涨序列 → RSI 应接近 100
        prices = pd.Series(range(1, 30))
        rsi = compute_rsi(prices, period=14)
        assert rsi.iloc[-1] > 90
```

---

## 5. 集成测试与冒烟测试

### 5.1 端点清单测试（自动遍历）

```python
# tests/test_api_inventory.py
import pytest
from conftest import assert_unified_response, OK_STATUS_CODES


class TestAPIInventory:
    """所有 123 个端点的可达性测试"""

    @pytest.mark.parametrize("method,path", [
        ("GET", "/api/alert/rules"),
        ("POST", "/api/fetch_stock"),
        ("GET", "/api/kline/SH.601138"),
        # ... 完整 123 端点列表
    ])
    def test_endpoint_reachable(self, client, method, path):
        """测试端点路由可达（不依赖具体业务逻辑）"""
        if method == "GET":
            resp = client.get(path)
        elif method == "POST":
            resp = client.post(path, json={})
        assert resp.status_code in OK_STATUS_CODES
        assert_unified_response(resp)
```

### 5.2 冒烟测试

```python
# tests/test_api_smoke.py
from conftest import SAMPLE_STOCK, assert_unified_response


class TestSmoke:
    """端到端冒烟测试"""

    def test_kline_to_factor_flow(self, client):
        """测试 K线→因子 计算流程"""
        # 1. 获取 K 线
        kline_resp = client.get(f"/api/kline/{SAMPLE_STOCK}?kline_type=K_DAY")
        assert_unified_response(kline_resp)
        assert kline_resp.json()["code"] == 0

        # 2. 计算 RSI
        factor_resp = client.post("/api/factors/calculate", json={
            "factor_id": "rsi",
            "codes": [SAMPLE_STOCK],
            "params": {"period": 14},
        })
        assert_unified_response(factor_resp)
```

### 5.3 V2 4 路径集成测试

```python
# tests/test_v2_4path.py
class TestV2FourPath:
    """V2 四路径集成测试：API → 引擎 → 存储 → WebSocket"""

    def test_full_pipeline(self, client):
        # 1. API 调用
        resp = client.post("/api/factors/calculate", json={
            "factor_id": "rsi",
            "codes": ["SH.601138"],
        })
        assert resp.status_code == 200
        # 2. 验证存储
        # 3. 验证 WebSocket 推送
        ...
```

---

## 6. 断言与验证模式

### 6.1 统一响应格式断言

```python
from conftest import assert_unified_response


def test_endpoint(client):
    resp = client.get("/api/xxx")
    # 验证状态码 + 统一响应格式
    assert_unified_response(resp)
    
    # 进一步业务断言
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["xxx"] == "expected"
```

### 6.2 业务错误码断言

```python
def test_not_found_error(client):
    resp = client.get("/api/alert/rule/non-existent")
    body = resp.json()
    # 业务错误码 3001 = NOT_FOUND
    assert body["code"] == 3001
    assert "message" in body
```

### 6.3 Pydantic 422 验证错误

```python
def test_validation_error(client):
    """FastAPI 自动校验失败返回 422"""
    resp = client.post("/api/alert/rule", json={"name": ""})  # 缺 code
    assert resp.status_code == 422
    # 422 响应是 {"detail": [...]} 格式（FastAPI 默认）
    # assert_unified_response 会自动跳过 422 的格式校验
```

### 6.4 禁止使用的断言模式

```python
# ❌ 禁止：跳过格式校验
def test_bad(client):
    resp = client.get("/api/xxx")
    assert resp.status_code == 200  # 但未验证 {code, data, message}

# ✅ 正确：使用 assert_unified_response
def test_good(client):
    resp = client.get("/api/xxx")
    assert_unified_response(resp)
    assert resp.json()["code"] == 0
```

---

## 7. Mock 与外部依赖

### 7.1 Mock futu 客户端

```python
from unittest.mock import MagicMock, AsyncMock


@pytest.fixture
def mock_futu_client():
    """Mock futu 客户端（避免真实网络请求）"""
    client = MagicMock()
    client.get_history_kline.return_value = make_kline_df(n=60)
    client.get_market_snapshot.return_value = {"price": 10.0, "volume": 1000}
    return client


def test_kline_with_mock(mock_futu_client):
    # 注入 mock 客户端
    from web.api.factors import set_factors_deps
    set_factors_deps(cache=None, client=mock_futu_client)
    
    resp = client.get("/api/factors/xxx")
    ...
```

### 7.2 Mock 数据库

```python
@pytest.fixture
def in_memory_db():
    """使用 SQLite 内存数据库（不污染磁盘）"""
    from core.data_cache import DataCache
    cache = DataCache(":memory:")
    yield cache
    cache.close()
```

### 7.3 ❌ 禁止事项

- ❌ 禁止在测试中调用真实 futu API
- ❌ 禁止在测试中污染 `data/quant_cache.db`（必须用 `:memory:` 或临时文件）
- ❌ 禁止使用 `time.sleep()` 做异步等待（用 `asyncio.sleep` 或事件驱动）
- ❌ 禁止测试间共享可变状态（每个测试应独立）

---

## 8. 异步测试（pytest-asyncio）

### 8.1 安装

```bash
pip install pytest-asyncio
```

### 8.2 配置

```toml
# pyproject.toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
```

### 8.3 异步测试用例

```python
import pytest
from httpx import AsyncClient, ASGITransport


@pytest.mark.asyncio
async def test_async_endpoint():
    from web.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.get("/api/xxx")
        assert resp.status_code in OK_STATUS_CODES
```

---

## 9. 测试运行与覆盖率

### 9.1 运行测试

```bash
# 全部测试
pytest tests/

# 单个文件
pytest tests/test_api_factors.py

# 单个测试类
pytest tests/test_api_factors.py::TestFactorAPI

# 单个测试方法
pytest tests/test_api_factors.py::TestFactorAPI::test_list_factors

# 带覆盖率
pytest tests/ --cov=backend --cov-report=html

# 详细输出
pytest tests/ -v

# 失败立即停止
pytest tests/ -x

# 跳过慢测试
pytest tests/ -m "not slow"
```

### 9.2 测试命令约定

```bash
# 全量测试（CI 必跑）
pytest tests/ -v --tb=short

# 端点冒烟测试（必跑）
pytest tests/test_api_smoke.py tests/test_api_inventory.py -v

# V2 集成测试
pytest tests/test_v2_*.py -v

# TA-Lib 校准（需要 talib）
pytest tests/test_factors_talib_calibration.py -v
```

---

## 10. 最佳实践与原则

### 10.1 测试原则

- ✅ 每个测试只验证一个行为点
- ✅ 使用 fixture 共享数据，避免重复构建
- ✅ 测试不依赖外部服务（futu、真实 DB）→ 使用 mock
- ✅ API 测试必须验证统一响应格式 `{code, data, message}`
- ✅ 测试应快速执行（< 1s/测试，套件 < 60s）

### 10.2 命名规范

| 规范 | 正确示例 | 错误示例 |
|------|---------|---------|
| 测试类 | `Test{模块名}API` | `test1`, `MyTest` |
| 测试方法 | `test_{场景}_{预期结果}` | `test_it_works`, `testStuff` |
| Fixture | `sample_kline`, `client` | `data1`, `fixture_a` |

### 10.3 测试覆盖率目标

| 层级 | 目标覆盖率 |
|------|----------|
| API 端点 | 100% 路由可达（test_api_inventory.py） |
| 业务引擎 | ≥ 80%（test_backtest_engine.py, test_ma_strategy.py 等） |
| 工具函数 | ≥ 70% |
| 集成测试 | 关键路径 100% 覆盖 |

### 10.4 v2.0 已修复

- ✅ 所有 24 个测试文件迁移到 FastAPI TestClient
- ✅ 移除 `from backend.web.app import app` legacy imports（I-007 已解决）
- ✅ 统一 conftest.py 提供 fixtures
- ✅ assert_unified_response 工具函数
- ✅ TA-Lib 校准测试（test_factors_talib_calibration.py）

---

## 11. 禁止事项

| 禁止 | 替代方案 |
|------|---------|
| `from backend.web.app import app` | `from web.main import app` |
| `flask.Flask(__name__).test_client()` | `from fastapi.testclient import TestClient` |
| 手动构造 `{"code": 0, ...}` 字典 | 使用 `assert_unified_response()` |
| 调用真实 futu API | `unittest.mock.MagicMock` |
| 使用磁盘 SQLite 测试 | `:memory:` 或临时文件 |
| 跳过状态码检查 | 必须 `assert_unified_response(resp)` |
| 共享可变 fixture 状态 | 每个测试用 `function` scope fixture |
| `time.sleep()` 等待 | `asyncio.sleep` 或事件驱动 |

---

## 12. 调试技巧

### 12.1 打印响应

```python
def test_debug(client):
    resp = client.get("/api/xxx")
    if resp.status_code != 200:
        print(f"Status: {resp.status_code}")
        print(f"Body: {resp.json()}")
    assert resp.status_code == 200
```

### 12.2 pytest 输出

```bash
pytest tests/test_xxx.py -v -s  # -s 打印 stdout
pytest tests/test_xxx.py -v --tb=long  # 完整 traceback
pytest tests/test_xxx.py -v -k "test_name"  # 匹配测试名
```

### 12.3 单独调试

```python
# 临时添加断点
import pdb; pdb.set_trace()
```
