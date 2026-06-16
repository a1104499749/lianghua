# 后端 DDD 重构迁移计划 v2（一次定稿版）

> v1 文档：``docs/后端DDD重构迁移计划-v1.md``（旧项目，60% 完成）
> 本文件：**v2 一次定稿版**——基于真实复盘（v1 实施 5 个关键缺口）+ 业务需求（8 大功能 + LLM 集成）+ 项目目标（本地化部署、单租户、无账号）+ requirements.txt 锁定技术栈
> 读者：前后端开发者、Code Reviewer、未来扩展维护者

---

## 0. v2 vs v1 一句话差异

| # | v1 文档 | v2 文档（本次） | 原因 |
|---|---|---|---|
| ① | 5 个领域 | **6 个领域**（+ portfolio 模拟交易） | 8 大功能缺一 |
| ② | risk 塞进 strategy | **risk 独立**为第 7 个领域 | 违反单一职责，未来策略变多会撑爆 strategy |
| ③ | 缺 report 独立上下文 | **report 独立**为第 8 个领域 | PnL/HTML 报告是核心功能，无独立落点 |
| ④ | 无 LLM 集成层 | **新增** `shared/infrastructure/llm.py` + Phase 7 实施 | ADR-007 已明确本地 LLM 路线 |
| ⑤ | application 层职责模糊 | **明确 ADR-013**（编排 vs 直调 domain 的判断准则） | 防止 application 层退化成 wrapper |
| ⑥ | `core/utils/` 与 `shared/infrastructure/` 重复 | **保留 `shared/infrastructure/`，删除 `core/utils/`** | 二选一，统一基线 |

---

## 1. 上下文（Context）

### 1.1 旧项目 V2 后端实际状态（截至调研日）

旧项目 `I:\Project\lianghua` 后端 DDD 改造"骨架建完 + 业务代码未迁"：

| 层 | 目标 | 实际 | 差距 |
|---|---|---|---|
| `config/` | 4 文件 | 4 文件 ✅ | 0 |
| `shared/infrastructure/` | 4 文件 | 4 文件（多数 re-export）⚠️ | 实现在 `core/utils/` |
| `event_bus/` | 2 文件 | 2 文件 ✅ | 0 |
| `domains/` | 5 contexts | 5 contexts，22 .py ✅ | **repositories 是空接口** |
| `applications/` | 5 services | 5 services ✅ | 0 |
| `infrastructure/market_data/` | 1 repo | 1 repo（135 行） ✅ | 0 |
| `infrastructure/{factor,backtest,strategy,alert}/` | 4 repos | **全部空** ❌ | 4 |
| `presentation/api/v1/` | 15 routers | **空目录** ❌ | 15 |
| `presentation/main.py` | FastAPI 入口 | **不存在** ❌ | 1 |
| `core/` | 0 文件 | 21 .py（data_cache.py 2693 行上帝类）❌ | -21 |
| `web/` | 0 文件 | 18 .py（6207 行 API 端点未迁）❌ | -18 |

**核心结论**：旧项目是"DDD 骨架 + 旧代码并存"双系统状态。V2 新项目**不重蹈覆辙**——一次定稿，**禁止旧模块与新模块并存**（杜绝业务代码绕过领域层直接读 `from core.data_cache import ...`）。

### 1.2 v1 文档自身 5 个缺陷（已识别，v2 全部修复）

详见 §0 对照表。这里展开每一条：

1. **risk 塞进 strategy**（v1 §2.4 表格）：`risk/*` 全部进 `domains/strategy/services.py`。
   - 后果：strategy 文件膨胀、风险算法无法独立测试、未来加新策略时牵连风险代码
   - v2 修法：`domains/risk/` 独立，strategy 通过 `application` 层调用

2. **缺 portfolio 上下文**：8 大功能里"模拟交易"是刚需，但 v1 把它混入 `applications/strategy/services.py`。
   - 后果：撮合引擎（限价/市价/T+1）、订单/持仓/资金无独立落点
   - v2 修法：新建 `domains/portfolio/`，含撮合引擎 + 订单/持仓/资金实体

3. **缺 report 独立上下文**：PnL/HTML 报告是核心交付，但 v1 让 `backtest/services.py` 兼做报告。
   - 后果：backtest 文件臃肿，报告无法独立调度（如每日定时报告）
   - v2 修法：新建 `domains/report/`，复用 backtest 结果 + quantstats

4. **无 LLM 集成层**：ADR-007 已明确本地 LLM 路线（Ollama/Qwen 2.5），但 v1 文档全文无 LLM 字样。
   - 后果：Phase 7 启动时 LLM 客户端随便放，污染某层
   - v2 修法：`shared/infrastructure/llm.py` 作为统一抽象接口 + Ollama HTTP 客户端

5. **application 层职责模糊**：v1 §3.3 只说"用例编排"，没说何时用 application vs 何时直接调 domain。
   - 后果：要么 application 全包（变 God Service），要么根本不用 application（沦为透传层）
   - v2 修法：ADR-013 明确"事务边界 + 跨领域调用 + 复杂流程"才用 application

