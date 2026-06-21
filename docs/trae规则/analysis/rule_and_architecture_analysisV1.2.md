# lianghua 项目规则与架构设计分析报告 V1.2

> **分析日期**: 2026-06-17
> **分析范围**: `.trae/` 规则约束 + 后端 DDD 架构（v2）+ 前端 DDD 架构（v2）
> **分析方法**: 深度阅读 + 规则一致性检查 + 架构优化空间识别
> **文档版本**: V1.2（初始版本）

---

## 0. 执行摘要

本报告对 lianghua 项目的 `.trae/` 规则约束和 DDD 架构设计进行了深度分析。主要发现：

1. **规则体系**：7 个规则文件形成完整约束体系，但存在过于严格、版本锁定僵化、部分禁止事项缺乏例外机制等问题
2. **后端架构**：7 个领域划分合理，依赖规则清晰，但 Application Service 使用准则需要更详细示例
3. **前端架构**：8 个领域与后端 1:1 镜像对齐良好，但 V3 完全替换 V2 可能导致迁移困难
4. **项目目标对齐**：当前架构支持 4 个核心模块，但事件过滤引擎缺乏独立领域设计

**核心建议**：适度放宽规则僵化部分、增加例外机制、优化事件过滤引擎架构、明确 K 线中枢实现细节。

---

## 1. 规则分析（`.trae/rules/`）

### 1.1 规则体系概览

| 规则文件 | 适用范围 | 核心内容 | 问题等级 |
|---|---|---|---|
| `00-project-overview.md` | alwaysApply | 项目总览、5 条硬约束、严禁事项 | 中 |
| `01-backend-python.md` | `backend/**/*.py` | 后端 Python/FastAPI 开发规范 | 高 |
| `02-frontend-react.md` | `frontend/src/**/*.{ts,tsx}` | 前端 React/TypeScript 开发规范（V3） | 高 |
| `03-api-design.md` | API 设计/修改时 | API 设计与前后端契约规范 | 中 |
| `04-git-commit.md` | git_message | Git 提交信息规范 | 低 |
| `06-testing.md` | `backend/tests/**/*.py` | 测试开发规范 | 中 |
| `07-rule-evolution.md` | 重大变更时 | 规则进化（Rule Evolution） | 中 |

### 1.2 规则一致性检查

✅ **一致的部分**：
- `00-project-overview.md` 中 "7 个后端 contexts" 与 `后端DDD重构迁移计划-v2.md` §2.2 ADR-004 一致
- `00-project-overview.md` 中 "8 个前端领域" 与 `前端DDD架构与各领域设计-v2.md` §1.1 一致
- `01-backend-python.md` 中 "依赖注入：FastAPI Depends + Protocol" 与 `后端DDD重构迁移计划-v2.md` §2.2 ADR-006 一致
- `02-frontend-react.md` 中 "V3 SmartWorkspace 架构" 与 `前端DDD架构与各领域设计-v2.md` §0 变更摘要一致
- `03-api-design.md` 中 "统一响应格式" 与 `后端DDD重构迁移计划-v2.md` §4.6 presentation/main.py 示例一致

⚠️ **不一致或模糊的部分**：
1. **`00-project-overview.md` 与 `02-frontend-react.md` 对 V2/V3 共存的描述**：
   - `00-project-overview.md`："V3 在 V2 业务架构（8 领域）不变前提下，完全替换 V2 视觉栈（MUI 5）为 SmartWorkspace 视觉栈。V2 与 V3 不共存。"
   - `02-frontend-react.md`："V3 在 V2 业务架构（8 领域）不变前提下，完全替换 V2 视觉栈（MUI 5）为 SmartWorkspace 视觉栈。V2 与 V3 不共存。"
   - **问题**：描述一致，但缺乏迁移路径。如果当前代码库是 V2，如何迁移到 V3？是否需要并行运行一段时间？

2. **`01-backend-python.md` 与 `06-testing.md` 对 `set_xxx_deps()` 的禁止**：
   - 两个文件都禁止 `set_xxx_deps()` setter（v1 风格），要求使用 FastAPI Depends。
   - **问题**：如果 v1 代码还在，如何处理？是否需要一个迁移期，允许两种风格并存？

