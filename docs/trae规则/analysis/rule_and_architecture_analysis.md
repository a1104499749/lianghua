# 规则约束与架构设计分析报告


---

## 二、项目规则约束是否有问题？

### 2.1 规则文件概览

`.trae/rules/` 下共有 7 个规则文件（原 `05-fastapi-migration.md` 已删除，其内容合并到 `01-backend-python.md`）：

| 文件 | 名称 | alwaysApply | globs | 问题描述 |
|------|------|-------------|-------|----------|
| `00-project-overview.md` | 项目总览 | ✅ true | 无 | 核心规则，定义项目目标、7 个 contexts、5 条硬约束、严禁事项 |
| `01-backend-python.md` | 后端 Python/FastAPI 开发规范（包含原 FastAPI 迁移规范） | ❌ false | `backend/**/*.py` | 后端开发规范，目录布局、依赖注入、API 路径、Pydantic v2、因子算法 TA-Lib 优先 |
| `02-frontend-react.md` | 前端 React/TypeScript 开发规范 | ❌ false | `frontend/src/**/*.{ts,tsx}` | 前端开发规范，V3 SmartWorkspace、目录布局、orval、状态分层、跨领域调用 |
| `03-api-design.md` | API 设计与前后端契约规范 | ❌ false | 无 | API 设计规范，统一响应格式、错误码、路由前缀、前后端衔接契约 |
| `04-git-commit.md` | Git 提交信息规范 | ❌ false | 无 | Git 提交规范，格式、subject 规范、body、单 commit 单一职责 |
| `06-testing.md` | 测试开发规范 | ❌ false | `backend/tests/**/*.py` | 测试规范，测试栈、目录布局、协议 fake、端点测试、覆盖率门槛 |
| `07-rule-evolution.md` | 规则进化 | ❌ false | 无 | 规则进化规范，触发条件、进化流程、受影响 rule 速查 |

### 2.2 规则问题分析

#### 问题 1：规则重复（Rule Duplication）

**问题描述**（已解决）：
- `01-backend-python.md` 和 `05-fastapi-migration.md` 内容有重复（都涉及 FastAPI 开发规范）
- 例如，两个文件都提到了"依赖注入：FastAPI Depends + Protocol"、"Pydantic v2 强制"、"严禁事项"

**具体重复内容**：

| 内容 | `01-backend-python.md` | `05-fastapi-migration.md`（已删除） |
|------|------------------------|---------------------------|
| 依赖注入 | §2 Depends + Protocol | §2 Depends + Protocol |
| Application Service | §3 三准则 | §3 编排 |
| API 路径 | §4 `/api/v1/*` | §9 严禁事项第 5 条 |
| Pydantic v2 | §5 强制 | §5 强制 |
| 异步路由 | §6 异步路由 | §4 异步路由 |
| 严禁事项 | §10 严禁事项 | §9 严禁事项 |

**影响**：
- 规则维护困难：修改一处需要同步修改另一处
- 规则理解困难：开发者不知道以哪个为准

**解决方案**（已执行）：
- **方案 A**：删除 `05-fastapi-migration.md`，将其内容合并到 `01-backend-python.md`
- 已完成：2026-06-17 删除了 `05-fastapi-migration.md`，并更新了 `01-backend-python.md` 的说明

#### 问题 2：规则冲突（Rule Conflict）

**问题描述**：
- 需要检查规则之间是否有冲突

**检查结果**：
- **无明确冲突**：8 个规则文件之间没有明确的冲突
- **但存在不一致**：例如，`00-project-overview.md` 说"7 个后端 contexts"，但 `01-backend-python.md` §1 目录布局中列出了 7 个 contexts（`market_data/factor/strategy/backtest/portfolio/alert/risk`），而 `03-api-design.md` §4 说"7 个 contexts"，但实际上列出了 8 个（`market_data/factor/strategy/backtest/portfolio/alert/report/risks`）

**不一致地方**：

| 文件 | 内容 | 问题 |
|------|------|------|
| `00-project-overview.md` §2 | "7 个后端 contexts" | 实际列出了 7 个：market_data/factor/strategy/backtest/portfolio/alert/risk |
| `03-api-design.md` §4 | "7 个 contexts" | 实际列出了 8 个 router：market_data/factor/strategies/backtests/portfolio/alerts/reports/risks |
| `01-backend-python.md` §1 | 目录布局中列出了 7 个 contexts | 与 `00-project-overview.md` 一致 |

