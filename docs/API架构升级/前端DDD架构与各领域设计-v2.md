# lianghua 前端 DDD 架构与各领域设计 v2.0

> **文档版本**: v2.0（2026-06-17 发布）
> **基于**: [前端DDD架构与各领域设计-v1.md](./前端DDD架构与各领域设计-v1.md) v1.0 + [08_渲染架构设计_K线中枢版.md](../ui/08_渲染架构设计_K线中枢版.md) + [08_UI线框设计_K线中枢版.md](../ui/08_UI线框设计_K线中枢版.md) + [后端DDD重构迁移计划-v2.md](./后端DDD重构迁移计划-v2.md)
> **创建日期**: 2026-06-17
> **性质**: 前端架构与各领域实现规范（v1.0 的演进版，非替代）
> **v2.0 核心变更**: 引入"K线中枢"业务概念，明确 K 线组件归属、状态分层、跨领域 markers 聚合的 DDD 合规实现

---

## 0. v1.0 → v2.0 变更摘要

| 维度 | v1.0 | v2.0 | 变更原因 |
|---|---|---|---|
| 架构层数 | 4 层（app/domains/shared/infrastructure） | **4 层不变** | 与后端 v2 镜像，K 线中枢是业务概念非架构层 |
| K 线组件归属 | 未明确，散落在 market-data | **拆分**：外壳→shared，业务→market-data | 08 文档提出 KLineSection 8 领域共用，需明确归属 |
| K 线状态管理 | 未明确 | **拆分**：UI 状态→shared/store，业务状态→market-data/store | 08 文档的 useKLineStore 混了 UI 与业务状态 |
| 跨领域 markers 聚合 | §8.2 禁止跨领域直接调用 | **明确 BFF 聚合方案** | 08 文档 MarkerAggregator 跨 5 领域违反 §8.2 |
| 8 领域页面布局 | 各领域自由组织 | **3 类布局分类**（K 线主导/辅助/可选） | 08 文档强制统一上下分割，但 report/risk 不需要 |
| 数据流通道 | 未明确 | **4 通道**（markers/overlayLines/overlayStocks/WebSocket） | 08 文档提出，v2.0 纳入架构规范 |
| K 线中枢概念 | 无 | **§10 新增** | 08 文档提出，v2.0 给出 DDD 合规实现 |

**v2.0 不变项**：8 领域划分、4 层架构、依赖规则、与后端 v2 1:1 镜像、技术栈、目录结构骨架。

---

## 1. 前端 DDD 架构总览（v2.0）

### 1.1 与后端的对称映射（保持 v1.0）

后端 v2 按 DDD 边界上下文拆 **7 个领域**（market_data / factor / strategy / backtest / portfolio / alert / risk 独立），前端**镜像对齐 8 个领域**：