### 1.3 项目目标硬约束（影响架构）

| 约束 | 含义 | 架构含义 |
|---|---|---|
| 本地化部署 | 单一用户、单一机器 | 进程内事件总线，不用 Redis/Kafka |
| 单租户 | 无账户/权限/多用户 | 不引入 OAuth/JWT/Keycloak |
| 无账号 | 无登录页/无 user_id | 数据库无 users 表 |
| Python 3.13 | 见 requirements.txt | type hints `int \| None`（不是 `Optional[int]`） |
| requirements.txt 锁定 22 包 | 0 外部新依赖 | 邮件用 stdlib `smtplib` 而非 `aiosmtplib` |
| LLM 未来集成 | 本地推理 | 统一 HTTP 客户端，支持 Ollama / llama.cpp |

---

## 2. 决策（Decisions）

### 2.1 总体拓扑

```
┌──────────────────────────────────────────────────────────┐
│  Browser (React 18 + Vite 5)                             │
│  └── http://127.0.0.1:5023/react  FastAPI serve SPA     │
│  └── ws://127.0.0.1:5023/ws      FastAPI WebSocket       │
└──────────────────────────────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────┐
│  FastAPI 单进程（uvicorn 1 worker）                       │
│  ├── presentation/   REST + WebSocket + OpenAPI 3.1     │
│  ├── applications/   7 个用例编排（事务边界）              │
│  ├── domains/        6 个业务上下文                       │
│  │   ├── market_data / factor / strategy / backtest      │
│  │   ├── portfolio / alert                              │
│  │   └── risk/        独立领域（独立于 strategy）         │
│  ├── shared/         跨领域共享                           │
│  │   ├── domain/      值对象/异常/事件                    │
│  │   ├── application/ DTO/UoW                           │
│  │   └── infrastructure/  logging/retry/cache/smtp/llm  │
│  ├── infrastructure/ 具体实现（DB/futu/SMTP/LLM）         │
│  ├── event_bus/      进程内轻量事件总线                    │
│  └── config/         Pydantic Settings                   │
└──────────────────────────────────────────────────────────┘
                          │
                ┌─────────┼─────────┬─────────┐
                ▼         ▼         ▼         ▼
              SQLite    DuckDB    futu     Ollama
              (OLTP)    (OLAP)    OpenD    (Phase 7)
              本地       本地      本地     本地
```

### 2.2 关键架构决策（ADR）

#### ADR-001: 模块化单体（Modular Monolith），不微服务

**状态**: Accepted

**理由**:
- 本地化部署 = 单一进程/单用户/单机，分布式 = 过度工程
- 模块化单体保留 DDD 边界（领域、上下文），未来拆微服务成本低
- 不引入 k8s/Docker Compose/Service Mesh

**未来扩展**: 6 个领域已明确边界，**真要拆微服务**也是按领域拆（不是按层拆），且必须满足"团队 ≥ 5 人 / 单领域 QPS > 100 / 独立部署需求"三个条件中的两个

#### ADR-002: REST + WebSocket，不 GraphQL

**状态**: Accepted

**理由**:
- 量化场景 API 简单（CRUD + 少量聚合），REST 直白
- orval 锁定 REST → React Query hooks 自动生成
- WebSocket 仅用于"实时推送"（行情、订单状态、预警事件）

**不引入**: GraphQL（学习成本/前端复杂度不划算）/ gRPC-Web（浏览器原生支持弱）

#### ADR-003: API 路径 `/api/v1/*`，不沿用旧 `/api/*`

**状态**: Accepted

**理由**:
- 新项目无历史包袱，URL 一次定稿
- `/v1` 显式版本，未来 `/v2` 升级不破坏客户端

**未来扩展**: 加 v2 时新旧并行 6 个月，deprecation 头 + EOL 公告

#### ADR-004: 6 个业务领域 + 1 个独立 risk 领域 = 共 7 个 contexts

**状态**: Accepted

| 领域 | 职责 | 聚合根 |
|---|---|---|
| `market_data` | K线/实时行情/复权/多周期 | KLine, Stock |
| `factor` | 因子库/计算/评价/组合 | Factor, FactorEvaluation |
| `strategy` | 策略编辑/信号生成 | Strategy, Signal |
| `backtest` | 回测/优化/基准/蒙特卡洛 | Backtest, EquityCurve |
| `portfolio` | 模拟下单/撮合/订单/持仓/资金 | Order, Position, Cash |
| `alert` | 规则匹配/通知/异常事件 | AlertRule, AlertEvent |
| `risk`（独立） | 止损/止盈/集中度/回撤/夏普 | RiskProfile, PositionSizer |

**理由（v1 → v2 关键差异）**:
- v1 把 risk 塞进 strategy 是错的——风险算法（VaR/最大回撤/Kelly 公式）是独立数学库，与 strategy 解耦才能复用（多策略共享同一风控配置）
- 6 个业务 + 1 个 cross-cutting = 7 个 contexts，**单一职责清晰**

