---
alwaysApply: false
description: 设计、修改或新增后端 API 接口，以及修改前端 API 调用层时生效
---

# API 设计与前后端契约规范（V2 - FastAPI + orval）

> **适用场景**：设计新 API、修改现有 API 响应格式、前后端契约变更时
> **核心原则**：单一真相源（OpenAPI 3.1 spec）→ orval 自动生成 → 前端代码零手写
> **当前架构状态**：V2.0 迁移完成，**123 个端点全部 FastAPI Router 化**，前端 18 个 orval hook 覆盖

## 1. 当前 API 架构状态

### 1.1 统一响应格式（不可违反）

```json
// 成功
{"code": 0, "data": { ...业务数据... }, "message": "success"}

// 错误
{"code": 3001, "message": "资源不存在", "data": null}
```

**关键约束**：
- `code === 0` 表示成功，其他值表示失败
- 业务数据始终在 `data` 字段中
- 前端 `apiClient.ts` 自动解包，orval hook 直接拿到 `data` 内容
- **错误响应必须包含 `data: null` 字段**（不可省略，修复历史 bug）

**后端实现**：
```python
# backend/web/api/api_utils.py
def api_success(data: Any) -> dict:
    return {"code": 0, "data": data, "message": "success"}

def api_error(code: int, message: str, data: Any = None) -> dict:
    return {"code": code, "data": data, "message": message}
```

### 1.2 错误码完整列表（前后端必须一致）

| 错误码 | 名称 | 说明 | 同步状态 |
|--------|------|------|---------|
| 0 | SUCCESS | 成功 | ✅ |
| -1 | UNKNOWN | 未知错误（保留） | ✅ |
| 1001 | INTERNAL_ERROR | 内部错误 | ✅ |
| 1004 | DATABASE_ERROR | 数据库错误 | ✅ |
| 2001 | INVALID_PARAMS | 参数缺失/无效 | ✅ |
| 2002 | VALIDATION_ERROR | 数据验证失败 | ✅ |
| 3001 | NOT_FOUND | 数据不存在 | ✅ |
| 3002 | STOCK_NOT_FOUND | 股票不存在 | ✅ |
| 4001 | BUSINESS_ERROR | 业务逻辑错误 | ✅ |
| 4002 | TASK_ALREADY_RUNNING | 任务已在运行 | ✅ |
| 5001 | UNAUTHORIZED | 未授权 | ✅ |
| 6001 | FUTU_API_ERROR | 富途 API 错误 | ✅ |
| 6002 | EXTERNAL_SERVICE_ERROR | 外部服务错误 | ✅ |

⚠️ **修改此表中的任何值，必须同时更新以下文件**：
- 后端：`backend/web/api/api_utils.py`（`ApiErrorCode` 枚举）
- 前端：`backend/web/frontend/src/types/api.ts`（前端 enum）
- 前端：`backend/web/frontend/src/types/errorCodes.ts`（错误码 → 中文消息映射）

**v2.0 已修复**：前端 `ApiErrorCode` 枚举值与后端完全一致（不再存在旧版值）。

### 1.3 路由前缀规范

```
/api/                 → 全局 API 前缀
/api/factor_v2/*      → factor_v2.py（17 端点）
/api/factor_v2/portfolio/*  → 子路由（命名空间隔离）
/api/alert/*          → alerts.py
/api/finance/*        → finance.py
/api/stats/*          → stats.py + annotations
/api/risk/*           → risk.py
/api/analysis/*       → analysis.py（部分端点跨模块）
/api/factors/*        → factors.py（基础因子 API）
/api/events/*         → events.py
```

