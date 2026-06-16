---
alwaysApply: false
globs: backend/**/*.py
description: 编写或修改后端 Python 代码时生效
---

# 后端 Python/FastAPI 开发规范

> **适用范围**：`backend/**/*.py`  
> **当前框架**：FastAPI + Pydantic v2 + Uvicorn  
> **配套规范**：[02-frontend-react.md](./02-frontend-react.md)、[03-api-design.md](./03-api-design.md)、[05-fastapi-migration.md](./05-fastapi-migration.md)

## 1. 代码风格

### 1.1 命名规范

| 类型 | 规范 | 示例 |
|------|------|------|
| 文件名 | snake_case | `data_ops.py`, `api_utils.py`, `factor_v2.py` |
| 类名 | PascalCase | `DataCache`, `BacktestEngine`, `AlertEngine`, `PnLReportGenerator` |
| 函数/方法 | snake_case | `get_cached_kline()`, `save_backtest_result()` |
| 变量 | snake_case | `_cache`, `_futu_client_getter` |
| 常量 | UPPER_SNAKE_CASE | `KLINE_TYPE_PRIORITY`, `STOCK_CODES` |
| Router 变量 | `{module}_router` | `factor_v2_router`, `events_router` |
| Pydantic 模型 | PascalCase + 后缀 | `AlertRuleCreate`, `KlineResponse`, `BacktestResult` |

### 1.2 模块级文档字符串

每个 API router 文件必须有模块级 docstring，说明职责和路由列表：

```python
"""
数据操作 API Router (FastAPI)
- 一键获取所有股票数据
- 一键回测
- 单股票数据获取
- 股票数据统计
- 删除股票

统一响应格式: {code: 0, data: {...}, message: "success"}
"""
from fastapi import APIRouter, Body, Query, Path
from .api_utils import api_success, api_error, handle_api_exceptions, ApiErrorCode

router = APIRouter(prefix="/api/data_ops", tags=["data_ops"])
```

### 1.3 依赖注入模式（统一模式：setter 函数）

由于 FastAPI 路由的懒加载问题，使用模块级全局变量 + setter 函数注入：

```python
# 全局引用（由 main.py 注入）
_cache = None
_futu_client_getter = None

def set_data_ops_deps(cache, futu_client_getter, ...):
    """依赖注入入口（在 web/main.py 启动时调用一次）"""
    global _cache, _futu_client_getter
    _cache = cache
    _futu_client_getter = futu_client_getter
```

主入口 `backend/web/main.py` 调用：

```python
from web.api import data_ops
data_ops.set_data_ops_deps(cache, futu_client_getter)
app.include_router(data_ops.router)
```

## 2. API 路由开发规范

### 2.1 路由定义模板

```python
from fastapi import APIRouter, Body, Query, Path
from .api_utils import api_success, api_error, handle_api_exceptions, ApiErrorCode

router = APIRouter(prefix="/api/{module}", tags=["{module}"])

@router.get("/{endpoint}")
@handle_api_exceptions  # 统一异常处理装饰器（async 兼容）
async def get_xxx(
    code: str = Query(..., description="股票代码，如 SH.601138"),
    kline_type: str = Query("K_DAY", description="K 线类型"),
):
    """简短描述

    Args:
        code: 股票代码（必填）
        kline_type: K 线类型（默认 K_DAY）

    Returns:
        data: 返回数据结构说明
    """
    # 1. 业务逻辑（委托给引擎层）
    try:
        result = _engine.do_something(code, kline_type)
        return api_success(result)
    except SomeError as e:
        logger.error(f"Operation failed: {e}")
        return api_error(ApiErrorCode.BUSINESS_ERROR, str(e))
```

### 2.2 必须使用的工具函数

```python
from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

# 成功：api_success(data, message="success")
return api_success(results)

# 错误：api_error(code, message, data=None)
return api_error(ApiErrorCode.INVALID_PARAMS, "缺少 code 参数")

# 异常处理装饰器（自动 catch Exception → 返回错误响应）
@handle_api_exceptions
async def some_endpoint():
    ...
```

