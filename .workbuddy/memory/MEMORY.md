# 项目长期记忆

## 🔴 最高优先级：项目约束规则（来自 .trae/rules）

### 全局硬约束
1. **API 路径必须是 `/api/v1/*`**
2. **依赖注入必须用 FastAPI `Depends()` + Protocol**
3. **业务逻辑必须落 `domains/{x}/`**
4. **跨领域必须用 application service 编排**，domain service 不可跨领域直接调用
5. **前端业务必须放 `domains/{x}/`**

## 快速导航
| 规则文件 | 适用场景 | 生效方式 |
|----------|----------|----------|
| `.trae/rules/00-project-overview.md` | 项目总览、技术栈、核心约束 | 始终生效 |
| `.trae/rules/01-backend.md` | 后端 Python/Flask 代码编写 | 文件匹配 `backend/**/*.py` |
| `.trae/rules/02-frontend.md` | 前端 React/TypeScript 代码 | 文件匹配 `frontend/src/**/*.{ts,tsx}` |
| `.trae/rules/03-api-contract.md` | API 设计与前后端契约 | .trae\skills\futuapi-copylint\SKILL.md |
| `.trae/rules/04-git-workflow.md` | Git 提交信息格式 | 生成提交信息时自动生效 |
| `.trae/rules/05-testingmd` | 测试代码编写 |文件匹配 `tests/**/*.py`|

### 全局严禁清单
**后端**
- ❌ 新增 Flask 兼容层 / `from flask import`
- ❌ 手写 `set_xxx_deps()` setter
- ❌ `from core.data_cache` / `from core.utils`
- ❌ 业务代码 `import sqlite3` / `import futu`（必须通过 Protocol Repository）
- ❌ `/api/xxx` 路径（必须 `/api/v1/xxx`）
- ❌ domain service 跨领域直接调用
- ❌ Pydantic v1 语法（`@validator` / `.dict()` / `class Config`）
- ❌ 新增 requirements.txt 之外的依赖
- ❌ TA-Lib 已有的指标手写实现

**前端**
- ❌ 在 `frontend/src/features/` 写业务
- ❌ 新增 `services/xxxService.ts`（除 `apiClient.ts` + `wsService.ts`）
- ❌ 引入 MUI 5 / Emotion
- ❌ 创建 `domains/{x}/pages/*.tsx`
- ❌ 使用 react-resizable-panels v2/v3 API
- ❌ 使用 lightweight-charts v4 API
- ❌ 在 `useGlobalStore` 塞业务状态

### 后端规范
- **Python 3.13+** / FastAPI / Pydantic v2
- **依赖注入**：Protocol 定义 → infrastructure 实现 → deps.py 工厂 → Depends 注入
- **Application Service 三准则**：跨领域调用 / 事务边界 / 复杂流程编排（5+ 步）
- **异步边界**：futu-api/pandas/numpy 是同步库，路由层用 async def，仓储层用同步实现
- **长耗时任务**（>5s）：后台线程 + WebSocket 进度推送
- **因子算法**：TA-Lib 优先，无映射的保留手写，TA-Lib 不可用时自动 fallback

### 前端规范
- **技术栈版本锁定**：Vite ^6.3.5 / React ^18.3.1 / orval ~7.10.0（禁止升级到 8.x）/ Lightweight Charts ^5.0.0 / react-resizable-panels ^4.11.2
- **V3 SmartWorkspace 架构**：URL → `useLocation` → `useGlobalStore.currentDomain` → 各面板切换
- **状态管理三层拆分**：
  - 服务端状态 → `domains/{x}/hooks/`（React Query）
  - 全局导航+布局 → `shared/store/useGlobalStore`（Zustand）
  - 业务状态 → `domains/{x}/store/`（Zustand）
- **orval + customInstance**：禁止手写 `services/xxxService.ts`
- **Container/Engine 分层**：Engine 不知道 store，Container 是唯一桥接

### API 契约规范
- **统一响应格式**：`{"code": 0, "data": {...}, "message": "success"}`
- **错误码同步 4 处**：exceptions.py / api_utils.py / errorCodes.ts / api.ts
- **枚举统一约定**：KLineType 大写 / AdjustType 后端接受别名 / ReportType 小写字符串
- **前后端契约同步流程**：后端改 schema → export_openapi.py → orval 生成 → tsc 验证

