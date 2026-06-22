---
name: arch-audit
description: 扫描项目代码与文档，验证 12 条架构硬约束（无 Flask / 无微服务 / 8 contexts / 8 域镜像 / 风险独立 / Portfolio 独立 / Pydantic v2 / orval 唯一来源 / 不写兼容层 / CI 锁 Python 3.13 / 严格 TS strict / 领域接口 Protocol 无 I 前缀）。扫描结果含违规位置、影响范围、修复建议。
---

# 架构合规审计 (arch-audit)

**目的**：每次大改动后自动验证 12 条架构硬约束。**早发现、早修复**，避免架构退化。

## 何时触发

- 用户说"审计架构"/"扫一下约束"/"合规检查"
- 完成一次重大重构（DDD 上下文调整 / 新增 domain / requirements.txt 改动）
- 准备合并到 main 之前的最后一道关卡
- `@scene#18:"Skill 开发"` 主动调用

## 12 条硬约束（来源：`docs/后端DDD重构迁移计划-v2.md` + `docs/前端DDD架构与各领域设计-v1.md`）

| # | 约束 | 检测方式 |
|---|---|---|
| 1 | **无 Flask / 无兼容层** | `grep -rE "from flask\|import flask" backend/ scripts/ 2>/dev/null` 必须为空 |
| 2 | **FastAPI + Pydantic v2** | `grep -rE "\.dict\(\)\|@validator\b\|Config class" backend/` —— v1 语法必须为 0 |
| 3 | **8 后端 contexts** | `ls backend/domains/` 计数必须 = 8（market_data/factor/strategy/backtest/portfolio/alert/report + risk 独立） |
| 4 | **风险独立** | `ls backend/domains/risk/` 必须存在，且 `backend/domains/strategy/` 不能 import risk |
| 5 | **Portfolio 独立** | `ls backend/domains/portfolio/` 必须存在；不能塞进 backtest/alert |
| 6 | **8 前端 domains** | `ls frontend/src/domains/` 计数必须 = 8（1:1 镜像后端 + monitor + report UX 差异） |
| 7 | **orval 单一真相源** | `frontend/src/infrastructure/api/generated/` 必须存在；`grep -r "fetch(" frontend/src/domains/` 不能命中（除 generated 自身） |
| 8 | **不写 API 兼容层** | `grep -rE "fallback\|mock.*data\|TODO.*API" frontend/src/domains/market-data/` —— 显式标 API 未到位的不应提交 |
| 9 | **CI 锁 Python 3.13** | 4 处一致：`.gitlab-ci.yml` / `scripts/ci/smoke_start.py` / `scripts/ci/check_python_version.py` / `docs/ci/ARCHITECTURE.md` |
| 10 | **TS strict 全开** | `frontend/tsconfig.json` 必须有 `"strict": true`，且 0 个 `// @ts-ignore`（除 generated/） |
| 11 | **requirements.txt 零新增** | 与 v1 baseline diff，WARN 但 BLOCK 新增核心运行时（TA-Lib/futu/duckdb 已知 OK） |
| 12 | **领域接口用 Protocol（非 ABC）+ 无 I 前缀** | `grep -rn "from abc import" backend/domains/ --include="*.py"` 排除 `base.py` 必须为 0；`grep -rn "class I[A-Z]" backend/domains/` 必须为 0 |

## 执行方式

### 手工触发

```bash
# 全量扫描（纯 stdlib，零依赖，< 2s）
python .trae/skills/arch-audit/scripts/scan.py
```

### 输出格式

```text
[arch-audit] 2026-06-16 18:00
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ 1. 无 Flask                       (0 hits)
✅ 2. Pydantic v2 only              (0 v1 syntax)
❌ 3. 8 contexts expected, found 6  (backend/domains/)
       缺失: risk
       修复: 参考 docs/后端DDD重构迁移计划-v2.md §3.4 创建
✅ 4. risk 独立                      (domains/risk/ 存在)
...
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PASS: 10/12  FAIL: 2/12
```

退出码：**0 = 全 PASS**，**1 = 有 FAIL**（CI 可直接 gate）。

### 自动化集成

在 `.gitlab-ci.yml` 的 `lint:startup` 之后追加：

```yaml
arch:audit:
  stage: static
  script:
    - python .trae/skills/arch-audit/scripts/scan.py
  allow_failure: false
```

## 不做什么

- ❌ 不跑业务代码（pytest/vulture 由 `ci-trigger` skill 负责）
- ❌ 不改任何文件（只读扫描）
- ❌ 不替代 code review（只是机械约束检查）

## 关联

- 上游依赖：`docs/后端DDD重构迁移计划-v2.md` + `docs/前端DDD架构与各领域设计-v1.md`（约束源头）
- 配套 skill：`openapi-sync`（检查 schema 与 generated/ 一致性） / `ci-trigger`（跑 vitest+tsc+build）

## 进化

约束列表可调整，但**改 12 条必须同步改 `docs/后端DDD重构迁移计划-v2.md` §0**。任何对约束的变更触发"规则进化"meta-rule（见 `.trae/rules/07-rule-evolution.md`）。
