# services/ → orval hooks 全量迁移计划

> **目标**：彻底删除 16 个手写 API Service（保留 `apiClient.ts` 给 `customInstance` 使用），
> 业务代码直接消费 orval 生成的 React Query Hooks。
>
> **架构原则**（用户确认）：
> - ✅ 不写"向后兼容的妥协代码"（不做 service wrapper、if-fallback 之类的）
> - ✅ 一次改到位，每个 service 整段替换
> - ✅ 业务转换逻辑（数据归一化、字段映射、错误处理）抽到 `lib/transforms/`
> - ✅ `customInstance` 继续通过 `apiClient` 实现 `{code, data, message}` 解包（HTTP 层职责）

---

## 1. 现状盘点（Phase 1 完成）

### 1.1 Service 清单（17 个文件）

| 文件 | 类型 | 处置方式 |
|------|------|----------|
| `services/apiClient.ts` | axios + 拦截器 | **保留**（customInstance 依赖） |
| `services/wsService.ts` | WebSocket 类（单例） | **保留**（不是 API service） |
| `services/noteService.ts` | localStorage CRUD | **移至** `lib/storage/noteStorage.ts` |
| `services/announcementService.ts` | 死代码（注释自述） | **直接删除** |
| `services/strategyService.ts` | 混合（静态 + API） | **拆分**：静态 → `lib/strategy/builtin.ts`，API → orval hook |
| `services/klineService.ts` | API + 转换 | **删**：方法 → orval hook，转换 → `lib/transforms/stock.ts` |
| `services/factorService.ts` | API | **删**：方法 → orval hook |
| `services/eventService.ts` | API | **删**：方法 → orval hook |
| `services/financeService.ts` | API | **删**：方法 → orval hook |
| `services/riskService.ts` | API + 转换 | **删**：方法 → orval hook，转换 → `lib/transforms/risk.ts` |
| `services/statsService.ts` | API | **删**：方法 → orval hook |
| `services/tradeService.ts` | API + 转换 | **删**：方法 → orval hook，转换 → `lib/transforms/trade.ts`（已存在） |
| `services/backtestService.ts` | API | **删**：方法 → orval hook |
| `services/alertService.ts` | API | **删**：方法 → orval hook |
| `services/analysisService.ts` | 跨 service 委托 | **删**：6 个 endpoint 各归各位（finance/risk/trade） |
| `services/evaluationService.ts` | API | **删**：方法 → orval hook |
| `services/subscriptionService.ts` | API | **删**：方法 → orval hook |

### 1.2 引用 services/ 的 19 个文件

| 文件 | 引用方式 |
|------|----------|
| `features/backtest/StrategyLab.tsx` | 直接 import |
| `features/trades/hooks/useTrades.ts` | 自定义 hook 包装 |
| `features/finance/hooks/useFinance.ts` | 自定义 hook 包装 |
| `features/risk/hooks/useRisk.ts` | 自定义 hook 包装 |
| `components/layout/LeftPanel.tsx` | 直接 import（klineService） |
| `features/stats/hooks/useFactorStats.ts` | 自定义 hook 包装 |
| `features/stats/components/FactorStatsPanel.tsx` | 直接 import（eventService） |
| `features/event/components/FactorSummaryPanel.tsx` | 待确认 |
| `features/event/components/SignalSubscriptionPanel.tsx` | 待确认 |
| `features/event/hooks/useEventMarkers.ts` | 直接 import（eventService） |
| `components/common/EventTraceDialog.tsx` | 待确认 |
| `features/stockList/StockList.tsx` | 待确认 |
| `components/layout/DataFetchPanel.tsx` | 待确认 |
| `features/holdings/HoldingsList.tsx` | 待确认 |
| `hooks/useMarketSnapshot.ts` | 待确认 |
| `features/note/components/NotePanel.tsx` | 直接 import（noteService） |
| `features/kline/timeshare/TimeShareDataProvider.ts` | 待确认 |
| `features/backtest/hooks/useBacktest.ts` | 自定义 hook 包装 |
| `features/factor/hooks/useFactor.ts` | 自定义 hook 包装 |

### 1.3 7 个自定义 hook（features/hooks/）

| Hook | 依赖 service | 改造方式 |
|------|--------------|----------|
| `useBacktest` | backtestService | 重写：3 个 orval hook |
| `useFactor` | factorService | 重写：5 个 orval hook |
| `useFactorStats` | eventService + evaluationService | 重写：3 个 orval hook |
| `useFinance` | financeService + analysisService | 重写：9 个 orval hook |
| `useRisk` | riskService + analysisService | 重写：6 个 orval hook |
| `useTrades` | tradeService + analysisService | 重写：7 个 orval hook |
| `useEventMarkers` | eventService | 重写：orval hook + 删除动态 import |

