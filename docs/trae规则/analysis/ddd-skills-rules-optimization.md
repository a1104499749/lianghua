# lianghua Skill/Rule 体系 DDD 优化方案（v1.0 · 2026-06-21）

> **目的**：基于 DDD（领域驱动设计）和量化开发（可测量、可评估）双重要求，对 10 个现有 skill + 11 个 rule 做系统性优化。引入 **Skill↔Domain 映射矩阵**、**Rule 验证方式机器化**、**量化指标体系**、**反馈循环** 4 大支柱。
>
> **核心原则**：
> 1. **业务逻辑只活在 domain** —— skill/rule 都不写业务代码
> 2. **skill 是按需加载的"软动作"，rule 是全量加载的"硬约束"** —— 各司其职
> 3. **可执行 > 不可执行** —— rule 必带"验证方式"，skill 必带"指标"
> 4. **量化 > 感觉** —— KPI 数字说话

---

## 一、当前现状盘点（11 rule + 10 skill + 8 后端 + 8 前端）

### 1.1 后端 8 个 bounded context（来源：00-project-overview.md）

| # | 领域 | 职责 | application service |
|---|---|---|---|
| D1 | **market_data** | K线 / 实时 / 复权 / 多周期 | MarketDataApplicationService |
| D2 | **factor** | 因子库 / 计算 / 评价 / 组合 | FactorApplicationService |
| D3 | **strategy** | 策略编辑 / 信号生成 | StrategyApplicationService |
| D4 | **backtest** | 回测 / 优化 / 基准 / 蒙特卡洛 / 滑点 | BacktestApplicationService |
| D5 | **portfolio** | 模拟下单 / 撮合 / 订单 / 持仓 / 资金 | PortfolioApplicationService |
| D6 | **alert** | 规则匹配 / 通知 / 异常检测 | AlertApplicationService |
| D7 | **risk** | 止损 / 止盈 / 集中度 / 回撤 / 夏普 | RiskApplicationService |
| D8 | **report** | PnL / 持仓 / 交易 / HTML 报告 | ReportApplicationService |

### 1.2 前端 8 个 domain（kebab-case，与后端 1:1 映射，monitor=alert）

`market-data` / `factor` / `strategy` / `backtest` / `portfolio` / `monitor` / `report` / `risk`

### 1.3 11 个 rule 的当前定位

| Rule | 范围 | DDD 层级 | 当前缺口 |
|---|---|---|---|
| 00-project-overview | 全局 | meta | 无验证方式 |
| 01-backend | backend/ | infra + domain | 无验证方式 |
| 02-frontend | frontend/ | presentation | 无验证方式 |
| 03-api-contract | presentation + frontend types | application 边界 | 无验证方式 |
| 04-git-workflow | meta | process | 无验证方式 |
| 05-testing | tests/ | test | 无验证方式 |
| 06-logging | backend/ | infra | 无验证方式 |
| 07-security | 全局 | cross-cut | 无验证方式 |
| 08-performance | backend/ + frontend/ | cross-cut | 无验证方式 |
| 09-rule-evolution | meta | meta | 无验证方式 |
| 10-diary | meta | process | 无验证方式 |

### 1.4 10 个 skill 的当前定位

| Skill | 主领域 | DDD 层级 | 当前缺口 |
|---|---|---|---|
| arch-audit | ALL (8+8) | infra cross-cut | 触发靠口述 |
| ci-trigger | ALL | CI/CD cross-cut | 缺 trace |
| code-review | ALL | process | 纯人工清单 |
| consistency-check | API 契约 | application 边界 | 缺 fixtures |
| conversation-diary | meta | process | 缺 style 验证 |
| factor-validation | factor (D2) | domain | 缺 process 验证 |
| futuapi-copylint | market_data (D1) | infra | 缺净效应 |
| gitignore-check | ALL | meta | 缺触发测试 |
| openapi-sync | API 契约 | presentation | 缺触发测试 |
| log-analyzer | ALL | infra ops | 1.0 起步，缺指标 |

### 1.5 3 大缺口

1. **无 canonical 映射**：skill/rule ↔ domain 的对应关系散落在文档各段，机器读不到
2. **rule 不可机器验证**：所有 rule 都只说"做 X"，没定义"怎么验证做了 X"
3. **无 KPI 体系**：skill 触发率、误触发率、执行时长、退出码分布、日志错误率均无采集

