---
alwaysApply: false
globs: backend/**/*.py
---

# 后端 Python/FastAPI 开发规范（V2）

依据：[docs/API架构升级/后端DDD重构迁移计划-v2.md](../../docs/API架构升级/后端DDD重构迁移计划-v2.md)。

## 1. 目录布局（v2 一次定稿）

```
backend/
├── config/settings.py              # Pydantic Settings
├── shared/
│   ├── domain/                     # values.py / exceptions.py / events.py
│   ├── application/                # dto.py / uow.py
│   └── infrastructure/             # logging / retry / database / caching / notification / llm / event_bus
├── domains/                        # 8 个 contexts
│   ├── market_data/                # entities.py + services.py + repositories.py
│   ├── factor/
│   ├── strategy/                   # + registry.py
│   ├── backtest/                   # + benchmark.py + pnl_report.py
│   ├── portfolio/                  # 🆕 v2 新增
│   ├── alert/
│   ├── risk/                       # 🆕 v2 独立
│   └── report/                     # 🆕 v2.7 从 backtest 独立
├── applications/                   # 11 个 application services
├── infrastructure/                 # 每个领域一个目录
│   ├── market_data/{repositories,futu_client,cache}.py
│   ├── factor/repositories.py
│   └── ...  (每个领域一份)
├── presentation/
│   ├── api/v1/                     # 10 个 router + deps.py（market_data/factor/strategy/backtest/portfolio/alert/report/risk/signal/meta）
│   ├── ws/realtime.py
│   ├── middleware/
│   ├── api_utils.py                # api_success / api_error
│   └── main.py
├── event_bus/{bus,handlers}.py
└── tests/
```

## 2. 依赖注入：FastAPI Depends + Protocol（v2 §2.2 ADR-006）

```python
# backend/domains/market_data/repositories.py — 领域层定义 Protocol
from typing import Protocol
class MarketDataRepository(Protocol):
    async def get_kline(self, code: str, period: str, ...) -> list[KLine]: ...

# backend/infrastructure/market_data/repositories.py — 具体实现
class DuckdbMarketDataRepository:
    async def get_kline(self, code, period, ...): ...

# backend/presentation/api/v1/deps.py — Depends 工厂
def get_market_data_repo() -> MarketDataRepository:
    return DuckdbMarketDataRepository()

# backend/presentation/api/v1/market_data.py — router 使用
@router.get("/kline/{code}")
async def get_kline(
    code: str,
    repo: MarketDataRepository = Depends(get_market_data_repo),
): ...
```

**禁止**：
- ❌ `set_xxx_deps(cache, client)` 模块级 setter（v1 风格）
- ❌ 在 router 函数体内 `import sqlite3` / `import futu` / `import pandas as pd`
- ❌ 在 router 函数体内写 5+ 步业务逻辑（用 application service 编排）

## 3. Application Service 三准则（v2 §2.2 ADR-005）

满足以下任一条件就用 application service（`applications/{x}/services.py`）：
1. 跨领域调用
2. 事务边界
3. 复杂流程编排（5+ 步）

## 4. API 路径规范（v2 §2.1）

- ✅ `@router.get("/kline/{code}")` 放在 `presentation/api/v1/market_data.py`，main.py 加 `prefix="/api/v1"`
- ❌ `@router.get("/api/kline/{code}")`（路径里写 /api/）
- ❌ `/api/xxx` 路径（必须 `/api/v1/xxx`）

## 5. Pydantic v2 强制

- ✅ `@field_validator` / `model_dump` / `ConfigDict` / `model_config = ConfigDict(...)`
- ❌ `@validator` / `.dict()` / `class Config:`（v1 残留）

## 6. 异步路由与同步阻塞

futu-api / pandas / numpy 是同步库，必须包在 `asyncio.to_thread`：

```python
@router.get("/kline/{code}")
async def get_kline(code: str, repo: MarketDataRepository = Depends(get_market_data_repo)):
    return api_success(await repo.get_kline(code, "K_DAY"))
```

## 7. 路由冲突检查（v1 移除，v2 增补）

新增任何路由前先 `grep -rn "@router\." backend/presentation/api/v1/` 确认无冲突。

## 8. 长耗时任务

