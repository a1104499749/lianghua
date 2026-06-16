---
alwaysApply: false
description: 编写 FastAPI 后端代码、使用 Pydantic 模型、设计异步路由时生效
---

# FastAPI 开发规范（V2 - 迁移已完成）

> **适用场景**：编写 FastAPI Router、定义 Pydantic 模型、设计 API 端点
> **当前状态**：V2.0 迁移已完成，**所有 123 个端点均为 FastAPI APIRouter**，无 Flask 残留
> **本规则重点**：FastAPI/Pydantic 编码规范、依赖注入、异步处理、错误处理

## 0. 状态说明（必须先读）

```
V2.0 已完成：
  ✅ 全部 123 个端点迁移到 FastAPI APIRouter
  ✅ Pydantic v2 模型覆盖所有请求/响应
  ✅ 统一响应格式 {code, data, message} 通过 @handle_api_exceptions
  ✅ 统一依赖注入通过 set_xxx_deps(cache, client) 模块级函数
  ✅ 统一异常处理通过 @handle_api_exceptions 装饰器
  ✅ OpenAPI 3.1 spec 自动生成 → orval → TypeScript 类型
  ✅ FastAPI 原生 WebSocket 替代 flask_sock
  ✅ Uvicorn ASGI 服务器

V2.0 已禁止（违反即拒绝 merge）：
  ❌ 新增 Flask Blueprint / 路由
  ❌ @bp.route / jsonify() 兼容代码
  ❌ from web.app import（兼容层已删除）
  ❌ 旧版 jsonify 风格响应
```

---

## 1. FastAPI 应用入口

### 1.1 main.py 标准结构

```python
# backend/web/main.py

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from web.api.stats import router as stats_router
from web.api.factors import router as factors_router
# ... 其他 router

API_PREFIX = "/api"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动时注入依赖，关闭时清理"""
    # 启动时
    from core.data_cache import DataCache
    from core.futu_client import FutuClient

    cache = DataCache()
    client = FutuClient()

    # 注入依赖到所有 router
    from web.api.factors import set_factors_deps
    from web.api.finance import set_finance_deps
    # ... 其他 set_xxx_deps
    set_factors_deps(cache, client)
    set_finance_deps(cache, client)
    # ...

    yield

    # 关闭时
    await client.close()


app = FastAPI(
    title="Lianghua Quant API",
    version="2.0.0",
    description="lianghua 量化分析系统 API",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册所有 router
app.include_router(stats_router, prefix=API_PREFIX)
app.include_router(factors_router, prefix=API_PREFIX)
app.include_router(factor_v2_router, prefix=f"{API_PREFIX}/factor_v2")  # 命名空间隔离
# ... 其他 router

logger = logging.getLogger(__name__)
logger.info("FastAPI app created: all routers registered")
```

### 1.2 启动命令

```bash
# 生产模式
python start.py

# 开发模式（自动 reload）
python start.py --dev

# 或直接 uvicorn
uvicorn web.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## 2. Router 模块标准结构

### 2.1 文件位置与命名

- 路径：`backend/web/api/{module}.py`
- 命名：snake_case（如 `data_ops.py` / `trade_records.py`）

### 2.2 完整模块模板

```python
# backend/web/api/alerts.py

"""
{模块名} API 路由

功能：
- 列出/创建/删除预警规则
- 查询预警历史

对应 Pydantic 模型：{见文件内}
对应 OpenAPI 标签：alert
"""

from fastapi import APIRouter, Query, Path
from typing import Optional, List
import logging

from .api_utils import api_success, api_error, handle_api_exceptions, ApiErrorCode
from web.core.alert_engine import AlertEngine  # 业务引擎

logger = logging.getLogger(__name__)

# ===== 依赖注入（模块级状态）=====
_state: dict = {"engine": None, "cache": None}


def set_alerts_deps(cache, engine: AlertEngine | None = None) -> None:
    """由 main.py 启动时调用"""
    _state["cache"] = cache
    _state["engine"] = engine or AlertEngine(cache)


# ===== Router 定义 =====
router = APIRouter(prefix="/api/alert", tags=["alert"])


# ===== Pydantic 模型 =====
from pydantic import BaseModel, Field