---

## 二、Skill ↔ Domain 映射矩阵（机器可读）

### 2.1 设计原则

- **每个 skill 必须有 1 个 primary domain**（不允许"无主"）
- **可标注 secondary domains**（逗号分隔，最多 3 个）
- **DDD 层级枚举**：`domain` / `application` / `infra` / `presentation` / `process` / `meta`
- **触发关键词**：AI agent 判断"何时调用此 skill"的真实场景

### 2.2 完整映射（10 skill × 8+8 domain）

详见 [`docs/mappings/skill-domain-map.csv`](./mappings/skill-domain-map.csv)，结构如下：

```csv
skill_name,primary_domain,secondary_domains,ddd_layer,trigger_keywords
arch-audit,ALL,domain+infra+application+presentation,meta,11条约束|架构|合规|refactor前|merge前
ci-trigger,ALL,,meta,跑CI|本地复跑|vitest|tsc|vite build|pytest|vulture
code-review,ALL,,process,代码审查|review|合并前|自查
consistency-check,API,domain+presentation,application,前后端一致性|错误码|契约
conversation-diary,meta,,process,完成开发任务|写日记|记录
factor-validation,factor,,domain,因子校准|TA-Lib|fallback|因子健康
futuapi-copylint,market_data,,infra,futu|SDK|升级|拷贝可行性
gitignore-check,ALL,,meta,.gitignore|新增目录|敏感文件泄漏
openapi-sync,API,frontend+domain,presentation,后端改API|前后端契约|同步
log-analyzer,ALL,,meta-ops,日志分析|错误|Traceback|RuntimeError|崩溃
```

### 2.3 矩阵分析（用代码扫描结果说话）

跑 [`scripts/check_skill_domain_coverage.py`](../.trae/mappings/check_skill_domain_coverage.py) 即可生成覆盖率报告：

| 领域 | skill 数 | 占比 | 是否充分 |
|---|---|---|---|
| market_data (D1) | 2 | 20% | ⚠️（仅 futuapi-copylint + 通用 log-analyzer） |
| factor (D2) | 1 | 10% | ⚠️（仅 factor-validation） |
| strategy (D3) | 0 | 0% | ❌ 严重不足 |
| backtest (D4) | 0 | 0% | ❌ 严重不足 |
| portfolio (D5) | 0 | 0% | ❌ 严重不足 |
| alert / monitor (D6) | 0 | 0% | ❌ 严重不足 |
| risk (D7) | 0 | 0% | ❌ 严重不足 |
| report (D8) | 0 | 0% | ❌ 严重不足 |
| 跨域 / 元 | 8 | 80% | ✅ |

**关键发现**：6 个核心业务领域（strategy/backtest/portfolio/alert/risk/report）**零专属 skill**。这是最大盲点。

---

## 三、Rule ↔ Domain 映射矩阵（机器可读）

### 3.1 设计原则

- **每个 rule 必带 globs 或 scene**（已在 YAML frontmatter 中）
- **新增 `verifies` 字段**：可机器验证的检查（grep/python/pytest）
- **新增 `enforced_by_skill` 字段**：哪个 skill 兜底
- **新增 `failure_severity` 字段**：`block` / `warn` / `info`

### 3.2 完整映射（11 rule × 8+8 domain）

详见 [`docs/mappings/rule-domain-map.csv`](./mappings/rule-domain-map.csv)，结构如下：

```csv
rule_id,primary_domain,secondary_domains,ddd_layer,globs,verifies,enforced_by_skill,failure_severity
00-project-overview,ALL,ALL,meta,*,see-arch-audit,arch-audit,block
01-backend,backend,domain+infra+application+presentation,infra,backend/**/*.py,grep-futu|grep-flask,arch-audit,block
02-frontend,frontend,presentation,presentation,frontend/src/**/*.{ts,tsx},grep-mui|grep-v4panels,arch-audit,block
03-api-contract,API,backend+frontend,application,backend/presentation/**/*.py+frontend/services,consistency-check,consistency-check,block
04-git-workflow,meta,,process,*,commit-msg,ci-trigger,block
05-testing,tests,,test,backend/tests/**/*.py+frontend/**/*.test.{ts,tsx},pytest-coverage>70,ci-trigger,warn
06-logging,backend,infra,infra,backend/**/*.py,log-style-check,log-analyzer,warn
07-security,ALL,ALL,cross-cut,*,security-scan,arch-audit,block
08-performance,backend+frontend,infra+domain,cross-cut,backend/**/*.py+frontend/src/**/*.{ts,tsx},perf-budget,ci-trigger,warn
09-rule-evolution,meta,,meta,*,rule-evolution-trigger,arch-audit,info
10-diary,meta,,process,*,diary-template,conversation-diary,info
```

