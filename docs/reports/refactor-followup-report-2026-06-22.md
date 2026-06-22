# 重构后续：I-前缀规范、git commit 评估与 K线面板最佳实践调研

## 1. I-前缀问题修复与规范固化

### 1.1 问题定位

`arch-audit` 扫描发现唯一残留的 I-前缀接口：

```text
backend/domains/strategy/signal_combination.py:409:class ISignalRuleRepository(Protocol):
```

### 1.2 修复内容

将 `ISignalRuleRepository` 重命名为 `SignalRuleRepository`，并同步更新所有引用：

- `backend/domains/strategy/signal_combination.py` — 接口定义
- `backend/applications/signal/services.py` — 导入与类型注解
- `backend/infrastructure/signal/repositories.py` — 实现类继承

### 1.3 规范固化

已更新以下规则和技能，确保后续开发统一遵循 Protocol 无 I 前缀规范：

#### `.trae/rules/01-backend.md`

- 在"依赖注入：Depends + Protocol"章节的命名约定中保留原有说明。
- 在"静态扫描（arch-audit 自动执行）"中新增检查命令：
  ```bash
  grep -rn "class I[A-Z]" backend/domains/ --include="*.py"     # 期望 0 行（Protocol 去 I 前缀）
  ```
- 在"后端严禁清单"中新增：
  ```text
  - ❌ Protocol 接口使用 `I` 前缀（例：用 `MarketDataRepository` 而非 `IMarketDataRepository`）
  ```

#### `.trae/skills/arch-audit/SKILL.md`

- description 从"11 条架构硬约束"改为"12 条架构硬约束"。
- 标题从"11 条硬约束"改为"12 条硬约束"。
- 输出示例中 PASS/FAIL 计数从 `9/11` 调整为 `10/12`。
- 进化章节中"改 11 条"改为"改 12 条"。
- 第 12 条约束（领域接口用 Protocol + 无 I 前缀）已存在，无需改动。

### 1.4 验证结果

运行 `arch-audit`：

```text
[arch-audit] 2026-06-22 21:50
PASS: 12/12  FAIL: 0/12
```

12 条硬约束全部通过。

## 2. git commit `548243b2` 评估

### 2.1 commit 概述

该 commit 已完成大量与本次任务相关的工作：

- **实时行情全链路**：后端新增 `realtime/` 基础设施、`broadcasters`、管理 API；前端新增 `useRealtimeQuote` hook、实时行情 API、K线实时更新。
- **全领域 Protocol 迁移**：移除 ABC 依赖和 I 前缀。
- **arch-audit 升级**：新增第 12 条硬约束（Protocol + 无 I 前缀）。
- **新增 skill**：`futu-realtime-push-test`（开盘前富途实时订阅全栈验证）。
- **规则更新**：`01-backend.md` 已增加 Protocol 命名约定说明。

### 2.2 与本次任务的差异

本次任务发现并补充了 commit `548243b2` 遗漏的一处 I-前缀：`ISignalRuleRepository`。

原因分析：该 commit 虽然完成了大部分领域接口的 Protocol 迁移，但 `signal_combination.py` 中的 `ISignalRuleRepository` 被遗漏，导致 `arch-audit` 第 12 条约束仍有一个 FAIL。本次已修复。

### 2.3 规则/技能是否需要进一步更新

- `arch-audit` skill 的扫描逻辑已经正确，无需改动。
- `01-backend.md` 已在 commit 中新增命名约定，本次补充了严禁清单和静态扫描命令，使其更具可执行性。
- `futu-realtime-push-test` skill 与本次任务无关，保持原样。

结论：**无需为该 commit 额外新增规则或 skill，只需确保 I-前缀残留问题已修复即可。**

## 3. 前端 TW5（TradingView Lightweight Charts v5）K线渲染调研

### 3.1 技术栈确认

```json
"lightweight-charts": "^5.0.0"
```

项目使用的是 **TradingView Lightweight Charts v5**（以下简称 TW5 / LWC v5）。

### 3.2 当前实现架构

前端 K线面板采用清晰的分层架构：

```
KLineChartContainer.tsx   # Container：桥接 store / query / ws → props
        ↓
KLineChartEngine.tsx      # Engine：纯渲染内核（store-agnostic）
        ↓
ChartCore / MainSeriesManager / VolumeManager
/ OverlayManager / MarkerManager / CrosshairManager
```

该分层符合 DDD 在前端的映射：

- **Presentation**：`KLineChartContainer` 处理路由/页面级状态、API 调用、WebSocket 订阅。
- **Application**：`useKLineQuery`、`useViewportExpansion`、`useRealtimeQuote` 等 hook 编排数据流。
- **Domain**：`MarkerProvider` 接口由各领域（factor/strategy/portfolio/...）实现，领域逻辑封装在各自 domain 中。
- **Infrastructure**：`klineApi.ts` 封装 HTTP 调用，`wsService.ts` 封装 WebSocket。

