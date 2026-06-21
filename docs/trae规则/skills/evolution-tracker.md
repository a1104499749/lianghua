# self-evolution tracker 说明

> **位置**：`.trae/skills/eval-harness/evolution/`
> **入口脚本**：`python .trae/skills/eval-harness/scripts/evolution.py`
> **设计原则**：append-only、增量、回溯、安全边界

---

## 5 子系统总览

| 子系统 | 命令 | 数据文件 | 用途 |
|---|---|---|---|
| **Skill 版本管理** | `bump` / `show` / `rollback` / `diff` / `list` | `skill_versions.json` | skill 版本号管理 |
| **Rule 版本管理** | `bump-rule` / `list` | `rule_versions.json` | rule 版本号管理（patch +1） |
| **增量变更追踪** | `snapshot` / `delta` | `skill_snapshots.json` | SKILL.md 内容哈希对比 |
| **Refine 闭环日志** | `log-refine` / `tail-refine` | `refine_log.jsonl` | Trace-Judge-Refine 闭环 |
| **KPI 报告** | `kpi` | 聚合 4 个数据源 | self-evolution 健康度 |

---

## 数据文件位置

```
.trae/skills/eval-harness/evolution/
├── skill_versions.json       # skill 版本历史（append-only）
├── rule_versions.json        # rule 版本历史（append-only）
├── skill_snapshots.json      # SKILL.md 内容快照（增量追踪）
├── refine_log.jsonl          # Trace-Judge-Refine 闭环记录
└── protected-skills.txt      # 受保护 skill 名单（人工维护）
```

---

## 关键不变量（安全边界）

1. **append-only log**：所有版本变更 append 到 `*.json` 或 `*.jsonl`，**严禁** 删除历史
2. **rollback 不删 history**：`rollback` 只更新 current 指针，旧版本永远保留
3. **protected check**：在 `protected-skills.txt` 中的 skill 需人工 review 后才能 bump
4. **5 次 escalate**：`refine_log` 中 5 次连续 `fail` → `escalate` → 停止自动迭代
5. **arch-audit 必跑**：所有改动必须通过 `arch-audit` 静态扫描

---

## 完整数据流

```text
修改 SKILL.md
   ↓
evolution.py snapshot <skill>          # 保存 baseline 哈希
   ↓
修改代码（agent 自动）
   ↓
evolution.py delta <skill>             # 对比是否变化
   ↓
eval-harness 跑测试集                  # 4 类 judge
   ↓
通过 → evolution.py bump <skill>       # append 版本历史（受 protected 保护）
   ↓
失败 → evolution.py log-refine ...     # 记录失败，进入 refine 闭环
   ↓
refine 5 次失败 → log-refine escalate  # 人工 review
```

---

## KPI 阈值

| 指标 | 目标 | 检查命令 |
|---|---|---|
| Refine pass rate | ≥ 70% | `kpi` |
| Snapshot 覆盖率 | 持续更新 | `kpi` |
| Protected 占比 | ≤ 30% | `kpi` |
| History 累积 | append-only | `list` |

---

## 关联文档

- [design-review.md](design-review.md) — 6 个 skill 设计评估
- [protected-skills.md](protected-skills.md) — 受保护 skill 名单
- [eval-harness SKILL.md](../../../.trae/skills/eval-harness/SKILL.md) — 完整框架
- [query.py 报告第 7-9 节](../mappings/README.md) — 集成展示