### 安全规范
- **输入验证**：FastAPI 类型注解 + Pydantic v2 模型
- **SQL 安全**：所有查询使用 `?` 参数化占位符，禁止 f-string 构造 SQL
- **外部服务隔离**：futu-api 必须通过 Repository Protocol 访问
- **数据库文件安全**：`.db` 文件已在 `.gitignore` 中

### 测试规范
- **测试栈**：pytest 7+ / httpx (AsyncClient) / vitest + jsdom
- **核心范式**：协议 fake + Depends override
- **覆盖率要求**：`domains/{x}/services.py` 100% / 总覆盖率 > 70%

### Git 工作流规范
- **提交格式**：`<type>(<scope>): <subject>`（中文 subject，不超过 50 字）
- **type**：feat / fix / refactor / docs / style / perf / test / chore
- **scope**：backend / domain / app / infra / api / frontend / domains / shared / infra-fe / ws / config / deps / docs / ci / rules
- **单 commit 单一职责**：后端 + 前端同时改，拆两个 commit

---

## 项目基本信息
- **项目名**: `lianghua`（禁止用"梁华"指代）
- **全称**: lianghua 量化分析系统
- **入口**: `start.py` → FastAPI + uvicorn (端口 5023)
- **启动**: `start.bat`（自动用 .venv Python）或 `py -3.13 start.py --dev`
- **Python**: >= 3.13（唯一硬性前置，start.py 漏斗式自检+自动安装）
- **数据库**: `data/quant_cache.db` (SQLite)

## 技术栈
- **后端**: Python FastAPI + SQLite + pandas/numpy/scipy + DuckDB(可选) + vectorbt(可选)
- **前端**: React 18 + TypeScript 5 + Vite 5 + MUI 5 + TanStack Query + Zustand + Tailwind CSS
- **前端目录**: `frontend/`（pnpm 管理，构建输出到 `backend/web/static/react/`）
- **K线图表**: TradingView Lightweight Charts v5
- **富途API**: `futu_api` 包，需在运行 Python 环境中安装

## 项目结构 (v2 DDD 架构，2026-06-15 重构)
- `backend/` — FastAPI 后端，DDD 分层 (web/api/core/domains/infrastructure/shared)
- `frontend/` — React 前端，DDD 分层 (app/domains/shared/infrastructure)
- `data/` — 数据库、PDF 交割单等
- `scripts/` — 工具脚本
- `docs/` — 设计文档
- `.venv/` — Python 虚拟环境 (Python 3.13.12)

## 代码铁律（2026-06-18 用户明确要求）

### 🚫 不写向后兼容代码
- **不写 from_str 兼容旧名** — KLineType 直接 `K_MON`,数据库/前端/旧代码迁移时**批量改**,不留"MONTH"别名
- **不写函数式重导出** — `from config import get_settings`,调用方直接 `get_settings().FUTU_HOST`,不再 `from config.kline import FUTU_HOST`
- **不写 _ALIAS 字典** — `FORWARD`/`BACKWARD` 是历史命名,前端传什么我们接什么,或直接 422 拒绝
- **不写"如果 X 失败降级到 Y"** — 失败就失败,记日志/抛异常,不要静默兼容
- **DDD 重叠定义必须删** — 一份定义,所有引用,共享 vs 域内只能留一份
- **代码注释不提"兼容"** — 提"设计原则"或"feature",不提"向后兼容"

### ✅ 优雅现代化
- DDD 真相源唯一(shared vs domain 二选一,不留 alias)
- 函数式 vs OOP 看场景;不要为了"兼容"加冗余入口
- 删除零调用方的"过渡"代码,不要"以防万一"
- 写完代码后主动问自己:"这里有没有兼容代码?可以删吗?"

## .trae 规则文件（2026-06-18 新增）
- **位置**: `.trae/rules/`
- **文件**: 
  - `project-conventions.md` - 项目开发规范
  - `ddd-architecture.md` - DDD 架构规范
- **内容**: 包含项目概述、技术栈、DDD 架构规范、代码铁律、API 规范、前端规范、测试规范、Git 工作流等