### 3.3 TW5 用法评估

#### ✅ 符合最佳实践的部分

| 实践 | 当前实现 | 评价 |
|---|---|---|
| 实时更新用 `series.update()` 而非 `setData()` | `MainSeriesManager.updateRealtimeBar()` 使用 `series.update()` | ✅ 符合官方推荐 |
| 切换图表类型时复用 chart 实例 | `MainSeriesManager` 仅在 adapter 变化时重建 series | ✅ 性能友好 |
| 使用 v5 `createSeriesMarkers` | `MarkerManager` 使用 `createSeriesMarkers` | ✅ 避免使用已废弃的 `series.setMarkers()` |
| 按需提供 viewport 扩容 | `useViewportExpansion` 监听 logical range，按需加载更早/更新数据 | ✅ 减少初始数据量 |
| 响应式主题/市场配置 | 通过 `applyOptions` 增量更新颜色和网格 | ✅ 避免重建 chart |
| Manager 模式封装 | 将 series、volume、overlay、marker、crosshair 拆分为独立 Manager | ✅ 职责清晰，易于测试 |

#### ⚠️ 需要关注的问题

| 问题 | 位置 | 影响 | 建议 |
|---|---|---|---|
| `MarkerManager.findProviderByMarker` 实现不正确 | `MarkerManager.ts:121-125` | 同 time marker 的 priority 排序可能不准确 | 让 marker 携带 providerId，或按 provider 分组合并时记录来源 |
| `KLineChartEngine` 中 `clampVisibleRange` 使用类型断言 `as LogicalRange` | `KLineChartEngine.tsx:55` | 类型安全性降低 | 构造符合 `LogicalRange` 接口的对象，避免 `as` |
| `useViewportExpansion` 中对时间做字符串 `localeCompare` 排序 | `useViewportExpansion.ts:249-255` | 时间字符串排序在跨格式时可能出错 | 统一转换为 timestamp 数字后排序 |
| 实时 tick 合并逻辑在前端 container 层 | `KLineChartContainer.tsx:258-263` | 实时 K线合成属于领域逻辑，分散在 UI 层 | 抽象为 `market-data` domain 的 `RealtimeTickAggregator` |

### 3.4 API 调用规范评估

#### ✅ 符合规范的部分

- 所有后端路由使用 `/api/v1/` 前缀，由 `main.py` 统一挂载。
- 错误响应使用 `{code, data, message}` 统一格式，通过 `api_utils.py` 的 `api_success` / `api_error` 封装。
- `klineApi.ts` 使用 `@shared/services/apiClient`，自动解包 `data` 字段。
- 后端 `market_data.py` 中所有路由均通过 `Depends()` 注入应用服务/仓储，符合 DDD 依赖倒置。

#### ❌ 不符合"orval 单一真相源"的问题

当前 `frontend/src/domains/market-data/services/klineApi.ts` 是手写封装，没有使用 orval 生成的 hooks。

验证：

```bash
python .trae/skills/openapi-sync/scripts/check_drift.py
```

输出：

```text
[WARN] C. 20 hooks 未被引用（保留）
       - useGetKlineApiV1MarketDataKlineGet
       - useGetKlineUnifiedApiV1MarketDataKlineUnifiedGet
       ...
```

**影响**：

1. 后端 schema 变更后，前端类型无法自动同步。
2. 手写 `klineApi.ts` 中的 `GetKLineResponse`、`KLineDataPoint` 等类型与 orval 生成类型可能分叉。
3. 违反 `03-api-contract.md` 中"orval 单一真相源"的约束。

**建议**：逐步将 `market-data` 领域的 API 调用迁移到 orval 生成的 hooks。可以按以下优先级：

1. `GET /api/v1/market-data/kline` → `useGetKlineApiV1MarketDataKlineGet`
2. `GET /api/v1/market-data/kline/unified` → `useGetKlineUnifiedApiV1MarketDataKlineUnifiedGet`
3. `POST /api/v1/market-data/realtime/subscribe` → `usePostRealtimeSubscribeApiV1MarketDataRealtimeSubscribePost`
4. `POST /api/v1/market-data/realtime/unsubscribe` → `usePostRealtimeUnsubscribeApiV1MarketDataRealtimeUnsubscribePost`
5. `GET /api/v1/market-data/realtime/subscription` → `useGetRealtimeSubscriptionApiV1MarketDataRealtimeSubscriptionGet`

迁移后，删除 `klineApi.ts` 中对应的手写方法，并在 `03-api-contract.md` 的严禁清单中新增：

```text
- ❌ market-data 领域内手写 REST 封装（必须使用 orval 生成）
```

### 3.5 DDD 全流程评估

#### 数据流

