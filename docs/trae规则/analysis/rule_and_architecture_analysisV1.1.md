# 项目规则与架构设计分析报告 V1.1

> **分析基准**：`.trae/rules/*.md`（7 份规则文件）+ `docs/API架构升级/后端DDD重构迁移计划-v2.md` + `docs/API架构升级/前端DDD架构与各领域设计-v2.md`
>
> **项目目标参照**：`docs/项目目标/项目目标-个人量化到底要什么V1.1.md` + `docs/项目目标/量化因子系统与交易准则核心总结V1.md`
>
> **分析日期**：2026-06-17
>
> **方法论**：规则文本审读 + 代码合规审计 + 业界架构调研（vnpy/vectorbt/Freqtrade/QuantConnect/TradingView 等）

---

## 一、执行摘要

本报告从三个维度对 lianghua 项目的规则体系和架构设计进行了全面分析：

**维度一：规则一致性审计** — 对照 `.trae/rules/` 中 7 份规则文件与实际代码，发现 6 处差异，其中 1 处为代码层面的硬约束违规（38 处路由未使用 `Depends()` 注入），5 处为规则文档未跟上代码演进。

**维度二：架构设计评估** — 基于 v2 架构文档和业界实践调研，识别出 10 个架构层面的优化空间，涵盖 DDD 粒度、异步策略、数据持久化、事件可靠性、并发控制等方面。

**维度三：项目目标对齐** — 评估当前架构是否真正服务于"排雷机器"的项目定位（因子引擎 + 信号组合 + 事件过滤 + 回测验证），发现架构设计与核心业务流程之间存在一定程度的错位。

**核心结论**：项目的模块化单体选型正确，DDD 分层提供了清晰的职责边界，但存在"经典 DDD 对个人工具过度设计"的倾向。建议在保留现有模块化结构的基础上进行务实简化，而非推翻重建。

---

## 二、规则体系问题清单

### 2.1 代码违规（需立即修复）

#### P-01：Depends() 注入违规（严重度：高）

**规则要求**（`00-project-overview.md` 硬约束 #2 + `01-backend-python.md` §2）：
> "依赖注入必须用 FastAPI Depends + Protocol"

**实际情况**：10 个路由模块中仅 `signals.py` 使用了 `Depends()`，其余 9 个路由文件（约 38 处）全部在函数体内直接调用 `get_xxx_app_service()`。

| 路由模块 | 注入方式 | 违规数 |
|---|---|---|
| signals.py | `Depends(get_signal_app_service)` | 0（合规） |
| market_data.py | `svc = get_market_data_app_service()` | 5 |
| factors.py | `svc = get_factor_app_service()` | 5 |
| strategies.py | `svc = get_strategy_app_service()` | 3 |
| backtests.py | `svc = get_backtest_app_service()` | 2 |
| portfolio.py | `svc = get_portfolio_app_service()` | 7 |
| alerts.py | `svc = get_alert_app_service()` | 4 |
| reports.py | `svc = get_report_app_service()` | 5 |
| risks.py | `svc = get_risk_app_service()` | 7 |

**影响**：违反 FastAPI 最佳实践，丧失了依赖覆盖的测试能力（`app.dependency_overrides` 对直接调用无效），且 `06-testing.md` 中描述的 `FakeRepository + Depends override` 测试范式无法在当前代码上正确工作。

**建议**：统一将 9 个路由文件的 38 处直接调用改为 `Depends()` 参数注入，与 `signals.py` 的模式对齐。

### 2.2 规则滞后（需更新文档）

#### P-02：后端 contexts 数量不一致（严重度：中）

**规则声称**（`00-project-overview.md`）：7 个后端 contexts（market_data, factor, strategy, backtest, portfolio, alert, risk）。

**实际代码**：`backend/domains/` 下有 8 个目录，多出一个独立的 `report/` 域（含 `entities.py`、`repositories.py`、`services.py`）。v2 架构文档在 ADR-004 的 7 context 表格中并未列出 report，但代码已将其升级为独立 domain。

**建议**：在 `00-project-overview.md` 和 `01-backend-python.md` 中将 contexts 数量更新为 8 个，并在 ADR-004 中补充 report 域的定义。或者，如果认为 report 不应是独立域，则需将 `domains/report/` 合并回 `domains/backtest/` 或降级为纯 application 层。

