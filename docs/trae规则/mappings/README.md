<!-- 此文件由 python docs/mappings/query.py --report 自动生成，请勿手改 -->
# Skill / Rule ↔ Domain 映射报告

> 生成时间：2026-06-22 00:12:38 +0800
> 数据源：`docs/mappings/{skill-domain-map, rule-domain-map, skill-rule-linkage}.csv`
> 重新生成：`python docs/mappings/query.py --report`

## 1. 摘要 KPI

| 指标 | 数值 | 目标 | 状态 |
|---|---|---|---|
| Skill 总数 | 10 | — | — |
| Rule 总数 | 11 | — | — |
| Linkage 总数 | 11 | — | — |
| **[D1] Skill 专属覆盖率** | **2/8 = 25.0%** | ≥ 75% | ❌ |
| **[D2] Rule 触达率** | **8/8 = 100.0%** | 100% | ✅ |
| 3 CSV 自洽 | ✅ | 必须 | — |
| eval-harness | 9 skill 评估 | 持续 | ⚠️ |
| self-evolution | ⚠️ 2 skill 注册 | 持续 | ⚠️ |

## 2. Skill 列表（按 Primary Domain 分组）

| Skill | Primary Domain | Secondary | DDD Layer | 域数 | Fixtures | Trigger Keywords |
| --- | --- | --- | --- | --- | --- | --- |
| arch-audit | ALL | domain+infra+application+presentation | meta | 5 | 0 | `11条约束|架构|合规|refactor前|merge前|改backend前` |
| ci-trigger | ALL | — | meta | 1 | 0 | `跑CI|本地复跑|vitest|tsc|vite build|pytest|vulture|提交前` |
| code-review | ALL | — | process | 1 | 0 | `代码审查|review|合并前|自查|pr|重要变更` |
| gitignore-check | ALL | — | meta | 1 | 0 | `.gitignore|新增目录|敏感文件泄漏|build产物|环境文件` |
| log-analyzer | ALL | — | meta-ops | 1 | 0 | `日志分析|错误|Traceback|RuntimeError|崩溃|warning异常` |
| consistency-check | API | domain+presentation | application | 3 | 0 | `前后端一致性|错误码|契约|api改了|新加endpoint` |
| openapi-sync | API | frontend+domain | presentation | 3 | 0 | `后端改API|前后端契约|同步|orval` |
| factor-validation | factor | — | domain | 1 | 0 | `因子校准|TA-Lib|fallback|因子健康|加新因子` |
| futuapi-copylint | market_data | — | infra | 1 | 0 | `futu|SDK|升级|拷贝可行性|复用opend` |
| conversation-diary | meta | — | process | 1 | 0 | `完成开发任务|写日记|记录|bug修复后|重构后` |


## 3. Rule 列表（按 Primary Domain 分组）

| Rule | Primary Domain | Secondary | DDD Layer | Enforce Skill | Globs | Verifies | Severity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 00-project-overview | ALL | ALL | meta | arch-audit | `*` | `see-arch-audit` | block |
| 07-security | ALL | ALL | cross-cut | arch-audit | `*` | `grep-sqlite3-domain|grep-ha...` | block |
| 03-api-contract | API | backend+frontend | application | consistency-check | `backend/presentation/**/*.py;frontend...` | `consistency-check` | block |
| 01-backend | backend | domain+infra+application+presentation | infra | arch-audit | `backend/**/*.py` | `grep-futu|grep-flask|grep-s...` | block |
| 06-logging | backend | infra | infra | log-analyzer | `backend/**/*.py` | `grep-fstring|grep-print|log...` | warn |
| 08-performance | backend+frontend | infra+domain | cross-cut | ci-trigger | `backend/**/*.py;frontend/src/**/*.{ts...` | `grep-talib-direct|grep-df-i...` | warn |
| 02-frontend | frontend | presentation | presentation | arch-audit | `frontend/src/**/*.{ts,tsx}` | `grep-mui|grep-v2panels|grep...` | block |
| 04-git-workflow | meta | — | process | ci-trigger | `*` | `commit-msg-regex` | block |
| 09-rule-evolution | meta | — | meta | arch-audit | `*` | `rule-evolution-trigger` | info |
| 10-diary | meta | — | process | conversation-diary | `*` | `diary-template-5-elements` | info |
| 05-testing | tests | — | test | ci-trigger | `backend/tests/**/*.py;frontend/src/**...` | `pytest-cov>70` | warn |


## 4. Rule → Skill 兜底关联

