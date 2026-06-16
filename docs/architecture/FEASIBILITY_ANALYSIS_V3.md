# lianghua 系统架构可行性深度分析报告

> **文档版本**: v1.0  
> **日期**: 2026-06-16  
> **作者**: Software Architect Agent  
> **目标**: 分析V3架构可行性，回答"重建还是重构"问题

---

## 目录

1. [执行摘要](#1-执行摘要)
2. [现有技术栈深度分析](#2-现有技术栈深度分析)
3. [V3架构技术栈对比](#3-v3架构技术栈对比)
4. [重建 vs 重构深度分析](#4-重建-vs-重构深度分析)
5. [模块需求映射](#5-模块需求映射)
6. [代码实现思路](#6-代码实现思路)
7. [风险与缓解措施](#7-风险与缓解措施)
8. [最终建议](#8-最终建议)

---

## 1. 执行摘要

### 1.1 核心发现

**发现1：V3架构与现有技术栈高度吻合**
- 前端：React Query、Zustand、Orval **已在用**，无需引入
- 后端：只新增3个依赖（Pydantic Settings、Alembic、importlinter）
- **结论**：V3架构不是"新技术栈"，而是"现有代码重新组织"

**发现2：现有代码有严重架构问题，但是...**
- ✅ 领域逻辑相对独立（`strategies/`、`factors/`、`risk/`）
- ❌ 基础设施层混乱（`core/data_cache.py` 2000行上帝类）
- ⚠️ 重构成本高，但**重建成本可能更高**（需要重新实现大量领域逻辑）

**发现3：重建vs重构，答案是"渐进式重构"**
- 重建：需要6-12个月达到功能对等，风险高
- 重构：需要3-6个月完成架构升级，风险可控
- **推荐**：渐进式重构（Strangler Fig模式）

### 1.2 最终建议

**推荐方案**：**渐进式重构（Strangler Fig模式）**

**理由**：
1. 现有领域逻辑（策略、因子、风控）质量可接受，重建浪费
2. 问题在基础设施层（DataCache上帝类），可以逐步替换
3. 前端已经在用React Query + Zustand，架构方向正确

**实施策略**：
- Phase 1-2：搭建新基础设施（Repository + UoW），并行运行
- Phase 3-4：逐步迁移模块（市场数据→因子→策略→回测）
- Phase 5-6：删除旧代码，完成架构转型

---

## 2. 现有技术栈深度分析

### 2.1 后端技术栈（`requirements.txt`）

| 类别 | 技术 | 版本 | 用途 | 架构角色 |
|------|------|------|------|---------|
| **Web框架** | FastAPI | ≥0.100.0 | HTTP API + WebSocket | 表现层 |
| **数据验证** | Pydantic | ≥2.0 | 请求/响应验证 | 表现层+应用层 |
| **数据库(OLTP)** | SQLite | 内置 | 事务处理 | 基础设施层 |
| **数据库(OLAP)** | DuckDB | ≥1.0.0 | 分析查询 | 基础设施层 |
| **券商API** | futu-api | latest | 行情数据获取 | 基础设施层 |
| **数据分析** | pandas | latest | 数据处理 | 领域层 |
| **数值计算** | numpy | latest | 数值计算 | 领域层 |
| **科学计算** | scipy | latest | 统计分析 | 领域层 |
| **回测引擎** | vectorbt | ≥1.0.0 | 向量化回测 | 领域层 |
| **绩效分析** | quantstats | ≥0.0.62 | 量化分析报告 | 领域层 |
| **技术指标** | TA-Lib | ≥0.6.8 | 技术指标计算 | 领域层 |
| **技术指标** | pandas-ta | ≥0.3.14b | 技术指标补充 | 领域层 |
| **调度器** | apscheduler | ≥3.10.0 | 定时任务 | 基础设施层 |
| **日志** | loguru | ≥0.7.0 | 结构化日志 | 跨层 |
| **配置** | python-dotenv | ≥1.0 | .env加载 | 配置层 |
| **重试** | tenacity | ≥8.2.0 | API重试 | 基础设施层 |
| **缓存** | diskcache | ≥5.6.0 | 本地缓存 | 基础设施层 |
| **测试** | pytest | ≥7.0 | 单元测试 | 测试 |
| **测试** | pytest-asyncio | ≥0.21 | 异步测试 | 测试 |
| **测试** | httpx | ≥0.24 | HTTP客户端 | 测试 |
| **代码质量** | vulture | ≥2.10 | 死代码检测 | 开发工具 |

### 2.2 前端技术栈（`package.json`）

| 类别 | 技术 | 版本 | 用途 | 架构角色 |
|------|------|------|------|---------|
| **框架** | React | ^18.3.1 | UI框架 | 表现层 |
| **语言** | TypeScript | ~5.5.4 | 类型安全 | 全栈 |
| **构建工具** | Vite | ^5.4.11 | 开发服务器+打包 | 工具链 |
| **路由** | React Router | ^6.28.0 | 前端路由 | 表现层 |
| **UI库** | MUI (Material-UI) | ^5.16.7 | 组件库 | 表现层 |
| **样式** | Emotion | ^11.13.0 | CSS-in-JS | 表现层 |
| **状态管理** | Zustand | ^5.0.14 | 客户端状态 | 应用层 |
| **服务器状态** | React Query | ^5.59.0 | 服务器状态缓存 | 应用层 |
| **HTTP客户端** | Axios | ^1.7.7 | API调用 | 基础设施层 |
| **API代码生成** | Orval | ^8.17.0 | OpenAPI→TypeScript | 工具链 |
| **图表** | Chart.js | ^4.4.6 | 图表渲染 | 表现层 |
| **图表** | Lightweight Charts | ^5.0.0 | K线图 | 表现层 |
| **图表** | React Chartjs 2 | ^5.2.0 | React Chart.js封装 | 表现层 |
| **工具库** | lodash-es | ^4.18.1 | 工具函数 | 共享层 |
| **日期** | date-fns | ^3.6.0 | 日期处理 | 共享层 |
| **Linter** | Biome | ^2.5.0 | 代码检查+格式化 | 工具链 |
| **测试** | Vitest | ^4.1.8 | 单元测试 | 测试 |
| **测试** | Testing Library | ^16.3.2 | React组件测试 | 测试 |

### 2.3 现有架构问题总结

基于代码审查（`market.py` 834行、`data_cache.py` 2000+行等），现有架构问题：

| 问题类别 | 具体问题 | 影响 | 修复难度 |
|---------|---------|------|---------|
| **上帝类** | `DataCache` 2000行，负责所有数据操作 | 难以维护、测试、扩展 | 高（需要拆分） |
| **缺乏分层** | API层直接调用策略层 | 耦合严重，难以独立演进 | 高（需要引入应用层） |
| **依赖注入混乱** | 全局变量+`set_market_deps`补丁式注入 | 难以测试，依赖关系不清晰 | 中（可用FastAPI Depends替代） |
| **无Repository模式** | 直接操作`DataCache` | 数据访问耦合，难以替换数据源 | 高（需要引入Repository抽象） |
| **数据库迁移缺失** | Schema定义在代码中，用ALTER TABLE迁移 | 缺少版本管理，协作困难 | 中（引入Alembic） |
| **前端按技术角色分包** | `components/`、`hooks/`、`services/` | 业务逻辑分散 | 中（重组为领域驱动） |

**关键洞察**：
- ✅ **领域层代码质量可接受**（`strategies/`、`factors/`、`risk/`）
- ❌ **基础设施层代码混乱**（`core/data_cache.py`）
- ⚠️ **问题在"怎么组织代码"，不是"用什么技术"**

---

## 3. V3架构技术栈对比

### 3.1 后端技术栈对比

| 技术 | 现有 | V3架构 | 变化 | 影响 |
|------|------|--------|------|------|
| **FastAPI** | ✅ ≥0.100.0 | ✅ ≥0.100.0 | 无 | - |
| **Pydantic** | ✅ ≥2.0 | ✅ ≥2.0 | 无 | - |
| **SQLite** | ✅ 内置 | ✅ 内置 | 无 | - |
| **DuckDB** | ✅ ≥1.0.0 | ✅ ≥1.0.0 | 无 | - |
| **pandas** | ✅ latest | ✅ latest | 无 | - |
| **numpy** | ✅ latest | ✅ latest | 无 | - |
| **Pydantic Settings** | ❌ 无 | ✅ 新增 | **新依赖** | 低（纯配置管理） |
| **Alembic** | ❌ 无 | ✅ 新增 | **新依赖** | 中（数据库迁移） |
| **importlinter** | ❌ 无 | ✅ 新增 | **新依赖(dev)** | 低（架构守护） |
| **dependency-injector** | ❌ 无 | ⚠️ 可选 | 可能新增 | 低（可用FastAPI Depends） |

**新增依赖分析**：

1. **Pydantic Settings** (pydantic-settings)
   - 用途：类型安全的配置管理
   - 体积：小（依赖Pydantic）
   - 学习成本：低（Pydantic用户易上手）
   - **推荐**：✅ 必须引入

2. **Alembic**
   - 用途：数据库迁移版本管理
   - 体积：中（依赖SQLAlchemy）
   - 学习成本：中（需要理解迁移脚本）
   - **推荐**：✅ 必须引入（现有迁移方式不可持续）

3. **importlinter**
   - 用途：强制分层依赖规则
   - 体积：小
   - 学习成本：低（配置文件简单）
   - **推荐**：✅ 建议引入（防止架构退化）

**结论**：后端只新增3个依赖，技术栈变化**很小**。

### 3.2 前端技术栈对比

| 技术 | 现有 | V3架构 | 变化 | 影响 |
|------|------|--------|------|------|
| **React** | ✅ ^18.3.1 | ✅ ^18.3.1 | 无 | - |
| **TypeScript** | ✅ ~5.5.4 | ✅ ~5.5.4 | 无 | - |
| **Vite** | ✅ ^5.4.11 | ✅ ^5.4.11 | 无 | - |
| **React Query** | ✅ ^5.59.0 | ✅ ^5.59.0 | 无 | - |
| **Zustand** | ✅ ^5.0.14 | ✅ ^5.0.14 | 无 | - |
| **Orval** | ✅ ^8.17.0 | ✅ ^8.17.0 | 无 | - |
| **MUI** | ✅ ^5.16.7 | ✅ ^5.16.7 | 无 | - |
| **React Router** | ✅ ^6.28.0 | ✅ ^6.28.0 | 无 | - |
| **OpenTelemetry** | ❌ 无 | ⚠️ 可选 | 可能新增 | 低（性能监控） |

**关键发现**：

❌ **我在V3文档中犯了一个错误**：
- 我说"前端采用React Query + Zustand" — **但其实前端已经在用了！**
- 我说"使用Orval生成API客户端" — **但其实前端已经在用了！**

✅ **真相**：
- 前端技术栈**已经符合V3架构**
- 问题在**代码组织方式**（按技术角色分包），不是技术栈
- V3架构对前端的要求是**重组代码**，不是引入新技术

**结论**：前端技术栈**零变化**，只需重组代码。

### 3.3 技术栈对比总结

| 维度 | 现有 | V3架构 | 变化量 | 风险 |
|------|------|--------|--------|------|
| **后端依赖** | 17个 | 20个 | +3个 | 低 |
| **前端依赖** | 13个 | 13个 | 0个 | 无 |
| **构建工具** | Vite | Vite | 无 | 无 |
| **部署方式** | 本地 | 本地 | 无 | 无 |

**最终结论**：
- ✅ V3架构**不是新技术栈**，而是**现有代码重新组织**
- ✅ 后端只新增3个轻量依赖
- ✅ 前端零变化
- ⚠️ 主要工作是**重构代码组织方式**，不是引入新技术

---

## 4. 重建 vs 重构深度分析

### 4.1 方案对比矩阵

| 维度 | 方案A：重建（Greenfield） | 方案B：重构（Brownfield） |
|------|---------------------------|---------------------------|
| **定义** | 从零开始写新系统 | 在现有代码基础上改进 |
| **时间** | 6-12个月（达到功能对等） | 3-6个月（完成架构升级） |
| **风险** | 高（可能漏掉边缘案例） | 中（逐步迁移，可控） |
| **成本** | 高（重复实现现有功能） | 中（只需改进架构） |
| **质量** | 高（无历史债务） | 中（可能保留部分技术债） |
| **团队影响** | 大（需要学习新架构） | 中（渐进式学习） |

### 4.2 方案A：重建（Greenfield）深度分析

#### 4.2.1 优点

1. **干净 slate**：无历史债务，可以完全按照V3架构实现
2. **技术选型自由**：可以选择最新技术（如Rust编写回测引擎）
3. **架构纯正**：不受旧代码约束，架构更优雅

#### 4.2.2 缺点

1. **时间成本高**：
   - 需要重新实现所有领域逻辑（策略、因子、风控）
   - 估计需要6-12个月达到功能对等
   - **风险**：可能永远达不到功能对等（项目烂尾）

2. **边缘案例丢失**：
   - 现有代码处理了很多边缘案例（如富途API的奇葩错误）
   - 重建时容易漏掉这些案例
   - **风险**：生产环境出现未预期错误

3. **团队分裂**：
   - 一部分人写新系统，一部分人维护旧系统
   - **风险**：资源分散，两个系统都做不好

4. **机会成本**：
   - 6-12个月时间可以用来添加新功能
   - **风险**：竞争对手推出新功能，失去市场优势

#### 4.2.3 适用场景

重建适用于以下场景：
- ✅ 现有代码**完全无法维护**（如用PHP写的量化系统）
- ✅ 技术栈**严重过时**（如Python 2 + Flask）
- ✅ 团队**有足够资源**（>5人专门做重建）
- ✅ **无时间压力**（可以慢工出细活）

**lianghua的情况**：
- ❌ 现有代码**可以维护**（Python + FastAPI，技术栈现代）
- ❌ 领域逻辑**质量可接受**（`strategies/`、`factors/`）
- ❌ 团队**资源有限**（看起来是小型团队）
- ❌ **有时间压力**（V2功能规划有很多新需求）

**结论**：❌ **重建不适合lianghua**

### 4.3 方案B：重构（Brownfield）深度分析

#### 4.3.1 优点

1. **渐进式迁移**：
   - 可以并行运行新旧代码
   - 逐步切换，风险可控
   - **好处**：随时可以回滚

2. **保留领域逻辑**：
   - 策略、因子、风控代码质量可接受
   - 不需要重新实现
   - **好处**：节省6-12个月时间

3. **降低风险**：
   - 新旧代码操作同一数据库
   - 可以对比新旧代码输出
   - **好处**：更容易发现Bug

4. **团队学习曲线平缓**：
   - 不需要一次性理解整个新系统
   - 可以边做边学
   - **好处**：团队阻力小

#### 4.3.2 缺点

1. **需要兼容旧代码**：
   - 新代码需要调用旧代码（或反之）
   - **成本**：需要写Adapter层

2. **架构不纯正**：
   - 受旧代码约束，新架构可能有妥协
   - **风险**：保留部分技术债

3. **测试复杂**：
   - 需要测试新旧代码交互
   - **成本**：测试工作量增加

#### 4.3.3 适用场景

重构适用于以下场景：
- ✅ 现有代码**核心逻辑质量可接受**
- ✅ 问题在**代码组织方式**，不是核心技术
- ✅ 团队**资源有限**，需要快速交付
- ✅ **有时间压力**，不能暂停新功能开发

**lianghua的情况**：
- ✅ 领域逻辑质量可接受（`strategies/`、`factors/`）
- ✅ 问题在基础设施层（`DataCache`上帝类）
- ✅ 团队资源有限（看起来是1-3人）
- ✅ 有时间压力（V2功能规划）

**结论**：✅ **重构适合lianghua**

### 4.4 推荐方案：渐进式重构（Strangler Fig模式）

#### 4.4.1 Strangler Fig模式

**核心思想**：逐步"绞杀"旧系统，而非一次性替换。

```
旧系统 API → [Strangler Fig Proxy] → 新系统 API
              ↓
          逐步迁移流量
```

**实施步骤**：

1. **搭建新基础设施**（Phase 1）
   - 创建`shared/`共享内核
   - 实现Repository + UoW模式
   - 配置管理改为Pydantic Settings

2. **并行运行**（Phase 2-4）
   - 新旧代码共存
   - 通过Feature Flag控制流量
   - 对比新旧代码输出

3. **逐步切换**（Phase 5）
   - 迁移完一个模块，切换流量
   - 监控错误率、性能
   - 如有问题，回滚

4. **删除旧代码**（Phase 6）
   - 所有模块迁移完成
   - 删除Feature Flag
   - 清理旧代码

#### 4.4.2 时间估算

| 阶段 | 任务 | 时间 | 风险 |
|------|------|------|------|
| Phase 1 | 基础设施搭建 | 2周 | 低 |
| Phase 2 | 市场数据模块重构 | 3周 | 中 |
| Phase 3 | 因子+策略模块重构 | 4周 | 中 |
| Phase 4 | 回测模块重构 | 3周 | 中 |
| Phase 5 | 风险+预警模块重构 | 2周 | 低 |
| Phase 6 | 前端重构+删除旧代码 | 4周 | 高 |
| **总计** | | **18周（4.5个月）** | - |

**对比重建**：18周 vs 24-48周，**重构快2-3倍**。

---

## 5. 模块需求映射

### 5.1 用户需求 → 具体模块

基于`V2版本功能规划-v2.md`，映射用户需求到具体模块：

| 用户需求 | 功能模块 | 前端功能 | 后端功能 | 技术栈 | 模块目录 |
|---------|---------|---------|---------|--------|---------|
| **查看K线数据** | 市场数据模块 | K线图表页 | `/api/v1/market/kline` | FastAPI + DuckDB | `domains/market_data/` |
| **回测策略** | 回测模块 | 回测配置页+结果页 | `/api/v1/backtests` | FastAPI + vectorbt | `domains/backtest/` |
| **计算因子** | 因子模块 | 因子列表页+计算页 | `/api/v1/factors/calculate` | FastAPI + DuckDB | `domains/factor/` |
| **查看因子评价** | 因子模块 | 因子IC/IR分析页 | `/api/v1/factors/evaluate` | FastAPI + DuckDB | `domains/factor/` |
| **设置预警规则** | 预警模块 | 预警规则配置页 | `/api/v1/alerts/rules` | FastAPI + SQLite | `domains/alert/` |
| **查看预警事件** | 预警模块 | 预警事件列表页 | `/api/v1/alerts/events` | FastAPI + SQLite | `domains/alert/` |
| **风险管理** | 风险模块 | 风险监控页 | `/api/v1/risk/metrics` | FastAPI + DuckDB | `domains/risk/` |
| **组合管理** | 组合模块 | 组合持仓页 | `/api/v1/portfolio` | FastAPI + SQLite | `domains/portfolio/` |
| **滑点模型** | 回测模块 | 回测配置-滑点设置 | `/api/v1/backtests` | FastAPI + pandas | `domains/backtest/` |
| **基准对比** | 回测模块 | 回测结果-基准对比 | `/api/v1/backtests/{id}/benchmark` | FastAPI + quantstats | `domains/backtest/` |
| **PnL归因** | 回测模块 | 回测结果-PnL归因 | `/api/v1/backtests/{id}/attribution` | FastAPI + quantstats | `domains/backtest/` |
| **蒙特卡洛模拟** | 回测模块 | 回测结果-蒙特卡洛 | `/api/v1/backtests/{id}/monte-carlo` | FastAPI + scipy | `domains/backtest/` |

### 5.2 前后端功能需求详细映射

#### 5.2.1 市场数据模块

**前端功能需求**：

| 功能 | 页面 | 组件 | Hook | 服务 |
|------|------|------|------|------|
| K线图表展示 | `/market/kline` | `KLineChart.tsx` | `useKLineData.ts` | `marketService.ts` |
| 实时行情推送 | WebSocket | `RealtimeQuote.tsx` | `useWebSocket.ts` | `websocketClient.ts` |
| 历史数据查询 | `/market/history` | `HistoryDataTable.tsx` | `useHistoryData.ts` | `marketService.ts` |
| 板块信息查看 | `/market/sector` | `SectorList.tsx` | `useSectorData.ts` | `marketService.ts` |

**后端功能需求**：

| 功能 | API端点 | 服务 | Repository | 数据库 |
|------|---------|------|------------|--------|
| 获取K线数据 | `GET /api/v1/market/kline` | `MarketDataAppService` | `KLineRepository` | DuckDB |
| 获取实时行情 | `WebSocket /ws/market` | `MarketDataAppService` | `MarketDataRepository` | 富途API |
| 查询历史数据 | `GET /api/v1/market/history` | `MarketDataAppService` | `KLineRepository` | DuckDB |
| 获取板块信息 | `GET /api/v1/market/sector` | `MarketDataAppService` | `SectorRepository` | SQLite |

**模块目录结构**：

```
backend/
├── domains/
│   └── market_data/
│       ├── entities.py          # KLine, StockInfo, MarketSnapshot
│       ├── services.py         # MarketDataDomainService
│       ├── repositories.py     # MarketDataRepository (接口)
│       └── events.py          # MarketDataUpdated
├── applications/
│   └── market_data/
│       ├── services.py        # MarketDataAppService
│       └── dto.py             # KLineDTO, StockInfoDTO
├── infrastructure/
│   └── market_data/
│       ├── repositories.py    # DuckDBKLineRepository
│       ├── futu_client.py     # 富途API客户端
│       └── cache.py           # K线缓存
└── presentation/
    └── api/v1/
        └── market.py         # GET /api/v1/market/kline

frontend/
└── src/
    └── domains/
        └── market/
            ├── components/
            │   ├── KLineChart.tsx
            │   ├── RealtimeQuote.tsx
            │   └── SectorList.tsx
            ├── hooks/
            │   ├── useKLineData.ts
            │   ├── useWebSocket.ts
            │   └── useSectorData.ts
            ├── services/
            │   └── marketService.ts
            └── types/
                └── index.ts
```

#### 5.2.2 回测模块（核心模块）

**前端功能需求**：

| 功能 | 页面 | 组件 | Hook | 服务 |
|------|------|------|------|------|
| 回测配置 | `/backtest/config` | `BacktestConfig.tsx` | `useBacktestConfig.ts` | `backtestService.ts` |
| 回测结果列表 | `/backtest` | `BacktestList.tsx` | `useBacktestList.ts` | `backtestService.ts` |
| 回测详情 | `/backtest/:id` | `BacktestDetail.tsx` | `useBacktestDetail.ts` | `backtestService.ts` |
| 权益曲线图 | `/backtest/:id` | `EquityCurveChart.tsx` | `useEquityCurve.ts` | `backtestService.ts` |
| 交易记录表 | `/backtest/:id` | `TradeRecordTable.tsx` | `useTradeRecords.ts` | `backtestService.ts` |
| 基准对比 | `/backtest/:id/benchmark` | `BenchmarkComparison.tsx` | `useBenchmark.ts` | `backtestService.ts` |
| PnL归因 | `/backtest/:id/attribution` | `PnLAttribution.tsx` | `useAttribution.ts` | `backtestService.ts` |
| 蒙特卡洛模拟 | `/backtest/:id/monte-carlo` | `MonteCarloChart.tsx` | `useMonteCarlo.ts` | `backtestService.ts` |

**后端功能需求**：

| 功能 | API端点 | 服务 | Repository | 数据库 |
|------|---------|------|------------|--------|
| 运行回测 | `POST /api/v1/backtests` | `BacktestAppService` | `BacktestRepository` | SQLite |
| 查询回测列表 | `GET /api/v1/backtests` | `BacktestAppService` | `BacktestRepository` | SQLite |
| 查询回测详情 | `GET /api/v1/backtests/:id` | `BacktestAppService` | `BacktestRepository` | SQLite |
| 获取权益曲线 | `GET /api/v1/backtests/:id/equity` | `BacktestAppService` | `EquityCurveRepository` | SQLite |
| 基准对比 | `GET /api/v1/backtests/:id/benchmark` | `BacktestAppService` | `BenchmarkRepository` | DuckDB |
| PnL归因 | `GET /api/v1/backtests/:id/attribution` | `BacktestAppService` | `AttributionRepository` | DuckDB |
| 蒙特卡洛模拟 | `POST /api/v1/backtests/:id/monte-carlo` | `BacktestAppService` | `MonteCarloRepository` | DuckDB |

**模块目录结构**：

```
backend/
├── domains/
│   └── backtest/
│       ├── entities.py          # Backtest, EquityCurve, TradeRecord, Benchmark
│       ├── services.py         # BacktestDomainService (核心引擎)
│       ├── repositories.py     # BacktestRepository (接口)
│       └── events.py          # BacktestCompleted, AttributionGenerated
├── applications/
│   └── backtest/
│       ├── services.py        # BacktestAppService
│       └── dto.py            # BacktestDTO, EquityCurveDTO, TradeRecordDTO
├── infrastructure/
│   └── backtest/
│       ├── repositories.py    # SqliteBacktestRepository
│       ├── pnl_report.py      # PnL报告生成
│       ├── monte_carlo.py     # 蒙特卡洛模拟
│       └── slippage.py        # 滑点模型
└── presentation/
    └── api/v1/
        └── backtests.py      # POST /api/v1/backtests

frontend/
└── src/
    └── domains/
        └── backtest/
            ├── components/
            │   ├── BacktestConfig.tsx
            │   ├── BacktestList.tsx
            │   ├── BacktestDetail.tsx
            │   ├── EquityCurveChart.tsx
            │   ├── TradeRecordTable.tsx
            │   ├── BenchmarkComparison.tsx
            │   ├── PnLAttribution.tsx
            │   └── MonteCarloChart.tsx
            ├── hooks/
            │   ├── useBacktestConfig.ts
            │   ├── useBacktestList.ts
            │   ├── useBacktestDetail.ts
            │   ├── useEquityCurve.ts
            │   ├── useTradeRecords.ts
            │   ├── useBenchmark.ts
            │   ├── useAttribution.ts
            │   └── useMonteCarlo.ts
            ├── services/
            │   └── backtestService.ts
            └── types/
                └── index.ts
```

---

## 6. 代码实现思路

### 6.1 核心设计模式实现

#### 6.1.1 Repository模式（解决DataCache上帝类问题）

**问题**：`DataCache` 2000行，负责所有数据操作。

**解决方案**：拆分为多个Repository类。

**代码实现思路**：

```python
# domains/market_data/repositories.py (领域层 - 接口定义)
from abc import ABC, abstractmethod
from typing import List, Optional
from domains.market_data.entities import KLine, StockInfo

class MarketDataRepository(ABC):
    """市场数据仓储接口"""
    
    @abstractmethod
    async def get_kline(
        self, 
        code: str, 
        kline_type: str, 
        start: str, 
        end: str
    ) -> List[KLine]:
        """获取K线数据"""
        pass
    
    @abstractmethod
    async def save_kline(self, klines: List[KLine]) -> None:
        """保存K线数据"""
        pass
    
    @abstractmethod
    async def get_stock_info(self, code: str) -> Optional[StockInfo]:
        """获取股票信息"""
        pass

# infrastructure/market_data/repositories.py (基础设施层 - 实现)
import sqlite3
import duckdb
from domains.market_data.repositories import MarketDataRepository
from domains.market_data.entities import KLine, StockInfo

class DuckDBKLineRepository(MarketDataRepository):
    """K线数据仓储DuckDB实现（OLAP查询）"""
    
    def __init__(self, db_path: str):
        self.conn = duckdb.connect(db_path)
    
    async def get_kline(
        self, 
        code: str, 
        kline_type: str, 
        start: str, 
        end: str
    ) -> List[KLine]:
        """从DuckDB查询K线数据（快）"""
        query = """
            SELECT code, kline_type, time_key, open, high, low, close, volume
            FROM kline_cache
            WHERE code = ? AND kline_type = ? AND time_key BETWEEN ? AND ?
            ORDER BY time_key
        """
        result = self.conn.execute(query, [code, kline_type, start, end]).fetchdf()
        return [KLine.from_row(row) for _, row in result.iterrows()]
    
    async def save_kline(self, klines: List[KLine]) -> None:
        """保存K线数据到DuckDB"""
        df = pd.DataFrame([kline.to_dict() for kline in klines])
        self.conn.register("temp_kline", df)
        self.conn.execute("""
            INSERT INTO kline_cache
            SELECT * FROM temp_kline
            ON CONFLICT (code, kline_type, time_key) DO UPDATE SET
                open = EXCLUDED.open,
                high = EXCLUDED.high,
                low = EXCLUDED.low,
                close = EXCLUDED.close,
                volume = EXCLUDED.volume
        """)
        self.conn.unregister("temp_kline")

class SqliteMarketDataRepository(MarketDataRepository):
    """市场数据仓储SQLite实现（OLTP操作）"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
    
    async def get_stock_info(self, code: str) -> Optional[StockInfo]:
        """从SQLite查询股票信息"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            "SELECT * FROM stock_info WHERE code = ?", 
            (code,)
        )
        row = cursor.fetchone()
        conn.close()
        if row:
            return StockInfo.from_row(row)
        return None
```

**好处**：
- ✅ `DataCache` 2000行 → 多个Repository每个100-200行
- ✅ 领域层不依赖具体数据库（可以轻松切换DuckDB→PostgreSQL）
- ✅ 测试时可以mock Repository

#### 6.1.2 Unit of Work模式（解决事务管理问题）

**问题**：现有代码无事务管理，可能导致数据不一致。

**解决方案**：Unit of Work管理事务边界。

**代码实现思路**：

```python
# shared/infrastructure/unit_of_work.py
from abc import ABC, abstractmethod
from contextlib import asynccontextmanager
from typing import AsyncGenerator

class UnitOfWork(ABC):
    """工作单元接口"""
    
    @abstractmethod
    async def __aenter__(self):
        pass
    
    @abstractmethod
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass
    
    @abstractmethod
    async def commit(self):
        pass
    
    @abstractmethod
    async def rollback(self):
        pass

class SqliteUnitOfWork(UnitOfWork):
    """SQLite工作单元实现"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.connection = None
    
    async def __aenter__(self):
        self.connection = sqlite3.connect(self.db_path)
        self.connection.execute("BEGIN")
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            await self.rollback()
        else:
            await self.commit()
        self.connection.close()
    
    async def commit(self):
        self.connection.commit()
    
    async def rollback(self):
        self.connection.rollback()

# applications/backtest/services.py (应用层使用)
class BacktestAppService:
    def __init__(
        self, 
        uow: SqliteUnitOfWork, 
        backtest_repo: BacktestRepository
    ):
        self.uow = uow
        self.backtest_repo = backtest_repo
    
    async def run_backtest(self, request: RunBacktestRequest) -> BacktestResult:
        async with self.uow:  # 自动管理事务
            # 1. 获取K线数据
            klines = await self.market_data_repo.get_kline(...)
            
            # 2. 运行回测引擎
            backtest_result = self.backtest_engine.run(klines, request.strategy)
            
            # 3. 保存回测结果（如果下面抛出异常，事务自动回滚）
            backtest = Backtest.create(request, backtest_result)
            await self.backtest_repo.save(backtest)
            
            # 4. 保存权益曲线
            await self.equity_curve_repo.save(backtest.id, backtest_result.equity_curve)
        
        # 事务已提交，发布事件（不在事务内）
        await self.event_bus.publish(BacktestCompleted(backtest_id=backtest.id))
        
        return backtest_result
```

**好处**：
- ✅ 事务边界清晰（应用层控制）
- ✅ 异常自动回滚（数据安全）
- ✅ 事件发布在事务外（避免事务未提交就发布事件）

#### 6.1.3 依赖注入（解决全局变量问题）

**问题**：现有代码用全局变量+`set_market_deps`注入依赖。

**解决方案**：使用FastAPI的`Depends` + 依赖注入容器。

**代码实现思路**：

```python
# presentation/api/v1/deps.py (依赖注入配置)
from fastapi import Depends
from infrastructure.market_data.repositories import DuckDBKLineRepository
from infrastructure.backtest.repositories import SqliteBacktestRepository

# 创建Repository实例（单例）
kline_repo = DuckDBKLineRepository(db_path="data/quant_cache.duckdb")
backtest_repo = SqliteBacktestRepository(db_path="data/quant_cache.db")

# 依赖注入函数
async def get_kline_repo() -> DuckDBKLineRepository:
    return kline_repo

async def get_backtest_repo() -> SqliteBacktestRepository:
    return backtest_repo

# presentation/api/v1/backtests.py (API路由使用)
from fastapi import APIRouter, Depends
from applications.backtest.services import BacktestAppService
from domains.backtest.repositories import BacktestRepository

router = APIRouter()

@router.post("/api/v1/backtests")
async def run_backtest(
    request: RunBacktestRequest,
    backtest_repo: BacktestRepository = Depends(get_backtest_repo)
):
    # FastAPI自动注入backtest_repo
    app_service = BacktestAppService(backtest_repo=backtest_repo)
    result = await app_service.run_backtest(request)
    return ApiResponse.success(result)
```

**好处**：
- ✅ 依赖关系清晰（看函数签名就知道依赖什么）
- ✅ 易于测试（可以轻松替换mock）
- ✅ FastAPI原生支持（无需额外库）

### 6.2 数据库迁移（解决ALTER TABLE问题）

**问题**：现有Schema定义在`DataCache._init_db()`，用ALTER TABLE迁移。

**解决方案**：使用Alembic管理版本。

**代码实现思路**：

```python
# migrations/versions/001_create_initial_tables.py
"""create initial tables

Revision ID: 001
Revises: 
Create Date: 2026-06-16 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

revision = '001'
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    # Create kline_cache table
    op.create_table(
        'kline_cache',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('code', sa.String(10), nullable=False),
        sa.Column('kline_type', sa.String(10), nullable=False),
        sa.Column('time_key', sa.String(19), nullable=False),
        sa.Column('open', sa.Float()),
        sa.Column('high', sa.Float()),
        sa.Column('low', sa.Float()),
        sa.Column('close', sa.Float()),
        sa.Column('volume', sa.Integer()),
        sa.UniqueConstraint('code', 'kline_type', 'time_key', name='uq_kline')
    )
    op.create_index('idx_kline_code_type', 'kline_cache', ['code', 'kline_type'])
    
    # Create backtest_results table
    op.create_table(
        'backtest_results',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('strategy', sa.String(50), nullable=False),
        sa.Column('code', sa.String(10), nullable=False),
        # ... 其他字段
    )

def downgrade() -> None:
    op.drop_table('kline_cache')
    op.drop_table('backtest_results')
```

**迁移命令**：

```bash
# 初始化Alembic
alembic init migrations

# 生成迁移脚本（自动检测Schema变化）
alembic revision --autogenerate -m "create initial tables"

# 执行迁移
alembic upgrade head

# 回滚到上一个版本
alembic downgrade -1
```

**好处**：
- ✅ Schema版本化管理（可以回滚）
- ✅ 团队协作友好（每个人运行相同迁移）
- ✅ 自动检测变化（--autogenerate）

### 6.3 前端架构重组（解决按技术角色分包问题）

**问题**：前端按技术角色分包（`components/`、`hooks/`、`services/`）。

**解决方案**：重组为领域驱动架构。

**代码实现思路**：

```typescript
// 现有结构（问题）
frontend/src/
├── components/           // ❌ 所有组件混在一起
│   ├── KLineChart.tsx
│   ├── BacktestList.tsx
│   └── AlertRuleForm.tsx
├── hooks/               // ❌ 所有Hooks混在一起
│   ├── useKLineData.ts
│   ├── useBacktestList.ts
│   └── useAlertRules.ts
└── services/            // ❌ 所有服务混在一起
    ├── marketService.ts
    ├── backtestService.ts
    └── alertService.ts

// 目标结构（解决方案）
frontend/src/
└── domains/             // ✅ 按业务领域分包
    ├── market/
    │   ├── components/  // K线图表、实时行情等组件
    │   ├── hooks/       // useKLineData、useWebSocket等Hooks
    │   ├── services/     // marketService.ts
    │   └── types/       // KLine, StockInfo等类型
    ├── backtest/
    │   ├── components/  // BacktestList、EquityCurveChart等组件
    │   ├── hooks/       // useBacktestList、useBacktestDetail等Hooks
    │   ├── services/     // backtestService.ts
    │   └── types/       // Backtest, EquityCurve等类型
    └── alert/
        ├── components/  // AlertRuleForm、AlertEventList等组件
        ├── hooks/       // useAlertRules、useAlertEvents等Hooks
        ├── services/     // alertService.ts
        └── types/       // AlertRule, AlertEvent等类型
```

**迁移步骤**：

1. **创建新目录结构**（不删除旧代码）
   ```bash
   mkdir -p frontend/src/domains/market/{components,hooks,services,types}
   mkdir -p frontend/src/domains/backtest/{components,hooks,services,types}
   ```

2. **逐步迁移文件**（一次迁移一个领域）
   ```bash
   # 迁移市场数据领域
   mv frontend/src/components/KLineChart.tsx frontend/src/domains/market/components/
   mv frontend/src/hooks/useKLineData.ts frontend/src/domains/market/hooks/
   mv frontend/src/services/marketService.ts frontend/src/domains/market/services/
   ```

3. **更新导入路径**（使用IDE重构工具）
   ```typescript
   // 旧导入
   import { KLineChart } from '../components/KLineChart';
   
   // 新导入
   import { KLineChart } from '@/domains/market/components/KLineChart';
   ```

4. **删除旧目录**（所有文件迁移完成后）
   ```bash
   rm -rf frontend/src/components frontend/src/hooks frontend/src/services
   ```

**好处**：
- ✅ 业务逻辑内聚（找市场相关数据只需看`domains/market/`）
- ✅ 按领域团队分工明确（前端团队可按领域分组）
- ✅ 复用性强（领域组件可跨页面复用）

---

## 7. 风险与缓解措施

### 7.1 技术风险

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| **Repository模式引入性能问题** | DuckDB查询变慢 | 1. 使用连接池<br/>2. 添加查询缓存<br/>3. 性能测试对比 |
| **Alembic迁移脚本写错** | 数据库损坏 | 1. 迁移前备份数据库<br/>2. 在测试环境验证<br/>3. 准备回滚脚本 |
| **前端重组引入Bug** | 页面崩溃 | 1. 并行运行新旧代码<br/>2. 对比页面渲染结果<br/>3. 增加E2E测试 |

### 7.2 项目风险

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| **重构时间超预期** | 延迟交付V2功能 | 1. 拆分任务为小颗粒度<br/>2. 每个Phase不超过4周<br/>3. 优先级排序（核心功能优先） |
| **团队抗拒重构** | 进度缓慢 | 1. 架构设计评审会<br/>2. 示例代码+Workshop<br/>3. 逐步推进（不强制一次性理解） |
| **新旧代码并行复杂** | 维护成本高 | 1. 使用Feature Flag控制<br/>2. 设置并行期限（最多3个月）<br/>3. 自动化测试覆盖 |

### 7.3 业务风险

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| **重构期间无法添加新功能** | 失去市场机会 | 1. 重构与新功能并行（在新架构上开发）<br/>2. 优先重构核心模块（回测、因子）<br/>3. 非核心模块暂时不重构 |
| **用户数据丢失** | 用户流失 | 1. 数据库向后兼容（新旧代码操作同一数据库）<br/>2. 数据备份策略<br/>3. 灰度发布（先给内部用户用） |

---

## 8. 最终建议

### 8.1 推荐方案

**方案**：**渐进式重构（Strangler Fig模式）**

**理由**：
1. ✅ **技术栈变化小**：后端只新增3个依赖，前端零变化
2. ✅ **保留领域逻辑**：策略、因子、风控代码质量可接受，不需要重写
3. ✅ **风险可控**：并行运行，逐步切换，可回滚
4. ✅ **时间可控**：18周 vs 重建24-48周，快2-3倍

### 8.2 实施路线（修订版）

| 阶段 | 目标 | 主要任务 | 时间 | 风险 |
|------|------|---------|------|------|
| **Phase 1** | 基础设施搭建 | 1. 创建`shared/`共享内核<br/>2. 实现Repository + UoW模式<br/>3. 配置管理改为Pydantic Settings<br/>4. 引入Alembic管理数据库迁移 | 2周 | 低 |
| **Phase 2** | 市场数据模块重构 | 1. 实现`MarketDataRepository`<br/>2. 重构`MarketDataAppService`<br/>3. 更新API路由使用依赖注入<br/>4. 添加单元测试 | 3周 | 中 |
| **Phase 3** | 因子+策略模块重构 | 1. 实现`FactorRepository` + `StrategyRepository`<br/>2. 重构`FactorAppService` + `StrategyAppService`<br/>3. 更新API路由<br/>4. 添加集成测试 | 4周 | 中 |
| **Phase 4** | 回测模块重构（核心） | 1. 实现`BacktestRepository`<br/>2. 重构`BacktestDomainService`（核心引擎）<br/>3. 实现滑点/手续费模型<br/>4. 实现基准对比+PnL归因 | 4周 | 高 |
| **Phase 5** | 风险+预警+组合模块 | 1. 实现`RiskRepository` + `AlertRepository` + `PortfolioRepository`<br/>2. 重构应用服务<br/>3. 更新API路由 | 3周 | 中 |
| **Phase 6** | 前端重构+删除旧代码 | 1. 重组前端为领域驱动架构<br/>2. 使用orval重新生成API客户端<br/>3. 删除Feature Flag+旧代码<br/>4. 更新文档和测试 | 2周 | 中 |
| **总计** | | | **18周（4.5个月）** | - |

### 8.3 成功标准

**架构目标**：

| 目标 | 衡量标准 | 目标值 |
|------|---------|--------|
| **可维护性** | 单个类平均行数 | < 300行 |
| **可维护性** | 模块间依赖方向 | 100%符合分层规则（importlinter检查通过） |
| **可测试性** | 领域层单元测试覆盖率 | > 80% |
| **性能** | API P95响应时间 | < 500ms |
| **简单性** | 新开发者上手时间 | < 1周 |

**业务目标**：

| 目标 | 衡量标准 | 目标值 |
|------|---------|--------|
| **功能对等** | V2功能规划完成度 | 100% |
| **数据兼容** | 用户数据迁移成功率 | 100% |
| **用户满意度** | 用户反馈评分 | > 4.0/5.0 |

### 8.4 下一步行动

**立即行动**（本周）：

1. ✅ **评审本文档**：与团队评审可行性分析报告，收集反馈
2. ✅ **决策**：确认采用"渐进式重构"方案
3. ✅ **详细规划**：拆分Phase 1任务为具体Jira Ticket

**Phase 1启动**（下周）：

1. 创建`shared/`共享内核目录
2. 定义Repository接口（`domains/*/repositories.py`）
3. 实现SQLite/DuckDB Repository（`infrastructure/*/repositories.py`）
4. 配置Pydantic Settings（`config/settings.py`）
5. 初始化Alembic（`alembic init migrations`）

---

## 9. 总结

### 9.1 核心结论

1. **V3架构与现有技术栈高度吻合**：
   - 后端只新增3个依赖（Pydantic Settings、Alembic、importlinter）
   - 前端零变化（React Query、Zustand、Orval已在用）

2. **重建不如重构**：
   - 重建需要6-12个月达到功能对等，风险高
   - 重构需要18周完成架构升级，风险可控
   - **推荐**：渐进式重构（Strangler Fig模式）

3. **主要工作是重构代码组织方式**：
   - 不是引入新技术，而是重新组织现有代码
   - 核心领域逻辑（策略、因子、风控）保留
   - 基础设施层（DataCache上帝类）重构

### 9.2 关键风险与缓解

| 风险 | 缓解措施 |
|------|---------|
| 重构时间超预期 | 拆分任务为小颗粒度，每个Phase不超过4周 |
| 团队抗拒重构 | 架构设计评审会+示例代码+Workshop |
| 新旧代码并行复杂 | 使用Feature Flag+并行期限（最多3个月） |
| 用户数据丢失 | 数据库向后兼容+数据备份+灰度发布 |

### 9.3 最终建议

**立即启动Phase 1（基础设施搭建）**，目标：
1. 验证V3架构可行性（小范围试点）
2. 搭建Repository + UoW模式基础设施
3. 为后续Phase 2-6打下基础

**如果Phase 1成功（2周内完成）**，继续Phase 2-6。

**如果Phase 1失败**（遇到不可克服的技术障碍），重新评估是否重建。

---

**文档结束**

> **作者注**：本文档是可行性分析，非最终实施方案。实施时需要根据实际情况调整。
>
> **反馈渠道**：如有疑问或建议，请在GitHub Issues中讨论，或直接在文档中评论。
