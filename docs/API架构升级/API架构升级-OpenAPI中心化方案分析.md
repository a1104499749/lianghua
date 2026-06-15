## FastAPI + orval 改造方案

> **版本**: v1.0 | **日期**: 2026-06-15 | **决策**: 已确认采用 FastAPI + orval，一次性迁移，不考虑向后兼容
>
> 本文档基于项目实际代码的逐文件 grep 验证，所有端点计数均为实测值。

---

### 一、现状问题（代码验证）

#### 1.1 后端 API 实际清单

通过逐文件 `grep @xxx_bp.route` 和 `@app.route` 验证：

| 蓝图文件 | 端点数 | 说明 |
|---------|--------|------|
| `app.py` 直接定义 | 22 | 含 3 个静态页面路由 + 19 个 API |
| `indicators.py` | **1** | 仅 `/api/indicator/<code>` |
| `alerts.py` | 5 | 预警规则 CRUD + 历史 |
| `stats.py` | **14** | 统计/标注/支撑阻力/放量回测等 |
| `data_ops.py` | 13 | 数据获取/搜索/覆盖/回测 |
| `risk.py` | 5 | 风控配置/预设 |
| `factors.py` | **7** | 因子计算/IC/分层/衰减/选股 |
| `events.py` | 13 | 事件/订阅/预计算/特征 |
| `trade_records.py` | **6** | 交易记录/持仓/同步 |
| `finance.py` | **6** | 财务数据/概览/同步 |
| `factor_v2.py` | 17 | V2 因子/组合/聚合/批量 |
| `trace.py` | 6 | 数据追溯 |
| `analysis.py` | **7** | 风险仪表盘/财务看板/交易业绩（**未注册**） |
| **合计** | **122** | 实际生效 **115**（analysis_bp 未注册） |

#### 1.2 前端 Service 清单

18 个文件，其中 15 个调用 REST API（82 个函数），3 个特殊文件：

| 类型 | 文件 | 说明 |
|------|------|------|
| 需迁移 | `alertService.ts`, `backtestService.ts`, `statsService.ts`, `factorService.ts`, `indicatorService.ts`, `klineService.ts`, `evaluationService.ts`, `eventService.ts`, `subscriptionService.ts`, `analysisService.ts`, `financeService.ts`, `riskService.ts`, `tradeService.ts`, `strategyService.ts` | 14 个 REST Service → orval 生成替代 |
| 删除 | `announcementService.ts` | 后端未实现 `/api/announcement`，死代码 |
| 保留 | `apiClient.ts` | Axios 封装，orval customInstance 复用 |
| 保留 | `noteService.ts` | 纯本地 localStorage，不调用后端 |
| 重写 | `wsService.ts` | WebSocket 随后端迁移到 FastAPI WebSocket |

#### 1.3 已确认的问题

**问题 1：`analysis_bp` 未注册**。`app.py` 第 86 行 import 了 `analysis_bp`，调用了 `set_analysis_deps()`，但从未执行 `app.register_blueprint(analysis_bp)`。导致 7 个 API 全部 404，前端 `analysisService.ts` 的 6 个函数调用永远失败。

**问题 2：3 处路由冲突**。`/api/market_snapshot` 在 `app.py`（POST）和 `data_ops_bp`（GET+POST）重复定义；`/api/factors/list` 在 `factors_bp` 和 `events_bp` 重复定义；`/api/scheduler/tasks` 在 `app.py` 和 `factor_v2_bp` 重复定义。

**问题 3：`types/api.ts` 错误码与后端不一致**。`api.ts` 中 `INVALID_PARAMS = -2`，后端 `api_utils.py` 实际是 `2001`。`errorCodes.ts` 中有正确值，但旧 enum 仍是陷阱。

**问题 4：37 个后端端点前端无调用**。factor_v2 的 17 个、trace 的 6 个、analysis 的 7 个（未注册）、app.py 高级功能 7 个（anomaly/industry/multi_period/optimize 等）。

**问题 5：手写维护三重真相源**。后端路由 + 前端 types + 前端 Service 三处需要同步维护，任何遗漏都是运行时错误而非编译错误。

#### 1.4 需保留的设计

- **统一响应格式** `{code, data, message}` + `api_success()` / `api_error()` → FastAPI 迁移后保留
- **27 个错误码体系**（6 大类）→ 迁移后保留
- **`apiClient.ts` 自动解包机制** → orval 的 `customInstance` 直接复用
- **Service 分层架构** `Component → Hook → Service → apiClient` → orval hooks 替代 Service 层