| Rule | Enforce Skill | Auto Fix | Escalate | Verifier Script |
| --- | --- | --- | --- | --- |
| 00-project-overview | arch-audit | ❌ | 🚨 | `verify_00_project_overview.py` |
| 01-backend | arch-audit | ❌ | 🚨 | `verify_01_backend.py` |
| 02-frontend | arch-audit | ❌ | 🚨 | `verify_02_frontend.py` |
| 03-api-contract | consistency-check | ✅ | — | `verify_03_api_contract.py` |
| 04-git-workflow | ci-trigger | ✅ | — | `verify_04_git_workflow.py` |
| 05-testing | ci-trigger | ❌ | — | `verify_05_testing.py` |
| 06-logging | log-analyzer | ✅ | — | `verify_06_logging.py` |
| 07-security | arch-audit | ❌ | 🚨 | `verify_07_security.py` |
| 08-performance | ci-trigger | ❌ | — | `verify_08_performance.py` |
| 09-rule-evolution | arch-audit | ❌ | 🚨 | `verify_09_rule_evolution.py` |
| 10-diary | conversation-diary | ✅ | — | `verify_10_diary.py` |


## 5. Domain 覆盖度矩阵

> 范围：8 个 backend bounded context（market_data / factor / strategy / backtest / portfolio / alert / report / risk）

| Domain | Skill 专属(总) | Rule 数 | D1 专属 | D2 触达 | 状态 |
| --- | --- | --- | --- | --- | --- |
| alert | 0(5) | 4 | ❌ | ✅ | ⚠️ |
| backtest | 0(5) | 5 | ❌ | ✅ | ⚠️ |
| factor | 1(6) | 5 | ✅ | ✅ | ✅ |
| market_data | 1(6) | 4 | ✅ | ✅ | ✅ |
| portfolio | 0(5) | 5 | ❌ | ✅ | ⚠️ |
| report | 0(5) | 5 | ❌ | ✅ | ⚠️ |
| risk | 0(5) | 5 | ❌ | ✅ | ⚠️ |
| strategy | 0(5) | 5 | ❌ | ✅ | ⚠️ |


**关键洞察**：
- **D1 Skill 专属覆盖率**：仅 1 个 primary domain 精准匹配的 skill 占比（`factor-validation` → `factor`、`futuapi-copylint` → `market_data`）
- **D2 Rule 触达率**：8 个 backend domain 是否被至少 1 个 rule 覆盖
- **跨域 skill**（primary_domain=ALL）：提供横向能力（arch-audit、ci-trigger、code-review 等），不计入 D1

## 6. eval-harness 评估结果

> 范围：所有有 fixtures 的 skill × 4 类 judge（outcome / process / style / efficiency）
> 重新评估：`python .trae/skills/eval-harness/scripts/run.py --all`

| Skill | Samples | Outcome | Process | Style | Efficiency | Overall |
| --- | --- | --- | --- | --- | --- | --- |
| arch-audit | 5 | 0% | 20% | 100% | 100% | ❌ |
| ci-trigger | 5 | 100% | 100% | 0% | 100% | ❌ |
| code-review | 5 | 100% | 100% | 0% | 100% | ❌ |
| consistency-check | 5 | 100% | 100% | 0% | 100% | ❌ |
| conversation-diary | 4 | 0% | 25% | 100% | 100% | ❌ |
| factor-validation | 5 | 100% | 100% | 0% | 100% | ❌ |
| openapi-sync | 5 | 100% | 100% | 100% | 100% | ✅ |
| query | 5 | 100% | 20% | 100% | 100% | ❌ |
| skill-metrics | 5 | 100% | 100% | 0% | 100% | ❌ |


**eval-harness 是什么？** —— Trace-Judge-Refine 闭环（MLflow 模式），让 skill 能"自己测自己、自己改自己"。详见 [.trae/skills/eval-harness/SKILL.md](../../.trae/skills/eval-harness/SKILL.md)。

**4 类 judge 解读**：
- **Outcome**（结果）：跑 skill 脚本，对比 exit code（Layer 1 确定性）
- **Process**（过程）：解析 trace.jsonl，断言工具调用序列（Layer 2a）
- **Style**（风格）：基于 SKILL.md 内容启发式评分 5 维（Layer 2b）
- **Efficiency**（效率）：对比 token / 步数 / 时长 vs 阈值（Layer 1 统计）

## 7. self-evolution 追踪（增量 / 回溯 / 安全边界）

> 数据源：`.trae/skills/eval-harness/evolution/`
> 重新追踪：`python .trae/skills/eval-harness/scripts/evolution.py kpi`

| Type · Name | Current | History | Protected | Snapshot (hash) |
| --- | --- | --- | --- | --- |
| skill · eval-harness | 1.0 | 2 | 🔒 | `1eae797d` (9441B) |
| skill · query | 1.2 | 2 | — | ❌ |
| rule · 00-project-overview | 1.0.1 | 1 | — | — |