class AlertCondition(BaseModel):
    """预警条件"""
    indicator: str = Field(..., description="指标名")
    operator: str = Field(..., description="比较符")
    value: float = Field(..., description="阈值")


class AlertRuleCreate(BaseModel):
    """创建预警规则请求体"""
    code: str = Field(..., description="股票代码")
    name: str = Field(..., max_length=100)
    conditions: List[AlertCondition] = Field(..., min_length=1)
    logic: str = Field("and")
    enabled: bool = Field(True)


class AlertRule(BaseModel):
    """预警规则响应"""
    id: str
    code: str
    name: str
    conditions: List[AlertCondition]
    logic: str
    enabled: bool


# ===== 路由端点 =====

@router.get("/rules", response_model=List[AlertRule])
@handle_api_exceptions
async def get_alert_rules(
    code: Optional[str] = Query(None, description="按股票代码过滤"),
):
    """获取预警规则列表"""
    engine = _state["engine"]
    rules = engine.get_rules(code)
    return api_success(rules)


@router.post("/rule", response_model=AlertRule, status_code=201)
@handle_api_exceptions
async def create_alert_rule(rule: AlertRuleCreate):
    """创建预警规则"""
    engine = _state["engine"]
    result = engine.create_rule(rule.model_dump())
    return api_success(result)


@router.delete("/rule/{rule_id}")
@handle_api_exceptions
async def delete_alert_rule(rule_id: str = Path(...)):
    """删除预警规则"""
    engine = _state["engine"]
    success = engine.delete_rule(rule_id)
    if not success:
        return api_error(ApiErrorCode.NOT_FOUND, f"Rule {rule_id} not found")
    return api_success({"deleted": True})
```

---

## 3. Pydantic 模型规范

### 3.1 基础模型

```python
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class KlineDataPoint(BaseModel):
    """K 线数据点"""
    time_key: str = Field(..., description="时间键 YYYY-MM-DD")
    open: float = Field(..., ge=0)
    high: float = Field(..., ge=0)
    low: float = Field(..., ge=0)
    close: float = Field(..., ge=0)
    volume: int = Field(..., ge=0)
    turnover: Optional[float] = Field(None, ge=0)


class KlineResponse(BaseModel):
    """K 线响应"""
    code: str
    kline_type: str
    data: List[KlineDataPoint]
    count: int
```

### 3.2 嵌套模型

```python
class FactorValue(BaseModel):
    """因子值"""
    time_key: str
    value: float
    factor_id: str


class FactorResponse(BaseModel):
    """因子响应"""
    factor_id: str
    code: str
    values: List[FactorValue]
    metadata: dict = Field(default_factory=dict)  # 嵌套 dict
```

### 3.3 枚举与字面量

```python
from enum import Enum


class KlineType(str, Enum):
    """K 线类型枚举"""
    K_1M = "K_1M"
    K_5M = "K_5M"
    K_15M = "K_15M"
    K_30M = "K_30M"
    K_60M = "K_60M"
    K_DAY = "K_DAY"
    K_WEEK = "K_WEEK"
    K_MON = "K_MON"


class KlineQuery(BaseModel):
    kline_type: KlineType = KlineType.K_DAY
    start_date: Optional[str] = None
    end_date: Optional[str] = None
```

### 3.4 验证器

```python
from pydantic import field_validator


class AlertRuleCreate(BaseModel):
    code: str
    value: float

    @field_validator("code")
    @classmethod
    def validate_code(cls, v: str) -> str:
        """验证股票代码格式"""
        if not v or "." not in v:
            raise ValueError("股票代码必须包含市场前缀，如 SH.601138")
        return v.upper()
```

### 3.5 严禁事项

- ❌ 禁止使用 `Any` 类型（破坏类型安全）
- ❌ 禁止使用未注解的 dict（如 `metadata: dict` 应改为 `metadata: Dict[str, str]`）
- ❌ 禁止跳过 `Field()` 描述（OpenAPI 文档会失真）
- ❌ 禁止在 Pydantic 模型中放业务逻辑（业务逻辑放 service 层）

---

## 4. 路由参数解析

### 4.1 Query 参数

```python
from fastapi import Query
from typing import Optional