**未来扩展**: 新增领域（如"组合优化器"）= 新建 `domains/{new_context}/`，不动现有

#### ADR-005: 应用层（applications/）使用准则

**状态**: Accepted

**什么时候用 application service**（**三选一**即用）:
1. **跨领域调用**: 例：回测 → 算风险指标 → 生成报告（涉及 backtest/risk/report 三领域）
2. **事务边界**: 例：下单 → 撮合 → 持仓更新（必须原子）
3. **复杂流程编排**: 例：拉取 K线 → 算因子 → 信号 → 下单（5+ 步）

**什么时候直接调 domain service**:
- 单一领域内 + 单一用例 + 无事务要求
- 例：`GET /api/v1/market_data/kline?stock=600000&period=daily` → 调 `MarketDataService.get_kline()`

**反模式**:
- ❌ 每个 endpoint 都建 application service（透传层，毫无价值）
- ❌ application service 内做复杂计算（应是 domain 的事）
- ❌ domain service 跨领域调用（应通过 application 编排）

#### ADR-006: 依赖注入用 FastAPI Depends，不引入第三方容器

**状态**: Accepted

**理由**:
- FastAPI 原生 Depends 够用：`Depends(get_market_data_repo)`
- 引入 `dependency-injector` 库 = 多一个学习成本 + 多一个失败点
- Pydantic Settings + Protocol 接口 = 测试时可手写 fake 注入

**测试时**: 写 `FakeMarketDataRepository()` 实现 `MarketDataRepository` Protocol，override Depends 即可

#### ADR-007: 事件总线用 dict-based 进程内总线，不 Redis/Kafka

**状态**: Accepted

**理由**:
- 单进程，事件总线就是 `dict[type, list[handler]]` + 同步 dispatch
- Redis Streams / Kafka 在本地化部署下是过度工程
- 错误隔离：单个 handler 抛错不阻塞其他 handler（包在 try/except 里）

**接口设计**（`shared/infrastructure/event_bus.py`）:
```python
class EventBus:
    def subscribe(self, event_type: type, handler: Callable) -> None: ...
    def publish(self, event: DomainEvent) -> None: ...  # 同步 + 错误隔离
    def publish_async(self, event: DomainEvent) -> None: ...  # 后台线程
```

**未来扩展**: 真要拆微服务，事件总线换 Redis Pub/Sub，**接口不变**

#### ADR-008: 数据库 = SQLite（OLTP）+ DuckDB（OLAP）

**状态**: Accepted

**理由**:
- SQLite：配置/订单/持仓/预警规则（事务性）
- DuckDB：K线历史/因子矩阵/回测结果（OLAP 分析）
- 不用 PostgreSQL：本地化部署 = 无独立 DB 进程，单文件 DB 更省事
- 不用 MongoDB：业务数据全为强 schema，关系型更合适

**ORM 选型**:
- SQLite: **SQLAlchemy 2.0**（用 SQLAlchemy Core + 类型化 SQL，不要 ORM 关系映射）
- DuckDB: **原生 SQL + pandas**（DuckDB 有 pandas 直接读写，零开销）

**未来扩展**: 切 PostgreSQL = 改 `shared/infrastructure/database.py` 连接串，**领域层不动**

### 2.3 完整目录结构（一次定稿）

