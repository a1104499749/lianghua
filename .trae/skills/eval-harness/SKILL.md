---
name: eval-harness
description: Skill/Rule 自进化核心 — 跑 4 类 judge（outcome / process / style / efficiency）评估 skill 表现，失败时把 trace + rationale 喂回 agent 实现 Trace-Judge-Refine 闭环，并维护 append-only 版本历史支持增量 / 回溯 / 安全边界。适用于：技能回归测试、规则升级验证、增量学习触发、CI 自动化评估、版本管理与回滚。触发关键词：eval|测试 skill|skill 退化|judge|trace|refine|自进化|自迭代|bump|rollback|snapshot|delta|kpi
---

# eval-harness · 自进化评估框架

> **目的**：实现 OpenAI《Testing Agent Skills Systematically with Evals》的 2 层评分器 + MLflow 的 Trace-Judge-Refine 闭环，让 skill 能"自己测自己、自己改自己"，并通过 append-only 版本日志保证可回溯。
>
> **版本**：v1.1 · 2026-06-21
> **基于规范**：[Trae · Skill 规范](https://docs.trae.cn/ide_skills) + [Trae · Rule 规范](https://docs.trae.cn/ide_rules) + [OpenAI 评估飞轮](https://help.apiyi.com/openai-evaluation-flywheel-resilient-prompts.html) + [MLflow Trace-Judge-Refine](https://www.mlflow.org/blog/evaluating-skills-mlflow/)

---

## 一、目录结构

```
.trae/skills/eval-harness/
├── SKILL.md                         # 本文件（Trae 规范）
├── scripts/
│   ├── run.py                       # 跑测试集（CLI 入口）
│   ├── judge_outcome.py             # Layer 1: 确定性检查（飞行记录仪）
│   ├── judge_process.py             # Layer 2a: 工具调用顺序
│   ├── judge_style.py               # Layer 2b: Model-Assisted Rubric
│   ├── judge_efficiency.py          # Layer 2c: 效率预算
│   ├── refine.py                    # 失败 trace + rationale → 喂回 agent
│   └── evolution.py                 # self-evolution tracker（v1.1 新增 5 子系统）
├── fixtures/
│   ├── _template.csv                # 4 类样本模版
│   ├── arch-audit.csv               # 5 条 fixture
│   ├── conversation-diary.csv       # 4 条 fixture
│   └── query.csv                    # 5 条 fixture
├── traces/                          # 运行时 trace 存储（append-only）
├── reports/                         # 报告输出（JSON + Markdown）
└── evolution/                       # 版本历史（v1.1：5 子系统全栈）
    ├── skill_versions.json          # skill 版本日志（append-only）
    ├── rule_versions.json           # rule 版本日志（append-only）
    ├── skill_snapshots.json         # SKILL.md 内容快照（增量变更追踪）
    ├── refine_log.jsonl             # Trace-Judge-Refine 闭环存档
    └── protected-skills.txt         # 安全边界（受保护 skill 名单）
```

### evolution.py · self-evolution tracker 5 子系统

| 子系统 | 命令 | 用途 | 增量机制 |
|---|---|---|---|
| **Skill 版本管理** | `bump` / `show` / `rollback` / `diff` / `list` | skill 版本号管理 | `skill_versions.json` append-only |
| **Rule 版本管理** | `bump-rule` / `list` | rule 版本号管理（patch +1） | `rule_versions.json` append-only |
| **增量变更追踪** | `snapshot` / `delta` | SKILL.md 内容哈希对比 | `skill_snapshots.json` |
| **Refine 闭环日志** | `log-refine` / `tail-refine` | 闭环尝试记录 | `refine_log.jsonl` append-only |
| **KPI 报告** | `kpi` | self-evolution 健康度 | 聚合 4 个数据源 |

---

## 二、4 类 Judge（OpenAI 4 维目标 → Layer 1+2 评分器）

| Judge | 维度 | 实现层级 | 触发 | 退出码 |
|---|---|---|---|---|
| **outcome_judge** | 结果（"做了吗？"） | Layer 1 · 纯 Python | 跑 skill 脚本，对比 exit code / stdout 关键字段 | 0=PASS, 1=FAIL |
| **process_judge** | 过程（"用对工具了吗？"） | Layer 2a · Python AST 解析 | 解析 trace.jsonl，断言工具调用序列 | 0=PASS, 1=FAIL |
| **style_judge** | 风格（"输出符合规范吗？"） | Layer 2b · Model-Assisted | LLM-as-Judge，按 Rubric 打分 | 0=PASS, 1=FAIL, 2=WARN |
| **efficiency_judge** | 效率（"绕弯路了吗？"） | Layer 1 · 纯统计 | token / 工具调用数 / 时长 vs 阈值 | 0=PASS, 1=WARN, 2=FAIL |

**总退出码**：4 个 judge 中任何一个 FAIL → 整体 FAIL（exit 1）。

---

## 三、4 类回归样本（OpenAI 1.1.3 · fixtures CSV 格式）

```csv
id,sample_type,user_query,expected_skill,expected_trigger,expected_outcome,expected_process,max_tokens
1,explicit,"用 arch-audit 扫一下",arch-audit,true,exit=0,grep.scan,5000
2,implicit,"检查 11 条约束",arch-audit,true,exit=0,grep.scan,5000
3,context,"重构完跑个合规检查",arch-audit,true,exit=0,grep.scan,6000
4,negative,"跑 pytest",arch-audit,false,exit=0,(无 arch-audit 调用),3000
5,explicit,"新增目录后检查 .gitignore",gitignore-check,true,exit=0,check_ignore,4000
```

| 样本类型 | should_trigger | 占比 | 目的 |
|---|---|---|---|
| **explicit**（显式调用） | ✅ | 25% | 直接点名，确认可触发 |
| **implicit**（隐式调用） | ✅ | 25% | 验证 name/description 强 |
| **context**（上下文调用） | ✅ | 25% | 真实噪声场景下仍能触发 |
| **negative**（负例控制） | ❌ | 25% | 防相邻场景误触发（OpenAI 强调不可省） |

---

## 四、Trace-Judge-Refine 闭环

```text
[用户发起任务]
   ↓
[AI 调用 skill] → trace.jsonl 记录（工具调用 + 输出）
   ↓
[judge 评估] → 4 维（outcome / process / style / efficiency）
   ↓
[任意 judge 失败]
   ↓
[refine.py] 把 trace + rationale 喂回 agent
   ↓
[agent 改 SKILL.md] → log-refine --status fail → 重新跑测试集
   ↓
[全 PASS] → log-refine --status pass → bump 版本号 + 写入 evolution/skill_versions.json
   ↓
[5 次仍 FAIL] → log-refine --status escalate → 停止自动迭代
```

### self-evolution 完整数据流

```text
修改 SKILL.md
   ↓
evolution.py snapshot <skill>     # 保存 baseline 哈希
   ↓
修改代码（agent 自动）
   ↓
evolution.py delta <skill>         # 对比是否变化
   ↓
eval-harness 跑测试集              # 4 类 judge
   ↓
通过 → evolution.py bump <skill>   # append 版本历史（受 protected 保护）
   ↓
失败 → evolution.py log-refine ... # 记录失败，进入 refine 闭环
   ↓
refine 5 次失败 → log-refine escalate → 人工 review
```

**关键不变量**（安全边界）：
1. 旧版本不删除（`evolution/skill_versions.json` 是 append-only log）
2. 关键 skill 在 `evolution/protected-skills.txt` 中需人工 review
3. 5 次 refine 仍 FAIL → escalate human，停止自动迭代
4. 所有改动必须通过 `arch-audit` 静态扫描
5. 修改 SKILL.md 前必须先 `snapshot` 留 baseline

---

## 五、使用方法

```bash
# 跑单个 skill 的测试集
python .trae/skills/eval-harness/scripts/run.py arch-audit

# 跑所有 skill（CI 用）
python .trae/skills/eval-harness/scripts/run.py --all

# 只跑 outcome judge（快速路径）
python .trae/skills/eval-harness/scripts/run.py arch-audit --quick

# 失败后自动喂回 agent
python .trae/skills/eval-harness/scripts/refine.py arch-audit

# === self-evolution tracker（v1.1 新增）===

# Skill 版本管理
python .trae/skills/eval-harness/scripts/evolution.py show <skill>
python .trae/skills/eval-harness/scripts/evolution.py bump <skill> --reason "x"
python .trae/skills/eval-harness/scripts/evolution.py rollback <skill> --to 1.0
python .trae/skills/eval-harness/scripts/evolution.py list

# Rule 版本管理
python .trae/skills/eval-harness/scripts/evolution.py bump-rule <rule_id> --reason "x"

# 增量变更追踪
python .trae/skills/eval-harness/scripts/evolution.py snapshot <skill>  # 留 baseline
python .trae/skills/eval-harness/scripts/evolution.py delta <skill>     # 对比变化

# Refine 闭环日志
python .trae/skills/eval-harness/scripts/evolution.py log-refine <skill> \
    --attempt N --status pass|fail|escalate --rationale "..."
python .trae/skills/eval-harness/scripts/evolution.py tail-refine --limit 20

# KPI 报告
python .trae/skills/eval-harness/scripts/evolution.py kpi
```

---

## 六、与项目其他部分的关系

- **CI 集成**：[ci-trigger skill](../ci-trigger/SKILL.md) 应在 CI 中调用 `run.py --all`
- **覆盖率**：[skill-metrics skill](../skill-metrics/SKILL.md) 采集 judge 失败率
- **报告**：[docs/mappings/query.py --report](../../../../docs/mappings/query.py) 集成 eval 章节
- **规则演进**：[09-rule-evolution.md](../../../rules/09-rule-evolution.md) 触发器

---

## 七、KPI 阈值（fail-fast）

| 指标 | PASS | WARN | FAIL |
|---|---|---|---|
| outcome pass rate | ≥ 95% | 85-95% | < 85% |
| process pass rate | ≥ 90% | 80-90% | < 80% |
| style pass rate | ≥ 80% | 60-80% | < 60% |
| efficiency (token) | ≤ 阈值 1.0x | 1.0-1.5x | > 1.5x |
| efficiency (steps) | ≤ 5 | 6-8 | > 8 |
| false trigger rate | ≤ 5% | 5-10% | > 10% |
| missed trigger rate | ≤ 10% | 10-20% | > 20% |

---

## 八、参考方法论

- **OpenAI**：4 维目标 / 2 层评分器 / 4 类回归样本 / 3 类根因诊断
- **LangChain**：5 步评估流水线（with-skill vs without-skill 净效应）
- **MLflow**：Trace-Judge-Refine 闭环
- **Trae 官方**：skill 按需加载（description 决定触发）+ rule 全量加载
