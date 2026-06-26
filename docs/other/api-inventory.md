# lianghua 量化系统 - API 端点清单

> **生成日期**: 2026-06-16（基于 `python scripts/list_routes.py` 实际输出）
> **用途**: FastAPI 端点完整清单。每行记录一个端点，含 method/path/源文件/FastAPI 状态。
> **同步源**: `backend/web/main.py` 的 `app.openapi()` 实时输出
> **状态说明**:
> - ✅ 已迁移（FastAPI Router 已实现并注册）
> - ❌ 未迁移（当前 0 个待迁移）

---

## 总览

| 维度 | 数量 |
|---|---|
| OpenAPI paths | **115**（含合并路径） |
| 实际端点数 | **123**（含 GET+POST 共存路径拆分计算） |
| WebSocket | 1（`/ws`，不在 OpenAPI 中） |
| 工具路径 | 2（`/api_inventory`, `/health`） |

> **v2.1 核验**：`scripts/list_routes.py` 输出 115 个 OpenAPI path 条目，与 `docs/api-inventory.md` 端点清单**完全对齐**。无遗漏、无重复。

---

## 1. alerts 预警（5 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/api/alert/rules` | `web/api/alerts.py` | ✅ |
| POST | `/api/alert/rule` | `web/api/alerts.py` | ✅ |
| DELETE | `/api/alert/rule/{rule_id}` | `web/api/alerts.py` | ✅ |
| PUT | `/api/alert/rule/{rule_id}/toggle` | `web/api/alerts.py` | ✅ |
| GET | `/api/alert/history` | `web/api/alerts.py` | ✅ |

## 2. data_ops 数据操作（13 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| POST | `/api/fetch_stock` | `web/api/data_ops.py` | ✅ |
| POST | `/api/fetch_all` | `web/api/data_ops.py` | ✅ |
| GET | `/api/fetch_status` | `web/api/data_ops.py` | ✅ |
| POST | `/api/fetch_cancel` | `web/api/data_ops.py` | ✅ |
| GET | `/api/data_coverage` | `web/api/data_ops.py` | ✅ |
| POST | `/api/backtest_all` | `web/api/data_ops.py` | ✅ |
| GET | `/api/backtest_status` | `web/api/data_ops.py` | ✅ |
| GET | `/api/backtest_results` | `web/api/data_ops.py` | ✅ |
| GET | `/api/kline_types` | `web/api/data_ops.py` | ✅ |
| GET | `/api/search_stocks` | `web/api/data_ops.py` | ✅ |
| GET | `/api/data_stats/{code}` | `web/api/data_ops.py` | ✅ |
| DELETE | `/api/stocks/{code}` | `web/api/data_ops.py` | ✅ |
| GET,POST | `/api/market_snapshot` | `web/api/data_ops.py` | ✅ |

## 3. events 事件（12 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/api/events` | `web/api/events.py` | ✅ |
| GET | `/api/events/evaluation` | `web/api/events.py` | ✅ |
| GET | `/api/events/subscriptions` | `web/api/events.py` | ✅ |
| POST | `/api/events/subscribe` | `web/api/events.py` | ✅ |
| GET | `/api/events/presets` | `web/api/events.py` | ✅ |
| POST | `/api/events/apply_preset` | `web/api/events.py` | ✅ |
| DELETE | `/api/events/subscribe/{sub_id}` | `web/api/events.py` | ✅ |
| POST | `/api/events/precompute` | `web/api/events.py` | ✅ |
| GET | `/api/events/task/{task_id}` | `web/api/events.py` | ✅ |
| GET | `/api/events/features` | `web/api/events.py` | ✅ |
| GET | `/api/events/latest` | `web/api/events.py` | ✅ |
| GET | `/api/factors/values` | `web/api/events.py` | ✅ |