### 2.3 参数类型与校验

```python
from fastapi import Body, Query, Path
from pydantic import BaseModel, Field
from typing import Optional, List

# 查询参数（GET）
async def get_kline(
    code: str = Query(..., min_length=4, max_length=20, description="股票代码"),
    kline_type: str = Query("K_DAY", regex="^(K_DAY|K_WEEK|K_MONTH)$"),
    limit: int = Query(100, ge=1, le=1000),
):
    ...

# 路径参数
async def get_stock(
    code: str = Path(..., description="股票代码"),
):
    ...

# Body 参数（POST/PUT）
class KlineRequest(BaseModel):
    code: str = Field(..., description="股票代码")
    kline_type: str = Field("K_DAY")
    autype: str = Field("qfq", regex="^(none|qfq|hfq)$")

async def fetch_kline(req: KlineRequest = Body(...)):
    ...

# Body 复杂参数（默认 dict）
async def backtest(
    code: str = Query(...),
    params: dict = Body(default_factory=dict),
):
    ...
```

### 2.4 异步路由与同步阻塞调用

futu-api 与 pandas/numpy 都是同步库，必须包在 `asyncio.to_thread` 中：

```python
import asyncio
import pandas as pd

@router.get("/kline/{code}")
async def get_kline(code: str, kline_type: str = "K_DAY"):
    """获取 K 线（异步路由，异步执行同步阻塞逻辑）"""
    df = await asyncio.to_thread(
        _cache.get_cached_kline, code, kline_type
    )
    return api_success(df.to_dict(orient="records"))
```

### 2.5 JSON 响应中的 numpy 类型处理

项目已配置 Pydantic v2 自动转换，但建议在返回前显式转换：

```python
def to_json_safe(obj):
    """numpy → Python 原生类型"""
    if isinstance(obj, dict):
        return {k: to_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_json_safe(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    return obj

return api_success(to_json_safe(result_dict))
```

## 3. 数据操作规范

### 3.1 使用 DataCache 统一数据访问

```python
# ✅ 正确：通过 DataCache 访问数据
df = _cache.get_cached_kline(code, kline_type)
_cache.save_kline(code, kline_type, df)
_cache.get_fetch_log(code=code, limit=50)

# ❌ 错误：直接操作 SQLite
import sqlite3
conn = sqlite3.connect('data/quant_cache.db')  # 禁止！
```

### 3.2 富途客户端使用规范

```python
# 通过 getter 获取客户端实例（支持懒加载和重连）
client = _futu_client_getter()

# 检查返回值（富途 API 返回 (ok, data) 元组）
ok, df = client.get_history_kline(code, start=start, end=end, kline_type=kline_type)
if not ok or df.empty:
    return api_error(ApiErrorCode.FUTU_API_ERROR, "富途 API 无数据")

# 使用 tenacity 重试（已实现但 v2.1 待全面应用到 futu_client，详见 D-007）
from core.utils.retry import futu_retry

@router.get("/kline/{code}")
@handle_api_exceptions
async def get_kline(code: str):
    @futu_retry(max_attempts=3, min_wait=1.0, max_wait=10.0)
    def _fetch():
        client = _futu_client_getter()
        ok, df = client.get_history_kline(code, ...)
        return df

    df = await asyncio.to_thread(_fetch)
    return api_success(df.to_dict())
```

### 3.3 长耗时任务必须异步执行

对于可能超过 5 秒的操作（如 fetch_all、backtest_all），必须使用后台线程 + WebSocket 进度推送：

```python
import threading

def do_long_task(task_id: str):
    """长任务（后台线程）"""
    # 任务开始时广播进度
    if _broadcast_progress:
        _broadcast_progress({"task_id": task_id, "progress": 0, "status": "running"})

    for i, code in enumerate(codes):
        # ... 执行任务 ...
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": task_id,
                "progress": int((i + 1) / len(codes) * 100),
                "current": i + 1,
                "total": len(codes),
                "detail": f"正在获取 {code} 的日线...",
            })

    # 完成时广播
    if _broadcast_progress:
        _broadcast_progress({"task_id": task_id, "progress": 100, "status": "done"})

@router.post("/fetch_all")
async def fetch_all(task_id: str = Body(..., embed=True)):
    """一键获取所有股票（异步执行）"""
    thread = threading.Thread(target=do_long_task, args=(task_id,), daemon=True)
    thread.start()
    return api_success({"message": "Task started", "task_id": task_id})
```