**分析**：
- `03-api-design.md` §4 中的"7 个 contexts"是错的，实际上是 8 个 router（对应 7 个 contexts + 1 个 report）
- report 不是一个独立的 context，而是 `backtest` context 的一部分（`domains/backtest/report.py`）

**建议**：
- 修正 `03-api-design.md` §4 中的错误：应该是"7 个 contexts + 1 个 report router"

#### 问题 3：规则过于严格（Overly Strict Rules）

**问题描述**：
- 某些规则可能过于严格，导致开发效率降低

**具体规则**：

| 规则 | 文件 | 问题 | 建议 |
|------|------|------|------|
| 禁止新增 requirements.txt 之外的依赖 | `00-project-overview.md` §5 严禁事项第 13 条 | 如果需要引入新的可视化库（如 `plotly`），是否需要走评审流程？ | 明确"新增依赖评审流程"：需要新增依赖时，先提 issue 讨论，评审通过后才能新增 |
| 禁止 `from core.` import | `00-project-overview.md` §5 严禁事项第 4 条 | 某些旧代码可能还在使用 `core/`，需要给出迁移指南 | 提供"从 `core/` 迁移到 DDD 架构的指南" |
| 禁止写兼容代码 | `00-project-overview.md` §5 严禁事项第 12 条 | 在迁移期间，可能需要临时兼容代码 | 明确"迁移期间的临时兼容代码"规则：可以写兼容代码，但必须标注 `@deprecated`，并在 1 个月内删除 |

#### 问题 4：规则缺失（Missing Rules）

**问题描述**：
- 某些重要的开发场景可能没有规则覆盖

**缺失的规则**：

| 场景 | 现有规则 | 问题 | 建议 |
|------|----------|------|------|
| 错误处理 | `01-backend-python.md` §9、`03-api-design.md` §2 | 有错误响应格式规范，但缺少错误处理最佳实践 | 新增"错误处理最佳实践"规则：何时抛异常、何时返回错误码、如何记录错误日志 |
| 日志规范 | 无 | 规则中没有明确日志格式、日志级别、日志输出位置 | 新增 `08-logging.md` 规则：日志格式、日志级别、日志输出位置、敏感信息脱敏 |
| 安全规范 | 无 | 规则中没有明确安全最佳实践 | 新增 `09-security.md` 规则：输入验证、SQL 注入防护、XSS 防护、CSRF 防护 |
| 性能优化规范 | 无 | 规则中没有明确性能优化最佳实践 | 新增 `10-performance.md` 规则：缓存策略、数据库查询优化、前端性能优化 |
| 代码审查规范 | 无 | 规则中没有明确代码审查流程 | 新增 `11-code-review.md` 规则：代码审查 checklist、审查重点、审查工具 |

#### 问题 5：规则执行机制不明确（Rule Enforcement Mechanism）

**问题描述**：
- 规则文件定义了规范，但如何确保执行？

**现有执行机制**：
- `07-rule-evolution.md` 提到了 `arch-audit` skill（`trae/skills/arch-audit/`）
- `00-project-overview.md` §6 提到了"速查命令"（`grep -rn "set_xxx_deps" backend/` 等）

**问题**：
- `arch-audit` skill 是否真正执行？是否需要手动执行？能否自动化？
- "速查命令"是否需要每次提交前手动执行？能否集成到 CI？

**建议**：
- **自动化规则检查**：在 CI 中集成 `arch-audit` skill，每次提交前自动检查规则违反
- **Git pre-commit hook**：在 Git pre-commit hook 中执行"速查命令"，如果发现规则违反，阻止提交
- **定期规则审查**：每月执行一次 `arch-audit`，生成规则遵守报告

### 2.3 规则优化建议

#### 建议 1：合并重复规则（已完成）

**操作**（已完成：2026-06-17）：
- 删除 `05-fastapi-migration.md`
- 将其内容合并到 `01-backend-python.md`
- 在 `01-backend-python.md` 开头明确"本文档包含 FastAPI 开发的所有规范"
- 更新了 `README.md`、`docs/K线中枢/K线面板优化设计文档-v1.1.md`、`docs/conversation-log.md`、`docs/API架构升级/V2版本功能规划-v2.md` 中的引用