3. **`02-frontend-react.md` 技术栈版本锁定**：
   - 锁定了 11 个包的精确版本（如 `vite: ^6.3.5`, `orval: ~7.10.0`）
   - **问题**：过于严格的版本锁定可能导致未来安全补丁无法及时应用。建议改为允许 patch 版本自动升级（如 `~6.3.5` 代替 `^6.3.5`）。

### 1.3 规则严格度分析

❌ **过于严格的规则**（缺乏例外机制）：

1. **禁止新增 requirements.txt 之外的依赖**（`00-project-overview.md` §5）：
   - **问题**：如果未来需要引入新功能（如 LLM 集成、高级图表库），无法通过正规流程添加依赖。
   - **建议**：改为"新增依赖必须经过架构评审，并更新 requirements.txt"。

2. **禁止手写 `set_xxx_deps()` setter**（`01-backend-python.md` §2）：
   - **问题**：在迁移期，可能需要临时使用旧风格代码。
   - **建议**：增加"迁移期例外：在 `backend/compat/` 目录下允许 v1 风格代码，但必须标注 `@deprecated`"。

3. **禁止在 `frontend/src/features/` 写业务**（`00-project-overview.md` §5）：
   - **问题**：如果开发者习惯了 v1 的 `features/` 目录结构，可能会误用。
   - **建议**：在 ESLint 规则中增加强制检查，而不是只依赖 .trae 规则。

4. **V3 完全替换 V2，禁止共存**（`02-frontend-react.md` §0）：
   - **问题**：如果 V2 代码量很大，一次性迁移可能风险高。
   - **建议**：提供一个迁移期，允许 V2 组件在 `frontend/src/legacy/` 下临时存在，但必须标注 `@deprecated`。

✅ **合理的严格规则**：

1. **API 路径必须是 `/api/v1/*`**（`00-project-overview.md` §5）
2. **依赖注入必须用 FastAPI Depends + Protocol**（`00-project-overview.md` §5）
3. **业务逻辑必须落 `domains/{x}/`**（`00-project-overview.md` §5）
4. **跨领域必须用 application service 编排**（`00-project-overview.md` §5）

### 1.4 规则完整性分析

❌ **遗漏的规则**：

1. **性能优化规则**：
   - 当前规则没有提到性能优化（如 React.memo、useMemo、代码分割、懒加载等）。
   - **建议**：增加 `08-performance.md` 规则文件，明确性能优化规范。

2. **安全防护规则**：
   - 当前规则没有提到安全防护（如 XSS 防护、CSRF 防护、输入验证、输出编码等）。
   - **建议**：增加 `09-security.md` 规则文件，明确安全防护规范。

3. **错误处理规则**：
   - 当前规则提到了错误响应格式（`03-api-design.md` §1），但没有提到前端错误处理规范。
   - **建议**：在 `02-frontend-react.md` 中增加错误处理规范（如 error boundaries、全局错误处理器等）。

4. **日志规范**：
   - 当前规则没有提到日志规范（如日志级别、日志格式、敏感信息脱敏等）。
   - **建议**：在 `01-backend-python.md` 中增加日志规范。

### 1.5 规则可执行性分析

❌ **难以执行的规则**：

1. **"单文件 > 1000 行" 自查**（`07-rule-evolution.md` T4）：
   - **问题**：依赖开发者自觉自查，容易遗漏。
   - **建议**：在 CI 中增加自动化检查（如 `wc -l` + `fail_on_error`）。

2. **"跑 arch-audit 看硬约束有无违背"**（`07-rule-evolution.md` §自动化辅助）：
   - **问题**：依赖开发者手动运行脚本。
   - **建议**：在 CI 中自动运行 `python .trae/skills/arch-audit/scripts/scan.py`。

✅ **易于执行的规则**：

1. **Git 提交信息规范**（`04-git-commit.md`）
2. **API 路径规范**（`03-api-design.md` §3）
3. **Pydantic v2 强制**（`01-backend-python.md` §5）

---

## 2. 后端 DDD 架构分析（`后端DDD重构迁移计划-v2.md`）

### 2.1 领域划分合理性分析

✅ **合理的划分**：

