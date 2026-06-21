---
name: gitignore-check
description: 检查 .gitignore 完整性。验证路径正确性、覆盖度、构建产物是否被忽略、敏感文件是否泄漏。
---

# .gitignore 完整性检查 (gitignore-check)

## 描述

**目的**：确保 .gitignore 规则覆盖所有构建产物、临时文件、敏感文件，且路径与实际项目结构一致。

**核心断言**：
- 构建产物、敏感文件 **必须** 被忽略；关键配置（requirements.txt、.env.example）**禁止** 被误忽略。
- 任何路径规则（`backend/...`）**必须** 匹配实际目录结构，否则就是死规则。
- 检查仅产出报告，**不得** 自动修改 .gitignore（写操作必须由用户显式确认）。

## 使用场景

- 用户说"检查 gitignore" / "gitignore check"
- 项目目录结构发生重大变化（新增 frontend/dist/、移动静态目录等）
- 发现 git status 中出现不应提交的文件
- PR 涉及 .gitignore 修改时
- 自动化:`python .trae/skills/gitignore-check/scripts/check.py`（CI/CD 阶段 gate）

## 指令

### 检查清单（5 类）

#### A. 路径正确性
验证 .gitignore 中所有显式路径是否与实际目录匹配:
```bash
# 检查关键路径是否存在
for path in "backend/presentation/static/react/" "frontend/dist/" "data/cache/"; do
  if [ -d "$path" ] || [ -f "$path" ]; then
    echo "OK $path exists"
  else
    echo "WARN $path not found (gitignore rule may be stale)"
  fi
done

# 验证 git 实际忽略效果
git check-ignore -v backend/presentation/static/react/index.html 2>/dev/null || echo "FAIL NOT ignored!"
```

#### B. 构建产物覆盖
**必须** 被忽略的构建产物:
| 产物 | gitignore 规则 | 验证 |
|---|---|---|
| Vite 构建输出 | backend/presentation/static/react/ | `git check-ignore -v backend/presentation/static/react/index.html` |
| 前端 dist | frontend/dist/ | `git check-ignore -v frontend/dist/index.html` |
| node_modules | node_modules/ | `git check-ignore -v frontend/node_modules/.package-lock.json` |
| Python 字节码 | __pycache__/, *.pyc | `git check-ignore -v backend/__pycache__/test.pyc` |
| OpenAPI spec | frontend/openapi-spec.json | `git check-ignore -v frontend/openapi-spec.json` |

#### C. 敏感文件防泄漏
**必须** 被忽略的敏感文件:
```bash
# 检查 .env 文件是否被忽略
git check-ignore -v .env.local
# 检查数据库文件是否被忽略
git check-ignore -v data/quant_cache.db
# 检查 AI 工具目录
git check-ignore -v .codebuddy/config.json
```

#### D. 不应被忽略的文件
验证关键文件没有被意外忽略:
```bash
# requirements.txt 必须可追踪
git check-ignore -v requirements.txt && echo "FAIL requirements.txt is ignored!" || echo "OK requirements.txt is tracked"
# .env.example 必须可追踪
git check-ignore -v .env.example && echo "FAIL .env.example is ignored!" || echo "OK .env.example is tracked"
# postcss.config.js 必须可追踪
git check-ignore -v frontend/postcss.config.js && echo "FAIL postcss.config.js is ignored!" || echo "OK postcss.config.js is tracked"
```

#### E. 规则冲突检测
检查是否有矛盾的 gitignore 规则（如 *.txt 忽略 + !requirements.txt 例外）:
```bash
# 检查 *.txt 规则是否过于激进
git check-ignore -v docs/some-doc.txt 2>/dev/null && echo "WARN docs/*.txt is ignored (may be too aggressive)" || echo "OK docs/*.txt is tracked"
```

## 输出格式
```
[gitignore-check] 2026-06-18
--------------------------------------------------
A. Path accuracy        [OK]
C. Sensitive            [OK]
D. Must-track           [OK]
E. Txt rule             [OK]
--------------------------------------------------
STATUS: PASS
```

## 自动化

```bash
# JSON 输出（CI 友好）
python .trae/skills/gitignore-check/scripts/check.py --json

# Exit code: 0=PASS, 1=FAIL(有 LEAK_RISK), 2=WARN
```

## 已知问题（来自 docs/gitignore_review_report.md）
- P0 路径错误: 已修复（backend/web/static/react/ → backend/presentation/static/react/）
- P1 *.txt 过于激进: 需改为 /*.txt（只忽略根目录）
- P2 缺少 frontend/dist/: 需新增
- P3 缺少 .pdm-cache/.poetry/: 需新增
- P4 缺少 macOS 规则: 需新增 .localized/._*

## 约束

- **禁止** 自动修改 .gitignore（只报告问题）。
- **禁止** 执行 git rm --cached（需用户确认）。
- **必须** 忽略 .env / .env.*（除 .env.example 外）。
- **必须** 忽略 SQLite/DuckDB 数据库文件（data/*.db）。
- **不得** 忽略 .env.example（这是配置模板，必须入库）。
- **不得** 忽略 requirements.txt、package.json 等关键配置文件。

## 关联
- 审查报告: docs/gitignore_review_report.md
- 规则引用: 07-security（敏感文件保护）
- 配套 skill: ci-trigger（CI 流程中的前置检查）