#### 建议 2：修正不一致规则

**操作**：
- 修正 `03-api-design.md` §4 中的错误：将"7 个 contexts"改为"7 个 contexts + 1 个 report router"
- 统一 8 个规则文件中的术语：例如，"contexts" vs "上下文"、"router" vs "路由"

#### 建议 3：明确规则例外情况

**操作**：
- 在 `00-project-overview.md` 中新增"规则例外情况"章节：
  - 何时可以申请规则例外？
  - 规则例外的审批流程是什么？
  - 规则例外的最长有效期是多久？

#### 建议 4：新增缺失规则

**操作**：
- 新增 `08-logging.md`：日志规范
- 新增 `09-security.md`：安全规范
- 新增 `10-performance.md`：性能优化规范
- 新增 `11-code-review.md`：代码审查规范

#### 建议 5：自动化规则执行

**操作**：
- 在 CI 中集成 `arch-audit` skill
- 配置 Git pre-commit hook
- 定期生成规则遵守报告

### 2.4 总结

**规则文件存在的问题**（已解决部分已标注）：
1. **规则重复**（已解决）：`01-backend-python.md` 和 `05-fastapi-migration.md` 内容重复，已删除 `05-fastapi-migration.md`
2. **规则不一致**：某些术语、数字不一致
3. **规则过于严格**：某些规则没有例外情况
4. **规则缺失**：某些重要场景没有规则覆盖
5. **规则执行机制不明确**：如何确保规则被执行？

**优化建议**：
1. 合并重复规则
2. 修正不一致规则
3. 明确规则例外情况
4. 新增缺失规则
5. 自动化规则执行

---

## 三、基于项目目标，架构设计是否有优化空间？

### 3.1 项目目标回顾

从 `docs/项目目标/项目目标-个人量化到底要什么V1.1.md`：

```
个人量化系统 = 因子引擎 + 事件过滤 + 回测验证 + 纪律执行

🎯 一、核心目标（只有一个）
构建一个正期望值的、可重复的、机械化的交易系统
不追求高胜率，追求稳定的正期望值

📋 二、系统的 4 个核心模块（就这 4 个，不多）
✅ 模块 1：因子引擎（核心中的核心）
✅ 模块 2：信号组合引擎
✅ 模块 3：事件过滤引擎（胜率 + 5%-10%）
✅ 模块 4：回测与验证系统（保命的模块）

🎯 三、工程化实现路线（就按这个来）
✅ 离线计算（盘后跑）：日线、周线、60 分钟因子 → 存数据库
✅ 实盘计算（盘中跑）：只算 1 分钟、15 分钟、30 分钟小周期
```

### 3.2 当前架构回顾

**后端 DDD v2 架构**：
- 7 个 contexts：market_data / factor / strategy / backtest / portfolio / alert / risk
- 7 个 application services：market_data / factor / strategy / backtest / portfolio / alert / report

**前端 DDD v2 架构**：
- 8 个领域：market-data / factor / strategy / backtest / portfolio / monitor / report / risk

### 3.3 架构优化建议

#### 优化 1：明确"信号组合引擎"的架构位置

**问题**：
- 项目目标中明确提到"信号组合引擎"是 4 个核心模块之一
- 但当前架构中，"信号组合引擎"放在 `strategy` context 中（`domains/strategy/signal_combination.py`）
- 这可能导致 `strategy` context 职责过重

**建议**：
- **方案 A**：将"信号组合引擎"从 `strategy` context 拆分出来，成为独立的 `signal` context
  - 优点：单一职责清晰，`strategy` context 只负责策略编辑和策略执行
  - 缺点：增加一个新的 context，架构复杂度增加
- **方案 B**：保持现状，但在 `strategy` context 中明确"信号组合引擎"的边界
  - 优点：不增加架构复杂度
  - 缺点：`strategy` context 职责仍然过重

**推荐**：**方案 A**（拆分 `signal` context）