```
backend/
├── config/
│   ├── settings.py                 # Pydantic Settings
│   └── paths.py                    # 路径常量
│
├── shared/
│   ├── domain/
│   │   ├── values.py               # StockCode, KLineType, Market, AdjustType, Frequency
│   │   ├── exceptions.py           # DomainError, NotFoundError, ValidationError, ExternalServiceError
│   │   └── events.py               # DomainEvent 基类 + 14 个事件常量
│   ├── application/
│   │   ├── dto.py                  # 基础 DTO（Pydantic v2）
│   │   └── uow.py                  # UnitOfWork 协议
│   └── infrastructure/
│       ├── logging.py              # loguru 封装
│       ├── retry.py                # tenacity + futu_retry/network_retry/db_retry
│       ├── database.py             # SQLite + DuckDB 连接管理
│       ├── caching.py              # diskcache 抽象
│       ├── notification.py         # 邮件（stdlib smtplib）+ 浏览器通知 BFF
│       ├── llm.py                  # Ollama HTTP 客户端（Phase 7）
│       └── event_bus.py            # 进程内事件总线
│
├── domains/                        # 7 个边界上下文
│   ├── market_data/
│   │   ├── entities.py             # KLine, Stock, KLineSeries
│   │   ├── services.py             # K线对齐、复权计算、多周期合成
│   │   └── repositories.py         # MarketDataRepository (Protocol)
│   ├── factor/
│   │   ├── entities.py             # Factor, FactorValue, FactorEvaluation
│   │   ├── services.py             # FactorCalculator + 29 因子实现
│   │   └── repositories.py
│   ├── strategy/
│   │   ├── entities.py             # Strategy, Signal, ParameterSet
│   │   ├── services.py             # 信号生成（不含风控）
│   │   ├── registry.py             # StrategyRegistry（自动发现）
│   │   └── repositories.py
│   ├── backtest/
│   │   ├── entities.py             # Backtest, EquityCurve, Trade, OptimizationResult
│   │   ├── services.py             # 两层回测引擎 + 蒙特卡洛 + 滑点
│   │   ├── benchmark.py            # 基准数据服务
│   │   ├── pnl_report.py           # quantstats 包装
│   │   └── repositories.py
│   ├── portfolio/                  # 🆕 v1 缺
│   │   ├── entities.py             # Order, Position, Cash, Trade
│   │   ├── services.py             # 撮合引擎（限价/市价/T+1）
│   │   └── repositories.py
│   ├── alert/                      # v1 有
│   │   ├── entities.py             # AlertRule, AlertEvent, Notification
│   │   ├── services.py             # 规则匹配 + 通知编排
│   │   └── repositories.py
│   └── risk/                       # 🆕 v1 错位
│       ├── entities.py             # RiskProfile, StopLoss, TakeProfit, PositionSizer
│       └── services.py             # 风控门面 + 6 个子算法
│
├── applications/                   # 7 个用例编排
│   ├── market_data/services.py
│   ├── factor/services.py
│   ├── strategy/services.py
│   ├── backtest/services.py        # 编排：回测 → 风险评估 → PnL 报告
│   ├── portfolio/services.py       # 编排：下单 → 撮合 → 持仓 → 资金
│   ├── alert/services.py           # 编排：信号检测 → 通知
│   └── report/services.py          # 编排：报告生成 + HTML 导出
│
├── infrastructure/                 # 具体实现
│   ├── market_data/
│   │   ├── repositories.py         # SqliteMarketDataRepository
│   │   ├── futu_client.py          # futu-api 包装
│   │   └── cache.py                # K线 cache 实现
│   ├── factor/repositories.py
│   ├── strategy/repositories.py
│   ├── backtest/repositories.py
│   ├── portfolio/repositories.py
│   ├── alert/repositories.py
│   └── risk/repositories.py
│
├── presentation/                   # REST + WebSocket
│   ├── api/
│   │   ├── v1/
│   │   │   ├── market_data.py
│   │   │   ├── factors.py
│   │   │   ├── strategies.py
│   │   │   ├── backtests.py
│   │   │   ├── portfolio.py
│   │   │   ├── alerts.py
│   │   │   ├── reports.py
│   │   │   └── risks.py            # 🆕 独立 router
│   │   └── deps.py                 # FastAPI Depends
│   ├── ws/realtime.py              # WebSocket 端点
│   ├── middleware/
│   │   ├── error_handler.py        # 全局异常 → {code, data, message}
│   │   ├── request_id.py           # X-Request-ID
│   │   └── timing.py               # X-Process-Time
│   ├── api_utils.py                # api_success / api_error
│   └── main.py                     # FastAPI 入口
│
└── event_bus/
    ├── bus.py                      # EventBus 协议 + 实现
    └── handlers.py                 # 14 个领域事件 → handler 映射
```

### 2.4 依赖规则（强制）

```
        app/  presentation/
              ↓
        applications/  （不依赖 presentation/infrastructure）
              ↓
        domains/  （不依赖 applications/presentation/infrastructure）
              ↓
        shared/  （不依赖任何上层）
              ↓
        infrastructure/  （实现 domains/ 的 Protocol）
              ↓
        config/
```

**检查工具**: 启动时 `scripts/ci/check_architecture.py` 跑 import 静态分析（vulture 风格）

**禁止**:
- ❌ `domains/.../services.py` import `from applications/...` （向高依赖）
- ❌ `shared/...` import `from domains/...` （向高依赖）
- ❌ `infrastructure/...` import `from applications/...` （向高依赖）

**允许**:
- ✅ `applications/.../services.py` import `from domains/...` （编排领域）
- ✅ `presentation/...` import `from applications/...` 或 `from domains/...`（薄层）
- ✅ `infrastructure/.../repositories.py` import `from domains/.../repositories.py`（实现协议）

### 2.5 复用旧项目代码策略（不重写一切）

| 旧项目资源 | V2 处置 | 理由 |
|---|---|---|
| `core/data_cache.py`（2693 行上帝类） | **不搬**，按 Repository 模式重写 | 旧实现违反 SRP，是 DDD 迁移的"反面教材" |
| `core/utils/`（11 个文件） | **不搬**，全部归位到 `shared/infrastructure/` | 与新基线重复 |
| `web/api/` 15 个 router（6207 行） | **参考路径 + 接口契约**，代码重写 | API 设计可借鉴，业务逻辑深度耦合旧 core/ |
| `web/main.py` FastAPI 入口 | **不搬**，按新 presentation/ 目录重写 | 依赖旧 lifespan 与全局变量 |
| `domains/*`（已迁移的 5 个） | **逐个 review**，可复用保留，不可复用重写 | v1 实施中发现"骨架完整 + 业务逻辑缺失" |
| `event_bus/bus.py`（190 行） | **直接搬**，加类型注解 | 设计合理，实现轻量 |
| `shared/infrastructure/{caching,retry,logging}` | **直接搬**，内容相似 | 实现与新基线一致 |

