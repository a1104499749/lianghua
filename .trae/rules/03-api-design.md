---
alwaysApply: false
description: 设计、修改或新增后端 API 接口，以及修改前端 API 调用层时生效
---

# API 设计与前后端契约规范

> **适用场景**：设计新 API、修改现有 API 响应格式、新增前端 Service 函数时  
> **核心原则**：单一真相源，消除类型漂移

## 1. 当前 API 架构状态

### 1.1 统一响应格式（必须遵守）

```json
// 成功
{"code": 0, "data": { ...业务数据... }, "message": "success"}

// 错误
{"code": 2001, "message": "参数错误: 缺少 code", "data": null}
```

**关键约束**：
- `code === 0` 表示成功，其他值表示失败
- 业务数据始终在 `data` 字段中
- 前端 `apiClient.ts` 自动解包，组件直接拿到 `data` 内容

### 1.2 错误码完整列表（前后端同步）

| 错误码 | 名称 | 说明 |
|--------|------|------|
| 0 | SUCCESS | 成功 |
| -1 | UNKNOWN | 未知错误 |
| 1001 | INTERNAL_ERROR | 内部错误 |
| 1004 | DATABASE_ERROR | 数据库错误 |
| 2001 | INVALID_PARAMS | 参数缺失/无效 |
| 2002 | VALIDATION_ERROR | 数据验证失败 |
| 3001 | NOT_FOUND | 数据不存在 |
| 3002 | STOCK_NOT_FOUND | 股票不存在 |
| 4001 | BUSINESS_ERROR | 业务逻辑错误 |
| 4002 | TASK_ALREADY_RUNNING | 任务已在运行 |
| 5001 | UNAUTHORIZED | 未授权 |
| 6001 | FUTU_API_ERROR | 富途 API 错误 |
| 6002 | EXTERNAL_SERVICE_ERROR | 外部服务错误 |

⚠️ **修改此表中的任何值，必须同时更新以下文件**：
- 后端：`backend/web/api/api_utils.py`
- 前端：`backend/web/frontend/src/types/api.ts`

### 1.3 已知路由冲突（新增路由前必须检查）

| 冲突路由 | 定义位置 1 | 定义位置 2 | 建议 |
|---------|-----------|-----------|------|
| `/api/market_snapshot` | `app.py` | `data_ops.py` | 合并到 `data_ops.py` |
| `/api/factors/list` | `factors.py` | `events.py` | 合并到 `factors.py` |
| `/api/scheduler/tasks` | `app.py` | `factor_v2.py` | 合并到 `factor_v2.py` |

**新增任何路由前，先 grep 确认无冲突！**

## 2. 新增 API 的标准流程

### 步骤 1：后端定义

```python
# backend/web/api/{module}.py

@{bp}.route('/api/{module}/{endpoint}', methods=['POST'])
@handle_api_exceptions
def create_xxx():
    """创建 XXX
    
    支持参数:
      - name: 名称 (string, 必填)
      - config: 配置 (object, 可选)
    
    返回:
      - data: 创建的实体对象
    """
    data = request.get_json(silent=True) or {}
    name = data.get('name')
    if not name:
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "Missing name"))
    
    # 业务逻辑
    result = _engine.create(name, data.get('config'))
    return jsonify(api_success(result))
```

### 步骤 2：前端类型定义

```typescript
// backend/web/frontend/src/types/{module}.ts

/** 创建请求 */
export interface CreateXxxRequest {
  name: string;
  config?: Record<string, unknown>;
}

/** 创建响应 */
export interface XxxEntity {
  id: string;
  name: string;
  config?: Record<string, unknown>;
  created_at?: string;
}
```

### 步骤 3：前端 Service 函数

```typescript
// backend/web/frontend/src/services/{module}Service.ts

export const xxxService = {
  createItem: (req: CreateXxxRequest): Promise<XxxEntity> =>
    apiClient.post('/api/{module}/xxx', req),
};
```

### 步骤 4：使用方调用

```typescript
// Component / Hook 中
const handleCreate = async () => {
  const result = await xxxService.createItem({ name: 'test' });
  // result 直接是 XxxEntity 类型（apiClient 自动解包）
};
```

## 3. 修改现有 API 的标准流程

当后端 API 的响应结构发生变化时：

1. ✅ 修改后端 Pydantic 模型 / 返回数据组装
2. ✅ 修改前端 `types/{module}.ts` 对应的接口定义
3. ✅ 检查所有使用该类型的组件是否需要调整
4. ⚠️ 如果涉及错误码变更，同步更新 `api_utils.py` 和 `types/api.ts`

## 4. 未来目标：FastAPI + orval 自动化

### 4.1 目标架构

```
后端 FastAPI (Pydantic 模型)
    ↓ 自动生成 OpenAPI spec (/openapi.json)
orval 读取 spec
    ↓ 自动生成 TypeScript 代码
前端 src/api/generated.ts (types + React Query Hooks)
```

### 4.2 新代码编写建议（面向未来迁移）

**Pydantic 风格的类型注释（即使当前用 Flask）**：

```python
# 当前 Flask 代码也可以写类型提示，为迁移做准备
def get_kline(code: str, ktype: str = "K_DAY") -> dict:
    """获取K线数据
    
    Args:
        code: 股票代码
        ktype: K线类型
        
    Returns:
        统一响应格式 {code, data, message}
    """
    ...

# 或直接用 TypedDict / dataclass 描述数据结构
from dataclasses import dataclass

@dataclass
class KLineDataPoint:
    time_key: str
    open: float
    high: float
    low: float
    close: float
    volume: int
```

**前端 Service 层保持简单**（方便未来替换为 orval Hooks）：

```typescript
// 保持当前手写风格，但注意：
// 1. 类型从 types/ 导入（不内联）
// 2. URL 使用字符串常量或集中管理
// 3. 不在 Service 中做复杂的数据转换
```

## 5. WebSocket 推送规范

### 5.1 进度推送消息格式

```json
{
  "task_id": "fetch_single",
  "progress": 50,
  "current": 3,
  "total": 6,
  "detail": "正在获取 002475 的 日线数据...",
  "status": "running"  // running | done | error | cancelled
}
```

### 5.2 其他推送类型

```json
// 异常检测推送
{"type": "anomaly", "code": "002475", "anomaly_type": "volume_spike", ...}

// 回测结果推送
{"type": "backtest_result", "code": "002415", "result": {...}}

// 预警触发推送
{"type": "alert", "rule_id": "...", "rule_name": "...", ...}
```

## 6. 禁止事项

- ❌ 禁止返回非 `{code, data, message}` 格式的 JSON
- ❌ 禁止在前端硬编码后端可能变的字段名
- ❌ 禁止新增不经过 `api_utils.py` 的错误码
- ❌ 禁止在 GET 请求体中传递敏感数据
- ❌ 禁止忽略已知的路由冲突问题（修复后再新增）
- ❌ 禁止只改后端不改前端类型（或反之）