可能超过 5 秒的操作（fetch_all / backtest_all）用后台线程 + WebSocket 进度推送：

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

## 9. 错误响应

```python
from backend.presentation.api_utils import api_success, api_error, ApiErrorCode
from backend.shared.domain.exceptions import NotFoundError  # 业务异常

# 业务错误（4xxx）
return api_error(ApiErrorCode.BUSINESS_ERROR, "参数无效：fast < slow", data={...})
# 资源不存在（3xxx）
return api_error(ApiErrorCode.STOCK_NOT_FOUND, f"股票 {code} 不存在")
# 外部服务（6xxx）
return api_error(ApiErrorCode.FUTU_API_ERROR, f"futu 调用失败: {e}", data={"retryable": True})
```

## 10. 严禁事项

- ❌ 新增 Flask Blueprint / 兼容层
- ❌ `from backend.web.app import`（已废）
- ❌ `set_xxx_deps()` setter
- ❌ 业务代码 `import sqlite3` / `import futu`
- ❌ 跨领域直接调用（必须 application service 编排）
- ❌ `/api/xxx` 路径（必须 `/api/v1/xxx`）
- ❌ 复用 `core/data_cache.py` 2693 行上帝类（重写为 Repository）
- ❌ Pydantic v1 语法
- ❌ 新增 requirements.txt 之外的依赖

## 11. 因子算法 TA-Lib 优先（v2.7）

`domains/factor/services.py` 49 个 L1 因子算法策略（v3.0 含 EMA×5/MACD_HIST/KDJ_J/BOLL×4/背离×6/中枢×2）：

- ✅ 能直接接入 TA-Lib 的因子（RSI/MACD/BBANDS/ATR/KDJ/STOCH/SMA/STDDEV/EMA）**必须用 TA-Lib 主实现**
- ✅ 无 TA-Lib 直接映射的因子（overnight_gap/intraday_return/close_position/hl_ratio/volume_ratio_*/amount_ratio_5/turnover_stability/volume_change）保留手写 pandas/numpy
- ✅ TA-Lib 不可用时自动 fallback 到等价手写实现（领域层零硬依赖：`try: import talib`）
- ✅ 手写 fallback 必须与 TA-Lib 算法一致（Wilder 平滑用前 N 期 SMA 作为初值，EMA 同理）
- ❌ 重复造轮子（TA-Lib 已有的指标禁止手写）
- ❌ 在因子函数中硬编码 TA-Lib（必须通过 `_HAS_TALIB` 标志判断）

**校准测试**：`backend/tests/test_factor_talib_calibration.py`
- TA-Lib 主实现与基准误差 < 1e-10
- 手写 fallback 与 TA-Lib 误差 < 1e-6（MACD < 1e-5，3 层 EMA 递推浮点累加）

## 12. 回测引擎成交模式（v2.7）

`domains/backtest/services.py` BacktestEngine 支持两种成交模式：

| 周期 | 默认模式 | 说明 |
|---|---|---|
| K_DAY / K_WEEK / K_MON | T+1 | 信号日 t 产生信号，t+1 成交（A 股 T+1 制度） |
| K_1M / K_5M / K_15M / K_30M / K_60M | T+0 | 信号当根 K 线即成交（日内 T+0） |

```python
# 显式指定成交模式（覆盖默认）
engine.run(df, strategy=strategy, kline_type="K_DAY", execution="T+0")

# 自动按 kline_type 选择
engine.run(df, strategy=strategy, kline_type="K_DAY")  # → T+1
engine.run(df, strategy=strategy, kline_type="K_1M")   # → T+0
```

**关键约束**：
- ✅ BacktestEngine.run 支持 `signal_fn` 和 `strategy` 两种信号输入（二选一，signal_fn 优先）
- ✅ BaseStrategy 只负责 `generate_signals`，回测由 BacktestEngine 编排
- ❌ 禁止调用 `strategy.backtest()`（BaseStrategy 无此方法，v2.7 已修复）
- ❌ 禁止在 ApplicationService 中绕过 BacktestEngine 直接调用策略

**夏普年化因子**：
- K_DAY=252, K_WEEK=52, K_MON=12
- K_1M=240*252, K_5M=48*252, K_15M=16*252, K_30M=8*252, K_60M=4*252