### 2.6 与 requirements.txt 严格一致（不新增任何依赖）

**当前 22 个依赖**全部利用：

| 类别 | 依赖 | 用途 |
|---|---|---|
| Web 框架 | fastapi, pydantic, uvicorn | API + WebSocket + OpenAPI |
| 异步/工具 | anyio, joblib, nest-asyncio | 异步任务调度 |
| 数据 | pandas, numpy | 时序/矩阵 |
| 计算 | scipy, ta-lib, pandas-ta, vectorbt, statsmodels | 因子 + 回测 |
| 调度 | apscheduler | 定时任务（报告/预警） |
| 数据库 | duckdb | OLAP（K线/回测结果） |
| 基础设施 | loguru, tenacity, diskcache, python-dotenv | logging + retry + cache + env |
| 行情 | futu-api | 实时/历史行情（futu OpenD） |
| 报告 | quantstats | PnL/夏普/回撤报告 |
| 测试 | pytest, pytest-asyncio, httpx, vulture | 单测 + API 测 + 死代码 |
| 类型 | pyarrow | parquet 读写（K线缓存） |

**不引入**（虽然看起来有用）:
- ❌ aiosmtplib：邮件用 stdlib `smtplib`（同步足够）
- ❌ orjson：内置 `json` 性能 OK
- ❌ python-jose / pyjwt：无账号，无鉴权
- ❌ alembic：本地化部署，schema 变更走启动时迁移脚本（更简单）
- ❌ celery / rq：单进程，用 APScheduler
- ❌ redis / kafka：进程内 event_bus
- ❌ dependency-injector：FastAPI Depends 够用
- ❌ sqlalchemy：直接用 duckdb + sqlite3（无 ORM 复杂关系）

**Phase 7 单独评审**: Ollama 客户端是否纳入 `requirements.txt`（**不**纳入本地化依赖，是可选）

---

## 3. 8 大功能 → 7 领域映射

| 业务功能 | 涉及领域 | 核心 application service |
|---|---|---|
| **数据**（实时/K线/复权/多周期） | market_data | `MarketDataApplicationService` |
| **因子**（技术/评价/组合） | factor | `FactorApplicationService` |
| **策略**（趋势/均值回归/多因子/自定义） | strategy + risk | `StrategyApplicationService`（调用 risk） |
| **回测**（历史/优化/基准/蒙特卡洛/滑点） | backtest + risk + report | `BacktestApplicationService`（编排三领域） |
| **风险**（仓位/集中度/止损止盈/回撤/夏普） | risk | `RiskApplicationService` |
| **模拟交易**（撮合/订单/持仓/资金） | portfolio + risk | `PortfolioApplicationService`（撮合前调用 risk 校验） |
| **监控**（WS 实时/邮件） | alert + portfolio + market_data | `AlertApplicationService`（订阅多领域事件） |
| **报告**（PnL/持仓/交易/HTML） | backtest + portfolio + report | `ReportApplicationService`（组合多领域数据） |

**关键关系**:
- strategy → risk（每生成一个信号，先过风险校验）
- portfolio → risk（下单前过风控，下单后触发 alert）
- backtest → risk + report（回测后算风险指标 + 生成报告）
- alert → market_data + portfolio + strategy（订阅多个领域的事件总线）

---

## 4. 关键模块设计示例

### 4.1 Config 层（Pydantic Settings）

```python
# backend/config/settings.py
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # 部署
    app_name: str = "lianghuaV2"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 5023

    # 数据库
    sqlite_path: str = "data/lianghua.db"
    duckdb_path: str = "data/lianghua.duckdb"

    # futu
    futu_host: str = "127.0.0.1"
    futu_port: int = 11111
    futu_password: str = ""

    # 邮件（本地 SMTP 调试用 mailhog，无账号）
    smtp_host: str = "127.0.0.1"
    smtp_port: int = 1025
    smtp_from: str = "noreply@lianghua.local"

    # LLM（Phase 7）
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:7b"

    # 缓存
    cache_dir: str = "data/cache"
    cache_ttl_kline: int = 3600

settings = Settings()
```

### 4.2 Shared/Domain（值对象 + 异常 + 事件）

```python
# backend/shared/domain/values.py
from enum import Enum
from pydantic import BaseModel, Field

class Market(str, Enum):
    A_SHARE = "A_SHARE"
    HK = "HK"
    US = "US"

class KLineType(str, Enum):
    DAY = "DAY"
    WEEK = "WEEK"
    MONTH = "MONTH"
    MIN_1 = "MIN_1"
    MIN_5 = "MIN_5"
    MIN_15 = "MIN_15"
    MIN_30 = "MIN_30"
    MIN_60 = "MIN_60"

class AdjustType(str, Enum):
    NONE = "NONE"  # 不复权
    FORWARD = "FORWARD"  # 前复权
    BACKWARD = "BACKWARD"  # 后复权

class StockCode(BaseModel):
    """值对象：不可变，校验合法性"""
    code: str = Field(min_length=4, max_length=10)
    market: Market

    def __str__(self) -> str:
        return f"{self.market.value}.{self.code}"
```

