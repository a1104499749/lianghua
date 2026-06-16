---
name: openapi-sync
description: 对比后端 OpenAPI schema 与 orval generated 产物，4 类 drift：schema 缺失、endpoint 未生成 hook、hook 未被引用、前端调用了不存在的 endpoint。在 OpenAPI 改动后必须跑。
---

# OpenAPI 全链路同步 (openapi-sync)

**目的**：在 V2 重构期间，后端 OpenAPI 持续变动，前端 orval 产物必须同步。手动管理容易漏，**机械扫描 4 类 drift**。

## 何时触发

- 后端改了 endpoint / schema
- 跑 `pnpm run orval` 前
- 准备合并前的最后一道关卡
- `@scene#18:"Skill 开发"` 主动调用

## 4 类 drift

| 类别 | 检测 | 影响 | 阻塞？ |
|---|---|---|---|
| **A. schema ↔ generated** | `frontend/src/infrastructure/api/generated/` 是否存在 schema.ts | 整个 orval 流程没起来 | ✅ BLOCK |
| **B. endpoint → hook 缺失** | 后端 `openapi.json` 有 endpoint，但 generated/ 没对应 `useXxx` hook | 前端调不到 | ✅ BLOCK |
| **C. hook 未被引用** | generated/ 有 hook，但 frontend/ 没人用 | 死代码 | ⚠️ WARN |
| **D. 前端调不存在 endpoint** | frontend/ 里有 `fetch('/api/v1/...')` 但后端没这个 path | 404 风险 | ✅ BLOCK |

## 执行

```bash
# 默认：读 backend/openapi.json（V2 标准位置）
python .trae/skills/openapi-sync/scripts/check_drift.py

# 自定义路径
python .trae/skills/openapi-sync/scripts/check_drift.py --openapi docs/api/openapi.json
```

## 输出示例

```text
[openapi-sync] 2026-06-16 18:30
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ A. schema ↔ generated 一致       (schema.ts 存在)
❌ B. 后端 3 endpoint 未生成 hooks
       缺失: GET /api/v1/market_data/kline/{code}/with_ma → useGetMarketDataKlineWithMa
       缺失: POST /api/v1/factor/eval → usePostFactorEval
       缺失: DELETE /api/v1/risk/alert/{id} → useDeleteRiskAlert
🟡 C. 5 hooks 未被引用（保留）
       - useGetMonitorHealth (frontend/src/.../monitor/...)
       ...
✅ D. 前端无对不存在 endpoint 的调用
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
BLOCK: 1  WARN: 1
```

退出码：**0 = 无 BLOCK**，**1 = 有 BLOCK**。

## 当前项目实际状态

| repo | OpenAPI | generated/ | 状态 |
|---|---|---|---|
| lianghuaV2 | 后端还在 v1 验证 | 已手写 `klineApi.ts` 兼容 | 暂时忽略 D |
| lianghua | `backend/presentation/api/v1/` 已就位 | generated/ 还没生成 | 必须先跑 `pnpm run orval` |

## 不做什么

- ❌ 不自动跑 orval（怕误生成）
- ❌ 不改 generated/（只读）
- ❌ 不替代 typecheck（run `pnpm exec tsc --noEmit` 单独验）

## 关联

- 上游：后端 `backend/presentation/api/v1/`（OpenAPI 源头）
- 下游：`pnpm run orval`（regenerate 触发器）
- 配套：`arch-audit`（检查"前端不直接 fetch"的硬约束）
