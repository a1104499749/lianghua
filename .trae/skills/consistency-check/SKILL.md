---
name: consistency-check
description: 前后端类型一致性检查。对比后端枚举/错误码/路由路径与前端定义，输出不一致清单。
---

# 前后端一致性检查 (consistency-check)

**目的**：机械扫描前后端类型定义，发现枚举值、错误码、API 路径的不一致。

## 何时触发
- 用户说"一致性检查" / "check consistency" / "前后端对齐"
- 后端改了枚举值/错误码/API 路径后
- PR 合并前验证
- 定期健康检查
- 自动化:`python .trae/skills/consistency-check/scripts/check.py`（CI/CD 阶段 gate）

## 检查流程（4 类）

### A. 枚举值一致性
对比文件:
- 后端: backend/domains/*/entities.py（枚举定义）
- 前端: frontend/src/domains/*/types/index.ts

关键枚举:
| 枚举 | 后端位置 | 前端位置 | 预期值 |
|---|---|---|---|
| AdjustType | market_data/entities.py | market-data/types | NONE/QFQ/HFQ |
| AnomalyType | alert/entities.py | monitor/types | VOLUME/PRICE_CHANGE/AMPLITUDE/CAPITAL_FLOW |
| ReportType | report/entities.py | report/types | pnl/position/trade/backtest/portfolio (小写) |
| KLineType | market_data/entities.py | market-data/types/KLinePeriod.ts | K_DAY/K_WEEK/K_MON/K_1M/... |

### B. 错误码一致性
对比文件:
- 后端: backend/presentation/api/v1/api_utils.py（ApiErrorCode 类）
- 前端: frontend/src/shared/types/errorCodes.ts

检查:
1. 后端有的错误码前端是否都有
2. 码值是否一致（如 EXTERNAL_SERVICE_ERROR 是 6003 不是 6002）
3. 中文描述是否匹配

### C. API 路径一致性
对比:
- 后端: grep "@router\." backend/presentation/api/v1/*.py
- 前端: grep apiClient frontend/src/domains/*/services/*.ts + infrastructure/api/generated/

### D. WebSocket 通道一致性
对比:
- 后端: presentation/ws/realtime.py 的 broadcast 函数
- 前端: shared/hooks/useWebSocket.ts 的 message type

## 输出格式
```
[consistency-check] 2026-06-18
--------------------------------------------------
A. Enum consistency   [OK]  (4 enums)
B. Error code align   [OK]
C. API path align     [FAIL]  (orphaned_backend=9, orphaned_frontend=2)
D. WS channel align   [OK]
--------------------------------------------------
[A] INCONSISTENT detail:
   - KLineType: missing in frontend: K_QUARTER, K_YEAR
[C] INCONSISTENT detail:
   - /signal/* (9 paths): 后端有,前端 orval generated 没有
   - /${code}/markers, /${reportId}/html: 模板字符串格式差异
--------------------------------------------------
STATUS: INCONSISTENT  (exit 1)
```

> 当前实际运行结果(2026-06-18):
> - **A 不一致**:KLineType 缺 `K_QUARTER` / `K_YEAR`(后端支持,前端未暴露给用户)
> - **B 一致**:ApiErrorCode 35 个码值完全对齐
> - **C 部分不一致**:signal 域 9 个 endpoint + 2 个模板字符串差异
> - **D 一致**:WebSocket 通道 3/3 对齐

## 自动化

```bash
# JSON 输出(CI 友好)
python .trae/skills/consistency-check/scripts/check.py --json

# Exit code: 0=CONSISTENT, 1=有 INCONSISTENT
```

## 不做什么
- ❌ **严禁**自动修复（只报告不一致）
- ❌ **不得**修改 generated/ 目录（由 orval 管理）
- ❌ **不得**替代 tsc 类型检查

## 关联
- 规则引用: 03-api-contract（API 契约规范）
- 配套 skill: code-review（审查时调用本 skill）/ openapi-sync（schema 同步）