## 因子系统架构 (2026-06-14 定版)
- **29因子**: A价格动量(8)+B K线形态(5)+C成交量(5)+D波动率(4)+E技术指标(5)+F资金流(2)
- **表达式引擎策略**: Phase A Python类(当前) → Phase B TypeScript表达式引擎(未来)
- **核心文档**: `docs/因子系统-架构与边界.md` + `实操规则手册.md` + `项目落地实操指南.md` + `消费端UI设计规范.md`

## 统一架构 v2.0 (2026-06-14)
- **主干文档**: `docs/信号预警与统计分析统一架构设计-v2.0.md`
- **五层架构**: Data → Expression Engine → Factor Pipeline → Event Detector → Consumer
- **60预置因子 + 30基础算子**
- **Factor Store 四维索引**: (code, factor_id, time_key, params_hash)

## 数据流
- **三层缓存**: L1前端内存 → L2 SQLite → L3 富途 OpenD API
- **WebSocket推送**: 进度/回测结果/预警通知

## 交易记录模块
- **数据源**: `data/BalanceStatement/` PDF交割单
- **处理**: `process_pdf_statement.py`，JSON+SQLite双写
- **同步**: `python data/BalanceStatement/process_pdf_statement.py --sync`

## 关键注意
- 股票搜索完全依赖富途API，不写死股票列表
- `start.py` 漏斗式自检: 当前Python够→.venv切换→系统扫描→自动下载安装Python 3.13→创建.venv
- `start.bat` 优先使用 .venv/Scripts/python.exe
- 前端 `node_modules` 符号链接可能因 pnpm 异常中断而损坏，`pnpm install --force` 可修复

## K线中枢设计（2026-06-17 新增）

- **设计文档**: `docs/K线中枢/K线面板优化设计文档-v1.1.md`（V1.1 版本，已修复架构规范性问题）
- **审阅报告**: `docs/K线中枢/K线面板优化设计文档-v1.0-审阅报告.md`
- **核心功能**: K 线中枢定位（缠论走势级别递归体系）
- **后端架构**: 第 8 个领域 `domains/chanlun/`（Entities/Services/Repositories）
- **前端架构**: 基于现有 V3 代码（`KLineChartEngine.tsx`、`KLineChartContainer.tsx`）
- **关键技术**: LWC v5 Primitive（ZhongshuPrimitive）、FastAPI Depends + Protocol、Pydantic v2
- **API 端点**: `POST /api/v1/chanlun/analyze`、`GET /api/v1/chanlun/result/{code}`
- **WebSocket**: `chanlun_update` 消息（增量更新）

## 文档编写规范（2026-06-17 新增）

### 标杆文档标准
- **指导思想**：以 `docs/项目目标/项目目标-个人量化到底要什么V1.1.md` 为指导思想
- **架构基准**：严格遵循 `.trae/rules` 项目边界
- **技术栈**：不脱离当前项目技术栈（Lightweight Charts v5、React 18、FastAPI、SQLite）
- **内容要求**：只写功能有哪些、如何实现、主流行业怎么做、当前项目怎么做、用户视角怎么看
- **禁止内容**：历史包袱、辩论记录、无效信息

### 文档结构模板
```
§1. 文档定位与阅读指南 — 为什么需要这份文档？文档结构？
§2. 功能清单 — 核心功能+高级功能+用户操作流
§3. 技术架构 — 前端分层+后端分层+数据流
§4. 主流行业实践 — 对标TradingView/富途/同花顺
§5. 当前项目实现 — 现状+重构方案
§6. 用户视角 — 典型使用场景+FAQ
§7. 开发路线图 — 分阶段实施计划
§8. 附录 — 技术细节（TA-Lib fallback等）
```

### 多AI辩论验证流程
当需要验证设计方案时，使用三个角色进行辩论：
1. **全栈开发专家**：关注技术实现、代码分层、规范遵循
2. **市场调研专家**：关注用户视角、行业对标、产品落地
3. **交易分析专家**：关注量化专业性、因子评价、交易决策

**注意**：辩论过程只在对话中呈现，最终输出文档必须是干净的标杆文档（没有废话和辩论相关记录）。
