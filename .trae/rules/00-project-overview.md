---
alwaysApply: true
---

# lianghua 项目总览

## 项目定位

本地化部署的个人量化研究工具。单租户、无账号、无 RBAC、不做微服务/集群/套利/移动端。

| 层 | 技术栈 |
|---|---|
| 后端 | Python 3.13 + FastAPI + Pydantic v2 |
| 前端 | React 18 + TypeScript strict + Vite 6 |
| 数据库 | SQLite (OLTP) + DuckDB (OLAP) |
| 视觉 | Tailwind CSS + shadcn/ui + Lightweight Charts v5 |
| 面板 | react-resizable-panels v4 |

架构模式：**模块化单体**（单进程，领域隔离，不做微服务）。

## 后端领域

运行 `ls backend/domains/` 查看当前领域列表。各领域职责：

| 领域 | 职责 |
|---|---|
| market_data | K线 / 实时行情 / 复权 / 多周期 |
| factor | 因子库 / 计算 / 评价 / 组合 |
| strategy | 策略编辑 / 信号生成 |
| backtest | 回测 / 优化 / 基准 / 蒙特卡洛 / 滑点 |
| portfolio | 模拟下单 / 撮合 / 订单 / 持仓 / 资金 |
| alert | 规则匹配 / 通知 / 异常检测 |
| risk | 止损 / 止盈 / 集中度 / 回撤 / 夏普 |
| report | PnL / 持仓 / 交易 / HTML 报告 |

运行 `ls backend/applications/` 查看应用服务列表。满足以下任一条件就用 application service：
1. 跨领域调用
2. 事务边界
3. 复杂流程编排（5+ 步）

## 数据基础设施层（v3.0 新增）

位置：`backend/data_infrastructure/`，位于 Domain Layer 与 Infrastructure Layer 之间。

六大引擎：DAG 调度 / 数据质量 / 缓存管理 / 血缘追踪 / 版本管理 / 可观测中心。

设计原则：借鉴 Qlib（表达式引擎/数据不可变）与 QuantFlow（流批一体/编译器优化），但不引入依赖，用 SQLite + Python 轻量化实现。详见 [11-data-infrastructure.md](./11-data-infrastructure.md)。

## 前端领域

运行 `ls frontend/src/domains/` 查看前端领域列表。前后端映射：

| 前端 | 后端 | 备注 |
|---|---|---|
| market-data | market_data | kebab-case |
| factor | factor | 1:1 |
| strategy | strategy | 1:1 |
| backtest | backtest | 1:1 |
| portfolio | portfolio | 1:1 |
| monitor | alert | UX 命名差异 |
| report | report | 1:1 |
| risk | risk | 1:1 |

## 全局硬约束（唯一声明处）

1. **API 路径必须是 `/api/v1/*`**
2. **依赖注入必须用 FastAPI `Depends()` + Protocol**
3. **业务逻辑必须落 `domains/{x}/`**
4. **跨领域必须用 application service 编排**，domain service 不可跨领域直接调用
5. **前端业务必须放 `domains/{x}/`**
6. **数据基础设施层不含业务规则**（因子计算/信号规则/风控策略属于领域层）
7. **领域层不可 import data_infrastructure**（反向依赖禁止）
8. **不引入 Qlib/QuantFlow/DolphinDB/Polars 依赖**（借鉴设计思想，轻量化自研）

## 全局严禁清单（唯一声明处 — 子规则引用此处，不重复）

**后端**
- ❌ 新增 Flask 兼容层 / `from flask import`
- ❌ 手写 `set_xxx_deps()` setter
- ❌ `from core.data_cache` / `from core.utils`
- ❌ 业务代码 `import sqlite3` / `import futu`（必须通过 Protocol Repository）
- ❌ `/api/xxx` 路径（必须 `/api/v1/xxx`）
- ❌ domain service 跨领域直接调用
- ❌ Pydantic v1 语法（`@validator` / `.dict()` / `class Config`）
- ❌ 新增 requirements.txt 之外的依赖
- ❌ TA-Lib 已有指标仅用手写实现（必须 TA-Lib 主实现 + fallback 双实现，见 01-backend §因子算法）
- ❌ 调用 `strategy.backtest()`（回测由 BacktestEngine 编排）
- ❌ 领域接口使用 ABC + `I` 前缀（必须 `Protocol`，无 `I` 前缀）
- ❌ 领域层 `import data_infrastructure`（反向依赖禁止）
- ❌ 数据基础设施层包含业务规则（因子/信号/风控逻辑属于领域层）
- ❌ 引入 Qlib/QuantFlow/DolphinDB/Polars 依赖（借鉴设计思想，轻量化自研）

**前端**
- ❌ 在 `frontend/src/features/` 写业务
- ❌ 新增 `services/xxxService.ts`（除 `apiClient.ts` + `wsService.ts`）
- ❌ 引入 MUI 5 / Emotion
- ❌ 创建 `domains/{x}/pages/*.tsx`
- ❌ 使用 react-resizable-panels v2/v3 API
- ❌ 使用 lightweight-charts v4 API
- ❌ 在 `useGlobalStore` 塞业务状态
- ❌ 白屏加载（必须显示骨架屏，详见 [12-frontend-loading.md](./12-frontend-loading.md)）
- ❌ 手写 data-health API 调用（必须用 orval hooks）

## 速查命令（发现任一即 fail）

```bash
grep -rn "set_xxx_deps" backend/ 2>/dev/null
grep -rn "from core\." backend/ --include="*.py" 2>/dev/null
grep -rn "from flask" backend/ --include="*.py" 2>/dev/null
grep -rn '"/api/[^v]' backend/ --include="*.py" 2>/dev/null
grep -rn "features/.*/" frontend/src/ --include="*.tsx" 2>/dev/null
grep -rn "from data_infrastructure" backend/domains/ --include="*.py" 2>/dev/null
grep -rn "import qlib\|import quantflow\|import dolphindb\|import polars" backend/ --include="*.py" 2>/dev/null
```

## 文档索引

架构与功能文档统一入口：[`docs/架构/README.md`](../../docs/架构/README.md)（后端架构 / 前端架构 / 功能需求 / 未来还需开发的功能）。