### 3.4 并发任务防重入

使用全局状态字典防止重复启动：

```python
_task_status = {}

@router.post("/fetch_all")
async def fetch_all(task_id: str = Body(..., embed=True)):
    if _task_status.get(task_id, {}).get("running"):
        return api_error(ApiErrorCode.TASK_ALREADY_RUNNING, "Task already running")

    _task_status[task_id] = {"running": True, "progress": 0}
    thread = threading.Thread(target=do_long_task, args=(task_id,), daemon=True)
    thread.start()
    return api_success({"message": "Task started"})
```

## 4. 错误码与统一响应

### 4.1 错误码定义（不可修改，前后端同步）

```python
# backend/web/api/api_utils.py
class ApiErrorCode(IntEnum):
    SUCCESS = 0
    UNKNOWN = 1001
    INTERNAL_ERROR = 1002
    DATABASE_ERROR = 1004
    INVALID_PARAMS = 2001
    VALIDATION_ERROR = 2002
    NOT_FOUND = 3001
    STOCK_NOT_FOUND = 3002
    BUSINESS_ERROR = 4001
    TASK_ALREADY_RUNNING = 4002
    UNAUTHORIZED = 5001
    FUTU_API_ERROR = 6001
    EXTERNAL_SERVICE_ERROR = 6002
```

### 4.2 错误响应规范

```python
# 业务错误（4xxx）
return api_error(
    ApiErrorCode.BUSINESS_ERROR,
    "回测参数无效：fast_period 必须 < slow_period",
    data={"fast_period": 30, "slow_period": 10}  # 可选，附加上下文
)

# 资源不存在（3xxx）
return api_error(
    ApiErrorCode.STOCK_NOT_FOUND,
    f"股票 {code} 不存在或未拉取数据"
)

# 外部服务错误（6xxx）
return api_error(
    ApiErrorCode.FUTU_API_ERROR,
    f"富途 API 调用失败：{e}",
    data={"retryable": True}
)
```

## 5. 日志规范

```python
import logging
logger = logging.getLogger(__name__)

logger.debug(f"[SmartFetch] {code}/{ktype}: 详细调试信息")     # 开发期详细日志
logger.info(f"Fetched {code}/{ktype}")                           # 关键操作记录
logger.warning(f"Quota check failed: {qe}")                     # 可恢复的警告
logger.error(f"Fetch stock error: {e}")                         # 错误信息
logger.exception("Unhandled exception:")                         # 异常堆栈
```

日志配置由 `core/utils/logger.py` 统一管理（loguru 封装），不要在业务代码中 `logging.basicConfig()`。

## 6. 禁止事项

- ❌ 禁止新增 Flask Blueprint 或 `@bp.route` 装饰器
- ❌ 禁止直接 `import sqlite3` 操作数据库（必须通过 `DataCache`）
- ❌ 禁止直接 `import futu`（必须通过 `_futu_client_getter()`）
- ❌ 禁止在前端可访问的路由中硬编码敏感信息（API Key、密码等）
- ❌ 禁止在路由函数中执行超过 30 秒的同步阻塞操作（必须 `asyncio.to_thread`）
- ❌ 禁止跳过参数校验直接将用户输入传入业务逻辑
- ❌ 禁止修改 `api_utils.py` 中的错误码定义（除非全栈同步更新）
- ❌ 禁止新增与已有 router 路由冲突的端点（先 `python scripts/list_routes.py` 检查）
- ❌ 禁止在异步路由中直接调用同步阻塞 IO（pandas/numpy/futu）
- ❌ 禁止手写 `BaseModel` 不使用 Pydantic v2 风格（用 `Field` + 类型注解）

