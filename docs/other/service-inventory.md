# lianghua 前端 - Service 清单

> **生成日期**: 2026-06-15
> **用途**: 方案 A 阶段 3 的 Service 迁移源清单
> **服务总数**: 16（不含 apiClient.ts）
> **死代码**: 3 个
> **活跃**: 13 个

---

## 死代码 Service（直接删除）

| Service | 引用方数 | 包含方法 | 备注 |
|---|---|---|---|
| `alertService.ts` | 1（仅自身） | 5 | 之前已被标记为废弃 |
| `announcementService.ts` | 2（自身 + types/announcement.ts） | — | 仅类型引用，无运行调用 |
| `statsService.ts` | 1（仅自身） | — | 完全无外部引用 |

**处理**: 阶段 3b 直接删除 3 个文件。

---

## 活跃 Service（逐个迁移到 orval hook）

| Service | 引用方 | 关联后端模块 | FastAPI 状态 | 迁移优先级 |
|---|---|---|---|---|
| `klineService.ts` | KLineView, LeftPanel, StockList, DataFetchPanel, HoldingsList, useMarketSnapshot, useStocks, TimeShareDataProvider | kline, data_ops, app.py | ✅ | **P0** 高频 |
| `eventService.ts` | useEventStore, useFactorStats, FactorStatsPanel, FactorSummaryPanel, SignalSubscriptionPanel, useEventMarkers, EventTraceDialog | events, factors | ✅ | **P0** 高频 |
| `factorService.ts` | useFactor | factors, factor_v2 | ✅ | **P0** 高频 |
| `evaluationService.ts` | useFactorStats, FactorSummaryPanel, EventTraceDialog | events, trace | ✅ | **P0** 高频 |
| `analysisService.ts` | useTrades, useFinance, tradeService, riskService, financeService, analysisService | analysis, trade, finance, risk | ✅ | **P1** |
| `financeService.ts` | useFinance | finance | ✅ | **P1** |
| `riskService.ts` | useRisk | risk | ✅ | **P1** |
| `tradeService.ts` | useTrades | trade_records | ✅ | **P1** |
| `subscriptionService.ts` | useSubscriptionStore, SignalSubscriptionPanel | events | ✅ | **P2** |
| `noteService.ts` | KLineView, NotePanel | stats (annotations) | ✅ | **P2** |
| `backtestService.ts` | useBacktest | kline (backtest), data_ops | ✅ | **P2** |
| `strategyService.ts` | StrategyLab, types/strategy.ts | analysis | ✅ | **P2** |
| `wsService.ts` | useWebSocket | websocket | ✅ | **P2** |

---

## 引用方详细清单（22 个使用方）

| 文件 | 引用 Service |
|---|---|
| `features/backtest/StrategyLab.tsx` | strategyService |
| `features/trades/hooks/useTrades.ts` | tradeService, analysisService |
| `features/finance/hooks/useFinance.ts` | financeService, analysisService |
| `features/risk/hooks/useRisk.ts` | riskService |
| `features/kline/KLineView.tsx` | klineService, noteService |
| `components/layout/LeftPanel.tsx` | klineService |
| `features/stats/hooks/useFactorStats.ts` | eventService, evaluationService |
| `features/stats/components/FactorStatsPanel.tsx` | eventService |
| `features/event/components/FactorSummaryPanel.tsx` | eventService, evaluationService |
| `features/event/components/SignalSubscriptionPanel.tsx` | eventService, subscriptionService |
| `features/event/hooks/useEventMarkers.ts` | eventService |
| `components/common/EventTraceDialog.tsx` | eventService, evaluationService |
| `hooks/useWebSocket.ts` | wsService |
| `features/stockList/StockList.tsx` | klineService |
| `components/layout/DataFetchPanel.tsx` | klineService |
| `features/holdings/HoldingsList.tsx` | klineService |
| `hooks/useMarketSnapshot.ts` | klineService |
| `features/stockList/useStocks.ts` | klineService |
| `features/note/components/NotePanel.tsx` | noteService |
| `features/kline/timeshare/TimeShareDataProvider.ts` | klineService |
| `features/backtest/hooks/useBacktest.ts` | backtestService |
| `features/factor/hooks/useFactor.ts` | factorService |

---

## 迁移策略

### 阶段 3b：删除 3 个死代码 service
- `alertService.ts`
- `announcementService.ts`
- `statsService.ts`

### 阶段 3c：活跃 service 迁移（按优先级）
**P0 (4 个)** - 一次性迁移
- `klineService`（最常用，9 个引用方）
- `eventService`（事件总线，8 个引用方）
- `factorService` + `evaluationService`（因子分析，5 个引用方）

**P1 (4 个)** - 一次性迁移
- `analysisService`, `financeService`, `riskService`, `tradeService`

**P2 (5 个)** - 一次性迁移
- `subscriptionService`, `noteService`, `backtestService`, `strategyService`, `wsService`

### 迁移方法
1. 对每个 Service：列出其方法及对应后端 endpoint
2. 在生成的 orval `generated.ts` 中找对应 hook
3. 删除手写 Service，改用 hook
4. 更新使用方（如果是直接用 service 改用 hook）
5. 删除 apiClient.ts（如已全部用 orval）

---

## 关联文档
- [api-inventory.md](./api-inventory.md) - 123 个后端 API 端点清单
