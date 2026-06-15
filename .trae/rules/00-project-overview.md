---
alwaysApply: true
---

# lianghua量化分析系统 - 项目总览与核心规则

> **本规则始终生效**。处理本项目的任何开发任务时，必须严格遵循以下流程。参考 `|docs\API_ARCHITECTURE_ANALYSIS.md|` 获取完整架构分析。

## 1. 项目定位

lianghua 量化分析系统是一个基于富途 OpenAPI 的模块化量化分析平台，支持多策略回测、参数优化、异常检测、因子系统、行业联动分析，Web 实时可视化。

## 2. 技术栈

| 层级 | 技术 | 关键文件 |
|------|------|----------|
| 后端框架 | Flask（当前）/ FastAPI（迁移目标） | `backend/web/app.py` |
| 前端框架 | React 18 + TypeScript + Vite | `backend/web/frontend/src/` |
| HTTP 客户端 | Axios（统一拦截器自动解包） | `frontend/src/services/apiClient.ts` |
| 状态管理 | Zustand + React Query | `frontend/src/stores/`, hooks |
| UI 组件库 | MUI + Emotion | `frontend/src/components/` |
| 图表库 | Chart.js + Lightweight Charts | - |
| WebSocket | Flask-Sock / FastAPI WebSocket | `backend/web/ws.py` |
| 数据库 | SQLite（data_cache.py） | `data/quant_cache.db` |
| 数据源 | 富途 OpenD（行情数据） | - |

## 3. 目录结构关键约定

```
lianghua/
├── backend/
│   ├── web/
│   │   ├── app.py              # Flask 应用入口，蓝图注册
│   │   ├── api/                # API 蓝图（按模块拆分）
│   │   │   ├── api_utils.py    # 统一响应格式 {code, data, message} + 错误码
│   │   │   ├── data_ops.py     # 数据操作 API
│   │   │   ├── events.py       # 事件 API
│   │   │   ├── factors.py      # 因子 API
│   │   │   └── ...
│   │   ├── frontend/           # React 前端代码（Vite 项目）
│   │   └── ws.py               # WebSocket 实时推送
│   ├── core/                   # 核心引擎层
│   ├── strategies/             # 策略层（可插拔）
│   ├── detectors/              # 异常检测层
│   ├── factors/                # 因子系统层
│   ├── risk/                   # 风险管理层
│   └── alerts/                 # 预警系统层
├── data/                       # 运行时数据目录
├── docs/                       # 项目文档
└── start.py                    # 统一启动入口
```

## 4. 核心架构约束

### 4.1 统一响应格式（不可违反）

所有后端 API 必须遵循以下响应格式：

```python
# 成功响应
{"code": 0, "data": {...}, "message": "success"}

# 错误响应
{"code": 3001, "message": "资源不存在", "data": null}
```

- 使用 `api_success(data)` 和 `api_error(code, message)` 辅助函数
- 定义位置：`backend/web/api/api_utils.py`
- 前端 `apiClient.ts` 自动解包 `{code, data, message}` 格式

### 4.2 错误码体系（前后端必须一致）

```python
# 成功: 0
# 系统级 (1xxx): UNKNOWN=1001, INTERNAL_ERROR=1002, DATABASE_ERROR=1004
# 参数错误 (2xxx): INVALID_PARAMS=2001, VALIDATION_ERROR=2002
# 数据不存在 (3xxx): NOT_FOUND=3001, STOCK_NOT_FOUND=3002
# 业务逻辑 (4xxx): BUSINESS_ERROR=4001, TASK_ALREADY_RUNNING=4002
# 权限 (5xxx): UNAUTHORIZED=5001
# 外部服务 (6xxx): FUTU_API_ERROR=6001, EXTERNAL_SERVICE_ERROR=6002
```

⚠️ **注意**：前端 `types/api.ts` 中的 `ApiErrorCode` 枚举值必须与后端完全一致。当前存在不一致问题（前端用了旧版值），修复中。

### 4.3 蓝图路由前缀规范

所有 API 路由使用 `/api/` 前缀，按模块分子路径：

```
/api/alert/rules          → alerts.py
/api/fetch_stock          → data_ops.py
/api/events               → events.py
/api/factors/*            → factors.py + factor_v2.py
/api/kline/{code}         → app.py（直定义）
/api/backtest/*            → app.py（直定义）
/api/stats/*              → stats.py
/api/risk/*               → risk.py
/api/trade/*              → trade_records.py
/api/finance/*            → finance.py
/api/trace/*              → trace.py
/api/analysis/*           → analysis.py
```

### 4.4 已知架构问题（开发时需注意）

- ❌ `/api/market_snapshot` 在 `app.py` 和 `data_ops_bp` 中重复定义（路由冲突）
- ❌ `/api/factors/list` 在 `factors_bp` 和 `events_bp` 中重复定义（路由冲突）
- ❌ `analysis_bp` 已 import 但未 register_blueprint（前端调用全部 404）
- ⚠️ 37 个后端端点在前端无对应 Service 函数

## 5. 未来迁移方向：FastAPI + orval

项目计划从 Flask 迁移到 FastAPI，并引入 orval 自动生成前端类型和 API 客户端。详细方案见 `|docs/API_ARCHITECTURE_ANALYSIS.md|`。

**迁移阶段的新代码要求**：
- 新增 API 优先使用 Pydantic 模型定义请求/响应结构
- 前端新 Service 优先考虑未来对接 orval 生成的 Hooks
- 保持向后兼容的统一响应格式 `{code, data, message}`