```
用户切换股票/周期
    ↓
KLineChartContainer 调用 useKLineQuery
    ↓
useKLineQuery → klineApi.getKLine → apiClient → GET /api/v1/market-data/kline
    ↓
presentation/main.py → market_data router
    ↓
get_unified_kline_service (Depends) → UnifiedKLineService
    ↓
applications/market_data/unified_service.py
    ↓
infrastructure/market_data/futu_repository.py / repositories.py
    ↓
SQLite / FutuAPI
```

#### 评估

| 层面 | 评价 | 说明 |
|---|---|---|
| 后端 Presentation | ✅ 规范 | 全部使用 Depends 注入，统一响应格式 |
| 后端 Application | ✅ 规范 | `UnifiedKLineService` 负责编排，不跨领域直接调用 |
| 后端 Domain | ✅ 规范 | 领域实体、仓储 Protocol 定义清晰 |
| 后端 Infrastructure | ✅ 规范 | SQLite、FutuAPI 实现隔离在 infrastructure |
| 前端 Container | ✅ 规范 | `KLineChartContainer` 负责编排 |
| 前端 Application | ⚠️ 待改进 | `klineApi.ts` 手写，未使用 orval 生成类型 |
| 前端 Domain | ⚠️ 待改进 | 实时 tick 合并在 UI 层，可下沉到 domain |
| 前端 Infrastructure | ✅ 规范 | `apiClient`、`wsService` 封装良好 |

## 4. 优化建议汇总

### 4.1 高优先级

1. **前端 API 迁移到 orval 生成**
   - 目标：`frontend/src/domains/market-data/services/klineApi.ts`
   - 行动：用 orval 生成的 hooks 替换手写 API 调用，删除重复类型定义。
   - 验收：`openapi-sync` 中 market-data 相关 hook 不再出现在"未被引用"列表。

2. **修复 `MarkerManager.findProviderByMarker`**
   - 目标：`frontend/src/domains/market-data/engine/core/MarkerManager.ts`
   - 行动：让 marker 携带 providerId，排序时直接读取。
   - 验收：同 time 的 marker 按 provider priority 正确排序。

3. **实时 tick 合并下沉到 domain**
   - 目标：新建 `frontend/src/domains/market-data/services/realtimeTickAggregator.ts`
   - 行动：将 `mergeRealtimeTick` 逻辑封装为领域服务，容器只负责调用。
   - 验收：`KLineChartContainer` 中不再直接操作 tick → bar 的合并逻辑。

### 4.2 中优先级

4. **启用 LWC v5.1+ 的 `enableConflation`**
   - 目标：`ChartCore.ts` 或 `MainSeriesManager.ts`
   - 行动：在大数据集（如分钟线多年数据）下启用 data conflation，提升缩放性能。
   - 参考：[TradingView Lightweight Charts 5.1 Release Notes](https://tradingview.github.io/lightweight-charts/docs/5.1/release-notes)

5. **统一时间排序逻辑**
   - 目标：`useViewportExpansion.ts`
   - 行动：`mergeKLineData` 中统一将 `time_key` 转为 UTC timestamp 数字后排序。
   - 验收：不同格式时间字符串合并排序正确。

6. **后端 `market_data.py` 拆分**
   - 目标：`backend/presentation/api/v1/market_data.py`
   - 行动：按功能拆分为 `kline.py`、`realtime.py`、`snapshot.py` 等子 router。
   - 验收：单个文件行数控制在 300 行以内。

### 4.3 低优先级

7. **增加 K线面板 E2E 测试**
   - 使用 Playwright 覆盖：切换股票、切换周期、实时更新、viewport 扩容。

8. **前端类型一致性自动化**
   - 在 CI 中固定运行 `openapi-sync` 和 `consistency-check`，阻塞不一致的 PR。

## 5. 验证命令清单

```bash
# 1. 架构合规
python .trae/skills/arch-audit/scripts/scan.py

# 2. 前后端类型一致性
python .trae/skills/consistency-check/scripts/check.py --json

# 3. OpenAPI 与 orval 同步
python .trae/skills/openapi-sync/scripts/check_drift.py

# 4. 后端测试
python -m pytest backend/tests/ --ignore=backend/tests/test_kline_limit_score_window.py

# 5. 前端类型检查
cd frontend && pnpm exec tsc --noEmit
```

## 6. 结论

- I-前缀问题已修复，`arch-audit` 12/12 通过。
- 规则和技能已更新，Protocol 无 I 前缀规范已固化。
- commit `548243b2` 已覆盖大部分工作，仅遗漏 `ISignalRuleRepository`，已补齐。
- 前端 TW5 用法整体符合最佳实践，但存在"手写 API 未使用 orval"和"部分领域逻辑可下沉"两个主要优化点。
- 建议按高→中→低优先级逐步实施优化，以提升 DDD 一致性和长期可维护性。