## 7. 业务模块边界规则（与前端协作）

> 本节定义后端职责边界，避免前后端职责混乱。前端对应规则见 [02-frontend-react.md](./02-frontend-react.md) §8。

### 7.1 后端只做"远程 API 服务"——不涉及前端本地存储

- ✅ 允许：FastAPI 路由 + Pydantic Schema + 业务引擎调用 + 数据库（DataCache）
- ❌ 禁止：后端写 `localStorage` / `IndexedDB` / `sessionStorage` 相关代码
- ❌ 禁止：后端向前端 `window.*` 注入任何对象
- 原则：后端是无状态的 HTTP/WS 服务，不感知前端运行环境

### 7.2 业务转换（数据加工）放引擎层，不放路由层

```
[HTTP 请求]
   ↓
[API 路由层]  ← 仅做：参数解析 / 校验 / 调用引擎 / 包装响应
   ↓
[业务引擎层]  ← 业务逻辑 + 数据加工 + 缓存策略
   ↓
[数据访问层]  ← DataCache（SQLite）/ FutuClient（远程）
```

- ❌ 禁止：在 `@router.get/post` 函数体内写超过 30 行的业务逻辑
- ✅ 正确：路由调用 `engine.analyze(...)` 等单一职责的引擎方法
- 引擎层模块位置：`backend/core/`、`backend/strategies/`、`backend/factors/`、`backend/detectors/`、`backend/risk/`、`backend/alerts/`

### 7.3 第三方 API 调用统一收口

- 富途 API：仅 `backend/core/futu_client.py` 允许 import `futu` 相关包
- 其他外部 API：每个外部服务一个 `*_client.py` 模块（如 `quant_client.py`）
- ❌ 禁止：业务代码直接 import 第三方 SDK

### 7.4 WebSocket 与 HTTP 职责分离

- HTTP：负责请求-响应（一次性数据获取）
- WebSocket（`backend/web/ws.py`）：负责实时推送（行情 / 异动 / 进度）
- ❌ 禁止：HTTP 路由直接调用 ws 广播函数（通过 `set_*_deps()` 注入的回调解耦）

## 8. V2 范围内必须遵循的额外规则

### 8.1 后端代码编写顺序（V2 规划要求）

新增 API 模块时按以下顺序编写：

1. **Pydantic Schema**（`backend/web/api/{module}.py` 顶部）— 请求/响应结构
2. **Router 路由**（中段）— `@router.get/post` + 业务调用
3. **依赖注入 setter**（底部）— `set_xxx_deps()`
4. **main.py 注册**（`backend/web/main.py`）— `app.include_router()` + `set_xxx_deps()`
5. **openapi 导出**（自动）— `python scripts/export_openapi.py`
6. **orval 重生成**（自动）— `npm run orval`（需后端服务运行）

### 8.2 路由冲突检查（V2 重点）

新增任何路由前，**必须**先运行：

```bash
python scripts/list_routes.py
```

检查无冲突后再编写。已知的合并冲突：

| 冲突路由 | 解决方式 | 状态 |
|---------|---------|------|
| `/api/market_snapshot` | 合并到 `market.py`（POST） | ✅ 已修复 |
| `/api/factors/list` | 合并到 `factors.py` | ✅ 已修复 |
| `/api/scheduler/tasks` | 合并到 `factor_v2.py`（`/factor_v2/scheduler/*`） | ✅ 已修复 |
| `/api/strategies/list` | 单一来源 `analysis.py` | ⚠️ 待统一从 `registry.list_all()` 读取 |

### 8.3 新策略/因子注册（V2 自动发现）

新策略无需手动注册到 router，只要：

1. 继承 `BaseStrategy`（`strategies/base.py`）
2. 设置 `name: str` 类属性
3. 放置在 `strategies/` 目录下
4. （可选）在文件底部添加 `try: from strategies.registry import registry; registry.register(YourStrategy) except ImportError: pass`

`StrategyRegistry.auto_discover()`（`strategies/registry.py:86-119`）会在启动时自动扫描并注册。

