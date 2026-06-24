---
alwaysApply: false
description: 当发生重大变更（技术栈升级 / 新依赖 / 上下文调整 / 单文件 > 1000 行 / 文档定稿）时，主动审视所有 rule 是否仍准确。
---

# 规则进化 Meta-Rule

这是一份 meta-rule：约束"何时该回头检查其他 rule 是否需要更新"。

## 触发条件（8 类）

| # | 触发器 | 阈值 | 检测方式 |
|---|---|---|---|
| T1 | 重大技术栈变更 | React/Python/Vite/Pydantic 大版本 | `package.json` / `requirements.txt` diff |
| T2 | requirements.txt 新增 | 任何新增行 | `git diff requirements.txt` |
| T3 | DDD 上下文调整 | 增减 contexts / 调整边界 | `ls backend/domains/` 数量变化 |
| T4 | 单文件 > 1000 行 | 任何 .py/.ts/.tsx | `wc -l` 自查 |
| T5 | 架构文档定稿 | `docs/API架构升级/*.md` 改后 | `git log` 该文件 |
| T6 | 风险/Portfolio 边界变化 | 跨上下文引用变化 | `grep` 检测 |
| T7 | frontend domains 调整 | 领域增删 | `ls frontend/src/domains/` |
| T8 | API Hook 引用方式变化 | `fetch()` <-> orval | `grep -r "fetch(" frontend/src/domains/` |

## 进化流程

1. 触发器命中 -> 列出受影响的 rule 文件
2. 检查每个 rule: 路径准确？数字正确？约束与 arch-audit 同步？
3. 需要改 -> 改并 commit（用 `chore(rules)` 主题）
4. 不需要改 -> 记录"已审视 0 改动"

## 受影响 rule 速查表

| 触发器 | 受影响 rule |
|---|---|
| T1 | 01-backend / 02-frontend / 05-testing |
| T2 | 01-backend / 07-security |
| T3 | 00-project-overview / 03-api-contract |
| T4 | 01-backend / 02-frontend |
| T5 | 全部 14 个 rule:00 / 01 / 02 / 03 / 04 / 05 / 06 / 07 / 08 / 09 / 10 / 11 / 12 / 13(00 也会因 docs 路径变化而更新) |
| T6 | 00-project-overview / 03-api-contract |
| T7 | 00-project-overview / 02-frontend |
| T8 | 02-frontend / 03-api-contract |

## 自动化辅助

```bash
# 跑 arch-audit 看硬约束有无违背
python .trae/skills/arch-audit/scripts/scan.py

# 检查单文件 > 1000 行
find backend/ frontend/src/ -name "*.py" -o -name "*.ts" -o -name "*.tsx" | xargs wc -l | sort -rn | head -20
```

## 关联

- 上游: 本 rule 监督全部 14 个 rule
- 配套 skill: arch-audit（规则演化的代码侧检查）