```python
# backend/shared/domain/exceptions.py
class DomainError(Exception):
    """领域错误基类"""
    def __init__(self, message: str, code: str = "DOMAIN_ERROR"):
        super().__init__(message)
        self.code = code

class NotFoundError(DomainError):
    def __init__(self, entity: str, entity_id: str):
        super().__init__(f"{entity} not found: {entity_id}", "NOT_FOUND")
        self.entity = entity
        self.entity_id = entity_id

class ValidationError(DomainError):
    def __init__(self, message: str):
        super().__init__(message, "VALIDATION_ERROR")

class ExternalServiceError(DomainError):
    """外部服务错误（futu/SMTP/LLM）"""
    def __init__(self, service: str, message: str):
        super().__init__(f"{service}: {message}", "EXTERNAL_SERVICE_ERROR")
        self.service = service
```

```python
# backend/shared/domain/events.py
from datetime import datetime
from typing import Any
from pydantic import BaseModel

class DomainEvent(BaseModel):
    """领域事件基类"""
    occurred_at: datetime
    event_id: str
    aggregate_id: str

# 14 个事件常量（按领域分布）
class MarketDataEvents:
    KlineFetched = "market_data.kline.fetched"
    StockSubscribed = "market_data.stock.subscribed"

class StrategyEvents:
    SignalGenerated = "strategy.signal.generated"

class PortfolioEvents:
    OrderMatched = "portfolio.order.matched"
    PositionUpdated = "portfolio.position.updated"

class AlertEvents:
    AlertTriggered = "alert.triggered"
    NotificationSent = "alert.notification.sent"

# ... 等
```

### 4.3 Domain 协议（Repository Pattern）

```python
# backend/domains/market_data/repositories.py
from typing import Protocol
from datetime import date
from backend.shared.domain.values import StockCode, KLineType, AdjustType
from backend.domains.market_data.entities import KLine, Stock

class MarketDataRepository(Protocol):
    """领域层定义接口，infrastructure 层实现"""

    async def get_kline(
        self,
        stock: StockCode,
        period: KLineType,
        adjust: AdjustType,
        start: date,
        end: date,
    ) -> list[KLine]: ...

    async def save_kline(self, klines: list[KLine]) -> None: ...

    async def get_stock(self, stock: StockCode) -> Stock: ...
```

```python
# backend/infrastructure/market_data/repositories.py
import duckdb
from backend.domains.market_data.repositories import MarketDataRepository
from backend.shared.domain.values import StockCode, KLineType, AdjustType

class DuckdbMarketDataRepository:
    """实现 MarketDataRepository 协议"""
    def __init__(self, db_path: str):
        self._conn = duckdb.connect(db_path)

    async def get_kline(
        self,
        stock: StockCode,
        period: KLineType,
        adjust: AdjustType,
        start: date,
        end: date,
    ) -> list[KLine]:
        # 1. 查 SQLite 配置表
        # 2. 查 DuckDB K线表
        # 3. 复权计算（如果需要）
        # 4. 返回 KLine 实体列表
        ...
```

### 4.4 Application Service（编排示例）

```python
# backend/applications/backtest/services.py
class BacktestApplicationService:
    """编排：回测 → 风险评估 → PnL 报告

    满足 ADR-005 的两个条件：
    1. 跨领域：backtest + risk + report
    2. 复杂流程：5+ 步
    """
    def __init__(
        self,
        backtest_service: BacktestService,
        risk_service: RiskService,
        report_service: ReportService,
    ):
        self._backtest = backtest_service
        self._risk = risk_service
        self._report = report_service

    async def run_full_backtest(
        self, request: BacktestRequest
    ) -> BacktestReport:
        # 1. 跑回测
        result = await self._backtest.run(
            strategy=request.strategy,
            stock=request.stock,
            start=request.start,
            end=request.end,
            initial_capital=request.initial_capital,
            commission=request.commission,
            slippage=request.slippage,
        )
        # 2. 算风险指标
        risk_metrics = await self._risk.evaluate(
            equity_curve=result.equity_curve,
        )
        # 3. 生成 PnL 报告
        report = await self._report.generate_pnl_report(
            backtest=result,
            risk=risk_metrics,
        )
        return report
```

### 4.5 Event Bus（轻量进程内）