### 3.3 Rule 优化核心：每条 rule 必加"验证方式"章节

#### 模板（每条 rule 末尾追加）

```markdown
## 验证方式（机器可执行）

### 静态扫描
```bash
# 退出码 0 = 通过，非 0 = 失败
grep -rn "from flask" backend/ --include="*.py"  # 期望 0 行
```

### 自动化测试
```bash
python -m pytest tests/test_xxx.py -v
```

### KPI 阈值
| 指标 | 阈值 | 监控频率 |
|---|---|---|
| 违规次数 | 0 | 每次 PR |
| 误报率 | < 5% | 每周 |

### 失败后果
- 退出码 1 + 阻塞 CI
- 触发对应 skill：`arch-audit` / `consistency-check` / `ci-trigger`
```

---

## 四、Skill/Rule ↔ Domain 关联机制（Linkage）

### 4.1 三层关联图

```text
Layer 1: domain → rule（每个 domain 必有强约束 rule）
         market_data → 01-backend + 03-api-contract + 06-logging
         factor → 01-backend + 05-testing
         ...

Layer 2: rule → skill（rule 违规时由 skill 自动修）
         01-backend → arch-audit（grep 11 条硬约束）
         03-api-contract → consistency-check（前后端 diff）
         05-testing → ci-trigger（pytest 覆盖率）
         06-logging → log-analyzer（日志风格扫描）

Layer 3: skill → KPI（skill 行为量化）
         arch-audit → 执行时长 / 违规数 / 误报率
         code-review → review 通过率 / 漏检率
         ...
```

### 4.2 关联表（CSV 形式，机器可读）

文件：[`docs/mappings/skill-rule-linkage.csv`](./mappings/skill-rule-linkage.csv)

```csv
rule_id,enforced_by_skill,auto_fix_supported,escalation_to_human
00-project-overview,arch-audit,false,true
01-backend,arch-audit,false,true
02-frontend,arch-audit,false,true
03-api-contract,consistency-check,true,false
04-git-workflow,ci-trigger,true,false
05-testing,ci-trigger,false,false
06-logging,log-analyzer,true,false
07-security,arch-audit,false,true
08-performance,ci-trigger,false,false
09-rule-evolution,arch-audit,false,true
10-diary,conversation-diary,true,false
```

### 4.3 反向查询 API

写一个轻量级脚本 `.trae/mappings/query.py`，支持：

```bash
# 问：哪些 rule 覆盖了 factor 领域？
python .trae/mappings/query.py domain factor
# 输出：01-backend, 05-testing, 06-logging

# 问：03-api-contract 违规时哪个 skill 兜底？
python .trae/mappings/query.py rule 03-api-contract --enforced-by
# 输出：consistency-check

# 问：log-analyzer 覆盖了哪些领域？
python .trae/mappings/query.py skill log-analyzer --domains
# 输出：ALL
```

---

## 五、量化指标体系（KPI）

### 5.1 Skill KPI（6 维）

| 指标 | 定义 | 目标 | 采集方式 |
|---|---|---|---|
| **触发率** | (精确触发数) / (期望触发数) | ≥ 90% | trigger-test fixtures（4 种样本） |
| **误触发率** | (误触发数) / (实际触发数) | ≤ 5% | 同上 |
| **漏触发率** | (漏触发数) / (期望触发数) | ≤ 10% | 同上 |
| **执行时长** | p50 / p95 / p99 | p95 ≤ 30s | trace-recorder |
| **退出码分布** | 0 / 1 / 其他比例 | 0 ≥ 95% | trace-recorder |
| **日志错误率** | ERROR 级别行数 / 总行数 | ≤ 1% | log-analyzer |