#### P-03：Application services 数量严重不匹配（严重度：中）

**规则声称**：7 个 application services。

**实际代码**：`backend/applications/` 下有 11 个目录（含 `__init__.py`），多出 4 个：

| 新增 service | 职责 | 规则中是否登记 |
|---|---|---|
| `kline/` | K 线 BFF 聚合（跨 5 域 markers） | 未登记 |
| `signal/` | 信号组合引擎 + 因子评分 | 未登记 |
| `report/` | 报告生成 | 未登记（且 report 不是 context） |
| `factor/` | 因子应用服务 | 部分提及 |

**建议**：更新规则文档中的 application services 清单，明确 kline 和 signal 的定位。特别是 `kline/` 作为 BFF 聚合层的角色应在 API 设计规则 `03-api-design.md` 中有说明。

#### P-04：API router 数量不匹配（严重度：低）

**规则声称**（`01-backend-python.md` §1）："7 个 router + deps.py"。

**实际代码**：10 个路由模块（新增 `meta.py`、`reports.py`、`signals.py`）。

**建议**：更新数字为实际值。

#### P-05：report 域映射关系过时（严重度：中）

**规则声称**（`02-frontend-react.md` §2 映射表）：前端 `domains/report/` 对应后端 `domains/backtest/report.py`。

**实际代码**：后端已有独立的 `domains/report/` 目录和 `applications/report/` 目录，以及 `presentation/api/v1/reports.py` 路由。

**建议**：更新前端 DDD 映射表，将 report 的后端对应关系修正为 `domains/report/`。

#### P-06：因子数量未更新（严重度：低）

**规则声称**（`01-backend-python.md` §11）："30 个 L1 因子"。

**实际代码**：`domains/factor/services.py` 已注册 49 个因子（含 v3.0 新增的 EMA×5、MACD_HIST、KDJ_J、BOLL×4、背离×6、中枢×2）。

**建议**：更新因子数量描述，并补充新增因子的分类说明。

### 2.3 规则间的内在矛盾

#### P-07：SQLAlchemy 依赖自相矛盾

`01-backend-python.md` ADR-008 写"SQLite: SQLAlchemy 2.0 Core（类型化 SQL）"，但同一文件的"不引入"列表中又写"sqlalchemy：直接用 duckdb + sqlite3（无 ORM 复杂关系）"。当前 `requirements.txt` 中确实不含 sqlalchemy，代码使用 stdlib `sqlite3`。

**建议**：明确 ORM 策略——使用 stdlib `sqlite3` + 手写 SQL，并在规则中删除 SQLAlchemy 的引用。

#### P-08：异步声明与同步实现不一致

`01-backend-python.md` §6 要求"futu-api / pandas / numpy 是同步库，必须包在 `asyncio.to_thread`"，并给出了 `await repo.get_kline()` 的异步示例。但实际 Repository Protocol 定义了 `async def` 方法，底层实现（SQLite/DuckDB）是同步的，形成了伪异步。

**建议**：在规则中明确异步边界策略——哪些层用 async、哪些层用 sync、何时用 `run_in_executor`。

---

## 三、架构设计优化空间

### 3.1 DDD 粒度评估：7→8 个限界上下文对个人工具是否过度？

#### 现状分析

v2 文档定义了 7 个后端 contexts（加上实际存在的 report，共 8 个）。每个 context 都有独立的 `domains/{x}/entities.py`、`services.py`、`__init__.py`，部分还有 `repositories.py`。加上 11 个 application services、10 个 API routers、对应的 infrastructure 目录，整体文件数量庞大。

#### 业界对标

通过调研主流开源量化平台（vnpy 42k+ stars、Freqtrade 42k+ stars、vectorbt、QuantConnect LEAN、Backtrader），发现一个重要事实：**没有一个使用经典 DDD 分层架构**。它们采用的是"模块化单体"模式——按功能域划分模块，每个模块内聚自己的逻辑，但不做 Domain/Application/Infrastructure/Presentation 四层拆分。

具体对比：

