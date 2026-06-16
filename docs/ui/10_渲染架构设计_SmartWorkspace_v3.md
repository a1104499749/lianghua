# 文档10/1：Lianghua 量化分析平台 — 前端渲染架构设计（Smart Workspace v3）

> **版本**: V7.0（Smart Workspace v3 — DDD v2 对齐版）
> **日期**: 2026-06-17
> **作者**: Software Architect Agent + UI Designer Agent
> **本文档定位**: **渲染层** — 基于 DDD v2 架构的 Smart Workspace v3 渲染架构
> **核心理念**: **DDD 4 层镜像 + K 线中枢 BFF 聚合 + Smart Context 注册表 + 自适应分栏**
> **关联文档**:
> - [前端DDD架构与各领域设计-v2.md](../API架构升级/前端DDD架构与各领域设计-v2.md)（前端架构 V2，**本文档基线**）
> - [09_渲染架构设计_SmartWorkspace_v2.md](./09_渲染架构设计_SmartWorkspace_v2.md)（v2 前版渲染架构）
> - [09_UI线框设计_SmartWorkspace_v2.md](./09_UI线框设计_SmartWorkspace_v2.md)（v2 前版 UI 线框）
> - [08_渲染架构设计_K线中枢版.md](./08_渲染架构设计_K线中枢版.md)（K 线中枢渲染架构）
> - [06_UI设计方案_Quant_Terminal_Pro.md](./06_UI设计方案_Quant_Terminal_Pro.md)（Quant Terminal Pro 设计系统）
> - [后端DDD重构迁移计划-v2.md](../API架构升级/后端DDD重构迁移计划-v2.md)（后端架构）
> **技术栈**: React 18 + TypeScript 5 + Vite 6 + Tailwind CSS 3.4 + shadcn/ui + Lightweight Charts v5 + TanStack Query v5 + Zustand v5

---

## 目录

