---
alwaysApply: true
---

# lianghua量化分析系统 - 项目总览与核心规则

> **本规则始终生效**。处理本项目的任何开发任务时，必须严格遵循以下流程。参考 `|docs\API_ARCHITECTURE_ANALYSIS.md|` 获取完整架构分析。

## 1. 项目定位

lianghua量化分析系统是一个基于富途 OpenAPI 的模块化量化分析平台，支持多策略回测、参数优化、异常检测、因子系统、行业联动分析，Web 实时可视化。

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

### 4.4 已知架构约束（开发时需注意）

> 本节列出的"问题"已在 FastAPI 迁移 v2.0 中**全部修复**。保留此处作为变更记录。

- ✅ **已修复**: `/api/market_snapshot` 重复定义 → 统一在 `web/api/market.py`
- ✅ **已修复**: `/api/factors/list` 重复定义 → 统一在 `web/api/factors.py`
- ✅ **已修复**: `analysis_bp` 未注册 → 已在 `web/main.py` 通过 `app.include_router(analysis_router)`
- ✅ **已修复**: 37 个端点无前端 Service → 已迁移到 orval hooks（[frontend/src/api/generated.ts](file:///i:/Project/lianghua/backend/web/frontend/src/api/generated.ts)）
- ✅ **已删除**: `backend/web/app.py` Flask 兼容层（3 处 import 已迁移到 `web.main`）
- ✅ **已删除**: `backend/web/templates/index.html`（无任何引用）

**当前架构状态**: 详见 [docs/API架构升级/API升级总结-v2.0.md](file:///i:/Project/lianghua/docs/API架构升级/API升级总结-v2.0.md) 与 [docs/API架构升级/项目结构清理报告-v1.md](file:///i:/Project/lianghua/docs/API架构升级/项目结构清理报告-v1.md)。

## 5. 已完成的技术栈升级（v2.0）

项目已完成从 Flask + 手写 Service 到 **FastAPI + orval** 的全量迁移。详细方案与过程见 [docs/API架构升级/API升级总结-v2.0.md](file:///i:/Project/lianghua/docs/API架构升级/API升级总结-v2.0.md)。

### 5.1 升级后约束（必须遵循）

- ✅ **统一响应格式**: `{code, data, message}` 通过 `api_success(data)` / `api_error(code, msg)`
- ✅ **后端**: FastAPI + Pydantic v2 + Uvicorn + WebSocket（FastAPI 原生）
- ✅ **前端**: React 18 + TypeScript 5.5 + Vite 5 + MUI 5 + React Query 5 + Zustand 5
- ✅ **代码生成**: OpenAPI 3.1 → orval 8.17 → `frontend/src/api/generated.ts`
- ✅ **Lint/Format**: Biome 2.5（`npm run lint|format|check`）
- ✅ **包管理**: pnpm 9+（Windows 兼容 `pnpm.cmd`）
- ✅ **数据库**: SQLite（事务）+ DuckDB（分析）双库架构
- ✅ **回测**: vectorbt（研究阶段）+ 自研引擎（生产）
- ✅ **错误码**: 前后端完全一致（参考 [api_utils.py](file:///i:/Project/lianghua/backend/web/api/api_utils.py)）

### 5.2 严禁事项（违反即拒绝 merge）

- ❌ 禁止新增 Flask 路由或 Blueprint
- ❌ 禁止手写 `xxxService.ts`（数据获取必须走 orval hook）
- ❌ 禁止写向后兼容代码（兼容层、桥接函数、`@deprecated` 包装）
- ❌ 禁止直接 `import sqlite3` / `import futu` 在业务代码中
- ❌ 禁止 POST 端点 body 参数不加 `Body()` 注解
- ❌ 禁止用 `from web.app import`（已删除兼容层，统一 `from web.main import`）
- ❌ 禁止用旧版 `api_error()` 不含 `data` 字段
- ❌ 禁止在 `services/` 目录新增文件（仅 `apiClient.ts` + `wsService.ts`）

### 5.3 开发流程

参考 [docs/API架构升级/开发流程注意事项-v1.md](file:///i:/Project/lianghua/docs/API架构升级/开发流程注意事项-v1.md)。关键点：

1. **改 Pydantic schema** → 启动 `start.py --dev` → orval 自动重新生成 → 前端自动同步
2. **新增 API** → `backend/web/api/{module}.py` 加 `APIRouter` + Pydantic
3. **前端调用** → `import { useXxxApiXxx } from '@/api/generated'`
4. **业务转换** → 放 `frontend/src/lib/transforms/{module}.ts` 纯函数
5. **本地存储** → 放 `frontend/src/lib/storage/{name}Storage.ts` 静态方法

## 6. 文档与技能索引

| 文档 | 用途 | 维护时机 |
|------|------|---------|
| [docs/API架构升级/API升级总结-v2.0.md](file:///i:/Project/lianghua/docs/API架构升级/API升级总结-v2.0.md) | 升级全过程总结 | 升级完成后 |
| [docs/API架构升级/项目结构清理报告-v1.md](file:///i:/Project/lianghua/docs/API架构升级/项目结构清理报告-v1.md) | 当前物理结构 + 未用文件清单 | 结构审计时 |
| [docs/API架构升级/开发流程注意事项-v1.md](file:///i:/Project/lianghua/docs/API架构升级/开发流程注意事项-v1.md) | 升级后开发规范 | 流程变更时 |
| [docs/api-inventory.md](file:///i:/Project/lianghua/docs/api-inventory.md) | 123 端点清单 | 端点增删时 |
| [docs/conversation-log.md](file:///i:/Project/lianghua/docs/conversation-log.md) | AI 对话日志（持续追加） | 每次对话结束 |
| `.trae/rules/01-backend-python.md` | 后端 Python 规范 | 规范变更时 |
| `.trae/rules/02-frontend-react.md` | 前端 React 规范 | 规范变更时 |