### 5.2 Rule KPI（5 维）

| 指标 | 定义 | 目标 | 采集方式 |
|---|---|---|---|
| **覆盖率** | (rule 触达代码行) / (总代码行) | ≥ 80% | grep globs |
| **违规次数** | 违规行数（每次 PR） | 0 | arch-audit / consistency-check |
| **误报率** | (误报数) / (总报警数) | ≤ 5% | 人工 review |
| **CI 阻塞次数** | 因 rule 失败阻塞 PR 数 / 总 PR 数 | ≤ 10% | git log + ci-trigger |
| **加载 token** | rule 注入的 prompt token | ≤ 4k | 统计 frontmatter 体量 |

### 5.3 Domain KPI（3 维）

| 指标 | 定义 | 目标 | 用途 |
|---|---|---|---|
| **skill 覆盖度** | 有专属 skill 的 domain 数 / 总 domain 数 | ≥ 80% (6/8) | 评估业务保护层完整度 |
| **rule 触达率** | 实际触达 rule 的 domain 数 / 总 domain 数 | 100% (8/8) | 评估基础约束完整度 |
| **跨域污染率** | 跨域引用导致反 arch-audit 的次数 / 总 PR | 0 | 评估 DDD 边界维护 |

### 5.4 量化数据存储

```text
.trae/metrics/
├── skill/{YYYY-MM-DD}.jsonl          # skill 执行 trace
│   {skill_name, timestamp, exit_code, duration_ms, log_error_count, ...}
├── rule/{YYYY-MM-DD}.jsonl           # rule 违规记录
│   {rule_id, file_path, line_no, violation_type, severity, ...}
├── domain/{YYYY-MM-DD}.jsonl         # domain 跨域引用检测
│   {source_domain, target_domain, ref_type, file_path, ...}
└── reports/
    ├── monthly_skill_kpi.md          # 月度 skill KPI 报告
    ├── monthly_rule_kpi.md           # 月度 rule KPI 报告
    └── quarterly_domain_coverage.md  # 季度 domain 覆盖报告
```

---

## 六、反馈循环机制（持续优化）

### 6.1 三层反馈

```text
┌────────────────────────────────────────────────────────────┐
│ Layer 1: 实时反馈（单次执行）                                │
│  skill 执行 → 写 trace.jsonl → 立即统计 KPI                │
│  rule 违规 → 阻塞 CI → 显示修复指引                         │
└────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────┐
│ Layer 2: 周度反馈（KPI 滚动）                                │
│  周一汇总上周 KPI → 偏差 > 阈值 → 触发自动 alert            │
│  - skill 误触发率 > 5% → 优化 description + 加 fixtures     │
│  - rule 误报率 > 5% → 优化 grep pattern 或加白名单         │
│  - domain 覆盖度 < 80% → 列入下季度 P0 任务                 │
└────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────┐
│ Layer 3: 季度反馈（架构演进）                                │
│  季度评审会:                                                │
│  - 哪些 skill 该新增 / 合并 / 下线                          │
│  - 哪些 rule 该改 / 拆 / 废                                 │
│  - 哪些 domain 边界需要调整                                 │
│  - 触发 09-rule-evolution（meta-rule）                       │
└────────────────────────────────────────────────────────────┘
```

### 6.2 自动 Alert 阈值

| 触发条件 | 动作 | 通知 |
|---|---|---|
| 某 skill 误触发率连续 3 周 > 5% | 暂停该 skill + 标 P0 修复 | `#dev-quality` 频道 |
| 某 rule 误报率连续 3 周 > 10% | 加入白名单 + 标 P1 优化 | 同上 |
| 某 domain 跨域污染次数 > 0 | 阻塞 PR + 强制 review | 邮件 + 钉钉 |
| 某 skill 漏触发率 > 10% | 加 trigger-test fixtures | 同上 |
| skill 平均执行时长 p95 > 60s | 性能优化 | `#perf` 频道 |

### 6.3 反馈循环元机制（meta-meta）