### 8.4 因子计算实现（V2 FACTOR_REGISTRY 模式）

新因子应在 `factors/factor_lib.py` 的 `FACTOR_REGISTRY` 中注册：

```python
# factors/factor_lib.py
@dataclass
class FactorSpec:
    name: str
    category: str
    description: str
    compute: Callable[[pd.DataFrame, dict], pd.Series]  # 纯函数

FACTOR_REGISTRY: Dict[str, FactorSpec] = {
    "pe_ttm": FactorSpec(
        name="pe_ttm",
        category="基本面",
        description="滚动 PE-TTM",
        compute=compute_pe_ttm,
    ),
    # ... 29 个已注册
}
```

新因子会自动通过 `web/api/factors.py:83` `POST /factors/calculate` 暴露（无需修改 API 层）。

---

## 9. v2.3 增强：针对 V2 规划 P0/P1 问题的具体实现指南

> **本节为 v2.3 文档核验后追加**，为 V2 规划中已识别的关键问题提供"可立即复制粘贴"的代码模板。

### 9.1 D-007：tenacity 重试应用到 futu-client

**问题**：`core/futu_client.py` 0 处使用 `futu_retry`，仅依赖 `_rate_limit()` 限流。

**解决模板**（在 futu_client.py 关键方法上加装饰器）：

```python
# backend/core/futu_client.py
from core.utils.retry import futu_retry, network_retry

class FutuClient:
    @futu_retry(max_attempts=3, min_wait=1.0, max_wait=10.0)
    def get_history_kline(self, code, ...):
        # 原有逻辑保持不变
        ...

    @futu_retry(max_attempts=3)
    def get_cur_kline(self, code, ...):
        ...

    @futu_retry(max_attempts=3)
    def get_market_snapshot(self, codes):
        ...
```

**验证**：`python -m pytest tests/test_futu_retry.py -v`

### 9.2 D-006 + F-005：diskcache 接入生产

**问题**：`kline_cache`/`factor_cache`/`trade_cache` 已实例化但 0 处生产引用。

**解决模板**（在 API 模块中装饰数据获取）：

```python
# backend/web/api/factors.py
from core.utils.cache import factor_cache, kline_cache
import hashlib, json

@router.post("/calculate")
@handle_api_exceptions
async def calculate_factors(payload: dict = Body(default_factory=dict)):
    code = payload.get("code")
    factor_name = payload.get("factor")
    params = payload.get("params", {})

    # 1. 缓存 key 包含 code+factor+params
    cache_key = f"{code}:{factor_name}:{hashlib.md5(json.dumps(params, sort_keys=True).encode()).hexdigest()}"
    cached = factor_cache.get(cache_key)
    if cached:
        return api_success({"data": cached, "source": "cache"})

    # 2. 计算并写入缓存（30 天 TTL）
    result = _engine.calculate(code, factor_name, params)
    factor_cache.set(cache_key, result, expire=86400 * 30)

    return api_success({"data": result, "source": "calculated"})
```

### 9.3 B-001 + B-002：交易成本统一 + 基准对比

**问题**：`core/backtest_engine.py:23-40` `run_ma_backtest()` 走 `backtest_ma_strategy()` 绕过 `BaseStrategy.backtest()`（缺交易成本）。`core/benchmark.py` 文件不存在。

**解决模板**（新建 `core/benchmark.py` + 改造 BacktestEngine）：

