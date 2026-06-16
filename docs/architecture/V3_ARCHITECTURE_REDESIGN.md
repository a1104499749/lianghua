# lianghua V3 系统架构重设计文档

> **文档版本**: v3.0  
> **日期**: 2026-06-16  
> **作者**: Software Architect Agent  
> **状态**: 草案（待评审）  
> **目标**: 根本重新设计架构，而非在旧代码上"打补丁"

---

## 目录

1. [现有架构问题深度分析](#1-现有架构问题深度分析)
2. [同类项目架构调研](#2-同类项目架构调研)
3. [V3 架构愿景与目标](#3-v3-架构愿景与目标)
4. [端到端架构设计（前后端一体）](#4-端到端架构设计前后端一体)
5. [分层架构详细设计](#5-分层架构详细设计)
6. [领域建模与边界上下文](#6-领域建模与边界上下文)
7. [关键技术决策（ADRs）](#7-关键技术决策adrs)
8. [数据库架构重设计](#8-数据库架构重设计)
9. [前端架构重设计](#9-前端架构重设计)
10. [迁移实施路线](#10-迁移实施路线)

---

## 1. 现有架构问题深度分析

### 1.1 核心问题清单

基于深度代码审查（`market.py` 834行、`data_cache.py` 2000+行、`event_engine.py` 856行、`strategies/base.py` 399行等），现有系统存在以下**根本性架构问题**：

| 问题类别 | 具体问题 | 代码证据 | 影响 |
|---------|---------|---------|------|
| **上帝类（God Class）** | `DataCache` 类2000+行，负责所有数据操作 | `data_cache.py` 全文 | 难以维护、测试、扩展 |
| **上帝类（God Class）** | `market.py` API路由834行，包含市场数据、回测、异常检测等 | `web/api/market.py` 全文 | 违反单一职责原则 |
| **缺乏分层架构** | API层直接调用策略层（`from strategies.ma_strategy import backtest_ma_strategy`） | `market.py` 第165、245行 | 层跨越，耦合严重 |
| **依赖注入混乱** | 使用全局变量 `_cache`、`_futu_client_getter`，通过 `set_market_deps` 注入 | `market.py` 第32-48行 | 依赖关系不清晰，难以测试 |
| **无Repository模式** | 直接操作 `DataCache` 对象，无抽象接口 | 全项目 | 数据访问耦合，难以替换数据源 |
| **数据库Schema分散** | Schema定义在 `DataCache._init_db()` 方法中，迁移逻辑在代码中 | `data_cache.py` 第39-357行 | 缺少版本管理，协作困难 |
| **前端状态管理混乱** | 前端使用 React Query + Context，但状态同步机制不清晰 | `frontend/src/contexts/` | 数据流不清晰 |
| **API响应格式不统一** | 部分API返回 `{code, data, message}`，部分直接返回数据 | `market.py` 多处 | 前端处理逻辑复杂 |
| **错误处理不一致** | 使用 `handle_api_exceptions` 装饰器，但部分API未使用 | `api_utils.py` | 错误体验不一致 |
| **策略回测逻辑耦合** | `BaseStrategy.backtest()` 方法300+行，包含交易模拟、风控、权益计算 | `strategies/base.py` 第57-358行 | 难以扩展回测引擎 |

### 1.2 架构坏味道（Architecture Smells）

#### 1.2.1 上帝类（God Class） - `DataCache`

**问题**：`DataCache` 类负责所有数据缓存操作，包括：
- K线数据缓存（200行）
- 资金流缓存（30行）
- 板块信息缓存（20行）
- 异常事件存储（20行）
- 回测结果存储（20行）
- 预警规则操作（50行）
- 统计结果操作（100行）
- 因子结果缓存（50行）
- 交易记录操作（100行）
- 财务数据操作（150行）
- 级联删除（50行）

**总代码量**：2000+行

**违反原则**：单一职责原则（SRP）、接口隔离原则（ISP）

**重构方向**：拆分为多个Repository类（`KLineRepository`、`CapitalFlowRepository`、`BacktestRepository`等）

#### 1.2.2 层跨越（Layer Breach） - API直接调用策略

**问题**：在 `market.py` 的API路由中，直接导入并调用策略模块：
```python
# market.py 第165行
from strategies.ma_strategy import add_ma_columns

# market.py 第245行
from strategies.ma_strategy import backtest_ma_strategy, multi_period_ma_backtest
```

**违反原则**：依赖倒置原则（DIP）、分层架构

**重构方向**：API层 → 应用层 → 领域层，禁止API层直接调用领域层

#### 1.2.3 全局状态（Global State） - 依赖注入混乱

**问题**：使用模块级全局变量，通过 `set_market_deps` 函数注入依赖：
```python
# market.py 第32-48行
_cache = None
_futu_client_getter = None
_broadcast_progress = None
_broadcast_backtest_result = None
_broadcast_anomaly = None

def set_market_deps(cache, futu_client_getter, broadcast_progress=None, ...):
    global _cache, _futu_client_getter, ...
    _cache = cache
    _futu_client_getter = futu_client_getter
    ...
```

**违反原则**：依赖注入原则、可测试性

**重构方向**：使用依赖注入容器（如 `dependency-injector` 或 FastAPI的 `Depends`）

#### 1.2.4 数据库迁移缺失（Missing DB Migration）

**问题**：数据库schema定义在 `DataCache._init_db()` 方法中，版本升级时通过代码中的 `ALTER TABLE` 实现迁移：
```python
# data_cache.py 第163-176行
for col_name, col_type in required_columns.items():
    try:
        cursor.execute(f"SELECT {col_name} FROM stat_results LIMIT 1")
    except Exception:
        logger.info(f"Migrating stat_results table: adding {col_name} column...")
        cursor.execute(f"ALTER TABLE stat_results ADD COLUMN {col_name} {col_type}")
```

**违反原则**：数据库版本管理、协作开发

**重构方向**：使用Alembic进行数据库迁移管理

---

## 2. 同类项目架构调研

### 2.1 vnpy（VeighNa）架构分析

**项目类型**：Python开源量化交易平台

**架构特点**：
1. **事件驱动架构（EDA）**：核心为 `EventEngine`，所有模块通过事件通信
2. **主引擎模式**：`MainEngine` 统一管理网关和应用模块
3. **可插拔模块**：Gateway（交易接口）和App（量化应用）可独立加载
4. **分层设计**：
   - 底层：事件引擎
   - 中层：交易接口、策略引擎
   - 上层：UI、RPC服务

**优点**：
- 模块化程度高，易于扩展
- 事件驱动解耦效果好
- 支持多市场交易

**缺点**：
- 事件驱动复杂度高，调试困难
- 对新手不友好

**对lianghua的启示**：
- ✅ 采用事件驱动架构实现模块解耦
- ✅ 使用主引擎（MainEngine）统一管理模块
- ❌ 但vnpy的事件驱动过于复杂，lianghua可简化为"领域事件+事件总线"

### 2.2 Backtrader架构分析

**项目类型**：Python回测框架

**架构特点**：
1. **Cerebro引擎**：总调度器，管理所有组件
2. **策略模式**：`bt.Strategy` 基类，用户继承实现策略
3. **数据源抽象**：`DataFeed` 支持多数据源
4. **指标库**：`Indicators` 内置122种指标
5. **分析器**：`Analyzers` 回测结果分析

**优点**：
- 策略编写简单
- 回测引擎设计优秀
- 文档完善

**缺点**：
- 不支持实盘交易（需扩展）
- 数据源扩展性有限

**对lianghua的启示**：
- ✅ 采用 `Cerebro` 类似的引擎模式
- ✅ 策略作为一等公民（First-class citizen）
- ✅ 指标库设计值得借鉴

### 2.3 QuantConnect Lean架构分析

**项目类型**：C#/Python算法交易引擎

**架构特点**：
1. **模块化插件架构**：所有组件可插拔
2. **事件驱动**：核心引擎围绕事件流
3. **算法框架层**：`Algorithm.Framework` 提供标准化框架
4. **多语言支持**：C# 和 Python
5. **云原生**：支持本地和云端运行

**优点**：
- 架构最先进，模块化程度最高
- 支持最广泛（股票、外汇、期权、期货、crypto）
- 社区活跃

**缺点**：
- 复杂度极高
- 学习曲线陡峭

**对lianghua的启示**：
- ✅ 算法框架层设计（将通用逻辑抽象为框架）
- ✅ 模块化插件架构
- ❌ 但Lean过于复杂，lianghua应保持简单

### 2.4 架构对比总结

| 维度 | vnpy | Backtrader | QuantConnect Lean | **lianghua V3（目标） |
|------|------|------------|-------------------|---------------------|
| **架构模式** | 事件驱动 + 主引擎 | Cerebro引擎 + 策略 | 模块化插件 + 事件驱动 | **分层模块化 + 轻量事件驱动** |
| **模块化程度** | 高 | 中 | 极高 | **高** |
| **复杂度** | 中 | 低 | 极高 | **中（追求简单）** |
| **扩展性** | 高 | 中 | 极高 | **高** |
| **适用场景** | 实盘交易 | 回测研究 | 生产级量化 | **本地量化分析+回测** |

**lianghua V3 架构决策**：
- 采用 **分层模块化单体**（非微服务，非六边形）
- 引入 **轻量事件总线**（非vnpy的复杂EDA）
- 借鉴 **Backtrader的Cerebro引擎** 设计回测引擎
- 保持 **简单**（比Lean简单，比Backtrader更完整）

---

## 3. V3 架构愿景与目标

### 3.1 架构愿景

> "构建一个**简单、可扩展、低重复代码**的量化分析系统，让开发者能够轻松添加新功能，让系统能够演进而不需要重写。"

### 3.2 架构目标

| 目标 | 说明 | 衡量标准 |
|------|------|----------|
| **可维护性** | 代码清晰分层，职责单一 | 单个类不超过300行，单个模块不超过10个类 |
| **可扩展性** | 新增功能不需修改现有代码 | 新增策略/因子/指标只需添加新文件，不需修改旧代码 |
| **可测试性** | 领域逻辑独立于基础设施 | 领域层单元测试覆盖率 > 80% |
| **性能** | 本地部署，响应快速 | API响应时间 < 500ms（P95） |
| **简单性** | 架构模式易于理解 | 新开发者上手时间 < 1周 |

### 3.3 架构原则

1. **分层清晰**：表现层 → 应用层 → 领域层 → 基础设施层
2. **依赖倒置**：领域层定义接口，基础设施层实现
3. **单一职责**：每个类、每个模块只做一件事
4. **开放封闭**：对扩展开放，对修改封闭
5. **接口隔离**：客户端不应依赖它不需要的接口
6. **轻量事件**：使用进程内事件总线，非分布式消息队列
7. **前后端一体**：前端和后端作为一个整体系统设计

---

## 4. 端到端架构设计（前后端一体）

### 4.1 系统全貌（C4 Model - System Context）

```mermaid
graph TB
    User[👤 用户<br/>量化分析师] -->|HTTPS + WebSocket| FE[🎨 前端<br/>React + TypeScript]
    FE -->|REST API + WebSocket| BE[⚙️ 后端<br/>FastAPI + Python]
    BE -->|API调用| FutuAPI[📡 富途 OpenAPI]
    BE -->|SQL查询| SQLite[(🗄️ SQLite<br/>OLTP数据库)]
    BE -->|分析查询| DuckDB[(🦆 DuckDB<br/>OLAP数据库)]
    BE -->|缓存| DiskCache[💾 DiskCache<br/>文件系统缓存]
    
    style User fill:#e1f5fe,stroke:#01579b
    style FE fill:#fff3e0,stroke:#e65100
    style BE fill:#e8f5e9,stroke:#1b5e20
    style SQLite fill:#f3e5f5,stroke:#4a148c
    style DuckDB fill:#f3e5f5,stroke:#4a148c
```

### 4.2 端到端请求流程（End-to-End Request Flow）

**场景**：用户在前端查看某股票的回测结果

```mermaid
sequenceDiagram
    participant U as 用户
    participant FE as 前端<br/>(React)
    participant API as 后端API<br/>(FastAPI)
    participant AS as 应用服务<br/>(BacktestAppService)
    participant DE as 领域引擎<br/>(BacktestEngine)
    participant Repo as 仓储<br/>(BacktestRepository)
    participant DB as 数据库<br/>(SQLite)
    
    U->>FE: 点击"运行回测"
    FE->>API: POST /api/v1/backtests<br/>{code, strategy, params}
    API->>API: 验证请求参数
    API->>AS: backtestAppService.run_backtest(request)
    AS->>AS: 开启事务 (UnitOfWork)
    AS->>Repo: backtestRepo.find_stock_and_strategy(code, strategy)
    Repo->>DB: SELECT * FROM kline_cache...
    DB-->>Repo: 返回K线数据
    Repo-->>AS: 返回K线DataFrame
    AS->>DE: backtestEngine.run_backtest(df, strategy, params)
    DE->>DE: 计算交易信号
    DE->>DE: 模拟交易（含风控）
    DE->>DE: 计算绩效指标
    DE-->>AS: 返回BacktestResult
    AS->>Repo: backtestRepo.save(result)
    Repo->>DB: INSERT INTO backtest_results...
    DB-->>Repo: 返回ID
    AS->>AS: 提交事务
    AS-->>API: 返回BacktestResultDTO
    API-->>FE: 200 OK {code:0, data: result}
    FE->>FE: 更新UI显示回测结果
    FE-->>U: 展示回测报告
```

### 4.3 前后端一体化设计

**核心思想**：前端和后端不是分离的系统，而是一个**统一的用户体验系统**。

#### 4.3.1 前端架构（Frontend Architecture）

```
frontend/
├── src/
│   ├── app/                    # 应用层（Next.js App Router）
│   │   ├── (main)/               # 主布局路由组
│   │   │   ├── backtest/         # 回测页面
│   │   │   ├── factor/           # 因子页面
│   │   │   ├── strategy/         # 策略页面
│   │   │   └── portfolio/        # 组合页面
│   │   ├── api/                 # API路由（BFF - Backend For Frontend）
│   │   └── layout.tsx           # 根布局
│   ├── domains/               # 领域层（按业务领域拆分）
│   │   ├── backtest/
│   │   │   ├── components/      # 回测领域组件
│   │   │   ├── hooks/           # 回测领域Hooks
│   │   │   ├── services/        # 回测领域服务（API调用）
│   │   │   └── types/          # 回测领域类型
│   │   ├── factor/
│   │   ├── strategy/
│   │   └── portfolio/
│   ├── shared/                # 共享层
│   │   ├── components/         # 通用组件
│   │   ├── hooks/              # 通用Hooks
│   │   ├── services/           # 通用服务（apiClient）
│   │   └── utils/              # 通用工具
│   └── infrastructure/        # 基础设施层
│       ├── api/                # API客户端（orval生成）
│       ├── cache/              # 客户端缓存
│       └── monitoring/         # 性能监控
```

**关键设计决策**：
1. **领域驱动的前端架构**：`domains/` 按业务领域拆分，非按技术角色拆分
2. **BFF模式**：`app/api/` 作为Backend For Frontend，聚合后端API
3. **类型安全**：使用 `orval` 从OpenAPI生成TypeScript类型

#### 4.3.2 后端架构（Backend Architecture）

（详见第5章）

#### 4.3.3 前后端契约（Frontend-Backend Contract）

**API设计原则**：
1. **Resource-Oriented**：`/api/v1/backtests`、`/api/v1/factors`
2. **HTTP语义**：GET（查询）、POST（创建）、PUT（更新）、DELETE（删除）
3. **统一响应格式**：
   ```json
   {
     "code": 0,
     "data": { ... },
     "message": "success",
     "request_id": "req_123abc",
     "timestamp": "2026-06-16T12:00:00Z"
   }
   ```
4. **错误格式统一**：
   ```json
   {
     "code": 40001,
     "message": "Invalid parameter: fast_period must be >= 2",
     "details": { "field": "fast_period", "value": 1, "constraint": "min=2" }
   }
   ```

**API版本管理**：
- URL路径版本化：`/api/v1/backtests`
- 未来升级：`/api/v2/backtests`

---

## 5. 分层架构详细设计

### 5.1 四层架构（Four-Layer Architecture）

```
┌─────────────────────────────────────────────────────────────┐
│                 表现层 (Presentation Layer)                  │
│  FastAPI Routers + WebSocket + Middleware                │
│  - 请求验证（Pydantic）                               │
│  - 权限检查（未来）                                    │
│  - 响应格式化                                        │
└─────────────────────────────────────────────────────────────┘
                          ↓ DTOs
┌─────────────────────────────────────────────────────────────┐
│                 应用层 (Application Layer)                   │
│  Use Cases / Application Services                        │
│  - 编排领域对象                                        │
│  - 事务管理（UnitOfWork）                              │
│  - 事件发布（EventBus）                                │
└─────────────────────────────────────────────────────────────┘
                          ↓ Domain Objects
┌─────────────────────────────────────────────────────────────┐
│                   领域层 (Domain Layer)                     │
│  Domain Services + Entities + Value Objects             │
│  - 核心业务逻辑（不依赖外部框架）                       │
│  - 领域事件定义                                        │
│  - 仓储接口定义                                        │
└─────────────────────────────────────────────────────────────┘
                          ↑ Interfaces
┌─────────────────────────────────────────────────────────────┐
│               基础设施层 (Infrastructure Layer)               │
│  Repositories + External Services + Cache              │
│  - 数据持久化（SQLite/DuckDB）                        │
│  - 外部API调用（富途OpenAPI）                          │
│  - 缓存实现（DiskCache）                               │
└─────────────────────────────────────────────────────────────┘
```

### 5.2 依赖规则（Dependency Rule）

**核心规则**：依赖只能从外向内，内圈不知道外圈的存在。

```
Presentation Layer (外圈)
       ↓ 依赖
Application Layer
       ↓ 依赖
Domain Layer (内圈)
       ↑ 实现接口
Infrastructure Layer (外圈)
```

**代码示例**：

```python
# ✅ 正确：领域层定义接口，基础设施层实现
# domains/backtest/repositories.py (领域层)
from abc import ABC, abstractmethod
from typing import List
from domains.backtest.entities import Backtest

class BacktestRepository(ABC):
    @abstractmethod
    async def save(self, backtest: Backtest) -> Backtest:
        pass

# infrastructure/backtest/repositories.py (基础设施层)
class SqliteBacktestRepository(BacktestRepository):
    def __init__(self, db_path: str):
        self.db_path = db_path
    
    async def save(self, backtest: Backtest) -> Backtest:
        # SQLite实现
        pass

# ❌ 错误：领域层直接依赖基础设施
# domains/backtest/services.py (领域层)
import sqlite3  # ❌ 领域层不应该导入基础设施
```

### 5.3 模块组织（Module Organization）

**按边界上下文（Bounded Context）分包**：

```
backend/
├── config/                          # 配置层
│   ├── __init__.py
│   ├── settings.py                   # Pydantic Settings
│   ├── market.py                    # 市场数据配置
│   ├── factor.py                     # 因子配置
│   └── backtest.py                  # 回测配置
│
├── shared/                          # 共享内核
│   ├── domain/                      # 共享领域对象
│   │   ├── models.py               # Stock, Money, Period
│   │   ├── values.py               # StockCode, KLineType
│   │   └── exceptions.py          # 共享异常
│   ├── application/                 # 共享应用逻辑
│   │   ├── dto.py                 # 基础DTO
│   │   └── interfaces.py          # 共享接口
│   ├── infrastructure/              # 共享基础设施
│   │   ├── logging.py             # 日志工具
│   │   ├── caching.py             # 缓存抽象
│   │   ├── retry.py               # 重试装饰器
│   │   └── database.py            # 数据库连接
│   └── utils/                     # 共享工具
│       ├── datetime.py
│       └── math.py
│
├── domains/                        # 领域层（按边界上下文）
│   │
│   ├── market_data/               # 市场数据上下文
│   │   ├── entities.py            # KLine, Stock, MarketData
│   │   ├── services.py            # MarketDataDomainService
│   │   ├── repositories.py        # MarketDataRepository (接口)
│   │   └── events.py             # MarketDataUpdated
│   │
│   ├── factor/                   # 因子上下文
│   │   ├── entities.py            # Factor, FactorValue, FactorEvaluation
│   │   ├── services.py            # FactorDomainService
│   │   ├── repositories.py        # FactorRepository (接口)
│   │   └── events.py             # FactorCalculated
│   │
│   ├── strategy/                 # 策略上下文
│   │   ├── entities.py            # Strategy, Signal, OptimizationResult
│   │   ├── services.py            # StrategyDomainService
│   │   ├── repositories.py        # StrategyRepository (接口)
│   │   └── events.py             # SignalGenerated
│   │
│   ├── backtest/                 # 回测上下文
│   │   ├── entities.py            # Backtest, EquityCurve, Benchmark
│   │   ├── services.py            # BacktestDomainService (核心引擎)
│   │   ├── repositories.py        # BacktestRepository (接口)
│   │   └── events.py             # BacktestCompleted
│   │
│   ├── risk/                     # 风险上下文
│   │   ├── entities.py            # RiskMetrics, StopLoss, PositionSizer
│   │   ├── services.py            # RiskDomainService
│   │   ├── repositories.py        # RiskRepository (接口)
│   │   └── events.py             # RiskBreached
│   │
│   ├── alert/                    # 预警上下文
│   │   ├── entities.py            # AlertRule, AlertEvent
│   │   ├── services.py            # AlertDomainService
│   │   ├── repositories.py        # AlertRepository (接口)
│   │   └── events.py             # AlertTriggered
│   │
│   └── portfolio/                # 组合上下文（新功能）
│       ├── entities.py             # Portfolio, Position, PnL
│       ├── services.py             # PortfolioDomainService
│       ├── repositories.py         # PortfolioRepository (接口)
│       └── events.py              # PositionChanged
│
├── applications/                   # 应用层（按边界上下文）
│   ├── market_data/
│   │   ├── services.py           # MarketDataAppService
│   │   └── dto.py               # Request/Response DTOs
│   ├── factor/
│   ├── strategy/
│   ├── backtest/
│   ├── risk/
│   ├── alert/
│   └── portfolio/
│
├── infrastructure/                # 基础设施层（按边界上下文）
│   ├── market_data/
│   │   ├── repositories.py      # SqliteMarketDataRepository
│   │   ├── futu_client.py      # 富途API客户端
│   │   └── cache.py             # K线缓存
│   ├── factor/
│   ├── strategy/
│   ├── backtest/
│   ├── risk/
│   ├── alert/
│   └── portfolio/
│
├── presentation/                  # 表现层（FastAPI路由）
│   ├── api/
│   │   ├── v1/
│   │   │   ├── backtests.py    # /api/v1/backtests
│   │   │   ├── factors.py      # /api/v1/factors
│   │   │   ├── strategies.py   # /api/v1/strategies
│   │   │   └── ...
│   │   └── deps.py            # 依赖注入（FastAPI Depends）
│   ├── middleware/
│   │   ├── logging.py          # 请求日志
│   │   ├── error_handler.py    # 全局异常处理器
│   │   └── performance.py     # 性能监控
│   └── main.py                # FastAPI应用入口
│
└── event_bus/                     # 轻量事件总线（进程内）
    ├── __init__.py
    ├── bus.py                   # EventBus核心
    └── handlers.py              # 事件处理器注册
```

---

## 6. 领域建模与边界上下文

### 6.1 事件风暴（Event Storming）结果

**核心领域事件**：

| 事件ID | 事件名称 | 触发条件 | 触发者 |
|---------|---------|---------|---------|
| MDE-001 | MarketDataUpdated | K线数据更新 | 富途API/数据导入 |
| MDE-002 | MarketClosed | 市场收盘 | 调度器 |
| FE-001 | FactorCalculated | 因子计算完成 | 因子引擎 |
| FE-002 | FactorEvaluated | 因子评价完成 | 因子评价器 |
| SE-001 | SignalGenerated | 策略生成信号 | 策略引擎 |
| SE-002 | OptimizationCompleted | 参数优化完成 | 优化器 |
| BE-001 | BacktestCompleted | 回测完成 | 回测引擎 |
| BE-002 | AttributionGenerated | 归因分析完成 | 归因引擎 |
| RE-001 | RiskBreached | 风险限额触发 | 风控引擎 |
| RE-002 | StopLossTriggered | 止损触发 | 止损引擎 |
| AE-001 | AlertTriggered | 预警触发 | 预警引擎 |
| AE-002 | AlertCooling | 预警冷却中 | 预警引擎 |
| PE-001 | PositionOpened | 持仓建仓 | 组合管理器 |
| PE-002 | PositionClosed | 持仓平仓 | 组合管理器 |

### 6.2 边界上下文映射（Context Mapping）

```mermaid
graph LR
    MDC[市场数据上下文] -->|K线数据| FC[因子上下文]
    MDC -->|实时行情| BE[回测上下文]
    MDC -->|行情快照| RE[风险上下文]
    FC -->|因子值| SC[策略上下文]
    FC -->|因子评价| BE
    SC -->|交易信号| BE
    BE -->|回测结果| RE
    BE -->|持仓记录| PC[组合上下文]
    RE -->|风险事件| AE[预警上下文]
    
    style MDC fill:#e3f2fd,stroke:#1976d2
    style FC fill:#e8f5e9,stroke:#388e3c
    style SC fill:#fff3e0,stroke:#f57c00
    style BE fill:#fce4ec,stroke:#c2185b
    style RE fill:#f3e5f5,stroke:#7b1fa2
    style AE fill:#ffebee,stroke:#d32f2f
    style PC fill:#e0f2f1,stroke:#00796b
```

### 6.3 聚合边界（Aggregate Boundaries）

**每个边界上下文的聚合根**：

| 边界上下文 | 聚合根 | 聚合内实体 | 不变条件（Invariant） |
|------------|--------|-------------|---------------------------|
| **市场数据** | MarketData | KLine, StockInfo, MarketSnapshot | K线数据按时间递增，不复写历史 |
| **因子** | Factor | FactorValue, FactorEvaluation, FactorScore | 因子值计算完后才能评价 |
| **策略** | Strategy | Signal, OptimizationResult, ParameterSet | 信号生成后才可优化 |
| **回测** | Backtest | EquityCurve, TradeRecord, Benchmark | 权益曲线单调非减（无止损时） |
| **风险** | RiskProfile | RiskMetrics, StopLossRule, PositionSizer | 风险限额不可超 |
| **预警** | AlertRule | AlertEvent, CooldownTimer | 同规则触发需冷却 |
| **组合** | Portfolio | Position, PnL, CashFlow | 持仓市值 ≤ 总权益 |

---

## 7. 关键技术决策（ADRs）

### ADR-001: 采用分层模块化单体架构

**状态**: 已接受（Accepted）

**上下文**：
- 需要设计一个可扩展、易维护的量化软件系统架构
- 用户明确要求：不需要太复杂（排除微服务、六边形架构），维护简单、扩展性强

**决策**：
采用**分层模块化单体（Layered Modular Monolith）**架构：
1. 四层架构：表现层 → 应用层 → 领域层 → 基础设施层
2. 按边界上下文分包：market_data, factor, strategy, backtest, risk, alert, portfolio
3. 依赖倒置：领域层定义接口，基础设施层实现

**后果**：

| 正面 | 负面 |
|------|------|
| ✅ 简单易懂，新成员容易上手 | ⚠️ 模块间仍在同一进程，未来拆分需重构 |
| ✅ 局部独立性，可独立开发测试 | ⚠️ 需严格遵循依赖规则（用importlinter强制） |
| ✅ 性能更好（无网络开销） | |
| ✅ 部署简单（单个进程） | |

**合规检查**：
- 使用 `importlinter` 强制分层依赖规则
- 模块间只允许通过 `applications/dto.py` 通信

---

### ADR-002: 使用Repository + Unit of Work模式

**状态**: 已接受（Accepted）

**上下文**：
- 当前 `DataCache` 类2000+行，直接操作SQLite，缺乏抽象
- 难以测试（需真实数据库）
- 难以替换数据源（如从SQLite迁移到PostgreSQL）

**决策**：
引入**Repository模式**和**Unit of Work模式**：
1. Repository：为每个聚合定义数据访问接口，基础设施层实现
2. Unit of Work：管理事务边界，确保原子性

**后果**：

| 正面 | 负面 |
|------|------|
| ✅ 领域层独立，不依赖具体数据库 | ⚠️ 代码量增加（需定义接口和实现） |
| ✅ 可测试性：可轻松mock Repository | ⚠️ 学习曲线：团队需理解这两个模式 |
| ✅ 数据一致性：UoW保证事务原子性 | |

**实现示例**：

```python
# domains/backtest/repositories.py
class BacktestRepository(ABC):
    @abstractmethod
    async def save(self, backtest: Backtest) -> Backtest:
        pass

# infrastructure/backtest/repositories.py
class SqliteBacktestRepository(BacktestRepository):
    def __init__(self, db_path: str):
        self.db_path = db_path
    
    async def save(self, backtest: Backtest) -> Backtest:
        # SQLite实现
        pass
```

---

### ADR-003: 配置管理采用Pydantic Settings

**状态**: 已接受（Accepted）

**上下文**：
- 当前配置在 `config.py` 中，使用plain Python dict
- 类型不安全，缺乏验证，不支持环境变量覆盖

**决策**：
采用 **Pydantic Settings** 管理配置：
1. 每个上下文有独立的Settings类
2. 支持从 `.env` 文件、环境变量、默认值加载
3. 类型安全 + 自动验证

**后果**：

| 正面 | 负面 |
|------|------|
| ✅ 类型安全：IDE自动补全 | ⚠️ 需学习Pydantic Settings |
| ✅ 自动验证：启动时发现配置错误 | ⚠️ 迁移成本：需重构config.py |
| ✅ 环境隔离：dev/test/prod配置分离 | |

---

### ADR-004: 使用轻量事件总线（进程内）

**状态**: 已接受（Accepted）

**上下文**：
- 模块间需要通信（如回测完成后自动生成报告）
- 不想引入分布式消息队列（如RabbitMQ），增加复杂度

**决策**：
使用**进程内事件总线**（Event Bus）：
1. 领域事件通过EventBus发布
2. 事件处理器同步执行（非异步消息队列）
3. 未来如需跨进程，可替换为Redis Streams

**后果**：

| 正面 | 负面 |
|------|------|
| ✅ 简单：无外部依赖 | ⚠️ 事件处理失败会影响主流程 |
| ✅ 解耦：模块间无直接依赖 | ⚠️ 不支持跨进程（未来需升级） |
| ✅ 可测试：可验证事件发布 | |

**实现示例**：

```python
# event_bus/bus.py
class EventBus:
    def __init__(self):
        self._handlers: Dict[str, List[Callable]] = {}
    
    def subscribe(self, event_type: str, handler: Callable[[DomainEvent], None]):
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)
    
    def publish(self, event: DomainEvent):
        event_type = event.event_type()
        for handler in self._handlers.get(event_type, []):
            handler(event)

# 使用
event_bus = EventBus()
event_bus.subscribe("BacktestCompleted", lambda e: generate_report(e.backtest_id))
```

---

### ADR-005: 前端采用领域驱动架构

**状态**: 已接受（Accepted）

**上下文**：
- 当前前端按技术角色分包（`components/`, `hooks/`, `services/`）
- 导致业务逻辑分散，难以维护

**决策**：
前端采用**领域驱动架构**：
1. `domains/` 按业务领域拆分（backtest/, factor/, strategy/）
2. 每个领域内包含 `components/`, `hooks/`, `services/`, `types/`
3. 使用BFF模式聚合后端API

**后果**：

| 正面 | 负面 |
|------|------|
| ✅ 业务逻辑内聚，易于查找 | ⚠️ 需要重构现有前端代码 |
| ✅ 按领域团队分工明确 | ⚠️ 学习曲线：前端开发者需理解DDD |
| ✅ 复用性强：领域组件可跨页面复用 | |

---

## 8. 数据库架构重设计

### 8.1 双库架构（继续采用）

**OLTP库（SQLite）**：
- 用途：事务处理（回测记录、交易记录、预警规则）
- 特点：写多读少，强一致性

**OLAP库（DuckDB）**：
- 用途：分析查询（因子计算、绩效分析）
- 特点：读多写少，弱一致性OK

### 8.2 Schema版本管理（使用Alembic）

**当前问题**：Schema定义在 `DataCache._init_db()` 中，无版本管理

**解决方案**：使用 **Alembic** 管理SQLite schema迁移

**迁移脚本示例**：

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
        sa.Column('code', sa.String(), nullable=False),
        sa.Column('kline_type', sa.String(), nullable=False),
        sa.Column('time_key', sa.String(), nullable=False),
        sa.Column('open', sa.Float()),
        sa.Column('high', sa.Float()),
        sa.Column('low', sa.Float()),
        sa.Column('close', sa.Float()),
        sa.Column('volume', sa.Integer()),
        sa.UniqueConstraint('code', 'kline_type', 'time_key', name='uq_kline')
    )
    op.create_index('idx_kline_code_type', 'kline_cache', ['code', 'kline_type'])

def downgrade() -> None:
    op.drop_table('kline_cache')
```

### 8.3 仓储实现（Repository Implementation）

**示例：BacktestRepository的SQLite实现**

```python
# infrastructure/backtest/repositories.py
class SqliteBacktestRepository(BacktestRepository):
    def __init__(self, db_path: str):
        self.db_path = db_path
    
    def _get_conn(self):
        return sqlite3.connect(self.db_path)
    
    async def save(self, backtest: Backtest) -> Backtest:
        conn = self._get_conn()
        cursor = conn.execute("""
            INSERT INTO backtest_results
            (strategy, code, kline_type, total_trades, win_trades, ...)
            VALUES (?, ?, ?, ?, ?, ...)
        """, (
            backtest.strategy_name,
            backtest.code,
            backtest.kline_type,
            backtest.total_trades,
            backtest.win_trades,
            ...
        ))
        backtest.id = cursor.lastrowid
        conn.commit()
        conn.close()
        return backtest
    
    async def find_by_id(self, id: str) -> Optional[Backtest]:
        conn = self._get_conn()
        cursor = conn.execute("SELECT * FROM backtest_results WHERE id=?", (id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return Backtest.from_row(row)
        return None
```

---

## 9. 前端架构重设计

### 9.1 当前前端问题

| 问题 | 代码证据 | 影响 |
|------|---------|------|
| **按技术角色分包** | `components/`, `hooks/`, `services/` | 业务逻辑分散 |
| **状态管理混乱** | 多个Context平行，无统一状态管理 | 数据流不清晰 |
| **API客户端分散** | `api/` 下多个文件直接调用axios | 难以维护API契约 |
| **类型不安全** | 部分API返回 `any` | 重构时易出错 |

### 9.2 目标前端架构

**原则**：
1. **领域驱动**：按业务领域分包，非按技术角色
2. **类型安全**：使用orval生成TypeScript类型
3. **状态集中**：使用React Query + Zustand管理状态
4. **性能监控**：集成OpenTelemetry前端SDK

**目录结构**：

```
frontend/
├── src/
│   ├── app/                          # Next.js App Router
│   │   ├── (main)/                    # 主布局路由组
│   │   │   ├── layout.tsx            # 主布局（Sidebar + Header + Content）
│   │   │   ├── page.tsx              # 首页（/）
│   │   │   ├── backtest/             # 回测页面
│   │   │   │   ├── page.tsx          # /backtest
│   │   │   │   └── [id]/page.tsx   # /backtest/:id
│   │   │   ├── factor/                # 因子页面
│   │   │   ├── strategy/              # 策略页面
│   │   │   └── portfolio/             # 组合页面
│   │   ├── api/                      # BFF路由（Backend For Frontend）
│   │   │   ├── backtests/route.ts   # 聚合回测相关API
│   │   │   └── factors/route.ts     # 聚合因子相关API
│   │   └── layout.tsx                 # 根布局
│   │
│   ├── domains/                      # 领域层（按业务领域拆分）
│   │   ├── backtest/
│   │   │   ├── components/           # 回测领域组件
│   │   │   │   ├── BacktestList.tsx
│   │   │   │   ├── BacktestDetail.tsx
│   │   │   │   └── EquityCurveChart.tsx
│   │   │   ├── hooks/                # 回测领域Hooks
│   │   │   │   ├── useBacktest.ts
│   │   │   │   └── useBacktestList.ts
│   │   │   ├── services/             # 回测领域服务（API调用）
│   │   │   │   └── backtestService.ts
│   │   │   ├── types/               # 回测领域类型
│   │   │   │   └── index.ts
│   │   │   └── utils/                # 回测领域工具
│   │   │       └── calculator.ts
│   │   │
│   │   ├── factor/                   # 因子领域（同上结构）
│   │   ├── strategy/                 # 策略领域
│   │   └── portfolio/                # 组合领域
│   │
│   ├── shared/                       # 共享层
│   │   ├── components/                # 通用组件
│   │   │   ├── DataTable.tsx
│   │   │   ├── Chart.tsx
│   │   │   └── LoadingSpinner.tsx
│   │   ├── hooks/                     # 通用Hooks
│   │   │   ├── useWebSocket.ts
│   │   │   └── useNotification.ts
│   │   ├── services/                  # 通用服务
│   │   │   ├── apiClient.ts          # Axios实例（拦截器）
│   │   │   └── websocketClient.ts   # WebSocket客户端
│   │   └── utils/                     # 通用工具
│   │       ├── formatters.ts
│   │       └── validators.ts
│   │
│   └── infrastructure/               # 基础设施层
│       ├── api/                       # API客户端（orval生成）
│       │   ├── generated/
│       │   │   ├── backtests.ts      # 回测API（orval生成）
│       │   │   ├── factors.ts        # 因子API
│       │   │   └── ...
│       │   └── customInstance.ts      # orval自定义实例
│       ├── cache/                     # 客户端缓存
│       │   └── queryClient.ts        # React Query客户端
│       └── monitoring/                # 性能监控
│           └── telemetry.ts          # OpenTelemetry前端SDK
```

### 9.3 状态管理方案

**当前问题**：多个Context平行，状态同步复杂

**解决方案**：**React Query + Zustand**

| 状态类型 | 管理方案 | 示例 |
|---------|---------|------|
| **服务器状态** | React Query | 回测列表、因子列表、K线数据 |
| **客户端状态** | Zustand | UI状态（侧边栏展开/收起）、用户偏好 |
| **表单状态** | React Hook Form | 回测参数表单、预警规则表单 |
| **实时状态** | WebSocket + React Query | 实时行情、实时预警事件 |

**React Query配置示例**：

```typescript
// infrastructure/cache/queryClient.ts
import { QueryClient } from '@tanstack/react-query'

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5 * 60 * 1000,      // 5分钟内数据认为是新鲜的
      cacheTime: 10 * 60 * 1000,     // 10分钟后清除缓存
      refetchOnWindowFocus: false,     // 窗口聚焦时不自动 refetch
      retry: 2,                       // 失败重试2次
    },
  },
})
```

**Zustand store示例**：

```typescript
// shared/store/uiStore.ts
import { create } from 'zustand'

interface UIState {
  sidebarCollapsed: boolean
  toggleSidebar: () => void
  theme: 'light' | 'dark'
  setTheme: (theme: 'light' | 'dark') => void
}

export const useUIStore = create<UIState>((set) => ({
  sidebarCollapsed: false,
  toggleSidebar: () => set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),
  theme: 'light',
  setTheme: (theme) => set({ theme }),
}))
```

---

## 10. 迁移实施路线

### 10.1 迁移策略

**核心原则**：**渐进式迁移**，非大爆炸重写

**策略**：
1. **并行运行**：新旧代码共存，逐步切换
2. **功能开关**：使用Feature Flag控制新旧代码
3. **数据兼容**：新旧代码操作同一数据库

### 10.2 迁移阶段

| 阶段 | 目标 | 主要任务 | 风险 |
|------|------|---------|------|
| **Phase 1** | 基础设施搭建 | 1. 创建`shared/`共享内核<br/>2. 实现Repository + UoW模式<br/>3. 配置管理改为Pydantic Settings | 低 |
| **Phase 2** | 核心模块重构 | 1. 重构`market_data`模块<br/>2. 重构`factor`模块<br/>3. 重构`strategy`模块 | 中 |
| **Phase 3** | 回测引擎增强 | 1. 重构`backtest`模块<br/>2. 实现滑点/手续费模型<br/>3. 实现基准对比 | 中 |
| **Phase 4** | 风险与预警 | 1. 重构`risk`模块<br/>2. 重构`alert`模块 | 低 |
| **Phase 5** | 前端架构升级 | 1. 重构前端为领域驱动架构<br/>2. 使用orval生成API客户端<br/>3. 引入React Query + Zustand | 高 |
| **Phase 6** | 删除旧代码 | 1. 移除Feature Flag<br/>2. 删除旧代码<br/>3. 更新文档和测试 | 中 |

### 10.3 风险缓解

| 风险 | 缓解措施 |
|------|---------|
| **重构引入Bug** | 1. 保持旧代码并行运行<br/>2. 对比新旧代码输出<br/>3. 增加集成测试 |
| **性能下降** | 1. 性能测试对比<br/>2. 使用缓存优化<br/>3. 数据库索引优化 |
| **团队学习曲线** | 1. 架构设计文档<br/>2. 示例代码<br/>3. Workshop培训 |

---

## 11. 总结

### 11.1 架构核心亮点

1. **分层清晰**：四层架构，依赖规则明确
2. **领域驱动**：按边界上下文分包，业务逻辑内聚
3. **可测试性**：领域层独立于基础设施，易于单元测试
4. **可扩展性**：Repository模式 + 事件总线，易于添加新功能
5. **前后端一体**：统一架构设计，API契约明确

### 11.2 与现有架构对比

| 维度 | 现有架构 | V3架构 |
|------|---------|--------|
| **分层** | 无分层（API直接调用策略） | 四层架构（表现-应用-领域-基础设施） |
| **模块化** | 按技术角色分包（core/, strategies/, factors/） | 按边界上下文分包（market_data/, factor/, strategy/） |
| **数据访问** | DataCache上帝类（2000+行） | Repository模式（每个聚合独立Repository） |
| **依赖注入** | 全局变量 + 补丁式注入 | FastAPI Depends + 依赖注入容器 |
| **数据库迁移** | 代码内ALTER TABLE | Alembic版本管理 |
| **前端架构** | 按技术角色分包 | 领域驱动架构 |
| **状态管理** | 多个Context平行 | React Query + Zustand |
| **事件机制** | 无（直接函数调用） | 轻量事件总线（进程内） |

### 11.3 下一步行动

1. **评审架构文档**：与团队评审本文档，收集反馈
2. **制定详细实施计划**：拆分Phase 1-6的具体任务
3. **搭建基础设施**：从Phase 1开始，搭建shared/内核
4. **逐步重构**：按Phase 2-6逐步重构各模块

---

**文档结束**

> **作者注**：本文档是V3架构的**愿景和设计**，非最终实现。实施时需要根据实际情况调整。
>
> **反馈渠道**：如有疑问或建议，请在GitHub Issues中讨论，或直接在文档中评论。