| 平台 | 模块数 | 分层方式 | 复杂度 |
|---|---|---|---|
| vectorbt | 3 核心模块 | 扁平式 | 极低 |
| Freqtrade | 4 核心模块 | 功能分层 | 低 |
| vnpy | 5 核心模块 | 引擎+插件 | 中 |
| lianghua（当前） | 8 contexts × 4 层 | 经典 DDD | 高 |

#### 优化建议

**不建议推翻现有结构**（迁移成本太高），但建议做以下务实简化：

1. **合并 report 回 backtest**：report 的数据几乎全部来自 backtest + portfolio，作为独立 context 的价值有限。将其降级为 `applications/report/` 编排层 + `domains/backtest/pnl_report.py` 子模块。

2. **考虑合并 alert 与 risk**：alert（规则匹配/通知）和 risk（止损止盈/风控）在业务流程上高度耦合——risk 检测到的风险事件需要通过 alert 发出通知。合并后可减少一层跨域编排。

3. **为 application 层设定"透传"标准**：如果某个 application service 只是单领域透传（如 `MarketDataApplicationService` 只是简单调用 `MarketDataService`），考虑让 router 直接调用 domain service（v2 文档 §2.2 ADR-005 已允许这种做法）。

### 3.2 数据持久化：SQLite + DuckDB 双库策略的复杂性

#### 现状分析

v2 文档定义了 SQLite（OLTP）+ DuckDB（OLAP）的双数据库架构。这一设计在理念上是合理的（读写分离、分析查询优化），但在实现中引入了显著的复杂性：

1. **跨库事务不存在**：当 portfolio 下单（SQLite 写）同时需要更新因子缓存（DuckDB 写）时，没有分布式事务机制保证一致性。
2. **Schema 迁移缺乏管理**：不使用 alembic，走"启动时迁移脚本"，但缺少版本号追踪和回滚能力。
3. **实际实现偏差**：当前代码中多个域使用独立的 SQLite 数据库文件（`quant_cache.db`、`strategy.db`、`backtests.db`、`portfolio.db`、`alerts.db`、`risk.db`、`signals.db`），形成了"SQLite 群岛"，而非统一的数据层。

#### 业界对标

DuckDB 在金融时序场景的性能优势已被广泛验证：
- 1000 万行 K 线数据聚合查询：SQLite 3.5 秒 vs DuckDB 0.1 秒（快 35 倍）
- DuckDB 原生支持 Parquet 格式，pandas 零拷贝集成

对于个人量化工具，社区推荐方案是：**DuckDB 作为主存储**（行情 + 因子 + 回测结果），SQLite 作为配置/状态库（策略配置、交易记录、用户偏好）。

#### 优化建议

1. **统一 SQLite 文件**：将当前的 7 个 SQLite 文件合并为 1 个（利用 SQLite 的 schema 隔离能力，或在启动时按表名前缀管理），降低连接管理复杂度。

2. **明确 DuckDB 的职责边界**：行情数据、因子矩阵、回测结果用 DuckDB + Parquet；交易记录、策略配置、信号规则用 SQLite。两者之间不做强一致性要求。

3. **引入轻量 Schema 版本管理**：即使不用 alembic，也应在每个数据库文件中维护一个 `schema_version` 表，迁移脚本按版本号增量执行。

### 3.3 异步/同步混合策略需要明确边界

#### 现状分析

这是 FastAPI + 数据科学栈的核心矛盾。当前状态：
- Repository Protocol 定义了 `async def` 方法
- 底层 SQLite/DuckDB 是同步的
- `event_bus.publish_async()` 使用 `threading.Thread`（daemon 线程）
- pandas/numpy/TA-Lib 计算是同步 CPU 密集型操作

这意味着大量 `async` 声明实际上是"伪异步"——底层 I/O 仍然是同步阻塞的。

#### 优化建议

定义清晰的异步边界策略：

| 层 | 同步/异步 | 说明 |
|---|---|---|
| `presentation/api/v1/` 路由 | `async def` | FastAPI 入口，声明为异步 |
| `applications/` 编排层 | `async def` | 编排多个 domain 调用 |
| `domains/` 领域服务 | **`def`（同步）** | 纯计算，不需要 async |
| `infrastructure/` 仓储实现 | **`def`（同步）** | SQLite/DuckDB 是同步的 |
| CPU 密集操作（TA-Lib/pandas） | `asyncio.to_thread()` | 在路由/编排层包装 |