@router.get("/kline/{code}")
@handle_api_exceptions
async def get_kline(
    code: str = Path(..., description="股票代码"),
    kline_type: str = Query("K_DAY", description="K线类型"),
    start_date: Optional[str] = Query(None, description="起始日期 YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD"),
    limit: int = Query(100, ge=1, le=1000, description="返回数量"),
):
    """获取 K 线数据"""
    return api_success({"code": code, "kline_type": kline_type})
```

### 4.2 Path 参数

```python
from fastapi import Path


@router.get("/rule/{rule_id}")
@handle_api_exceptions
async def get_rule(rule_id: str = Path(..., description="规则ID", min_length=1)):
    return api_success({"rule_id": rule_id})


@router.get("/trades/{stock_code}/{year}")
@handle_api_exceptions
async def get_yearly_trades(
    stock_code: str = Path(..., regex=r"^[A-Z]{2}\.\d{6}$"),
    year: int = Path(..., ge=2000, le=2100),
):
    return api_success({"stock_code": stock_code, "year": year})
```

### 4.3 Body 参数

```python
from fastapi import Body
from pydantic import BaseModel


class FactorCalcRequest(BaseModel):
    factor_id: str
    codes: List[str]
    params: dict = Field(default_factory=dict)


@router.post("/factors/calculate")
@handle_api_exceptions
async def calculate_factor(req: FactorCalcRequest = Body(...)):
    """计算因子"""
    return api_success({"factor_id": req.factor_id, "count": len(req.codes)})
```

### 4.4 Body 默认空 dict

```python
@router.post("/events/precompute")
@handle_api_exceptions
async def precompute_events(
    body: dict = Body(default_factory=dict, description="可选过滤参数"),
):
    """预计算事件"""
    codes = body.get("codes", [])
    return api_success({"codes": codes})
```

### 4.5 Header / Cookie / Form

```python
from fastapi import Header, Cookie, Form, File, UploadFile


@router.post("/upload")
@handle_api_exceptions
async def upload_file(
    file: UploadFile = File(..., description="上传文件"),
    note: str = Form(""),
):
    """上传文件"""
    content = await file.read()
    return api_success({"filename": file.filename, "size": len(content)})
```

---

## 5. 异步路由与同步代码包装

### 5.1 异步端点

```python
@router.get("/kline/{code}")
@handle_api_exceptions
async def get_kline(code: str):
    """异步端点"""
    # 异步 IO 操作
    result = await async_cache.get(code)
    return api_success(result)
```

### 5.2 同步代码包装为异步

```python
import asyncio
from functools import partial


@router.get("/kline/{code}")
@handle_api_exceptions
async def get_kline(code: str, kline_type: str = "K_DAY"):
    """K 线查询：包装同步 data_cache 调用"""
    cache = _state["cache"]
    # 方案 1：asyncio.to_thread（推荐）
    df = await asyncio.to_thread(cache.get_cached_kline, code, kline_type)
    return api_success(df_to_records(df))

    # 方案 2：run_in_executor
    # loop = asyncio.get_event_loop()
    # df = await loop.run_in_executor(None, cache.get_cached_kline, code, kline_type)
```

### 5.3 严禁事项

- ❌ 禁止在 async 端点中调用同步阻塞 IO（必须 `asyncio.to_thread` 包装）
- ❌ 禁止混用 sync 和 async 端点对相同业务（造成行为不一致）

---

## 6. 统一异常处理

### 6.1 @handle_api_exceptions 装饰器

所有路由函数必须用 `@handle_api_exceptions` 装饰器，自动捕获异常并返回统一响应：

```python
from .api_utils import handle_api_exceptions


@router.get("/xxx")
@handle_api_exceptions  # 必须！
async def my_endpoint():
    # 业务代码
    # 异常会被装饰器捕获并转换为统一响应
    pass
```

装饰器自动处理：
- `ValueError` → `INVALID_PARAMS` (2001)
- `KeyError` → `MISSING_REQUIRED_FIELD` (2006)
- 其他 `Exception` → `INTERNAL_ERROR` (1001)

### 6.2 业务异常显式抛出

```python
@router.get("/stocks/{code}")
@handle_api_exceptions
async def get_stock(code: str):
    cache = _state["cache"]
    stock = cache.get_stock(code)
    if not stock:
        return api_error(ApiErrorCode.STOCK_NOT_FOUND, f"股票代码 {code} 不存在")
    return api_success(stock)