```python
# backend/core/benchmark.py (新建)
class BenchmarkEngine:
    """基准对比引擎"""
    BENCHMARK_CODES = {
        "CSI300": "SH.000300",
        "CSI500": "SH.000905",
        "GEM":    "SZ.399006",
    }

    def __init__(self, futu_client_getter, cache):
        self.futu = futu_client_getter
        self.cache = cache

    def fetch_benchmark(self, code: str, start: str, end: str, kline_type: str = "K_DAY"):
        """拉取基准指数 K 线"""
        from core.utils.retry import futu_retry
        @futu_retry()
        def _fetch():
            ok, df = self.futu.get_history_kline(
                code, start=start, end=end, kline_type=kline_type, autype="none"
            )
            return df
        return _fetch()

    def calculate_alpha_metrics(self, strategy_returns: pd.Series, benchmark_returns: pd.Series):
        """计算 alpha/beta/IR/跟踪误差"""
        from risk.metrics import beta, alpha, information_ratio, tracking_error
        return {
            "beta": beta(strategy_returns, benchmark_returns),
            "alpha": alpha(strategy_returns, benchmark_returns),
            "information_ratio": information_ratio(strategy_returns, benchmark_returns),
            "tracking_error": tracking_error(strategy_returns, benchmark_returns),
        }
```

**BacktestEngine 改造**：

```python
# backend/core/backtest_engine.py
from strategies.base import BaseStrategy
from strategies.ma_strategy import MACrossStrategy  # 包装成 BaseStrategy

class BacktestEngine:
    def run_ma_backtest(self, df, fast_period=10, slow_period=30, ...):
        # 改为走 BaseStrategy 路径，统一交易成本
        strategy = MACrossStrategy(params={"fast_period": fast_period, "slow_period": slow_period, "ma_type": ma_type})
        result = strategy.backtest(df, initial_capital=self.initial_capital, code=code, name=name)
        result['code'] = code
        result['kline_type'] = kline_type
        result['strategy'] = f"MA_CROSS_{ma_type}{fast_period}_{slow_period}"
        return result
```

### 9.4 B-003 + RP-01：quantstats 集成 + HTML 报告

**问题**：`quantstats` 在 requirements.txt 中但 0 处 import。

**解决模板**（新建 `core/pnl_report.py`）：

```python
# backend/core/pnl_report.py (新建)
import quantstats as qs
import pandas as pd
from typing import Dict

class PnLReportGenerator:
    """PnL 报告生成器（基于 quantstats）"""

    def __init__(self, equity_curve: list):
        """
        Args:
            equity_curve: BaseStrategy.backtest() 返回的 equity_curve
                          格式: [{"time": "2024-01-01", "equity": 1000000}, ...]
        """
        df = pd.DataFrame(equity_curve)
        df["time"] = pd.to_datetime(df["time"])
        df = df.set_index("time")
        self.returns = df["equity"].pct_change().dropna()

    def generate_metrics(self) -> Dict:
        """生成关键指标"""
        return {
            "sharpe": float(qs.stats.sharpe(self.returns)),
            "sortino": float(qs.stats.sortino(self.returns)),
            "max_drawdown": float(qs.stats.max_drawdown(self.returns)),
            "calmar": float(qs.stats.calmar(self.returns)),
            "win_rate": float(qs.stats.win_rate(self.returns)),
            "profit_factor": float(qs.stats.profit_factor(self.returns)),
        }

    def render_html(self, output_path: str, title: str = "PnL Report"):
        """生成 HTML 报告"""
        qs.reports.html(self.returns, output=output_path, title=title)
        return output_path
```

**API 暴露**（在 `web/api/finance.py` 中新增）：

```python
# backend/web/api/finance.py
@router.get("/backtest/{code}/report")
@handle_api_exceptions
async def backtest_report(code: str, format: str = Query("json")):
    """回测 PnL 报告"""
    from core.pnl_report import PnLReportGenerator
    # ... 从 data_cache 加载 equity_curve
    generator = PnLReportGenerator(equity_curve)
    if format == "html":
        path = f"data/reports/{code}_{datetime.now().strftime('%Y%m%d')}.html"
        generator.render_html(path)
        return api_success({"report_path": path})
    return api_success(generator.generate_metrics())
```

### 9.5 R-002：风控告警联动

**问题**：`risk/risk_manager.py` 触发止损/止盈时未向 `alerts/alert_engine.py` 发送事件。

**解决模板**（在 `RiskManager.check_exit` 触发时回调）：