这样做的优势是：领域层保持纯粹的同步 Python，测试时不需要 `pytest-asyncio`；异步复杂性只在 presentation 层处理。

### 3.4 事件总线的可靠性不足

#### 现状分析

v2 文档 ADR-007 选择了进程内 dict 事件总线。对单进程场景合理，但存在可靠性风险：
- `publish_async` 使用 daemon thread，主进程退出时事件丢失
- handler 抛错只记录日志，无重试机制
- 无事件溯源，事件发完即丢

#### 优化建议

对个人工具不需要引入 Redis/Kafka，但应增强进程内事件总线的可靠性：

1. **事件持久化**：关键事件（如信号触发、订单执行）写入 SQLite 日志表，支持重启后回溯。
2. **handler 错误隔离**：一个 handler 抛错不应影响其他 handler 的执行。
3. **优雅关闭**：注册 `atexit` handler 等待后台线程完成后再退出。

### 3.5 并发控制策略缺失

虽然单租户单用户，但以下场景可能产生并发问题：
- 回测（CPU 密集）运行时用户发起 API 请求
- APScheduler 定时任务与用户手动操作同时修改持仓
- 多个 WebSocket 客户端同时订阅/取消订阅

#### 优化建议

1. 为 CPU 密集操作（回测、因子批量计算）使用独立的线程池（`ThreadPoolExecutor(max_workers=2)`），避免阻塞 API 事件循环。
2. 对 SQLite 写操作使用 `asyncio.Lock` 防止并发写入冲突。
3. APScheduler 任务设置互斥标志（`misfire_grace_time` + `coalesce=True`）。

### 3.6 前后端 1:1 镜像的过度约束

#### 现状分析

v2 文档反复强调前端 8 领域与后端 7 contexts 的 1:1 镜像关系。但前后端的领域划分动机不同——后端按数据所有权，前端按用户交互模式。

实际案例：
- 前端 `domains/report/` 的数据几乎全部来自后端 backtest + portfolio 两个域
- 前端 `domains/monitor/` 对应后端 `domains/alert/`，命名差异增加认知成本
- 前端 `domains/factor/` 需要同时调用后端 factor + market_data 两个域的 API

#### 业界对标

2025-2026 前端社区更推荐 **Feature-Sliced Design**（按功能特性组织）而非 **DDD-Mirror**（镜像后端域）。TradingView 等图表密集型应用的前端按交互模式划分（charting、screener、backtesting），而非按后端业务域划分。

#### 优化建议

1. **保留当前的 8 领域结构**（迁移成本太高），但在 ADR 中记录这一约束的 trade-off。
2. **明确允许前端域调用后端多域 API**：前端的"1 域对后端 1 域"不是硬性要求，只是初始映射。
3. **考虑将 monitor 重命名为 alert**（或反向），消除前后端命名差异。

### 3.7 可观测性设计缺失

v2 文档只提到了 loguru 日志和 X-Request-ID / X-Process-Time 中间件。缺少：
- 关键业务指标的 metrics 暴露（回测耗时、K 线拉取成功率、因子计算延迟）
- 领域事件的可观测性（哪些事件被发布了？被哪些 handler 消费了？）
- 结构化的错误追踪（不只是日志，还有错误聚合和趋势）
- 健康检查端点的详细指标（数据库连接状态、futu-api 连接状态、内存使用）

#### 优化建议

对个人工具不需要 Prometheus/Grafana 这种重型方案，但应增强 `deps.py` 中已有的 `health_snapshot()` 函数：
1. 返回各 SQLite 数据库文件的大小和连接状态
2. 返回 futu-api 连接状态和最近一次数据同步时间
3. 返回最近的因子计算/回测任务的执行状态

### 3.8 项目目标与架构的对齐度

#### 核心业务流程 vs 当前架构重心

项目目标文档明确了四大核心模块：因子引擎 → 信号组合 → 事件过滤 → 回测验证。但当前架构的重心分配与业务流程不完全匹配：