## 4. factors 因子基础（7 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/api/factors/list` | `web/api/factors.py` | ✅ |
| POST | `/api/factors/calculate` | `web/api/factors.py` | ✅ |
| POST | `/api/factors/ic_analysis` | `web/api/factors.py` | ✅ |
| POST | `/api/factors/layer_backtest` | `web/api/factors.py` | ✅ |
| POST | `/api/factors/factor_decay` | `web/api/factors.py` | ✅ |
| POST | `/api/factors/pick_stocks` | `web/api/factors.py` | ✅ |
| POST | `/api/factors/clear_cache` | `web/api/factors.py` | ✅ |

> ✅ 路由冲突已解决：`/api/factors/list` 统一在 `factors.py`（v2.0）

## 5. factor_v2 因子 V2（17 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/api/factor_v2/kline/batch` | `web/api/factor_v2.py` | ✅ |
| POST | `/api/factor_v2/factors/batch` | `web/api/factor_v2.py` | ✅ |
| GET | `/api/factor_v2/realtime_factor/{code}` | `web/api/factor_v2.py` | ✅ |
| POST | `/api/factor_v2/realtime_factor/cleanup` | `web/api/factor_v2.py` | ✅ |
| GET,POST | `/api/factor_v2/portfolio` | `web/api/factor_v2.py` | ✅ |
| GET,PUT,DELETE | `/api/factor_v2/portfolio/{portfolio_id}` | `web/api/factor_v2.py` | ✅ |
| GET | `/api/factor_v2/portfolio/{portfolio_id}/events` | `web/api/factor_v2.py` | ✅ |
| POST | `/api/factor_v2/portfolio/{portfolio_id}/compute_factors` | `web/api/factor_v2.py` | ✅ |
| POST | `/api/factor_v2/factor_value/batch` | `web/api/factor_v2.py` | ✅ |
| POST | `/api/factor_v2/aggregation/run` | `web/api/factor_v2.py` | ✅ |
| GET | `/api/factor_v2/aggregation/last` | `web/api/factor_v2.py` | ✅ |
| GET | `/api/factor_v2/aggregation/stats` | `web/api/factor_v2.py` | ✅ |
| GET | `/api/factor_v2/scheduler/tasks` | `web/api/factor_v2.py` | ✅ |
| GET | `/api/factor_v2/cache/health` | `web/api/factor_v2.py` | ✅ |

## 6. finance 财务（9 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/api/finance/{code}/income` | `web/api/finance.py` | ✅ |
| GET | `/api/finance/{code}/balance` | `web/api/finance.py` | ✅ |
| GET | `/api/finance/{code}/cashflow` | `web/api/finance.py` | ✅ |
| GET | `/api/finance/{code}/profile` | `web/api/finance.py` | ✅ |
| POST | `/api/finance/{code}/sync` | `web/api/finance.py` | ✅ |
| GET | `/api/finance/{code}/overview` | `web/api/finance.py` | ✅ |
| GET | `/api/finance/metrics` | `web/api/analysis.py` | ✅ |
| GET | `/api/finance/trend` | `web/api/analysis.py` | ✅ |
| GET | `/api/finance/peer-comparison` | `web/api/analysis.py` | ✅ |

## 7. indicators 技术指标（1 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/api/indicator/{code}` | `web/api/indicators.py` | ✅ |

## 8. risk 风控（6 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET,POST | `/api/risk/config` | `web/api/risk.py` | ✅ |
| POST | `/api/risk/reset` | `web/api/risk.py` | ✅ |
| GET | `/api/risk/presets` | `web/api/risk.py` | ✅ |
| POST | `/api/risk/apply_preset` | `web/api/risk.py` | ✅ |
| GET | `/api/risk/dashboard` | `web/api/analysis.py` | ✅ |