```python
# backend/event_bus/bus.py
import asyncio
import threading
from collections import defaultdict
from typing import Callable
from backend.shared.domain.events import DomainEvent
from loguru import logger

class EventBus:
    """进程内事件总线（同步 + 错误隔离）"""
    def __init__(self):
        self._handlers: dict[type, list[Callable]] = defaultdict(list)
        self._lock = threading.Lock()

    def subscribe(self, event_type: type, handler: Callable) -> None:
        with self._lock:
            self._handlers[event_type].append(handler)

    def publish(self, event: DomainEvent) -> None:
        """同步发布 + 错误隔离"""
        handlers = self._handlers.get(type(event), [])
        for handler in handlers:
            try:
                handler(event)
            except Exception as e:
                # 单个 handler 失败不阻塞其他
                logger.exception(
                    f"Event handler failed: event={type(event).__name__} "
                    f"handler={handler.__name__} error={e}"
                )

    def publish_async(self, event: DomainEvent) -> None:
        """后台线程异步发布"""
        thread = threading.Thread(target=self.publish, args=(event,))
        thread.daemon = True
        thread.start()

# 单例
bus = EventBus()
```

```python
# backend/event_bus/handlers.py
from backend.event_bus.bus import bus
from backend.shared.domain.events import StrategyEvents, PortfolioEvents, AlertEvents
from backend.domains.alert.services import AlertService

def register_handlers(alert_service: AlertService) -> None:
    """启动时调用一次"""
    bus.subscribe(StrategyEvents.SignalGenerated, alert_service.on_signal)
    bus.subscribe(PortfolioEvents.OrderMatched, alert_service.on_order_matched)
    bus.subscribe(PortfolioEvents.PositionUpdated, alert_service.on_position_updated)
```

### 4.6 Presentation（FastAPI 入口）

```python
# backend/presentation/main.py
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from backend.config.settings import settings
from backend.event_bus.bus import bus
from backend.event_bus.handlers import register_handlers
from backend.domains.alert.services import AlertService
from backend.presentation.api.v1 import market_data, factors, strategies, backtests, portfolio, alerts, reports, risks
from backend.presentation.middleware import error_handler, request_id, timing

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动：注册事件总线
    alert_service = AlertService()
    register_handlers(alert_service)
    yield
    # 关闭：清理资源

app = FastAPI(
    title="lianghuaV2 API",
    version="1.0.0",
    lifespan=lifespan,
)

# 中间件
app.middleware("http")(error_handler.handle)
app.middleware("http")(request_id.handle)
app.middleware("http")(timing.handle)

# REST 路由
app.include_router(market_data.router, prefix="/api/v1/market_data", tags=["market_data"])
app.include_router(factors.router, prefix="/api/v1/factors", tags=["factors"])
app.include_router(strategies.router, prefix="/api/v1/strategies", tags=["strategies"])
app.include_router(backtests.router, prefix="/api/v1/backtests", tags=["backtests"])
app.include_router(portfolio.router, prefix="/api/v1/portfolio", tags=["portfolio"])
app.include_router(alerts.router, prefix="/api/v1/alerts", tags=["alerts"])
app.include_router(reports.router, prefix="/api/v1/reports", tags=["reports"])
app.include_router(risks.router, prefix="/api/v1/risks", tags=["risks"])

# 静态资源（React SPA）
app.mount("/react", StaticFiles(directory="backend/web/static/react", html=True), name="react")

# 根路由
@app.get("/")
async def root():
    return {"message": "lianghuaV2 API", "version": "1.0.0", "docs": "/docs"}
```

---

## 5. 验证标准（每个领域独立验收）

### 5.1 market_data 领域

| 项 | 标准 |
|---|---|
| 拉取 K线（futu） | 1000 只股票 / 5 年日线 / < 30s |
| 复权计算 | 前/后/不复权三种结果一致（数值差仅是调整因子） |
| 多周期合成 | 1min → 5min/15min/30min/60min 数值准确 |
| 缓存命中 | 二次拉取 < 100ms |
| 单元测试 | 覆盖率 > 80% |

### 5.2 factor 领域

| 项 | 标准 |
|---|---|
| 因子计算 | 29 个因子全部实现（TA-Lib + pandas-ta） |
| 评价指标 | IC / ICIR / Rank IC / 胜率 / 换手率 |
| 组合合成 | 等权 / IC 加权 / 最大 ICIR 权重 |
| LLM 命名（Phase 7） | 输入因子公式 → 输出可读名称 |
| 单元测试 | 覆盖率 > 75% |

### 5.3 strategy 领域

| 项 | 标准 |
|---|---|
| 策略注册 | 装饰器自动注册，新策略不修改框架 |
| 信号生成 | 趋势/均值回归/多因子 3 个内置 + 自定义框架 |
| 参数空间 | dict 参数 → 笛卡尔积 / 贝叶斯优化 |
| 单元测试 | 覆盖率 > 80% |

### 5.4 backtest 领域

| 项 | 标准 |
|---|---|
| 回测速度 | 5 年日线 / 100 只股票 / < 60s |
| 参数优化 | 网格搜索 / 贝叶斯 / 遗传算法 |
| 基准对比 | 沪深 300 / 中证 500 / 行业指数 |
| 蒙特卡洛 | 1000 次随机路径，置信区间 |
| 滑点模型 | 固定 / 比例 / 成交量加权 |
| 单元测试 | 覆盖率 > 80% |

### 5.5 portfolio 领域

