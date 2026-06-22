---
alwaysApply: false
globs:
  - "backend/presentation/**/*.py"
  - "frontend/src/**/services/*Api.ts"
  - "frontend/src/shared/types/errorCodes.ts"
  - "frontend/src/shared/types/api.ts"
---

# API 契约规范

## 统一响应格式

```json
// 成功
{"code": 0, "data": {...}, "message": "success"}

// 错误（data 可为 null 或附带额外信息）
{"code": 3001, "message": "资源不存在", "data": null}
```

前端 `apiClient.ts` 自动解包 `data` 字段，业务代码直接拿到内容。错误响应也必须包含 `data` 字段。

## 错误码完整清单

运行以下命令查看后端当前错误码定义：
```bash
grep -n "^\s\+\w\+ = [0-9]" backend/presentation/api/v1/api_utils.py
```

分类概览（以 `api_utils.py` 中 `ApiErrorCode` 类为准）：

| 分类 | 范围 | 说明 |
|---|---|---|
| 成功 | 0 | SUCCESS |
| 系统级 | 1xxx | UNKNOWN(-1), INTERNAL_ERROR(1001), SERVICE_UNAVAILABLE(1002), TIMEOUT(1003), DATABASE_ERROR(1004), CACHE_ERROR(1005) |
| 参数/验证 | 2xxx | INVALID_PARAMS(2001), VALIDATION_ERROR(2002), INVALID_STOCK_CODE(2003), INVALID_DATE_RANGE(2004), INVALID_KLINE_TYPE(2005), MISSING_REQUIRED_FIELD(2006), PARAM_TYPE_ERROR(2007) |
| 数据不存在 | 3xxx | NOT_FOUND(3001), STOCK_NOT_FOUND(3002), DATA_NOT_FOUND(3003), KLINE_DATA_EMPTY(3004), STATS_NOT_COMPUTED(3005), RULE_NOT_FOUND(3006), ANNOTATION_NOT_FOUND(3007) |
| 业务逻辑 | 4xxx | BUSINESS_ERROR(4001), TASK_ALREADY_RUNNING(4002), TASK_NOT_RUNNING(4003), CALCULATION_FAILED(4004), INSUFFICIENT_DATA(4005), DUPLICATE_RESOURCE(4006), OPERATION_FAILED(4007) |
| 权限/认证 | 5xxx | UNAUTHORIZED(5001), FORBIDDEN(5002), RATE_LIMITED(5003) |
| 外部服务 | 6xxx | FUTU_API_ERROR(6001), NETWORK_ERROR(6002), EXTERNAL_SERVICE_ERROR(6003) |

## 修改错误码必须同步 4 处

1. `backend/shared/domain/exceptions.py` — DomainError 基类
2. `backend/presentation/api/v1/api_utils.py` — ApiErrorCode 枚举 + ERROR_MESSAGES
3. `frontend/src/shared/types/errorCodes.ts` — 错误码 → 中文映射
4. `frontend/src/shared/types/api.ts` — ApiErrorCode 枚举

改完用 `consistency-check` 技能验证前后端对齐。

## 路由前缀

全局前缀 `/api/v1/`，在 `presentation/main.py` 一次性加：

```python
app.include_router(market_data_router, prefix="/api/v1")
```

新增路由前先检查冲突：
```bash
grep -rn "@router\." backend/presentation/api/v1/
```

## 功能 → 领域 → 入口 service 映射

| 业务 | 涉及领域 | 入口 service |
|---|---|---|
| 数据（实时/K线/复权/多周期） | market_data | MarketDataApplicationService |
| 因子（技术/评价/组合） | factor | FactorApplicationService |
| 策略（趋势/均值回归/多因子） | strategy, risk | StrategyApplicationService |
| 回测（历史/优化/基准/蒙特卡洛） | backtest, risk | BacktestApplicationService |
| 风控（仓位/集中度/止损止盈） | risk | RiskApplicationService |
| 模拟交易（撮合/订单/持仓/资金） | portfolio, risk | PortfolioApplicationService |
| 监控（WS 实时/告警） | alert, portfolio, market_data | AlertApplicationService |
| 报告（PnL/持仓/交易/HTML） | report, backtest, portfolio | ReportApplicationService |
| 信号（组合引擎/评分/相关性） | factor, strategy | SignalApplicationService |
| K线聚合（跨域 markers） | 多领域 | KLineMarkerApplicationService |

## 前后端契约同步流程

```
1. 后端改 Pydantic schema → 2. python scripts/export_openapi.py
3. cd frontend && pnpm run orval → 4. pnpm exec tsc --noEmit
5. openapi-spec.json + generated/ 的 diff 一起 commit
```

## 枚举统一约定

| 枚举 | 标准值 | 说明 |
|---|---|---|
| AdjustType（复权） | NONE / QFQ / HFQ | 后端接受 FORWARD→QFQ, BACKWARD→HFQ 别名 |
| KLineType（K线周期） | K_DAY / K_WEEK / K_MON / K_1M / K_5M / K_15M / K_30M / K_60M | 大写 |
| ReportType（报告类型） | pnl / position / trade / backtest / portfolio | **小写字符串** |
| AnomalyType（异常类型） | VOLUME / PRICE_CHANGE / AMPLITUDE / CAPITAL_FLOW | 大写 |

## API 严禁清单

引用 00 全局严禁清单，额外约束：
- ❌ 路径写 `/api/`（必须 `/api/v1/`）
- ❌ 错误响应省略 `data` 字段
- ❌ 改错误码不同步 4 处文件
- ❌ orval 输出位置改到 `src/api/generated.ts`（应在 `src/infrastructure/api/generated/`）
- ❌ market-data 领域内手写 REST 封装（必须使用 orval 生成）