### 1.4 orval 生成的 hook 数量

```
GET  : getXxxQuery / useXxxQuery (query)
POST : useXxxPost (mutation)
PUT  : useXxxPut (mutation)
DELETE: useXxxDelete (mutation)
```

按 orval 命名规则：`use<MethodName>Api<PathCamelCase><HttpMethod>`

例：
- `GET /api/kline/{code}` → `useGetApiKlineCodeGet`
- `POST /api/fetch_stock` → `useFetchSingleStockApiFetchStockPost`
- `GET /api/factors/values` → `useGetFactorValuesApiFactorsValuesGet`（query options）

完整 100+ 个 orval hook 已生成（见 `src/api/generated.ts`）。

### 1.5 KLineView 残留问题（上次未完成）

| 行号 | 问题 |
|------|------|
| 13 + 23 | `useQueryClient` 重复 import |
| 13 | `useQuery` import 但未使用 |
| 69 | `klineService.getKLine` 仍调用 |
| 153 | `noteService.getNotes` 仍调用 |
| 327 | `klineService.fetchStockWithOptions` 仍调用 |

---

## 2. 目标架构

```
┌─────────────────────────────────────────────────────────────┐
│  Components (features/*/components/*.tsx)                   │
│  ── 直接 import orval hooks,不再 import services/*          │
│  ── 业务转换用 lib/transforms/ 的纯函数                     │
└─────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────┐
│  features/*/hooks/useXxx.ts                                 │
│  ── 封装 orval hooks + STALE_TIMES + invalidateKeys         │
│  ── 不再 import services/                                   │
└─────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────┐
│  @/api/generated (orval 产物)                               │
│  ── useXxxQuery / useXxxPost / useXxxPut / useXxxDelete    │
│  ── 调用 customInstance                                     │
└─────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────┐
│  customInstance (src/api/customInstance.ts)                 │
│  ── 调用 apiClient                                           │
└─────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────┐
│  apiClient (services/apiClient.ts, 保留)                    │
│  ── axios + 拦截器解包 {code, data, message}                │
└─────────────────────────────────────────────────────────────┘
                        ↓
                  FastAPI 后端
```

---

## 3. 改造顺序（一个一个改，不批量）

### Phase 0：架构骨架（不删任何 service，先建好基础）

| 步骤 | 内容 | 验证 |
|------|------|------|
| 0.1 | 在 `src/lib/transforms/` 下补充 `risk.ts`、`event.ts`（提取 service 中的转换函数） | typecheck |
| 0.2 | 在 `src/lib/storage/noteStorage.ts` 移动 noteService 的 localStorage 逻辑 | typecheck |
| 0.3 | 在 `src/lib/strategy/builtinStrategies.ts` 移动 BUILTIN_STRATEGIES 静态数据 | typecheck |
| 0.4 | 改造 `customInstance.ts`：从动态 import 改为静态 import（性能+可读性） | typecheck |
| 0.5 | （可选）删除 `hooks/useApi.ts` 的 `useApiQuery`/`useApiMutation`，全部切到 orval | typecheck |

### Phase 1：删 announcementService（死代码）

- 删除 `src/services/announcementService.ts`
- 验证：grep 确认无引用

### Phase 2：迁移 klineService

| 步骤 | 内容 |
|------|------|
| 2.1 | 修复 KLineView.tsx 残留 3 处 klineService 调用 |
| 2.2 | 修复 LeftPanel.tsx 的 2 处 klineService 调用 |
| 2.3 | 修复 TimeShareDataProvider.ts（如果用到） |
| 2.4 | 重写 `features/kline/hooks/`（如需要新增） |
| 2.5 | 验证：typecheck + build + smoke test |
| 2.6 | 删除 `services/klineService.ts` |

### Phase 3：迁移 factorService

| 步骤 | 内容 |
|------|------|
| 3.1 | 重写 `features/factor/hooks/useFactor.ts`（5 个 orval hook） |
| 3.2 | 修改引用 useFactor 的组件（搜索 useCalculateFactor、useICAnalysis 等） |
| 3.3 | 验证：typecheck + build |
| 3.4 | 删除 `services/factorService.ts` |

### Phase 4：迁移 eventService