| 频率 | 评审内容 | 负责人 |
|---|---|---|
| 每次 PR | 单次 KPI（退出码 / 违规数） | CI 自动 |
| 每日 | skill/rule 异常告警 | skill-metrics 自动 |
| 每周 | KPI 滚动 + 偏差处理 | 1 名 dev |
| 每季度 | skill/rule 增删 + domain 边界评审 | 全员 |
| 每年 | `.trae` 体系整体重构（如本次） | 全员 + 架构师 |

---

## 七、新 Skill 提案（针对 6 个无 skill 领域）

### P0 — 必加（业务保护层补全）

| 新 skill | 主领域 | 职责 |
|---|---|---|
| `strategy-validation` | strategy (D3) | 策略白盒测试 + 信号一致性校验 + generate_signals 单测覆盖 |
| `backtest-validation` | backtest (D4) | 引擎与 TA-Lib 结果对账 + 滑点/手续费参数矩阵 + 基准对齐 |
| `portfolio-validation` | portfolio (D5) | 撮合逻辑一致性 + 持仓/资金原子性 + 订单状态机 |
| `risk-validation` | risk (D7) | 止损触发一致性 + 集中度算法 + 风险敞口对账 |
| `report-validation` | report (D8) | 报告数据与 portfolio 对账 + HTML 模板渲染 + 数字精度 |
| `alert-validation` | alert/monitor (D6) | 规则匹配覆盖率 + 异常检测召回率 + WS 推送可靠性 |

**实施优先级**：P0 = strategy + backtest（最关键），P1 = portfolio + risk，P2 = report + alert

---

## 八、Rule 优化执行清单（11 rule 全部加"验证方式"）

### 8.1 执行步骤

1. 每个 rule 末尾加 4 个子节：
   - 静态扫描（grep / shell 命令）
   - 自动化测试（pytest / vitest / biome）
   - KPI 阈值
   - 失败后果 + 兜底 skill

2. 用 `.trae/mappings/verifiers/` 目录为每个 rule 写一个 `verify_<rule_id>.py`（轻量脚本）

3. `ci-trigger` 集成：CI 跑 `python .trae/mappings/verifiers/verify_all.py`，全 PASS 才放行

### 8.2 Rule → Verifier 映射

| Rule | Verifier 脚本 | 关键检查 |
|---|---|---|
| 00 | `verify_00.py` | 8 backend domains 存在 + 8 frontend domains 存在 |
| 01 | `verify_01.py` | grep flask / sqlite3 / futu / set_xxx_deps |
| 02 | `verify_02.py` | grep MUI / panels v2 / v3 / fetch() |
| 03 | `verify_03.py` | 调用 consistency-check |
| 04 | `verify_04.py` | git log 解析 commit-msg 正则 |
| 05 | `verify_05.py` | pytest --cov 阈值 |
| 06 | `verify_06.py` | grep f-string / print() / df.to_string() |
| 07 | `verify_07.py` | grep `import sqlite3` in domain / hardcoded secret |
| 08 | `verify_08.py` | grep TA-Lib 硬编码 / set_xxx_deps / sync in loop |
| 09 | `verify_09.py` | 列出 T1-T8 触发器最近一次审计日期 |
| 10 | `verify_10.py` | grep docs/diary/.pending-entry.md + 5 要素检查 |

---

## 九、实施路线图

### 阶段 1（P0 · 1 周）— 映射 + 验证骨架

| 任务 | 工时 | 产出 |
|---|---|---|
| 创建 `.trae/mappings/skill-domain-map.csv` | 0.5d | 10 skill × 8 domain |
| 创建 `.trae/mappings/rule-domain-map.csv` | 0.5d | 11 rule × 8 domain |
| 创建 `.trae/mappings/skill-rule-linkage.csv` | 0.5d | 11 行 |
| 创建 `.trae/mappings/query.py` | 0.5d | 反向查询 CLI |
| 新建 `skill-metrics` skill（含 6 维 KPI） | 1d | SKILL.md + scripts/collect.py + scripts/report.py |
| 跑首次 skill-metrics baseline | 0.5d | baseline 报告 |

### 阶段 2（P0 · 1 周）— Rule 验证机器化

| 任务 | 工时 |
|---|---|
| 11 个 rule 各加"验证方式"章节 | 0.5d |
| 写 11 个 `verify_*.py` | 2d |
| `ci-trigger` 集成 `verify_all.py` | 0.5d |
| 写 3 个核心 P0 skill 提案（strategy / backtest / risk） | 1d |