| 领域 | 职责 | 聚合根 | 合理性 |
|---|---|---|---|
| `market_data` | K线/实时行情/复权/多周期 | KLine, Stock | ✅ 核心领域，合理 |
| `factor` | 因子库/计算/评价/组合 | Factor, FactorEvaluation | ✅ 核心领域，合理 |
| `strategy` | 策略编辑/信号生成 | Strategy, Signal | ✅ 核心领域，合理 |
| `backtest` | 回测/优化/基准/蒙特卡洛 | Backtest, EquityCurve | ✅ 核心领域，合理 |
| `portfolio` | 模拟下单/撮合/订单/持仓/资金 | Order, Position, Cash | ✅ v2 新增，合理 |
| `alert` | 规则匹配/通知/异常 | AlertRule, AlertEvent | ✅ 支撑领域，合理 |
| `risk`（独立） | 止损/止盈/集中度/回撤/夏普 | RiskProfile, PositionSizer | ✅ v2 从 strategy 拆出，合理 |

❌ **可能的问题**：

1. **`alert` 领域职责过重**：
   - 当前 `alert` 领域负责"规则匹配/通知/异常"，但"异常"处理可能涉及多个领域（如 `backtest` 异常、`portfolio` 异常等）。
   - **建议**：将"异常"处理拆到各领域的 `services.py` 中， `alert` 领域只负责规则匹配和通知发送。

2. **缺少 `report` 独立领域**：
   - 当前 `report` 功能在 `backtest/` 目录下（`pnl_report.py`），但 `前端DDD架构与各领域设计-v2.md` 中有独立的 `report` 领域。
   - **建议**：在后端也创建独立的 `domains/report/` 领域，与前端对齐。

### 2.2 依赖规则分析

✅ **清晰的依赖规则**（`后端DDD重构迁移计划-v2.md` §2.4）：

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

✅ **允许的反向依赖**：
- `applications/.../services.py` import `from domains/...`（编排领域）
- `presentation/...` import `from applications/...` 或 `from domains/...`（薄层）
- `infrastructure/.../repositories.py` import `from domains/.../repositories.py`（实现协议）

❌ **可能的问题**：

1. **`shared/` 不依赖 `domains/`**，但 `shared/domain/events.py` 中定义了领域事件常量：
   - 当前 `shared/domain/events.py` 定义了 `MarketDataEvents`、`StrategyEvents` 等，这需要了解领域知识。
   - **建议**：将领域事件常量移到各领域的 `events.py` 中，`shared/domain/events.py` 只定义 `DomainEvent` 基类。

2. **缺少依赖检查工具**：
   - 当前rules中提到"启动时 `scripts/ci/check_architecture.py` 跑 import 静态分析"，但没有提到这个工具的实现状态。
   - **建议**：明确这个工具的实现状态，如果尚未实现，优先实现。

### 2.3 Application Service 使用准则分析

✅ **明确的使用准则**（`后端DDD重构迁移计划-v2.md` §2.2 ADR-005）：

满足以下**任一条件**就用 application service：
1. 跨领域调用
2. 事务边界
3. 复杂流程编排（5+ 步）

❌ **可能的问题**：

1. **缺乏详细示例**：
   - 当前文档只给了一个 `BacktestApplicationService` 示例，但缺乏其他场景的示例（如 `PortfolioApplicationService` 如何处理下单 + 撮合 + 持仓更新的事务边界）。
   - **建议**：增加更多应用场景的示例。

2. **"复杂流程编排（5+ 步）"的判定标准模糊**：
   - 什么是"步"？是方法调用步数，还是业务逻辑步数？
   - **建议**：明确"步"的定义，并给出示例。

### 2.4 目录结构分析

✅ **合理的目录结构**（`后端DDD重构迁移计划-v2.md` §2.3）：

```
backend/
├── config/
├── shared/
│   ├── domain/
│   ├── application/
│   └── infrastructure/
├── domains/  （7 个领域）
├── applications/  （7 个 application services）
├── infrastructure/  （具体实现）
├── presentation/  （REST + WebSocket）
└── event_bus/
```

❌ **可能的问题**：

1. **`event_bus/` 是否应该移到 `shared/infrastructure/` 中**？
   - 当前 `event_bus/` 是独立目录，但它是共享基础设施。
   - **建议**：将 `event_bus/` 移到 `shared/infrastructure/event_bus.py`。