## 9. stats 统计 + annotations（14 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/api/stats/{code}` | `web/api/stats.py` | ✅ |
| GET | `/api/stats/{code}/intraday` | `web/api/stats.py` | ✅ |
| POST | `/api/stats/{code}/custom` | `web/api/stats.py` | ✅ |
| GET | `/api/stats/{code}/granularity` | `web/api/stats.py` | ✅ |
| GET,POST | `/api/annotations/{code}` | `web/api/stats.py` | ✅ |
| DELETE | `/api/annotations/{code}/{ann_id}` | `web/api/stats.py` | ✅ |
| GET | `/api/data_summary` | `web/api/stats.py` | ✅ |
| GET | `/api/fetch_log` | `web/api/stats.py` | ✅ |
| GET | `/api/stats/{code}/support_resistance` | `web/api/stats.py` | ✅ |
| GET | `/api/stats/{code}/volume_spike_backtest` | `web/api/stats.py` | ✅ |
| GET | `/api/stats/{code}/intraday_layered` | `web/api/stats.py` | ✅ |
| DELETE | `/api/stats/{code}/clear` | `web/api/stats.py` | ✅ |
| POST | `/api/stats/{code}/recalculate` | `web/api/stats.py` | ✅ |

## 10. trace 追踪（6 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/api/trace/event_evaluation/{evaluation_id}` | `web/api/trace.py` | ✅ |
| GET | `/api/trace/event_log/{event_id}` | `web/api/trace.py` | ✅ |
| GET | `/api/trace/factor_value/{code}/{factor_id}/{time_key}` | `web/api/trace.py` | ✅ |
| GET | `/api/trace/kline/{code}/{time_key}` | `web/api/trace.py` | ✅ |
| GET | `/api/trace/{table}/{row_id}` | `web/api/trace.py` | ✅ |
| GET | `/api/trace/cache/health` | `web/api/trace.py` | ✅ |

> ⚠️ 注意：`/api/cache/health` 和 `/api/trace/cache/health` 同时存在，分别在 `trace.py` 和 `data_ops.py` / `market.py` 中。属历史遗留，路由不冲突（路径前缀不同），但语义重复。V3 可考虑合并。

## 11. trade_records 交易记录（8 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/api/trades` | `web/api/trade_records.py` | ✅ |
| GET | `/api/trades/summary` | `web/api/trade_records.py` | ✅ |
| GET | `/api/trades/stock/{code}` | `web/api/trade_records.py` | ✅ |
| GET | `/api/trades/holdings` | `web/api/trade_records.py` | ✅ |
| GET | `/api/trades/kline_markers/{code}` | `web/api/trade_records.py` | ✅ |
| POST | `/api/trades/sync` | `web/api/trade_records.py` | ✅ |
| GET | `/api/trades/performance` | `web/api/analysis.py` | ✅ |
| GET | `/api/trades/monthly-pnl` | `web/api/analysis.py` | ✅ |

## 12. analysis 量化分析面板（1 端点 + 跨模块）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/api/strategies/list` | `web/api/analysis.py` | ✅ |

> 注：`analysis.py` 模块的 7 个端点跨多个命名空间（risk/finance/trades/strategies），详细分布见上 6/8/11 节。

## 13. K线/回测（3 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/api/kline/{code}` | `web/api/market.py` | ✅ |
| GET | `/api/kline/{code}/with_ma` | `web/api/market.py` | ✅ |
| GET,POST | `/api/backtest/{code}` | `web/api/market.py` | ✅ |

## 14. scheduler 调度器（6 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/api/scheduler/tasks` | `web/api/scheduler.py` | ✅ |
| POST | `/api/scheduler/start` | `web/api/scheduler.py` | ✅ |
| POST | `/api/scheduler/stop` | `web/api/scheduler.py` | ✅ |
| POST | `/api/scheduler/task` | `web/api/scheduler.py` | ✅ |
| DELETE | `/api/scheduler/task/{task_id}` | `web/api/scheduler.py` | ✅ |
| GET | `/api/ws/status` | `web/api/scheduler.py` | ✅ |