```python
# backend/risk/risk_manager.py
class RiskManager:
    def __init__(self, config, on_risk_event=None):
        """
        Args:
            on_risk_event: 可选回调函数，签名 (event_type, code, reason, **kwargs)
                          event_type: "stop_loss" | "take_profit" | "drawdown_exceeded"
        """
        self.on_risk_event = on_risk_event
        ...

    def check_exit(self, code, current_price, current_date, market_data):
        action, reason = self._inner_check(code, current_price, current_date, market_data)
        if action == RiskAction.CLOSE and self.on_risk_event:
            event_type = "stop_loss" if "止损" in reason else "take_profit"
            self.on_risk_event(event_type, code=code, reason=reason, current_price=current_price)
        return action, reason
```

**main.py 中绑定回调**：

```python
# backend/web/main.py
from alerts.alert_engine import AlertEngine

def on_risk_event(event_type, code, reason, **kwargs):
    # 推送 WebSocket 告警
    from web.ws import broadcast
    broadcast({
        "type": "risk_event",
        "subtype": event_type,
        "code": code,
        "reason": reason,
        **kwargs,
    })
    # 写入 alerts 表
    alert_engine.create_alert_from_risk(event_type, code, reason)

risk_manager = RiskManager(risk_config, on_risk_event=on_risk_event)
```

### 9.6 F-002：因子 IC/IR 评价（增强现有端点）

**现状**：`web/api/factors.py:140` `ic_analysis` 已存在基础实现，但缺 Rank IC / 衰减曲线。

**增强模板**：

```python
# backend/web/api/factors.py
@router.post("/factors/ic_analysis")
@handle_api_exceptions
async def ic_analysis(payload: dict = Body(default_factory=dict)):
    code = payload.get("code")
    factor_name = payload.get("factor")
    forward_days_list = payload.get("forward_days_list", [1, 2, 3, 5, 10, 20])  # 新增：多周期衰减
    method = payload.get("method", "pearson")  # 新增：pearson / rank / both

    df = _cache.get_cached_kline(code, "K_DAY")
    if df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"无数据: {code}")

    from factors import get_factor_by_name
    factor = get_factor_by_name(factor_name)
    factor_values = factor.compute(df)

    decay_curves = {}  # {forward_days: {"pearson": [...], "rank": [...]}}
    for fd in forward_days_list:
        future_returns = df["close"].pct_change(fd).shift(-fd)
        if method in ("pearson", "both"):
            pearson_ic = factor_values.corr(future_returns)
        if method in ("rank", "both"):
            from scipy.stats import spearmanr
            rank_ic, _ = spearmanr(factor_values.dropna(), future_returns.dropna())
        decay_curves[fd] = {
            "pearson": float(pearson_ic) if method in ("pearson", "both") else None,
            "rank": float(rank_ic) if method in ("rank", "both") else None,
        }

    # 计算 IR
    ic_series = factor_values.corr(df["close"].pct_change(5))
    ir = float(ic_series.mean() / ic_series.std()) if ic_series.std() > 0 else 0.0

    return api_success({
        "code": code,
        "factor": factor_name,
        "decay_curves": decay_curves,
        "ic_ir": ir,
        "ic_mean": float(ic_series.mean()),
        "ic_std": float(ic_series.std()),
    })
```

### 9.7 F-004：V2 因子前端集成

**现状**：`factor_v2.py` 17 端点已实现，portfolio/aggregation/scheduler 命名空间前端需调用。

**前端集成模板**：

```typescript
// backend/web/frontend/src/features/factor/hooks/useFactorV2Portfolio.ts
import { useQuery, useMutation } from '@tanstack/react-query';
import customInstance from '@/api/customInstance';

export const useGetPortfolios = () => useQuery({
  queryKey: ['factor-v2-portfolios'],
  queryFn: () => customInstance({ url: '/api/portfolio', method: 'GET' }),
});

export const useCreatePortfolio = () => useMutation({
  mutationFn: (data: { name: string; codes: string[]; kline_type: string }) =>
    customInstance({ url: '/api/portfolio', method: 'POST', data }),
});

export const useRunAggregation = () => useMutation({
  mutationFn: () => customInstance({ url: '/api/aggregation/run', method: 'POST' }),
});

export const useGetCacheHealth = () => useQuery({
  queryKey: ['cache-health'],
  queryFn: () => customInstance({ url: '/api/cache/health', method: 'GET' }),
  refetchInterval: 30000,  // 30s 刷新
});
```