2. **缺少 `report/` 领域目录**：
   - 如前所述，前端有独立的 `report` 领域，但后端没有。
   - **建议**：增加 `domains/report/` 目录。

---

## 3. 前端 DDD 架构分析（`前端DDD架构与各领域设计-v2.md`）

### 3.1 领域划分合理性分析

✅ **与后端 1:1 镜像对齐**：

| 前端领域 | 对应后端 | 1:1 关系 | 合理性 |
|---|---|---|---|
| `domains/market-data/` | `domains/market_data/` | ✅ | 合理 |
| `domains/factor/` | `domains/factor/` | ✅ | 合理 |
| `domains/strategy/` | `domains/strategy/` | ✅ | 合理 |
| `domains/backtest/` | `domains/backtest/` | ✅ | 合理 |
| `domains/portfolio/` | `domains/portfolio/` | ✅ | 合理 |
| `domains/monitor/` | `domains/alert/` | ✅（UX 命名） | 合理 |
| `domains/report/` | `domains/backtest/report.py` | ✅（UX 拆分） | 合理 |
| `domains/risk/` | `domains/risk/` | ✅ | 合理 |

❌ **可能的问题**：

1. **`domains/monitor/` 与 `domains/alert/` 的命名不一致**：
   - 前端用 `monitor`，后端用 `alert`。
   - **建议**：统一命名为 `alert`（后端）和 `alert/` 或 `monitor/`（前端），并在文档中明确映射关系。

2. **`domains/report/` 的职责不清晰**：
   - 前端 `domains/report/` 负责"PnL 报告、HTML 导出"，但报告生成逻辑在后端的 `domains/backtest/report.py` 中。
   - **建议**：明确前后端在报告生成中的职责划分。前端负责报告展示和导出，后端负责报告生成。

### 3.2 V3 SmartWorkspace 视觉栈分析

✅ **清晰的视觉栈替换策略**（`前端DDD架构与各领域设计-v2.md` §0 变更摘要）：

- V3 完全替换 V2 视觉栈（MUI 5 → shadcn/ui + Tailwind CSS）
- V2 与 V3 不共存
- 组件：`shared/components/{ui,quantum,kline}/`
- K 线渲染：Lightweight Charts v5
- 面板分栏：react-resizable-panels v4

❌ **可能的问题**：

1. **缺乏迁移路径**：
   - 如果当前代码库是 V2（MUI 5），如何迁移到 V3？
   - **建议**：提供一个迁移指南，并允许一个迁移期（如 3 个月），在此期间允许 V2 组件在 `frontend/src/legacy/` 下临时存在。

2. **Lightweight Charts v5 API 与 v4 不兼容**：
   - 当前代码如果使用了 v4 API，需要全部重写。
   - **建议**：提供一个迁移脚本或指南，帮助开发者从 v4 迁移到 v5。

### 3.3 K 线中枢架构分析

✅ **明确的 K 线中枢概念**（`前端DDD架构与各领域设计-v2.md` §4）：

- K 线中枢是业务概念，不是架构层
- 组件外壳 → `shared/components/kline/`
- 渲染内核 → `domains/market-data/engine/`
- 业务状态 → `domains/market-data/store/useKLineDataStore`
- UI 状态 → `shared/store/useKLineLayoutStore`
- 跨领域聚合 → 后端 BFF（`infrastructure/bff/klineMarkers.ts`）

❌ **可能的问题**：

1. **跨领域 markers 聚合的性能**：
   - 当前方案是"后端 BFF 聚合（主）+ 前端 application 层（辅）"，但后端 BFF 需要聚合 5 个领域的 markers。
   - **建议**：明确后端 BFF 的性能优化策略（如缓存、分页、Web Worker 等）。

2. **K 线中枢与各领域的职责边界不清晰**：
   - 当前文档提到了 K 线中枢的职责，但缺乏与各领域的详细交互示例。
   - **建议**：增加 K 线中枢与各领域的交互示例（如 `factor` 领域如何提供 markers 到 K 线中枢）。

---

## 4. 基于项目目标的架构支持度分析

### 4.1 项目目标回顾（`项目目标-个人量化到底要什么V1.1.md`）

核心目标：构建一个正期望值的、可重复的、机械化的交易系统。

