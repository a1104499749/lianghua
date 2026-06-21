---
name: ci-trigger
description: 本地一键复跑 CI 流水线。包含 vitest + tsc --noEmit + vite build + (可选) pytest + vulture，避免推到远端才发现红。完全对应 .gitlab-ci.yml 的 5 个 job。
---

# CI 触发（本地复跑）(ci-trigger)

## 描述

本地一键复跑 CI，**严禁** push 后才发现红。完全镜像 `.gitlab-ci.yml` 5 个 job，**必须** 在 commit 之前先本地通过。

## 使用场景

- 改完代码准备 commit
- PR 之前自查
- 排查"远端红本地绿"问题
- `@scene#18:"Skill 开发"` 主动调用

## 指令

```bash
# 一键全跑
python .trae/skills/ci-trigger/scripts/run.py

# JSON 输出（CI 友好）
python .trae/skills/ci-trigger/scripts/run.py --json
```

## 何时触发

- 改完代码准备 commit
- PR 之前自查
- 排查"远端红本地绿"问题
- `@scene#18:"Skill 开发"` 主动调用

## 何时触发

- 改完代码准备 commit
- PR 之前自查
- 排查"远端红本地绿"问题
- `@scene#18:"Skill 开发"` 主动调用

## 5 个本地命令（与 CI 1:1 对应）

| # | CI job | 本地命令 | 用途 |
|---|---|---|---|
| 1 | `lint:startup` | `python scripts/ci/check_python_version.py --min 3.13` | Python 版本锁检查 |
| 2 | `deps:platform-audit` | `python scripts/ci/verify_requirements.py` | 平台敏感包 WARN |
| 3 | `smoke:startup` | `python scripts/ci/smoke_start.py` | start.py import 链 |
| 4 | `frontend:probe` | `python scripts/ci/frontend_probe.py` | frontend 栈匹配 |
| 5 | `arch:audit` | `python .trae/skills/arch-audit/scripts/scan.py` | 11 条硬约束（arch-audit skill） |
| 6 | (本地增强) | `pnpm exec vitest run` | 跑单测 |
| 7 | (本地增强) | `pnpm exec tsc --noEmit` | 类型检查 |
| 8 | (本地增强) | `pnpm exec vite build` | 产物构建 |

## 一键全跑

```bash
# 项目根
python .trae/skills/ci-trigger/scripts/run.py
# 等价于：
python scripts/ci/check_python_version.py --min 3.13 \
  && python scripts/ci/verify_requirements.py \
  && python scripts/ci/smoke_start.py \
  && python scripts/ci/frontend_probe.py \
  && python .trae/skills/arch-audit/scripts/scan.py \
  && cd frontend && pnpm exec vitest run && pnpm exec tsc --noEmit && pnpm exec vite build
```

## 智能跳过

脚本会**自动检测**哪些阶段不适用：

- `backend/` 还没就位 → 跳过 smoke_start
- `frontend/` 还没就位 → 跳过 vitest、tsc、vite build
- 任何一步失败 → **立即 abort**，不继续

## 输出

```text
[ci-trigger] 2026-06-16 18:15
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[1/8] lint:startup       ✅  Python 3.13.12 OK
[2/8] deps:platform-audit ✅  futu/TA-Lib/pandas-ta WARN (不阻塞)
[3/8] smoke:startup      ⏭️   backend/ 缺失，跳过
[4/8] frontend:probe     ✅  frontend/ 存在，栈匹配
[5/8] arch:audit         ❌  5/11 FAIL（详见 arch-audit skill）
[6/8] vitest             ⏭️   跳过
[7/8] tsc                ❌  8 errors
[8/8] vite build         ⏭️   跳过（tsc 红）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ABORT at step 5/8: arch-audit FAIL
```

退出码：**0 = 全过**，**1 = 有失败**。

## 必读：环境前置

| 工具 | 版本 | 路径（V2 标准） |
|---|---|---|
| Python | 3.13.12 | `C:\Users\admin\.workbuddy\binaries\python\versions\3.13.12\python.exe` |
| Node | 22.22.2 | `C:\Users\admin\.workbuddy\binaries\node\versions\22.22.2\node.exe` |
| pnpm | 9+ | `pnpm.cmd`（Windows） |

如果用 system Python 3.11 会**所有 TS/前端步骤** FAIL（不影响 Python 步骤），但**类型检查会过不了**。

## 与 .gitlab-ci.yml 的区别

| 维度 | GitLab CI | 本地 ci-trigger |
|---|---|---|
| 平台 | 自托管 Windows Runner | 开发机 |
| 耗时 | 5-10 min | 30-60 s（智能跳过） |
| 覆盖 | 5 job | 5 job + 3 个本地增强 |
| 阻塞 | push 时 | commit 前 |

## 不做什么

- ❌ 不跑 pytest（业务代码未稳定，CI 也不跑）
- ❌ 不跑 vulture（死代码扫描，CI 也不跑）
- ❌ 不部署（部署不在本地）

## 关联

- CI 配置文件：`.gitlab-ci.yml` + `.gitea-ci/workflow.yaml`
- CI 辅助脚本：`scripts/ci/`（4 个 stdlib 脚本）
- 配套 skill：`arch-audit`（步骤 5）
