---
alwaysApply: false
globs: backend/**/*.py
---

# 后端 Python/FastAPI 开发规范

## 目录布局

```
backend/
├── config/settings.py              # Pydantic Settings
├── shared/
│   ├── domain/                     # values.py / exceptions.py / events.py
│   ├── application/                # dto.py / uow.py
│   └── infrastructure/             # logging / retry / database / caching / llm / event_bus / scheduler
├── domains/                        # 运行 ls backend/domains/ 查看
│   └── {name}/                     # entities.py + services.py + repositories.py (Protocol)
├── applications/                   # 运行 ls backend/applications/ 查看
│   └── {name}/services.py          # 跨领域编排
├── infrastructure/                 # 每个领域一个目录
│   └── {name}/repositories.py      # SQLite/DuckDB 具体实现
├── presentation/
│   ├── api/v1/                     # 运行 ls 查看 router 列表 + deps.py
│   ├── ws/realtime.py
│   ├── middleware/
│   ├── api_utils.py                # api_success / api_error / ApiErrorCode
│   └── main.py
├── event_bus/{bus,handlers}.py
└── tests/
```

每层职责：domains（领域逻辑）、applications（跨领域编排）、infrastructure（持久化/外部服务）、presentation（API/WS/中间件）、shared（公共基础）。

## 依赖注入：Depends + Protocol

```python
# 1. domains/{x}/repositories.py — 领域层定义 Protocol
from typing import Protocol
class MarketDataRepository(Protocol):
    async def get_kline(self, code: str, period: str, ...) -> list[KLine]: ...

# 2. infrastructure/{x}/repositories.py — 具体实现
class DuckdbMarketDataRepository:
    async def get_kline(self, code, period, ...): ...

# 3. presentation/api/v1/deps.py — Depends 工厂
def get_market_data_repo() -> MarketDataRepository:
    return DuckdbMarketDataRepository()

# 4. presentation/api/v1/{x}.py — 路由注入
@router.get("/kline/{code}")
async def get_kline(
    code: str,
    repo: MarketDataRepository = Depends(get_market_data_repo),
): ...
```

**核心约束**：所有路由处理函数必须通过 `Depends()` 注入服务和仓储，禁止在函数体内直接调用工厂函数。

## Application Service 三准则

满足以下任一条件就用 `applications/{x}/services.py`：
1. 跨领域调用
2. 事务边界
3. 复杂流程编排（5+ 步）

## API 路径规范

```python
# ✅ 正确：只写相对路径
@router.get("/kline/{code}")

# ❌ 错误：路径里写 /api/
@router.get("/api/kline/{code}")
```

`main.py` 统一加 `prefix="/api/v1"`。新增路由前先 `grep -rn "@router\." backend/presentation/api/v1/` 确认无冲突。

## Pydantic v2

```python
# ✅ v2 语法
@field_validator("code")
model_dump()
ConfigDict(frozen=True)

# ❌ v1 残留
@validator
.dict()
class Config:
```

## 异步边界

futu-api / pandas / numpy 是同步库。路由层用 `async def`，仓储层用同步实现（FastAPI 自动线程池调度）。

需要显式异步包装的场景：CPU 密集型计算使用 `asyncio.to_thread()`。

## 长耗时任务

超过 5 秒的操作（fetch_all / backtest_all）用后台线程 + WebSocket 进度推送：

```python
import threading
@router.post("/fetch_all")
async def fetch_all(task_id: str = Body(..., embed=True)):
    if _task_status.get(task_id, {}).get("running"):
        return api_error(ApiErrorCode.TASK_ALREADY_RUNNING, "Task already running")
    _task_status[task_id] = {"running": True, "progress": 0}
    thread = threading.Thread(target=do_long_task, args=(task_id,), daemon=True)
    thread.start()
    return api_success({"message": "Task started", "task_id": task_id})
```

## 错误响应

```python
from presentation.api_utils import api_success, api_error, ApiErrorCode

# 业务错误（4xxx）
return api_error(ApiErrorCode.BUSINESS_ERROR, "参数无效：fast < slow", data={...})
# 资源不存在（3xxx）
return api_error(ApiErrorCode.STOCK_NOT_FOUND, f"股票 {code} 不存在")
# 外部服务（6xxx）
return api_error(ApiErrorCode.FUTU_API_ERROR, f"futu 调用失败: {e}", data={"retryable": True})
```

错误码完整清单和同步规则见 `03-api-contract.md`。

## 回测引擎

`domains/backtest/services.py` BacktestEngine 支持两种成交模式：

| 周期 | 默认模式 | 说明 |
|---|---|---|
| K_DAY / K_WEEK / K_MON | T+1 | 信号次日成交 |
| K_1M ~ K_60M | T+0 | 信号当根 K 线成交 |

```python
engine.run(df, strategy=strategy, kline_type="K_DAY")  # → T+1
engine.run(df, strategy=strategy, kline_type="K_1M")   # → T+0
```

**约束**：BacktestEngine 编排回测，BaseStrategy 只负责 `generate_signals`。

**夏普年化因子**：K_DAY=252, K_WEEK=52, K_MON=12, K_1M=240×252, K_5M=48×252, ...

## 因子算法 TA-Lib 优先

`domains/factor/services.py` 中的 L1 因子算法策略：

- 能直接接入 TA-Lib 的因子（RSI/MACD/BBANDS/ATR/KDJ/STOCH/SMA/STDDEV/EMA）**必须用 TA-Lib 主实现**
- 无 TA-Lib 映射的因子保留手写 pandas/numpy
- TA-Lib 不可用时自动 fallback（通过 `_HAS_TALIB` 标志判断）
- 手写 fallback 必须与 TA-Lib 算法一致（Wilder 平滑用前 N 期 SMA 作初值）

**校准测试**：`backend/tests/test_factor_talib_calibration.py`
- TA-Lib 主实现误差 < 1e-10
- 手写 fallback 误差 < 1e-6（MACD < 1e-5）

## 后端严禁清单

引用 00 全局严禁清单，额外约束：
- ❌ 路由函数体内 `import sqlite3` / `import futu` / `import pandas`
- ❌ 路由函数体内写 5+ 步业务逻辑（用 application service）
- ❌ `set_xxx_deps()` setter（用 Depends 工厂）
- ❌ 复用 `core/data_cache.py`（重写为 Repository）