```

### 6.3 HTTPException 透传

```python
from fastapi import HTTPException


@router.get("/public")
@handle_api_exceptions
async def public_endpoint():
    # FastAPI HTTPException 透传（404/422/401 等）
    raise HTTPException(status_code=404, detail="Not Found")
```

⚠️ **注意**：v2.0 已修复全局异常处理器吞掉 HTTPException 的问题。

---

## 7. 依赖注入规范

### 7.1 模块级 set_xxx_deps 函数

每个需要访问 cache / client / engine 的 router 文件都必须提供 set_xxx_deps 函数：

```python
# backend/web/api/{module}.py

_state: dict = {}


def set_{module}_deps(cache, client, engine=None) -> None:
    """由 main.py 启动时调用，注入依赖"""
    _state["cache"] = cache
    _state["client"] = client
    _state["engine"] = engine


# 在 main.py 启动时：
# from web.api.factors import set_factors_deps
# set_factors_deps(cache, futu_client)
```

### 7.2 禁止事项

- ❌ 禁止在 router 文件顶层直接 `import DataCache()` 并实例化
- ❌ 禁止在端点内创建长生命周期对象（如新建 DB 连接）
- ❌ 禁止模块级变量存放可变状态（必须通过 set_xxx_deps 注入）

### 7.3 v2.0 已修复

- `indicators.py` 依赖注入（set_cache）已修复
- `data_ops.py` 依赖注入（set_data_ops_deps）已修复
- 全部 15 个 router 的依赖均通过 set_xxx_deps 注入

---

## 8. WebSocket（FastAPI 原生）

### 8.1 端点定义

```python
# backend/web/ws.py
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import asyncio
import logging

logger = logging.getLogger(__name__)

ws_router = APIRouter()
_ws_clients: set[WebSocket] = set()
_ws_lock = asyncio.Lock()