4 个核心模块：
1. **因子引擎**（核心中的核心）：实现 20-30 个经典因子、背离因子、简化中枢因子、多周期因子
2. **信号组合引擎**：一票否决制（AND）、4 个经典信号模板、禁忌（打分制、超过 5 个因子、高相关因子堆砌）
3. **事件过滤引擎**（胜率 + 5%-10%）：财报季过滤、重大事件过滤、龙虎榜过滤、涨跌停过滤、舆情过滤
4. **回测与验证系统**（保命的模块）：数据真实、计算真实期望值、只保留 E > 0.5% 的信号、绝对禁止未来函数

### 4.2 当前架构对核心模块的支持度分析

✅ **良好支持的部分**：

1. **因子引擎** → `domains/factor/`
   - 当前架构有独立的 `factor` 领域，支持因子计算、评价、组合。
   - **支持度**：✅ 良好

2. **信号组合引擎** → `domains/strategy/`
   - 当前架构有独立的 `strategy` 领域，支持策略编辑、信号生成。
   - **支持度**：✅ 良好

3. **回测与验证系统** → `domains/backtest/`
   - 当前架构有独立的 `backtest` 领域，支持回测、优化、基准、蒙特卡洛、滑点。
   - **支持度**：✅ 良好

❌ **支持不足的部分**：

1. **事件过滤引擎** → ？
   - 当前架构**没有独立的事件过滤引擎领域**。
   - `alert` 领域负责"规则匹配/通知/异常"，但事件过滤引擎需要过滤"财报季/重大事件/龙虎榜/涨跌停/舆情"等。
   - **建议**：创建独立的 `domains/filter/` 领域，专门负责事件过滤。或者，将事件过滤功能整合到 `alert` 领域中，但需要明确 `alert` 领域的职责扩展。

2. **因子引擎的"多周期因子"支持**：
   - 当前 `domains/factor/` 支持因子计算，但"多周期因子（1 分/15 分/30 分/60 分/日/周，每个周期独立计算）"需要跨周期数据访问。
   - **建议**：在 `domains/market_data/` 中增加多周期数据访问接口，供 `domains/factor/` 调用。

3. **信号组合引擎的"一票否决制（AND）"支持**：
   - 当前 `domains/strategy/` 支持信号生成，但"一票否决制"需要组合多个因子的信号。
   - **建议**：在 `applications/strategy/services.py` 中实现信号组合逻辑（跨领域调用 `factor` 领域）。

### 4.3 架构优化建议

基于项目目标，提出以下架构优化建议：

1. **增加 `domains/filter/` 领域**（事件过滤引擎）：
   - 职责：财报季过滤、重大事件过滤、龙虎榜过滤、涨跌停过滤、舆情过滤
   - 聚合根：FilterRule, FilterResult
   - 与 `alert` 领域的关系：`filter` 领域负责过滤，`alert` 领域负责规则匹配和通知发送

2. **优化 `domains/factor/` 领域的多周期因子支持**：
   - 在 `domains/market_data/` 中增加多周期数据访问接口
   - 在 `domains/factor/services.py` 中增加多周期因子计算逻辑

3. **优化 `domains/strategy/` 领域的信号组合支持**：
   - 在 `applications/strategy/services.py` 中实现信号组合逻辑（跨领域调用 `factor` 领域）
   - 实现"一票否决制（AND）"和"4 个经典信号模板"

4. **增加 `domains/report/` 领域**（后端）：
   - 与前端 `domains/report/` 对齐
   - 职责：PnL 报告生成、持仓报告生成、交易报告生成、HTML 导出

---

## 5. 架构设计优化空间总结

### 5.1 规则优化空间

| 优化项 | 当前问题 | 优化建议 | 优先级 |
|---|---|---|---|
| 规则过于严格 | 缺乏例外机制 | 增加例外机制（如迁移期 `@deprecated` 标注） | 高 |
| 技术栈版本锁定僵化 | 过于严格的版本锁定 | 改为允许 patch 版本自动升级（如 `~6.3.5` 代替 `^6.3.5`） | 中 |
| 规则完整性不足 | 缺少性能、安全、日志规范 | 增加 `08-performance.md`、`09-security.md` 等规则文件 | 中 |
| 规则可执行性不足 | 依赖手动自查 | 在 CI 中增加自动化检查 | 高 |

### 5.2 后端架构优化空间