**设计原则**：
- **增量**（append-only）：所有版本变更都 append 到 `skill_versions.json` / `rule_versions.json`，旧版本永远保留
- **回溯**（rollback）：只更新 current 指针，不删除 history
- **不中断**：运行时 eval-harness 跑一次，失败才触发 bump
- **安全边界**：`protected-skills.txt` 中的 skill（🔒 标记）需人工 review 后才能 bump
- **KPI 阈值**：Refine pass rate ≥ 70%、Snapshot 覆盖率 100%、protected 占比 ≤ 30%

## 8. Refine 闭环日志（Trace-Judge-Refine）

> 范围：`evolution/refine_log.jsonl` 最近 10 条记录
> 写入命令：`python evolution.py log-refine <skill> --attempt N --status pass|fail --rationale "..."`

| Time (CST) | Skill | Attempt | Status | Rationale |
| --- | --- | --- | --- | --- |
| 2026-06-21 23:45:41 | query | #2 | ✅ | 已修复 negative 触发 |
| 2026-06-21 23:45:41 | query | #1 | ❌ | negative sample 误触发 |


**闭环流程**：

```text
[用户发起任务] → trace.jsonl 记录
   ↓
[judge 评估] 4 维（outcome / process / style / efficiency）
   ↓
[任意 judge 失败] → refine.py 把 trace + rationale 喂回 agent
   ↓
[agent 改 SKILL.md] → log-refine --status fail → 重新跑测试集
   ↓
[全 PASS] → log-refine --status pass → bump 版本号（受 protected 保护）
   ↓
[5 次仍 FAIL] → log-refine --status escalate → 转人工
```

**关键不变量**：
1. 旧版本不删除（`skill_versions.json` 是 append-only log）
2. 受保护 skill 在 `protected-skills.txt` 中需人工 review
3. 5 次 refine 仍 FAIL → escalate human，停止自动迭代
4. 所有改动必须通过 `arch-audit` 静态扫描

## 9. self-evolution KPI 摘要

| KPI 指标 | 数值 | 目标 | 状态 |
| --- | --- | --- | --- |
| 已注册 skill | 2 | — | — |
| 受保护 skill | 1 | ≤ 30% | ✅ |
| 已注册 rule | 1 | — | — |
| Snapshot 覆盖 | 11 skill 有 baseline | 持续 | — |
| History 累积 | 5 | append-only | — |
| Refine 总尝试 | 2 | — | — |
| Refine pass rate | 50% | ≥ 70% | ⚠️ |
| Refine escalate | 0 | — | — |


## 10. 使用方法

```bash
# 反向查询：哪些 rule/skill 覆盖 factor 领域？
python docs/mappings/query.py domain factor

# 查询 skill 详情
python docs/mappings/query.py skill log-analyzer --domains

# 查询 rule 详情 + 兜底 skill
python docs/mappings/query.py rule 03-api-contract --enforced-by

# 验证 3 个 CSV 自洽
python docs/mappings/query.py --validate

# 跑 eval-harness（自进化）
python .trae/skills/eval-harness/scripts/run.py --all

# self-evolution 操作
python .trae/skills/eval-harness/scripts/evolution.py list                # 列出所有
python .trae/skills/eval-harness/scripts/evolution.py bump <skill> --reason "x"  # bump 版本
python .trae/skills/eval-harness/scripts/evolution.py rollback <skill> --to 1.0  # 回滚
python .trae/skills/eval-harness/scripts/evolution.py snapshot <skill>           # 保存 baseline
python .trae/skills/eval-harness/scripts/evolution.py delta <skill>              # 对比变化
python .trae/skills/eval-harness/scripts/evolution.py log-refine <skill> --attempt N --status pass|fail --rationale "x"
python .trae/skills/eval-harness/scripts/evolution.py kpi                # KPI 报告

# 重新生成此报告
python docs/mappings/query.py --report
```

## 11. 维护说明

- 任何 CSV 修改后**必须**重新运行 `--report`，保持报告与源数据一致
- 报告头部有"自动生成"标记，CI 可加 `arch-audit` 校验防止手改
- 新增 skill/rule 时，先更新 3 个 CSV，再运行 `--validate` 通过，最后跑 `--report`
- 修改 SKILL.md 时：先 `evolution.py snapshot` → 跑 `eval-harness` → 通过后 `bump` 版本 → `delta` 验证
- 受保护 skill（🔒）的 bump 必须先从 `protected-skills.txt` 移除
- 每次自进化操作必须 `log-refine` 写入闭环日志
