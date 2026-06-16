---
alwaysApply: false
globs: backend/tests/**/*.py
---

# 测试开发规范（V2）

依据：[docs/API架构升级/后端DDD重构迁移计划-v2.md](../../docs/API架构升级/后端DDD重构迁移计划-v2.md) §6 测试策略。

## 0. 状态

V2 是新项目**一次定稿**。不存在 Flask 兼容层 / `from backend.web.app import`。

## 1. 测试栈

- pytest 7.0+
- pytest-asyncio 0.21+
- httpx 0.24+（FastAPI TestClient 底层依赖）
- 协议 fake（v2 范式）— **不再用** `set_xxx_deps(fake)`（v1 风格，已废）

## 2. 目录布局

```
backend/tests/
├── conftest.py                     # app + 协议 fake fixtures
├── test_market_data/
│   ├── test_repositories.py        # DuckdbMarketDataRepository
│   ├── test_services.py            # domain service
│   └── test_api.py                 # /api/v1/market_data/* 端点
├── test_factor/
├── test_strategy/
├── test_backtest/
├── test_portfolio/
├── test_alert/
├── test_risk/
└── test_applications/              # 跨领域编排
```

## 3. 协议 fake + Depends override（v2 核心范式）

```python
# backend/tests/conftest.py
import pytest
from httpx import AsyncClient, ASGITransport
from backend.presentation.main import app
from backend.presentation.api.v1.deps import (
    get_market_data_repo,
    get_factor_repo,
    get_strategy_repo,
)

class FakeMarketDataRepository:
    """实现 MarketDataRepository Protocol"""

    async def get_kline(self, code, period, ...):
        return [KLine(time_key="2024-01-01", open=100, ...)]

    async def get_stock(self, code):
        return Stock(code=code, name="FAKE", market=Market.A_SHARE)


@pytest.fixture
def fake_repos():
    """一次性 override 所有 Depends 工厂"""
    fake_market = FakeMarketDataRepository()
    # ... 7 个 fake repos
    app.dependency_overrides[get_market_data_repo] = lambda: fake_market
    yield {
        "market_data": fake_market,
        # ...
    }
    app.dependency_overrides.clear()


@pytest.fixture
async def client(fake_repos):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
```

## 4. 端点测试

```python
# backend/tests/test_market_data/test_api.py
async def test_get_kline(client, fake_repos):
    resp = await client.get("/api/v1/market_data/kline/SH.600000?period=K_DAY")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["code"] == "SH.600000"
    assert isinstance(body["data"]["data"], list)
```

## 5. Domain Service 测试

```python
# backend/tests/test_market_data/test_services.py
async def test_kline_align(fake_repos):
    repo = fake_repos["market_data"]
    service = MarketDataService(repo, ...)
    aligned = await service.align_period("SH.600000", "K_1M", "K_5M")
    assert len(aligned) > 0
```

## 6. Application Service 测试（跨领域）

```python
# backend/tests/test_applications/test_backtest.py
async def test_full_backtest_flow(fake_repos):
    svc = BacktestApplicationService(
        backtest_svc=BacktestService(fake_repos["backtest"], ...),
        risk_svc=RiskService(fake_repos["risk"]),
        report_svc=ReportService(...),
    )
    report = await svc.run_full_backtest(BacktestRequest(...))
    assert report.sharpe_ratio is not None
```

## 7. 覆盖率门槛

- `domains/{x}/services.py`：100%（纯逻辑）
- `domains/{x}/entities.py`：Pydantic 校验测试
- `applications/{x}/services.py`：fake repos + 验证编排
- `infrastructure/{x}/repositories.py`：内存 SQLite/DuckDB
- `presentation/api/v1/`：httpx AsyncClient + Depends override

**总覆盖率 > 70%**（v2 §5.9）

## 8. 跑测试

```bash
python -m pytest tests/ -x --timeout=60
python -m pytest tests/test_market_data/ -v --tb=short
python -m pytest tests/ --cov=backend --cov-report=term-missing
python -m vulture backend/ --min-confidence 80
```

## 9. 严禁事项

- ❌ `set_xxx_deps(fake)`（v1 风格，已废；用 `app.dependency_overrides[get_xxx]`）
- ❌ `from backend.web.app import app`（已废）
- ❌ `app.test_client()`（Flask 风格，已废）
- ❌ mock 整个 cache / client（应 fake Protocol Repository）
- ❌ 测试中直接 `import sqlite3`（应注入 fake repo）
- ❌ 跳过 Pydantic v2 校验测试
- ❌ 跑测试时让真实 futu-api 联网（必须用 fake）