| 核心业务模块 | 架构中的位置 | 成熟度 |
|---|---|---|
| 因子引擎（核心中的核心） | `domains/factor/` + `domains/strategy/signal_combination.py` | 较成熟（49 因子） |
| 信号组合引擎 | `domains/strategy/signal_combination.py`（421 行） | 初版完成 |
| 事件过滤引擎 | **未实现**（`infrastructure/event/repositories.py` 仅有 schema） | 骨架 |
| 回测验证系统 | `domains/backtest/` | 较成熟 |

**事件过滤引擎**在项目目标中被定义为"核心逻辑：不找好信号，只排除坏信号"，但在当前架构中几乎没有实质实现。这是与项目目标最大的对齐缺口。

#### 优化建议

1. **优先实现事件过滤引擎**：5 个过滤器（财报季/重大事件/龙虎榜/涨跌停/舆情）应在 `domains/event/` 或 `domains/filter/` 中实现，作为 signal 和 backtest 之间的关键环节。
2. **signal_combination.py 的位置**：当前信号组合引擎放在 `domains/strategy/` 下，但它实际上是跨 factor + strategy 的编排逻辑，更适合放在 `applications/signal/` 中或独立为 `domains/signal/`。

### 3.9 测试策略的可行性

#### 规则要求 vs 实际可行性

`06-testing.md` 提出了较高的覆盖率目标（domains 100%、总体 > 70%），以及"协议 fake + Depends override"的测试范式。但存在以下可行性问题：

1. **Depends override 无法在当前代码上工作**（因为 38 处路由未使用 Depends）
2. **domains 100% 覆盖率**对含 TA-Lib 的因子计算模块来说过于理想——TA-Lib 分支和 fallback 分支需要分别测试，且浮点精度测试（`test_factor_talib_calibration.py`）本身就存在环境差异
3. **WebSocket 实时推送的测试**缺乏方法论指导（如何 mock WS 连接？如何测试消息时序？）

#### 优化建议

1. 先修复 P-01（Depends 注入），使测试范式可行
2. 将 domains 覆盖率目标调整为"核心逻辑 > 90%、边界情况 > 70%"
3. 补充 WebSocket 和事件总线的测试指南

### 3.10 规则进化机制的有效性

#### 现状评估

`07-rule-evolution.md` 定义了 8 个触发器和进化流程，这是一个优秀的 meta-rule 设计。但实际执行效果不理想：

- **T3（DDD contexts 调整）**已触发（新增 report），但规则未更新
- **T4（单文件 > 1000 行）**接近触发（`factor/services.py` 894 行），但规则未预警
- **T5（v2 文档定稿）**应该已触发（v2 文档已写入），但多处数字引用仍为旧值

#### 优化建议

1. 在 CI 流程中加入 `arch-audit` 脚本的自动执行（`07-rule-evolution.md` 已提到但未强制）
2. 每次提交后自动检查规则中的关键数字（contexts 数、domains 数、factors 数）是否与实际代码一致
3. 设定季度审视节奏，即使没有触发器命中也做一次全面审视

---

## 四、规则合规性审计结果总览

| 检查项 | 状态 | 说明 |
|---|---|---|
| v1 遗留导入（`core/`、`strategies/`、`factors/`） | ✅ 合规 | 0 处遗留导入 |
| API 前缀 `/api/v1/` | ✅ 合规 | 所有路由通过统一前缀注册 |
| 前端 `domains/` 结构（禁止 `features/`） | ✅ 合规 | 8 领域结构完整 |
| 单文件 < 1000 行 | ✅ 合规 | 最大 894 行，接近阈值 |
| requirements.txt 依赖数量 | ✅ 合规 | 22 个包（与规则一致） |
| Pydantic v2 语法 | ✅ 合规 | 未发现 v1 语法 |
| Depends() 注入 | ❌ 违规 | 38 处直接调用，仅 1 个文件合规 |
| 跨域通过 application service | ✅ 合规 | kline/signal 跨域编排走 application 层 |
| 因子 TA-Lib 优先 | ✅ 合规 | 可映射因子均使用 TA-Lib + fallback |
| 禁止 domain service 跨域直接调用 | ✅ 合规 | 跨域调用走 application 层 |

---

## 五、优先级修复路线图