### 阶段 3（P1 · 1 周）— 反馈循环 + 新 skill 补全

| 任务 | 工时 |
|---|---|
| 写 weekly_kpi_review.py（自动生成周报） | 0.5d |
| 写 quarterly_skill_audit.py（季度评审数据） | 0.5d |
| 补全 3 个新 skill（portfolio / report / alert） | 2d |
| 接入 trigger-test 到 5 个核心 skill | 1d |

### 阶段 4（P2 · 持续）— 自动化深化

| 任务 | 工时 |
|---|---|
| skill description 触发率优化（基于 history 数据） | 0.5d |
| rule 白名单/黑名单自动管理 | 0.5d |
| 接入 trace-recorder 到 10 skill | 1d |
| OpenAI 评估飞轮（Analyze→Measure→Improve）实施 | 2d |

---

## 十、验收标准（Definition of Done）

| 维度 | 验收 | 度量 |
|---|---|---|
| **可映射** | 每个 skill/rule 都在 CSV 中有行 | `query.py --validate` 0 error |
| **可验证** | 每个 rule 都有 verifier 脚本 | `verify_all.py` 全 PASS |
| **可量化** | skill-metrics 每周输出 6 维 KPI 报告 | `monthly_skill_kpi.md` 存在 |
| **可反馈** | 偏差超阈值自动 alert | 告警 Slack/邮件记录 |
| **可演进** | 09-rule-evolution 季度触发 | 季度评审会议纪要 |
| **DDD 一致** | domain 边界零污染 | `check_skill_domain_coverage.py` 100% |

---

## 十一、与现有文档的关系

| 已有文档 | 关系 |
|---|---|
| `trae-skills-analysis.md` | 上游：定义 4 维验证框架 + 7 个新 skill 提案 |
| `00-project-overview.md` | 上游：DDD 8 contexts 来源 |
| `RFC-0005 / 0006` | 上游：v3.7 任务依赖图 + 遗留代码清理 |
| **本文件** | **聚合：把 skill/rule/domain/KPI 串成一张网** |

---

## 十二、风险与权衡

| 风险 | 缓解 |
|---|---|
| KPI 体系本身需要调参（阈值定高定低） | 第 1-2 周用 baseline 数据，第 3 周定阈值 |
| 11 个 verifier 写完工作量大 | P0 阶段只写 5 个核心 + 6 个 P1 |
| 新 skill 提案落地后维护成本 | 季度评审：3 个月未触发的 skill 下线 |
| trace 存储膨胀 | 保留 30 天，超期压缩归档 |
| 自动化越深越"机器味" | 关键决策（domain 边界）保留人工 review |

---

## 附录 A：CSV 文件清单

| 文件 | 用途 |
|---|---|
| [`docs/mappings/skill-domain-map.csv`](./mappings/skill-domain-map.csv) | 10 skill → domain 映射 |
| [`docs/mappings/rule-domain-map.csv`](./mappings/rule-domain-map.csv) | 11 rule → domain 映射 |
| [`docs/mappings/skill-rule-linkage.csv`](./mappings/skill-rule-linkage.csv) | rule → 兜底 skill 关联 |
| `.trae/metrics/skill/{date}.jsonl` | skill 执行 trace（自动生成） |
| `.trae/metrics/rule/{date}.jsonl` | rule 违规记录（自动生成） |
| `.trae/metrics/reports/monthly_*` | 月度 KPI 报告（自动生成） |

## 附录 B：参考方法论

- **OpenAI** [Testing Agent Skills Systematically with Evals](https://developers.openai.com/blog/eval-skills)
- **OpenAI** Evaluation Flywheel（Analyze → Measure → Improve）
- **LangChain** [Evaluating Skills](https://www.langchain.com/blog/evaluating-skills)
- **MLflow** [Testing and Refining Skills](https://www.mlflow.org/blog/evaluating-skills-mlflow/)
- **DDD** Eric Evans《Domain-Driven Design》—— Bounded Context, Context Map
- **Trae 官方** [Skills 规范](https://docs.trae.cn/ide_skills) · [Rules 规范](https://docs.trae.cn/ide_rules)
