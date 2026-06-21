---
name: code-review
description: DDD 架构感知的代码审查清单。检查依赖注入合规性、跨领域调用、测试覆盖、错误码同步、前后端类型对齐。适用于 PR 审查和重大重构后的自查。
---

# 代码审查 (code-review)

## 描述

DDD 架构感知的代码审查清单，覆盖 6 大类合规性检查（依赖注入 / 跨领域调用 / 测试覆盖 / 错误码同步 / 前后端类型对齐 / 文件质量）。

**目的**：每次重大改动后，按 DDD 分层 + 项目硬约束进行系统化审查，**严禁**遗漏关键违规。

## 使用场景

- 用户说"代码审查" / "review" / "帮我看看这个 PR"
- 完成一次重大重构后
- PR 合并前的最后一道关卡
- 配合 ci-trigger 使用（ci-trigger 跑自动化检查，本 skill 做逻辑审查）

## 指令

```bash
# 全跑 6 大类审查
python .trae/skills/code-review/scripts/review.py

# 只跑某类（按需）
python .trae/skills/code-review/scripts/review.py --category A

# JSON 输出（CI 友好）
python .trae/skills/code-review/scripts/review.py --json
```

## 何时触发
- 用户说"代码审查" / "review" / "帮我看看这个 PR"
- 完成一次重大重构后
- PR 合并前的最后一道关卡
- 配合 ci-trigger 使用（ci-trigger 跑自动化检查，本 skill 做逻辑审查）

## 审查清单（6 大类）

### A. 依赖注入合规性
检查项:
1. 所有路由处理函数是否通过 Depends() 注入服务和仓储
2. 禁止在路由函数体内直接 `svc = get_xxx_app_service()` 调用
3. 禁止在路由函数体内 import sqlite3/futu/pandas

检测命令:
```bash
# 检测路由中直接调用工厂函数（应该在 Depends() 中）
grep -rn "get_.*_app_service()" backend/presentation/api/v1/*.py | grep -v "def " | grep -v "Depends"
# 检测路由中直接 import 业务库
grep -rn "import sqlite3\|import futu\|import pandas" backend/presentation/api/v1/*.py
```

### B. 跨领域调用合规性
检查项:
1. domain service 是否只在本领域内调用
2. 跨领域调用是否通过 application service 编排
3. risk 领域是否被其他领域 import（risk 是被调用方）

检测命令:
```bash
# 检测 domain service 跨领域调用
grep -rn "from domains\." backend/domains/*/services.py | grep -v "from domains\.\(same_domain\)"
# 检测 risk 被非 application 层引用
grep -rn "from domains.risk" backend/domains/
```

### C. 测试覆盖
检查项:
1. 新增/修改的 domain service 是否有对应测试
2. 新增的路由端点是否有端点测试
3. 错误码变更是否同步更新测试

### D. 错误码同步
检查项:
1. 新增/修改的错误码是否同步 4 处文件
2. 前端 errorCodes.ts 是否与后端 ApiErrorCode 一致
3. 前端 api.ts 中的枚举值是否匹配

### E. 前后端类型对齐
检查项:
1. 后端 entities.py 的枚举值与前端 types/index.ts 是否一致
2. AdjustType: NONE/QFQ/HFQ
3. AnomalyType: VOLUME/PRICE_CHANGE/AMPLITUDE/CAPITAL_FLOW
4. ReportType: 小写字符串

### F. 文件质量
检查项:
1. 单文件是否超过 1000 行
2. 是否有死代码（vulture 扫描）
3. 是否有 TODO/FIXME 未处理

> **微调记录（2026-06-21）**：vulture 扫描与项目规范"不跑 vulture（CI 也不跑）"存在内部矛盾。
> 修正方案：F.2 改为软警告（手动 `python -m vulture` 可选），不纳入自动化 review 必跑项。
> 真正死代码由 ci-trigger 的 lint 步骤覆盖（只在 dev 模式开启）。

检测命令:
```bash
# 单文件行数
find backend/ frontend/src/ -name "*.py" -o -name "*.ts" -o -name "*.tsx" | xargs wc -l | sort -rn | head -20
# 死代码（可选，本地手动跑，CI 不跑）
python -m vulture backend/ --min-confidence 80
```

## 输出格式
```
[code-review] 2026-06-18 审查报告
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
A. 依赖注入合规性     ✅ PASS (0 violations)
B. 跨领域调用合规性   ❌ FAIL (2 violations)
   - domains/strategy/services.py:45 直接引用 domains.risk
   修复: 通过 StrategyApplicationService 编排
C. 测试覆盖           ⚠️ WARN (1 new endpoint without test)
D. 错误码同步         ✅ PASS
E. 前后端类型对齐     ✅ PASS
F. 文件质量           ✅ PASS (max 450 lines)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PASS: 4/6  FAIL: 1/6  WARN: 1/6
```

## 不做什么
- ❌ 不修改任何文件（只读审查）
- ❌ 不跑业务代码（自动化检查由 ci-trigger 负责）
- ❌ 不替代 arch-audit（arch-audit 检查架构硬约束，本 skill 检查逻辑合规性）

## 关联
- 配套 skill: arch-audit（架构硬约束）/ ci-trigger（自动化检查）/ consistency-check（前后端一致性）
- 规则引用: 00-project-overview（全局约束）/ 01-backend（后端规范）/ 03-api-contract（API 契约）
