# lianghua `.trae` 体系改进分析（v1.0 · 2026-06-21）

> **目的**：基于 OpenAI 官方方法论（[Testing Agent Skills Systematically with Evals](https://developers.openai.com/blog/eval-skills)）、LangChain / MLflow 的 Skill 评估实践、Trae 官方 Skill/Rule 规范，与我们 10 个现有 skill 做交叉对比，找出空白点，给出可执行的改进路线图。
>
> **核心观点**：skill 是写给 AI 看的"软代码"，软代码同样需要 **Outcome / Process / Style / Efficiency** 四维验证，否则会"看起来工作但悄悄退化"。

---

## 一、参考方法论（3 份外部材料）

### 1.1 OpenAI 官方《Testing Agent Skills Systematically with Evals》（2025-2026）

> 原文：<https://developers.openai.com/blog/eval-skills>（WebFetch 403 / WebSearch 可达）
> 中文转述：<https://juejin.cn/post/7630715068166897673>（"openAI，如何系统评估 Agent Skill，证明它没被改坏？"）

#### 1.1.1 4 类成功指标（与 1.1 微信文同源，更精炼）

| 维度 | 核心问题 | 必答 |
|---|---|---|
| **结果目标** | 任务完成了吗？ | App 能跑吗？ |
| **过程目标** | 步骤走对了吗？ | Skill 被触发了？`npm install` 执行了？ |
| **风格目标** | 输出符合约定吗？ | 文件结构、代码风格 |
| **效率目标** | 有无浪费？ | 无效循环、token 超支 |

**关键原则**：**结果正确不等于过程正确**。Skill 可能通过非预期路径完成任务，导致后续版本悄悄失效。过程目标不可省。

#### 1.1.2 3 类失控场景（隐藏假设被打破）

| 失控类型 | 表现 | 修复方向 |
|---|---|---|
| **触发边界失控** | 该触发时没触发 / 相邻需求误触发 / 边界越改越模糊 | 优化 description，加触发测试集 |
| **环境假设失控** | 默认空目录 / 默认有 npm / 默认包管理器偏好一致；本地过换环境挂 | 显式声明环境前提，CI 用沙箱 |
| **执行顺序失控** | 跳过 `npm install` / 项目未建好先配 tailwind | 显式定义步骤顺序，process judge 验证 |

#### 1.1.3 4 种回归样本（10-20 条 CSV 即可）

| 样本类型 | should_trigger | 目的 | 示例 |
|---|---|---|---|
| **显式调用** | ✅ | 确认 Skill 可被直接点名触发 | `"用 $setup-demo-app 创建项目"` |
| **隐式调用** | ✅ | 验证 name/description 足够强 | `"搭建一个 React + Tailwind demo"` |
| **上下文调用** | ✅ | 真实噪声场景下仍能触发 | `"为 Responses API 创建 demo app"` |
| **负例控制** | ❌ | 防止相邻场景误触发 | `"给现有 React 项目加 Tailwind"` |

**负例控制不可省**——相邻请求（如"给现有项目加样式"）可能意外触发"创建新项目"的 Skill。**划定边界、验证 Skill 知道何时不该执行，和验证它能触发同样重要**。

#### 1.1.4 2 层评分器架构

```text
Layer 1: Deterministic Grader（飞行记录仪）
  - 纯代码规则，无需大模型
  - 解析 JSONL 事件流
  - 断言：npm install 执行了？package.json 存在？命令顺序对？
  - 特性：确定性 + 可调试（失败时能看到在哪步走偏）

Layer 2: Model-Assisted Rubric Grader（语义裁判）
  - 只读检查（不修改文件，仅读取仓库）
  - LLM 做裁判，按评分细则输出结构化打分
  - 锁死输出格式：overall_pass / score / checks[]
  - 确保可跨版本比较、可接入 CI
```

**顺序不可反**：先写确定性检查，规则覆盖不了的质量判断再交给模型。

#### 1.1.5 Eval 失败时的 3 类根因诊断

| 根因 | 症状 | 排查方式 |
|---|---|---|
| **Prompt 模糊** | Skill 触发了，但步骤走偏 | 对比 Trace 与预期步骤，看第一个分叉点 |
| **工具描述（Schema）误导** | 调用了错误工具或参数传错 | 检查 `command_execution` 事件的实际参数 |
| **上下文溢出** | 后半段行为突然退化 | 看 Trace 中 token 消耗曲线，定位溢出位置 |

**三类根因对应三类修复方向，不用靠猜。**

#### 1.1.6 成熟后的 6 类扩展检查

| 检查类别 | 解决问题 | 优先级 |
|---|---|---|
| **稳定性** | 同一用例 5 次跑，结果是否一致 | 高 |
| **成本** | token 用量 / 工具调用次数 | 中 |
| **副作用** | 是否留下垃圾文件 / 多余 git 变更 | 高 |
| **可恢复性** | 中途失败后能否继续 / 回滚 | 中 |
| **回归保护** | 旧用例是否仍通过 | 必加 |
| **对比基线** | 改 SKILL.md 后净效应方向 | 必加 |

#### 1.1.7 评估飞轮（Evaluation Flywheel）— OpenAI Cookbook 2025-10

> 来源：<https://help.apiyi.com/openai-evaluation-flywheel-resilient-prompts.html>

```text
            ┌──────────────┐
            │  Analyze     │  "为什么会失败？"
            │  读失败样本  │  → 失败分类清单 + 占比
            └──────┬───────┘
                   ↓
            ┌──────────────┐
            │  Measure     │  "失败有多严重？"
            │  跑 grader   │  → 量化指标 + baseline
            └──────┬───────┘
                   ↓
            ┌──────────────┐
            │  Improve     │  "如何修？"
            │  改 SKILL.md │  → 新版本 + 指标对比
            └──────┬───────┘
                   ↓
                  ↻ 转
```

**关键洞察**：**没有定性分析的自动度量都是空中楼阁**——你根本不知道自己在度量什么。**先做扎实 Analyze，再启动 Measure**。

### 1.2 LangChain《Evaluating Skills》（2026-03-05）

> <https://www.langchain.com/blog/evaluating-skills>

**核心论点**：Skill 是动态加载的"软提示词"，与代码同质——**必须测，不测就退化**。

**5 步评估流水线**：
1. 干净环境（Docker 沙箱避免 agent 读到无关文件）
2. 定义任务（明确输入/输出边界）
3. 定义 skill（要测的对象）
4. 双盲跑（with-skill vs without-skill）
5. 对比性能 & 迭代

**关键洞察**：测试的是"agent 能否正确用 skill"——**skill 本身是干预项，要测净效应**。

### 1.3 MLflow《Testing and Refining Claude Code Skills》（2026-03-23）

> <https://www.mlflow.org/blog/evaluating-skills-mlflow/>

**核心论点**：无法 `assertEqual`——必须 **trace + judge + refine** 三步循环。

**Trace-Judge-Refine 闭环**：

```python
while judges_fail:
    run test → 收集失败 judge 的 rationale
    claude -p "Judge '{name}' failed: '{rationale}'. Fix SKILL.md"
```

**关键洞察**：**judge 失败时不手动改 skill——把失败 trace + rationale 喂回 agent 自动迭代**。这正是"skill 自我进化"的核心机制。

### 1.4 Trae 官方规范（2026-06-11 更新版）

> <https://docs.trae.cn/ide_skills> · <https://docs.trae.cn/ide_rules>

**核心要点**：
- Skill **按需加载**（description 字段决定触发）— → **触发失败** 是 P0 失效
- Rule **全量加载**（alwaysApply）— → 规则不能太多
- SKILL.md **YAML frontmatter**（name/description/allowed-tools）
- 嵌套深度 ≤ 3 层
- 子目录 `.trae/rules/` 可被项目局部继承

---

## 二、现状盘点：10 个现有 skill 的 4 维定位

| Skill | 类别 | Outcome 验证 | Process 验证 | Style 验证 | Efficiency 验证 | 触发验证 |
|---|---|---|---|---|---|---|
| **arch-audit** | 静态结构 | ✅ grep 模式 | ❌ | ❌ | ❌ | ⚠️ description 模糊 |
| **ci-trigger** | 流程编排 | ✅ 退出码 | ⚠️ 半（命令链） | ❌ | ⚠️ 半（耗时） | ✅ |
| **code-review** | 流程清单 | ❌ 人工执行 | ⚠️ 6 类清单 | ⚌ | ❌ | ❌ 触发靠用户说 |
| **consistency-check** | 静态结构 | ✅ 文件 diff | ❌ | ❌ | ❌ | ⚠️ |
| **conversation-diary** | 流程工具 | ✅ 文件存在 | ✅ 编码验证 | ❌ | ❌ | ✅ |
| **factor-validation** | 领域健康 | ✅ pytest | ❌ | ❌ | ❌ | ✅ |
| **futuapi-copylint** | 静态结构 | ✅ 5 维报告 | ❌ | ❌ | ❌ | ✅ |
| **gitignore-check** | 静态结构 | ✅ git check-ignore | ❌ | ❌ | ❌ | ✅ |
| **openapi-sync** | 静态结构 | ✅ 4 类 drift | ❌ | ❌ | ❌ | ✅ |
| **log-analyzer** *(v1.0)* | 流程工具 | ✅ 编码/级别/Traceback | ❌ | ❌ | ❌ | ✅ |

### 关键观察

1. **强 Outcome / 弱 Process**：9/10 skill 只验证"结果对不对"，几乎不验证"路径对不对"
2. **几乎零 Style**：1/10（conversation-diary 编码验证算半个）
3. **几乎零 Efficiency**：1/10（ci-trigger 耗时算半个）
4. **触发验证是普遍空白**：仅 conversation-diary / log-analyzer 在 description 写得明确，其余依赖"用户口述"
5. **完全缺自进化**：没有 skill 能 trace 自己的失败 → 自动迭代（MLflow 模式）

---

## 三、4 维验证框架：现状与差距

### 3.1 Outcome（结果）— **当前最强**

✅ 已有：grep/grep-ignore/pytest/AST 解析/退出码/编码探测
❌ 空白：
- 缺**正负样本测试集**（OpenAI 强调的"显式/隐式/负样本三件套"）
- 缺**Eval fixtures**（10~20 条"该触发/不该触发"用例）
- 缺**净效应对比**（with-skill vs without-skill）

### 3.2 Process（过程）— **最大空白**

❌ 完全没有 trace-based 验证。当前 code-review 靠人工按清单走，**没有自动化机制**验证"AI 是否真的按 skill 指令走了"。

**借鉴点（MLflow）**：
- 在 .trae/skills/ 下新增 `eval-harness/` 套件
- 每个 skill 配 `eval.jsonl`（10~20 用例）
- 跑 `trace → judge → 报告` 流水线
- 失败时把 trace + rationale 喂回 agent 改 SKILL.md

### 3.3 Style（风格）— **次大空白**

❌ 几乎没有专门的"风格验证" skill。

**可加项**：
- 代码风格：black/isort 已在用，但**未封装为 skill**
- Commit message 风格：散落在 04-git-workflow.md，应封装为 skill
- 日志风格：与项目 `06-logging.md` 规则对应
- 文档风格：diary 模版已存在，但**没有自动化检查**

### 3.4 Efficiency（效率）— **完全空白**

❌ 没有 skill 测量 token 用量、CI 时长、agent 步骤数。

**可加项**：
- `efficiency-budget` skill：设上限（如单次 CI ≤ 5min）
- `token-meter`：监控 AI 调用 token，超阈值 WARN

---

## 四、新 Skill 提案（按优先级）

### P0 — 必加（无妥协）

#### 4.1 `eval-harness`（自进化核心，Trace-Judge-Refine 闭环）

**目的**：每个 skill 的"单元测试框架"，实现 OpenAI 1.1.4 的 2 层评分器 + MLflow 1.3 的 Trace-Judge-Refine 闭环。

```text
.trae/skills/eval-harness/
├── SKILL.md
├── scripts/
│   ├── run.py              # 跑测试集（CSV fixtures）
│   ├── judge_outcome.py    # Layer 1: 确定性检查（飞行记录仪）
│   ├── judge_process.py    # Layer 2a: 工具调用顺序检查
│   ├── judge_style.py      # Layer 2b: Model-Assisted Rubric
│   └── refine.py           # 失败时把 trace + rationale 喂回 agent
└── fixtures/
    ├── arch-audit.csv      # 显式/隐式/上下文/负例，4 种样本（OpenAI 1.1.3）
    ├── code-review.csv
    └── ...
```

**fixtures CSV 格式**（10-20 条 / skill，对应 OpenAI 1.1.3 的 4 种回归样本）：

```csv
id,sample_type,user_query,expected_skill,expected_trigger,expected_outcome,expected_process
1,explicit,"用 arch-audit 扫一下",arch-audit,true,exit=0,grep.scan
2,implicit,"检查 11 条约束",arch-audit,true,exit=0,grep.scan
3,context,"重构完跑个合规检查",arch-audit,true,exit=0,grep.scan
4,negative,"跑 pytest",arch-audit,false,exit=0,(无 arch-audit 调用)
```

**judge 类型**（对应 OpenAI 1.1.1 4 类目标 + 1.1.4 2 层评分器）：

| judge | 维度 | 用途 | 实现 |
|---|---|---|---|
| **outcome_judge** | 结果 | "该做的事做了吗？" | 跑 skill 脚本，对比 exit code / stdout 关键字段（Layer 1，纯 Python） |
| **process_judge** | 过程 | "用对工具了吗？顺序对吗？" | 解析 trace.jsonl，断言工具调用序列匹配 `expected_process` |
| **style_judge** | 风格 | "输出符合规范吗？" | LLM-as-Judge，按 Rubric 打分（overall_pass / score / checks[]） |
| **efficiency_judge** | 效率 | "绕弯路了吗？token 多吗？" | 统计 token / 工具调用数，超阈值 WARN |

**3 类根因诊断**（对应 OpenAI 1.1.5）：

| 根因 | 信号 | 输出建议 |
|---|---|---|
| **Prompt 模糊** | 触发了但步骤走偏 | "优化 SKILL.md 指令部分" |
| **Schema 误导** | 调错工具 / 参数错 | "检查 tool schema 定义" |
| **上下文溢出** | 后半段退化 | "拆分 skill / 精简上下文" |

#### 4.2 `style-check`（风格验证）

**目的**：把分散的格式规则封装为可执行 skill。

**检测项**：
- Python：black/isort 兼容
- TypeScript：prettier/eslint
- 日志：与 `06-logging.md` 对齐（模块名前缀 / 级别 / time_key）
- Commit message：与 `04-git-workflow.md` 对齐（Conventional Commits）

#### 4.3 `trigger-test`（触发验证 — 解决 OpenAI 1.1.2 触发边界失控）

**目的**：解决"该触发时没触发"+"不该触发时误触发"——这是 OpenAI 1.1.2 列出的 P0 失控场景。

**方法**：
- 收集 50+ 真实用户 query（从历史对话日记 `docs/diary/`）
- 标注 expected skill 触发
- 跑 agent → 统计触发率 / 误触发率 / 漏触发率
- **KPI**：触发率 ≥ 90% / 误触发率 ≤ 5% / 漏触发率 ≤ 10%

**fixtures 格式**（OpenAI 1.1.3 4 种样本）：

```csv
id,sample_type,query,expected_skill,expected_trigger
1,explicit,"用 arch-audit 扫一下",arch-audit,true
2,implicit,"检查 11 条约束",arch-audit,true
3,context,"重构完跑个合规检查",arch-audit,true
4,negative,"跑 pytest",arch-audit,false
5,explicit,"给我做代码审查",code-review,true
6,negative,"帮我写个排序算法",code-review,false
```

### P1 — 强烈推荐

#### 4.4 `efficiency-budget`

**目的**：CI / AI 调用加预算。

**监控项**：
- CI 全量 ≤ 5min（WARN 6min / FAIL 8min）
- AI 单次对话 token ≤ 32k
- Skill 平均步骤数 ≤ 5

#### 4.5 `trace-recorder`

**目的**：每次 AI 任务都留 trace（工具调用序列 + token），供 eval-harness 后续回放。

**存储**：
- `.trae/traces/YYYY-MM-DD/<task_id>.jsonl`
- 字段：timestamp / tool / args / result / token_count

### P2 — 锦上添花

#### 4.6 `commit-message-style`（把 04-git-workflow.md 规则脚本化）

#### 4.7 `doc-freshness`（检查文档与代码的同步性）

---

## 五、现有 10 个 Skill 的增强建议

| Skill | 现状缺口 | 增强项 | 优先级 |
|---|---|---|---|
| **arch-audit** | 触发靠用户口述 | description 加"重构前/merge 前"明示 | P0 |
| **ci-trigger** | 缺 trace | 加 `--record` 输出 trace.jsonl | P1 |
| **code-review** | 纯人工清单 | 拆 50% 到 eval-harness 做 outcome judge | P1 |
| **consistency-check** | 4 类检查无回归保护 | 加 fixtures（10-20 用例） | P0 |
| **conversation-diary** | 唯一缺 Style 验证 | 加"模版对齐"检查 | P2 |
| **factor-validation** | 缺 Process 验证 | 验证 TA-Lib 与 fallback 都被实际调用 | P1 |
| **futuapi-copylint** | 缺净效应 | 加"假设移除后端实现会怎样"对比 | P2 |
| **gitignore-check** | 强 outcome 已 OK | description 加"新增目录后"触发 | P1 |
| **openapi-sync** | 强 outcome 已 OK | description 加"backend 改 endpoint 后" | P1 |
| **log-analyzer** *(新)* | 1.0 起步 | 后续加 process judge（验证 prefetch 流程） | P2 |

---

## 六、Skill 自进化机制（meta-rule）

> 借鉴 MLflow 的 Trace-Judge-Refine 闭环，让 skill 能自我迭代。

### 6.1 工作流

```text
[用户发起任务]
   ↓
[AI 调用 skill] → trace 记录（工具调用 + 输出）
   ↓
[judge 评估] → 4 维（outcome/process/style/efficiency）
   ↓
[任意 judge 失败]
   ↓
[失败 trace + rationale 喂回 agent]
   ↓
[agent 改 SKILL.md] → 重新跑测试集
   ↓
[全 PASS] → 提交
```

### 6.2 实施成本

- 一次性：`eval-harness` 框架 ≈ 1 人天
- 每个 skill 配 fixtures：0.5 人天 / skill
- 10 个 skill 全覆盖：≈ 6 人天

**ROI**：避免"skill 失效导致 PR 反复改"——按每次失效 30min × 每月 5 次 = 2.5h/月 = 30 人天/年

---

## 七、实施路线图（无妥协 / 渐进）

### 阶段 1（P0 · 1 周）— 框架 + 关键 skill

| 任务 | 工时 |
|---|---|
| 新建 `eval-harness` skill | 1d |
| 新建 `style-check` skill | 0.5d |
| 新建 `trigger-test` skill | 0.5d |
| 增强 `arch-audit` / `consistency-check` description 触发 | 0.5d |
| 配 5 个核心 skill 的 fixtures | 1d |

### 阶段 2（P1 · 1 周）— 闭环 + 监控

| 任务 | 工时 |
|---|---|
| 新建 `trace-recorder` skill | 0.5d |
| 新建 `efficiency-budget` skill | 0.5d |
| 增强 `ci-trigger` / `factor-validation` 加 trace | 0.5d |
| 配余下 5 个 skill 的 fixtures | 1d |
| Trace-Judge-Refine 闭环打通 | 1.5d |

### 阶段 3（P2 · 持续）— 锦上添花

| 任务 | 工时 |
|---|---|
| `commit-message-style` / `doc-freshness` | 0.5d |
| 历史对话日记 → trigger-test 用例集 | 1d |
| 季度回顾：哪些 skill 触发率最低 → 优化 description | 0.5d/季 |

---

## 八、5 条可立即执行的具体动作

1. **本周内**：新建 `eval-harness` skill（包含 4 类 judge + fixtures 模板）
2. **本周内**：给 `arch-audit` / `consistency-check` 配 5 条 fixtures，作为 P0 验证样本
3. **本周内**：把 `trigger-test` 嵌入 `ci-trigger`（CI 跑测试集）
4. **本月内**：把 `style-check` 与 `factor-validation` 接通（`style-check` 检 `factor/services.py` 是否符合 `01-backend.md` 风格规则）
5. **本季度内**：打通 Trace-Judge-Refine 闭环，让 skill 能自迭代

---

## 九、与现有 7 个 rule 文件的关系

| Rule 文件 | 对应新 skill |
|---|---|
| `00-project-overview.md` | （全局，不动） |
| `01-backend.md` | `style-check` 部分覆盖 |
| `02-frontend.md` | `style-check` 部分覆盖 |
| `03-api-contract.md` | `consistency-check` 强化 |
| `04-git-workflow.md` | `commit-message-style`（P2） |
| `05-testing.md` | `eval-harness` 部分覆盖 |
| `06-logging.md` | `style-check` + `log-analyzer` 增强 |
| `07-security.md` | （架构层，不动） |
| `08-performance.md` | `efficiency-budget` 部分覆盖 |
| `09-rule-evolution.md` | `eval-harness` 部分覆盖 |
| `10-diary.md` | `conversation-diary` 强化 |

**原则**：rule 是"硬约束 + 全量加载"，skill 是"软动作 + 按需加载"——**rule 改不变，skill 必须能验证 rule 是否被遵守**。

---

## 十、风险与权衡

| 风险 | 缓解 |
|---|---|
| eval-harness 自身需要测试（鸡生蛋） | 先用最简单的 5 条 fixture 跑通，再迭代 |
| fixture 维护成本高 | 把历史 diary → 自动转 fixture（一次性脚本） |
| Trace 存储膨胀 | 设保留期 30 天，超期压缩归档 |
| Agent 迭代 SKILL.md 失控 | 加 `protected-skills.txt`，关键 skill 需人工 review |
| 过度自动化反而拖慢开发 | 设"快速路径"——只跑 outcome judge，跳过 process/style |

---

## 附录 A：参考链接

**主源（OpenAI 官方）**：
- [OpenAI · Testing Agent Skills Systematically with Evals](https://developers.openai.com/blog/eval-skills)（原文，WebFetch 403）
- [juejin 转载：如何系统评估 Agent Skill，证明它没被改坏？](https://juejin.cn/post/7630715068166897673)
- [OpenAI 评估飞轮（Evaluation Flywheel）解读](https://help.apiyi.com/openai-evaluation-flywheel-resilient-prompts.html)
- [OpenAI · Building resilient prompts using evaluation flywheel](https://cookbook.openai.com/)（Cookbook 原文）

**辅助源**：
- [微信/juejin · 你的 Skill 真的好用吗？](https://juejin.cn/post/7630685578086842387)
- [LangChain · Evaluating Skills](https://www.langchain.com/blog/evaluating-skills)
- [MLflow · Testing and Refining Claude Code Skills](https://www.mlflow.org/blog/evaluating-skills-mlflow/)
- [SKILLGEN · Verified Inference-Time Agent Skill Synthesis（arXiv 2605.10999）](https://arxiv.org/pdf/2605.10999)

**Trae 官方规范**：
- [Trae · Skill 规范](https://docs.trae.cn/ide_skills)
- [Trae · Rule 规范](https://docs.trae.cn/ide_rules)
- [Trae · 写好 Skill 的最佳实践](https://docs.trae.cn/ide/best-practice-for-how-to-write-a-good-skill)

## 附录 B：本项目相关 RFC

- [RFC-0005 任务依赖图 v3.7](../architecture/0005-task-dependency-graph.md)
- [RFC-0006 遗留代码清理](../architecture/0006-legacy-cleanup.md)

## 附录 C：v1.0 → v2.0 演进路径

- **v1.0（本文）**：评估 + 路线图，定义 4 维验证框架
- **v2.0（目标 2026-Q3）**：eval-harness 全量上线，所有 skill 有 fixtures
- **v3.0（目标 2026-Q4）**：Trace-Judge-Refine 闭环全自进化，关键 skill 0 人工 review