@ws_router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 入口"""
    await websocket.accept()
    async with _ws_lock:
        _ws_clients.add(websocket)
    logger.info(f"WebSocket connected: {websocket.client}")

    try:
        while True:
            data = await websocket.receive_json()
            # 处理客户端消息（如订阅、ping/pong）
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        async with _ws_lock:
            _ws_clients.discard(websocket)
        logger.info(f"WebSocket disconnected: {websocket.client}")


async def broadcast(message: dict) -> None:
    """向所有连接广播消息"""
    async with _ws_lock:
        clients = list(_ws_clients)

    disconnected = []
    for client in clients:
        try:
            await client.send_json(message)
        except Exception as e:
            logger.warning(f"Broadcast failed: {e}")
            disconnected.append(client)

    if disconnected:
        async with _ws_lock:
            for client in disconnected:
                _ws_clients.discard(client)
```

### 8.2 注册

```python
# main.py
from web.ws import ws_router
app.include_router(ws_router)  # 不加 prefix，保持 /ws 路径
```

### 8.3 v2.0 改进

- ✅ 已用 FastAPI 原生 WebSocket 替代 flask_sock
- ✅ 客户端管理线程安全（asyncio.Lock）
- ✅ 自动清理断连客户端

---

## 9. 错误码定义

### 9.1 后端 ApiErrorCode（api_utils.py）

```python
class ApiErrorCode:
    SUCCESS = 0
    UNKNOWN = -1
    INTERNAL_ERROR = 1001
    DATABASE_ERROR = 1004
    # ... 完整列表见 api_utils.py
```

### 9.2 使用方式

```python
from .api_utils import ApiErrorCode, api_error


return api_error(ApiErrorCode.STOCK_NOT_FOUND, f"股票 {code} 不存在")
```

### 9.3 严禁事项

- ❌ 禁止用裸数字（`return api_error(3001, "...")`）
- ❌ 禁止新增错误码不同步更新前端 `types/api.ts` + `types/errorCodes.ts`

---

## 10. Pydantic v2 vs v1 注意事项

| 特性 | v1 写法（禁止） | v2 写法（必须） |
|------|----------------|----------------|
| 模型方法 | `dict()` | `model_dump()` |
| 字段定义 | `Field(...)` | `Field(...)`（兼容） |
| 验证器 | `@validator` | `@field_validator` |
| Config | `class Config: ...` | `model_config = ConfigDict(...)` |
| 必填字段 | `Optional[X] = None` | `X | None = None` |
| 字典访问 | `model.dict()` | `model.model_dump()` |
| JSON 序列化 | `model.json()` | `model.model_dump_json()` |

```python
# ✅ v2 风格
class AlertRule(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # 替代 orm_mode
    id: str
    code: str

    @field_validator("code")
    @classmethod
    def validate_code(cls, v: str) -> str:
        return v.upper()

# ❌ v1 风格（禁止使用）
class AlertRule(BaseModel):
    id: str
    code: str

    class Config:
        orm_mode = True  # v1

    @validator("code")
    def validate_code(self, v: str) -> str:
        return v.upper()  # v1
```

---

## 11. OpenAPI 文档生成

### 11.1 Swagger UI

FastAPI 自动生成 OpenAPI 3.1 规范并提供 Swagger UI：

- Swagger UI：`http://localhost:8000/docs`
- ReDoc：`http://localhost:8000/redoc`
- OpenAPI JSON：`http://localhost:8000/openapi.json`

### 11.2 文档注释（生成 description）

```python
@router.get("/kline/{code}")
@handle_api_exceptions
async def get_kline(
    code: str = Path(..., description="股票代码，如 SH.601138", example="SH.601138"),
    kline_type: str = Query("K_DAY", description="K线类型", example="K_DAY"),
):
    """
    获取 K 线数据
    
    支持周期：1分钟/5分钟/15分钟/30分钟/60分钟/日线/周线/月线
    
    返回字段：
    - data: K 线数据数组
    - count: 数据点数量
    - kline_type: 实际 K 线类型
    """
    return api_success({...})
```

### 11.3 导出 OpenAPI spec（用于 orval）

```bash
python scripts/export_openapi.py
# 生成 openapi-spec.json，供 orval 离线使用
```

---

## 12. 性能与最佳实践

### 12.1 响应模型与校验

```python
@router.get("/kline/{code}", response_model=KlineResponse)
@handle_api_exceptions
async def get_kline(code: str):
    return api_success(data_dict)  # data_dict 会被 response_model 校验
```

### 12.2 流式响应（大文件）

```python
from fastapi.responses import StreamingResponse


@router.get("/report/html")
@handle_api_exceptions
async def download_html():
    def iter_file():
        with open("report.html", "rb") as f:
            yield from f
    return StreamingResponse(iter_file(), media_type="text/html")
```

### 12.3 后台任务

```python
from fastapi import BackgroundTasks


@router.post("/backtest/{code}")
@handle_api_exceptions
async def run_backtest(
    code: str,
    background_tasks: BackgroundTasks,
):
    """提交后台回测任务"""
    background_tasks.add_task(run_backtest_task, code)
    return api_success({"code": code, "status": "queued"})
```

### 12.4 中间件

```python
# main.py
from fastapi import Request
import time

@app.middleware("http")
async def add_timing_header(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration = time.perf_counter() - start
    response.headers["X-Process-Time"] = f"{duration:.3f}"
    return response
```

---

## 13. 禁止事项总结

| 禁止 | 替代方案 |
|------|---------|
| Flask Blueprint / `@bp.route` | FastAPI `APIRouter` + `@router.{get,post,put,delete}` |
| `request.get_json()` | Pydantic `Body(...)` |
| `request.args.get()` | `Query(...)` 函数参数 |
| `jsonify(api_success(...))` | `return api_success(...)` |
| `jsonify(api_error(...))` | `return api_error(...)` |
| `@app.route(...)` | `@router.{get,post,...}(...)` |
| `flask_sock` | FastAPI 原生 `WebSocket` |
| `from web.app import` | `from web.main import` |
| `flask.Flask(__name__)` | `fastapi.FastAPI(lifespan=...)` |
| 同步阻塞 IO 直接调用 | `asyncio.to_thread` 包装 |
| 旧版 Pydantic v1 语法 | Pydantic v2 语法 |
| `@validator` | `@field_validator` |
| `model.dict()` | `model.model_dump()` |
| `Optional[X] = None` | `X | None = None` |