| 项 | 标准 |
|---|---|
| 撮合引擎 | 限价/市价/T+1 三种模式 |
| 订单生命周期 | 提交 → 部分成交 → 全成/撤单 |
| 持仓/资金 | 实时更新 + 一致性校验 |
| 单元测试 | 覆盖率 > 85% |

### 5.6 risk 领域（独立）

| 项 | 标准 |
|---|---|
| 仓位控制 | 单股 / 行业 / 总仓位 三层 |
| 止损止盈 | 固定百分比 / 移动止损 / 波动率止损 |
| 集中度 | Herfindahl 指数 / 最大占比 |
| 回撤 | 最大回撤 + 回撤区间 |
| 夏普 | 年化 + 滚动 |
| 单元测试 | 覆盖率 > 90%（纯数学库，必须高覆盖） |

### 5.7 alert 领域

| 项 | 标准 |
|---|---|
| 规则匹配 | 价格/涨跌幅/技术指标/事件型 |
| 通知渠道 | 邮件（本地 SMTP）+ 浏览器通知 BFF |
| 实时性 | WS 推送 < 2s 延迟 |
| 单元测试 | 覆盖率 > 80% |

### 5.8 report 领域

| 项 | 标准 |
|---|---|
| PnL 报告 | 月度 / 季度 / 年度 |
| 持仓报告 | 行业分布 / 个股权重 / 风险敞口 |
| 交易报告 | 胜率 / 盈亏比 / 持仓时间 |
| HTML 导出 | quantstats + jinja2 模板 |
| 单元测试 | 覆盖率 > 75% |

### 5.9 项目级验收

| 项 | 标准 |
|---|---|
| 启动时间 | < 5s |
| API P95 延迟 | < 500ms（同步） / < 2s（异步） |
| WebSocket 延迟 | < 100ms |
| 进程内存 | < 500MB（空载） |
| 测试覆盖率 | 后端总覆盖 > 70% |

---

## 6. 测试策略

### 6.1 单元测试（pytest）

- **domain/services.py**: 100% 覆盖（纯逻辑，必测）
- **domain/entities.py**: Pydantic 校验测试
- **application/services.py**: 用 Fake Repository，验证编排
- **infrastructure/repositories.py**: 用内存 SQLite/DuckDB
- **presentation/api/v1/**: httpx AsyncClient + Depends override

### 6.2 集成测试

- 端到端：拉 K线 → 算因子 → 信号 → 回测 → 报告
- 用 `testcontainers` 起 SQLite + DuckDB

### 6.3 性能测试

- locust 或 k6（可选）
- 关键路径：拉 K线 / 跑回测 / 算报告

### 6.4 CI 防回退

`scripts/ci/check_architecture.py` 检查依赖方向（vulture 风格）：
- 启动时静态扫描所有 `import` 语句
- 违反 ADR-004 依赖规则直接 fail
- 新增领域时更新白名单

---

## 7. 与前端 DDD 对齐

| 后端领域 | 前端 domain（V3） | 1:1 |
|---|---|---|
| market_data | `domains/market-data/` | ✅ |
| factor | `domains/factor/` | ✅ |
| strategy | `domains/strategy/` | ✅ |
| backtest | `domains/backtest/` | ✅ |
| **portfolio** 🆕 | `domains/portfolio/` | ✅ |
| alert | `domains/monitor/` | ✅（UX 拆分） |
| **risk** 🆕 | `domains/risk/` | ✅（独立） |
| **report** 🆕 | `domains/report/` | ✅（UX 拆分） |

**前端 8 个领域，后端 7 个 contexts，1:1 对齐**（除后端无 monitor/report 独立目录，但 application service 包含同样业务）。

---

## 8. 一句话总结

> **6 个业务领域（market_data / factor / strategy / backtest / portfolio / alert）+ 1 个独立 risk 领域 + 4 个 application 编排层 = 模块化单体 DDD，requirements.txt 零新增，dependencies 规则强制，未来拆微服务按领域切。**

**不要在 V2 项目里重蹈 V1 旧项目的覆辙**——杜绝新旧代码并存，杜绝"骨架建完业务未迁"。

---

## 附录 A: 与 v1 文档逐节对照

| v1 章节 | v2 章节 | 变化 |
|---|---|---|
| §1 背景与目标 | §1 上下文 | 扩展（含旧项目复盘） |
| §2 领域划分 | §2.2 ADR-004 | **5 → 6 业务领域 + risk 独立 = 7** |
| §3 分层架构 | §2.1 拓扑 + §2.4 依赖规则 | 明确"无 core/utils" |
| §4 实施路径 | （删除） | 一次性写完，不分阶段 |
| §5 测试策略 | §6 测试策略 | 扩展（架构 lint） |

## 附录 B: 与商业化路线图 v1 对齐

商业化路线图 v1 含 60+ 功能，过滤掉以下非项目目标功能：
- 多账户/团队协作
- 移动端
- 套利（期现/跨期/跨市场）
- 策略市场/社区
- 云端部署
- 微信/短信 App Push
- 第三方合作

本架构只服务于"个人本地化部署的量化分析工具"目标。
