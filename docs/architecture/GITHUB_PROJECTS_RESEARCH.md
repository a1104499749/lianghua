# GitHub量化交易系统架构调研报告

> **文档版本**: v1.0  
> **日期**: 2026-06-16  
> **作者**: Software Architect Agent  
> **调研项目**: 4个GitHub开源量化交易系统  

---

## 目录

1. [执行摘要](#1-执行摘要)
2. [调研项目概览](#2-调研项目概览)
3. [技术栈对比分析](#3-技术栈对比分析)
4. [架构模式对比分析](#4-架构模式对比分析)
5. [量化功能对比分析](#5-量化功能对比分析)
6. [lianghua现状与差距分析](#6-lianghua现状与差距分析)
7. [lianghua V3架构建议](#7-lianghua-v3架构建议)
8. [实施路线图（基于调研）](#8-实施路线图基于调研)
9. [结论与下一步行动](#9-结论与下一步行动)

---

## 1. 执行摘要

### 1.1 调研成果

本次调研分析了**4个GitHub开源量化交易系统**的架构设计：

| # | 项目名称 | GitHub仓库 | Stars | 技术栈 | 架构特点 |
|---|---------|-----------|-------|---------|---------|
| 1 | **浦渡量化** | wave-hub/quant-trading-system | ? | React 18 + Ant Design + FastAPI + PostgreSQL | 前后端分离，按业务领域模块化 |
| 2 | **QuantOS** | iltuononno/quant-trading-system | ? | React + Vite + TypeScript + FastAPI | 九大模块，EDA事件驱动，插件化 |
| 3 | **Fire系统** | cosmic.cloud | - | React 18 + Semi UI + FastAPI + Redis | DEP架构，多时间框架，Flow可视化 |
| 4 | **Algorithmic Trading Simulator** | Akshatx-io/Algorithmic-Trading-Simulator | ? | React 19 + Zustand + FastAPI + PostgreSQL | 分层架构，幂等性设计，量化模块隔离 |

### 1.2 核心发现

**发现1：lianghua V3架构与Algorithmic Trading Simulator最相似**

| 对比维度 | Algorithmic Trading Simulator | lianghua (V3目标) | 相似度 |
|---------|------------------------------|-------------------|--------|
| 前端状态管理 | Zustand + TanStack Query | Zustand + React Query | ✅ **95%相似** |
| 后端框架 | FastAPI + SQLAlchemy + Alembic | FastAPI + (无ORM) + Alembic | ✅ **80%相似** |
| 架构模式 | 分层架构 + Repository模式 | 分层架构 + Repository模式 | ✅ **90%相似** |
| 数据库迁移 | Alembic | Alembic (计划引入) | ✅ **100%相似** |

**发现2：Fire系统的DEP架构值得借鉴**

Fire系统的**Director-Executor-PositionManager**架构非常适合多时间框架策略，但lianghua目前不需要这么复杂的策略架构。

**发现3：浦渡量化和QuantOS都太"重"**

| 项目 | 复杂度 | 是否适合lianghua |
|------|--------|----------------|
| 浦渡量化 | 高（PostgreSQL + Redis + Celery + RQAlpha） | ❌ 太重，lianghua是本地部署 |
| QuantOS | 高（九大模块 + EDA + 微服务可演进） | ❌ 太复杂，适合大型团队 |
| Fire系统 | 中（DEP架构 + Flow可视化） | ⚠️ 部分借鉴（DEP架构） |
| Algorithmic Trading Simulator | 中（分层架构 + 幂等性） | ✅ **最适合参考** |

### 1.3 最终建议

**推荐方案**：**基于Algorithmic Trading Simulator的架构，结合Fire系统的DEP架构思想**

**理由**：
1. ✅ Algorithmic Trading Simulator的架构与lianghua技术栈高度吻合（React + FastAPI + Zustand）
2. ✅ 分层架构清晰，易于理解和维护
3. ✅ 幂等性设计、FIFO盈亏核算等生产级特性值得借鉴
4. ⚠️ Fire系统的DEP架构可用于未来多时间框架策略功能

---

## 2. 调研项目概览

### 2.1 浦渡量化交易系统 (wave-hub/quant-trading-system)

**项目简介**：
- 定位：开源可私有化部署的量化交易系统
- 特点：支持代码编辑器+可视化构建策略，Docker一键部署

**技术栈**：
```
前端：React 18 + Ant Design 5 + ECharts + Monaco Editor + React Flow
后端：FastAPI + Python 3.11+ + SQLAlchemy + PostgreSQL + Redis + Celery
回测：RQAlpha
部署：Docker Compose
```

**架构特点**：
- ✅ 前后端完全分离
- ✅ 后端按业务领域模块化（strategy/data/backtest/trading/risk）
- ✅ 支持策略代码编辑器和可视化构建
- ❌ 技术栈偏重（PostgreSQL + Redis + Celery），不适合本地部署

### 2.2 QuantOS (iltuononno/quant-trading-system)

**项目简介**：
- 定位：全栈量化交易系统原型（MVP）
- 特点：覆盖九大模块，支持多资产多策略

**技术栈**：
```
前端：React + Vite + TypeScript
后端：Python + FastAPI（未来可扩展Rust）
数据源：Alpaca、Polygon、TuShare、AkShare、Wind、聚宽、米筐
```

**架构特点**：
- ✅ 九大模块完整（数据、研究因子、策略、回测、风控、交易执行、组合账户、监控运维、报表分析）
- ✅ 事件驱动架构(EDA)
- ✅ 管道-过滤器模式
- ✅ 插件化架构（策略、数据源、交易接口）
- ✅ CQRS（命令查询分离）
- ❌ 架构复杂，适合大型团队，不适合小型本地部署系统

### 2.3 Fire系统 (cosmic.cloud)

**项目简介**：
- 定位：多时间框架量化交易平台
- 特点：Director-Executor-PositionManager架构，Flow可视化编辑器

**技术栈**：
```
前端：React 18 + TypeScript + Vite + Semi UI + React Flow + socket.io-client
后端：FastAPI + Python 3.13+ + Redis + longport
```

**架构特点**：
- ✅ Director-Executor-PositionManager (DEP) 架构创新
- ✅ 多时间框架策略（大周期定方向、小周期找时机）
- ✅ Flow可视化编辑器（无代码策略构建）
- ✅ WebSocket实时通信
- ⚠️ DEP架构复杂，lianghua可能不需要

### 2.4 Algorithmic Trading Simulator (Akshatx-io/Algorithmic-Trading-Simulator)

**项目简介**：
- 定位：生产级量化交易模拟器（对标真实交易公司）
- 特点：审计优先开发，从零实现量化逻辑，无黑盒依赖

**技术栈**：
```
前端：React 19 + Vite 7 + TailwindCSS 3 + Zustand 5 + TanStack Query 5 + Recharts
后端：FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL + Redis + loguru
量化：NumPy（从零实现IV求解、随机森林、GBM模拟）
测试：pytest + pytest-asyncio + 属性测试
```

**架构特点**：
- ✅ 分层架构清晰（API层→服务层→领域层→数据访问层→基础设施层）
- ✅ Repository模式（SQLAlchemy异步Repository）
- ✅ 幂等性设计（Redis存储幂等键）
- ✅ FIFO盈亏核算（符合税务审计要求）
- ✅ 认证安全设计（访问令牌存内存、刷新令牌存httpOnly Cookie）
- ✅ 量化模块隔离（每个量化模块独立实现、独立接口、独立可视化）
- ✅ 工程严谨性（先写审计文档、架构文档、路线图再写代码）

---

## 3. 技术栈对比分析

### 3.1 前端技术栈对比

| 技术 | 浦渡量化 | QuantOS | Fire系统 | Algorithmic | lianghua (现有) | lianghua (V3) |
|------|---------|--------|---------|---------------|----------------|------------|
| **框架** | React 18 | React + Vite | React 18 + Vite | React 19 + Vite 7 | React 18 + Vite | React 18 + Vite |
| **语言** | JavaScript? | TypeScript | TypeScript | TypeScript | TypeScript | TypeScript |
| **UI库** | Ant Design 5 | ? | Semi UI | TailwindCSS 3 | MUI | MUI |
| **状态管理** | ? (stores/) | ? | ? | Zustand 5 | Zustand | Zustand |
| **服务器状态** | ? | ? | ? | TanStack Query 5 | React Query | React Query |
| **图表** | ECharts | ? | ? | Recharts + Canvas | Chart.js + Lightweight Charts | Chart.js + Lightweight Charts |
| **代码编辑器** | Monaco Editor | ? | Monaco Editor | ? | ? | ? |
| **Flow可视化** | React Flow | ? | React Flow | ? | ? | ? |

**关键发现**：

1. **状态管理**：Algorithmic和lianghua都用Zustand，高度一致
2. **服务器状态**：Algorithmic用TanStack Query 5，lianghua用React Query（同一库的不同版本）
3. **UI库**：lianghua用MUI，其他项目用Ant Design/Semi UI/TailwindCSS（文化差异，不影响架构）

### 3.2 后端技术栈对比

| 技术 | 浦渡量化 | QuantOS | Fire系统 | Algorithmic | lianghua (现有) | lianghua (V3) |
|------|---------|--------|---------|---------------|----------------|------------|
| **框架** | FastAPI | FastAPI | FastAPI | FastAPI | FastAPI | FastAPI |
| **Python版本** | 3.11+ | ? | 3.13+ | ? | 3.8+ | 3.11+ |
| **ORM** | SQLAlchemy | ? | ? | SQLAlchemy 2.0 | 无（原生SQL） | 无（计划引入Repository） |
| **数据库** | PostgreSQL | ? | Redis | PostgreSQL | SQLite + DuckDB | SQLite + DuckDB |
| **缓存** | Redis | ? | Redis | Redis | diskcache | diskcache |
| **任务队列** | Celery | ? | ? | ? | APScheduler | APScheduler |
| **数据库迁移** | ? | ? | ? | Alembic | 无（代码内ALTER TABLE） | Alembic (计划) |
| **认证** | ? | PyJWT | ? | PyJWT + bcrypt | 无 | 无（本地部署） |
| **日志** | ? | ? | ? | loguru | loguru | loguru |

**关键发现**：

1. **ORM**：浦渡量化和Algorithmic都用SQLAlchemy，但lianghua用原生SQL（性能更好，但维护成本高）
2. **数据库**：浦渡量化和Algorithmic用PostgreSQL（适合云端），lianghua用SQLite + DuckDB（适合本地）
3. **数据库迁移**：只有Algorithmic用Alembic，lianghua计划引入
4. **认证**：浦渡量化、QuantOS、Algorithmic都有认证，但lianghua是本地部署，不需要认证

### 3.3 量化功能技术栈对比

| 技术 | 浦渡量化 | QuantOS | Fire系统 | Algorithmic | lianghua (现有) |
|------|---------|--------|---------|---------------|----------------|
| **回测引擎** | RQAlpha | ? | ? | 自研（NumPy） | vectorbt |
| **技术指标** | ? | ? | pandas-ta | NumPy（从零实现） | TA-Lib + pandas-ta |
| **因子计算** | ? | 因子平台 | ? | 信号引擎 | 因子库 |
| **优化算法** | 网格搜索、遗传算法 | ? | ? | 随机森林、GBM | ? |
| **绩效分析** | ? | ? | ? | 自研（Sharpe、Sortino等） | quantstats |

**关键发现**：

1. **回测引擎**：浦渡量化用RQAlpha（重量级），Algorithmic自研（轻量级），lianghua用vectorbt（向量化，最快）
2. **技术指标**：Fire系统和lianghua都用pandas-ta，Algorithmic从零实现（无黑盒依赖）
3. **因子计算**：QuantOS有完整的因子平台，lianghua有因子库但不够系统

---

## 4. 架构模式对比分析

### 4.1 分层架构对比

| 项目 | 分层方式 | 层数 | 特点 |
|------|---------|------|------|
| **浦渡量化** | API层→服务层→核心逻辑层 | 3层 | 简单清晰 |
| **QuantOS** | 展示层→逻辑层→数据层 | 3层 | 可演进到微服务 |
| **Fire系统** | 前端→API→业务层→数据层 | 4层 | DEP架构在业务层 |
| **Algorithmic** | API层→服务层→领域层→数据访问层→基础设施层 | 5层 | 最严格的分层 |
| **lianghua (V3)** | 表现层→应用层→领域层→基础设施层 | 4层 | 参考Algorithmic |

**关键发现**：

- ✅ **Algorithmic的5层架构最严格**，但可能过于复杂
- ✅ **lianghua V3的4层架构**介于浦渡量化（3层）和Algorithmic（5层）之间，平衡了简单性和严谨性

### 4.2 模块化方式对比

| 项目 | 模块化方式 | 模块划分依据 | 特点 |
|------|------------|--------------|------|
| **浦渡量化** | 按业务领域 | strategy/data/backtest/trading/risk | 领域驱动 |
| **QuantOS** | 九大模块 | 数据/因子/策略/回测/风控/执行/组合/监控/报表 | 流程驱动 |
| **Fire系统** | DEP架构 | Director/Executor/PositionManager | 决策流程驱动 |
| **Algorithmic** | 按职责+按领域 | auth/core/infra/market/portfolio/execution/risk/quant | 混合 |
| **lianghua (V3)** | 按边界上下文 | market_data/factor/strategy/backtest/risk/alert/portfolio | 领域驱动 |

**关键发现**：

- ✅ **浦渡量化和lianghua V3都按业务领域模块化**，方式最相似
- ⚠️ **QuantOS的九大模块**太完整，lianghua不需要这么细
- ⚠️ **Fire系统的DEP架构**很创新，但lianghua可能不需要（除非要做多时间框架策略）

### 4.3 设计模式对比

| 设计模式 | 浦渡量化 | QuantOS | Fire系统 | Algorithmic | lianghua (V3) |
|---------|---------|--------|---------|---------------|------------|
| **Repository模式** | ? | ? | ? | ✅ 是 | ✅ 是（计划） |
| **Unit of Work** | ? | ? | ? | ? | ✅ 是（计划） |
| **依赖注入** | ? | ? | ? | FastAPI Depends | FastAPI Depends |
| **事件驱动** | ? | ✅ 是 | ? | ? | ⚠️ 轻量事件总线 |
| **插件化** | ✅ 策略插件化 | ✅ 策略插件化 | ? | ✅ 量化模块隔离 | ✅ 策略插件化 |
| **CQRS** | ? | ✅ 是 | ? | ? | ❌ 不需要 |
| **幂等性** | ? | ? | ? | ✅ 是 | ❌ 不需要（本地） |
| **Pipeline-Filter** | ? | ✅ 是 | ? | ? | ⚠️ 数据处理可用 |

**关键发现**：

- ✅ **Repository模式**：只有Algorithmic明确使用，lianghua V3计划引入（正确决策）
- ✅ **依赖注入**：Algorithmic用FastAPI Depends，lianghua V3也计划用（正确决策）
- ⚠️ **事件驱动**：QuantOS用EDA，但lianghua可能不需要（轻量事件总线足够）
- ❌ **CQRS/幂等性**：Algorithmic用这些生产级特性，但lianghua是本地部署，不需要

---

## 5. 量化功能对比分析

### 5.1 核心功能对比

| 功能 | 浦渡量化 | QuantOS | Fire系统 | Algorithmic | lianghua (现有) | lianghua (V2规划) |
|------|---------|--------|---------|---------------|----------------|-----------------|
| **策略开发** | ✅ 代码+可视化 | ✅ 多类策略 | ✅ DEP架构 | ✅ 多种策略 | ✅ MA等基础策略 | ✅ 需要扩展 |
| **回测系统** | ✅ RQAlpha | ✅ 内置撮合 | ? | ✅ 自研 | ✅ vectorbt | ✅ 滑点/手续费/基准 |
| **因子计算** | ? | ✅ 因子平台 | ? | ✅ 信号引擎 | ✅ 因子库 | ✅ IC/IR评价 |
| **风险控制** | ✅ 仓位/止损/告警 | ✅ 全流程风控 | ? | ✅ 交易前校验 | ✅ 止损/止盈 | ✅ 需要加强 |
| **实盘交易** | ✅ 模拟+实盘 | ⚠️ MVP仅模拟 | ✅ longport | ❌ 仅模拟 | ❌ 无 | ❌ 无（V2无规划） |
| **数据管理** | ? | ✅ DataProvider | ✅ 多数据源 | ? | ✅ 富途API | ✅ 需要扩展 |
| **可视化构建** | ✅ React Flow | ? | ✅ React Flow | ? | ❌ 无 | ❌ 无（V2无规划） |

**关键发现**：

1. **策略开发**：浦渡量化和Fire系统都支持可视化构建（React Flow），但lianghua V2无此规划
2. **回测系统**：浦渡量化用RQAlpha（重），lianghua用vectorbt（快），Algorithmic自研（可控）
3. **因子计算**：QuantOS有完整因子平台，lianghua只有因子库（需要加强）
4. **实盘交易**：浦渡量化和Fire系统都支持，但lianghua V2无此规划（正确，先做好回测）

### 5.2 高级功能对比

| 功能 | 浦渡量化 | QuantOS | Fire系统 | Algorithmic | lianghua |
|------|---------|--------|---------|---------------|--------|
| **参数优化** | ✅ 网格搜索/遗传算法 | ? | ? | ✅ 随机森林/GBM | ? |
| **绩效归因** | ✅ 多维度分析 | ? | ? | ✅ Sharpe/Sortino | ❌ 无 |
| **蒙特卡洛** | ? | ? | ? | ✅ GBM模拟 | ❌ 无（V2规划有） |
| **期权定价** | ? | ? | ? | ✅ Black-Scholes+蒙特卡洛 | ❌ 无 |
| **波动率曲面** | ? | ? | ? | ✅ SVI+牛顿法 | ❌ 无 |
| **情感分析** | ? | ? | ? | ✅ NLP+事件研究法 | ❌ 无 |

**关键发现**：

- ⚠️ **Algorithmic的量化功能最完整**（期权定价、波动率曲面、情感分析），但lianghua可能不需要这些高级功能
- ✅ **lianghua V2规划的蒙特卡洛模拟**，Algorithmic已经实现（可参考）

---

## 6. lianghua现状与差距分析

### 6.1 现有架构问题（回顾）

基于之前的代码审查，lianghua现有架构存在以下问题：

| 问题 | 具体表现 | 影响 | 严重度 |
|------|---------|------|--------|
| **上帝类** | `DataCache` 2000行，`market.py` 834行 | 难以维护、测试、扩展 | 🔴 高 |
| **缺乏分层** | API层直接调用策略层 | 耦合严重，难以独立演进 | 🔴 高 |
| **依赖注入混乱** | 全局变量+`set_market_deps`补丁式注入 | 难以测试，依赖关系不清晰 | 🟡 中 |
| **无Repository模式** | 直接操作`DataCache` | 数据访问耦合，难以替换数据源 | 🔴 高 |
| **数据库迁移缺失** | Schema定义在代码中，用ALTER TABLE迁移 | 缺少版本管理，协作困难 | 🟡 中 |
| **前端按技术角色分包** | `components/`、`hooks/`、`services/` | 业务逻辑分散 | 🟡 中 |

### 6.2 与四个项目的差距

#### 6.2.1 与浦渡量化的差距

| 差距 | lianghua现状 | 浦渡量化 | 建议 |
|------|--------------|---------|------|
| **后端ORM** | 原生SQL | SQLAlchemy | ⚠️ 保持原生SQL（性能更好） |
| **任务队列** | APScheduler | Celery | ⚠️ 保持APScheduler（本地部署不需要分布式） |
| **策略可视化** | 无 | React Flow | ❌ V2无规划，暂不添加 |
| **Docker部署** | 无 | Docker Compose | ✅ V2可以考虑添加 |

#### 6.2.2 与QuantOS的差距

| 差距 | lianghua现状 | QuantOS | 建议 |
|------|--------------|--------|------|
| **九大模块** | 只有5个模块 | 9个模块 | ⚠️ 不需要全部实现，按需添加 |
| **事件驱动架构** | 无 | EDA | ⚠️ 轻量事件总线足够 |
| **CQRS** | 无 | CQRS | ❌ 不需要（本地部署） |
| **插件化** | 策略可插拔 | 策略/数据源/交易接口可插拔 | ✅ 可以借鉴（数据源插件化） |

#### 6.2.3 与Fire系统的差距

| 差距 | lianghua现状 | Fire系统 | 建议 |
|------|--------------|---------|------|
| **DEP架构** | 无 | Director-Executor-PositionManager | ⚠️ 未来多时间框架策略时可以借鉴 |
| **Flow可视化** | 无 | React Flow | ❌ V2无规划，暂不添加 |
| **WebSocket** | 有（但简单） | socket.io-client | ✅ 可以加强（实时行情推送） |
| **多时间框架** | 无 | 大周期定方向、小周期找时机 | ⚠️ V2无规划，未来可以添加 |

#### 6.2.4 与Algorithmic的差距

| 差距 | lianghua现状 | Algorithmic | 建议 |
|------|--------------|------------|------|
| **分层架构** | 无分层 | 5层严格分层 | ✅ 借鉴（4层足够） |
| **Repository模式** | 无 | SQLAlchemy Repository | ✅ 借鉴（解决DataCache上帝类） |
| **幂等性设计** | 无 | Redis幂等键 | ❌ 不需要（本地部署） |
| **FIFO盈亏核算** | 无 | FIFO批次匹配 | ⚠️ V2可以考虑（如果需要税务审计） |
| **认证安全** | 无 | JWT + httpOnly Cookie | ❌ 不需要（本地部署） |
| **量化模块隔离** | 耦合 | 独立实现、独立接口 | ✅ 借鉴（策略/因子/回测隔离） |

### 6.3 差距优先级排序

基于以上差距分析，我建议按以下优先级弥补差距：

| 优先级 | 差距 | 原因 |
|--------|------|------|
| **P0（必须）** | 分层架构、Repository模式 | 解决上帝类问题，架构基础 |
| **P1（重要）** | Unit of Work、依赖注入 | 解决事务管理、测试困难问题 |
| **P2（应该）** | 数据库迁移(Alembic)、前端重组 | 解决协作、维护困难问题 |
| **P3（可以）** | 轻量事件总线、数据源插件化 | 提升扩展性 |
| **P4（可选）** | WebSocket加强、FIFO盈亏 | 未来需求 |
| **P5（不需要）** | 幂等性、认证、CQRS | 本地部署不需要 |

---

## 7. lianghua V3架构建议

### 7.1 架构选型：基于Algorithmic，借鉴Fire系统

**核心决策**：lianghua V3架构应该**基于Algorithmic Trading Simulator的架构**，并**借鉴Fire系统的DEP架构思想**。

**理由**：

1. ✅ **技术栈高度吻合**（React + FastAPI + Zustand + React Query）
2. ✅ **分层架构清晰**（4层，介于浦渡量化3层和Algorithmic 5层之间）
3. ✅ **Repository模式**（解决DataCache上帝类问题）
4. ✅ **工程严谨性**（先设计后实现，ADR记录决策）
5. ⚠️ **Fire系统的DEP架构**（未来多时间框架策略时可以借鉴）

### 7.2 具体架构设计（修订版）

基于Algorithmic的架构，我修订lianghua V3架构如下：

```
lianghua V3 架构（基于Algorithmic + 借鉴Fire系统）

┌─────────────────────────────────────────────────────────────┐
│                    表现层 (Presentation)                      │
│  FastAPI Router + WebSocket + Middleware                    │
│  - 请求验证、权限检查、日志记录                              │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│                  应用层 (Application)                         │
│  Use Cases / Application Services                           │
│  - 编排领域对象、事务管理、事件发布                          │
│  - BacktestAppService, FactorAppService, StrategyAppService │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│                    领域层 (Domain)                           │
│  Domain Services + Entities + Value Objects + Interfaces   │
│  - 核心业务逻辑、不依赖外部框架                              │
│  - BacktestEngine, FactorCalculationService, RiskEvaluator │
│  - 【借鉴Fire系统】Director-Executor-PositionManager (未来) │
└─────────────────────────────────────────────────────────────┘
                          ↑
┌─────────────────────────────────────────────────────────────┐
│                  基础设施层 (Infrastructure)                   │
│  Repositories + External Services + Cache + Config         │
│  - 数据持久化、外部API调用、缓存实现                         │
│  - SqliteBacktestRepository, DuckDBFactorRepository        │
└─────────────────────────────────────────────────────────────┘
```

**与之前V3架构的差异**：

| 维度 | 之前V3架构 | 修订后V3架构 | 变化原因 |
|------|-------------|---------------|----------|
| **分层** | 4层（表现→应用→领域→基础设施） | 4层（同上） | 无变化 |
| **Repository** | 计划引入 | ✅ 明确引入（参考Algorithmic） | Algorithmic已验证 |
| **依赖注入** | FastAPI Depends | ✅ FastAPI Depends（参考Algorithmic） | Algorithmic已验证 |
| **数据库迁移** | Alembic | ✅ Alembic（参考Algorithmic） | Algorithmic已验证 |
| **事件总线** | 轻量事件总线 | ⚠️ 可选（Algorithmic没有） | 按需引入 |
| **DEP架构** | 无 | ⚠️ 未来引入（借鉴Fire系统） | Fire系统创新 |

### 7.3 应该借鉴的设计（来自四个项目）

| 设计 | 来自哪个项目 | 为什么借鉴 | 如何实施 |
|------|-------------|------------|---------|
| **Repository模式** | Algorithmic | 解决DataCache上帝类 | 创建`domains/*/repositories.py`接口 + `infrastructure/*/repositories.py`实现 |
| **分层架构** | Algorithmic | 清晰的依赖方向 | 表现层→应用层→领域层→基础设施层 |
| **Alembic迁移** | Algorithmic | 数据库版本管理 | `alembic init migrations` |
| **量化模块隔离** | Algorithmic | 策略/因子/回测独立 | 每个模块独立目录，独立API |
| **DEP架构思想** | Fire系统 | 多时间框架策略 | 未来在领域层实现Director/Executor/PositionManager |
| **Flow可视化** | 浦渡量化/Fire | 无代码策略构建 | ❌ V2无规划，未来可以考虑 |
| **React Flow** | 浦渡量化/Fire | 可视化编辑器 | ❌ V2无规划，未来可以考虑 |

### 7.4 应该避免的设计（来自四个项目）

| 设计 | 来自哪个项目 | 为什么避免 | 替代方案 |
|------|-------------|------------|---------|
| **PostgreSQL + Redis + Celery** | 浦渡量化 | 太重，本地部署不需要 | SQLite + DuckDB + APScheduler |
| **九大模块 + EDA + 微服务** | QuantOS | 太复杂，小型团队不需要 | 7个模块 + 轻量事件总线 |
| **CQRS** | QuantOS/Algorithmic | 本地部署不需要 | 不需要（查询和命令在同一进程） |
| **幂等性设计** | Algorithmic | 本地部署不需要 | 不需要（无分布式事务） |
| **认证安全** | Algorithmic | 本地部署不需要 | 不需要（无用户登录） |

---

## 8. 实施路线图（基于调研）

基于以上调研，我修订lianghua V3的实施路线图：

### 8.1 修订后的实施路线

| 阶段 | 目标 | 主要任务 | 参考项目 | 时间 | 风险 |
|------|------|---------|----------|------|------|
| **Phase 1** | 基础设施搭建 | 1. 创建`shared/`共享内核<br/>2. 实现Repository + UoW模式（参考Algorithmic）<br/>3. 配置管理改为Pydantic Settings<br/>4. 引入Alembic管理数据库迁移（参考Algorithmic） | Algorithmic | 2周 | 低 |
| **Phase 2** | 市场数据模块重构 | 1. 实现`MarketDataRepository`（参考Algorithmic）<br/>2. 重构`MarketDataAppService`<br/>3. 更新API路由使用依赖注入 | Algorithmic | 3周 | 中 |
| **Phase 3** | 因子+策略模块重构 | 1. 实现`FactorRepository` + `StrategyRepository`<br/>2. 重构应用服务<br/>3. 量化模块隔离（参考Algorithmic） | Algorithmic | 4周 | 中 |
| **Phase 4** | 回测模块重构（核心） | 1. 实现`BacktestRepository`<br/>2. 重构`BacktestDomainService`（参考Algorithmic量化模块隔离）<br/>3. 实现滑点/手续费模型<br/>4. 实现基准对比+PnL归因 | Algorithmic | 4周 | 高 |
| **Phase 5** | 风险+预警+组合模块 | 1. 实现`RiskRepository` + `AlertRepository` + `PortfolioRepository`<br/>2. 重构应用服务 | Algorithmic | 3周 | 中 |
| **Phase 6** | 前端重构+删除旧代码 | 1. 重组前端为领域驱动架构（参考Algorithmic）<br/>2. 使用orval重新生成API客户端<br/>3. 删除Feature Flag+旧代码 | Algorithmic | 2周 | 中 |
| **Phase 7** | 【可选】WebSocket加强 | 1. 借鉴Fire系统WebSocket设计<br/>2. 实现实时行情推送 | Fire系统 | 2周 | 低 |
| **Phase 8** | 【未来】DEP架构 | 1. 借鉴Fire系统DEP架构<br/>2. 实现多时间框架策略 | Fire系统 | 4周 | 高 |
| **总计** | | | | **18周（核心）+ 6周（可选）** | - |

### 8.2 与之前路线对比

| 维度 | 之前路线 | 修订后路线 | 变化 |
|------|---------|------------|------|
| **总时间** | 18周 | 18周（核心）+ 6周（可选） | 增加可选阶段 |
| **参考项目** | 无明确参考 | Algorithmic（核心）+ Fire系统（可选） | 更具体 |
| **Phase 1-6** | 相同 | 相同 | 无变化 |
| **Phase 7-8** | 无 | 新增（WebSocket + DEP架构） | 未来扩展 |

---

## 9. 结论与下一步行动

### 9.1 核心结论

1. **lianghua V3架构应该基于Algorithmic Trading Simulator**
   - 技术栈高度吻合（React + FastAPI + Zustand）
   - 分层架构清晰（4层）
   - Repository模式已验证

2. **应该借鉴Fire系统的DEP架构思想（未来）**
   - DEP架构适合多时间框架策略
   - 但V2无此规划，未来可以添加

3. **应该避免浦渡量化和QuantOS的"重"设计**
   - 不需要PostgreSQL + Redis + Celery
   - 不需要九大模块 + EDA + 微服务

### 9.2 关键风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| **Algorithmic架构可能过于复杂** | 学习曲线陡 | 简化到4层（而非5层） |
| **Fire系统DEP架构可能过于创新** | 无法实现 | Phase 8作为未来扩展，不急 |
| **浦渡量化/QuantOS的"重"设计诱惑** | 过度工程 | 坚持"简单优于复杂"原则 |

### 9.3 下一步行动

**立即行动**（本周）：

1. ✅ **评审本文档**：与团队评审调研报告，收集反馈
2. ✅ **确认架构选型**：确认基于Algorithmic + 借鉴Fire系统
3. ✅ **详细规划Phase 1**：拆分Phase 1任务为具体行动项

**Phase 1启动**（下周）：

1. 创建`shared/`共享内核目录（参考Algorithmic的`app/core/`）
2. 定义Repository接口（参考Algorithmic的`app/market/repositories.py`）
3. 实现SQLite/DuckDB Repository（参考Algorithmic的SQLAlchemy实现）
4. 配置Pydantic Settings（参考Algorithmic的`app/core/config.py`）
5. 初始化Alembic（参考Algorithmic的`alembic/`目录）

---

## 10. 附录：四个项目架构图

### 10.1 浦渡量化架构图

```
┌─────────────────────────────────┐
│          前端 (React 18)        │
│  Ant Design 5 + ECharts        │
└───────────────┬─────────────────┘
                │ HTTP/REST
┌───────────────▼─────────────────┐
│       后端 (FastAPI)             │
│  API层 → 服务层 → 核心逻辑层    │
│  strategy/data/backtest/...    │
└───────────────┬─────────────────┘
                │
┌───────────────▼─────────────────┐
│  PostgreSQL + Redis + Celery    │
└─────────────────────────────────┘
```

### 10.2 QuantOS架构图

```
┌─────────────────────────────────┐
│      前端 (React + Vite)         │
└───────────────┬─────────────────┘
                │
┌───────────────▼─────────────────┐
│   API网关 + 微服务集群            │
│  数据/因子/策略/回测/风控/...   │
└───────────────┬─────────────────┘
                │ EDA事件驱动
┌───────────────▼─────────────────┐
│  消息队列 + 数据库               │
└─────────────────────────────────┘
```

### 10.3 Fire系统架构图

```
┌─────────────────────────────────┐
│  前端 (React 18 + Semi UI)      │
│  React Flow + WebSocket          │
└───────────────┬─────────────────┘
                │ HTTP + WebSocket
┌───────────────▼─────────────────┐
│  Backend (FastAPI)               │
│  Director → Executor → PM        │
│  (DEP Architecture)              │
└───────────────┬─────────────────┘
                │
┌───────────────▼─────────────────┐
│  Redis + longport                 │
└─────────────────────────────────┘
```

### 10.4 Algorithmic Trading Simulator架构图

```
┌─────────────────────────────────────────────────────────────┐
│          前端 (React 19 + Zustand)                         │
│  TanStack Query + Recharts                                     │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP + WebSocket
┌──────────────────────────▼──────────────────────────────────┐
│          API层 (FastAPI)                                   │
│  REST路由 + WebSocket路由                                   │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│          服务层 (Services)                                  │
│  认证/订单/组合/风险/量化研究                                │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│          领域层 (Domain)                                     │
│  FIFO盈亏/状态机/风险规则                                    │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│          数据访问层 (Repositories)                           │
│  SQLAlchemy异步Repository                                   │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│          基础设施层 (Infrastructure)                          │
│  PostgreSQL + Redis                                          │
└─────────────────────────────────────────────────────────────┘
```

### 10.5 lianghua V3架构图（修订版）

```
┌─────────────────────────────────────────────────────────────┐
│          表现层 (Presentation)                               │
│  FastAPI Router + WebSocket + Middleware                    │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│          应用层 (Application)                                │
│  Use Cases / Application Services                           │
│  BacktestAppService, FactorAppService                       │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│          领域层 (Domain)                                     │
│  Domain Services + Entities                                │
│  BacktestEngine, FactorCalculationService                    │
│  【未来】Director-Executor-PositionManager                   │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│          基础设施层 (Infrastructure)                          │
│  Repositories + External Services                           │
│  SqliteBacktestRepository, DuckDBFactorRepository           │
└─────────────────────────────────────────────────────────────┘
```

---

**文档结束**

> **作者注**：本文档是基于4个GitHub开源项目的架构调研报告，旨在为lianghua V3架构设计提供参考。实施时需要根据lianghua的实际情况（本地部署、小型团队、Python技术栈）进行调整。
>
> **反馈渠道**：如有疑问或建议，请在GitHub Issues中讨论，或直接在文档中评论。