| 步骤 | 内容 |
|------|------|
| 4.1 | 重写 `features/event/hooks/useEventMarkers.ts`（orval listEvents） |
| 4.2 | 重写 `features/event/components/SignalSubscriptionPanel.tsx`（subscriptionService 一并） |
| 4.3 | 重写 `features/event/components/FactorSummaryPanel.tsx` |
| 4.4 | 修改 `components/common/EventTraceDialog.tsx` |
| 4.5 | 修改 `features/stats/components/FactorStatsPanel.tsx` |
| 4.6 | 验证 |
| 4.7 | 删除 `services/eventService.ts` + `services/evaluationService.ts` + `services/subscriptionService.ts` |

### Phase 5：迁移 factor-stats（useFactorStats）

- 替换 useFactorStats 内部 3 个 service 调用
- 验证
- （eventService 在 Phase 4 已删）

### Phase 6：迁移 statsService（已完成 2026-06-15）

**结论**：无 UI 组件调用 `statsService`，直接删除即可。10 个后端 stats 端点的 orval hook 已生成但暂未接入（仅预留）。

**处置**：
- 删除 `services/statsService.ts`（无引用）
- 保留 `types/stats.ts`（`useStatsOverlayStore` 仍依赖 `SupportResistanceStats` 业务类型）

**附带修复**（与 statsService 无关、但阻塞 typecheck）：
- `lib/transforms/event.ts::unwrap()` 放宽签名 `unwrap<T>(resp: unknown)`，兼容 orval `{data: unknown, status, headers}` response
- `lib/transforms/event.ts::buildEvaluationMatrix()` 改用 `st.sub_type` 兜底 name_zh（后端 subtypes 行不含 name_zh）
- `features/stats/components/FactorStatsPanel.tsx` 删除对 `eventService` 的 import 与 `.listEvents()` 调用，改用 `useFactorStats` 已加载的 recent 缓存

**验证**：
- `npm run typecheck` ✅ 0 错误
- `npm run build` ✅ 通过

**未触达的 10 个 orval hook**（暂无 UI 需求）：
```
useGetStockStatsApiStatsCodeGet
useGetIntradayStatsApiStatsCodeIntradayGet
useGetCustomStatsApiStatsCodeCustomPost
useGetGranularityStatsApiStatsCodeGranularityGet
useGetAnnotationsApiAnnotationsCodeGet / useAddAnnotationApiAnnotationsCodePost / useDeleteAnnotationApiAnnotationsCodeAnnIdDelete
useGetSupportResistanceApiStatsCodeSupportResistanceGet
useGetVolumeSpikeBacktestApiStatsCodeVolumeSpikeBacktestGet
useGetIntradayLayeredStatsApiStatsCodeIntradayLayeredGet
useClearStatsApiStatsCodeClearDelete / useRecalculateStatsApiStatsCodeRecalculatePost
useGetDataSummaryApiDataSummaryGet
```

### Phase 7：迁移 riskService（已完成 2026-06-15）

**处置**：
- 创建 `lib/transforms/risk.ts`（`transformRiskConfig` + `toBackendFormat`，扁平/嵌套字段映射、百分比小数/百分数转换）
- 重写 `features/risk/hooks/useRisk.ts`：6 个 orval hook + transform，删除 `useApiQuery`/`useApiMutation` 包装
- 删除 `services/riskService.ts`

**关键决策**：
- 6 个 orval hook 包装函数签名与原 useApi 接口对齐（data、isLoading、isSuccess、isError、refetch、mutate、mutateAsync、isPending）以兼容调用方
- mutation 通过 `useQueryClient.invalidateQueries(['getConfigApiRiskConfigGet'])` 触发刷新

**验证**：
- `npm run typecheck` ✅ 0 错误
- `npm run build` ✅ 通过

### Phase 8：迁移 financeService + 拆分 analysisService（已完成 2026-06-15）

**处置**：
- 重写 `features/finance/hooks/useFinance.ts`：9 个 orval hook（income/balance/cashflow/profile/overview/sync/metrics/trend/peer-comparison）
- 删除 `services/financeService.ts` + `services/analysisService.ts`
- `unwrap<T>(resp: unknown)` 兼容 orval 生成的 response 类型

**关键修复**：
- `useGetProfileApiFinanceCodeProfileGet` 是**双参数** `(code, options)`，其他是三参数 `(code, params, options)`，按 orval 实际签名调用
- `useSyncFinancialsApiFinanceCodeSyncPost` mutation 接受 `{ code: string }` 而非裸字符串
- mutation onSuccess 主动 `invalidateQueries` 刷新所有 finance 相关查询

### Phase 9：迁移 tradeService（已完成 2026-06-15）

**处置**：
- 扩展 `lib/transforms/trade.ts`：新增 `buildTradesQueryParams`、`transformTrades`、`transformTradeSummary`、`transformHoldings`、`transformTradePerformance`、`transformMonthlyPnl`
- 重写 `features/trades/hooks/useTrades.ts`：7 个 orval hook（list/summary/holdings/kline_markers/sync/performance/monthly_pnl）
- 删除 `services/tradeService.ts`