1. [架构概述](#1-架构概述)
2. [v2 → v3 渲染架构变更](#2-v2--v3-渲染架构变更)
3. [DDD v2 四层架构映射](#3-ddd-v2-四层架构映射)
4. [v3 组件树结构](#4-v3-组件树结构)
5. [状态管理架构（v3）](#5-状态管理架构v3)
6. [数据流转架构（v3）](#6-数据流转架构v3)
7. [Smart Context 渲染机制](#7-smart-context-渲染机制)
8. [K 线中枢 BFF 聚合渲染](#8-k-线中枢-bff-聚合渲染)
9. [自适应分栏渲染优化](#9-自适应分栏渲染优化)
10. [性能优化策略（v3）](#10-性能优化策略v3)
11. [技术决策记录](#11-技术决策记录)
12. [实施路线图](#12-实施路线图)

---

## 1. 架构概述

### 1.1 v3 架构定位

**Smart Workspace v3 = Smart Workspace v2 布局 + DDD v2 架构合规 + K 线中枢 BFF 聚合**

v3 不改变 v2 的三栏三段式布局和 Smart Context 理念，而是**将 v2 的组件结构重新对齐到 DDD v2 的 4 层架构**，并引入 DDD v2 提出的 K 线中枢 BFF 聚合方案。

### 1.2 v3 架构分层（严格对齐 DDD v2 §2 的 4 层）

```
┌─────────────────────────────────────────────────────────────┐
│  app/  ── 表现层 (Presentation)                              │
│  AppLayout / TopBar / LeftSidebar / CenterPanel /           │
│  RightPanel / StatusBar / pages/                            │
├─────────────────────────────────────────────────────────────┤
│  domains/  ── 业务领域层 (8 个领域)                          │
│  market-data / factor / strategy / backtest /              │
│  portfolio / monitor / report / risk                       │
│  每个领域: components / hooks / services / types / store    │
│  + FeatureContent + SmartContextPanel（领域专属）            │
│  + market-data 额外: engine / adapters / markets           │
├─────────────────────────────────────────────────────────────┤
│  shared/  ── 共享内核层                                      │
│  components/{ui,quantum,kline} / store / hooks / types /    │
│  utils / services / theme / config / styles                │
├─────────────────────────────────────────────────────────────┤
│  infrastructure/  ── 基础设施层                              │
│  api / cache / bff / monitoring / llm                      │
└─────────────────────────────────────────────────────────────┘
```

**v3 关键约束**（来自 DDD v2）：
- ❌ 不新增"Smart Context Layer"或"K 线中枢 Layer"作为第 5 层
- ✅ Smart Context 组件归属 `domains/{x}/components/`（领域专属）
- ✅ K 线外壳组件归属 `shared/components/kline/`（8 领域共用）
- ✅ K 线渲染内核归属 `domains/market-data/engine/`（业务专属）
- ✅ 跨领域 markers 聚合通过后端 BFF（`infrastructure/bff/`）

### 1.3 v3 技术栈映射

| 层级 | 技术选型 | v3 特殊适配 |
|------|---------|------------|
| **Presentation (app/)** | React 18.3 + TS 5.6 | 三栏三段式布局，react-resizable-panels 实现自适应分栏 |
| **Domain (domains/)** | 8 领域独立 | 每领域 FeatureContent + SmartContextPanel，market-data 额外含 K 线内核 |
| **Shared (shared/)** | Tailwind 3.4 + shadcn/ui | 新增 `components/kline/`（K 线外壳）+ `store/useKLineLayoutStore` |
| **Infrastructure** | TanStack Query v5 + Zustand v5 | 新增 `bff/klineMarkers`（BFF 聚合）+ `cache/queryKeys`（分层 Query Keys） |
| **State Mgmt** | Zustand v5 + TanStack Query v5 | GlobalStore（导航/布局）+ useKLineLayoutStore（K 线 UI）+ useKLineDataStore（K 线业务） |
| **Charting** | Lightweight Charts v5 | Canvas 渲染 K 线，DOM 渲染 StrategyMonitorPanel |
| **Drag Resize** | react-resizable-panels | 3 条分隔线（MarketInsight/KLine、KLine/FeatureContent、StrategyMonitor/KLineChart） |
| **Build** | Vite 6.0 | Code Split: 8 FeatureContent + 8 SmartContext 按需加载 |

---

## 2. v2 → v3 渲染架构变更

### 2.1 变更清单

| 变更项 | v2 (Smart Workspace) | v3 (DDD v2 对齐) | 变更原因 |
|--------|---------------------|------------------|---------|
| **架构层数** | 6 层（Presentation + Smart Context Layer + K-Line Dual-Core Layer + Domain + Shared + Infrastructure） | **4 层**（app + domains + shared + infrastructure） | DDD v2 §2 严格 4 层，与后端镜像 |
| **Smart Context 归属** | `components/right-panel/smart-context/`（扁平） | `domains/{x}/components/SmartContextPanel.tsx`（领域专属） | DDD v2 §6 各领域增量 |
| **FeatureContent 归属** | `components/center-panel/feature-content/`（扁平） | `domains/{x}/components/FeatureContent.tsx`（领域专属） | DDD v2 §6 各领域增量 |
| **K 线组件归属** | `components/kline/`（扁平） | 拆分：外壳→`shared/components/kline/`，内核→`domains/market-data/engine/` | DDD v2 §4.2 组件归属表 |
| **K 线状态管理** | GlobalStore 单一 store（含 K 线状态） | 拆分：UI 状态→`shared/store/useKLineLayoutStore`，业务状态→`domains/market-data/store/useKLineDataStore` | DDD v2 §4.3 状态分层 |
| **跨领域 markers** | 前端聚合（MarkerRenderer 直接 import 5 领域） | **后端 BFF 聚合**（`infrastructure/bff/klineMarkers`） | DDD v2 §4.4 方案 A |
| **GlobalStore 职责** | 含 currentDomain/currentSymbol/K 线布局/watchlist | 仅含导航 + 布局（currentDomain/currentSymbol/panel sizes） | DDD v2 §5 状态分层 |
| **Query Keys** | 扁平结构（quote/kline/factor/...） | 分层结构（kline.data/markers/overlayLines/strategyMonitor） | DDD v2 §4.6 4 通道 |
| **新增 BFF 层** | 无 | `infrastructure/bff/klineMarkers.ts` | DDD v2 §4.4 方案 A |

### 2.2 v3 不变项（保持 v2）

- ✅ 三栏三段式布局（LeftSidebar 三段 / CenterPanel 三段 / RightPanel 两段）
- ✅ K 线左右分栏（StrategyMonitor LEFT 42% + KLineChart RIGHT 58%）
- ✅ Smart Context 智能上下文理念（根据 currentDomain 动态切换）
- ✅ MarketInsight 市场消息面
- ✅ react-resizable-panels 可拖拽分隔
- ✅ Lightweight Charts v5 + Tailwind + shadcn/ui 技术栈
- ✅ 8 领域划分与命名

---

## 3. DDD v2 四层架构映射

### 3.1 v3 完整目录结构（对齐 DDD v2 §3）

```
frontend/
├── src/
│   ├── main.tsx
│   │
│   ├── app/                                 # 表现层
│   │   ├── AppLayout.tsx                    # 根布局（三栏三段式）
│   │   ├── ErrorBoundary.tsx
│   │   ├── pages/                           # 8 领域路由
│   │   └── components/                      # 表现层组件
│   │       ├── TopBar.tsx                   # 顶部导航（8 领域导航 + 搜索）
│   │       ├── LeftSidebar.tsx              # 左侧栏（三段式容器）
│   │       ├── CenterPanel.tsx              # 中间面板（三段式容器）
│   │       ├── RightPanel.tsx               # 右侧栏（两段式容器）
│   │       ├── StatusBar.tsx                # 状态栏
│   │       └── ResizableDivider.tsx         # 可拖拽分隔条
│   │
│   ├── domains/                             # 8 个业务领域
│   │   ├── market-data/                     # ★ K 线中枢宿主
│   │   │   ├── adapters/                    # 7 个 ChartTypeAdapter
│   │   │   ├── components/
│   │   │   │   ├── KLineChartContainer.tsx  # K 线渲染容器
│   │   │   │   ├── KLineChartArea.tsx       # K 线图表区（RIGHT 58%）
│   │   │   │   ├── MarkerRenderer.tsx       # markers 渲染器
│   │   │   │   ├── OverlayLineRenderer.tsx  # 叠加线渲染器
│   │   │   │   ├── StrategyMonitorOverlay.tsx # 策略监控浮层
│   │   │   │   ├── KLineToolbar.tsx         # K 线工具栏
│   │   │   │   ├── FeatureContent.tsx       # ★ market-data FeatureContent
│   │   │   │   └── SmartContextPanel.tsx    # ★ market-data SmartContext
│   │   │   ├── engine/                      # KLineChartEngine（渲染内核）
│   │   │   ├── hooks/                       # useKLineQuery / useKLineSummary
│   │   │   ├── markets/                     # AShare/HKStock/USStock Config
│   │   │   ├── pages/                       # MarketDataPage
│   │   │   ├── services/                    # klineApi / portfolioApi
│   │   │   ├── store/
│   │   │   │   ├── useWatchlistStore.ts     # 自选股
│   │   │   │   └── useKLineDataStore.ts     # ★ K 线业务状态（symbol/period/adjustment）
│   │   │   ├── types/                       # KLineDataPoint / KLinePeriod
│   │   │   └── utils/                       # toLwcTime
│   │   │
│   │   ├── factor/
│   │   │   ├── components/
│   │   │   │   ├── FeatureContent.tsx       # ★ factor FeatureContent
│   │   │   │   ├── SmartContextPanel.tsx    # ★ factor SmartContext
│   │   │   │   ├── FactorMarkerAdapter.tsx  # 因子信号 → KLineMarker 转换
│   │   │   │   └── WinRateMatrix.tsx        # 胜率矩阵（StrategyMonitor LEFT）
│   │   │   ├── hooks/
│   │   │   ├── services/
│   │   │   ├── types/
│   │   │   └── utils/
│   │   │
│   │   ├── strategy/
│   │   │   ├── components/
│   │   │   │   ├── FeatureContent.tsx       # ★ strategy FeatureContent
│   │   │   │   ├── SmartContextPanel.tsx    # ★ strategy SmartContext
│   │   │   │   ├── StrategyMonitorPanel.tsx # 策略监控面板（LEFT 42%）
│   │   │   │   ├── KeyMetricsCard.tsx       # 关键指标卡
│   │   │   │   ├── AlertFeed.tsx            # 预警信息流
│   │   │   │   └── RecentSignalsList.tsx    # 最近信号列表
│   │   │   └── (hooks/services/types/utils)
│   │   │
│   │   ├── backtest/
│   │   │   ├── components/
│   │   │   │   ├── FeatureContent.tsx       # ★ backtest FeatureContent
│   │   │   │   ├── SmartContextPanel.tsx    # ★ backtest SmartContext
│   │   │   │   └── BacktestMarkerAdapter.tsx
│   │   │   └── (hooks/services/types/utils)
│   │   │
│   │   ├── portfolio/
│   │   │   ├── components/
│   │   │   │   ├── FeatureContent.tsx       # ★ portfolio FeatureContent
│   │   │   │   ├── SmartContextPanel.tsx    # ★ portfolio SmartContext
│   │   │   │   └── PortfolioMarkerAdapter.tsx
│   │   │   └── (hooks/services/types/utils)
│   │   │
│   │   ├── monitor/
│   │   │   ├── components/
│   │   │   │   ├── FeatureContent.tsx       # ★ monitor FeatureContent
│   │   │   │   ├── SmartContextPanel.tsx    # ★ monitor SmartContext
│   │   │   │   └── AlertMarkerAdapter.tsx
│   │   │   └── (hooks/services/types/utils)
│   │   │
│   │   ├── report/
│   │   │   ├── components/
│   │   │   │   ├── FeatureContent.tsx       # ★ report FeatureContent
│   │   │   │   ├── SmartContextPanel.tsx    # ★ report SmartContext
│   │   │   │   └── klineSnapshot.ts         # K 线快照导出
│   │   │   └── (hooks/services/types/utils)
│   │   │
│   │   └── risk/
│   │       ├── components/
│   │       │   ├── FeatureContent.tsx       # ★ risk FeatureContent
│   │       │   ├── SmartContextPanel.tsx    # ★ risk SmartContext
│   │       │   └── RiskMarkerAdapter.tsx
│   │       └── (hooks/services/types/utils)
│   │
│   ├── shared/                              # 共享内核
│   │   ├── components/
│   │   │   ├── ui/                          # shadcn/ui（11 个）
│   │   │   ├── quantum/                     # 量子视觉（3 个）
│   │   │   └── kline/                       # ★ v3 新增：K 线外壳组件
│   │   │       ├── KLineSection.tsx         # 通用 K 线区域外壳（8 领域共用）
│   │   │       ├── KLineCollapseBar.tsx     # 折叠/展开控制条
│   │   │       ├── KLineWorkspace.tsx       # K 线工作区（左右分栏容器）
│   │   │       ├── MarketInsight.tsx        # 市场消息面
│   │   │       ├── MarkerLegend.tsx         # markers 图例（按来源筛选）
│   │   │       └── index.ts
│   │   │
│   │   ├── store/
│   │   │   ├── useGlobalStore.ts            # ★ v3：仅导航 + 布局
│   │   │   ├── useKLineLayoutStore.ts       # ★ v3 新增：K 线布局 UI 状态
│   │   │   ├── useAppStore.ts
│   │   │   ├── useNotificationStore.ts
│   │   │   └── uiStore.ts
│   │   │
│   │   ├── hooks/                           # useApi / useWebSocket / useKLineMarkers ★
│   │   ├── types/
│   │   │   ├── api.ts
│   │   │   ├── common.ts
│   │   │   ├── errorCodes.ts
│   │   │   └── kline.ts                     # ★ KLineMarker / OverlayLine / OverlayStock
│   │   ├── utils/
│   │   │   ├── format.ts
│   │   │   ├── formatters.ts
│   │   │   ├── cn.ts
│   │   │   └── markerClustering.ts          # ★ markers 聚类/分片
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
│       │   └── queryKeys.ts                 # ★ v3 分层 Query Keys
│       ├── bff/                             # ★ v3 新增：BFF 聚合
│       │   └── klineMarkers.ts              # GET /api/v1/market_data/kline/{code}/markers
│       ├── monitoring/                      # OpenTelemetry（待补）
│       └── llm/                             # Ollama（Phase 7）
│
└── test/
    └── setup.ts
```

### 3.2 v3 与 DDD v2 §3 目录结构对齐验证

| DDD v2 §3 要求 | v3 实现 | 对齐状态 |
|---|---|---|
| `shared/components/kline/` | ✅ KLineSection/CollapseBar/Workspace/MarketInsight/MarkerLegend | ✅ 完全对齐 |
| `shared/store/useKLineLayoutStore.ts` | ✅ K 线布局 UI 状态 | ✅ 完全对齐 |
| `shared/types/kline.ts` | ✅ KLineMarker/OverlayLine/OverlayStock | ✅ 完全对齐 |
| `shared/utils/markerClustering.ts` | ✅ markers 聚类 | ✅ 完全对齐 |
| `domains/market-data/store/useKLineDataStore.ts` | ✅ K 线业务状态 | ✅ 完全对齐 |
| `domains/market-data/components/MarkerRenderer.tsx` | ✅ markers 渲染器 | ✅ 完全对齐 |
| `domains/{x}/components/FeatureContent.tsx` | ✅ 8 领域各有 | ✅ 完全对齐 |
| `domains/{x}/components/SmartContextPanel.tsx` | ✅ 8 领域各有 | ✅ 完全对齐 |
| `domains/{x}/components/*MarkerAdapter.tsx` | ✅ 6 领域各有（factor/strategy/backtest/portfolio/monitor/risk） | ✅ 完全对齐 |
| `infrastructure/bff/klineMarkers.ts` | ✅ BFF 聚合 | ✅ 完全对齐 |
| `infrastructure/cache/queryKeys.ts` | ✅ 分层 Query Keys | ✅ 完全对齐 |

---

## 4. v3 组件树结构

### 4.1 完整组件树（对齐 DDD v2）

```
App
├── QuantumBackground (量子背景动画, shared/components/quantum/)
├── AppLayout (app/components/AppLayout.tsx)
│   ├── TopBar (app/components/TopBar.tsx, h:auto)
│   │   ├── Logo
│   │   ├── GlobalSearchInput
│   │   ├── DomainNav (8 领域导航, shared/config/domainNav.ts)
│   │   ├── NotificationBell
│   │   └── UserAvatar
│   │
│   ├── MainContentArea (flex:1, 横向三栏)
│   │   │
│   │   ├── LeftSidebar (app/components/LeftSidebar.tsx, w:auto, min:200)
│   │   │   ├── WatchlistSection (Section 1, h:auto)
│   │   │   │   ├── WatchlistHeader (自选/持仓/关注 Tabs)
│   │   │   │   ├── StockSearchInput
│   │   │   │   └── WatchlistVirtualList (@tanstack/react-virtual)
│   │   │   │       └── WatchListItem × N
│   │   │   │
│   │   │   ├── QuickActionsSection (Section 2, h:auto)
│   │   │   │   └── QuickActionButton × 4 (K/F/P/R)
│   │   │   │
│   │   │   └── ModulesSection (Section 3, h:auto)
│   │   │       ├── ModuleItem × 9
│   │   │       └── RefreshButton
│   │   │
│   │   ├── CenterPanel (app/components/CenterPanel.tsx, flex:1)
│   │   │   │
│   │   │   ├── MarketInsight (shared/components/kline/MarketInsight.tsx, h:auto, max:200)
│   │   │   │   ├── InsightHeader (标题行 + 偏好/自选按钮)
│   │   │   │   ├── MarketSummaryBar (大盘指数摘要)
│   │   │   │   └── NewsTicker (滚动快讯)
│   │   │   │
│   │   │   ├── ResizableDivider (drag: vertical)
│   │   │   │
│   │   │   ├── KLineWorkspace (shared/components/kline/KLineWorkspace.tsx, flex:1, min:300)
│   │   │   │   │   ★ 左右分栏 (PanelGroup horizontal)
│   │   │   │   │
│   │   │   │   ├── StrategyMonitorPanel (domains/strategy/components/, LEFT, w:auto, min:28%)
│   │   │   │   │   ├── WinRateMatrix (domains/factor/components/)
│   │   │   │   │   ├── KeyMetricsCard (domains/strategy/components/)
│   │   │   │   │   ├── AlertFeed (domains/monitor/components/)
│   │   │   │   │   └── RecentSignalsList (domains/strategy/components/)
│   │   │   │   │
│   │   │   │   ├── PanelDivider (可拖拽, horizontal)
│   │   │   │   │
│   │   │   │   └── KLineChartArea (domains/market-data/components/, RIGHT, flex:1, min:45%)
│   │   │   │       ├── KLineChartContainer (domains/market-data/components/)
│   │   │   │       │   ├── KLineChartEngine (domains/market-data/engine/)
│   │   │   │       │   │   ├── CandlestickSeries (主图)
│   │   │   │       │   │   ├── OverlayIndicatorSeries (MA/BOLL/SAR)
│   │   │   │       │   │   ├── MarkerRenderer (domains/market-data/components/)
│   │   │   │       │   │   ├── OverlayLineRenderer (domains/market-data/components/)
│   │   │   │       │   │   └── StrategyMonitorOverlay (domains/strategy/components/)
│   │   │   │       │   └── KLineToolbar (domains/market-data/components/)
│   │   │   │       └── KLineCollapseBar (shared/components/kline/)
│   │   │   │
│   │   │   ├── ResizableDivider (drag: vertical)
│   │   │   │
│   │   │   └── FeatureContent (app/components/CenterPanel.tsx 内动态渲染, h:auto, min:200)
│   │   │       └── <CurrentDomainFeature /> (动态组件, lazy loading)
│   │   │           ├── market-data → domains/market-data/components/FeatureContent
│   │   │           ├── factor → domains/factor/components/FeatureContent
│   │   │           ├── strategy → domains/strategy/components/FeatureContent
│   │   │           ├── backtest → domains/backtest/components/FeatureContent
│   │   │           ├── portfolio → domains/portfolio/components/FeatureContent
│   │   │           ├── monitor → domains/monitor/components/FeatureContent
│   │   │           ├── report → domains/report/components/FeatureContent
│   │   │           └── risk → domains/risk/components/FeatureContent
│   │   │
│   │   └── RightPanel (app/components/RightPanel.tsx, w:auto, min:240)
│   │       │
│   │       ├── SettingsSection (Section 1, h:auto)
│   │       │   ├── GlobalConfigCard (主题/语言/API)
│   │       │   └── QuickNotesCard (快速笔记)
│   │       │
│   │       └── SmartContextContainer (Section 2, flex:1)
│   │           └── <CurrentDomainSmartCtx /> (动态组件, lazy loading)
│   │               ├── market-data → domains/market-data/components/SmartContextPanel
│   │               ├── factor → domains/factor/components/SmartContextPanel
│   │               ├── strategy → domains/strategy/components/SmartContextPanel
│   │               ├── backtest → domains/backtest/components/SmartContextPanel
│   │               ├── portfolio → domains/portfolio/components/SmartContextPanel
│   │               ├── monitor → domains/monitor/components/SmartContextPanel
│   │               ├── report → domains/report/components/SmartContextPanel
│   │               └── risk → domains/risk/components/SmartContextPanel
│   │
│   └── StatusBar (app/components/StatusBar.tsx, h:auto)
│       ├── MarketStatusIndicator
│       ├── ConnectionStatusIndicator
│       ├── WebSocketStatusIndicator
│       ├── LastUpdateTimestamp
│       └── SystemPerformanceMetrics
│
└── GlobalModals (全局弹窗层)
    ├── SettingsModal
    ├── NotificationModal
    ├── StockSearchModal
    └── ConfirmDialog
```

### 4.2 关键组件接口

#### AppLayout

```tsx
// app/components/AppLayout.tsx
interface AppLayoutProps {
  children?: React.ReactNode;
}
// 内部状态由 useGlobalStore + useKLineLayoutStore 驱动
```

#### KLineWorkspace（shared 层外壳）

```tsx
// shared/components/kline/KLineWorkspace.tsx
interface KLineWorkspaceProps {
  symbol: string;
  // 以下从 useGlobalStore + useKLineLayoutStore 自动获取:
  // - currentDomain (决定 StrategyMonitorPanel 内容)
  // - klineLeftRightRatio (左右分栏比例)
  // - collapsedByDomain (按领域独立折叠)
}
```

#### KLineChartArea（market-data 业务组件）

```tsx
// domains/market-data/components/KLineChartArea.tsx
interface KLineChartAreaProps {
  symbol: string;
  // 以下从 useKLineDataStore 自动获取:
  // - currentPeriod
  // - adjustment
  // - indicators
}
```

#### SmartContextContainer

```tsx
// app/components/RightPanel.tsx 内
interface SmartContextContainerProps {
  domain: DomainType;
  symbol: string;
  // 内部根据 domain 从 SMART_CONTEXT_REGISTRY 获取对应组件
}
```

---

## 5. 状态管理架构（v3）

### 5.1 v3 状态分层（对齐 DDD v2 §4.3 + §9.4）

```
┌─────────────────────────────────────────────────────────────┐
│  Layer 1: Server State (TanStack Query)                     │
│  ├─ K线OHLCV      queryKeys.kline.data(symbol, period)      │
│  ├─ K线markers    queryKeys.kline.markers(symbol, sources)  │
│  ├─ K线叠加线     queryKeys.kline.overlayLines(symbol)      │
│  ├─ 策略监控      queryKeys.kline.strategyMonitor(strategyId)│
│  ├─ 行情详情      queryKeys.quote.detail(symbol)            │
│  ├─ 因子数据      queryKeys.factor.list/detail/icir         │
│  ├─ 策略信号      queryKeys.strategy.signals/performance    │
│  ├─ 回测结果      queryKeys.backtest.result/trades          │
│  ├─ 持仓数据      queryKeys.portfolio.positions/pnl         │
│  ├─ 预警数据      queryKeys.monitor.rules/alerts            │
│  └─ 新闻/消息面   queryKeys.news.summary/feed               │
├─────────────────────────────────────────────────────────────┤
│  Layer 2: UI State (Zustand — useGlobalStore)               │
│  ├─ currentDomain: DomainType          (当前领域)            │
│  ├─ currentSymbol: string              (当前股票)            │
│  ├─ leftSidebarCollapsed: boolean      (左侧折叠)          │
│  ├─ rightPanelVisible: boolean         (右侧可见)           │
│  ├─ marketInsightHeight: number        (消息面高度)         │
│  ├─ klineWorkspaceHeight: number        (K线区高度)         │
│  ├─ klineLeftRightRatio: number         (左右分栏比例)       │
│  ├─ featureContentHeight: number        (功能区高度)         │
│  └─ watchlistFilters: WatchlistFilter   (自选股筛选)        │
├─────────────────────────────────────────────────────────────┤
│  Layer 3: K-Line UI State (Zustand — useKLineLayoutStore) ★ │
│  ├─ collapsedByDomain: Record<Domain, boolean>              │
│  ├─ heightByDomain: Record<Domain, number>                  │
│  └─ markerFilters: { factor/portfolio/risk/backtest/strategy/monitor } │
├─────────────────────────────────────────────────────────────┤
│  Layer 4: K-Line Business State (Zustand — useKLineDataStore) ★ │
│  ├─ currentSymbol: string              (当前股票)            │
│  ├─ currentPeriod: KLinePeriod         (当前周期)            │
│  ├─ adjustment: AdjustmentType         (复权类型)            │
│  └─ indicators: IndicatorConfig[]      (副图指标)            │
├─────────────────────────────────────────────────────────────┤
│  Layer 5: URL State (nuqs)                                  │
│  ├─ ?domain=market-data                                      │
│  ├─ ?symbol=SZ002594                                         │
│  ├─ ?insight=true (MarketInsight 展开)                       │
│  └─ ?klineRatio=0.42                                         │
├─────────────────────────────────────────────────────────────┤
│  Layer 6: Persistent State (localStorage)                   │
│  ├─ userPreferences (主题/语言/刷新频率/自选分组)             │
│  ├─ watchlist (自选股列表 + 排序)                            │
│  ├─ quickNotes (快速笔记)                                    │
│  └─ layoutSizes (各区域尺寸记忆)                              │
└─────────────────────────────────────────────────────────────┘
```

### 5.2 useGlobalStore（v3 精简版，仅导航 + 布局）

```typescript
// shared/store/useGlobalStore.ts
import { create } from 'zustand';
import { devtools, persist } from 'zustand/middleware';

type DomainType =
  | 'market-data' | 'factor' | 'strategy' | 'backtest'
  | 'portfolio' | 'monitor' | 'report' | 'risk';

interface GlobalState {
  // === Core Navigation ===
  currentDomain: DomainType;
  setCurrentDomain: (domain: DomainType) => void;

  currentSymbol: string;
  setCurrentSymbol: (symbol: string) => void;

  // === Panel Visibility ===
  leftSidebarCollapsed: boolean;
  toggleLeftSidebar: () => void;

  rightPanelVisible: boolean;
  toggleRightPanel: () => void;

  // === Resizable Areas (sizes in px or ratio) ===
  marketInsightHeight: number;       // default: auto, max: 200
  setMarketInsightHeight: (h: number) => void;

  klineWorkspaceMinHeight: number;   // default: 300
  featureContentMinHeight: number;   // default: 200

  klineLeftRightRatio: number;       // default: 0.42
  setKlineLeftRightRatio: (ratio: number) => void;

  // === Watchlist ===
  watchlistActiveTab: 'watchlist' | 'holdings' | 'attention';
  setWatchlistActiveTab: (tab: string) => void;

  watchlistSortBy: 'change' | 'price' | 'name' | 'volume';
  setWatchlistSortBy: (by: string) => void;
}

export const useGlobalStore = create<GlobalState>()(
  devtools(
    persist(
      (set) => ({
        currentDomain: 'market-data',
        setCurrentDomain: (domain) => set({ currentDomain: domain }),

        currentSymbol: 'SZ002594',
        setCurrentSymbol: (symbol) => set({ currentSymbol: symbol }),

        leftSidebarCollapsed: false,
        toggleLeftSidebar: () => set((s) => ({ leftSidebarCollapsed: !s.leftSidebarCollapsed })),

        rightPanelVisible: true,
        toggleRightPanel: () => set((s) => ({ rightPanelVisible: !s.rightPanelVisible })),

        marketInsightHeight: 80,
        setMarketInsightHeight: (h) => set({ marketInsightHeight: Math.max(0, Math.min(200, h)) }),

        klineWorkspaceMinHeight: 300,
        featureContentMinHeight: 200,

        klineLeftRightRatio: 0.42,
        setKlineLeftRightRatio: (ratio) => set({ klineLeftRightRatio: Math.max(0.25, Math.min(0.6, ratio)) }),

        watchlistActiveTab: 'watchlist',
        setWatchlistActiveTab: (tab) => set({ watchlistActiveTab: tab as any }),

        watchlistSortBy: 'change',
        setWatchlistSortBy: (by) => set({ watchlistSortBy: by as any }),
      }),
      {
        name: 'global-store-v3',
        partialize: (state) => ({
          currentDomain: state.currentDomain,
          currentSymbol: state.currentSymbol,
          leftSidebarCollapsed: state.leftSidebarCollapsed,
          rightPanelVisible: state.rightPanelVisible,
          marketInsightHeight: state.marketInsightHeight,
          klineLeftRightRatio: state.klineLeftRightRatio,
          watchlistActiveTab: state.watchlistActiveTab,
          watchlistSortBy: state.watchlistSortBy,
        }),
      }
    ),
    { name: 'GlobalStore-v3' }
  )
);
```

### 5.3 useKLineLayoutStore（v3 新增，K 线 UI 状态）

```typescript
// shared/store/useKLineLayoutStore.ts
import { create } from 'zustand';
import { devtools, persist } from 'zustand/middleware';

type DomainType = 'market-data' | 'factor' | 'strategy' | 'backtest'
  | 'portfolio' | 'monitor' | 'report' | 'risk';

interface KLineLayoutState {
  // 按领域独立折叠（report 默认折叠）
  collapsedByDomain: Record<DomainType, boolean>;
  setCollapsed: (domain: DomainType, collapsed: boolean) => void;

  // 按领域独立高度
  heightByDomain: Record<DomainType, number>;
  setHeight: (domain: DomainType, height: number) => void;

  // markers 来源筛选
  markerFilters: {
    factor: boolean;
    portfolio: boolean;
    risk: boolean;
    backtest: boolean;
    strategy: boolean;
    monitor: boolean;
  };
  toggleMarkerFilter: (source: keyof KLineLayoutState['markerFilters']) => void;
}

const DEFAULT_COLLAPSED: Record<DomainType, boolean> = {
  'market-data': false,
  'factor': false,
  'strategy': false,
  'backtest': false,
  'portfolio': false,
  'monitor': false,
  'report': true,  // ★ report 默认折叠（K 线可选型）
  'risk': false,
};

export const useKLineLayoutStore = create<KLineLayoutState>()(
  devtools(
    persist(
      (set) => ({
        collapsedByDomain: DEFAULT_COLLAPSED,
        setCollapsed: (domain, collapsed) =>
          set((s) => ({ collapsedByDomain: { ...s.collapsedByDomain, [domain]: collapsed } })),

        heightByDomain: {
          'market-data': 400, 'factor': 300, 'strategy': 300, 'backtest': 300,
          'portfolio': 300, 'monitor': 300, 'report': 32, 'risk': 300,
        },
        setHeight: (domain, height) =>
          set((s) => ({ heightByDomain: { ...s.heightByDomain, [domain]: height } })),

        markerFilters: {
          factor: true, portfolio: true, risk: true,
          backtest: true, strategy: true, monitor: true,
        },
        toggleMarkerFilter: (source) =>
          set((s) => ({
            markerFilters: { ...s.markerFilters, [source]: !s.markerFilters[source] },
          })),
      }),
      {
        name: 'kline-layout-store-v3',
        partialize: (state) => ({
          collapsedByDomain: state.collapsedByDomain,
          heightByDomain: state.heightByDomain,
          markerFilters: state.markerFilters,
        }),
      }
    ),
    { name: 'KLineLayoutStore-v3' }
  )
);
```

### 5.4 useKLineDataStore（v3 新增，K 线业务状态）

```typescript
// domains/market-data/store/useKLineDataStore.ts
import { create } from 'zustand';

type KLinePeriod = '1min' | '5min' | '15min' | '30min' | '60min' | 'DAY' | 'WEEK' | 'MONTH';
type AdjustmentType = 'none' | 'forward' | 'backward';

interface IndicatorConfig {
  type: 'MA' | 'BOLL' | 'SAR' | 'VWAP' | 'MACD' | 'RSI' | 'KDJ' | 'ATR';
  params: number[];
  enabled: boolean;
}

interface KLineDataState {
  currentSymbol: string;
  setCurrentSymbol: (symbol: string) => void;

  currentPeriod: KLinePeriod;
  setCurrentPeriod: (period: KLinePeriod) => void;

  adjustment: AdjustmentType;
  setAdjustment: (adj: AdjustmentType) => void;

  indicators: IndicatorConfig[];
  toggleIndicator: (type: IndicatorConfig['type']) => void;
  updateIndicatorParams: (type: IndicatorConfig['type'], params: number[]) => void;
}

export const useKLineDataStore = create<KLineDataState>()((set) => ({
  currentSymbol: 'SZ002594',
  setCurrentSymbol: (symbol) => set({ currentSymbol: symbol }),

  currentPeriod: 'DAY',
  setCurrentPeriod: (period) => set({ currentPeriod: period }),

  adjustment: 'forward',
  setAdjustment: (adj) => set({ adjustment: adj }),

  indicators: [
    { type: 'MA', params: [5, 10, 20, 60], enabled: true },
    { type: 'MACD', params: [12, 26, 9], enabled: true },
    { type: 'RSI', params: [14], enabled: false },
    { type: 'KDJ', params: [9, 3, 3], enabled: false },
  ],
  toggleIndicator: (type) =>
    set((s) => ({
      indicators: s.indicators.map((i) =>
        i.type === type ? { ...i, enabled: !i.enabled } : i
      ),
    })),
  updateIndicatorParams: (type, params) =>
    set((s) => ({
      indicators: s.indicators.map((i) =>
        i.type === type ? { ...i, params } : i
      ),
    })),
}));
```

### 5.5 TanStack Query Key 设计（v3 分层，对齐 DDD v2 §4.6）

```typescript
// infrastructure/cache/queryKeys.ts
export const queryKeys = {
  // === K-Line (分层，对齐 DDD v2 §4.6 4 通道) ===
  kline: {
    data: (symbol: string, period: string) =>
      ['kline', 'data', symbol, period] as const,
    markers: (symbol: string, sources: string[]) =>
      ['kline', 'markers', symbol, ...sources] as const,
    overlayLines: (symbol: string) =>
      ['kline', 'overlayLines', symbol] as const,
    strategyMonitor: (strategyId: string) =>
      ['kline', 'strategyMonitor', strategyId] as const,
  },

  // === Quote ===
  quote: {
    detail: (symbol: string) => ['quote', 'detail', symbol] as const,
    realtime: (symbols: string[]) => ['quote', 'realtime', symbols.join(',')] as const,
    tick: (symbol: string) => ['quote', 'tick', symbol] as const,
  },

  // === Factor ===
  factor: {
    list: (filters?: FactorListFilters) => ['factor', 'list', filters ?? 'all'] as const,
    detail: (factorId: string, symbol: string) => ['factor', 'detail', factorId, symbol] as const,
    icirStats: (factorId: string) => ['factor', 'icir', factorId] as const,
    correlation: (factorIds: string[]) => ['factor', 'correlation', factorIds.join(',')] as const,
  },

  // === Strategy ===
  strategy: {
    list: () => ['strategy', 'list'] as const,
    detail: (strategyId: string) => ['strategy', 'detail', strategyId] as const,
    signals: (strategyId: string, symbol?: string) =>
      ['strategy', 'signals', strategyId, symbol ?? 'all'] as const,
    performance: (strategyId: string) => ['strategy', 'performance', strategyId] as const,
  },

  // === Backtest ===
  backtest: {
    list: () => ['backtest', 'list'] as const,
    result: (runId: string) => ['backtest', 'result', runId] as const,
    trades: (runId: string) => ['backtest', 'trades', runId] as const,
    monthlyReturns: (runId: string) => ['backtest', 'monthly', runId] as const,
  },

  // === Portfolio ===
  portfolio: {
    positions: () => ['portfolio', 'positions'] as const,
    pnl: (symbol?: string) => ['portfolio', 'pnl', symbol ?? 'all'] as const,
    allocation: () => ['portfolio', 'allocation'] as const,
  },

  // === Monitor ===
  monitor: {
    rules: () => ['monitor', 'rules'] as const,
    alerts: (status?: string) => ['monitor', 'alerts', status ?? 'all'] as const,
    history: (ruleId: string) => ['monitor', 'history', ruleId] as const,
  },

  // === News / Market Insight ===
  news: {
    summary: () => ['news', 'summary'] as const,
    feed: (preferences: string) => ['news', 'feed', preferences] as const,
  },
};
```

---

## 6. 数据流转架构（v3）

### 6.1 v3 数据流通道（5 通道，对齐 DDD v2 §4.6）

```
┌─────────────────────────────────────────────────────────────────┐
│  Channel 1: Symbol Switch Channel (股票切换)                     │
│  触发: 用户点击自选股 / 搜索选择                                   │
│  流向: useGlobalStore.currentSymbol + useKLineDataStore.currentSymbol │
│     → CenterPanel 所有 Section 并行更新                          │
│     → RightPanel.SmartContext 更新                               │
├─────────────────────────────────────────────────────────────────┤
│  Channel 2: Domain Switch Channel (领域切换)                     │
│  触发: 用户点击 TopBar 导航 / LeftSidebar 功能模块                │
│  流向: useGlobalStore.currentDomain 更新                          │
│     → CenterPanel.FeatureContent 组件替换                        │
│     → RightPanel.SmartContext 组件替换                            │
│     → KLineWorkspace.StrategyMonitorPanel 内容更新               │
│     → URL State 同步 (?domain=xxx)                               │
├─────────────────────────────────────────────────────────────────┤
│  Channel 3: K-Line Markers Channel (K线标记) ★ BFF 聚合          │
│  来源: 后端 BFF 聚合（factor/portfolio/risk/backtest/strategy/monitor）│
│  端点: GET /api/v1/market_data/kline/{code}/markers?sources=...  │
│  目标: KLineChartArea.MarkerRenderer (Lightweight Charts API)    │
│  格式: { time, position, color, shape, text, source }           │
│  更新: TanStack Query 缓存 → WebSocket 实时推送                   │
├─────────────────────────────────────────────────────────────────┤
│  Channel 4: Overlay Lines Channel (因子叠加线)                   │
│  来源: factor (用户点击"叠K线")                                  │
│  目标: KLineChartArea.OverlayLineRenderer                        │
│  格式: { time, value, color, lineWidth, lineStyle }            │
│  更新: TanStack Query 缓存更新                                    │
├─────────────────────────────────────────────────────────────────┤
│  Channel 5: WebSocket Real-time Channel (实时推送)              │
│  来源: backend → WebSocket                                      │
│  目标: 所有面板（通过 queryClient.setQueryData()）                │
│  格式: { type: 'tick'|'alert'|'strategySignal'|'quoteBatch'|'news' } │
│  更新: WS message → 对应 Query Cache → UI re-render            │
└─────────────────────────────────────────────────────────────────┘
```

### 6.2 K 线 markers BFF 聚合（v3 核心变更）

```typescript
// shared/hooks/useKLineMarkers.ts
import { useQuery } from '@tanstack/react-query';
import { queryKeys } from '@/infrastructure/cache/queryKeys';
import { apiClient } from '@/shared/services/apiClient';
import { useKLineLayoutStore } from '@/shared/store/useKLineLayoutStore';

export function useKLineMarkers(symbol: string) {
  const markerFilters = useKLineLayoutStore((s) => s.markerFilters);

  // 根据筛选状态决定请求哪些来源
  const sources = Object.entries(markerFilters)
    .filter(([, enabled]) => enabled)
    .map(([source]) => source);

  return useQuery({
    queryKey: queryKeys.kline.markers(symbol, sources),
    queryFn: async () => {
      // ★ 调用后端 BFF 聚合接口（单一 HTTP 请求）
      const data = await apiClient.get(
        `/api/v1/market_data/kline/${symbol}/markers`,
        { params: { sources: sources.join(',') } }
      );
      return data;
    },
    staleTime: 0,
    refetchInterval: 5000,  // 5 秒轮询
    enabled: sources.length > 0,
  });
}
```

```typescript
// infrastructure/bff/klineMarkers.ts
// BFF 路由封装（对应后端 applications/kline/services.py）
import { apiClient } from '@/shared/services/apiClient';
import type { KLineMarker } from '@/shared/types/kline';

export class KLineMarkersBFF {
  static async aggregate(
    symbol: string,
    sources: string[],
    timeRange?: string
  ): Promise<KLineMarker[]> {
    const data = await apiClient.get<KLineMarker[]>(
      `/api/v1/market_data/kline/${symbol}/markers`,
      {
        params: {
          sources: sources.join(','),
          time_range: timeRange ?? '1Y',
        },
      }
    );
    return data;
  }
}
```

### 6.3 股票切换数据流详解（v3）

```typescript
// 当用户点击自选股中的 "比亚迪(SZ002594)" 时:

// Step 1: 更新两个 Store（GlobalStore + KLineDataStore）
const { setCurrentSymbol: setGlobalSymbol } = useGlobalStore();
const { setCurrentSymbol: setKLineSymbol } = useKLineDataStore();
setGlobalSymbol('SZ002594');
setKLineSymbol('SZ002594');  // K 线业务状态同步

// Step 2: 并行触发以下 Query 重新获取 (依赖 currentSymbol)
// 这些 Hook 在各自组件内部声明，自动响应 symbol 变化:

// CenterPanel.MarketInsight
useQuery(queryKeys.quote.detail('SZ002594'));           // 行情详情
useQuery(queryKeys.news.summary());                      // 新闻摘要(不变)

// CenterPanel.KLineWorkspace.StrategyMonitorPanel
useQuery(queryKeys.strategy.performance(activeStrategyId)); // 策略指标(该股票)

// CenterPanel.KLineWorkspace.KLineChartArea
useQuery(queryKeys.kline.data('SZ002594', 'DAY'));       // K线数据
useQuery(queryKeys.kline.markers('SZ002594', sources));  // ★ BFF 聚合 markers
useQuery(queryKeys.kline.overlayLines('SZ002594'));      // 叠加线

// RightPanel.SmartContext (以 factor 为例)
useQuery(queryKeys.factor.list());                         // 因子列表
useQuery(queryKeys.factor.correlation(selectedFactorIds));  // 相关性
```

### 6.4 WebSocket 数据同步（v3）

```typescript
// infrastructure/api/websocketSync.ts
import { queryClient } from '@/infrastructure/cache/queryClient';
import { queryKeys } from '@/infrastructure/cache/queryKeys';
import { useGlobalStore } from '@/shared/store/useGlobalStore';
import { useKLineLayoutStore } from '@/shared/store/useKLineLayoutStore';

export function setupWebSocketSync(ws: WebSocket) {
  ws.onmessage = (event) => {
    const message = JSON.parse(event.data);
    const { currentSymbol } = useGlobalStore.getState();
    const { markerFilters } = useKLineLayoutStore.getState();

    switch (message.type) {
      case 'tick': {
        // 实时行情 → 更新 K线最后一根 + 行情详情
        const { symbol, price, open, high, low, volume } = message.data;

        queryClient.setQueryData(
          queryKeys.kline.data(symbol, 'DAY'),
          (oldData: CandleData[] | undefined) => {
            if (!oldData?.length) return oldData;
            const newData = [...oldData];
            const lastCandle = { ...newData[newData.length - 1] };
            lastCandle.close = price;
            lastCandle.high = Math.max(lastCandle.high, price);
            lastCandle.low = Math.min(lastCandle.low, price);
            lastCandle.volume += volume;
            newData[newData.length - 1] = lastCandle;
            return newData;
          }
        );

        queryClient.setQueryData(
          queryKeys.quote.detail(symbol),
          (old: QuoteDetail | undefined) => old ? { ...old, price, high, low, volume } : old
        );
        break;
      }

      case 'alert': {
        // 预警触发 → 更新 markers + monitor alerts
        const { alertId, symbol: alertSymbol, severity, message: alertMsg, marker } = message.data;

        // 1. 添加到 K线 markers（仅当该来源已启用筛选）
        if (markerFilters.monitor) {
          queryClient.setQueryData(
            queryKeys.kline.markers(alertSymbol, Object.keys(markerFilters).filter(k => markerFilters[k as keyof typeof markerFilters])),
            (oldMarkers: KLineMarker[] | undefined) => [...(oldMarkers || []), marker]
          );
        }

        // 2. 添加到 monitor alerts
        queryClient.setQueryData(
          queryKeys.monitor.alerts(),
          (oldAlerts: Alert[] | undefined) => [
            { id: alertId, severity, message: alertMsg, timestamp: Date.now(), read: false },
            ...(oldAlerts || []),
          ]
        );

        // 3. 触发 K线闪光动画
        window.dispatchEvent(new CustomEvent('kline:alert-pulse', { detail: { alertId, marker } }));
        break;
      }

      case 'strategySignal': {
        // 策略信号 → 更新 markers + 策略信号列表
        const { strategyId, symbol: sigSymbol, signal, marker, pnl } = message.data;

        if (markerFilters.strategy) {
          queryClient.setQueryData(
            queryKeys.kline.markers(sigSymbol, Object.keys(markerFilters).filter(k => markerFilters[k as keyof typeof markerFilters])),
            (oldMarkers: KLineMarker[] | undefined) => [...(oldMarkers || []), marker]
          );
        }

        queryClient.setQueryData(
          queryKeys.strategy.signals(strategyId),
          (oldSignals: Signal[] | undefined) => [
            { id: crypto.randomUUID(), ...signal, timestamp: Date.now(), pnl },
            ...(oldSignals || []),
          ]
        );

        queryClient.invalidateQueries({
          queryKey: queryKeys.strategy.performance(strategyId)
        });
        break;
      }

      case 'news': {
        queryClient.setQueryData(
          queryKeys.news.feed('default'),
          (oldNews: NewsItem[] | undefined) => [
            { ...message.data, id: crypto.randomUUID(), receivedAt: Date.now() },
            ...(oldNews || []).slice(0, 19),
          ]
        );
        break;
      }

      case 'quoteBatch': {
        const quotes: Record<string, QuoteTick> = message.data;
        Object.entries(quotes).forEach(([sym, tick]) => {
          queryClient.setQueryData(queryKeys.quote.detail(sym), () => tick);
        });
        break;
      }
    }
  };
}
```

---

## 7. Smart Context 渲染机制

### 7.1 v3 注册表（领域专属组件，对齐 DDD v2 §6）

```typescript
// shared/config/smartContextRegistry.ts
import { lazy, ComponentType } from 'react';
import type { DomainType } from '@/shared/types/common';

interface SmartContextDescriptor {
  component: ComponentType<any>;
  label: string;
  dataDependencies: string[];  // 需要预加载的 Query Keys 前缀
}

// ★ v3: 组件从 domains/{x}/components/ 导入（领域专属）
const SMART_CONTEXT_REGISTRY: Record<DomainType, SmartContextDescriptor> = {
  'market-data': {
    component: lazy(() => import('@/domains/market-data/components/SmartContextPanel')),
    label: 'Stock Detail Card',
    dataDependencies: ['quote'],
  },
  'factor': {
    component: lazy(() => import('@/domains/factor/components/SmartContextPanel')),
    label: 'Factor Analysis Panel',
    dataDependencies: ['factor'],
  },
  'strategy': {
    component: lazy(() => import('@/domains/strategy/components/SmartContextPanel')),
    label: 'Strategy Monitor Panel',
    dataDependencies: ['strategy'],
  },
  'backtest': {
    component: lazy(() => import('@/domains/backtest/components/SmartContextPanel')),
    label: 'Backtest Result Panel',
    dataDependencies: ['backtest'],
  },
  'portfolio': {
    component: lazy(() => import('@/domains/portfolio/components/SmartContextPanel')),
    label: 'Position Management Panel',
    dataDependencies: ['portfolio'],
  },
  'monitor': {
    component: lazy(() => import('@/domains/monitor/components/SmartContextPanel')),
    label: 'Alert Dashboard',
    dataDependencies: ['monitor'],
  },
  'report': {
    component: lazy(() => import('@/domains/report/components/SmartContextPanel')),
    label: 'Report Library',
    dataDependencies: [],
  },
  'risk': {
    component: lazy(() => import('@/domains/risk/components/SmartContextPanel')),
    label: 'Risk Dashboard',
    dataDependencies: ['risk'],
  },
};

export function getSmartContextComponent(domain: DomainType): SmartContextDescriptor {
  return SMART_CONTEXT_REGISTRY[domain];
}

export function getAllDomains(): DomainType[] {
  return Object.keys(SMART_CONTEXT_REGISTRY) as DomainType[];
}
```

### 7.2 SmartContextContainer 实现（v3）

```tsx
// app/components/RightPanel.tsx 内的 SmartContextContainer
import { Suspense } from 'react';
import { useGlobalStore } from '@/shared/store/useGlobalStore';
import { getSmartContextComponent } from '@/shared/config/smartContextRegistry';
import { SmartContextSkeleton } from '@/shared/components/ui/SmartContextSkeleton';

export function SmartContextContainer() {
  const { currentDomain, currentSymbol } = useGlobalStore();
  const descriptor = getSmartContextComponent(currentDomain);

  const Component = descriptor.component;

  return (
    <div className="smart-context-container flex flex-col h-full">
      <div className="smart-context-header flex items-center justify-between p-3 border-b">
        <span className="context-title text-sm font-medium">{descriptor.label}</span>
        <span className="context-domain-badge text-xs px-2 py-1 rounded bg-muted">
          {currentDomain}
        </span>
      </div>

      <div className="smart-context-body flex-1 overflow-auto">
        <Suspense fallback={<SmartContextSkeleton />}>
          <Component
            domain={currentDomain}
            symbol={currentSymbol}
            onAction={handleContextAction}
          />
        </Suspense>
      </div>
    </div>
  );
}

function handleContextAction(action: string, payload?: any) {
  switch (action) {
    case 'add-to-kline-overlay':
      // 将选中因子的值叠加到K线图上
      window.dispatchEvent(new CustomEvent('kline:add-overlay-line', { detail: payload }));
      break;
    case 'navigate-to-domain':
      const { setCurrentDomain } = useGlobalStore.getState();
      setCurrentDomain(payload as DomainType);
      break;
    case 'open-stock-detail':
      const { setCurrentSymbol } = useGlobalStore.getState();
      setCurrentSymbol(payload as string);
      break;
  }
}
```

### 7.3 FeatureContent 动态加载（v3，同理）

```typescript
// shared/config/featureContentRegistry.ts
import { lazy, ComponentType } from 'react';
import type { DomainType } from '@/shared/types/common';

// ★ v3: 组件从 domains/{x}/components/ 导入（领域专属）
const FEATURE_CONTENT_REGISTRY: Record<DomainType, ComponentType<any>> = {
  'market-data': lazy(() => import('@/domains/market-data/components/FeatureContent')),
  'factor': lazy(() => import('@/domains/factor/components/FeatureContent')),
  'strategy': lazy(() => import('@/domains/strategy/components/FeatureContent')),
  'backtest': lazy(() => import('@/domains/backtest/components/FeatureContent')),
  'portfolio': lazy(() => import('@/domains/portfolio/components/FeatureContent')),
  'monitor': lazy(() => import('@/domains/monitor/components/FeatureContent')),
  'report': lazy(() => import('@/domains/report/components/FeatureContent')),
  'risk': lazy(() => import('@/domains/risk/components/FeatureContent')),
};

export function getFeatureContentComponent(domain: DomainType) {
  return FEATURE_CONTENT_REGISTRY[domain];
}
```

---

## 8. K 线中枢 BFF 聚合渲染

### 8.1 v3 BFF 聚合架构（对齐 DDD v2 §4.4 方案 A）

```
前端 useKLineMarkers(symbol)
  ↓ 单一 HTTP 请求
GET /api/v1/market_data/kline/{code}/markers?sources=factor,portfolio,risk,backtest,strategy,monitor
  ↓ 后端 applications/kline/services.py
KLineMarkerApplicationService.aggregateMarkers(code, sources)
  ├── domains/factor/services.py.get_markers()
  ├── domains/portfolio/services.py.get_markers()
  ├── domains/risk/services.py.get_markers()
  ├── domains/backtest/services.py.get_markers()
  ├── domains/strategy/services.py.get_signals()
  └── domains/alert/services.py.get_alerts()
  ↓ 合并去重 + 按时间排序
返回 KLineMarker[]
  ↓
前端 MarkerRenderer 渲染到 Lightweight Charts
```

### 8.2 v3 BFF 优势

| 维度 | v2（前端聚合） | v3（BFF 聚合） |
|---|---|---|
| DDD 合规 | ❌ 前端跨领域 import | ✅ 后端 application service 编排 |
| HTTP 请求数 | 5 个（每领域 1 个） | 1 个（BFF 聚合） |
| 缓存策略 | 5 个独立 Query Key | 1 个聚合 Query Key |
| 实时性 | 5 个独立 WS 推送 | 1 个聚合 WS 推送 |
| 后端缓存 | 无 | 可在后端做 Redis 缓存 |
| 权限控制 | 前端难以统一 | 后端统一控制 |

### 8.3 MarkerRenderer 实现（v3）

```tsx
// domains/market-data/components/MarkerRenderer.tsx
import { useEffect, useMemo } from 'react';
import type { SeriesMarker, Time } from 'lightweight-charts';
import { useKLineMarkers } from '@/shared/hooks/useKLineMarkers';
import { useKLineLayoutStore } from '@/shared/store/useKLineLayoutStore';
import { clusterMarkers } from '@/shared/utils/markerClustering';

interface MarkerRendererProps {
  series: ISeriesApi<'Candlestick'>;
  symbol: string;
}

export function MarkerRenderer({ series, symbol }: MarkerRendererProps) {
  const markerFilters = useKLineLayoutStore((s) => s.markerFilters);
  const { data: markers, isLoading } = useKLineMarkers(symbol);

  // 根据筛选状态过滤 markers
  const filteredMarkers = useMemo(() => {
    if (!markers) return [];
    return markers.filter((m) => markerFilters[m.source as keyof typeof markerFilters]);
  }, [markers, markerFilters]);

  // markers 聚类（>1000 时启用）
  const clusteredMarkers = useMemo(() => {
    if (filteredMarkers.length > 1000) {
      return clusterMarkers(filteredMarkers);
    }
    return filteredMarkers;
  }, [filteredMarkers]);

  // 转换为 Lightweight Charts 格式并设置
  useEffect(() => {
    const lwcMarkers: SeriesMarker<Time>[] = clusteredMarkers.map((m) => ({
      time: m.time as Time,
      position: m.position,
      color: m.color,
      shape: m.shape,
      text: m.text,
    }));
    series.setMarkers(lwcMarkers);
  }, [series, clusteredMarkers]);

  return null;  // 纯逻辑组件，无 UI
}
```

---

## 9. 自适应分栏渲染优化

### 9.1 v3 自适应尺寸原则（对齐 UI 线框 V2 §1.3）

**所有大模块不写死 UI 框大小，根据内部组件按钮自动扩展**：

| 模块 | v2 尺寸 | v3 尺寸（自适应） |
|---|---|---|
| LeftPanel | w: 260px 固定 | `w:auto, min:200px, max:280px` |
| RightPanel | w: 300px 固定 | `w:auto, min:240px, max:360px` |
| CenterPanel | flex:1 | `flex:1`（不变） |
| MarketInsight | h: 80px 固定 | `h:auto, max:200px, overflow-y:auto` |
| KLineWorkspace | min-h: 400px | `flex:1, min-h:300px` |
| StrategyMonitorPanel | w: 42% 固定 | `w:auto, min:28%, max:55%` |
| KLineChartArea | w: 58% 固定 | `flex:1, min:45%` |
| FeatureContent | flex:1 | `h:auto, min-h:200px` |
| TopBar | h: 56px 固定 | `h:auto, py:12px` |
| StatusBar | h: 28px 固定 | `h:auto, py:6px` |

### 9.2 v3 左右分栏实现（自适应版）

```tsx
// shared/components/kline/KLineWorkspace.tsx
import { Panel, PanelGroup, PanelResizeHandle } from 'react-resizable-panels';
import { useGlobalStore } from '@/shared/store/useGlobalStore';
import { useKLineLayoutStore } from '@/shared/store/useKLineLayoutStore';
import { StrategyMonitorPanel } from '@/domains/strategy/components/StrategyMonitorPanel';
import { KLineChartArea } from '@/domains/market-data/components/KLineChartArea';

interface KLineWorkspaceProps {
  symbol: string;
}

export function KLineWorkspace({ symbol }: KLineWorkspaceProps) {
  const { currentDomain, klineLeftRightRatio, setKlineLeftRightRatio } = useGlobalStore();
  const { collapsedByDomain } = useKLineLayoutStore();
  const isCollapsed = collapsedByDomain[currentDomain];

  // report 领域默认折叠 K 线
  if (isCollapsed) {
    return <KLineCollapseBar symbol={symbol} />;
  }

  return (
    <div className="kline-workspace flex flex-col h-full">
      <PanelGroup
        direction="horizontal"
        onLayout={(sizes: number[]) => {
          setKlineLeftRightRatio(sizes[0] / 100);
        }}
        className="flex-1"
      >
        {/* LEFT: Strategy Monitor Panel (自适应, min:28%, max:55%) */}
        <Panel
          defaultSize={klineLeftRightRatio * 100}
          minSize={28}
          maxSize={55}
          className="strategy-monitor-panel"
        >
          <StrategyMonitorPanel symbol={symbol} />
        </Panel>

        <PanelResizeHandle className="panel-resize-handle-horizontal w-1 bg-border hover:bg-primary/50 transition-colors cursor-col-resize" />

        {/* RIGHT: K-Line Chart Area (flex:1, min:45%) */}
        <Panel
          defaultSize={(1 - klineLeftRightRatio) * 100}
          minSize={45}
          className="kline-chart-area"
        >
          <KLineChartArea symbol={symbol} />
        </Panel>
      </PanelGroup>
    </div>
  );
}
```

### 9.3 StrategyMonitorPanel 渲染策略（v3 保持 v2）

左侧的策略监控面板使用 **HTML/CSS DOM 渲染**（非 Canvas）：

1. DOM 更适合文字密集型内容（胜率数字、预警文本、信号列表）
2. 方便添加交互效果（hover 高亮、点击跳转、tooltip）
3. 与右侧 Canvas K 线图分离，避免混合渲染的性能问题

```tsx
// domains/strategy/components/StrategyMonitorPanel.tsx
// 纯 React 组件，使用 Tailwind CSS 样式
// 内部 4 个子面板都是普通 div + text 组合
// 数据来源: TanStack Query hooks
// 更新频率:
//   - WinRateMatrix: 每 30s（策略引擎计算后推送）
//   - KeyMetrics: 每 30s
//   - AlertFeed: 实时 (WebSocket push)
//   - RecentSignals: 实时 (WebSocket push)
```

### 9.4 KLineChartArea 渲染策略（v3 保持 v2）

右侧 K 线图继续使用 **Lightweight Charts v5 (Canvas)**：

```tsx
// domains/market-data/components/KLineChartArea.tsx
// 核心: Lightweight Charts 包装器
// 性能关键点:
//   1. markers 数量控制 (>1000 时聚类，使用 shared/utils/markerClustering)
//   2. overlayLines 数量限制 (最多 5 条同时显示)
//   3. resize observer 监听容器大小变化
//   4. requestAnimationFrame 控制重绘频率
//   5. ★ v3: markers 通过 BFF 聚合获取（单一 Query Key）
```

### 9.5 跨分栏数据联动（v3 保持 v2）

当用户在 **StrategyMonitorPanel** 中点击某个信号或预警时：

```typescript
// domains/strategy/components/RecentSignalsList.tsx
function handleSignalClick(signal: Signal) {
  // 1. 高亮 K线图上的对应位置
  window.dispatchEvent(new CustomEvent('kline:seek-time', {
    detail: { time: signal.timestamp }
  }));

  // 2. 在 K线图上显示 tooltip
  window.dispatchEvent(new CustomEvent('kline:show-tooltip', {
    detail: {
      position: { x: signal.timestamp, price: signal.price },
      content: `${signal.action} @ ${signal.price} (P&L: ${signal.pnl})`
    }
  }));

  // 3. 可选: 在 K线图上临时高亮该信号的 marker
  highlightMarker(signal.markerId);
}
```

KLineChartArea 监听这些自定义事件并调用 Lightweight Charts API。

---

## 10. 性能优化策略（v3）

### 10.1 组件级优化（v3 保持 v2 + 新增）

| 优化技术 | 应用位置 | v3 变更 |
|---------|---------|---------|
| `React.memo` | WatchListItem, ModuleItem, MetricCard | 不变 |
| `useMemo` | markers 过滤/分组, 因子列表排序 | 不变 |
| `useCallback` | 事件处理函数 | 不变 |
| `lazy()` + `Suspense` | 8× FeatureContent + 8× SmartContext | ★ 从 `domains/{x}/components/` 导入 |
| `virtualizer` (@tanstack/react-virtual) | Watchlist, Factor List, Signal History | 不变 |
| ★ `useKLineLayoutStore` 选择器 | markerFilters 订阅 | v3 新增，避免 GlobalStore 重渲染 |

### 10.2 数据级优化（v3 BFF 聚合优势）

| 优化技术 | 应用位置 | v3 变更 |
|---------|---------|---------|
| `staleTime` 策略 | K线数据: 0, 因子IC: 5min, 策略绩效: 30s | 不变 |
| `refetchInterval` | K线: 5s, Quotes: 3s, Alerts: 实时(WS) | 不变 |
| `select` 选择器 | 各 Query Hook 只取需要的字段 | 不变 |
| `placeholderData` | K线图表在加载中显示上一次的数据 | 不变 |
| `keepPreviousData` | 切换股票时保持上一只股票的数据 | 不变 |
| ★ BFF 聚合 | markers 单一 Query Key | v3 新增，5 个请求合并为 1 个 |
| ★ 后端缓存 | BFF 接口可在后端做 Redis 缓存 | v3 新增 |

### 10.3 K 线渲染优化（v3 继承 v2 + 新增）

```typescript
// 继承 v2 的所有优化 + v3 新增:

// 1. StrategyMonitorPanel 与 KLineChartArea 的渲染隔离
//    - StrategyMonitor 是 DOM (60fps 无压力)
//    - KLineChart 是 Canvas (LW Charts 自己控制帧率)
//    - 两者不会互相阻塞

// 2. 左右分栏 resize 时的节流
//    - 拖拽过程中不重新计算 indicators
//    - 拖拽结束后一次性 resize chart

// 3. 胜率矩阵数据独立缓存
//    - WinRateMatrix 有自己的 Query Key
//    - 不随 K线 数据刷新而重新请求

// 4. ★ v3: markers BFF 聚合
//    - 5 个独立请求合并为 1 个 BFF 请求
//    - 减少 HTTP 开销和 WebSocket 推送数量
//    - 后端可做 Redis 缓存（5s TTL）

// 5. ★ v3: markerFilters 选择器优化
//    - useKLineLayoutStore((s) => s.markerFilters) 精准订阅
//    - 避免 GlobalStore 变化触发 MarkerRenderer 重渲染
```

---

## 11. 技术决策记录

### ADR-v3-001: 严格对齐 DDD v2 4 层架构

**状态**: 已接受 (2026-06-17)

**背景**:
- v2 渲染架构有 6 层（Presentation + Smart Context Layer + K-Line Dual-Core Layer + Domain + Shared + Infrastructure）
- DDD v2 §2 严格 4 层（app + domains + shared + infrastructure），与后端镜像
- v2 的"Smart Context Layer"和"K-Line Dual-Core Layer"破坏了 4 层镜像

**决策**:
v3 严格对齐 DDD v2 4 层架构：
1. Smart Context 组件归属 `domains/{x}/components/SmartContextPanel.tsx`（领域专属）
2. FeatureContent 组件归属 `domains/{x}/components/FeatureContent.tsx`（领域专属）
3. K 线外壳组件归属 `shared/components/kline/`（8 领域共用）
4. K 线渲染内核归属 `domains/market-data/engine/`（业务专属）
5. StrategyMonitorPanel 归属 `domains/strategy/components/`（策略专属）
6. WinRateMatrix 归属 `domains/factor/components/`（因子专属）

**后果**:
- ✅ 与后端 v2 4 层完全镜像
- ✅ 领域边界清晰，组件归属明确
- ✅ 跨领域 import 禁止（DDD v2 §8.2）
- ⚠️ 组件分散在 8 个领域目录，需要注册表统一管理

### ADR-v3-002: K 线 markers 采用 BFF 聚合

**状态**: 已接受 (2026-06-17)

**背景**:
- v2 的 MarkerRenderer 直接 import 5 个领域的 queryKeys，违反 DDD v2 §8.2
- 前端跨领域 import 导致组件耦合，难以独立测试

**决策**:
v3 采用 DDD v2 §4.4 方案 A（后端 BFF 聚合）：
1. 前端 `useKLineMarkers(symbol)` 调用单一 BFF 接口
2. 后端 `applications/kline/services.py` 编排 6 个领域
3. 前端不跨领域 import，DDD 合规

**后果**:
- ✅ DDD 合规，前端不跨领域
- ✅ HTTP 请求数从 5 个减少到 1 个
- ✅ 后端可做 Redis 缓存
- ⚠️ 需要后端实现 BFF 接口（额外工作量）

### ADR-v3-003: K 线状态拆分为 UI 状态 + 业务状态

**状态**: 已接受 (2026-06-17)

**背景**:
- v2 的 GlobalStore 混了导航状态、布局状态、K 线状态、watchlist 状态
- K 线状态既包含 UI 状态（折叠/高度）又包含业务状态（symbol/period/adjustment）
- DDD v2 §4.3 明确要求拆分

**决策**:
v3 将 K 线状态拆分为两个 Store：
1. `shared/store/useKLineLayoutStore.ts` — UI 状态（折叠/高度/markerFilters）
2. `domains/market-data/store/useKLineDataStore.ts` — 业务状态（symbol/period/adjustment/indicators）

**后果**:
- ✅ UI 状态与业务状态分离，职责清晰
- ✅ useKLineLayoutStore 可被 8 领域共享（shared 层）
- ✅ useKLineDataStore 仅 market-data 领域使用（domain 层）
- ⚠️ 需要同步两个 Store 的 currentSymbol（通过 GlobalStore 中转）

### ADR-v3-004: 自适应尺寸（不写死 px）

**状态**: 已接受 (2026-06-17)

**背景**:
- v2 写死了大量 px（TopBar 56px, LeftSidebar 260px, RightPanel 300px, MarketInsight 80px）
- 用户明确要求"所有大模块都不要写死UI框大小"

**决策**:
v3 所有大模块采用自适应尺寸：
1. `w:auto, h:auto`（按内容自动扩展）
2. 仅设置 `min-w/min-h` 保证可用性，`max-w/max-h` 防止过大
3. 按钮 `h:auto, px:12px, py:6px`

**后果**:
- ✅ 满足用户"不写死 UI 框大小"要求
- ✅ 不同分辨率自适应
- ⚠️ 需要更精细的 CSS 控制（flex/min/max 组合）

### ADR-v3-005: 保持 v2 的 Smart Context 注册表机制

**状态**: 已接受 (2026-06-17)

**背景**:
- v2 的 Smart Context 注册表 + lazy loading 机制成熟
- v3 仅需将组件归属从扁平 `components/right-panel/smart-context/` 改为领域专属 `domains/{x}/components/`

**决策**:
v3 保持 v2 的注册表机制，仅调整组件导入路径：
1. `shared/config/smartContextRegistry.ts` — 注册表
2. `shared/config/featureContentRegistry.ts` — FeatureContent 注册表
3. 组件从 `domains/{x}/components/` 导入（领域专属）

**后果**:
- ✅ 保持 v2 的懒加载和代码分割优势
- ✅ 组件归属对齐 DDD v2
- ✅ 注册表统一管理，切换领域时无缝替换

---

## 12. 实施路线图

### Phase 1: DDD v2 架构对齐（Week 1-2）

- [ ] 创建 `shared/components/kline/`（KLineSection/CollapseBar/Workspace/MarketInsight/MarkerLegend）
- [ ] 创建 `shared/store/useKLineLayoutStore.ts`
- [ ] 创建 `shared/types/kline.ts`（KLineMarker/OverlayLine/OverlayStock）
- [ ] 创建 `shared/utils/markerClustering.ts`
- [ ] 创建 `infrastructure/cache/queryKeys.ts`（分层 Query Keys）
- [ ] 重构 `useGlobalStore`（精简为导航 + 布局）
- [ ] 创建 `domains/market-data/store/useKLineDataStore.ts`
- [ ] 创建 `shared/config/smartContextRegistry.ts` + `featureContentRegistry.ts`

### Phase 2: 后端 BFF 实现（Week 2-3）

- [ ] 后端实现 `applications/kline/services.py`（KLineMarkerApplicationService）
- [ ] 后端实现 `GET /api/v1/market_data/kline/{code}/markers` 端点
- [ ] 后端编排 6 个领域（factor/portfolio/risk/backtest/strategy/alert）
- [ ] 后端 Redis 缓存（5s TTL）
- [ ] 前端创建 `infrastructure/bff/klineMarkers.ts`
- [ ] 前端创建 `shared/hooks/useKLineMarkers.ts`

### Phase 3: 8 领域组件迁移（Week 3-5）

- [ ] market-data：FeatureContent + SmartContextPanel + MarkerRenderer + KLineChartArea
- [ ] factor：FeatureContent + SmartContextPanel + WinRateMatrix + FactorMarkerAdapter
- [ ] strategy：FeatureContent + SmartContextPanel + StrategyMonitorPanel + StrategyMonitorOverlay
- [ ] backtest：FeatureContent + SmartContextPanel + BacktestMarkerAdapter
- [ ] portfolio：FeatureContent + SmartContextPanel + PortfolioMarkerAdapter
- [ ] monitor：FeatureContent + SmartContextPanel + AlertMarkerAdapter + AlertFeed
- [ ] report：FeatureContent + SmartContextPanel + klineSnapshot
- [ ] risk：FeatureContent + SmartContextPanel + RiskMarkerAdapter

### Phase 4: 自适应分栏 + 布局（Week 5-6）

- [ ] 实现 `shared/components/kline/KLineWorkspace.tsx`（左右分栏 + 自适应）
- [ ] 实现 `app/components/AppLayout.tsx`（三栏三段式 + 自适应）
- [ ] 集成 `react-resizable-panels`（3 条可拖拽分隔线）
- [ ] 实现 TopBar/LeftSidebar/CenterPanel/RightPanel/StatusBar
- [ ] 实现 MarketInsight（市场消息面）

### Phase 5: 数据流 + WebSocket（Week 6-7）

- [ ] 实现 5 通道数据流（Symbol/Domain/Markers/OverlayLines/WebSocket）
- [ ] 实现 WebSocket 同步（tick/alert/strategySignal/news/quoteBatch）
- [ ] 实现 markers BFF 聚合端到端验证
- [ ] 实现跨分栏联动（点击信号 → K 线定位）

### Phase 6: 性能优化 + 测试（Week 7-8）

- [ ] 性能优化（虚拟滚动、memo、query 优化、BFF 缓存）
- [ ] 交互打磨（动画过渡、hover 效果、快捷键）
- [ ] 响应式适配（断点测试、小屏幕降级）
- [ ] E2E 测试（8 领域切换 + 股票切换 + 所有面板交互）
- [ ] 性能测试（markers > 1000 时 60fps、内存占用、WebSocket 延迟）
- [ ] 无障碍审计（WCAG AA 合规检查）

---

**文档版本**: V7.0 - Smart Workspace v3 渲染架构（DDD v2 对齐版）
**最后更新**: 2026-06-17
**作者**: Software Architect Agent + UI Designer Agent
**审查者**: 待审
**状态**: 待评审
**配套文档**:
- [10_UI线框设计_SmartWorkspace_v3.md](./10_UI线框设计_SmartWorkspace_v3.md)（UI 线框 V3）
- [前端DDD架构与各领域设计-v2.md](../API架构升级/前端DDD架构与各领域设计-v2.md)（前端架构 V2）
- [09_渲染架构设计_SmartWorkspace_v2.md](./09_渲染架构设计_SmartWorkspace_v2.md)（v2 前版渲染架构）
- [09_UI线框设计_SmartWorkspace_v2.md](./09_UI线框设计_SmartWorkspace_v2.md)（v2 前版 UI 线框）
