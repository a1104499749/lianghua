---
alwaysApply: false
description: 设计、修改或新增后端 API 接口，以及修改前端 API 调用层时生效
---

# API 设计与前后端契约规范（V2）

依据：[docs/API架构升级/后端DDD重构迁移计划-v2.md](../../docs/API架构升级/后端DDD重构迁移计划-v2.md) §2.1 §3 §4。

## 1. 统一响应格式（硬约束）

```json
// 成功
{"code": 0, "data": {...}, "message": "success"}

// 错误（data 必含 null）
{"code": 3001, "message": "资源不存在", "data": null}
```

- 业务数据始终在 `data`
- 前端 `apiClient.ts` 自动解包，orval hook 直接拿 `data` 内容
- **错误响应必须包含 `data: null`**

## 2. 错误码（v2.6 一致）

| 码 | 名称 |
|---|---|
| 0 | SUCCESS |
| 1001 | INTERNAL_ERROR |
| 1004 | DATABASE_ERROR |
| 2001 | INVALID_PARAMS |
| 2002 | VALIDATION_ERROR |
| 3001 | NOT_FOUND |
| 3002 | STOCK_NOT_FOUND |
| 4001 | BUSINESS_ERROR |
| 4002 | TASK_ALREADY_RUNNING |
| 5001 | UNAUTHORIZED |
| 6001 | FUTU_API_ERROR |
| 6002 | EXTERNAL_SERVICE_ERROR |

修改错误码必须**同步 4 处**：
- 后端 `backend/shared/domain/exceptions.py`（DomainError 基类）
- 后端 `backend/presentation/api_utils.py`（ApiErrorCode 枚举）
- 前端 `frontend/src/shared/types/errorCodes.ts`（错误码 → 中文）
- 前端 `frontend/src/shared/types/api.ts`（ApiErrorCode 枚举）

## 3. 路由前缀（v2 §2.1）

**全局前缀 `/api/v1/`**，在 `presentation/main.py` 一次性加：

```python
app.include_router(market_data_router, prefix="/api/v1")
app.include_router(factor_router, prefix="/api/v1")
# ... 7 个 contexts
```

- ✅ 完整路径 `/api/v1/market_data/kline/{code}`
- ❌ 禁止 `/api/xxx`（v1 风格）
- ❌ 禁止不带 `/v1/`

## 4. 8 大功能 → 7 领域映射（v2 §3）

| 业务 | 涉及领域 | 入口 service |
|---|---|---|
| 数据（实时/K线/复权/多周期） | market_data | MarketDataApplicationService |
| 因子（技术/评价/组合） | factor | FactorApplicationService |
| 策略（趋势/均值回归/多因子） | strategy + risk | StrategyApplicationService（调 risk） |
| 回测（历史/优化/基准/蒙特卡洛/滑点） | backtest + risk + report | BacktestApplicationService |
| 风险（仓位/集中度/止损止盈/回撤/夏普） | risk | RiskApplicationService |
| 模拟交易（撮合/订单/持仓/资金） | portfolio + risk | PortfolioApplicationService |
| 监控（WS 实时/邮件） | alert + portfolio + market_data | AlertApplicationService |
| 报告（PnL/持仓/交易/HTML） | backtest + portfolio + report | ReportApplicationService |

## 5. 前后端衔接契约（与后端 v2 文档一致）

```
GET /api/v1/market_data/kline/{code}?period=K_DAY&adjust=FORWARD&start=&end=
  → { code, period, data: KLineDataPoint[], cached: boolean }

GET /api/v1/market_data/kline/{code}/with_ma?ma_periods=5,10,20
  → { code, period, data: KLineDataPoint[], cached: boolean }

GET /api/v1/market_data/stock/{code}
  → { code, name, market: "A_SHARE"|"HK"|"US", ... }

WS /ws
  → { type: 'kline_update'|'stock_quote', data: {...} }
```

后端端点未定型前不写 Container 业务逻辑，只写 Engine / adapters / markets / types。

## 6. 路由冲突检查

新增任何路由前：

```bash
grep -rn "@router\." backend/presentation/api/v1/
```

## 7. 端到端 API 同步流程

```
1. 后端改 Pydantic schema（presentation/api/v1/{x}.py + domains/{x}/entities.py）
2. 启动后端：python start.py --dev
3. 重新生成 OpenAPI：python scripts/export_openapi.py
4. 前端重新生成 hook：cd frontend && pnpm run orval
5. 验证：pnpm exec tsc --noEmit
6. 提交：openapi-spec.json + generated/ 的 diff 一起 commit
```

## 8. 严禁事项

- ❌ 路径里写 `/api/`（必须 `/api/v1/`）
- ❌ 端点放在 `backend/web/api/`（v1 单层，已废）
- ❌ orval 输出位置改到 `src/api/generated.ts`（v2 移到 `src/infrastructure/api/generated/`）
- ❌ 错误响应省略 `data: null`
- ❌ 改错误码不通知前端（破坏契约）