**关键修复**：
- 移除了 `useApiQuery`/`useApiMutation` 包装层
- `useTradesPerformanceApiTradesPerformanceGet` / `useTradesMonthlyPnlApiTradesMonthlyPnlGet` 的命名（orval 用 operationId 前缀）
- 业务转换（中文 business_type 推断、by_type 聚合、holdings 字段归一化）已迁出到 `lib/transforms/trade.ts`

**验证**：
- `npm run typecheck` ✅ 0 错误（注意 tsc 增量缓存，清 `*.tsbuildinfo` 后再跑）
- `npm run build` ✅ 通过

### Phase 10：迁移 backtestService + useAlert hook + SignalAlertPanel

### Phase 11：处理 noteService + strategyService

- noteService → 已经在 Phase 0.2 移至 `lib/storage/noteStorage.ts`
- strategyService：fetchStrategies 用静态 BUILTIN，fetchStrategyAnalysis 用 orval
- 删除 services

### Phase 12：最终验证

```bash
cd backend/web/frontend
grep -r "from '@/services/" src/  # 应该只剩 apiClient.ts 引用
grep -r "from '../../services/" src/  # 应该只剩 apiClient.ts 引用
npm run typecheck  # 必须通过
npm run build      # 必须通过
# 启动前端，冒烟测试核心功能
```

---

## 4. 关键设计决策

### 4.1 customInstance 不删除

`customInstance` 仍然是 orval 体系下的"标准 mutator"——
所有 orval hook 通过它发请求。
它内部调用 `apiClient` 实现 `{code, data, message}` 解包是 HTTP 层的职责，**不是妥协**。

### 4.2 useApiQuery / useApiMutation 的命运

orval 生成的 hook 直接是 `useQuery` / `useMutation`，
不再需要 `useApi` 的薄包装层。
但 `useApi` 中 `invalidateKeys` 的便利需要手动搬到 onSuccess。

### 4.3 业务转换逻辑的去向

| 转换函数 | 原位置 | 新位置 |
|----------|--------|--------|
| `transformStocks` | klineService.ts | `lib/transforms/stock.ts` ✓ 已存在 |
| `transformSearchResults` | klineService.ts | `lib/transforms/stock.ts` ✓ 已存在 |
| `inferDirection` / `inferCategory` / `normaliseTrade` | tradeService.ts | `lib/transforms/trade.ts` ✓ 已存在 |
| `toDateParam` | tradeService.ts | `lib/transforms/trade.ts` ✓ 已存在 |
| `transformRiskConfig` / `toBackendFormat` | riskService.ts | `lib/transforms/risk.ts` 新建 |
| `extractMarket` | klineService.ts + stock.ts | `lib/transforms/stock.ts` ✓ 已存在 |

### 4.4 死代码 / 静态数据去向

| 内容 | 原位置 | 新位置 |
|------|--------|--------|
| BUILTIN_STRATEGIES | strategyService.ts | `lib/strategy/builtinStrategies.ts` 新建 |
| 公告 dead code | announcementService.ts | 直接删除 |
| localStorage CRUD | noteService.ts | `lib/storage/noteStorage.ts` 新建 |

### 4.5 错误处理

或val hook 的 `isError` / `error` 直接来自 React Query，
业务代码从 `if (err.isApiError) ...` 改为：
```typescript
const { data, isError, error } = useXxx();
if (isError) console.warn(error.message);
```

---

## 5. 验证清单

每个 service 迁移完成后必须通过：

- [ ] `npx tsc --noEmit`（或 `npm run typecheck`）无错误
- [ ] 浏览器开发者工具 Network 面板：相关请求成功（200）
- [ ] 浏览器开发者工具 Console：无报错
- [ ] 关键功能冒烟：
  - [ ] 选股 + 加载 K线
  - [ ] 拉取指标
  - [ ] 因子计算
  - [ ] 风险配置
  - [ ] 交易记录
  - [ ] 财务数据

---

## 6. 风险与回退

- **风险**：orval hook 的参数名（camelCase）与 service 参数名（snake_case）不一致
  - **缓解**：orval 自动从 OpenAPI 生成 TypeScript 类型，IDE 会自动提示
  - **回退**：用 `as any` 临时绕过，立刻补全类型

- **风险**：删除 service 后某处漏改
  - **缓解**：删除前先 grep 确认所有引用
  - **回退**：从 git 恢复

- **风险**：transform 函数的 import 路径错误
  - **缓解**：先建 transforms，再删 service