| 优化项 | 当前问题 | 优化建议 | 优先级 |
|---|---|---|---|
| `alert` 领域职责过重 | "异常"处理涉及多个领域 | 将"异常"处理拆到各领域的 `services.py` 中 | 中 |
| 缺少 `report` 独立领域 | 与前端不对齐 | 创建独立的 `domains/report/` 领域 | 高 |
| Application Service 使用准则缺乏示例 | 只有一个示例 | 增加更多应用场景的示例 | 中 |
| 依赖检查工具未实现 | 文档提到但未实现 | 优先实现 `scripts/ci/check_architecture.py` | 高 |

### 5.3 前端架构优化空间

| 优化项 | 当前问题 | 优化建议 | 优先级 |
|---|---|---|---|
| V3 迁移路径缺失 | 缺乏迁移指南 | 提供迁移指南和迁移期 | 高 |
| `domains/monitor/` 命名不一致 | 与后端 `alert` 不对齐 | 统一命名为 `alert` 或 `monitor` | 低 |
| K 线中枢性能优化策略缺失 | 后端 BFF 聚合性能 | 明确性能优化策略（缓存、分页、Web Worker） | 中 |
| K 线中枢职责边界不清晰 | 缺乏与各领域的交互示例 | 增加交互示例 | 中 |

### 5.4 项目目标支持度优化空间

| 优化项 | 当前问题 | 优化建议 | 优先级 |
|---|---|---|---|
| 事件过滤引擎缺失 | 没有独立的事件过滤引擎领域 | 创建 `domains/filter/` 领域 | 高 |
| 多周期因子支持不足 | 缺乏多周期数据访问接口 | 在 `domains/market_data/` 中增加多周期数据访问接口 | 中 |
| 信号组合引擎支持不足 | 缺乏信号组合逻辑 | 在 `applications/strategy/services.py` 中实现信号组合逻辑 | 中 |

---

## 6. 总结与下一步行动建议

### 6.1 总结

1. **规则体系**：7 个规则文件形成完整约束体系，但存在过于严格、版本锁定僵化、部分禁止事项缺乏例外机制等问题。
2. **后端架构**：7 个领域划分合理，依赖规则清晰，但 Application Service 使用准则需要更详细示例，且缺少 `report` 独立领域。
3. **前端架构**：8 个领域与后端 1:1 镜像对齐良好，但 V3 完全替换 V2 可能导致迁移困难，且 K 线中枢实现细节需要进一步明确。
4. **项目目标对齐**：当前架构支持因子引擎、信号组合引擎、回测与验证系统，但事件过滤引擎缺乏独立领域设计。

### 6.2 下一步行动建议

**高优先级**：
1. 增加规则例外机制，允许迁移期临时使用旧风格代码
2. 实现 `scripts/ci/check_architecture.py` 依赖检查工具
3. 创建后端 `domains/report/` 领域，与前端对齐
4. 创建 `domains/filter/` 领域，支持事件过滤引擎
5. 提供 V3 迁移指南和迁移期

**中优先级**：
1. 优化技术栈版本锁定策略（允许 patch 版本自动升级）
2. 增加 `08-performance.md`、`09-security.md` 等规则文件
3. 增加 Application Service 使用准则的详细示例
4. 优化 K 线中枢性能优化策略
5. 优化多周期因子支持和信号组合引擎支持

**低优先级**：
1. 统一 `domains/monitor/` 与后端 `alert` 的命名
2. 优化 `alert` 领域职责划分

---

## 附录 A: 分析方法说明

本报告采用以下分析方法：

1. **深度阅读**：仔细阅读所有 `.trae/rules/` 规则文件和两个架构文档，理解其内容和意图。
2. **规则一致性检查**：检查规则之间、规则与架构文档之间的一致性。
3. **架构优化空间识别**：基于 DDD 原则、项目目标和行业最佳实践，识别架构设计的优化空间。
4. **项目目标对齐分析**：将架构设计与项目目标进行对齐分析，识别支持不足的部分。

---

## 附录 B: 更新记录

| 版本 | 日期 | 更新内容 | 作者 |
|---|---|---|---|
| V1.2 | 2026-06-17 | 初始版本，完成规则与架构设计分析 | Software Architect Agent |

---

**文档结束**
