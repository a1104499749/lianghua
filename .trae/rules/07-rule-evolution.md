---
alwaysApply: false
globs:
  - "requirements.txt"
  - "package.json"
  - "docs/API架构升级/**/*.md"
  - "backend/domains/**/services.py"
  - "frontend/src/domains/**/index.ts"
description: 当发生重大变更（技术栈升级 / 新依赖 / 上下文调整 / 单文件 > 1000 行 / 文档定稿）时，主动审视 .trae/rules/*.md 是否仍准确。
---

# 规则进化（Rule Evolution）

> 这是一份 **meta-rule**：它不直接约束代码，而是约束"**何时该回头检查其他 rule 是否需要更新**"。
> 所有其他 6 个 rule（`00` ~ `06`）写完后会随时间漂移；本 rule 是一道防线。

## 触发条件

以下任意一条触发时，**必须**审视 6 个 rule 文件：

| 触发器 | 阈值 | 检测方式 |
|---|---|---|
| **T1 重大技术栈变更** | React 18→19、Python 3.13→3.14、Vite 5→6、Pydantic v2→v3 | `package.json` / `requirements.txt` / `pyproject.toml` diff |
| **T2 requirements.txt 新增** | 任何新增行（核心运行时） | `git diff requirements.txt` |
| **T3 DDD 上下文调整** | 增减 contexts / 调整边界 | `ls backend/domains/` 与 v2 文档 §2.2 比对 |
| **T4 单文件 > 1000 行** | 任何 .py / .ts / .tsx 超过 1000 行 | 改完后用 `wc -l` 自查 |
| **T5 v2 文档定稿** | `docs/API架构升级/*.md` 改后 | git log 该文件 |
| **T6 风险/Portfolio 边界变化** | 风险模块跨上下文引用 | `grep -r "from backend.domains.risk" backend/domains/strategy/` |
| **T7 frontend domains 调整** | 8 个 domain 增删 | `ls frontend/src/domains/` 与前端 DDD 文档 §1.1 比对 |
| **T8 React Query Hook 引用方式变化** | 从 fetch() 切到 orval 或反向 | `grep -r "fetch(" frontend/src/domains/` |

## 进化流程

```
触发器命中
   ↓
1. 列出受影响的 rule 文件
   ↓
2. 对每个 rule：
   - 引用的章节/文件路径还准确吗？
   - 数字（行数、依赖数量、contexts 数）还正确吗？
   - 约束还在 .trae/skills/arch-audit/scripts/scan.py 的 11 条硬约束里吗？
   ↓
3. 需要改 → 改并 commit（用 feat(rules) 主题）
   ↓
4. 不需要改 → 在 MEMORY.md 记一笔"已审视 0 改动"
```

## 受影响 rule 速查

| 触发器 | 受影响 rule |
|---|---|
| T1 重大技术栈变更 | `02-frontend-react.md` / `01-backend-python.md` / `06-testing.md` |
| T2 新增依赖 | `01-backend-python.md` §1（依赖矩阵） / `06-testing.md` |
| T3 DDD 上下文调整 | `00-project-overview.md` §"7 个后端 contexts" / `03-api-design.md` |
| T4 单文件 > 1000 行 | `06-testing.md`（拆文件测试约束） / `01-backend-python.md` |
| T5 文档定稿 | 全部 6 个 rule（路径引用可能变） |
| T6 风险/Portfolio 边界 | `00-project-overview.md` §"7 个 contexts" / `03-api-design.md` |
| T7 frontend domains | `00-project-overview.md` §"8 个前端领域" / `02-frontend-react.md` |
| T8 React Query Hook 引用 | `02-frontend-react.md` §"orval 单一来源" / `03-api-design.md` |

## 不属于本 rule 的进化

- ❌ **业务代码逻辑**（不归 rules 管，归 arch-audit skill）
- ❌ **CI 配置**（不归 rules 管，归 ci-trigger skill + 实际跑）
- ❌ **bug 修复**（不归 rules 管，归 06-testing.md 内的测试补充）

## 自动化辅助

虽然本 rule 主要靠人审视，但可以**半自动**用以下方式降低遗漏：

```powershell
# 跑 arch-audit 看硬约束有无违背
python .trae/skills/arch-audit/scripts/scan.py

# 检查单文件 > 1000 行（手写一句）
Get-ChildItem -Recurse -Include *.py,*.ts,*.tsx backend/, frontend/src/ |
  Where-Object { $_.Length -gt 0 } |
  ForEach-Object { (Get-Content $_.FullName).Count } |
  ForEach-Object -Begin { $max = 0 } -Process { if ($_ -gt $max) { $max = $_ } } -End { Write-Host "Max: $max lines" }
```

如果 `arch-audit` 已经把 11 条约束跑通，**说明规则**没大问题（rule 是文档层，arch-audit 是代码层，二者必须双向同步）。

## 关联

- 上游：本 rule 监督的 6 个 rule（`00` ~ `06`）
- 配套 skill：`arch-audit`（规则演化的"代码侧"检查）
- 文档源头：`docs/API架构升级/后端DDD重构迁移计划-v2.md` + `docs/API架构升级/前端DDD架构与各领域设计-v1.md`
