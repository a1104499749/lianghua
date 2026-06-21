---
name: skill-metrics
description: 量化 skill/rule 的执行指标（触发率/误触发率/漏触发率/执行时长/退出码分布/日志错误率）并生成周/月度 KPI 报告。当需要：评估 skill 健康度 / 度量 rule 违规趋势 / 生成团队周报 / 校准 trigger-test 阈值 / 排查"skill 失效" / 反馈循环数据采集 时调用。
---

# skill-metrics — 量化指标采集与报告（v1.0 · 2026-06-21）

## 描述

把 v1 trae-skills-analysis.md 中定义的 4 维验证框架（Outcome / Process / Style / Efficiency）落到**机器可采集的数据**上。**严禁** 用主观印象评估 skill，**必须** 用 KPI 量化。

## 使用场景

- 评估 skill 健康度
- 度量 rule 违规趋势
- 生成团队周报
- 校准 trigger-test 阈值
- 排查"skill 失效"
- 反馈循环数据采集

## 指令

```bash
# 1. 采集指标
python .trae/skills/skill-metrics/scripts/collect.py --output .trae/metrics/

# 2. 生成周度报告
python .trae/skills/skill-metrics/scripts/report.py --period week

# 3. 生成月度报告
python .trae/skills/skill-metrics/scripts/report.py --period month

# 4. Domain 覆盖率
python .trae/skills/skill-metrics/scripts/check_coverage.py
```

## 目的

把 v1 trae-skills-analysis.md 中定义的 4 维验证框架（Outcome / Process / Style / Efficiency）落到**机器可采集的数据**上。实现 DDD 优化方案第六章的反馈循环 Layer 1（实时）和 Layer 2（周度）。

## 6 维 KPI

| # | 指标 | 定义 | 目标 | 采集来源 |
|---|---|---|---|---|
| K1 | **触发率** | (精确触发) / (期望触发) | ≥ 90% | trigger-test fixtures |
| K2 | **误触发率** | (误触发) / (实际触发) | ≤ 5% | trigger-test fixtures |
| K3 | **漏触发率** | (漏触发) / (期望触发) | ≤ 10% | trigger-test fixtures |
| K4 | **执行时长** | p50 / p95 / p99 | p95 ≤ 30s | trace-recorder |
| K5 | **退出码分布** | 0 / 1 / 其他比例 | 0 ≥ 95% | trace-recorder |
| K6 | **日志错误率** | ERROR 级别行数 / 总行数 | ≤ 1% | log-analyzer |

## 3 维 Domain KPI

| # | 指标 | 定义 | 目标 |
|---|---|---|---|
| D1 | **skill 覆盖度** | 有专属 skill 的 domain 数 / 总 domain 数 | ≥ 75% (6/8) |
| D2 | **rule 触达率** | 实际触达 rule 的 domain 数 / 总 domain 数 | 100% (8/8) |
| D3 | **跨域污染率** | 跨域引用导致反 arch-audit 的次数 / 总 PR | 0 |

## 目录结构

```text
.trae/skills/skill-metrics/
├── SKILL.md
├── scripts/
│   ├── collect.py        # 采集 skill trace + rule 违规 + domain 引用
│   ├── report.py         # 生成周/月度报告
│   ├── check_coverage.py # D1-D3 domain KPI 计算
│   └── fixtures/
│       └── trigger_test_template.csv  # 4 种样本模板
└── templates/
    ├── monthly_skill_kpi.md
    └── monthly_rule_kpi.md
```

## 使用

```bash
# 1. 采集（每日 / 每周定时）
python .trae/skills/skill-metrics/scripts/collect.py --output .trae/metrics/

# 2. 生成周度报告
python .trae/skills/skill-metrics/scripts/report.py --period week

# 3. 生成月度报告
python .trae/skills/skill-metrics/scripts/report.py --period month

# 4. 计算 domain 覆盖率
python .trae/skills/skill-metrics/scripts/check_coverage.py
```

## 关联

- 上游：[`docs/ddd-skills-rules-optimization.md`](../../../docs/ddd-skills-rules-optimization.md)（6 维 KPI 来源）
- 上游：[`docs/mappings/skill-domain-map.csv`](../../../docs/mappings/skill-domain-map.csv)
- 下游：arch-audit / consistency-check / log-analyzer（提供数据源）
- 配套：trigger-test（fixtures 来源）

## 反馈循环

| 频率 | 触发条件 | 动作 |
|---|---|---|
| 每次执行 | trace 写入 `.trae/metrics/skill/{date}.jsonl` | 自动 |
| 每周一 | 上周 6 维 KPI 计算 | 自动报告 |
| 偏差超阈值 | 误触发率 > 5% / 漏触发率 > 10% | Slack alert + 标 P0 |
| 季度 | 评审 skill 增删 | 09-rule-evolution 触发 |