### Phase 1：修复硬约束违规（1-2 天）

| 编号 | 修复项 | 涉及文件 | 工作量 |
|---|---|---|---|
| P-01 | 38 处路由 Depends() 注入 | 9 个路由文件 | 小（模式统一） |
| P-07 | 消除 SQLAlchemy 引用矛盾 | `01-backend-python.md` | 极小 |

### Phase 2：更新规则文档（半天）

| 编号 | 修复项 | 涉及文件 |
|---|---|---|
| P-02 | contexts 数量 7→8（或合并 report） | `00-project-overview.md` |
| P-03 | application services 清单更新 | `00-project-overview.md` |
| P-04 | router 数量更新 | `01-backend-python.md` |
| P-05 | report 域映射修正 | `02-frontend-react.md` |
| P-06 | 因子数量更新 | `01-backend-python.md` |

### Phase 3：架构优化（按需推进）

| 编号 | 优化项 | 优先级 | 预期收益 |
|---|---|---|---|
| 3.2 | 统一 SQLite 文件 | 中 | 降低连接管理复杂度 |
| 3.3 | 明确异步边界策略 | 高 | 消除伪异步隐患 |
| 3.4 | 增强事件总线可靠性 | 高 | 防止关键事件丢失 |
| 3.5 | 并发控制策略 | 中 | 防止回测阻塞 API |
| 3.8 | 实现事件过滤引擎 | **最高** | 与项目目标对齐 |

---

## 六、结论与建议

### 做得好的地方

1. **模块化单体选型正确**：对个人工具来说，不拆微服务是最明智的决策。
2. **依赖方向规则清晰**：上层依赖下层、禁止反向依赖的规则执行到位（v1 遗留导入已完全清除）。
3. **Protocol 仓储模式**：用 Protocol 而非 ABC 定义接口，零运行时开销，符合 Python 鸭子类型哲学。
4. **TA-Lib + fallback 策略**：TA-Lib 优先 + 手写 fallback 的设计既保证了性能又保证了可移植性。
5. **规则进化机制**：`07-rule-evolution.md` 的 meta-rule 设计是亮点，只是执行力度需要加强。
6. **前端 Container/Engine 分层**：K 线渲染内核与业务容器的分离是优秀的设计，便于跨领域复用。

### 需要改进的方向

1. **从"仪式性 DDD"走向"务实性 DDD"**：减少文件数量和组织开销，把精力放在核心业务逻辑（因子引擎 + 事件过滤 + 回测验证）上。
2. **规则文档与代码保持同步**：当前的规则滞后问题需要通过自动化检查来解决，而非依赖人工审视。
3. **补齐事件过滤引擎**：这是与项目目标最大的对齐缺口，也是"排雷机器"核心理念的关键实现环节。
4. **修复 Depends() 注入**：这是唯一的代码层面硬约束违规，修复成本低（模式统一），应优先处理。

### 一句话总结

> 架构骨架扎实（模块化单体 + DDD 分层 + Protocol 注入），但"装修"过度（8 contexts、11 application services、伪异步声明），且核心业务引擎（事件过滤）尚未落地。建议在保持骨架不变的前提下做务实简化，将节省的精力投入到与项目目标对齐的核心功能上。

---

**参考来源**：

- [vnpy 开源量化框架](https://github.com/vnpy/vnpy)（42k+ stars，事件驱动架构）
- [vectorbt 向量化回测](https://github.com/polakowo/vectorbt)（NumPy 原生，极速回测）
- [Freqtrade 加密货币交易框架](https://github.com/freqtrade/freqtrade)（42k+ stars，模块化单体）
- [QuantConnect LEAN](https://github.com/QuantConnect/Lean)（多资产多市场，Alpha/风控/组合/执行四层分离）
- [DuckDB vs SQLite 金融时序性能对比](https://duckdb.org/)（OLAP 列存储，快 10-100 倍）
- [FastAPI Best Practices 2025](https://auth0.com/blog/fastapi-best-practices/)
- [前端 Feature-Sliced Design](https://feature-sliced.design/)（2025-2026 社区推荐前端架构）
- [React 2025-2026 状态管理黄金组合](https://tanstack.com/)（TanStack Query + Zustand）