详见 [docs/api-inventory.md](file:///i:/Project/lianghua/docs/api-inventory.md)（123 端点全清单）。

### 1.4 已修复的路由冲突（v2.0 已清理）

| 冲突路由 | 修复方式 | 状态 |
|---------|---------|------|
| `/api/market_snapshot` | 统一在 `data_ops.py` | ✅ 已解决 |
| `/api/factors/list` | 统一在 `factors.py` | ✅ 已解决 |
| `/api/scheduler/tasks` | 统一在 `scheduler.py`（v2.0 新独立 router） | ✅ 已解决 |
| `/api/stocks` 重复定义 | 清理至 `market.py` | ✅ 已解决 |
| `/api/cache/health` | 统一在 `trace.py` | ✅ 已解决 |

> **新增任何路由前，先 `grep -r "@router.{get,post,put,delete}" backend/web/api/` 确认无冲突。**

### 1.5 依赖注入（set_xxx_deps）规范

所有需要访问 cache / client / engine 的 router 文件必须在 `main.py` 启动时通过 `set_xxx_deps(...)` 注入依赖：

```python
# backend/web/api/{module}.py
def set_module_deps(cache: DataCache, client: FutuClient | None = None) -> None:
    """由 main.py 在启动时调用，注入依赖"""
    _state["cache"] = cache
    _state["client"] = client

# backend/web/main.py
from web.api.module import set_module_deps
set_module_deps(cache, futu_client)
```

**禁止**：在 router 文件顶层 `import DataCache` 并直接实例化（破坏可测试性）。

**v2.0 已修复**：`indicators.py` / `data_ops.py` 等模块的 `set_cache` / `set_data_ops_deps` 缺失已修复。

---

## 2. 新增 API 的标准流程（FastAPI + Pydantic + orval）

### 步骤 1：定义 Pydantic 模型

```python
# backend/web/api/{module}.py

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class AlertCondition(BaseModel):
    """预警条件"""
    indicator: str = Field(..., description="指标名")
    operator: str = Field(..., description="比较符")
    value: float = Field(..., description="阈值")

class AlertRuleCreate(BaseModel):
    """创建预警规则请求体"""
    code: str = Field(..., description="股票代码")
    name: str = Field(..., max_length=100, description="规则名")
    period: str = Field("1d", description="周期")
    conditions: List[AlertCondition] = Field(..., min_length=1)
    logic: str = Field("and", description="组合逻辑")
    enabled: bool = Field(True)

class AlertRule(BaseModel):
    """预警规则响应"""
    id: str
    code: str
    name: str
    period: str
    conditions: List[AlertCondition]
    logic: str
    enabled: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
```

### 步骤 2：定义 FastAPI Router 端点

```python
# backend/web/api/{module}.py

from fastapi import APIRouter, Query, Path
from .api_utils import api_success, api_error, handle_api_exceptions, ApiErrorCode

router = APIRouter(prefix="/api/alert", tags=["alert"])


@router.get("/rules", response_model=List[AlertRule])
@handle_api_exceptions
async def get_alert_rules(
    code: Optional[str] = Query(None, description="按股票代码过滤"),
):
    """获取预警规则列表
    
    支持查询参数:
      - code: 股票代码（可选）
    """
    engine = _state["engine"]
    rules = engine.get_rules(code)
    return api_success(rules)


@router.post("/rule", response_model=AlertRule, status_code=201)
@handle_api_exceptions
async def create_alert_rule(rule: AlertRuleCreate):
    """创建预警规则
    
    - FastAPI 自动校验请求体（基于 AlertRuleCreate）
    - 缺少必填字段自动返回 422 Validation Error
    """
    engine = _state["engine"]
    result = engine.create_rule(rule.model_dump())
    return api_success(result)


@router.delete("/rule/{rule_id}")
@handle_api_exceptions
async def delete_alert_rule(rule_id: str = Path(..., description="规则ID")):
    """删除预警规则"""
    engine = _state["engine"]
    success = engine.delete_rule(rule_id)
    if not success:
        return api_error(ApiErrorCode.NOT_FOUND, f"Rule {rule_id} not found")
    return api_success({"deleted": True})
```

### 步骤 3：注册到 main.py

```python
# backend/web/main.py

from web.api.alerts import router as alerts_router
app.include_router(alerts_router, prefix="/api")  # 已在 v2.0 完成
```

### 步骤 4：触发 orval 重新生成

```bash
# 启动后端（开发模式自动重新生成 OpenAPI）
python start.py --dev

# 或手动导出 OpenAPI spec
python scripts/export_openapi.py

# 前端重新生成 hooks
cd backend/web/frontend
npm run orval
```

### 步骤 5：前端使用

```typescript
// ✅ 直接使用 orval 生成的 hook
import { useGetAlertRulesApiAlertRulesGet, useCreateAlertRuleApiAlertRulePost } from '@/api/generated';

export const AlertPanel: React.FC<{ code?: string }> = ({ code }) => {
  const { data, isLoading } = useGetAlertRulesApiAlertRulesGet(
    { code },
    { query: { enabled: !!code } }
  );
  const { mutate: createRule } = useCreateAlertRuleApiAlertRulePost();

  // ...
};
```

---

## 3. 修改现有 API 的标准流程

### 3.1 响应结构变化

当后端 Pydantic schema 变更时：

1. ✅ 修改 Pydantic 模型（`backend/web/api/{module}.py`）
2. ✅ 启动后端 → orval 自动重新生成 `frontend/src/api/generated.ts`
3. ✅ 检查所有使用该类型的组件，TypeScript 编译会标出破坏性变更
4. ⚠️ 如果涉及错误码变更，同步更新 `api_utils.py` + `types/api.ts` + `types/errorCodes.ts`

### 3.2 端点路径变化（破坏性变更）

1. ❌ **禁止**修改已有端点路径（破坏前端调用）
2. ✅ **正确做法**：保留旧端点，添加新版本路径（`/api/v2/xxx`）
3. ✅ 在 v3 迭代时可统一清理废弃端点

### 3.3 新增可选字段（兼容性变更）

```python
# ✅ 后端新增可选字段 - 前端无需任何修改
class AlertRule(BaseModel):
    id: str
    code: str
    # 新增字段（可选，不破坏前端）
    description: Optional[str] = None
    tags: Optional[List[str]] = None
```

---

## 4. orval 配置与生成

### 4.1 orval.config.ts

```typescript
// backend/web/frontend/orval.config.ts
import { defineConfig } from 'orval';

export default defineConfig({
  lianghua: {
    input: {
      target: 'http://localhost:8000/openapi.json',
    },
    output: {
      target: 'src/api/generated.ts',
      client: 'react-query',
      mode: 'single',
      prettier: true,
      clean: true,
      override: {
        mutator: {
          path: 'src/api/customInstance.ts',
          name: 'customInstance',
        },
      },
    },
  },
});
```

### 4.2 customInstance.ts（对接 apiClient）

```typescript
// src/api/customInstance.ts
import apiClient from '@/services/apiClient';
import type { AxiosRequestConfig } from 'axios';

export const customInstance = async <T>(config: {
  url: string;
  method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH';
  params?: any;
  data?: any;
  headers?: any;
}): Promise<T> => {
  const response = await apiClient({
    url: config.url,
    method: config.method,
    params: config.params,
    data: config.data,
    headers: config.headers,
  } as AxiosRequestConfig);
  return response as T;  // apiClient 已自动解包 {code, data, message}
};
```

### 4.3 生成命令与 CI 集成

```bash
# 手动重新生成
cd backend/web/frontend
npm run orval

# diff 检查（CI 中使用）
npm run orval --diff

# 类型同步验证
npm run typecheck
```

---

## 5. WebSocket 推送规范

### 5.1 后端 WebSocket 端点

```python
# backend/web/ws.py
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

ws_router = APIRouter()
_ws_clients: set[WebSocket] = set()

@ws_router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    _ws_clients.add(websocket)
    try:
        while True:
            data = await websocket.receive_json()
            # 处理客户端消息
    except WebSocketDisconnect:
        _ws_clients.discard(websocket)

async def broadcast(message: dict) -> None:
    """向所有连接广播消息"""
    for client in list(_ws_clients):
        try:
            await client.send_json(message)
        except Exception:
            _ws_clients.discard(client)
```

### 5.2 推送消息格式

```json
// 进度推送
{
  "task_id": "fetch_single",
  "progress": 50,
  "current": 3,
  "total": 6,
  "detail": "正在获取 002475 的 日线数据...",
  "status": "running"
}

// 异常检测
{"type": "anomaly", "code": "002475", "anomaly_type": "volume_spike"}

// 回测结果
{"type": "backtest_result", "code": "002415", "result": {...}}

// 预警触发
{"type": "signal_alert", "rule_id": "...", "rule_name": "...", ...}
```

### 5.3 前端 WebSocket 客户端

`src/services/wsService.ts`（已统一封装重连 / 消息分发 / 指数退避）。

---

## 6. 前后端契约一致性检查清单

每个端点新增/修改后，确认：

- [ ] 后端 Pydantic 模型覆盖所有请求/响应字段
- [ ] Swagger UI (`/docs`) 能正确展示该端点
- [ ] `/openapi.json` 可正常访问
- [ ] orval 重新生成成功（`npm run orval`）
- [ ] 前端 TypeScript 编译通过（`npm run typecheck`）
- [ ] 无路由冲突（`grep -r "@router" backend/web/api/`）
- [ ] 端点路径含正确前缀（`/api/xxx`）
- [ ] POST 端点 body 参数有 `Body()` 注解（仅在 `default_factory=dict` 时）
- [ ] 错误响应含 `data: null` 字段
- [ ] 错误码使用 `ApiErrorCode` 枚举（不用裸数字）
- [ ] 单元测试覆盖（`tests/test_api_*.py`）

---

## 7. 禁止事项

### 7.1 后端禁止

- ❌ 禁止新增 Flask 路由或 Blueprint（项目已迁移到 FastAPI）
- ❌ 禁止返回非 `{code, data, message}` 格式的 JSON
- ❌ 禁止新增不经过 `api_utils.py` 的错误码
- ❌ 禁止在 GET 请求体中传递敏感数据
- ❌ 禁止在 router 文件顶层直接 `import DataCache()` 并实例化
- ❌ 禁止忽略已知的路由冲突（修复后再新增）
- ❌ 禁止 `from web.app import`（已删除兼容层，统一 `from web.main import`）
- ❌ 禁止用旧版 `api_error()` 不含 `data` 字段

### 7.2 前端禁止

- ❌ 禁止手写 `xxxService.ts`（已全部 orval 化）
- ❌ 禁止手动解析 `{code, data, message}` 格式（apiClient 已自动解包）
- ❌ 禁止在前端硬编码后端可能变的字段名
- ❌ 禁止只改后端不改前端类型（或反之）
- ❌ 禁止在 `api/generated.ts` 手写代码（orval 重新生成会覆盖）

### 7.3 一致性禁止

- ❌ 禁止后端改了 Pydantic 字段名但前端未触发 `npm run orval`
- ❌ 禁止新增错误码不同步更新 `api.ts` / `errorCodes.ts`
- ❌ 禁止同一端点存在两个实现（如 `data_ops.market_snapshot` 和 `market.market_snapshot`）

---

## 8. 开发流程速查

### 8.1 新增端点（5 步）

1. 写 Pydantic 模型 + Router 函数（`backend/web/api/{module}.py`）
2. 注册到 `main.py`（如尚未注册）
3. 启动 `python start.py --dev` → 自动生成 OpenAPI
4. `cd backend/web/frontend && npm run orval` → 生成 hook
5. 前端组件中 `import { useXxxApiXxx }` 使用

### 8.2 修改字段（非破坏性）

1. 改 Pydantic 模型（加 Optional 字段或扩展枚举）
2. 启动后端 → `npm run orval`
3. TypeScript 编译检查（`npm run typecheck`）
4. 单元测试更新（`tests/test_api_*.py`）

### 8.3 修改字段（破坏性）

1. 改 Pydantic 模型（重命名字段、修改类型）
2. 启动后端 → `npm run orval`
3. **修复所有 TypeScript 编译错误**（grep 找出所有使用位置）
4. 更新单元测试
5. 前后端联合验证（`pytest tests/` + `npm run build`）