**理由**：
- 项目目标中明确提到"信号组合引擎"是核心模块，应该独立
- `strategy` context 当前已经很复杂（策略编辑、信号生成、信号组合），拆分后更易维护
- 从 bug 报告来看，`signal_combination.py` 有 421 行，职责混合（C-01），拆分后可以改善

**实施步骤**：
1. 创建 `domains/signal/` 目录
2. 将 `domains/strategy/signal_combination.py` 移到 `domains/signal/services.py`
3. 将 `applications/signal/services.py` 移到 `applications/signal/services.py`（已有）
4. 将 `infrastructure/signal/repositories.py` 移到 `infrastructure/signal/repositories.py`（已有）
5. 更新 `presentation/api/v1/signals.py`（已有，但需要重构）
6. 更新依赖关系

#### 优化 2：落地"事件过滤引擎"

**问题**：
- 项目目标中明确提到"事件过滤引擎"是 4 个核心模块之一（胜率 + 5%-10%）
- 但当前架构中没有明确的"事件过滤引擎"
- bug 报告中的 `alert/evaluator.py` 可能是事件过滤的一部分，但它在 domain 层直接 `import sqlite3`（A-03）

**建议**：
- **明确"事件过滤引擎"的架构位置**：
  - 事件过滤 = 技术信号出来后，过 5 个过滤器（财报季过滤、重大事件过滤、龙虎榜过滤、涨跌停过滤、舆情过滤）
  - 这 5 个过滤器应该作为 `signal` context 的一部分（如果按优化 1 拆分）或 `strategy` context 的一部分（如果不拆分）
  - 每个过滤器是一个独立的 domain service

**实施步骤**：
1. 在 `domains/signal/` 下创建 `filters.py`（如果按优化 1 拆分）
2. 实现 5 个过滤器：
   - `EarningsFilter`（财报季过滤）
   - `MajorEventFilter`（重大事件过滤）
   - `DragonTigerFilter`（龙虎榜过滤）
   - `LimitUpDownFilter`（涨跌停过滤）
   - `SentimentFilter`（舆情过滤）
3. 在 `SignalCombinationEngine` 中调用这些过滤器

#### 优化 3：强化"回测与验证系统"

**问题**：
- 项目目标中明确提到"回测与验证系统"是保命的模块
- 当前 `backtest` context 已经有了回测引擎、参数优化、基准对比、蒙特卡洛模拟
- 但可能缺少"参数敏感性分析"、"过拟合检测"等功能

**建议**：
- **增加"参数敏感性分析"**：
  - 功能：分析策略参数微小变化对回测结果的影响
  - 实现：在 `domains/backtest/services.py` 中新增 `sensitivity_analysis()` 方法
- **增加"过拟合检测"**：
  - 功能：检测策略是否过拟合（如，训练集和测试集表现差异过大）
  - 实现：在 `domains/backtest/services.py` 中新增 `overfitting_detection()` 方法
- **增加"样本外测试"**：
  - 功能：保留最近 N 根 K 线作为样本外数据，不参与参数优化
  - 实现：在 `BacktestRequest` 中新增 `out_of_sample_ratio` 参数

#### 优化 4：明确"纪律执行"的架构位置

**问题**：
- 项目目标中明确提到"纪律执行"
- 但当前架构中，"纪律执行"没有明确对应模块
- 可能分散在 `portfolio`（模拟交易）和 `risk`（风控）中

**建议**：
- **"纪律执行" = 严格的仓位管理 + 严格的止损止盈**
- **架构位置**：
  - 仓位管理：`risk` context（`PositionSizer`）
  - 止损止盈：`risk` context（`StopLoss` / `TakeProfit`）
  - 执行：`portfolio` context（撮合引擎在下单前调用 `risk` context 校验）

**实施步骤**：
1. 在 `domains/risk/services.py` 中强化 `PositionSizer`、`StopLoss`、`TakeProfit`
2. 在 `domains/portfolio/services.py` 中，下单前调用 `risk` context 校验
3. 在前端 `domains/risk/` 中提供"纪律执行"配置界面

#### 优化 5：优化前端领域实现优先级

**问题**：
- 当前前端有 8 个领域，但某些领域的实现可能不够完善
- 项目目标中的 4 个核心模块都需要前端界面

