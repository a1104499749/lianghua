# Trae 规则与技能 — 文档总入口

> **创建日期**：2026-06-22
> **目的**：把所有 trae 技能 / rule 相关的文档统一到 `docs/trae规则/`，方便维护和查询
> **路径规范**：源代码（`.trae/rules/`、`.trae/skills/`）保留不动，本目录只放**文档、映射、分析**

---

## 目录结构

```
docs/trae规则/
├── README.md                          # 本文件（总入口）
├── TRAE创意报名文案.md                 # 创意征集（保留）
├── trae_creative_showcase.html        # HTML 展示（保留）
├── trae_rules_coverage_assessment.md  # 规则覆盖度评估（保留）
├── trae完整性检查与调整建议_v1.0.md     # 完整性检查（保留）
├── trae规则与技能重构大纲_v1.0.md       # 重构大纲（保留）
├── trae规则技能_完成性报告_v1.0.md      # 完成性报告（保留）
│
├── skills/                            # skill 文档
│   ├── design-review.md               # 6 个 skill 设计评估 + 优化调整记录
│   ├── evolution-tracker.md           # self-evolution tracker 说明
│   └── protected-skills.md            # 受保护 skill 名单
│
├── analysis/                          # 分析报告
│   ├── trae-skills-analysis.md        # Trae 技能分析
│   ├── ddd-skills-rules-optimization.md   # DDD 优化方案
│   ├── rule_and_architecture_analysis.md  # 规则架构分析 v1.0
│   ├── rule_and_architecture_analysisV1.1.md
│   ├── rule_and_architecture_analysisV1.2.md
│   └── rule_and_architecture_analysisV1.3.md
│
└── mappings/                          # Skill/Rule ↔ Domain 映射数据
    ├── README.md                      # 映射报告（自动生成）
    ├── query.py                       # 反向查询 CLI + 报告生成器
    ├── skill-domain-map.csv           # skill → 8 backend contexts
    ├── rule-domain-map.csv            # rule → 8 backend contexts
    └── skill-rule-linkage.csv         # rule → 兜底 skill
```

---

## 快速导航

| 我想... | 看哪里 |
|---|---|
| 了解 6 个 skill 的设计 | [skills/design-review.md](skills/design-review.md) |
| 了解 self-evolution tracker | [skills/evolution-tracker.md](skills/evolution-tracker.md) |
| 了解 DDD 优化方案 | [analysis/ddd-skills-rules-optimization.md](analysis/ddd-skills-rules-optimization.md) |
| 跑反向查询（哪些 rule 覆盖 factor） | `python mappings/query.py domain factor` |
| 看 skill/rule 映射报告 | [mappings/README.md](mappings/README.md) |
| 评估 9/12 skill 通过率 | [mappings/README.md 第 6 节](mappings/README.md) |
| 了解重构大纲 | [trae规则与技能重构大纲_v1.0.md](trae规则与技能重构大纲_v1.0.md) |
| 了解完成性 | [trae规则技能_完成性报告_v1.0.md](trae规则技能_完成性报告_v1.0.md) |
| 创意报名 | [TRAE创意报名文案.md](TRAE创意报名文案.md) |

---

## 数据源 vs 文档边界

| 类别 | 位置 | 谁维护 | 说明 |
|---|---|---|---|
| **Rule 源代码** | `.trae/rules/*.md` | AI/人工直接编辑 | Trae IDE 自动加载 |
| **Skill 源代码** | `.trae/skills/*/SKILL.md` | AI/人工直接编辑 | Trae IDE 自动加载 |
| **Rule/Skill fixtures** | `.trae/skills/eval-harness/fixtures/*.csv` | eval-harness 维护 | 回归测试数据 |
| **Skill 评估报告** | `.trae/skills/eval-harness/reports/*.json` | eval-harness 自动生成 | 不要手改 |
| **Skill 版本历史** | `.trae/skills/eval-harness/evolution/*.json` | evolution.py 维护 | append-only |
| **Skill ↔ Domain 映射** | `docs/trae规则/mappings/*.csv` | 人工编辑 + query.py 验证 | 自洽检测 |
| **设计/分析文档** | `docs/trae规则/skills/` + `docs/trae规则/analysis/` | AI/人工写 | 决策记录 |

**重要**：
- ❌ **不要**把 `docs/trae规则/mappings/*.csv` 移到 `.trae/`（不会被 Trae IDE 识别）
- ❌ **不要**在 `docs/trae规则/` 下放源代码（必须放 `.trae/`）
- ✅ `mappings/query.py --validate` 是 CSV 自洽的唯一检查手段
- ✅ `mappings/query.py --report` 自动重生成 `mappings/README.md`

---

## 维护命令速查

```bash
# 1. CSV 自洽验证
python docs/trae规则/mappings/query.py --validate

# 2. 重生成映射报告
python docs/trae规则/mappings/query.py --report

# 3. 反向查询
python docs/trae规则/mappings/query.py domain factor
python docs/trae规则/mappings/query.py skill eval-harness --domains
python docs/trae规则/mappings/query.py rule 03-api-contract --enforced-by

# 4. 跑所有 skill eval-harness（12/12 应全 PASS）
python .trae/skills/eval-harness/scripts/run.py --all

# 5. self-evolution KPI
python .trae/skills/eval-harness/scripts/evolution.py kpi
```

---

## 路径迁移记录（2026-06-22）

| 旧路径 | 新路径 | 影响 |
|---|---|---|
| `docs/mappings/README.md` | `docs/trae规则/mappings/README.md` | 自动生成 |
| `docs/mappings/query.py` | `docs/trae规则/mappings/query.py` | `Path(__file__).parent.parent.parent` → `parent.parent.parent.parent`（多 1 层）|
| `docs/mappings/*.csv` | `docs/trae规则/mappings/*.csv` | 无影响（query.py 内部相对路径） |
| `docs/skills-design-review.md` | `docs/trae规则/skills/design-review.md` | 无影响 |
| `docs/trae-skills-analysis.md` | `docs/trae规则/analysis/trae-skills-analysis.md` | 无影响 |
| `docs/ddd-skills-rules-optimization.md` | `docs/trae规则/analysis/ddd-skills-rules-optimization.md` | 无影响 |
| `docs/rule_and_architecture_analysis*.md` | `docs/trae规则/analysis/rule_and_architecture_analysis*.md` | 无影响 |

**修复**：`mappings/query.py` 中 `EVOLUTION_DIR` 和 `reports_dir` 的 parent 深度从 3 改为 4。

---

## 关联

- [`.trae/rules/`](../../.trae/rules/) — Rule 源代码（10 个）
- [`.trae/skills/`](../../.trae/skills/) — Skill 源代码（12 个）
- [`docs/diary/`](../../docs/diary/) — 对话日记
- [Trae 规则规范](https://docs.trae.cn/ide_rules) — 官方规范
- [Trae Skill 规范](https://docs.trae.cn/ide_skills) — 官方规范