| 前端领域 | 对应后端 | 业务职责 | 1:1 关系 |
|---|---|---|---|
| `domains/market-data/` | `domains/market_data/` | K线展示、实时行情、复权、虚拟K线、多周期、**K线中枢渲染内核** | ✅ 1:1 |
| `domains/factor/` | `domains/factor/` | 因子库浏览、计算、评价、组合 | ✅ 1:1 |
| `domains/strategy/` | `domains/strategy/` | 策略编辑器、信号展示、回测关联 | ✅ 1:1 |
| `domains/backtest/` | `domains/backtest/` | 回测任务、参数优化、结果分析、报告数据 | ✅ 1:1 |
| `domains/portfolio/` | `domains/portfolio/` | 模拟交易、订单、持仓、资金 | ✅ 1:1 |
| `domains/monitor/` | `domains/alert/` | 实时预警、通知订阅 | ✅ 1:1（UX 命名） |
| `domains/report/` | `domains/backtest/report.py` | PnL 报告、HTML 导出 | ✅ 1:1（UX 拆分） |
| `domains/risk/` | `domains/risk/` | 止损止盈、仓位控制、回撤、夏普 | ✅ 1:1 |
| `shared/` | `shared/` | 跨领域共享（HTTP/WS/Theme/State/Types/Utils/**K线外壳组件**） | ✅ 镜像 |
| `infrastructure/` | `infrastructure/` | API 客户端、缓存、监控、BFF、LLM 客户端 | ✅ 镜像 |

### 1.2 8 个领域 → 4 核心 + 4 支撑（保持 v1.0）

```
核心领域（用户主要工作流 4 个）:
  1. market-data  ─ 看数据（K线中枢宿主）
  2. factor       ─ 找信号
  3. strategy     ─ 写规则
  4. backtest     ─ 验证想法

支撑领域（4 个，与后端 v2 完全 1:1）:
  5. portfolio    ─ 模拟下单、持仓、资金
  6. monitor      ─ 实时预警、通知
  7. report       ─ 报告生成、HTML 导出
  8. risk         ─ 风控参数、止损止盈、夏普
```

### 1.3 K 线中枢定位（v2.0 新增）

**K 线中枢是业务概念，不是架构层**：

- ❌ 不新增"K 线中枢 Layer"变成 5 层（破坏与后端 4 层镜像）
- ✅ K 线中枢能力下沉到 `shared/`（外壳）+ `domains/market-data/`（业务）+ 后端 BFF（跨领域聚合）
- ✅ 8 领域通过 `shared/components/kline/KLineSection` 复用 K 线外壳，通过后端 BFF 聚合 markers

---

## 2. 前端四层架构（v2.0 保持 4 层）

```
┌─────────────────────────────────────────────────────────────┐
│  app/                                  表现层 (Application)  │
│  - AppLayout / main.tsx / pages/                            │
│  - 路由（react-router-dom）                                 │
│  - 主题 / 全局错误边界                                      │
└─────────────────────────────────────────────────────────────┘
                          ↓ uses
┌─────────────────────────────────────────────────────────────┐
│  domains/                               业务领域 (8 个)      │
│  market-data / factor / strategy / backtest /               │
│  portfolio / monitor / report / risk                       │
│  每个领域: components / hooks / services / types / utils    │
│  + market-data 额外: engine / adapters / markets (K线内核)  │
└─────────────────────────────────────────────────────────────┘
                          ↓ uses
┌─────────────────────────────────────────────────────────────┐
│  shared/                                共享内核              │
│  - services/ (apiClient / wsService)                        │
│  - store/   (ui / app / notification / klineLayout ★新增)   │
│  - hooks/   (useApi / useWebSocket / useDebounce / ...)     │
│  - types/   (api / errorCodes / common / kline ★新增)       │
│  - utils/   (format / formatters / markerClustering ★新增)  │
│  - theme/   (palette / typography / theme)                  │
│  - config/  (constants / LAYOUT / COLORS)                   │
│  - components/ (ui / quantum / kline ★新增)                  │
└─────────────────────────────────────────────────────────────┘
                          ↓ uses
┌─────────────────────────────────────────────────────────────┐
│  infrastructure/                        基础设施             │
│  - api/         (orval generated + customInstance)          │
│  - cache/       (queryClient + queryKeys ★新增 kline 分层)   │
│  - monitoring/  (OpenTelemetry)                              │
│  - llm/         (Ollama HTTP client, Phase 7)                │
│  - bff/         (BFF 路由 ★v2.0 明确：跨领域 markers 聚合)   │
└─────────────────────────────────────────────────────────────┘
```

**依赖规则**（与 v1.0 一致）：
- app/ → domains/, shared/, infrastructure/
- domains/ → shared/, infrastructure/
- shared/ → infrastructure/
- infrastructure/ → 不依赖其他层（最底层）
- **禁止反向依赖**

---

## 3. 目录结构（v2.0 完整）

```
frontend/
├── src/
│   ├── main.tsx
│   │
│   ├── app/                                 # 表现层
│   │   ├── AppLayout.tsx
│   │   ├── ErrorBoundary.tsx
│   │   ├── pages/                           # 8 领域路由
│   │   └── api/                             # BFF（未来）
│   │
│   ├── domains/                             # 8 个领域
│   │   ├── market-data/                     # ★ K线中枢宿主
│   │   │   ├── adapters/                    # 7 个 ChartTypeAdapter（已有）
│   │   │   ├── components/                  # KLineChartContainer / KLineView / ChartPanel
│   │   │   ├── engine/                      # KLineChartEngine（渲染内核）
│   │   │   ├── hooks/                       # useKLineQuery / useKLineSummary
│   │   │   ├── markets/                     # AShare/HKStock/USStock Config
│   │   │   ├── pages/                       # MarketDataPage
│   │   │   ├── services/                    # klineApi / portfolioApi
│   │   │   ├── store/                       # useWatchlistStore + useKLineDataStore ★新增
│   │   │   ├── types/                       # KLineDataPoint / KLinePeriod / ChartTypeVariant
│   │   │   └── utils/                       # toLwcTime
│   │   │
│   │   ├── factor/
│   │   ├── strategy/
│   │   ├── backtest/
│   │   ├── portfolio/
│   │   ├── monitor/
│   │   ├── report/
│   │   └── risk/
│   │
│   ├── shared/                              # 共享内核
│   │   ├── components/
│   │   │   ├── ui/                          # shadcn/ui（已有）
│   │   │   ├── quantum/                     # 量子视觉（已有）
│   │   │   └── kline/                       # ★ v2.0 新增：K线外壳组件
│   │   │       ├── KLineSection.tsx         # 通用K线区域外壳（8领域共用）
│   │   │       ├── KLineCollapseBar.tsx     # 折叠/展开控制条
│   │   │       ├── KLineToolbar.tsx         # K线工具栏（指标/画线/周期）
│   │   │       ├── MarkerLegend.tsx         # markers图例（按来源筛选）
│   │   │       └── index.ts
│   │   │
│   │   ├── store/
│   │   │   ├── uiStore.ts
│   │   │   ├── useAppStore.ts
│   │   │   ├── useNotificationStore.ts
│   │   │   └── useKLineLayoutStore.ts       # ★ v2.0 新增：K线布局UI状态
│   │   │
│   │   ├── types/
│   │   │   ├── api.ts
│   │   │   ├── common.ts
│   │   │   ├── errorCodes.ts
│   │   │   └── kline.ts                     # ★ v2.0 新增：KLineMarker / OverlayLine
│   │   │
│   │   ├── utils/
│   │   │   ├── format.ts
│   │   │   ├── formatters.ts
│   │   │   ├── cn.ts
│   │   │   └── markerClustering.ts          # ★ v2.0 新增：markers聚类/分片
│   │   │
│   │   ├── hooks/                           # 已有 + useKLineMarkers ★新增
│   │   ├── services/                        # apiClient / wsService
│   │   ├── theme/                           # palette / typography / theme
│   │   ├── config/                          # constants / domainNav
│   │   └── styles/                          # theme.css
│   │
│   └── infrastructure/
│       ├── api/
│       │   ├── customInstance.ts
│       │   └── generated/                   # orval 产物
│       ├── cache/
│       │   ├── queryClient.ts
│       │   └── queryKeys.ts                 # ★ v2.0 新增：kline 分层 Query Keys
│       ├── monitoring/                      # OpenTelemetry（待补）
│       ├── llm/                             # Ollama（Phase 7）
│       └── bff/                             # ★ v2.0 明确：跨领域 markers 聚合 BFF
│           └── klineMarkers.ts              # GET /api/v1/market_data/kline/{code}/markers
│
└── test/
    └── setup.ts
```

---

## 4. K 线中枢架构（v2.0 新增 §10）

### 4.1 K 线中枢概念定义

**K 线中枢 = 业务概念 + 组件复用 + 数据聚合，不是架构层**。

| 维度 | 实现位置 | 说明 |
|---|---|---|
| **组件外壳** | `shared/components/kline/` | KLineSection 等 8 领域共用外壳 |
| **渲染内核** | `domains/market-data/engine/` | KLineChartEngine + 7 个 Adapter |
| **业务状态** | `domains/market-data/store/useKLineDataStore` | 当前股票/周期/复权 |
| **UI 状态** | `shared/store/useKLineLayoutStore` | 折叠/高度/markerFilters |
| **跨领域聚合** | `infrastructure/bff/klineMarkers` + 后端 application service | 不在前端跨领域 import |
| **数据通道** | `infrastructure/cache/queryKeys` | 4 通道分层 Query Keys |

### 4.2 K 线组件归属表（v2.0 明确）

| 组件 | 归属 | 理由 |
|---|---|---|
| `KLineSection` | `shared/components/kline/` | 8 领域共用的外壳，无业务逻辑 |
| `KLineCollapseBar` | `shared/components/kline/` | 纯 UI 控件 |
| `KLineToolbar` | `shared/components/kline/` | 纯 UI 控件 |
| `MarkerLegend` | `shared/components/kline/` | 纯 UI 控件 |
| `KLineChartContainer` | `domains/market-data/components/` | 依赖 market-data hooks/types |
| `KLineChartEngine` | `domains/market-data/engine/` | 渲染内核，依赖 Adapter Registry |
| `MarkerRenderer` | `domains/market-data/components/` | 调用 lightweight-charts API |
| `StrategyMonitorOverlay` | `domains/strategy/components/` | 策略专属浮层 |
| `ChartTypeRegistry` | `domains/market-data/adapters/` | 7 个 Adapter 注册表 |

**判断准则**：
- 组件**只依赖 shared/types + props** → `shared/components/kline/`
- 组件**依赖 market-data hooks/types/adapters** → `domains/market-data/`
- 组件**依赖特定领域 hooks** → `domains/{x}/`

### 4.3 K 线状态分层（v2.0 明确）

```ts
// shared/store/useKLineLayoutStore.ts —— UI 状态（8 领域共享）
interface KLineLayoutState {
  collapsedByDomain: Record<string, boolean>;      // 按领域独立折叠
  heightByDomain: Record<string, number>;          // 按领域独立高度
  markerFilters: {                                  // markers 来源筛选
    factor: boolean; portfolio: boolean; risk: boolean;
    backtest: boolean; strategy: boolean;
  };
  // actions...
}
// 持久化：localStorage（partialize: collapsedByDomain + heightByDomain）

// domains/market-data/store/useKLineDataStore.ts —— 业务状态
interface KLineDataState {
  currentSymbol: string;        // 当前股票
  currentPeriod: KLinePeriod;   // 当前周期
  adjustment: AdjustmentType;   // 复权类型
  indicators: IndicatorConfig[];// 副图指标
  // actions...
}
```

**分层依据**（v1.0 §8.4）：
- 客户端状态（UI 偏好）→ `shared/store/` → Zustand
- 业务状态（多领域共享）→ `domains/{x}/store/` → Zustand

### 4.4 跨领域 markers 聚合（v2.0 核心决策）

**问题**：08 文档的 `MarkerAggregator` 跨 5 领域 import queryKeys，违反 v1.0 §8.2"禁止 domains/foo import domains/bar"。

**v2.0 方案：后端 BFF 聚合（主）+ 前端 application 层（辅）**

#### 方案 A（推荐，DDD 合规）：后端 BFF 聚合

```
前端 useKLineMarkers(symbol, sources)
  ↓ 单一 HTTP 请求
GET /api/v1/market_data/kline/{code}/markers?sources=factor,portfolio,risk,backtest,strategy
  ↓ 后端 applications/kline/services.py
KLineMarkerApplicationService.aggregateMarkers(code, sources)
  ├── domains/factor/services.py.get_markers()
  ├── domains/portfolio/services.py.get_markers()
  ├── domains/risk/services.py.get_markers()
  ├── domains/backtest/services.py.get_markers()
  └── domains/strategy/services.py.get_signals()
  ↓ 合并去重 + 按时间排序
返回 KLineMarker[]
```

**前端实现**：
```ts
// shared/hooks/useKLineMarkers.ts
export function useKLineMarkers(symbol: string, sources: string[]) {
  return useQuery({
    queryKey: queryKeys.kline.markers(symbol, sources),
    queryFn: () => apiClient.get(`/api/v1/market_data/kline/${symbol}/markers`, {
      params: { sources: sources.join(',') },
    }),
    staleTime: 0,
    refetchInterval: 5000,
  });
}
```

**优势**：
- 前端不跨领域 import，DDD 合规
- 后端 application service 编排（符合后端 v2 §2.2 ADR-005）
- 单一 HTTP 请求，性能优
- 后端可做缓存/去重/权限控制

#### 方案 B（备选，前端 application 层）

若后端暂未提供 BFF，前端可临时引入 application 层：

```
frontend/src/applications/kline/
└── KLineMarkerAggregator.ts  # 前端 application service
```

```ts
// applications/kline/KLineMarkerAggregator.ts
// 注意：这是前端 application 层，允许跨领域编排（对应后端 applications/）
export class KLineMarkerAggregator {
  constructor(
    private factorApi: FactorApi,
    private portfolioApi: PortfolioApi,
    private riskApi: RiskApi,
    private backtestApi: BacktestApi,
    private strategyApi: StrategyApi,
  ) {}

  async aggregate(symbol: string, sources: string[]): Promise<KLineMarker[]> {
    const promises = sources.map(src => this.fetchBySource(src, symbol));
    const results = await Promise.all(promises);
    return results.flat().sort((a, b) => a.time - b.time);
  }
}
```

**v2.0 决策**：优先方案 A，方案 B 仅在后端 BFF 未就绪时临时使用，需在代码注释标注 `@deprecated 待 BFF 就绪后移除`。

### 4.5 8 领域页面布局分类（v2.0 明确）

08 文档强制 8 领域统一"K 线上 + 领域内容下"分割，但 report/risk 主交互不是看 K 线。v2.0 分 3 类：

| 类别 | 领域 | 布局 | K 线占比 | 理由 |
|---|---|---|---|---|
| **K 线主导型** | market-data | K 线 60% + 领域内容 40% | 60% | 看图是核心交互 |
| **K 线辅助型** | factor / strategy / backtest / portfolio / monitor / risk | K 线 40% + 领域内容 60% | 40% | K 线辅助分析，领域内容为主 |
| **K 线可选型** | report | 无 K 线（导出时嵌入快照） | 0% | 报告导出是主交互，K 线仅作快照 |

**实现**：`KLineSection` 的 `defaultCollapsed` prop 按领域设置默认值：
- market-data: `false`（默认展开）
- factor/strategy/backtest/portfolio/monitor/risk: `false`（默认展开，但高度较小）
- report: `true`（默认折叠）

### 4.6 4 条数据流通道（v2.0 纳入规范）

| 通道 | 来源 | 目标 | 格式 | 更新方式 |
|---|---|---|---|---|
| **markers** | factor/portfolio/risk/backtest/strategy | K 线图 | `{time, position, color, shape, text, source}` | TanStack Query + WebSocket |
| **overlayLines** | factor | K 线图 | `{time, value, color, lineWidth, lineStyle}` | TanStack Query（不实时） |
| **overlayStocks** | 用户选择 | K 线图 | `{symbol, data[], color}` | 用户操作触发 |
| **WebSocket** | 后端 → WS | 所有领域 | `{type: 'tick'/'alert'/'strategySignal'/'riskAlert'}` | `queryClient.setQueryData()` |

**Query Keys 分层**（`infrastructure/cache/queryKeys.ts`）：
```ts
export const queryKeys = {
  kline: {
    data: (symbol: string, period: string) => ['kline', 'data', symbol, period] as const,
    markers: (symbol: string, sources: string[]) => ['kline', 'markers', symbol, ...sources] as const,
    overlayLines: (symbol: string) => ['kline', 'overlayLines', symbol] as const,
    strategyMonitor: (strategyId: string) => ['kline', 'strategyMonitor', strategyId] as const,
  },
  // factor / strategy / backtest / portfolio / monitor / report / risk 各自分层
};
```

---

## 5. shared/ 共享内核完整清单（v2.0）

### 5.1 已有（v1.0 落地）
- services: apiClient, wsService
- store: uiStore, useAppStore, useNotificationStore
- hooks: useApi, useWebSocket, useDebounce, useLocalStorage, useDomainReady, backendReadiness
- types: api, common, errorCodes
- utils: format, formatters, cn
- theme: palette, typography, theme
- config: constants, domainNav
- components: ui（11 个 shadcn）, quantum（3 个）
- infrastructure: customInstance, queryClient, generated/

### 5.2 v2.0 新增（K 线中枢相关）
- `shared/components/kline/`：KLineSection / KLineCollapseBar / KLineToolbar / MarkerLegend
- `shared/store/useKLineLayoutStore.ts`：K 线布局 UI 状态
- `shared/types/kline.ts`：KLineMarker / OverlayLine / OverlayStock
- `shared/utils/markerClustering.ts`：markers 聚类/分片（性能优化）
- `shared/hooks/useKLineMarkers.ts`：markers 聚合查询（调 BFF）
- `infrastructure/cache/queryKeys.ts`：kline 分层 Query Keys
- `infrastructure/bff/klineMarkers.ts`：BFF 路由封装

### 5.3 未来扩展（Phase 7+，保持 v1.0）
- `shared/llm/`：Ollama 客户端
- `infrastructure/monitoring/`：OpenTelemetry

---

## 6. 8 个领域详细设计（v2.0 增量）

> v1.0 §4.1-§4.8 的职责/技术栈/文件清单/核心组件契约/与后端契约/验收标准**全部保留**，v2.0 仅追加 K 线中枢相关增量。

### 6.1 market-data 领域增量（K 线中枢宿主）

**v2.0 新增职责**：
- 作为 K 线中枢的**渲染内核宿主**，提供 KLineChartEngine + 7 个 Adapter
- 提供 `useKLineDataStore`（业务状态：当前股票/周期/复权）
- 通过 `shared/components/kline/KLineSection` 被 8 领域复用

**v2.0 新增文件**：
```
domains/market-data/
├── store/
│   ├── useWatchlistStore.ts        # 已有
│   └── useKLineDataStore.ts        # ★ 新增：K线业务状态
├── components/
│   └── MarkerRenderer.tsx          # ★ 新增：markers渲染器
└── (其余保持 v1.0)
```

**与后端契约增量**：
- `GET /api/v1/market_data/kline/{code}/markers?sources=...` ★ 新增 BFF 聚合接口

### 6.2 factor 领域增量

**v2.0 新增职责**：
- 通过 markers 通道向 K 线中枢提供因子信号标记
- 通过 overlayLines 通道向 K 线中枢提供因子值时序线

**v2.0 新增文件**：
```
domains/factor/
├── components/
│   └── FactorMarkerAdapter.tsx     # ★ 新增：因子信号 → KLineMarker 转换
└── (其余保持 v1.0)
```

### 6.3 strategy 领域增量

**v2.0 新增职责**：
- 通过 markers 通道向 K 线中枢提供策略信号标记
- 提供 `StrategyMonitorOverlay` 浮层组件（strategy 领域专属）

**v2.0 新增文件**：
```
domains/strategy/
├── components/
│   └── StrategyMonitorOverlay.tsx  # ★ 新增：策略监控浮层（K线图上叠加）
└── (其余保持 v1.0)
```

### 6.4 backtest 领域增量

**v2.0 新增职责**：
- 通过 markers 通道向 K 线中枢提供回测交易记录标记

**v2.0 新增文件**：
```
domains/backtest/
├── components/
│   └── BacktestMarkerAdapter.tsx   # ★ 新增：回测交易 → KLineMarker 转换
└── (其余保持 v1.0)
```

### 6.5 portfolio 领域增量

**v2.0 新增职责**：
- 通过 markers 通道向 K 线中枢提供持仓买卖标记

**v2.0 新增文件**：
```
domains/portfolio/
├── components/
│   └── PortfolioMarkerAdapter.tsx  # ★ 新增：持仓交易 → KLineMarker 转换
└── (其余保持 v1.0)
```

### 6.6 monitor 领域增量

**v2.0 新增职责**：
- 通过 markers 通道向 K 线中枢提供预警标记
- 预警触发时 K 线闪光动画（alert-pulse）

**v2.0 新增文件**：
```
domains/monitor/
├── components/
│   └── AlertMarkerAdapter.tsx      # ★ 新增：预警事件 → KLineMarker 转换
└── (其余保持 v1.0)
```

### 6.7 report 领域增量

**v2.0 新增职责**：
- K 线可选型布局（默认折叠）
- 报告导出时嵌入 K 线快照（html2canvas）

**v2.0 新增文件**：
```
domains/report/
├── utils/
│   └── klineSnapshot.ts            # ★ 新增：K线快照导出辅助
└── (其余保持 v1.0)
```

### 6.8 risk 领域增量

**v2.0 新增职责**：
- 通过 markers 通道向 K 线中枢提供风险事件标记
- 风险超限时 K 线显示红色警告

**v2.0 新增文件**：
```
domains/risk/
├── components/
│   └── RiskMarkerAdapter.tsx       # ★ 新增：风险事件 → KLineMarker 转换
└── (其余保持 v1.0)
```

---

## 7. 跨领域协作模式（v2.0 明确）

### 7.1 K 线中枢数据闭环（v2.0 核心）

```
                    ┌──── factor ──── 因子markers ────┐
                    │                                    │
                    │                                    ↓
┌──── market-data ──┤                              K线图
│  (中枢宿主)        │                                    ↑
│                    │                                    │
                    └──── portfolio ─── 买卖 markers ──┤
                                                          │
                    ┌──── risk ─────── 风险 markers ─────┤
                    │                                    │
                    └──── backtest ─── 回测 markers ─────┤
                                                          │
                    ┌──── strategy ─── 策略信号 ─────────┤
                    │                                    │
                    └──── monitor ──── 预警 markers ─────┘
```

**合规实现**：所有 markers 通过后端 BFF 聚合，前端不跨领域 import。

### 7.2 跨领域调用规则（v2.0 重申 v1.0 §8.2）

| 场景 | 是否允许 | 实现方式 |
|---|---|---|
| `domains/factor` import `domains/market-data` | ❌ 禁止 | 通过 shared/components/kline 复用外壳 |
| `domains/strategy` import `domains/risk` | ✅ 允许（v1.0 已有） | `useRiskCheck()` hook 调用 |
| `domains/portfolio` import `domains/risk` | ✅ 允许（v1.0 已有） | `useRiskCheck()` hook 调用 |
| 前端跨 5 领域聚合 markers | ❌ 禁止直接 import | 后端 BFF 聚合（方案 A） |
| 前端 application 层聚合 markers | ⚠️ 临时允许 | `applications/kline/`（方案 B，标注 @deprecated） |

### 7.3 反模式（v2.0 新增禁止）

- ❌ `shared/components/kline/KLineSection.tsx` 内 import `domains/market-data/hooks/useKLineQuery`（外壳不能依赖业务）
- ❌ `domains/factor/components/FactorMarkerAdapter.tsx` 内 import `domains/market-data`（跨领域）
- ❌ `shared/store/useKLineLayoutStore.ts` 内存储 `currentSymbol`（业务状态应放 market-data/store）
- ❌ 前端 `MarkerAggregator` 直接 import 5 个领域的 queryKeys（违反 §8.2）
- ❌ report 领域强制显示 K 线（report 是 K 线可选型）

---

## 8. 验收标准（v2.0 增量）

### 8.1 K 线中枢架构验收（v2.0 新增）

| 项 | 标准 |
|---|---|
| KLineSection 复用 | 8 领域全部使用 `shared/components/kline/KLineSection`，无重复实现 |
| 状态分层 | UI 状态在 `shared/store/useKLineLayoutStore`，业务状态在 `domains/market-data/store/useKLineDataStore` |
| 跨领域合规 | `grep -rn "from '@domains/factor'" frontend/src/domains/market-data/` 0 结果 |
| BFF 聚合 | `GET /api/v1/market_data/kline/{code}/markers` 端到端可用 |
| markers 性能 | markers > 1000 时 60fps（分片 + 聚类） |
| WebSocket 实时 | 策略信号/预警推送延迟 < 2s |
| 布局分类 | report 默认折叠 K 线，其余 7 领域默认展开 |

### 8.2 各领域验收（保持 v1.0 §6.1）

| 领域 | TypeScript | Biome | 测试覆盖 | 后端契约 | WS 延迟 | 三态 | 响应式 |
|---|---|---|---|---|---|---|---|
| 全部 8 个 | 0 error | 0 error | > 70% | OpenAPI OK | < 2s | 完整 | 1440+/1024 |

---

## 9. 实施原则（v2.0 保持 v1.0 §8）

### 9.1 单一方向依赖（保持 v1.0）
```
app/        →  domains/, shared/, infrastructure/
domains/    →  shared/, infrastructure/  (不能 import app/)
shared/     →  infrastructure/         (不能 import domains/)
infrastructure/ → (最底层，不依赖其他)
```

### 9.2 没有"跨领域服务"（v2.0 补充）
- 禁止 `domains/foo/services/fooApi.ts` 直接 import `domains/bar/services/barApi.ts`
- 跨领域调用通过 `applications/` 层（前端可不实现，如需组合：后端 BFF 路由聚合）
- **v2.0 补充**：K 线 markers 跨领域聚合必须走后端 BFF（`/api/v1/market_data/kline/{code}/markers`）

### 9.3 类型优先（保持 v1.0）
- 业务类型放 `domains/{x}/types/`
- 通用类型放 `shared/types/`
- **v2.0 补充**：K 线 markers 类型放 `shared/types/kline.ts`（8 领域共享）

### 9.4 状态分层（v2.0 补充 K 线）

| 状态类型 | 位置 | 工具 | v2.0 变更 |
|---|---|---|---|
| 服务端状态 | `domains/{x}/hooks/` | React Query | 不变 |
| 客户端 UI 状态 | `shared/store/uiStore` | Zustand | 不变 |
| 全局应用状态 | `shared/store/useAppStore` | Zustand | 不变 |
| 通知 | `shared/store/useNotificationStore` | Zustand | 不变 |
| 业务状态 | `domains/{x}/store/` | Zustand | 不变 |
| **K 线布局 UI 状态** | `shared/store/useKLineLayoutStore` | Zustand | ★ 新增 |
| **K 线业务状态** | `domains/market-data/store/useKLineDataStore` | Zustand | ★ 新增 |

### 9.5 测试策略（保持 v1.0）

---

## 10. 与后端 DDD v2 文档的镜像对齐（v2.0 更新）

| 前端领域 | 后端 v2 领域 | 对齐状态 | v2.0 变更 |
|---|---|---|---|
| `domains/market-data/` | `domains/market_data/` | ✅ 1:1 | + K 线中枢宿主职责 |
| `domains/factor/` | `domains/factor/` | ✅ 1:1 | + markers 通道输出 |
| `domains/strategy/` | `domains/strategy/` | ✅ 1:1 | + StrategyMonitorOverlay |
| `domains/backtest/` | `domains/backtest/` | ✅ 1:1 | + markers 通道输出 |
| `domains/portfolio/` | `domains/portfolio/` | ✅ 1:1 | + markers 通道输出 |
| `domains/monitor/` | `domains/alert/` | ✅ 1:1 | + markers 通道输出 |
| `domains/report/` | `domains/backtest/report.py` | ✅ 1:1 | + K 线可选型布局 |
| `domains/risk/` | `domains/risk/` | ✅ 1:1 | + markers 通道输出 |
| `shared/components/kline/` | `applications/kline/` | ✅ 镜像 | ★ 新增：K 线外壳 ↔ BFF 聚合 |
| `shared/` | `shared/` | ✅ 完全对齐 | + kline 组件/store/types |
| `infrastructure/` | `infrastructure/` | ✅ 完全对齐 | + bff/klineMarkers |

**v2.0 关键对齐点**：
- 前端 `shared/components/kline/`（K 线外壳）↔ 后端 `applications/kline/services.py`（BFF 聚合）
- 前端 `infrastructure/bff/klineMarkers.ts` ↔ 后端 `applications/kline/routes.py`
- 前端 4 通道 ↔ 后端 application service 编排

---

## 11. 实施路线图（v2.0）

### Phase 1: K 线中枢架构搭建
- [ ] 创建 `shared/components/kline/`（KLineSection/CollapseBar/Toolbar/Legend）
- [ ] 创建 `shared/store/useKLineLayoutStore.ts`
- [ ] 创建 `shared/types/kline.ts`（KLineMarker/OverlayLine）
- [ ] 创建 `shared/utils/markerClustering.ts`
- [ ] 创建 `infrastructure/cache/queryKeys.ts`（kline 分层）
- [ ] 后端实现 `applications/kline/services.py` + `GET /api/v1/market_data/kline/{code}/markers`
- [ ] 创建 `shared/hooks/useKLineMarkers.ts`（调 BFF）

### Phase 2: 8 领域 K 线适配
- [ ] market-data：useKLineDataStore + MarkerRenderer
- [ ] factor：FactorMarkerAdapter
- [ ] strategy：StrategyMonitorOverlay
- [ ] backtest：BacktestMarkerAdapter
- [ ] portfolio：PortfolioMarkerAdapter
- [ ] monitor：AlertMarkerAdapter + alert-pulse 动画
- [ ] report：klineSnapshot（默认折叠 K 线）
- [ ] risk：RiskMarkerAdapter

### Phase 3: 差异化特色
- [ ] 策略监控浮层实时信号推送
- [ ] 预警闪光动画
- [ ] K 线图例交互（按来源筛选）
- [ ] K 线快照导出（report）

### Phase 4: 测试与上线
- [ ] 单元测试：KLineSection + markerClustering
- [ ] E2E 测试：8 领域 K 线显示正确性
- [ ] 性能测试：markers > 1000 时 60fps
- [ ] BFF 端到端验证

---

## 12. 总结

### 12.1 v2.0 核心贡献

1. **明确 K 线中枢是业务概念非架构层**：保持 4 层架构与后端镜像
2. **明确 K 线组件归属**：外壳→shared，业务→market-data，浮层→strategy
3. **明确 K 线状态分层**：UI 状态→shared/store，业务状态→market-data/store
4. **明确跨领域 markers 聚合方案**：后端 BFF 为主，前端 application 层为辅
5. **明确 8 领域页面布局分类**：K 线主导/辅助/可选 3 类
6. **明确 4 条数据流通道**：markers/overlayLines/overlayStocks/WebSocket

### 12.2 与 08 文档的关系

| 08 文档主张 | v2.0 决策 | 理由 |
|---|---|---|
| 新增"K 线中枢 Layer"（5 层） | ❌ 不新增 | 保持 4 层与后端镜像 |
| MarkerAggregator 跨 5 领域 import | ❌ 改为 BFF 聚合 | 违反 §8.2 |
| useKLineStore 放顶层 src/store/ | ❌ 拆分到 shared/store + market-data/store | 违反 §8.4 |
| 8 领域统一上下分割 | ❌ 分 3 类布局 | report 不需要 K 线 |
| KLineSection 8 领域共用 | ✅ 采纳，放 shared/components/kline/ | 符合 §5.2 |
| 4 条数据流通道 | ✅ 采纳，纳入 infrastructure/cache | 符合分层 |
| 策略监控浮层 | ✅ 采纳，放 domains/strategy/components/ | 符合领域归属 |

### 12.3 与后端 v2 的对齐

- 前端 8 领域 ↔ 后端 7 contexts + 1 application service（report）1:1 镜像
- 前端 `shared/components/kline/` ↔ 后端 `applications/kline/`（BFF 聚合）
- 前端 4 通道 ↔ 后端 application service 编排
- 前端 `infrastructure/bff/` ↔ 后端 `presentation/api/v1/`（API 契约）

---

**文档版本**: v2.0
**生成日期**: 2026-06-17
**作者**: Software Architect Agent
**基于**: v1.0 + 08_渲染架构设计_K线中枢版 + 08_UI线框设计_K线中枢版 + 后端 DDD v2
**配套**:
- [前端DDD架构与各领域设计-v1.md](./前端DDD架构与各领域设计-v1.md)（v1.0 保留，v2.0 演进）
- [08_渲染架构设计_K线中枢版.md](../ui/08_渲染架构设计_K线中枢版.md)（渲染架构）
- [08_8领域UI线框设计稿V2.md](../ui/08_8领域UI线框设计稿V2.md)（UI 线框 V2）
- [后端DDD重构迁移计划-v2.md](./后端DDD重构迁移计划-v2.md)（后端架构）

---

## 附录 A: v2.0 修订记录

| 章节 | v1.0 | v2.0 | 原因 |
|---|---|---|---|
| §0 | 无 | **新增变更摘要表** | 明确 v1.0 → v2.0 差异 |
| §1.3 | 无 | **新增 K 线中枢定位** | 08 文档提出，需明确非架构层 |
| §2 | 4 层架构 | **4 层不变 + shared/infrastructure 增量标注** | K 线中枢相关新增项 |
| §3 | 目录结构 | **新增 shared/components/kline/ 等** | K 线外壳组件归属 |
| §4（新） | 无 | **新增 K 线中枢架构 §10** | 08 文档核心议题 |
| §5 | shared 清单 | **新增 v2.0 K 线相关项** | K 线外壳/store/types/utils |
| §6 | 8 领域设计 | **各领域追加 K 线增量** | markers 通道/Adapter |
| §7 | 无 | **新增跨领域协作模式** | 明确 BFF 聚合方案 |
| §8 | 验收标准 | **新增 K 线中枢架构验收** | 可量化检查 |
| §10 | 镜像对齐 | **新增 shared/components/kline ↔ applications/kline** | 前后端 BFF 对齐 |
| §11 | 无 | **新增实施路线图** | 4 Phase 落地 |
