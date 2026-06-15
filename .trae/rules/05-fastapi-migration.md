---
alwaysApply: false
description: 进行 FastAPI 迁移、编写 FastAPI 代码、或使用 Pydantic 模型时生效
---

# FastAPI 迁移开发规范

> **适用场景**：从 Flask 迁移到 FastAPI、新增 FastAPI 路由、定义 Pydantic 模型时生效  
> **参考文档**：`|docs/API_ARCHITECTURE_ANALYSIS.md|`

## 1. 迁移目标架构

```
当前（Flask）:              迁移后（FastAPI）:
┌──────────────┐           ┌──────────────────┐
│ Flask 路由    │           │ FastAPI 路由       │
│ 手动参数解析  │   ──→     │ Pydantic 自动校验  │
│ api_success() │           │ response_model    │
│ jsonify()    │           │ 自动 JSON 序列化   │
└──────────────┘           └────────┬─────────┘
                                    ↓ orval
                          ┌──────────────────┐
                          │ TypeScript 类型   │
                          │ React Query Hooks│
                          │ (自动生成)        │
                          └──────────────────┘
```

## 2. FastAPI 代码模板

### 2.1 应用入口

```python
# backend_fastapi/main.py
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from .middleware.response import ResponseMiddleware

app = FastAPI(
    title="Lianghua Quant API",
    version="2.0.0",
    description="lianghua 量化分析系统 API (FastAPI)",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 统一响应中间件
app.add_middleware(ResponseMiddleware)

# 注册路由
from .api import alerts, data_ops, events, factors, ...
app.include_router(alerts.router, prefix="/api", tags=["alerts"])
app.include_router(data_ops.router, prefix="/api", tags=["data_ops"])
```

### 2.2 统一响应中间件（保留 {code, data, message}）

```python
# backend_fastapi/middleware/response.py
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
import json

class ResponseMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        
        if hasattr(response, 'body') and isinstance(getattr(response, 'body', None), dict):
            body = getattr(response, 'body')
            if "code" in body and "data" in body:
                return response  # 已是统一格式
            
            # 包装非统一格式响应
            return JSONResponse({
                "code": 0,
                "data": body,
                "message": "success"
            })
        
        return response
```

### 2.3 Pydantic 模型定义

```python
# backend_fastapi/models/alert.py
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class AlertCondition(BaseModel):
    """预警条件"""
    indicator: str
    operator: str  # '>', '<', '>=', '<=', '==', 'cross_above', 'cross_below'
    value: float

class AlertRule(BaseModel):
    """预警规则"""
    id: Optional[str] = None
    code: str
    name: str
    period: str
    conditions: list[AlertCondition]
    logic: str  # 'and' | 'or'
    enabled: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

class AlertRuleCreate(BaseModel):
    """创建预警规则请求体"""
    code: str
    name: str
    period: str
    conditions: list[AlertCondition]
    logic: str
    enabled: bool

class ApiResponse(BaseModel):
    """统一 API 响应包装"""
    code: int = 0
    data: dict | list | None
    message: str = "success"
```

### 2.4 路由定义

```python
# backend_fastapi/api/alerts.py
from fastapi import APIRouter, Query, HTTPException
from ..models.alert import AlertRule, AlertRuleCreate, ApiResponse

router = APIRouter()

@router.get("/alert/rules")
async def get_alert_rules(code: str | None = Query(None)):
    """获取预警规则列表
    
    Args:
        code: 可选，按股票代码过滤
    """
    engine = _get_engine()
    rules = engine.get_rules(code)
    return {"code": 0, "data": {"rules": rules}, "message": "success"}

@router.post("/alert/rule")
async def create_alert_rule(rule: AlertRuleCreate):
    """创建预警规则
    
    - FastAPI 自动校验请求体（基于 AlertRuleCreate 的字段定义）
    - 缺少必填字段会自动返回 422 Validation Error
    """
    engine = _get_engine()
    result = engine.create_rule(rule.model_dump())
    
    if 'error' in result:
        raise HTTPException(status_code=400, detail=result['error'])
    
    return {"code": 0, "data": result, "message": "success"}
```

## 3. Flask → FastAPI 对照表

| 场景 | Flask 写法 | FastAPI 写法 |
|------|-----------|-------------|
| 定义路由 | `@bp.route('/path', methods=['POST'])` | `@router.post('/path')` |
| 获取路径参数 | `request.view_args.get('id')` | 函数参数 `def get(id: str)` |
| 获取查询参数 | `request.args.get('name')` | 函数参数 + Query `def search(name: str \| None = Query(None))` |
| 获取请求体 | `request.get_json()` | 函数参数 `def create(item: ItemCreate)` |
| 参数校验 | 手动 if-else | Pydantic 模型自动校验 |
| 返回 JSON | `jsonify(api_success(data))` | `return {"code": 0, "data": data}` |
| 错误返回 | `jsonify(api_error(code, msg))` | `raise HTTPException(status_code=400, detail=msg)` |
| 异步路由 | 需额外配置 | 原生 `async def` |

## 4. 异步改造规范

### 4.1 同步调用包装为异步

```python
import asyncio

# ✅ 方案1：asyncio.to_thread（快速方案）
@router.get("/kline/{code}")
async def get_kline(code: str, ktype: str = "K_DAY"):
    df = await asyncio.to_thread(
        _cache.get_cached_kline, code, ktype
    )
    return {"code": 0, "data": df_to_dict(df)}

# ✅ 方案2：逐步迁移到原生异步库（长期方案）
# 将 futu_client 改为支持 async/await 的版本
```

### 4.2 WebSocket 迁移

```python
# 当前 Flask-Sock 版本
# from flask_sock import Sock; sock = Sock(app)
# @sock.route('/ws'); def websocket(ws): ws.receive(); ws.send()

# FastAPI 版本
from fastapi import WebSocket, WebSocketDisconnect

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_json()
            # 处理消息
            await websocket.send_json(response)
    except WebSocketDisconnect:
        pass
```

## 5. orval 配置（前端对接）

### 5.1 orval.config.ts

```typescript
import { defineConfig } from 'orval';

export default defineConfig({
  lianghua: {
    input: {
      // 开发期指向运行中的服务器
      target: 'http://localhost:8000/openapi.json',
      // 或本地导出的 spec 文件
      // target: '../../backend_fastapi/openapi.json',
    },
    output: {
      target: 'src/api/generated.ts',
      client: 'react-query',
      mode: 'single',
      prettier: true,
      
      override: {
        mutator: {
          path: 'src/api/customInstance.ts',  // 对接现有 apiClient
          name: 'customInstance',
        },
      },
    },
  },
});
```

### 5.2 customInstance.ts（保留现有 apiClient）

```typescript
// src/api/customInstance.ts
import apiClient from './apiClient';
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
  
  // apiClient 已自动解包 {code, data, message}
  return response as T;
};
```

## 6. 迁移检查清单

每个模块迁移完成后确认：

- [ ] 所有端点返回 `{code, data, message}` 格式
- [ ] Pydantic 模型覆盖所有请求/响应结构
- [ ] Swagger UI (`/docs`) 能正确展示该模块的所有接口
- [ ] `/openapi.json` 可正常访问
- [ ] 前端 Service 层可正确调用新端点
- [ ] WebSocket 推送功能正常
- [ ] 无路由冲突
