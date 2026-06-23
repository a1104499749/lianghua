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
├── test_b001_b004_fixes.py            # 特定修复验证
└── data_infrastructure/               # 数据基础设施层测试
    ├── dag/                           # DAG 引擎测试
    ├── quality/                       # 质量引擎测试
    ├── cache/                         # 缓存管理器测试
    ├── lineage/                       # 血缘追踪器测试
    ├── versioning/                    # 版本管理器测试
    └── observability/                 # 可观测中心测试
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

## 数据基础设施层测试规范

### 单元测试

- **核心模块覆盖率 ≥ 90%**：DAG 引擎、质量校验器、缓存管理器
- 一般模块覆盖率 ≥ 70%：血缘追踪、版本管理、可观测中心
- 测试粒度：每个公共方法至少一条正向 + 一条异常用例

### 集成测试

- 依赖链端到端测试（K线→因子→信号），验证 DAG 调度正确性
- 缓存穿透测试：L1 miss → L2 → L3 → 回源全链路
- 质量校验链路测试：脏数据拦截 + 告警触发

### 性能测试

- 使用 `pytest-benchmark` 基准测试
- 各数据类型加载速度基准（K线/因子/信号）
- 缓存命中率基准测试

### 回归测试

- 迁移前后性能对比：新路径不慢于旧路径
- 数据一致性对比：迁移前后输出数据完全一致
- 内存占用回归：长期运行内存增长不超标

## 覆盖率要求

- `domains/{x}/services.py`: 100%（纯逻辑）
- `applications/`: 跨领域编排验证
- `presentation/`: httpx + Depends override
- `data_infrastructure/`: 总覆盖率 ≥ 85%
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
- 数据基础设施测试直接 mock SQLite（应使用测试数据库）