**建议**：
- **优先实现核心模块的前端**：
  - 第一优先级：`factor`（因子引擎）、`strategy`（信号组合引擎）、`backtest`（回测与验证系统）
  - 第二优先级：`risk`（纪律执行）、`portfolio`（模拟交易）
  - 第三优先级：`market-data`（数据查看）、`monitor`（监控）、`report`（报告）

**实施步骤**：
1. 完成 `domains/factor/` 的前端实现（FactorList、FactorEvaluation、FactorScoring）
2. 完成 `domains/strategy/` 的前端实现（StrategyEditor、SignalCombination、SignalMonitor）
3. 完成 `domains/backtest/` 的前端实现（BacktestTask、BacktestResult、SensitivityAnalysis）
4. 完成 `domains/risk/` 的前端实现（RiskProfile、PositionSizer、StopLoss/TakeProfit）
5. 完成 `domains/portfolio/` 的前端实现（OrderManagement、PositionManagement、CashManagement）

### 3.4 架构优化总结

| 优化 | 问题 | 建议 | 优先级 |
|------|------|------|--------|
| **优化 1** | `strategy` context 职责过重 | 拆分 `signal` context | 高 |
| **优化 2** | "事件过滤引擎"没有落地 | 在 `signal` context 中实现 5 个过滤器 | 高 |
| **优化 3** | "回测与验证系统"需要强化 | 增加参数敏感性分析、过拟合检测、样本外测试 | 中 |
| **优化 4** | "纪律执行"架构位置不明确 | 明确 `risk` + `portfolio` 协作 | 中 |
| **优化 5** | 前端领域实现优先级不明确 | 优先实现核心模块的前端 | 低 |

---

## 四、综合建议

### 4.1 立即修复的 Bug（高优先级）

1. **D-01**：冷却期硬编码 3 天 → 改为 `rule.cooldown_days`
2. **D-05**：`box_strength` 使用错误索引 → 改为 `best_left`
3. **A-03**：domain 层直接 `import sqlite3` → 移到 infrastructure 层
4. **B-08**：`calculate_latest_score` 浪费计算 → 只计算最后一根 K 线

### 4.2 规则优化（中优先级）

1. ~~合并 `01-backend-python.md` 和 `05-fastapi-migration.md`~~（已完成：2026-06-17 删除了 `05-fastapi-migration.md`）
2. 修正 `03-api-design.md` §4 中的错误（已完成：2026-06-17 修正了标题和表格）
3. 新增 `08-logging.md`、`09-security.md`、`10-performance.md`、`11-code-review.md`
4. 在 CI 中集成 `arch-audit` skill

### 4.3 架构优化（低优先级）

1. 拆分 `signal` context（优化 1）
2. 落地"事件过滤引擎"（优化 2）
3. 强化"回测与验证系统"（优化 3）
4. 明确"纪律执行"架构位置（优化 4）
5. 优化前端领域实现优先级（优化 5）

---

## 五、附录：规则文件检查清单

### 5.1 规则重复检查

- [x] `01-backend-python.md` 和 `05-fastapi-migration.md` 是否重复？（已解决：2026-06-17 删除了 `05-fastapi-migration.md`）
- [x] 如果重复，是否应该合并？（已解决：已合并到 `01-backend-python.md`）

### 5.2 规则冲突检查

- [ ] 7 个规则文件之间是否有冲突？
- [ ] 术语是否一致？（如，"contexts" vs "上下文"）
- [ ] 数字是否一致？（如，"7 个 contexts" vs "8 个 router"）

### 5.3 规则过于严格检查

- [ ] 是否有规则没有例外情况？
- [ ] 是否有规则导致开发效率降低？

### 5.4 规则缺失检查

- [ ] 错误处理规范是否完整？
- [ ] 日志规范是否完整？
- [ ] 安全规范是否完整？
- [ ] 性能优化规范是否完整？
- [ ] 代码审查规范是否完整？

### 5.5 规则执行机制检查

- [ ] `arch-audit` skill 是否真正执行？
- [ ] 是否应该集成到 CI？
- [ ] 是否应该配置 Git pre-commit hook？

---

**报告生成时间**: 2026-06-17  
**分析人**: AI Assistant  
**分析方法**: 逐文件读取 + 代码逐行核查 + 规则对比分析