---

### 二、FastAPI + orval 方案

#### 2.1 为什么是 FastAPI 而非 Flask + 装饰器

FastAPI 的 Pydantic 模型**即** OpenAPI Schema。不需要写 YAML docstring，不需要维护 spec 文件——函数签名 + 类型提示自动生成 spec。这意味着 spec 永远和代码同步，不存在"文档和代码不一致"的问题。

对比 Flask + APISpec（需要手写 docstring YAML，容易遗漏）和 Flask-RESTX（仅支持 OpenAPI 2.0，维护停滞），FastAPI 是唯一能做到 **零手动 spec 维护** 的方案。

#### 2.2 改造后的数据流

```
后端 FastAPI 路由 + Pydantic 模型
    ↓ 自动生成
/openapi.json (OpenAPI 3.1 spec)
    ↓ orval 代码生成
前端 TypeScript 类型 + React Query hooks (自动生成)
    ↓ 组件使用
useGetKline(), useCreateAlertRule() ...
```

**改造前**：后端改接口 → 手动改 types/*.ts → 手动改 Service → 祈祷没遗漏（3 处改动）
**改造后**：后端改 Pydantic 模型 → `npx orval` → 编译报错提示所有需要改的地方（1 处改动 + 编译强制）

#### 2.3 orval 对接现有 apiClient

orval 支持 `customInstance`，可以直接复用现有的 `apiClient.ts`（Axios + 自动解包 `{code, data, message}`），无需重写 HTTP 层：

```typescript
// src/api/customInstance.ts
import apiClient from './apiClient';

export const customInstance = async <T>(config: {
  url: string;
  method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH';
  params?: any;
  data?: any;
}): Promise<T> => {
  const response = await apiClient(config);
  return response as T;  // apiClient 拦截器已自动解包 code/data/message
};
```

#### 2.4 性能影响

**后端**：FastAPI (ASGI) 性能优于 Flask (WSGI)。spec 在启动时一次性生成并缓存，请求阶段零开销。

**前端**：orval 生成的 `.d.ts` 类型文件只影响编译阶段，不打包到产物。运行时与手写代码无差异。

---

### 三、迁移路线图

#### 3.1 阶段 1：FastAPI 骨架（2 天）

创建 `backend_fastapi/` 目录并行开发：

```
backend_fastapi/
├── main.py                # FastAPI 入口 + CORS + 中间件
├── middleware/
│   └── response.py        # 统一响应 {code, data, message}
├── models/                # Pydantic 模型（即 OpenAPI Schema）
│   ├── common.py          # 通用模型（ApiResponse, PaginatedResponse）
│   ├── kline.py           # K线数据模型
│   └── alert.py           # 预警模型
├── api/                   # 路由（按模块拆分）
│   └── alerts.py          # 第一个迁移模块（最小，5 个端点）
├── dependencies.py        # FastAPI 依赖注入（DataCache 等）
└── config.py              # 复用现有配置
```

验证标准：启动后访问 `http://localhost:8000/docs` 看到 Swagger UI，5 个预警 API 可测试。

#### 3.2 阶段 2：高频 API 迁移（5 天）

按前端调用频率排序迁移：

| 天 | 模块 | 端点数 | 说明 |
|---|------|--------|------|
| Day 1 | `data_ops` | 13 | K 线获取/股票搜索/数据操作 |
| Day 2 | `events` | 13 | 事件/订阅/预计算 |
| Day 3 | `factors` + `factor_v2` | 24 | 因子计算/V2 因子/组合/聚合 |
| Day 4 | `stats` | 14 | 统计/标注/数据概览 |
| Day 5 | `indicators` + `alerts` | 6 | 技术指标 + 预警 |

每个模块迁移时同步定义 Pydantic 模型，确保 `openapi.json` 完整。

#### 3.3 阶段 3：其余 API 迁移（5 天）

| 天 | 模块 | 端点数 | 说明 |
|---|------|--------|------|
| Day 1 | `risk` | 5 | 风控配置 |
| Day 2 | `trade_records` | 6 | 交易记录/持仓 |
| Day 3 | `finance` | 6 | 财务数据 |
| Day 4 | `trace` | 6 | 数据追溯 |
| Day 5 | `analysis` | 7 | 分析引擎（修复未注册问题） |

#### 3.4 阶段 4：app.py 直定义路由迁移（2 天）

19 个直接定义在 `app.py` 中的路由：

| 类别 | 端点数 | 说明 |
|------|--------|------|
| K 线数据 | 3 | `/api/kline/<code>`, `/api/kline/<code>/with_ma`, `/api/stocks` |
| 回测/优化 | 5 | `/api/backtest/*`, `/api/optimize/*` |
| 分析 | 4 | `/api/anomaly/*`, `/api/industry/*`, `/api/multi_period/*` |
| 资金流 | 1 | `/api/capital_flow/<code>` |
| 调度器 | 4 | `/api/scheduler/*` |
| 系统 | 2 | `/api/ws/status`, `/api/market_snapshot`（解决路由冲突） |

**同时解决**：3 处路由冲突（统一为单一来源）、`/api/market_snapshot` 只保留一处。

#### 3.5 阶段 5：WebSocket 迁移（2 天）

当前 `ws.py` 使用 `flask_sock`（基于 `simple-websocket` 的 Flask 扩展），迁移到 FastAPI 原生 WebSocket：

```python
# 迁移前 (flask_sock)
from flask_sock import Sock
sock = Sock(app)
@sock.route('/ws')
def websocket(ws):
    while True:
        data = ws.receive()
        ws.send(json.dumps(response))

# 迁移后 (FastAPI WebSocket)
from fastapi import WebSocket, WebSocketDisconnect
@app.websocket('/ws')
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_json()
            await websocket.send_json(response)
    except WebSocketDisconnect:
        pass
```

现有的 `broadcast_progress()`, `broadcast_anomaly()`, `broadcast_alert()` 等广播函数需从 `flask_sock` 的 send API 改为 FastAPI WebSocket 的 `send_json()`。连接管理从 `set()` + `threading.Lock()` 改为 `set()` + `asyncio.Lock()`。

#### 3.6 阶段 6：前端切换 orval（2 天）

**Day 1：配置 + 生成**

```typescript
// frontend/orval.config.ts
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

```json
// package.json scripts
{
  "generate:api": "orval --config orval.config.ts",
  "prebuild": "npm run generate:api"
}
```

**Day 2：替换 Service 层**

```typescript
// 迁移前：手写 Service + Hook
import apiClient from '../services/apiClient';
export const alertService = {
  getRules: () => apiClient.get<AlertRule[]>('/api/alert/rules'),
};
const { data } = useApiQuery(['alertRules'], () => alertService.getRules());

// 迁移后：orval 生成的 Hook（一行替代上面全部）
import { useGetAlertRules } from '../api/generated';
const { data: rules, isLoading } = useGetAlertRules();
```

替换完成后删除 14 个手写 Service 文件 + `types/api.ts` 旧错误码 enum。

#### 3.7 阶段 7：联调测试（3 天）

| 天 | 内容 |
|---|------|
| Day 1 | 后端 115 个端点逐一测试（Swagger UI + pytest + httpx） |
| Day 2 | 前端全页面功能测试（K 线/事件/因子/回测/预警/交易/统计） |
| Day 3 | WebSocket 实时推送测试 + 性能对比 + 回归测试 |

---

### 四、需要清理的项目

迁移过程中一并清理：

| 清理项 | 操作 |
|--------|------|
| `announcementService.ts` | 删除（后端未实现 `/api/announcement`） |
| `types/api.ts` 旧 `ApiErrorCode` enum | 删除（值与后端不一致，`errorCodes.ts` 才是正确的） |
| `/api/market_snapshot` 路由冲突 | 统一为单一来源 |
| `/api/factors/list` 路由冲突 | 统一为单一来源（`factors_bp` 或 `events_bp`，不能两处都有） |
| `/api/scheduler/tasks` 路由冲突 | 统一为单一来源 |
| `analysis_bp` 未注册 | 迁移到 FastAPI 后自然解决 |
| app.py 中 7 个前端无调用的 API | 评估是否保留（`anomaly/industry/multi_period/optimize` 等） |
| DashboardPanel 直接调用 apiClient | 改为使用 orval 生成的 hook |

---

### 五、迁移后文件结构

#### 5.1 后端

```
backend_fastapi/
├── main.py                # FastAPI 入口
├── middleware/
│   └── response.py        # 统一响应中间件
├── api/
│   ├── kline.py           # K 线数据 (原 app.py 直定义 + data_ops 部分)
│   ├── data_ops.py        # 数据操作 (13)
│   ├── events.py          # 事件系统 (13)
│   ├── factors.py         # 因子系统 (7 + 17 = 24，合并 v1 和 v2)
│   ├── stats.py           # 统计 (14)
│   ├── alerts.py          # 预警 (5)
│   ├── indicators.py      # 技术指标 (1)
│   ├── risk.py            # 风控 (5)
│   ├── trade.py           # 交易记录 (6)
│   ├── finance.py         # 财务 (6)
│   ├── trace.py           # 追溯 (6)
│   └── analysis.py        # 分析引擎 (7)
├── models/                # Pydantic 模型 (= OpenAPI Schema)
│   ├── common.py          # ApiResponse<T>, PaginatedResponse<T>
│   ├── kline.py           # KLineDataPoint, KLineParams
│   ├── event.py           # FactorEvent, EventSubscription
│   ├── factor.py          # FactorDefinition, FactorEvaluation
│   ├── stats.py           # StatsResponse, PriceStats, VolumeStats
│   └── ...
├── websocket.py           # WebSocket (原 ws.py)
├── dependencies.py        # FastAPI Depends (DataCache 等)
└── config.py              # 复用现有配置
```

#### 5.2 前端

```
frontend/src/
├── api/
│   ├── generated.ts       # orval 自动生成（类型 + hooks）—— 不要手动修改
│   └── customInstance.ts  # 对接 apiClient 的 mutator
├── services/
│   ├── apiClient.ts       # 保留（Axios + 自动解包）
│   ├── noteService.ts     # 保留（纯本地 localStorage）
│   └── wsService.ts       # 重写（适配新 WebSocket）
├── types/
│   ├── common.ts          # 保留（MarketType 等通用枚举）
│   ├── errorCodes.ts      # 保留（27 个错误码常量）
│   ├── drawing.ts         # 保留（绘图工具类型，与 API 无关）
│   ├── notification.ts    # 保留（通知系统类型，与 API 无关）
│   └── ...                # 删除其余 API 相关类型文件（由 generated.ts 替代）
└── ...
```

**删除的文件**（由 `api/generated.ts` 替代）：14 个 Service 文件 + `types/` 中约 15 个 API 相关类型文件。

---

### 六、CI 自动化

```yaml
# .github/workflows/api-check.yml
name: API Type Check
on: [push, pull_request]

jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Start FastAPI
        run: |
          cd backend_fastapi
          pip install -r requirements.txt
          uvicorn main:app --port 8000 &
          sleep 5
      - name: Export OpenAPI spec
        run: |
          curl -s http://localhost:8000/openapi.json > backend_fastapi/openapi.json
      - name: Generate frontend types
        run: |
          cd backend/web/frontend
          npx orval
      - name: TypeScript compile check
        run: |
          cd backend/web/frontend
          npx tsc --noEmit
```

每次 push 自动验证：后端 Pydantic 模型 → OpenAPI spec → orval 生成 → TypeScript 编译。任何不一致立即报错。

---

### 七、关键决策总结

| 决策 | 选择 | 原因 |
|------|------|------|
| 后端框架 | FastAPI | Pydantic 模型即 OpenAPI Schema，零手动 spec 维护 |
| 前端代码生成 | orval | 直接生成 React Query hooks，匹配现有技术栈（TanStack Query） |
| HTTP 客户端 | 保留 apiClient.ts (Axios) | 自动解包 `{code, data, message}` + 统一错误处理已成熟 |
| 迁移方式 | 一次性全量迁移 | 不考虑向后兼容，混合模式增加维护复杂度 |
| 并行开发目录 | `backend_fastapi/` | 开发完成后替换 `backend/web/`，保留 git 历史作为备份 |
| WebSocket | FastAPI 原生 WebSocket | 替代 flask_sock，支持 async，性能更优 |
| 统一响应 | 中间件自动包装 | 路由函数返回纯数据，中间件统一包装 `{code, data, message}` |

---

### 八、总工期

| 阶段 | 工期 | 端点数 |
|------|------|--------|
| 骨架搭建 + alerts 试点 | 2 天 | 5 |
| 高频 API (data_ops/events/factors/stats/indicators) | 5 天 | 70 |
| 其余 API (risk/trade/finance/trace/analysis) | 5 天 | 30 |
| app.py 直定义路由 + 路由冲突清理 | 2 天 | 19 |
| WebSocket 迁移 | 2 天 | - |
| 前端 orval 切换 + Service 层替换 | 2 天 | - |
| 联调测试 | 3 天 | 122 |
| **总计** | **21 天（3 周）** | **122 端点** |