### 9.8 I-001：调度器持久化

**问题**：自定义 TaskScheduler 任务仅存内存，重启丢失。

**解决模板**（新增 `data_cache.scheduler_tasks` 表 + 启动恢复）：

```python
# backend/core/scheduler.py
class PersistentTaskScheduler(TaskScheduler):
    """带 SQLite 持久化的调度器"""
    def __init__(self, db_path: str):
        super().__init__()
        self.db_path = db_path
        self._init_db()
        self._restore_tasks()  # 启动时恢复

    def _init_db(self):
        import sqlite3
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS scheduler_tasks (
                    task_id TEXT PRIMARY KEY,
                    task_type TEXT,
                    enabled INTEGER,
                    interval_seconds INTEGER,
                    hour INTEGER,
                    minute INTEGER,
                    last_run TIMESTAMP,
                    run_count INTEGER,
                    last_error TEXT,
                    config_json TEXT
                )
            """)

    def _persist(self, task_id: str):
        with sqlite3.connect(self.db_path) as conn:
            t = self.tasks[task_id]
            conn.execute("""
                INSERT OR REPLACE INTO scheduler_tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (task_id, t.task_type, int(t.enabled), t.interval_seconds,
                  t.hour, t.minute, t.last_run, t.run_count, t.last_error, "{}"))

    def _restore_tasks(self):
        """启动时恢复任务（仅恢复 task_type 和元数据，业务函数需在 main.py 重新注入）"""
        import sqlite3
        with sqlite3.connect(self.db_path) as conn:
            for row in conn.execute("SELECT * FROM scheduler_tasks").fetchall():
                # 记录到日志，等待 main.py 注入业务函数
                logger.info(f"待恢复任务: {row[0]} (type={row[1]})")
```

### 9.9 I-005：CI/CD 流水线

**问题**：无 `.github/workflows/`。

**解决模板**（新建 `.github/workflows/ci.yml`）：

```yaml
# .github/workflows/ci.yml
name: lianghua-ci

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]

jobs:
  backend-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install -r requirements.txt
      - run: pip install pytest pytest-asyncio httpx
      - run: python scripts/list_routes.py  # 验证端点
      - run: python scripts/export_openapi.py
      - run: pytest tests/ -x --timeout=60
      - run: pip install vulture && vulture backend/ --min-confidence 80

  frontend-build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: pnpm/action-setup@v3
        with: { version: 9 }
      - uses: actions/setup-node@v4
        with: { node-version: '20', cache: 'pnpm' }
      - run: cd backend/web/frontend && pnpm install --frozen-lockfile
      - run: cd backend/web/frontend && pnpm run typecheck
      - run: cd backend/web/frontend && pnpm run lint
      - run: cd backend/web/frontend && pnpm run build
```

### 9.10 质量基线自检脚本

在每个 PR 前运行：

```bash
# 1. 检查无 Flask 残留
grep -rn "from web.app import\|@bp.route\|flask_sock" backend/ --include="*.py" || echo "✓ No Flask residues"

# 2. 检查无手写 service
grep -rn "xxxService\|useApiQuery\|useApiMutation" backend/web/frontend/src/ --include="*.ts" --include="*.tsx" || echo "✓ No handwritten services"

# 3. 检查 Pydantic schema 同步
diff <(python scripts/export_openapi.py | jq -S .) <(cat docs/openapi-spec.json | jq -S .) || echo "⚠ OpenAPI spec drift"

# 4. 死代码检查
vulture backend/ --min-confidence 80

# 5. 一致性检查
python scripts/list_routes.py | wc -l  # 应为 115
```

---

> **本节关联**：[V2版本功能规划-v2.md §3 P0 问题列表](file:///i:/Project/lianghua/docs/API架构升级/V2版本功能规划-v2.md)