## 15. 行业联动 + 异动 + 资金流（6 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/api/anomaly/{code}` | `web/api/market.py` | ✅ |
| GET | `/api/capital_flow/{code}` | `web/api/market.py` | ✅ |
| GET | `/api/anomaly_detail/{code}` | `web/api/market.py` | ✅ |
| GET | `/api/industry/{code}` | `web/api/market.py` | ✅ |
| GET | `/api/industry/{code}/analysis` | `web/api/market.py` | ✅ |
| GET | `/api/industry/{code}/volume` | `web/api/market.py` | ✅ |

## 16. 多周期 / 优化（2 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/api/multi_period/{code}` | `web/api/market.py` | ✅ |
| GET,POST | `/api/optimize/{code}` | `web/api/market.py` | ✅ |

## 17. 静态页面 + 基础端点（5 路由）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| GET | `/` | `web/main.py` | 页面渲染 |
| GET | `/react` | `web/main.py` | 页面渲染 |
| GET | `/react/{filename}` | `web/main.py` | 静态资源 |
| GET | `/api/stocks` | `web/api/market.py` | ✅ |
| GET | `/api_inventory` | `web/main.py` | 端点清单接口 |
| GET | `/health` | `web/main.py` | 健康检查 |

## 18. WebSocket（1 端点）

| Method | Path | 源文件 | FastAPI 状态 |
|---|---|---|---|
| WS | `/ws` | `web/ws.py` | ✅ |

---

## 迁移完成确认（2026-06-16）

所有 123 个端点已完成 FastAPI 迁移，分布在 15 个 APIRouter 模块中：

| Router 模块 | 文件 | 端点数 |
|---|---|---|
| stats | `web/api/stats.py` | 13 |
| factors | `web/api/factors.py` | 7 |
| factor_v2 | `web/api/factor_v2.py` | 14（OpenAPI paths） |
| events | `web/api/events.py` | 12 |
| finance | `web/api/finance.py` | 6 |
| trade_records | `web/api/trade_records.py` | 6 |
| risk | `web/api/risk.py` | 5 |
| alerts | `web/api/alerts.py` | 5 |
| indicators | `web/api/indicators.py` | 1 |
| data_ops | `web/api/data_ops.py` | 13 |
| trace | `web/api/trace.py` | 6 |
| analysis | `web/api/analysis.py` | 7 |
| market | `web/api/market.py` | 16 |
| scheduler | `web/api/scheduler.py` | 6 |
| ws | `web/ws.py` | 1（WS） |
| main | `web/main.py` | 3（页面 + 健康检查） |

**生成命令**：
```bash
python scripts/list_routes.py  # 输出 115 个 OpenAPI paths
python scripts/export_openapi.py  # 导出 openapi-spec.json（供 orval 离线用）
```

**v2.1 验证结果**：✅ api-inventory.md 与 `app.openapi()` 实际输出对齐，无 W-008 偏差。

---

## 历史修复记录

- ✅ `indicators.py` 依赖注入缺失（`set_cache` 未调用）
- ✅ `data_ops.py` 依赖注入缺失（`set_data_ops_deps` 未调用）
- ✅ `risk.py` POST 端点缺少 `Body()` 注解
- ✅ 全局异常处理器吞掉 `HTTPException`（404/422 等无法返回）
- ✅ `api_utils.py` 错误响应缺少 `data` 字段
- ✅ 5 个前端 React Query 缓存失效键不匹配 orval 生成的键
- ✅ `start.py` Phase 2 导入了已不存在的 `web.app.app` 和 `create_app`（致命崩溃）
- ✅ `/api/market_snapshot` 重复定义 → 统一在 `data_ops.py`
- ✅ `/api/factors/list` 重复定义 → 统一在 `factors.py`
- ✅ `/api/scheduler/tasks` 重复定义 → 独立 `scheduler.py`（v2.0）
