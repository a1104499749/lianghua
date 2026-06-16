---
alwaysApply: true
---

# lianghua量化分析系统 - 项目总览与核心规则

> **本规则始终生效**。处理本项目的任何开发任务时，必须严格遵循以下流程。参考 [docs/API架构升级/V2版本功能规划-v2.md](file:///i:/Project/lianghua/docs/API架构升级/V2版本功能规划-v2.md) 获取完整开发规划。

## 1. 项目定位

lianghua量化分析系统是一个基于富途 OpenAPI 的模块化量化分析平台，支持多策略回测、参数优化、异常检测、因子系统、行业联动分析，Web 实时可视化。

## 2. 技术栈（V2 已定稿）

| 层级 | 技术 | 关键文件 |
|------|------|----------|
| 后端框架 | **FastAPI + Pydantic v2 + Uvicorn** | `backend/web/main.py` |
| 前端框架 | React 18 + TypeScript 5.5 + Vite 5 | `backend/web/frontend/src/` |
| HTTP 客户端 | Axios（统一拦截器自动解包） | `frontend/src/services/apiClient.ts` |
| API 客户端生成 | **orval 8.17**（OpenAPI 3.1 → TypeScript） | `frontend/src/api/generated.ts` |
| 状态管理 | Zustand 5 + React Query 5 | `frontend/src/stores/`, hooks |
| UI 组件库 | MUI 5 + Emotion | `frontend/src/components/` |
| 图表库 | Chart.js + Lightweight Charts | - |
| WebSocket | **FastAPI 原生 WebSocket**（已替代 flask_sock） | `backend/web/ws.py` |
| 数据库 | SQLite（事务） + DuckDB（分析） | `data/quant_cache.db` |
| 数据源 | 富途 OpenD（行情数据） | - |
| Lint/Format | **Biome 2.5**（`npm run lint\|format\|check`） | `biome.json` |
| 包管理 | **pnpm 9+**（Windows 兼容 `pnpm.cmd`） | `package.json` |
| 回测 | vectorbt（研究阶段） + 自研引擎（生产） | `core/backtest_engine.py` |
| 测试 | pytest + httpx（FastAPI TestClient） | `tests/` |

## 3. 目录结构关键约定

```
lianghua/
├── backend/
│   ├── web/
│   │   ├── main.py             # FastAPI 应用入口，路由注册
│   │   ├── api/                # API 路由（按模块拆分，APIRouter）
│   │   │   ├── api_utils.py    # 统一响应格式 {code, data, message} + 错误码
│   │   │   ├── data_ops.py     # 数据操作 API
│   │   │   ├── events.py       # 事件 API
│   │   │   ├── factors.py      # 因子 API
│   │   │   ├── factor_v2.py    # V2 因子（17 端点，portfolio/aggregation/scheduler 命名空间）
│   │   │   └── ...             # 15 个 router 文件
│   │   ├── frontend/           # React 前端代码（Vite 项目）
│   │   └── ws.py               # FastAPI WebSocket 实时推送
│   ├── core/                   # 核心引擎层
│   │   ├── futu_client.py      # futu-api 封装
│   │   ├── data_cache.py       # SQLite 缓存
│   │   ├── backtest_engine.py  # 回测引擎
│   │   ├── event_engine.py     # 事件引擎
│   │   ├── scheduler.py        # 自定义 TaskScheduler（非 APScheduler）
│   │   ├── duckdb_analytics.py # DuckDB OLAP
│   │   ├── stats_algorithms.py # 统计算法
│   │   └── utils/              # 工具层
│   │       ├── cache.py        # diskcache 实例（kline/factor/trade）
│   │       ├── retry.py        # tenacity 装饰器（futu/network/db）
│   │       ├── logger.py       # loguru 封装
│   │       └── env.py          # dotenv 加载
│   ├── strategies/             # 策略层（可插拔，registry 自动发现）
│   │   ├── base.py             # BaseStrategy 抽象基类
│   │   ├── registry.py         # StrategyRegistry
│   │   ├── ma_strategy.py
│   │   ├── macd_strategy.py    # 已自注册
│   │   ├── rsi_strategy.py     # 已自注册
│   │   └── strategy_optimizer.py
│   ├── detectors/              # 异常检测层
│   ├── factors/                # 因子系统层（4 文件：base/factor_lib/technical/__init__）
│   │   ├── __init__.py         # 含 4 处 try/except 残留 import（待清理 F-001）
│   │   ├── base.py             # BaseFactor
│   │   ├── factor_lib.py       # 29 因子统一实现
│   │   └── technical.py        # 旧版技术因子
│   ├── risk/                   # 风险管理层（7 模块）
│   │   ├── risk_manager.py     # 统一门面
│   │   ├── stop_loss.py        # 4 种策略
│   │   ├── take_profit.py      # 3 种策略
│   │   ├── position_sizer.py   # 3 种策略
│   │   ├── drawdown_control.py
│   │   ├── concentration.py
│   │   └── metrics.py
│   ├── alerts/                 # 预警系统层
│   └── research/               # vectorbt 研究
├── data/                       # 运行时数据目录
├── docs/                       # 项目文档
│   └── API架构升级/
│       ├── V2版本功能规划-v2.md  # 最新功能规划（含 40 个问题，v2.1）
│       ├── 商业化量化平台现状与路线图-v1.md
│       ├── 开发流程注意事项-v1.md
│       └── API升级总结-v2.0.md
├── scripts/                    # 工具脚本
│   ├── export_openapi.py       # 导出 openapi.json
│   ├── list_routes.py          # 端点清单
│   ├── smoke_test.py           # 核心端点烟囱测试
│   └── smoke_full.py           # 全部端点烟囱测试
└── start.py                    # 统一启动入口
```

## 4. 核心架构约束

### 4.1 统一响应格式（不可违反）

所有后端 API 必须遵循以下响应格式：

```python
# 成功响应（api_success 包装）
{"code": 0, "data": {...}, "message": "success"}

# 错误响应（api_error 包装）
{"code": 3001, "message": "资源不存在", "data": null}
```

- 使用 `api_success(data)` 和 `api_error(code, message, data=None)` 辅助函数
- 定义位置：`backend/web/api/api_utils.py`
- 前端 `apiClient.ts` 自动解包 `{code, data, message}` 格式
- **API 装饰器**：所有路由函数必须使用 `@handle_api_exceptions` 装饰器（async 兼容）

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

⚠️ **修改此表中的任何值，必须同时更新以下文件**：
- 后端：`backend/web/api/api_utils.py`（`ApiErrorCode` 枚举）
- 前端：`backend/web/frontend/src/types/api.ts`（`ApiErrorCode` 枚举）

### 4.3 路由注册规范（FastAPI Router）

所有 API 路由使用 `@router.get/post/...` 装饰器 + `APIRouter(prefix=..., tags=[...])`：

```python
# 正确示例
from fastapi import APIRouter, Body, Query
router = APIRouter(prefix="/api/factor_v2", tags=["factor_v2"])

@router.get("/factors/list")
async def list_factors(code: str = Query(...)):
    return api_success({"factors": [...]})
```

主入口 `backend/web/main.py` 统一 `app.include_router()`：

```python
app.include_router(factor_v2_router)  # prefix 已在 router 中定义
```

**禁止**：
- ❌ 禁止新增 Flask Blueprint 或 `@bp.route` 装饰器
- ❌ 禁止 `from web.app import`（已删除兼容层，统一 `from web.main import`）
- ❌ 禁止 POST 端点 body 参数不加 `Body()` 注解
- ❌ 禁止重复定义路由（已修复：market_snapshot / factors.list / scheduler.tasks）

### 4.4 依赖注入规范（统一模式）

由于 FastAPI 路由的懒加载问题，使用模块级依赖 + `set_xxx_deps()` 函数注入：

```python
# backend/web/api/{module}.py
_cache = None
_futu_client_getter = None

def set_module_deps(cache, futu_client_getter, ...):
    global _cache, _futu_client_getter
    _cache = cache
    _futu_client_getter = futu_client_getter

@router.get("/kline")
async def get_kline(code: str = Query(...)):
    """获取 K 线"""
    client = _futu_client_getter()  # 通过 getter 获取（支持懒加载/重连）
    df = _cache.get_cached_kline(code, "K_DAY")  # 通过 DataCache
    return api_success({"kline": df.to_dict()})
```

## 5. 已完成的技术栈升级（v2.0 → 当前）

项目已完成从 Flask + 手写 Service 到 **FastAPI + orval** 的全量迁移。详细方案见 [docs/API架构升级/API升级总结-v2.0.md](file:///i:/Project/lianghua/docs/API架构升级/API升级总结-v2.0.md)。

### 5.1 当前架构状态（v2.1 核验）

- ✅ **后端**：15 个 FastAPI Router 文件（123+ 端点），零 Flask 残留
- ✅ **前端**：18 个 `useXxx` 或val hook 覆盖 trades/stockList/stats/risk/kline/holdings/finance/factor/event/backtest/alert 全部模块
- ✅ **零手写 Service**：`grep alertService|backtestService|noteService|strategyService|klineService` 全项目 **0 处残留**
- ✅ **本地存储**：`lib/storage/noteStorage.ts`（唯一的 storage 类，非 API service）
- ✅ **业务转换**：`lib/transforms/` 纯函数
- ✅ **Orval 配置**：`api/customInstance.ts` 复用 `apiClient.ts`

### 5.2 严禁事项（违反即拒绝 merge）

- ❌ 禁止新增 Flask 路由或 Blueprint
- ❌ 禁止手写 `xxxService.ts`（数据获取必须走 orval hook）
- ❌ 禁止写向后兼容代码（兼容层、桥接函数、`@deprecated` 包装）
- ❌ 禁止直接 `import sqlite3` / `import futu` 在业务代码中
- ❌ 禁止 POST 端点 body 参数不加 `Body()` 注解
- ❌ 禁止用 `from web.app import`（已删除兼容层，统一 `from web.main import`）
- ❌ 禁止用旧版 `api_error()` 不含 `data` 字段
- ❌ 禁止在 `services/` 目录新增文件（仅 `apiClient.ts` + `wsService.ts`）
- ❌ 禁止在前端硬编码 URL（统一从 `@/api/generated` 导入 hook）

### 5.3 开发流程（已迁移到 FastAPI 范式）

参考 [docs/API架构升级/开发流程注意事项-v1.md](file:///i:/Project/lianghua/docs/API架构升级/开发流程注意事项-v1.md)。关键点：

1. **改 Pydantic schema** → 启动 `start.py --dev` → orval 自动重新生成 → 前端自动同步
2. **新增 API** → `backend/web/api/{module}.py` 加 `APIRouter` + Pydantic
3. **前端调用** → `import { useXxxApiXxx } from '@/api/generated'`
4. **业务转换** → 放 `frontend/src/lib/transforms/{module}.ts` 纯函数
5. **本地存储** → 放 `frontend/src/lib/storage/{name}Storage.ts` 静态方法
6. **修改路由** → 先 `python scripts/list_routes.py` 检查无冲突

### 5.4 V2 当前待解决问题（来自 [V2版本功能规划-v2.md](file:///i:/Project/lianghua/docs/API架构升级/V2版本功能规划-v2.md)）

**40 个问题**分布：P0=6 / P1=16 / P2=17 / 已解决=1

**最关键的 P0**：
- D-001 复权管道独立验证
- F-002 因子 IC/IR 评价体系
- F-004 V2 因子 API 高级命名空间（portfolio/aggregation/scheduler）前端接入
- B-001 BacktestEngine 路径缺交易成本
- B-002 基准对比缺失（benchmark.py 不存在）
- B-003 quantstats 未集成

**v2.1 新发现**：
- W-007 `.trae/rules/` 多个文件 Flask 残留（**本文档正在修复**）
- W-008 `api-inventory.md` 与实际端点偏差
- I-007 `tests/` 可能有 Flask 兼容层 import 残留

## 6. 文档与技能索引

| 文档 | 用途 | 维护时机 |
|------|------|---------|
| [docs/API架构升级/V2版本功能规划-v2.md](file:///i:/Project/lianghua/docs/API架构升级/V2版本功能规划-v2.md) | **V2 范围 + 40 个问题 + 25 个功能** | 每次代码核验后 |
| [docs/API架构升级/商业化量化平台现状与路线图-v1.md](file:///i:/Project/lianghua/docs/API架构升级/商业化量化平台现状与路线图-v1.md) | 商业化 10 大类 60+ 功能差距 | 实施推进时 |
| [docs/API架构升级/开发流程注意事项-v1.md](file:///i:/Project/lianghua/docs/API架构升级/开发流程注意事项-v1.md) | 升级后开发规范 | 流程变更时 |
| [docs/API架构升级/API升级总结-v2.0.md](file:///i:/Project/lianghua/docs/API架构升级/API升级总结-v2.0.md) | 升级全过程总结 | 升级完成后 |
| [docs/api-inventory.md](file:///i:/Project/lianghua/docs/api-inventory.md) | 端点清单（**W-008 待重新生成**） | 端点增删时 |
| [docs/conversation-log.md](file:///i:/Project/lianghua/docs/conversation-log.md) | AI 对话日志（持续追加） | 每次对话结束 |
| `.trae/rules/01-backend-python.md` | 后端 FastAPI + Pydantic 规范 | 规范变更时 |
| `.trae/rules/02-frontend-react.md` | 前端 React + orval 规范 | 规范变更时 |
| `.trae/rules/03-api-design.md` | API 设计与前后端契约 | 规范变更时 |
| `.trae/rules/05-fastapi-migration.md` | FastAPI 开发规范（迁移已完成） | 规范变更时 |
| `.trae/rules/06-testing.md` | pytest + FastAPI TestClient 测试规范 | 规范变更时 |

---

## 7. v2.3 增强：开发工作流与质量基线（2026-06-16 更新）

> **本节为 v2.3 文档核验后追加**，整合了 v2.2 文档识别的问题与 `.trae/rules` 技能系统的具体可操作指导。

### 7.1 端到端开发工作流（5 阶段强制流程）

处理本项目任何开发任务时，**必须**按以下流程执行：

```
Phase 1: 需求分析        →  查 [V2版本功能规划-v2.md] 找到对应编号（BE/F/RP/FC/SE/DE/OE/D/F/S/B/R/W/I）
Phase 2: 设计与依赖      →  检查 requirements.txt + core/ + web/api/ 现状
Phase 3: 后端实现        →  写 Pydantic schema → APIRouter 端点 → 业务引擎（core/）
Phase 4: 前端集成        →  npm run orval 自动生成 hook → features/{module}/ 调用
Phase 5: 测试与文档      →  pytest tests/ + npm run build + 更新 V2 文档状态
```

**禁止跳级**：未走完 Phase 1 不得开始 Phase 3；未走完 Phase 4 不得开始 Phase 5。

### 7.2 现状基线（v2.3 核验后）

| 维度 | 状态 | 来源 |
|------|------|------|
| 后端 .py 文件 | 67 个 | `find backend -name "*.py" \| wc -l` |
| FastAPI Router 模块 | **15 个** | `backend/web/api/*.py`（alerts/data_ops/events/factor_v2/factors/finance/indicators/market/risk/scheduler/stats/trace/trade_records/analysis + api_utils） |
| OpenAPI paths | **115** | `python scripts/list_routes.py` |
| 实际端点 | **123** | 含 GET+POST 共存拆分 |
| WebSocket | 1 | `/ws`（不在 OpenAPI 中） |
| 因子实现 | **29 个**（factor_lib.py 纯函数） | `factors/factor_lib.py` |
| 策略基类 | 1（BaseStrategy） | `strategies/base.py` |
| 策略实现 | 3（MA/MACD/RSI，全部自注册） | `strategies/*.py` |
| 风控子模块 | **6 个**（通过 RiskManager 集成） | `risk/*.py` |
| 测试文件 | **24+ 个** | `tests/test_*.py` |
| orval hook | 18+ 个 useXxx hook | `frontend/src/api/generated.ts` |
| 本地存储类 | 1（noteStorage） | `frontend/src/lib/storage/noteStorage.ts` |
| 业务转换模块 | 4+ | `frontend/src/lib/transforms/` |
| 因子 try/except 残留 | 4 处 | `factors/__init__.py:39-55` |
| 调度器类型 | **自定义 TaskScheduler**（非 APScheduler） | `core/scheduler.py` |

### 7.3 当前 P0 问题（按 v2.3 核验优先级）

| 编号 | 问题 | 阻塞影响 | 阻塞实现位置 |
|------|------|---------|------------|
| **BE-01** | 滑点/手续费模拟 | 回测收益高估 | `strategies/base.py` + `core/backtest/` |
| **BE-02** | 基准对比缺失 | 无法判断 alpha | 新建 `core/benchmark.py` |
| **BE-03** | quantstats 未集成 | 报告无 PnL | `requirements.txt` 已有，新文件 `core/pnl_report.py` |
| **RP-01** | PnL HTML 报告 | 报告无法离线分享 | 复用 BE-03 + jinja2 模板 |
| **D-001** | 复权管道未独立验证 | K线数据准确性 | `core/futu_client.py:94-135`（autype 已实现但无单测） |
| **F-002** | 因子 IC/IR 评价缺失 | 因子选优无依据 | `core/evaluation.py` + `factors.py:140`（基础已存在） |
| **F-004** | V2 因子 portfolio/aggregation/scheduler 命名空间前端未集成 | 17 端点部分闲置 | factor_v2.py 已实现 17 端点，需前端 hook 调用 |
| **B-001** | BacktestEngine 路径缺交易成本 | 双路径行为不一致 | `core/backtest_engine.py:23-40` 改走 BaseStrategy 路径 |

### 7.4 当前 P1 问题（节选）

| 编号 | 问题 | 解决路径 |
|------|------|---------|
| **D-002** | DuckDB 降级路径未故障演练 | 加 `tests/test_v2_4path.py` 覆盖 |
| **D-006** | diskcache 未接入生产 | 各 API 模块改造使用 `kline_cache`/`factor_cache` |
| **D-007** | futu-client 未使用 tenacity | `core/futu_client.py` 加 `@futu_retry()` |
| **F-003** | TA-Lib 回退未校准 | `tests/test_factors_talib_calibration.py` 已有 |
| **F-005** | 因子缓存策略缺失 | D-006 配套实现 |
| **R-001** | 风控仅回测场景激活 | RiskManager 接入实盘监控 |
| **R-002** | 风控告警联动缺失 | risk → alerts 事件桥接 |
| **W-003** | WebSocket 断连无指数退避 | `useEventMarkers.ts` 改造 |
| **W-004** | 错误码前端覆盖率不全 | `types/errorCodes.ts` 补全 |
| **I-001** | 调度器无持久化 | 改造为 SQLite + 启动恢复 |
| **I-002** | 事件引擎错误处理 | 加 `@handle_errors` 装饰器 |
| **I-005** | CI/CD 缺失 | 新建 `.github/workflows/ci.yml` |

### 7.5 集成要求（与路线图一致性）

- ✅ **排除范围**：多用户/权限、实盘交易、消息推送、集群部署、多端适配
- ✅ **保留范围**：PnL 报告、回测增强、因子扩展、策略扩展、数据增强、运维增强
- ✅ **基础设施**：quantstats 0.0.62 已就绪，tenacity 8.2 已实现，diskcache 5.6 已实例化
- ✅ **双库架构**：SQLite 事务 + DuckDB 分析（带降级路径）

### 7.6 测试方式

```bash
# 1. 后端测试（pytest）
cd i:\Project\lianghua
python -m pytest tests/ -x --timeout=60

# 2. 端点烟囱测试
python scripts/smoke_test.py
python scripts/smoke_full.py

# 3. OpenAPI 一致性
python scripts/list_routes.py
python scripts/export_openapi.py

# 4. 前端构建
cd backend/web/frontend
npm run typecheck
npm run build
npm run lint
npm run orval   # 重新生成 TypeScript 类型
```

### 7.7 文档维护责任

- **每次代码核验后** → 更新 [V2版本功能规划-v2.md](file:///i:/Project/lianghua/docs/API架构升级/V2版本功能规划-v2.md) 中对应问题状态
- **每次新增端点后** → 运行 `python scripts/list_routes.py` 重新生成 [api-inventory.md](file:///i:/Project/lianghua/docs/api-inventory.md)
- **每次对话结束** → 写入 [conversation-log.md](file:///i:/Project/lianghua/docs/conversation-log.md)
- **每次修改 Pydantic schema** → 必须运行 `npm run orval` 同步前端

---

> **本规则始终生效**。任何违反上述约束的代码（包括但不限于 Flask 残留、手写 Service、绕过 orval、硬编码 URL、跳过 Body() 注解）将被视为技术债，必须在 PR 中清理。
