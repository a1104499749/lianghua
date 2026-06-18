---
alwaysApply: false
globs:
  - "backend/tests/**/*.py"
  - "frontend/src/**/*.test.{ts,tsx}"
---

# 测试开发规范

## 测试栈

- 后端: pytest 7+ / pytest-asyncio / httpx (AsyncClient)
- 前端: vitest + jsdom
- 辅助: vulture (死代码扫描)

## 目录布局

```
backend/tests/
├── conftest.py                        # app + 协议 fake fixtures
├── test_backtest_engine.py            # 回测引擎
├── test_factor_system_v3.py           # 因子系统
├── test_factor_talib_calibration.py   # TA-Lib 校准
├── test_factor_llm_naming.py          # LLM 命名
├── test_portfolio_persistence.py      # 持仓持久化
├── test_ddd_v27.py                    # DDD 架构验证
└── test_b001_b004_fixes.py            # 特定修复验证
```

## 协议 fake + Depends override（核心范式）

定义 FakeXxxRepository 实现 Protocol，通过 `app.dependency_overrides` 注入，测试完成后清理。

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
    # ... 每个 domain 一个 fake repo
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

端点测试示例:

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

## 覆盖率要求

- `domains/{x}/services.py`: 100%（纯逻辑）
- `applications/`: 跨领域编排验证
- `presentation/`: httpx + Depends override
- 总覆盖率 > 70%

## 运行命令

```bash
python -m pytest tests/ -x --timeout=60
python -m pytest tests/ --cov=backend --cov-report=term-missing
python -m vulture backend/ --min-confidence 80
cd frontend && pnpm exec vitest run
```

## 测试严禁清单

- 引用 [00-project-overview.md](./00-project-overview.md) 全局严禁清单
- `set_xxx_deps(fake)` — 用 `app.dependency_overrides[get_xxx]`
- `app.test_client()`（Flask 风格）
- mock 整个 cache/client — 应 fake Protocol Repository
- 测试中直接 `import sqlite3` — 应注入 fake repo
- 让真实 futu-api 联网 — 必须用 fake
