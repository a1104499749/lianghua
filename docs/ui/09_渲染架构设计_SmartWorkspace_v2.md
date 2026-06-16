# 文档9/2：Lianghua 量化分析系统 — 前端渲染架构设计（Smart Workspace v2）

> **版本**: V6.0（Smart Workspace v2 — K线左右分栏适配版）
> **日期**: 2026-06-17
> **作者**: UI Designer Agent + Software Architect Agent
> **关联文档**:
> - `09_UI线框设计_SmartWorkspace_v2.md`（v2 UI 线框设计）
> - `08_渲染架构设计_K线中枢版.md`（v1 前版渲染架构）
> - `前端DDD架构与各领域设计-v1.md`（前端 DDD 架构）
> - `06_UI设计方案_Quant_Terminal_Pro.md`（Quant Terminal Pro 设计系统）

---

## 目录

1. [架构概述](#1-架构概述)
2. [v2 组件树结构](#2-v2-组件树结构)
3. [状态管理架构（v2）](#3-状态管理架构v2)
4. [数据流转架构（v2）](#4-数据流转架构v2)
5. [Smart Context 渲染机制](#5-smart-context-渲染机制)
6. [K线左右分栏渲染优化](#6-k线左右分栏渲染优化)
7. [性能优化策略（v2）](#7-性能优化策略v2)
8. [技术决策记录](#8-技术决策记录)
9. [实施路线图](#9-实施路线图)

---

## 1. 架构概述

### 1.1 架构分层（4层 + Smart Context Layer）

```
┌─────────────────────────────────────────────────────────────┐
│                    Presentation Layer                        │
│  (AppLayout / TopBar / LeftSidebar(3-section)              │
│   / CenterPanel(3-section) / RightPanel(2-section)         │
│   / StatusBar)                                             │
├─────────────────────────────────────────────────────────────┤
│                    Smart Context Layer (NEW)                 │
│  (8个领域各自的 SmartContextPanel 组件                       │
│   根据 currentDomain 动态渲染到 RightPanel)                  │
├─────────────────────────────────────────────────────────────┤
│                    K-Line Dual-Core Layer                    │
│  (StrategyMonitorPanel[LEFT] + KLineChartArea[RIGHT]        │
│   + WinRateMatrix + AlertFeed + MarkerRenderer)             │
├─────────────────────────────────────────────────────────────┤
│                    Domain Layer                              │
│  (8个领域的 FeatureContent 组件 + 领域 Hooks)                │
├─────────────────────────────────────────────────────────────┤
│                    Shared Layer                              │
│  (共享类型 / Utils / Hooks / Constants / API Client)          │
├─────────────────────────────────────────────────────────────┤
│                    Infrastructure Layer                      │
│  (API Client / WebSocket Client / Cache / Persistence)       │
└─────────────────────────────────────────────────────────────┘
```

### 1.2 v1→v2 架构变更清单

| 变更项 | v1 (K线中枢) | v2 (Smart Workspace) | 影响 |
|--------|-------------|---------------------|------|
| **LeftSidebar** | 领域导航列表 | 自选股三段式 | 全新组件 |
| **CenterPanel** | KLineSection(上) + FeatureContent(下) | MarketInsight + K线左右分栏 + FeatureContent | KLineWorkspace 重构为左右分栏 |
| **KLine布局** | 上下堆叠 | **左右分栏** (StrategyMonitor LEFT 42% + KLineChart RIGHT 58%) | 核心变化 |
| **RightPanel** | 固定领域内容 | **智能上下文** (动态切换) | 新增注册+路由机制 |
| **新增区域** | 无 | **MarketInsight** 消息面 | 新组件 |
| **Zustand Store** | KLineStore (collapse/height) | **GlobalStore** (domain/symbol/symbolContext) | Store 重构 |

### 1.3 技术栈映射

| 层级 | 技术选型 | v2 特殊适配 |
|------|---------|------------|
| **Presentation** | React 18.3 + TS 5.6 | 左右分栏用 CSS Grid/Flexbox，拖拽用 react-resizable-panels |
| **State Mgmt** | TanStack Query v5 + Zustand v5 | 新增 GlobalStore 管理跨面板状态；Query Key 按 domain+symbol 分层 |
| **Styling** | Tailwind CSS 3.4 + shadcn/ui | 区域颜色编码映射到 Tailwind 自定义颜色 |
| **Charting** | Lightweight Charts v5 | 左右分栏：StrategyMonitor 用 HTML/CSS 渲染，K线用 LW Charts canvas |
| **Drag Resize** | react-resizable-panels | 3条分隔线（MarketInsight/KLine、KLine/FeatureContent、StrategyMonitor/KLineChart） |
| **Build** | Vite 6.0 | Code Split: 8个 FeatureContent + 8个 SmartContext 按需加载 |

---

## 2. v2 组件树结构

### 2.1 完整组件树

```
App
├── QuantumBackground (量子背景动画)
├── AppLayout (根布局)
│   ├── TopBar (h:56px, fixed)
│   │   ├── Logo
│   │   ├── GlobalSearchInput
│   │   ├── DomainNav (8领域导航)
│   │   ├── NotificationBell
│   │   └── UserAvatar
│   │
│   ├── MainContentArea (flex:1, 横向三栏)
│   │   │
│   │   ├── LeftSidebar (w:260px, 可折叠到48px图标模式)
│   │   │   ├── WatchlistSection (Section 1, h:flex)
│   │   │   │   ├── WatchlistHeader (自选股/持仓/关注 Tabs)
│   │   │   │   ├── StockSearchInput (搜索框)
│   │   │   │   └── WatchlistVirtualList (虚拟滚动列表)
│   │   │   │       └── WatchListItem × N (每个股票项)
│   │   │   │
│   │   │   ├── QuickActionsSection (Section 2, h:52px)
│   │   │   │   └── QuickActionButton × 4 (K/F/P/R)
│   │   │   │
│   │   │   └── ModulesSection (Section 3, h:flex)
│   │   │       ├── ModuleItem × 9 (功能模块入口)
│   │   │       └── RefreshButton (一键刷新)
│   │   │
│   │   ├── CenterPanel (flex:1)
│   │   │   │
│   │   │   ├── MarketInsight (Section 1, h:80px default, collapsible)
│   │   │   │   ├── InsightHeader (标题行 + 偏好/自选按钮)
│   │   │   │   ├── MarketSummaryBar (大盘指数摘要)
│   │   │   │   └── NewsTicker (滚动快讯)
│   │   │   │
│   │   │   ├── ResizableDivider (drag: vertical)
│   │   │   │
│   │   │   ├── KLineWorkspace (Section 2, min-h:400px)
│   │   │   │   │   ★ 左右分栏 (PanelGroup horizontal)
│   │   │   │   │
│   │   │   │   ├── StrategyMonitorPanel (LEFT, w:42%)
│   │   │   │   │   ├── WinRateMatrix (胜率矩阵卡片)
│   │   │   │   │   ├── KeyMetricsCard (关键指标卡)
│   │   │   │   │   ├── AlertFeed (预警信息流)
│   │   │   │   │   └── RecentSignalsList (最近信号列表)
│   │   │   │   │
│   │   │   │   ├── PanelDivider (可拖拽, horizontal)
│   │   │   │   │
│   │   │   │   └── KLineChartArea (RIGHT, w:58%)
│   │   │   │       ├── LightweightChartWrapper
│   │   │   │       │   ├── CandlestickSeries (主图)
│   │   │   │       │   ├── OverlayIndicatorSeries (MA/BOLL/SAR)
│   │   │   │       │   ├── MarkerRenderer (买卖标记)
│   │   │   │       │   ├── OverlayLineRenderer (因子叠加线)
│   │   │   │       │   └── StrategyMonitorOverlay (策略浮层)
│   │   │   │       └── KLineToolbar (工具栏)
│   │   │   │
│   │   │   ├── ResizableDivider (drag: vertical)
│   │   │   │
│   │   │   └── FeatureContent (Section 3, flex:1)
│   │   │       └── <CurrentDomainFeature /> (动态组件)
│   │   │           ├── market-data → MarketDataDetailView
│   │   │           ├── factor → FactorAnalysisWorkspace
│   │   │           ├── strategy → StrategyEditorPanel
│   │   │           ├── backtest → BacktestConfigResult
│   │   │           ├── portfolio → PositionManagementView
│   │   │           ├── monitor → AlertManagementView
│   │   │           ├── report → ReportLibraryView
│   │   │           └── risk → RiskDashboardView
│   │   │
│   │   └── RightPanel (w:300px, 可折叠到0)
│   │       │
│   │       ├── SettingsSection (Section 1, h:140px fixed)
│   │       │   ├── GlobalConfigCard (主题/语言/API)
│   │       │   └── QuickNotesCard (快速笔记)
│   │       │
│   │       └── SmartContextContainer (Section 2, flex:1)
│   │           └── <CurrentDomainSmartCtx /> (动态组件)
│   │               ├── market-data → MarketDataDetailCard
│   │               ├── factor → FactorAnalysisPanel
│   │               ├── strategy → StrategyContextPanel
│   │               ├── backtest → BacktestResultPanel
│   │               ├── portfolio → PositionMgmtPanel
│   │               ├── monitor → AlertDashboard
│   │               ├── report → ReportLibrary
│   │               └── risk → RiskDashboard
│   │
│   └── StatusBar (h:28px)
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

### 2.2 关键组件接口

#### AppLayout

```tsx
interface AppLayoutProps {
  children?: React.ReactNode;
}

// 内部状态由 GlobalStore 驱动
// 不需要 props 传递布局状态
```

#### KLineWorkspace（核心组件）

```tsx
interface KLineWorkspaceProps {
  symbol: string;
  // 以下从 GlobalStore 自动获取，不需要 props:
  // - currentDomain
  // - klineType
  // - leftRightSplitRatio (默认 0.42)
}
```

#### SmartContextContainer

```tsx
interface SmartContextContainerProps {
  domain: DomainType;
  symbol: string;
  // 内部根据 domain 从 SMART_CONTEXT_REGISTRY 获取对应组件
}
```

---

## 3. 状态管理架构（v2）

### 3.1 状态分层总览

```
┌─────────────────────────────────────────────────────────────┐
│  Layer 1: Server State (TanStack Query)                     │
│  ├─ 股票实时行情     queryKey: ['quote', symbol]            │
│  ├─ K线OHLCV数据    queryKey: ['kline', symbol, period]     │
│  ├─ Markers数据      queryKey: ['markers', symbol, sources]  │
│  ├─ 因子数据         queryKey: ['factors', symbol]           │
│  ├─ 策略信号         queryKey: ['signals', strategyId]       │
│  ├─ 回测结果         queryKey: ['backtest', runId]           │
│  ├─ 持仓数据         queryKey: ['portfolio']                 │
│  ├─ 预警数据         queryKey: ['alerts']                    │
│  └─ 新闻/消息面数据  queryKey: ['news', preferences]         │
├─────────────────────────────────────────────────────────────┤
│  Layer 2: UI State (Zustand — GlobalStore)                   │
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
│  Layer 3: URL State (nuqs)                                     │
│  ├─ ?domain=market-data                                       │
│  ├─ ?symbol=SZ002594                                          │
│  ├─ ?insight=true (MarketInsight展开)                          │
│  └─ ?klineRatio=0.42                                         │
├─────────────────────────────────────────────────────────────┤
│  Layer 4: Persistent State (localStorage)                     │
│  ├─ userPreferences (主题/语言/刷新频率/自选分组)               │
│  ├─ watchlist (自选股列表 + 排序)                              │
│  ├─ quickNotes (快速笔记)                                      │
│  └─ layoutSizes (各区域尺寸记忆)                                │
└─────────────────────────────────────────────────────────────┘
```

### 3.2 GlobalStore（Zustand，v2核心Store）

```typescript
// src/store/globalStore.ts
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
  marketInsightHeight: number;       // default: 80, min: 0, max: 200
  setMarketInsightHeight: (h: number) => void;

  klineWorkspaceMinHeight: number;   // default: 400, min: 300
  
  featureContentMinHeight: number;   // default: 200, min: 150

  klineLeftRightRatio: number;       // default: 0.42 (StrategyMonitor : KLineChart)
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
        // Navigation
        currentDomain: 'market-data',
        setCurrentDomain: (domain) => set({ currentDomain: domain }),
        
        currentSymbol: 'SZ002594',
        setCurrentSymbol: (symbol) => set({ currentSymbol: symbol }),

        // Panels
        leftSidebarCollapsed: false,
        toggleLeftSidebar: () => set((s) => ({ leftSidebarCollapsed: !s.leftSidebarCollapsed })),
        
        rightPanelVisible: true,
        toggleRightPanel: () => set((s) => ({ rightPanelVisible: !s.rightPanelVisible })),

        // Sizes
        marketInsightHeight: 80,
        setMarketInsightHeight: (h) => set({ marketInsightHeight: Math.max(0, Math.min(200, h)) }),
        
        klineWorkspaceMinHeight: 400,
        featureContentMinHeight: 200,

        klineLeftRightRatio: 0.42,
        setKlineLeftRightRatio: (ratio) => set({ klineLeftRightRatio: Math.max(0.25, Math.min(0.6, ratio)) }),

        // Watchlist
        watchlistActiveTab: 'watchlist',
        setWatchlistActiveTab: (tab) => set({ watchlistActiveTab: tab as any }),
        
        watchlistSortBy: 'change',
        setWatchlistSortBy: (by) => set({ watchlistSortBy: by as any }),
      }),
      {
        name: 'global-store-v2',
        partialize: (state) => ({
          // 只持久化用户偏好相关的状态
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
    { name: 'GlobalStore-v2' }
  )
);
```

### 3.3 TanStack Query Key 设计（v2）

```typescript
// src/query/queryKeys.ts

export const queryKeys = {
  // === Stock Data ===
  quote: {
    detail: (symbol: string) => ['quote', 'detail', symbol] as const,
    realtime: (symbols: string[]) => ['quote', 'realtime', symbols.join(',')] as const,
    tick: (symbol: string) => ['quote', 'tick', symbol] as const,
  },

  // === K-Line ===
  kline: {
    ohlcv: (symbol: string, period: string) => ['kline', 'ohlcv', symbol, period] as const,
    markers: (symbol: string, timeRange: string, sources?: string[]) =>
      ['kline', 'markers', symbol, timeRange, ...(sources || ['all'])] as const,
    overlayLines: (symbol: string) => ['kline', 'overlayLines', symbol] as const,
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

## 4. 数据流转架构（v2）

### 4.1 数据流通道（v2版 — 5通道）

```
┌─────────────────────────────────────────────────────────────────┐
│  Channel 1: Symbol Switch Channel (股票切换)                     │
│  触发: 用户点击自选股 / 搜索选择                                   │
│  流向: GlobalStore.currentSymbol 更新                             │
│     → CenterPanel 所有 Section 并行更新                          │
│     → RightPanel.SmartContext 更新                               │
├─────────────────────────────────────────────────────────────────┤
│  Channel 2: Domain Switch Channel (领域切换)                     │
│  触发: 用户点击 TopBar 导航 / LeftSidebar 功能模块                │
│  流向: GlobalStore.currentDomain 更新                             │
│     → CenterPanel.FeatureContent 组件替换                        │
│     → RightPanel.SmartContext 组件替换                            │
│     → KLineWorkspace.StrategyMonitorPanel 内容更新               │
│     → URL State 同步 (?domain=xxx)                               │
├─────────────────────────────────────────────────────────────────┤
│  Channel 3: K-Line Markers Channel (K线标记)                     │
│  来源: factor / portfolio / risk / backtest / strategy           │
│  目标: KLineChartArea.Markers (Lightweight Charts API)           │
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
│  格式: { type: 'tick'|'alert'|'strategySignal'|'quoteBatch' }  │
│  更新: WS message → 对应 Query Cache → UI re-render            │
└─────────────────────────────────────────────────────────────────┘
```

### 4.2 股票切换数据流详解

```typescript
// 当用户点击自选股中的 "比亚迪(SZ002594)" 时:

// Step 1: 更新 GlobalStore
const { setCurrentSymbol } = useGlobalStore();
setCurrentSymbol('SZ002594');

// Step 2: 并行触发以下 Query 重新获取 (依赖 currentSymbol)
// 这些 Hook 在各自组件内部声明，自动响应 symbol 变化:

// CenterPanel.MarketInsight
useQuery(queryKeys.quote.detail('SZ002594'));           // 行情详情
useQuery(queryKeys.news.summary());                      // 新闻摘要(不变)

// CenterPanel.KLineWorkspace.StrategyMonitorPanel
useQuery(queryKeys.strategy.performance(activeStrategyId)); // 策略指标(该股票)

// CenterPanel.KLineWorkspace.KLineChartArea
useQuery(queryKeys.kline.ohlcv('SZ002594', 'DAY'));       // K线数据
useQuery(queryKeys.kline.markers('SZ002594', '1Y'));       // 所有markers
useQuery(queryKeys.kline.overlayLines('SZ002594'));        // 叠加线

// RightPanel.SmartContext (以 factor 为例)
useQuery(queryKeys.factor.list());                         // 因子列表
useQuery(queryKeys.factor.correlation(selectedFactorIds));  // 相关性
```

### 4.3 WebSocket 数据同步（v2）

```typescript
// src/query/websocketSync.ts
import { queryClient } from './queryClient';
import { queryKeys } from './queryKeys';
import { useGlobalStore } from '../store/globalStore';

export function setupWebSocketSync(ws: WebSocket) {
  ws.onmessage = (event) => {
    const message = JSON.parse(event.data);
    const { currentSymbol } = useGlobalStore.getState();

    switch (message.type) {
      case 'tick': {
        // 实时行情 → 更新 K线最后一根 + 行情详情
        const { symbol, price, open, high, low, volume } = message.data;
        
        // 更新 K线 OHLCV
        queryClient.setQueryData(
          queryKeys.kline.ohlcv(symbol, 'DAY'),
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
        
        // 更新行情详情
        queryClient.setQueryData(
          queryKeys.quote.detail(symbol),
          (old: QuoteDetail | undefined) => old ? { ...old, price, high, low, volume } : old
        );

        // 如果当前选中的是这个股票，更新自选股显示价格
        if (symbol === currentSymbol) {
          // 触发自选股列表的局部重渲染（通过乐观更新）
        }
        break;
      }

      case 'alert': {
        // 预警触发 → 更新 markers + monitor alerts + 策略监控面板
        const { alertId, symbol: alertSymbol, severity, message, marker } = message.data;
        
        // 1. 添加到 K线 markers
        queryClient.setQueryData(
          queryKeys.kline.markers(alertSymbol, '1Y'),
          (oldMarkers: Marker[] | undefined) => [...(oldMarkers || []), marker]
        );
        
        // 2. 添加到 monitor alerts
        queryClient.setQueryData(
          queryKeys.monitor.alerts(),
          (oldAlerts: Alert[] | undefined) => [
            { id: alertId, severity, message, timestamp: Date.now(), read: false },
            ...(oldAlerts || []),
          ]
        );

        // 3. 触发 K线闪光动画 (通过事件总线)
        window.dispatchEvent(new CustomEvent('kline:alert-pulse', { detail: { alertId, marker } }));
        break;
      }

      case 'strategySignal': {
        // 策略信号 → 更新 markers + 策略监控面板 + 最近信号列表
        const { strategyId, symbol: sigSymbol, signal, marker, pnl } = message.data;
        
        // 1. 添加到 K线 markers
        queryClient.setQueryData(
          queryKeys.kline.markers(sigSymbol, '1Y'),
          (oldMarkers: Marker[] | undefined) => [...(oldMarkers || []), marker]
        );

        // 2. 添加到策略信号列表
        queryClient.setQueryData(
          queryKeys.strategy.signals(strategyId),
          (oldSignals: Signal[] | undefined) => [
            { id: crypto.randomUUID(), ...signal, timestamp: Date.now(), pnl },
            ...(oldSignals || []),
          ]
        );

        // 3. 更新胜率矩阵（如果需要重新计算）
        queryClient.invalidateQueries({ 
          queryKey: queryKeys.strategy.performance(strategyId) 
        });
        break;
      }

      case 'news': {
        // 新闻更新 → 更新 MarketInsight 的新闻ticker
        queryClient.setQueryData(
          queryKeys.news.feed('default'),
          (oldNews: NewsItem[] | undefined) => [
            { ...message.data, id: crypto.randomUUID(), receivedAt: Date.now() },
            ...(oldNews || []).slice(0, 19), // 保持最新20条
          ]
        );
        break;
      }

      case 'quoteBatch': {
        // 批量行情更新 → 批量更新自选股价格
        const quotes: Record<string, QuoteTick> = message.data;
        Object.entries(quotes).forEach(([sym, tick]) => {
          queryClient.setQueryData(
            queryKeys.quote.detail(sym),
            () => tick
          );
        });
        break;
      }
    }
  };
}
```

---

## 5. Smart Context 渲染机制

### 5.1 组件注册与动态加载

```typescript
// src/components/right-panel/smart-context/registry.ts
import { lazy, ComponentType } from 'react';
import { DomainType } from '@/types';

interface SmartContextDescriptor {
  component: ComponentType<any>;
  label: string;
  dataDependencies: string[];  // 需要预加载的 Query Keys 前缀
}

const SMART_CONTEXT_REGISTRY: Record<DomainType, SmartContextDescriptor> = {
  'market-data': {
    component: lazy(() => import('./MarketDataDetailCard').then(m => ({ default: m.MarketDataDetailCard })),
    label: 'Stock Detail Card',
    dataDependencies: ['quote'],
  },
  'factor': {
    component: lazy(() => import('./FactorAnalysisPanel').then(m => ({ default: m.FactorAnalysisPanel })),
    label: 'Factor Analysis Panel',
    dataDependencies: ['factor'],
  },
  'strategy': {
    component: lazy(() => import('./StrategyContextPanel').then(m => ({ default: m.StrategyContextPanel })),
    label: 'Strategy Monitor Panel',
    dataDependencies: ['strategy'],
  },
  'backtest': {
    component: lazy(() => import('./BacktestResultPanel').then(m => ({ default: m.BacktestResultPanel })),
    label: 'Backtest Result Panel',
    dataDependencies: ['backtest'],
  },
  'portfolio': {
    component: lazy(() => import('./PositionMgmtPanel').then(m => ({ default: m.PositionMgmtPanel })),
    label: 'Position Management Panel',
    dataDependencies: ['portfolio'],
  },
  'monitor': {
    component: lazy(() => import('./AlertDashboard').then(m => ({ default: m.AlertDashboard })),
    label: 'Alert Dashboard',
    dataDependencies: ['monitor'],
  },
  'report': {
    component: lazy(() => import('./ReportLibrary').then(m => ({ default: m.ReportLibrary })),
    label: 'Report Library',
    dataDependencies: [],
  },
  'risk': {
    component: lazy(() => import('./RiskDashboard').then(m => ({ default: m.RiskDashboard })),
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

### 5.2 SmartContextContainer 实现

```tsx
// src/components/right-panel/SmartContextContainer.tsx
import { Suspense } from 'react';
import { useGlobalStore } from '@/store/globalStore';
import { getSmartContextComponent } from './registry';
import { SmartContextSkeleton } from './SmartContextSkeleton';

export function SmartContextContainer() {
  const { currentDomain, currentSymbol } = useGlobalStore();
  const descriptor = getSmartContextComponent(currentDomain);
  
  const Component = descriptor.component;

  return (
    <div className="smart-context-container">
      <div className="smart-context-header">
        <span className="context-title">{descriptor.label}</span>
        <span className="context-domain-badge">{currentDomain}</span>
      </div>
      
      <Suspense fallback={<SmartContextSkeleton />}>
        <Component 
          domain={currentDomain} 
          symbol={currentSymbol} 
          onAction={handleContextAction}
        />
      </Suspense>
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
      // 切换到另一个领域
      const { setCurrentDomain } = useGlobalStore.getState();
      setCurrentDomain(payload as DomainType);
      break;
    case 'open-stock-detail':
      // 切换到该股票
      const { setCurrentSymbol } = useGlobalStore.getState();
      setCurrentSymbol(payload as string);
      break;
  }
}
```

### 5.3 FeatureContent 动态加载（同理）

FeatureContent 使用完全相同的注册+懒加载模式：

```typescript
// src/components/center-panel/feature-content/registry.ts
// 结构与 Smart Context Registry 相同
// 8个领域的 FeatureContent 组件全部 lazy loading

const FEATURE_CONTENT_REGISTRY: Record<DomainType, LazyExoticComponent<any>> = {
  'market-data': lazy(() => import('./MarketDataDetailView')),
  'factor': lazy(() => import('./FactorAnalysisWorkspace')),
  'strategy': lazy(() => import('./StrategyEditorPanel')),
  'backtest': lazy(() => import('./BacktestConfigResult')),
  'portfolio': lazy(() => import('./PositionManagementView')),
  'monitor': lazy(() => import('./AlertManagementView')),
  'report': lazy(() => import('./ReportLibraryView')),
  'risk': lazy(() => import('./RiskDashboardView')),
};

export function getFeatureContentComponent(domain: DomainType) {
  return FEATURE_CONTENT_REGISTRY[domain];
}
```

---

## 6. K线左右分栏渲染优化

### 6.1 左右分栏布局实现

使用 `react-resizable-panels` 库实现可拖拽调整的左右分栏：

```tsx
// src/components/center-panel/KLineWorkspace.tsx
import { Panel, PanelGroup, PanelResizeHandle } from 'react-resizable-panels';
import { useGlobalStore } from '@/store/globalStore';

export function KLineWorkspace({ symbol }: KLineWorkspaceProps) {
  const { klineLeftRightRatio } = useGlobalStore();
  const { setKlineLeftRightRatio } = useGlobalStore();

  return (
    <PanelGroup 
      direction="horizontal" 
      onLayout={(sizes: number[]) => {
        // sizes[0] = StrategyMonitor 占比, sizes[1] = KLineChart 占比
        setKlineLeftRightRatio(sizes[0]);
      }}
    >
      {/* LEFT: Strategy Monitor Panel (default ~42%) */}
      <Panel 
        defaultSize={klineLeftRightRatio} 
        minSize={28} 
        maxSize={55}
        className="strategy-monitor-panel"
      >
        <StrategyMonitorPanel symbol={symbol} />
      </Panel>

      {/* Horizontal Drag Handle */}
      <PanelResizeHandle className="panel-resize-handle-horizontal">
        <div className="resize-handle-bar" />
      </PanelResizeHandle>

      {/* RIGHT: K-Line Chart Area (default ~58%) */}
      <Panel 
        defaultSize={1 - klineLeftRightRatio} 
        minSize={45}
        className="kline-chart-area"
      >
        <KLineChartArea symbol={symbol} />
      </Panel>
    </PanelGroup>
  );
}
```

### 6.2 StrategyMonitorPanel 渲染策略

左侧的策略监控面板使用 **HTML/CSS DOM 渲染**（非 Canvas），原因：
1. DOM 更适合文字密集型内容（胜率数字、预警文本、信号列表）
2. 方便添加交互效果（hover高亮、点击跳转、tooltip）
3. 与右侧 Canvas K线图分离，避免混合渲染的性能问题

```tsx
// 纯 React 组件，使用 Tailwind CSS 样式
// 内部4个子面板都是普通 div + text 组合
// 数据来源: TanStack Query hooks
// 更新频率: 
//   - WinRateMatrix: 每30s（策略引擎计算后推送）
//   - KeyMetrics: 每30s
//   - AlertFeed: 实时 (WebSocket push)
//   - RecentSignals: 实时 (WebSocket push)
```

### 6.3 KLineChartArea 渲染策略

右侧K线图继续使用 **Lightweight Charts v5 (Canvas)**：

```tsx
// 核心: Lightweight Charts 包装器
// 性能关键点:
//   1. markers 数量控制 (>1000 时聚类)
//   2. overlayLines 数量限制 (最多 5 条同时显示)
//   3. resize observer 监听容器大小变化
//   4. requestAnimationFrame 控制重绘频率
```

### 6.4 跨分栏数据联动

当用户在 **StrategyMonitorPanel** 中点击某个信号或预警时：

```typescript
// 点击最近信号列表中的 "06-15 BUY"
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

## 7. 性能优化策略（v2）

### 7.1 组件级优化

| 优化技术 | 应用位置 | 说明 |
|---------|---------|------|
| `React.memo` | WatchListItem, ModuleItem, MetricCard | 防止不必要的重渲染 |
| `useMemo` | markers 过滤/分组, 因子列表排序 | 缓存计算结果 |
| `useCallback` | 事件处理函数 | 稳定引用避免子组件重渲染 |
| `lazy()` + `Suspense` | 8× FeatureContent + 8× SmartContext | Code Split, 按需加载 |
| `virtualizer` (@tanstack/react-virtual) | Watchlist (可能 > 100 条), Factor List (29+), Signal History | 大列表虚拟滚动 |

### 7.2 数据级优化

| 优化技术 | 应用位置 | 说明 |
|---------|---------|------|
| `staleTime` 策略 | K线数据: 0 (实时), 因子IC: 5min, 策略绩效: 30s | 区分实时 vs 缓存数据 |
| `refetchInterval` | K线: 5s, Quotes: 3s, Alerts: 实时(WS) | 不同数据的刷新频率 |
| `select` 选择器 | 各 Query Hook 只取需要的字段 | 减少不必要的数据传输 |
| `placeholderData` | K线图表在加载中显示上一次的数据 | 避免白屏闪烁 |
| `keepPreviousData` | 切换股票时保持上一只股票的数据 | 支持快速切回对比 |

### 7.3 K线渲染优化（继承v1 + 新增）

```typescript
// 继承 v1 的所有优化 + 新增:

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
```

---

## 8. 技术决策记录

### ADR-004: 选择 react-resizable-panels 实现分栏拖拽

**状态**: 已接受

**背景**: 需要3处可拖拽调整的分隔线（MarketInsight/KLine, KLine/FeatureContent, StrategyMonitor/KLineChart）

**决策**: 使用 `react-resizable-panels` (官方维护的 react-dnd 替代品)
- 支持 PanelGroup 嵌套（水平+垂直方向混用）
- 内置键盘无障碍支持
- 支持 persisted 布局（localStorage 记忆用户拖拽后的比例）
- 比 react-split-pane 更活跃维护

**后果**:
- ✅ 开箱即用的拖拽体验
- ✅ 布局持久化
- ⚠️ 引入一个额外依赖 (~3KB gzip)

### ADR-005: FeatureContent 和 Smart Context 都采用懒加载

**状态**: 已接受

**背景**: 8个领域 × 2个区域 = 16个大组件，如果全部同步加载会影响首屏性能

**决策**: 全部使用 `React.lazy()` + `<Suspense>` 按需加载
- 首屏只加载当前领域的 2 个组件（~50KB JS each）
- 切换领域时才下载新的组件代码
- Skeleton 屏提供加载反馈

**后果**:
- ✅ 首屏加载时间减少约 60%
- ✅ 总 bundle size 不变（只是分散加载）
- ⚠️ 领域切换时有 ~200ms 的加载延迟（可接受，有 Skeleton）

### ADR-006: 策略监控面板使用 DOM 渲染而非 Canvas

**状态**: 已接受

**背景**: K线工作区左右分栏，左侧是策略监控（数字+文本），右侧是K线图（Canvas）

**决策**: 左侧 StrategyMonitorPanel 使用纯 DOM/Tailwind 渲染
- DOM 天然适合文字、表格、列表类内容
- 便于添加 hover 效果、tooltip、click 事件
- 与右侧 Canvas 物理隔离，互不影响帧率

**后果**:
- ✅ 开发效率高（Tailwind 写样式很快）
- ✅ 可访问性好（DOM 原生支持屏幕阅读器）
- ✅ 两边渲染解耦，各自优化

---

## 9. 实施路线图

### Phase 1: 布局骨架 + 状态管理（Week 1-2）

- [ ] 创建 `GlobalStore` (Zustand) 并集成到 `AppLayout`
- [ ] 实现三栏布局框架 (TopBar + LeftSidebar + CenterPanel + RightPanel + StatusBar)
- [ ] 集成 `react-resizable-panels` 实现3条可拖拽分隔线
- [ ] 实现 TopBar（8领域导航 + 全局搜索）
- [ ] 实现 LeftSidebar 三段式框架（3个 Section 容器）

### Phase 2: 左侧栏 + 右侧设置区（Week 2-3）

- [ ] 实现 WatchlistSection（搜索 + 虚拟列表 + 股票项）
- [ ] 连接富途API获取自选股实时行情
- [ ] 实现 QuickActionsSection（4个快捷按钮）
- [ ] 实现 ModulesSection（9个模块入口 + 当前高亮）
- [ ] 实现右侧 SettingsSection（主题/语言/笔记）
- [ ] 实现 SmartContextContainer 框架（Suspense + 注册表）

### Phase 3: 中间栏核心工作区（Week 3-5）

- [ ] 实现 MarketInsight（新闻摘要 + 快讯 ticker）
- [ ] 实现 KLineWorkspace 左右分栏
- [ ] 实现 StrategyMonitorPanel（4个子面板：胜率/指标/预警/信号）
- [ ] 集成 Lightweight Charts v5 到 KLineChartArea
- [ ] 实现 KLineToolbar（指标/周期/工具）
- [ ] 实现 MarkerRenderer + OverlayLineRenderer
- [ ] 实现跨分栏联动（点击信号 → K线定位）
- [ ] 集成 WebSocket 实时数据流

### Phase 4: 8领域 FeatureContent + SmartContext（Week 5-9）

每对（FeatureContent + SmartContext）并行开发：
- [ ] Week 5: market-data（详细行情 + 股票详情卡片）
- [ ] Week 6: factor（因子筛选表格 + 因子分析面板）
- [ ] Week 7: strategy（策略编辑器 + 策略上下文面板）
- [ ] Week 8: backtest（回测配置结果 + 结果面板）
- [ ] Week 9: portfolio + monitor + report + risk（剩余4领域）

### Phase 5: 打磨 & 上线（Week 10-12）

- [ ] 性能优化（虚拟滚动、memo、query 优化）
- [ ] 交互打磨（动画过渡、hover效果、快捷键）
- [ ] 响应式适配（断点测试、小屏幕降级）
- [ ] E2E 测试（全流程回归）
- [ ] 无障碍审计（WCAG AA 合规检查）

---

**文档版本**: V6.0 - Smart Workspace v2 渲染架构
**最后更新**: 2026-06-17
**作者**: UI Designer Agent + Software Architect Agent
**审查者**: 待审
**状态**: 待评审
