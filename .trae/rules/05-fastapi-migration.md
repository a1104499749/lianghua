---
alwaysApply: false
globs: backend/presentation/**/*.py, backend/domains/**/*.py
---

# FastAPI 开发规范（V2 一次定稿）

依据：[docs/API架构升级/后端DDD重构迁移计划-v2.md](../../docs/API架构升级/后端DDD重构迁移计划-v2.md) §2.2 ADR-006 / §2.4 依赖规则 / §4.6 入口。

## 0. 状态

V2 是新项目**一次定稿**，不存在迁移期。Flask / `backend.web.app` 兼容层 / `core/` 业务模块全部已废。

## 1. 入口 `presentation/main.py`

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from backend.config.settings import settings
from backend.event_bus.bus import bus
from backend.event_bus.handlers import register_handlers
from backend.domains.alert.services import AlertService
from backend.presentation.api.v1 import market_data, factors, strategies, backtests, portfolio, alerts, reports, risks
from backend.presentation.middleware import error_handler, request_id, timing

@asynccontextmanager
async def lifespan(app: FastAPI):
    alert_service = AlertService()
    register_handlers(alert_service)
    yield

app = FastAPI(title="lianghuaV2 API", version="2.0.0", lifespan=lifespan)
app.middleware("http")(error_handler.handle)
app.middleware("http")(request_id.handle)
app.middleware("http")(timing.handle)

# 7 个 contexts router（统一 /api/v1 前缀）
for r in [market_data, factors, strategies, backtests, portfolio, alerts, reports, risks]:
    app.include_router(r.router, prefix="/api/v1")

# React SPA 静态资源
app.mount("/react", StaticFiles(directory="backend/web/static/react", html=True), name="react")
```

## 2. 依赖注入：Depends + Protocol（v2 §2.2 ADR-006）

**禁止**用 `set_xxx_deps()` setter（v1 风格，已废）。

```python
# backend/presentation/api/v1/deps.py
from fastapi import Depends
from backend.domains.market_data.repositories import MarketDataRepository
from backend.infrastructure.market_data.repositories import DuckdbMarketDataRepository

def get_market_data_repo() -> MarketDataRepository:
    return DuckdbMarketDataRepository()
```

```python
# backend/presentation/api/v1/market_data.py
from fastapi import APIRouter, Depends
from backend.presentation.api.v1.deps import get_market_data_repo
from backend.domains.market_data.repositories import MarketDataRepository

router = APIRouter(prefix="/market_data", tags=["market_data"])

@router.get("/kline/{code}")
async def get_kline(
    code: str,
    period: str = "K_DAY",
    repo: MarketDataRepository = Depends(get_market_data_repo),
):
    return api_success(await repo.get_kline(code, period))
```

## 3. Application Service 编排（v2 §2.2 ADR-005）

满足三准则之一即用 application service：

```python
# backend/applications/backtest/services.py
class BacktestApplicationService:
    """编排：回测 → 风险评估 → PnL 报告"""

    def __init__(self, backtest_svc, risk_svc, report_svc):
        self._backtest = backtest_svc
        self._risk = risk_svc
        self._report = report_svc

    async def run_full_backtest(self, request):
        result = await self._backtest.run(...)
        risk_metrics = await self._risk.evaluate(result.equity_curve)
        report = await self._report.generate_pnl_report(result, risk_metrics)
        return report
```

## 4. 异步路由

futu-api / pandas / numpy 是同步阻塞 IO：

```python
import asyncio
@router.get("/kline/{code}")
async def get_kline(code: str, repo = Depends(get_market_data_repo)):
    df = await asyncio.to_thread(repo.get_kline_sync, code, "K_DAY")
    return api_success(df)
```

或把同步逻辑放 domain service 内部包 `asyncio.to_thread`，router 内只用 `await`。

## 5. Pydantic v2

- ✅ `@field_validator` / `model_dump` / `ConfigDict` / `model_config = ConfigDict(...)`
- ❌ `@validator` / `.dict()` / `class Config:`（v1 残留）

## 6. 错误处理统一

```python
from backend.presentation.api_utils import api_success, api_error, ApiErrorCode
from backend.shared.domain.exceptions import NotFoundError, ExternalServiceError

# 业务校验
if fast_period >= slow_period:
    return api_error(ApiErrorCode.INVALID_PARAMS, "fast_period 必须 < slow_period")

# 业务异常抛
raise NotFoundError(entity="KLine", entity_id=code)  # 装饰器转 3001

# 外部服务异常
raise ExternalServiceError(service="futu", message=str(e))  # 装饰器转 6002
```

## 7. 长耗时任务 + WebSocket 进度

```python
import threading

@router.post("/fetch_all")
async def fetch_all(task_id: str = Body(..., embed=True)):
    if _task_status.get(task_id, {}).get("running"):
        return api_error(ApiErrorCode.TASK_ALREADY_RUNNING, "Task already running")
    _task_status[task_id] = {"running": True, "progress": 0}
    threading.Thread(target=do_long_task, args=(task_id,), daemon=True).start()
    return api_success({"message": "Task started", "task_id": task_id})
```

## 8. 路由冲突检查

```bash
grep -rn "@router\." backend/presentation/api/v1/
```

## 9. 严禁事项

- ❌ `set_xxx_deps()` setter
- ❌ `from backend.web.app import` / `from flask import`
- ❌ `import sqlite3` / `import futu` 在业务代码（必须通过 Protocol Repository）
- ❌ `/api/xxx` 路径（必须 `/api/v1/xxx`）
- ❌ risk 塞进 strategy
- ❌ domain service 跨领域直接调用
- ❌ Pydantic v1 语法
- ❌ 复用 `core/data_cache.py` 2693 行上帝类
- ❌ 写兼容代码（v2 文档明确禁止"新旧代码并存"）
- ❌ 新增 22 个 requirements.txt 之外的依赖（v2 §2.6）
