# 前端渲染架构设计（Quant Terminal Pro版本）

> **设计目标**：基于"Quant Terminal Pro"UI设计方案，设计前端渲染架构  
> **设计理念**：高性能、可维护、适配量子态视觉效果  
> **版本**：v2.0 - Quant Terminal Pro适配版  
> **日期**：2026-06-16

---

## 目录

1. [架构概述](#1-架构概述)
2. [组件树结构](#2-组件树结构)
3. [状态管理架构](#3-状态管理架构)
4. [数据流转架构](#4-数据流转架构)
5. [性能优化策略](#5-性能优化策略)
6. [Quantum Background渲染优化](#6-quantum-background渲染优化)
7. [微交互性能优化](#7-微交互性能优化)
8. [技术决策记录](#8-技术决策记录)
9. [实施路线图](#9-实施路线图)

---

## 1. 架构概述

### 1.1 架构分层（4层架构）

```
┌─────────────────────────────────────────────────────────────┐
│                    Presentation Layer                        │
│  (页面组件、领域组件、UI组件、Quantum特色组件)                 │
├─────────────────────────────────────────────────────────────┤
│                    Domain Layer                              │
│  (领域状态、领域逻辑、领域Hooks)                               │
├─────────────────────────────────────────────────────────────┤
│                    Shared Layer                              │
│  (共享类型、共享Utils、共享Hooks、共享常量)                      │
├─────────────────────────────────────────────────────────────┤
│                    Infrastructure Layer                      │
│  (API客户端、WebSocket客户端、缓存策略、持久化)                   │
└─────────────────────────────────────────────────────────────┘
```

### 1.2 技术栈映射

| 层级 | 技术选型 | 用途 | Quant Terminal Pro适配 |
|------|----------|------|----------------------|
| **Presentation** | React 18.3 + TypeScript 5.6 | UI渲染、类型安全 | 组件支持Quantum Glow、Micro Interactions |
| **State Mgmt** | TanStack Query 5.59 + Zustand 5.0 | 数据缓存、UI状态 | Query Key按领域分层、Zustand存储Quantum特效状态 |
| **Styling** | Tailwind CSS 3.4 + shadcn/ui | 样式系统、组件库 | Tailwind配置设计Token、shadcn/ui主题定制 |
| **Charting** | Lightweight Charts 4.1 | K线图渲染 | 自定义样式（Quantum Blue配色）、性能优化 |
| **Build** | Vite 6.0 | 构建工具、HMR | 快速开发、按需加载 |
| **Testing** | Vitest + Playwright | 单元测试、E2E测试 | 测试Quantum Background性能、微交互正确性 |

### 1.3 核心设计原则

| 原则 | 说明 | 架构体现 |
|------|------|----------|
| **高性能** | Quantum Background Canvas动画、光晕效果不能影响主线程 | Web Worker处理粒子计算、requestAnimationFrame节流 |
| **可维护** | 8个领域组件独立、低耦合 | 领域组件隔离、共享组件提取到shared/ |
| **可扩展** | 新增领域/功能不影响现有代码 | 插件化架构、领域注册机制 |
| **类型安全** | TypeScript全覆盖、API响应类型化 | OpenAPI生成类型、Zod运行时验证 |

---

## 2. 组件树结构

### 2.1 完整组件树（适配三栏布局 + Quantum Background）

```
App (应用根组件)
├── QuantumBackground (量子背景 - Canvas粒子动画)
├── GlobalLayout (全局布局)
│   ├── TopBar (顶部栏 - 56px)
│   │   ├── Logo (品牌Logo + 动态量子图标)
│   │   ├── Navigation (导航栏 - 8个领域)
│   │   │   └── NavItem (导航项 - 图标+标签+光晕)
│   │   └── UserArea (用户区 - 通知+头像)
│   ├── MainContent (主内容区)
│   │   ├── LeftSidebar (左侧边栏 - 64px折叠态)
│   │   │   └── SidebarNav (侧边栏导航)
│   │   ├── PageContent (页面内容 - 动态渲染)
│   │   │   └── <CurrentDomainPage /> (当前领域页面 - 8个之一)
│   │   └── RightPanel (右侧面板 - 320px)
│   │       └── <CurrentDomainRightPanel /> (当前领域RightPanel - 8态之一)
│   └── StatusBar (状态栏 - 32px)
│       ├── MarketStatus (市场状态)
│       ├── ConnectionStatus (连接状态)
│       └── SystemNotification (系统通知)
└── Modals (全局弹窗)
    ├── SettingsModal (设置弹窗)
    ├── NotificationModal (通知弹窗)
    └── ...
```

### 2.2 8个领域页面组件树

#### 领域①：market-data（洞察中心）

```
MarketDataPage
├── HeroSection (英雄区 - 可选)
│   └── MarketOverview (市场概览数据)
├── WatchlistPanel (自选股列表面板 - 左)
│   ├── WatchlistHeader (标题+搜索)
│   ├── WatchlistTable (自选股表格)
│   │   └── WatchlistRow (自选股行 - 闪光动画)
│   └── WatchlistActions (操作按钮)
├── ChartPanel (K线图面板 - 中)
│   ├── ChartToolbar (图表工具栏)
│   ├── LightweightChart (K线图 - Lightweight Charts)
│   └── DrawingTools (绘图工具浮层)
└── OrderPanel (快速交易面板 - 右/悬浮)
    ├── OrderForm (下单表单)
    ├── OrderBook (买卖盘口)
    └── TradeHistory (成交记录)
```

#### 领域②：factor（因子实验室）

```
FactorPage
├── HeroSection (英雄区)
│   └── FactorStats (因子统计)
├── FactorTreePanel (因子分类树面板 - 左)
│   ├── FactorTree (因子树)
│   │   └── FactorTreeNode (因子树节点)
│   └── FactorSearch (因子搜索)
├── FactorDetailPanel (因子详情面板 - 中)
│   ├── FactorFormula (因子公式 - Monaco Editor)
│   ├── FactorParams (因子参数配置)
│   └── FactorCodeSnippet (因子代码片段)
└── FactorChartPanel (因子图表面板 - 右)
    ├── ICChart (IC曲线图)
    ├── LayeredBacktestChart (分层回测图)
    └── ReturnDistributionChart (收益分布图)
```

#### 领域③：strategy（策略锻造炉）

```
StrategyPage
├── HeroSection (英雄区)
│   └── StrategyStats (策略统计)
├── StrategyListPanel (策略列表面板 - 左)
│   ├── StrategyTree (策略树)
│   └── VersionHistory (版本历史)
├── StrategyEditorPanel (策略编辑器面板 - 中)
│   ├── VisualRuleBuilder (可视化规则构建器 - 可选)
│   ├── MonacoEditor (Monaco代码编辑器)
│   └── DebugConsole (调试控制台 - 终端风格)
└── StrategyMetaPanel (策略元信息面板 - 右)
    ├── StrategyInfo (策略信息)
    ├── LinkedFactors (关联因子)
    └── PerformanceMetrics (性能指标)
```

#### 领域④：backtest（回测引擎）

```
BacktestPage
├── HeroSection (英雄区)
│   └── BacktestStats (回测统计)
├── BacktestConfigPanel (回测配置面板 - 左)
│   ├── BacktestParamsForm (回测参数表单)
│   ├── TimeRangePicker (时间范围选择器)
│   └── BenchmarkSelector (基准选择器)
├── BacktestResultPanel (回测结果面板 - 中)
│   ├── EquityChart (Equity曲线图)
│   ├── DrawdownChart (回撤图)
│   └── TradeRecordTable (交易记录表格)
└── PerformancePanel (性能面板 - 右)
    ├── PerformanceGauge (性能仪表盘 - Gauge)
    ├── MetricsCards (指标卡片网格)
    └── RiskAnalysisChart (风险分析图)
```

#### 领域⑤：portfolio（组合优化器）

```
PortfolioPage
├── HeroSection (英雄区)
│   └── PortfolioStats (组合统计)
├── HoldingsPanel (持仓列表面板 - 左)
│   ├── HoldingsTable (持仓表格)
│   └── PnLDisplay (盈亏显示)
├── AllocationChartPanel (资产配置图表面板 - 中)
│   ├── AllocationPieChart (资产配置饼图)
│   ├── RiskContributionChart (风险贡献图)
│   └── EfficientFrontierChart (效率前沿图)
└── RebalancePanel (再平衡面板 - 右)
    ├── RebalanceSuggestion (再平衡建议)
    ├── RebalanceSimulation (调仓模拟)
    └── TransactionCostAnalysis (交易成本分析)
```

#### 领域⑥：monitor（监控中心）

```
MonitorPage
├── HeroSection (英雄区)
│   └── MonitorStats (监控统计)
├── AlertListPanel (预警列表面板 - 左)
│   ├── AlertTable (预警表格)
│   └── AlertFilters (预警过滤器)
├── MonitorDashboardPanel (监控仪表盘面板 - 中)
│   ├── MetricsCardGrid (指标卡片网格)
│   │   └── MetricCard (指标卡片 - 状态指示灯)
│   └── TimeSeriesChart (时序图)
└── AlertConfigPanel (预警配置面板 - 右)
    ├── AlertRuleForm (预警规则表单)
    ├── NotificationChannelSettings (通知渠道设置)
    └── MutePeriodSettings (静音时段设置)
```

#### 领域⑦：report（报告生成器）

```
ReportPage
├── HeroSection (英雄区)
│   └── ReportStats (报告统计)
├── ReportListPanel (报告列表面板 - 左)
│   ├── ReportTemplateLibrary (报告模板库)
│   └── ReportSearch (报告搜索)
├── ReportEditorPanel (报告编辑器面板 - 中)
│   ├── DragDropLayoutEditor (拖拽式布局编辑器)
│   ├── ComponentLibrary (组件库)
│   └── LivePreview (实时预览)
└── ReportPreviewPanel (报告预览面板 - 右)
    ├── PDFPreview (PDF预览)
    ├── ExportButtons (导出按钮)
    └── ShareLink (分享链接)
```

#### 领域⑧：risk（风险控制器）

```
RiskPage
├── HeroSection (英雄区)
│   └── RiskStats (风险统计)
├── RiskMetricsPanel (风险指标面板 - 左)
│   ├── RiskMetricsTable (风险指标表格)
│   └── LimitSettings (限额设置)
├── RiskChartPanel (风险图表面板 - 中)
│   ├── VaRHeatmap (VaR热力图 - 24x7)
│   ├── RiskContributionChart (风险贡献图)
│   └── SensitivityAnalysisChart (敏感性分析图)
└── StressTestPanel (压力测试面板 - 右)
    ├── StressTestScenarioCards (压力测试场景卡片)
    ├── StressTestResultChart (压力测试结果图)
    └── HistoricalDisasterComparisonChart (历史灾难对比图)
```

### 2.3 组件分类与职责

| 组件类型 | 目录 | 职责 | 示例 |
|----------|------|------|------|
| **布局组件** | `src/components/layout/` | 全局布局、导航、面板 | `TopBar`, `LeftSidebar`, `RightPanel` |
| **页面组件** | `src/components/domain/{domain}/` | 领域页面、领域逻辑 | `MarketDataPage`, `FactorPage` |
| **UI组件** | `src/components/ui/` | 基础UI组件、shadcn/ui定制 | `Button`, `Input`, `Card`, `Badge` |
| **Quantum组件** | `src/components/quantum/` | Quantum特色组件 | `QuantumBackground`, `QuantumGlow`, `GlassMorphism` |
| **图表组件** | `src/components/charts/` | 图表封装、Lightweight Charts | `LightweightChartWrapper`, `EquityChart` |
| **领域组件** | `src/components/domain/{domain}/components/` | 领域特色组件 | `WatchlistTable`, `FactorTree`, `MonacoEditor` |
| **共享组件** | `src/components/shared/` | 跨领域共享组件 | `MetricsCard`, `StatusIndicator`, `TimeRangePicker` |

---

## 3. 状态管理架构

### 3.1 状态分层（5层状态）

```
┌─────────────────────────────────────────────────────────────┐
│  Layer 1: Server State (服务器状态)                          │
│  TanStack Query 管理                                         │
│  - API数据缓存（markers, overlayLines, strategies...）          │
│  - WebSocket实时数据（ticks, alerts, notifications...）         │
├─────────────────────────────────────────────────────────────┤
│  Layer 2: UI State (UI状态)                                 │
│  Zustand 管理                                                │
│  - 当前领域（currentDomain）                                  │
│  - 面板状态（leftSidebarCollapsed, rightPanelOpen...）          │
│  - Quantum特效状态（quantumBackgroundEnabled, glowEnabled...）  │
├─────────────────────────────────────────────────────────────┤
│  Layer 3: Form State (表单状态)                              │
│  React Hook Form 管理                                         │
│  - 回测参数表单                                              │
│  - 预警规则表单                                              │
│  - 报告模板表单                                              │
├─────────────────────────────────────────────────────────────┤
│  Layer 4: URL State (URL状态)                                │
│  nuqs 管理                                                   │
│  - 当前领域（?domain=market-data）                            │
│  - 当前股票（?symbol=000001.SZ）                              │
│  - 时间范围（?timeRange=1Y）                                  │
├─────────────────────────────────────────────────────────────┤
│  Layer 5: Persistent State (持久化状态)                       │
│  localStorage 管理                                            │
│  - 用户偏好（preferences）                                    │
│  - 自选股列表（watchlist）                                    │
│  - 布局配置（layoutConfig）                                   │
└─────────────────────────────────────────────────────────────┘
```

### 3.2 TanStack Query配置（Server State）

#### 3.2.1 Query Key分层（按领域）

```ts
// src/query/queryKeys.ts
export const queryKeys = {
  // 全局
  global: {
    marketStatus: ['global', 'marketStatus'] as const,
    notifications: ['global', 'notifications'] as const,
  },
  
  // 领域①：market-data
  marketData: {
    all: ['market-data'] as const,
    watchlist: (userId: string) => ['market-data', 'watchlist', userId] as const,
    markers: (symbol: string, timeRange: string) => 
      ['market-data', 'markers', symbol, timeRange] as const,
    overlayLines: (symbol: string) => 
      ['market-data', 'overlayLines', symbol] as const,
  },
  
  // 领域②：factor
  factor: {
    all: ['factor'] as const,
    tree: () => ['factor', 'tree'] as const,
    detail: (factorId: string) => ['factor', 'detail', factorId] as const,
    icCurve: (factorId: string) => ['factor', 'icCurve', factorId] as const,
  },
  
  // 领域③：strategy
  strategy: {
    all: ['strategy'] as const,
    list: (userId: string) => ['strategy', 'list', userId] as const,
    detail: (strategyId: string) => ['strategy', 'detail', strategyId] as const,
    code: (strategyId: string) => ['strategy', 'code', strategyId] as const,
  },
  
  // 领域④：backtest
  backtest: {
    all: ['backtest'] as const,
    config: (backtestId: string) => ['backtest', 'config', backtestId] as const,
    result: (backtestId: string) => ['backtest', 'result', backtestId] as const,
    performance: (backtestId: string) => ['backtest', 'performance', backtestId] as const,
  },
  
  // 领域⑤：portfolio
  portfolio: {
    all: ['portfolio'] as const,
    holdings: (portfolioId: string) => ['portfolio', 'holdings', portfolioId] as const,
    allocation: (portfolioId: string) => ['portfolio', 'allocation', portfolioId] as const,
    rebalance: (portfolioId: string) => ['portfolio', 'rebalance', portfolioId] as const,
  },
  
  // 领域⑥：monitor
  monitor: {
    all: ['monitor'] as const,
    alerts: (userId: string) => ['monitor', 'alerts', userId] as const,
    dashboard: () => ['monitor', 'dashboard'] as const,
    config: (alertId: string) => ['monitor', 'config', alertId] as const,
  },
  
  // 领域⑦：report
  report: {
    all: ['report'] as const,
    templates: () => ['report', 'templates'] as const,
    detail: (reportId: string) => ['report', 'detail', reportId] as const,
    preview: (reportId: string) => ['report', 'preview', reportId] as const,
  },
  
  // 领域⑧：risk
  risk: {
    all: ['risk'] as const,
    metrics: () => ['risk', 'metrics'] as const,
    var: (portfolioId: string) => ['risk', 'var', portfolioId] as const,
    stressTest: (scenarioId: string) => ['risk', 'stressTest', scenarioId] as const,
  },
} as const;
```

#### 3.2.2 Query Client配置

```ts
// src/query/queryClient.ts
import { QueryClient } from '@tanstack/react-query';

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // 缓存时间：5分钟
      staleTime: 5 * 60 * 1000,
      // 垃圾回收时间：10分钟
      gcTime: 10 * 60 * 1000,
      // 重试次数：3次
      retry: 3,
      // 重试延迟：指数退避
      retryDelay: attemptIndex => Math.min(1000 * 2 ** attemptIndex, 30000),
      // 网络错误时重试
      networkMode: 'online',
      // 窗口聚焦时不重新获取（避免频繁请求）
      refetchOnWindowFocus: false,
      // 重新连接时重新获取
      refetchOnReconnect: true,
    },
    mutations: {
      // 失败重试：1次
      retry: 1,
      // 网络错误时重试
      networkMode: 'online',
    },
  },
});
```

#### 3.2.3 WebSocket数据同步（实时更新）

```ts
// src/query/websocketSync.ts
import { queryClient } from './queryClient';
import { queryKeys } from './queryKeys';

export function setupWebSocketSync(ws: WebSocket) {
  ws.onmessage = (event) => {
    const message = JSON.parse(event.data);
    
    switch (message.type) {
      case 'tick': {
        // 实时行情：更新markers缓存
        const { symbol, price, timestamp } = message.data;
        queryClient.setQueryData(
          queryKeys.marketData.markers(symbol, '1D'),
          (oldData: any) => {
            if (!oldData) return oldData;
            return {
              ...oldData,
              markers: [...oldData.markers, { price, timestamp }],
            };
          }
        );
        break;
      }
      
      case 'alert': {
        // 预警触发：更新alerts缓存 + 显示通知
        const { alertId, message: alertMessage } = message.data;
        queryClient.invalidateQueries({ queryKey: queryKeys.monitor.alerts('current') });
        showNotification(alertMessage);
        break;
      }
      
      case 'backtestProgress': {
        // 回测进度：更新backtest result缓存
        const { backtestId, progress } = message.data;
        queryClient.setQueryData(
          queryKeys.backtest.result(backtestId),
          (oldData: any) => {
            if (!oldData) return oldData;
            return { ...oldData, progress };
          }
        );
        break;
      }
      
      default:
        console.warn('Unknown WS message type:', message.type);
    }
  };
}
```

### 3.3 Zustand Store配置（UI State）

#### 3.3.1 全局UI Store

```ts
// src/store/uiStore.ts
import { create } from 'zustand';
import { devtools, persist } from 'zustand/middleware';

interface UIState {
  // 当前领域
  currentDomain: string;
  setCurrentDomain: (domain: string) => void;
  
  // 面板状态
  leftSidebarCollapsed: boolean;
  setLeftSidebarCollapsed: (collapsed: boolean) => void;
  rightPanelOpen: boolean;
  setRightPanelOpen: (open: boolean) => void;
  rightPanelWidth: number;
  setRightPanelWidth: (width: number) => void;
  
  // Quantum特效状态
  quantumBackgroundEnabled: boolean;
  setQuantumBackgroundEnabled: (enabled: boolean) => void;
  glowEffectsEnabled: boolean;
  setGlowEffectsEnabled: (enabled: boolean) => void;
  microInteractionsEnabled: boolean;
  setMicroInteractionsEnabled: (enabled: boolean) => void;
  
  // 主题
  theme: 'dark' | 'light';
  setTheme: (theme: 'dark' | 'light') => void;
}

export const useUIStore = create<UIState>()(
  devtools(
    persist(
      (set) => ({
        // 当前领域
        currentDomain: 'market-data',
        setCurrentDomain: (domain) => set({ currentDomain: domain }),
        
        // 面板状态
        leftSidebarCollapsed: false,
        setLeftSidebarCollapsed: (collapsed) => set({ leftSidebarCollapsed: collapsed }),
        rightPanelOpen: true,
        setRightPanelOpen: (open) => set({ rightPanelOpen: open }),
        rightPanelWidth: 320,
        setRightPanelWidth: (width) => set({ rightPanelWidth: width }),
        
        // Quantum特效状态
        quantumBackgroundEnabled: true,
        setQuantumBackgroundEnabled: (enabled) => set({ quantumBackgroundEnabled: enabled }),
        glowEffectsEnabled: true,
        setGlowEffectsEnabled: (enabled) => set({ glowEffectsEnabled: enabled }),
        microInteractionsEnabled: true,
        setMicroInteractionsEnabled: (enabled) => set({ microInteractionsEnabled: enabled }),
        
        // 主题
        theme: 'dark',
        setTheme: (theme) => set({ theme }),
      }),
      {
        name: 'quant-terminal-ui', // localStorage key
        partialize: (state) => ({
          // 只持久化这些字段
          currentDomain: state.currentDomain,
          leftSidebarCollapsed: state.leftSidebarCollapsed,
          rightPanelOpen: state.rightPanelOpen,
          quantumBackgroundEnabled: state.quantumBackgroundEnabled,
          glowEffectsEnabled: state.glowEffectsEnabled,
          theme: state.theme,
        }),
      }
    ),
    { name: 'UIStore' } // DevTools名称
  )
);
```

#### 3.3.2 领域UI Store（按领域拆分）

```ts
// src/store/domain/marketDataStore.ts
import { create } from 'zustand';

interface MarketDataUIState {
  // Watchlist面板状态
  selectedSymbol: string;
  setSelectedSymbol: (symbol: string) => void;
  watchlistLayout: 'list' | 'grid';
  setWatchlistLayout: (layout: 'list' | 'grid') => void;
  
  // Chart面板状态
  chartType: 'candle' | 'line' | 'bar';
  setChartType: (type: 'candle' | 'line' | 'bar') => void;
  chartIndicators: string[];
  setChartIndicators: (indicators: string[]) => void;
  chartDrawingMode: boolean;
  setChartDrawingMode: (mode: boolean) => void;
  
  // Order面板状态
  orderSide: 'buy' | 'sell';
  setOrderSide: (side: 'buy' | 'sell') => void;
  orderType: 'market' | 'limit' | 'stop';
  setOrderType: (type: 'market' | 'limit' | 'stop') => void;
}

export const useMarketDataUIStore = create<MarketDataUIState>()(
  (set) => ({
    selectedSymbol: '000001.SZ',
    setSelectedSymbol: (symbol) => set({ selectedSymbol: symbol }),
    watchlistLayout: 'list',
    setWatchlistLayout: (layout) => set({ watchlistLayout: layout }),
    
    chartType: 'candle',
    setChartType: (type) => set({ chartType: type }),
    chartIndicators: [],
    setChartIndicators: (indicators) => set({ chartIndicators: indicators }),
    chartDrawingMode: false,
    setChartDrawingMode: (mode) => set({ chartDrawingMode: mode }),
    
    orderSide: 'buy',
    setOrderSide: (side) => set({ orderSide: side }),
    orderType: 'market',
    setOrderType: (type) => set({ orderType: type }),
  })
);
```

### 3.4 React Hook Form配置（Form State）

```ts
// src/hooks/useBacktestForm.ts
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';

const backtestFormSchema = z.object({
  strategyId: z.string().min(1, '请选择策略'),
  startTime: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, '日期格式错误'),
  endTime: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, '日期格式错误'),
  initialCapital: z.number().min(10000, '初始资金至少10000'),
  benchmark: z.string().min(1, '请选择基准'),
  commissionRate: z.number().min(0).max(0.01, '佣金率必须在0-1%之间'),
});

export type BacktestFormValues = z.infer<typeof backtestFormSchema>;

export function useBacktestForm() {
  return useForm<BacktestFormValues>({
    resolver: zodResolver(backtestFormSchema),
    defaultValues: {
      strategyId: '',
      startTime: '2020-01-01',
      endTime: '2024-12-31',
      initialCapital: 1000000,
      benchmark: '000300.SH',
      commissionRate: 0.0003,
    },
    mode: 'onBlur', // 失焦时验证
  });
}
```

### 3.5 nuqs配置（URL State）

```ts
// src/hooks/useURLState.ts
import { useQueryState, parseAsString, parseAsFloat } from 'nuqs';

export function useMarketDataURLState() {
  const [symbol, setSymbol] = useQueryState('symbol', parseAsString.withDefault('000001.SZ'));
  const [timeRange, setTimeRange] = useQueryState('timeRange', parseAsString.withDefault('1Y'));
  const [chartType, setChartType] = useQueryState('chartType', parseAsString.withDefault('candle'));
  
  return {
    symbol,
    setSymbol,
    timeRange,
    setTimeRange,
    chartType,
    setChartType,
  };
}
```

---

## 4. 数据流转架构

### 4.1 数据流转通道（3个核心通道）

```
┌─────────────────────────────────────────────────────────────┐
│  Channel 1: markers通道 (标记数据)                            │
│  来源：factor/portfolio/risk/backtest                       │
│  目标：K线图（Lightweight Charts）                           │
│  格式：{ time, position, color, shape, text }               │
│  更新方式：TanStack Query缓存更新 + WebSocket实时推送          │
├─────────────────────────────────────────────────────────────┤
│  Channel 2: overlayLines通道 (叠加线数据)                     │
│  来源：factor                                                │
│  目标：K线图（Lightweight Charts）                           │
│  格式：{ time, value, color, lineWidth, lineStyle }         │
│  更新方式：TanStack Query缓存更新（不实时）                    │
├─────────────────────────────────────────────────────────────┤
│  Channel 3: WebSocket通道 (实时数据)                         │
│  来源：backend → WebSocket                                  │
│  目标：所有领域（通过TanStack Query缓存更新）                  │
│  格式：{ type: 'tick' | 'alert' | 'backtestProgress', ... } │
│  更新方式：WebSocket → queryClient.setQueryData()            │
└─────────────────────────────────────────────────────────────┘
```

### 4.2 markers通道详解

#### 4.2.1 数据结构

```ts
// src/types/markers.ts
export interface Marker {
  time: number; // UNIX时间戳（秒）
  position: 'aboveBar' | 'belowBar' | 'inBar';
  color: string; // 颜色（Quantum Blue/Growth Green/Loss Red）
  shape: 'circle' | 'square' | 'arrowUp' | 'arrowDown';
  text: string; // 标记文本
  size?: number; // 大小（可选）
}

export interface MarkersResponse {
  symbol: string;
  timeRange: string;
  markers: Marker[];
}
```

#### 4.2.2 数据源（4个领域）

| 领域 | 数据源 | markers含义 | 示例 |
|------|--------|-------------|------|
| **factor** | `GET /api/factors/{factorId}/markers?symbol=&timeRange=` | 因子信号标记（买入/卖出） | `{ shape: 'arrowUp', color: '#00C853', text: 'Factor Signal' }` |
| **portfolio** | `GET /api/portfolios/{portfolioId}/markers?symbol=&timeRange=` | 调仓标记（买入/卖出） | `{ shape: 'circle', color: '#0066FF', text: 'Rebalance' }` |
| **risk** | `GET /api/risk/var/markers?symbol=&timeRange=` | 风险预警标记（高风险） | `{ shape: 'square', color: '#FF5252', text: 'High Risk' }` |
| **backtest** | `GET /api/backtests/{backtestId}/trades` | 交易记录标记（买入/卖出） | `{ shape: 'arrowUp', color: '#00C853', text: 'Buy' }` |

#### 4.2.3 数据流转流程

```
User switches to market-data domain
  ↓
MarketDataPage mounts
  ↓
useQuery(queryKeys.marketData.markers(symbol, timeRange))
  ↓
API request: GET /api/market-data/markers?symbol=000001.SZ&timeRange=1Y
  ↓
Backend returns MarkersResponse { markers: [...] }
  ↓
TanStack Query caches markers data
  ↓
LightweightChart component receives markers prop
  ↓
Lightweight Charts API: chart.addMarker(marker)
  ↓
K线图渲染markers
  ↓
WebSocket pushes real-time tick
  ↓
queryClient.setQueryData() updates markers cache
  ↓
LightweightChart re-renders markers (optimistic update)
```

### 4.3 overlayLines通道详解

#### 4.3.1 数据结构

```ts
// src/types/overlayLines.ts
export interface OverlayLine {
  time: number; // UNIX时间戳（秒）
  value: number; // 线值
}

export interface OverlayLinesResponse {
  symbol: string;
  factorId: string;
  overlayLines: OverlayLine[];
}
```

#### 4.3.2 数据源（仅factor领域）

```ts
// src/hooks/useOverlayLines.ts
import { useQuery } from '@tanstack/react-query';
import { queryKeys } from '../query/queryKeys';
import { apiClient } from '../api/client';

export function useOverlayLines(symbol: string, factorId: string) {
  return useQuery({
    queryKey: queryKeys.marketData.overlayLines(symbol),
    queryFn: async () => {
      const response = await apiClient.get<OverlayLinesResponse>(
        `/api/factors/${factorId}/overlay-lines`,
        { params: { symbol } }
      );
      return response.data;
    },
    enabled: !!factorId, // 只有当factorId存在时才请求
    staleTime: 5 * 60 * 1000, // 5分钟内不重新获取
  });
}
```

### 4.4 WebSocket通道详解

#### 4.4.1 WebSocket连接管理

```ts
// src/api/websocket.ts
import { queryClient } from '../query/queryClient';
import { setupWebSocketSync } from '../query/websocketSync';

class WebSocketManager {
  private ws: WebSocket | null = null;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 1000;
  
  connect(url: string) {
    this.ws = new WebSocket(url);
    
    this.ws.onopen = () => {
      console.log('WebSocket connected');
      this.reconnectAttempts = 0;
      this.reconnectDelay = 1000;
    };
    
    this.ws.onmessage = (event) => {
      setupWebSocketSync(this.ws!)(event);
    };
    
    this.ws.onclose = () => {
      console.log('WebSocket disconnected');
      this.attemptReconnect(url);
    };
    
    this.ws.onerror = (error) => {
      console.error('WebSocket error:', error);
    };
  }
  
  private attemptReconnect(url: string) {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.error('Max reconnect attempts reached');
      return;
    }
    
    this.reconnectAttempts++;
    this.reconnectDelay *= 2; // 指数退避
    
    console.log(`Reconnecting in ${this.reconnectDelay}ms (attempt ${this.reconnectAttempts})`);
    
    setTimeout(() => {
      this.connect(url);
    }, this.reconnectDelay);
  }
  
  disconnect() {
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }
  
  send(message: any) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(message));
    }
  }
}

export const wsManager = new WebSocketManager();
```

#### 4.4.2 WebSocket消息格式

```ts
// src/types/websocket.ts

// 客户端 → 服务端
export interface WSClientMessage {
  type: 'subscribe' | 'unsubscribe' | 'ping';
  channel: string;
  params?: Record<string, any>;
}

// 服务端 → 客户端
export interface WSServerMessage {
  type: 'tick' | 'alert' | 'backtestProgress' | 'pong';
  data: any;
  timestamp: number;
}

// tick消息
export interface WSTickMessage extends WSServerMessage {
  type: 'tick';
  data: {
    symbol: string;
    price: number;
    timestamp: number;
    volume: number;
  };
}

// alert消息
export interface WSAlertMessage extends WSServerMessage {
  type: 'alert';
  data: {
    alertId: string;
    ruleId: string;
    message: string;
    severity: 'info' | 'warning' | 'critical';
  };
}

// backtestProgress消息
export interface WSBacktestProgressMessage extends WSServerMessage {
  type: 'backtestProgress';
  data: {
    backtestId: string;
    progress: number; // 0-100
    currentDate: string;
    tradesCount: number;
  };
}
```

---

## 5. 性能优化策略

### 5.1 代码分割（Code Splitting）

#### 5.1.1 路由级懒加载（8个领域页面）

```tsx
// src/App.tsx
import { lazy, Suspense } from 'react';
import { Spin } from '@/components/ui/spin'; // shadcn/ui Spin

// 懒加载8个领域页面
const MarketDataPage = lazy(() => import('@/components/domain/market-data/MarketDataPage'));
const FactorPage = lazy(() => import('@/components/domain/factor/FactorPage'));
const StrategyPage = lazy(() => import('@/components/domain/strategy/StrategyPage'));
const BacktestPage = lazy(() => import('@/components/domain/backtest/BacktestPage'));
const PortfolioPage = lazy(() => import('@/components/domain/portfolio/PortfolioPage'));
const MonitorPage = lazy(() => import('@/components/domain/monitor/MonitorPage'));
const ReportPage = lazy(() => import('@/components/domain/report/ReportPage'));
const RiskPage = lazy(() => import('@/components/domain/risk/RiskPage'));

function App() {
  const currentDomain = useUIStore((state) => state.currentDomain);
  
  // 根据currentDomain渲染对应页面
  const renderPage = () => {
    switch (currentDomain) {
      case 'market-data': return <MarketDataPage />;
      case 'factor': return <FactorPage />;
      case 'strategy': return <StrategyPage />;
      case 'backtest': return <BacktestPage />;
      case 'portfolio': return <PortfolioPage />;
      case 'monitor': return <MonitorPage />;
      case 'report': return <ReportPage />;
      case 'risk': return <RiskPage />;
      default: return <MarketDataPage />;
    }
  };
  
  return (
    <Suspense fallback={<PageLoadingSpinner />}>
      {renderPage()}
    </Suspense>
  );
}

function PageLoadingSpinner() {
  return (
    <div className="flex items-center justify-center h-screen">
      <Spin size="large" />
    </div>
  );
}
```

#### 5.1.2 组件级懒加载（重型组件）

```tsx
// src/components/domain/report/ReportPage.tsx
import { lazy, Suspense } from 'react';
import { Card } from '@/components/ui/card';

// 懒加载重型组件：PDF预览、Monaco编辑器
const PDFPreview = lazy(() => import('@/components/charts/PDFPreview'));
const MonacoEditor = lazy(() => import('@/components/domain/strategy/components/MonacoEditor'));

export function ReportPage() {
  const [showPreview, setShowPreview] = useState(false);
  
  return (
    <div>
      <Card>
        <h2>报告编辑器</h2>
        <Suspense fallback={<div>加载编辑器...</div>}>
          <MonacoEditor />
        </Suspense>
      </Card>
      
      {showPreview && (
        <Card>
          <h2>PDF预览</h2>
          <Suspense fallback={<div>加载预览...</div>}>
            <PDFPreview />
          </Suspense>
        </Card>
      )}
    </div>
  );
}
```

### 5.2 渲染优化（Render Optimization）

#### 5.2.1 React.memo（防止不必要渲染）

```tsx
// src/components/domain/market-data/components/WatchlistRow.tsx
import { memo } from 'react';

interface WatchlistRowProps {
  symbol: string;
  name: string;
  price: number;
  changePercent: number;
  onClick: (symbol: string) => void;
}

export const WatchlistRow = memo(function WatchlistRow({
  symbol,
  name,
  price,
  changePercent,
  onClick,
}: WatchlistRowProps) {
  const isUp = changePercent >= 0;
  
  return (
    <div
      className={cn(
        'watchlist-row',
        isUp ? 'price-up' : 'price-down' // 闪光动画
      )}
      onClick={() => onClick(symbol)}
    >
      <span className="symbol">{symbol}</span>
      <span className="name">{name}</span>
      <span className="price">{price.toFixed(2)}</span>
      <span className={cn('change', isUp ? 'text-green' : 'text-red')}>
        {changePercent.toFixed(2)}%
      </span>
    </div>
  );
}, (prevProps, nextProps) => {
  // 自定义比较函数：只有当price或changePercent变化时才重新渲染
  return (
    prevProps.price === nextProps.price &&
    prevProps.changePercent === nextProps.changePercent
  );
});
```

#### 5.2.2 useMemo（缓存计算结果）

```tsx
// src/components/domain/backtest/components/PerformanceMetrics.tsx
import { useMemo } from 'react';

interface PerformanceMetricsProps {
  backtestResult: BacktestResult;
}

export function PerformanceMetrics({ backtestResult }: PerformanceMetricsProps) {
  // 缓存计算结果：只有当backtestResult变化时才重新计算
  const metrics = useMemo(() => {
    return {
      annualizedReturn: calculateAnnualizedReturn(backtestResult),
      sharpeRatio: calculateSharpeRatio(backtestResult),
      maxDrawdown: calculateMaxDrawdown(backtestResult),
      winRate: calculateWinRate(backtestResult),
    };
  }, [backtestResult]);
  
  return (
    <div className="metrics-grid">
      <MetricCard label="年化收益" value={metrics.annualizedReturn} />
      <MetricCard label="夏普比率" value={metrics.sharpeRatio} />
      <MetricCard label="最大回撤" value={metrics.maxDrawdown} />
      <MetricCard label="胜率" value={metrics.winRate} />
    </div>
  );
}
```

#### 5.2.3 useCallback（缓存函数引用）

```tsx
// src/components/domain/market-data/MarketDataPage.tsx
import { useCallback } from 'react';

export function MarketDataPage() {
  const [selectedSymbol, setSelectedSymbol] = useState('000001.SZ');
  
  // 缓存函数引用：避免每次渲染都创建新函数
  const handleSymbolClick = useCallback((symbol: string) => {
    setSelectedSymbol(symbol);
  }, []);
  
  return (
    <div>
      <WatchlistPanel onSymbolClick={handleSymbolClick} />
      <ChartPanel symbol={selectedSymbol} />
    </div>
  );
}
```

### 5.3 数据缓存优化（Data Caching Optimization）

#### 5.3.1 TanStack Query缓存策略

```ts
// src/query/queryClient.ts
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // 缓存时间策略（按数据类型）
      staleTime: (query) => {
        // 实时数据：0秒（每次都重新获取）
        if (query.queryKey[0] === 'market-data') return 0;
        // 配置数据：5分钟
        if (query.queryKey[0] === 'config') return 5 * 60 * 1000;
        // 历史数据：1小时
        return 60 * 60 * 1000;
      },
      gcTime: (query) => {
        // 实时数据：1分钟（垃圾回收快）
        if (query.queryKey[0] === 'market-data') return 1 * 60 * 1000;
        // 其他数据：10分钟
        return 10 * 60 * 1000;
      },
    },
  },
});
```

#### 5.3.2 选择性缓存更新（Optimistic Update）

```ts
// src/mutations/useCreateAlert.ts
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { queryKeys } from '../query/queryKeys';

export function useCreateAlert() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: (alertData) => apiClient.post('/api/monitor/alerts', alertData),
    
    // 乐观更新：在请求发出前就更新缓存
    onMutate: async (newAlert) => {
      // 取消正在进行的查询
      await queryClient.cancelQueries({ queryKey: queryKeys.monitor.alerts('current') });
      
      // 获取旧数据快照
      const previousAlerts = queryClient.getQueryData(queryKeys.monitor.alerts('current'));
      
      // 乐观更新：将新alert添加到列表头部
      queryClient.setQueryData(queryKeys.monitor.alerts('current'), (old) => {
        return [newAlert, ...(old || [])];
      });
      
      return { previousAlerts };
    },
    
    // 失败回滚：如果请求失败，恢复到旧数据
    onError: (err, newAlert, context) => {
      queryClient.setQueryData(queryKeys.monitor.alerts('current'), context?.previousAlerts);
    },
    
    // 成功后刷新：请求成功后重新获取最新数据
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.monitor.alerts('current') });
    },
  });
}
```

---

## 6. Quantum Background渲染优化

### 6.1 性能挑战

**问题**：Quantum Background使用Canvas绘制200-300个粒子，如果直接在主线程绘制，会导致：
- 主线程阻塞（影响UI响应）
- 帧率下降（低于60fps）
- 电池消耗增加（移动设备）

**解决方案**：
1. **Web Worker**：将粒子计算移到Worker线程
2. **requestAnimationFrame**：使用RAF代替setInterval
3. **动态粒子数量**：根据设备性能调整粒子数量
4. **页面可见性API**：页面不可见时暂停动画

### 6.2 Web Worker方案（粒子计算）

#### 6.2.1 Worker线程代码

```ts
// src/workers/particleWorker.ts
// 这个文件会被Comlink加载为Worker

interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  size: number;
  opacity: number;
}

let particles: Particle[] = [];
let canvasWidth = 1920;
let canvasHeight = 1080;
let isRunning = false;

// 初始化粒子
function initParticles(count: number) {
  particles = Array.from({ length: count }, () => ({
    x: Math.random() * canvasWidth,
    y: Math.random() * canvasHeight,
    vx: (Math.random() - 0.5) * 0.5,
    vy: (Math.random() - 0.5) * 0.5,
    size: Math.random() * 2 + 0.5,
    opacity: Math.random() * 0.5 + 0.1,
  }));
}

// 更新粒子位置
function updateParticles() {
  particles.forEach(p => {
    p.x += p.vx;
    p.y += p.vy;
    
    // 边界检测
    if (p.x < 0 || p.x > canvasWidth) p.vx *= -1;
    if (p.y < 0 || p.y > canvasHeight) p.vy *= -1;
  });
  
  return particles;
}

// Worker消息处理
self.onmessage = (event) => {
  const { type, data } = event.data;
  
  switch (type) {
    case 'init':
      canvasWidth = data.width;
      canvasHeight = data.height;
      initParticles(data.particleCount);
      break;
      
    case 'resize':
      canvasWidth = data.width;
      canvasHeight = data.height;
      break;
      
    case 'start':
      isRunning = true;
      animate();
      break;
      
    case 'stop':
      isRunning = false;
      break;
  }
};

function animate() {
  if (!isRunning) return;
  
  const updatedParticles = updateParticles();
  
  // 将更新后的粒子数据发送回主线程
  self.postMessage({
    type: 'particlesUpdate',
    data: updatedParticles,
  });
  
  requestAnimationFrame(animate);
}
```

#### 6.2.2 主线程代码（Canvas渲染）

```tsx
// src/components/quantum/QuantumBackground.tsx
import { useEffect, useRef, useState } from 'react';
import { useUIStore } from '@/store/uiStore';

// 动态导入Worker（避免打包问题）
const ParticleWorker = () => new Worker(new URL('@/workers/particleWorker.ts', import.meta.url));

export function QuantumBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const workerRef = useRef<Worker | null>(null);
  const { quantumBackgroundEnabled } = useUIStore();
  const [particleCount, setParticleCount] = useState(200);
  
  // 检测设备性能，动态调整粒子数量
  useEffect(() => {
    const detectPerformance = () => {
      const canvas = document.createElement('canvas');
      const gl = canvas.getContext('webgl');
      
      if (!gl) return 100; // 不支持WebGL，降低粒子数量
      
      const debugInfo = gl.getExtension('WEBGL_debug_renderer_info');
      const renderer = gl.getParameter(debugInfo.UNMASKED_RENDERER_WEBGL);
      
      // 根据GPU型号判断性能
      if (renderer.includes('Intel')) return 150; // 集成显卡
      if (renderer.includes('NVIDIA') || renderer.includes('AMD')) return 300; // 独立显卡
      return 200; // 默认
    };
    
    setParticleCount(detectPerformance());
  }, []);
  
  useEffect(() => {
    if (!quantumBackgroundEnabled) return;
    
    const canvas = canvasRef.current;
    const ctx = canvas.getContext('2d');
    const worker = ParticleWorker();
    workerRef.current = worker;
    
    // 设置Canvas尺寸
    const resizeCanvas = () => {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
      worker.postMessage({
        type: 'resize',
        data: { width: canvas.width, height: canvas.height },
      });
    };
    
    resizeCanvas();
    window.addEventListener('resize', resizeCanvas);
    
    // 初始化Worker
    worker.postMessage({
      type: 'init',
      data: {
        width: canvas.width,
        height: canvas.height,
        particleCount,
      },
    });
    
    // 启动动画
    worker.postMessage({ type: 'start' });
    
    // 接收Worker消息，渲染粒子
    worker.onmessage = (event) => {
      const { type, data } = event.data;
      
      if (type === 'particlesUpdate') {
        renderParticles(ctx, data);
      }
    };
    
    // 页面可见性API：页面不可见时暂停动画
    const handleVisibilityChange = () => {
      if (document.hidden) {
        worker.postMessage({ type: 'stop' });
      } else {
        worker.postMessage({ type: 'start' });
      }
    };
    
    document.addEventListener('visibilitychange', handleVisibilityChange);
    
    return () => {
      worker.postMessage({ type: 'stop' });
      worker.terminate();
      window.removeEventListener('resize', resizeCanvas);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, [quantumBackgroundEnabled, particleCount]);
  
  // 渲染粒子（主线程）
  const renderParticles = (ctx: CanvasRenderingContext2D, particles: any[]) => {
    ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
    
    particles.forEach(p => {
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(0, 102, 255, ${p.opacity})`;
      ctx.fill();
    });
  };
  
  if (!quantumBackgroundEnabled) return null;
  
  return (
    <canvas
      ref={canvasRef}
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        width: '100vw',
        height: '100vh',
        zIndex: -1,
        opacity: 0.3,
        pointerEvents: 'none', // 不拦截鼠标事件
      }}
    />
  );
}
```

### 6.3 性能监控

```ts
// src/hooks/usePerformanceMonitor.ts
import { useEffect, useRef } from 'react';

export function usePerformanceMonitor(componentName: string) {
  const renderCount = useRef(0);
  const lastRenderTime = useRef(performance.now());
  
  useEffect(() => {
    renderCount.current += 1;
    const now = performance.now();
    const timeSinceLastRender = now - lastRenderTime.current;
    
    // 开发环境下打印性能信息
    if (process.env.NODE_ENV === 'development') {
      console.log(
        `[Performance] ${componentName} rendered ${renderCount.current} times, ` +
        `time since last render: ${timeSinceLastRender.toFixed(2)}ms`
      );
    }
    
    lastRenderTime.current = now;
  });
  
  return renderCount.current;
}
```

---

## 7. 微交互性能优化

### 7.1 光晕效果性能优化

**问题**：CSS `box-shadow`属性触发重排（reflow）和重绘（repaint），影响性能

**解决方案**：使用`filter: drop-shadow()`替代`box-shadow`

```css
/* 不推荐：box-shadow（性能差） */
.glow-bad {
  box-shadow: 0 0 20px rgba(0, 102, 255, 0.3);
}

/* 推荐：filter: drop-shadow()（性能好） */
.glow-good {
  filter: drop-shadow(0 0 20px rgba(0, 102, 255, 0.3));
}
```

**原理**：
- `box-shadow`：影响布局，触发重排
- `filter: drop-shadow()`：不影响布局，只触发合成（compositing）

### 7.2 闪光动画性能优化

**问题**：`@keyframes price-flash`动画频繁触发，影响性能

**解决方案**：使用`transform`和`opacity`，避免触发重排

```css
/* 不推荐：改变background-color（触发重绘） */
@keyframes price-flash-bad {
  0% { background-color: rgba(0, 200, 83, 0.3); }
  100% { background-color: transparent; }
}

/* 推荐：改变opacity（只触发合成） */
@keyframes price-flash-good {
  0% { opacity: 1; }
  100% { opacity: 0; }
}

.price-flash-overlay {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-color: rgba(0, 200, 83, 0.3);
  animation: price-flash-good 0.5s ease-out forwards;
  pointer-events: none;
}
```

### 7.3 微交互节流（Throttle）

**问题**：高频触发的微交互（如滚动、鼠标移动）导致性能问题

**解决方案**：使用`requestAnimationFrame`节流

```ts
// src/hooks/useThrottledCallback.ts
import { useCallback, useRef } from 'react';

export function useThrottledCallback<T extends (...args: any[]) => any>(
  callback: T,
  delay: number = 16 // 60fps
): T {
  const lastCallTime = useRef(0);
  const rafId = useRef(0);
  
  return useCallback(
    ((...args: any[]) => {
      const now = performance.now();
      const timeSinceLastCall = now - lastCallTime.current;
      
      if (timeSinceLastCall >= delay) {
        lastCallTime.current = now;
        callback(...args);
      } else {
        cancelAnimationFrame(rafId.current);
        rafId.current = requestAnimationFrame(() => {
          lastCallTime.current = performance.now();
          callback(...args);
        });
      }
    }) as T,
    [callback, delay]
  );
}
```

---

## 8. 技术决策记录

### ADR-001: 选择TanStack Query + Zustand状态管理方案

**状态**：已接受

**背景**：
- 需要管理5层状态（Server/UI/Form/URL/Persistent）
- TanStack Query适合Server State（数据缓存、实时更新）
- Zustand适合UI State（轻量级、TypeScript友好）

**决策**：
采用TanStack Query + Zustand混合方案：
- **TanStack Query**：管理Server State（API数据缓存、WebSocket实时更新）
- **Zustand**：管理UI State（当前领域、面板状态、Quantum特效状态）
- **React Hook Form**：管理Form State（表单验证、脏状态检测）
- **nuqs**：管理URL State（当前领域、股票代码、时间范围）
- **localStorage**：管理Persistent State（用户偏好、自选股列表）

**后果**：
- ✅ **正面**：职责清晰、性能优秀（TanStack Query缓存策略）、开发体验好（Zustand简洁API）
- ⚠️ **风险**：需要学习2个库（TanStack Query + Zustand），团队学习成本
- 🔄 **权衡**：选择混合方案而非单一方案（如Redux Toolkit），牺牲统一性换取性能和开发效率

### ADR-002: 选择Web Worker优化Quantum Background性能

**状态**：已接受

**背景**：
- Quantum Background需要绘制200-300个粒子
- 主线程绘制会导致UI卡顿、帧率下降
- 需要优化性能，保证60fps

**决策**：
采用Web Worker方案：
- **Worker线程**：计算粒子位置（updateParticles）
- **主线程**：渲染粒子（renderParticles）
- **通信方式**：postMessage传递粒子数据

**后果**：
- ✅ **正面**：主线程解放、帧率稳定60fps、电池消耗降低
- ⚠️ **风险**：Worker通信开销（postMessage序列化/反序列化）
- 🔄 **权衡**：选择Worker方案而非纯主线程方案，牺牲少量通信开销换取主线程流畅

### ADR-003: 选择filter: drop-shadow()替代box-shadow

**状态**：已接受

**背景**：
- Quantum Glow效果需要使用阴影/光晕
- `box-shadow`属性触发重排（reflow），性能差
- 需要优化微交互性能

**决策**：
采用`filter: drop-shadow()`替代`box-shadow`：
- **drop-shadow()**：只触发合成（compositing），性能好
- **box-shadow**：触发重排（reflow），性能差

**后果**：
- ✅ **正面**：微交互性能提升（60fps）、用户体验流畅
- ⚠️ **风险**：`drop-shadow()`不支持内阴影（inset），需要额外方案
- 🔄 **权衡**：选择性能优先，牺牲内阴影效果（可用伪元素模拟）

---

## 9. 实施路线图

> **当前进度（2026-06-16）**：Phase 1（架构搭建）+ Phase 2（核心组件）已完成；Phase 3 已完成 1/8（market-data 端到端）；7 领域页面为 stub 占位。

### Phase 1: 架构搭建（Week 1-2） — ✅ 完成

**目标**：建立完整的渲染架构，输出架构文档、代码框架

**任务**：
- [x] 创建4层架构目录结构（presentation/domain/shared/infrastructure）
- [x] 配置TanStack Query（queryClient、queryKeys）
- [x] 配置Zustand Store（uiStore、domainStores）
- [x] 配置React Hook Form（表单hooks）
- [x] 配置nuqs（URL State）
- [x] 实现WebSocket Manager（连接管理、重连机制）
- [x] 编写架构文档（`docs/architecture/前端渲染架构.md`）

**交付物**：
- 架构代码框架
- TanStack Query配置
- Zustand Store定义
- WebSocket Manager实现
- 架构文档

### Phase 2: 组件开发（Week 3-6） — ✅ 完成

**目标**：开发核心组件（布局组件、UI组件、Quantum组件）

**任务**：
- [x] 开发布局组件（TopBar、StatusBar；LeftSidebar/RightPanel 暂未启用）
- [x] 开发UI组件（Button、Card、Input、Tabs、Badge、Tooltip、Dialog、Select、Skeleton、Label、Separator 等 11 个 shadcn/ui 定制）
- [x] 开发Quantum组件（QuantumBackground + particleWorker + GlassPanel + QuantumText）
- [x] 开发图表组件（KLineChartEngine 沿用 V2）
- [x] 开发共享组件（PageFallback、DomainPageShell）

**交付物**：
- 布局组件库（2 个，三栏布局 TopBar + StatusBar + Outlet）
- UI组件库（11 个）
- Quantum组件库（3 个）
- 图表组件库（1 个 + 7 个 ChartTypeAdapter）
- 共享组件库（5+ 个）

### Phase 3: 领域页面开发（Week 7-10） — ⏳ 进行中（1/8）

**目标**：开发8个领域页面

**任务**：
- [x] 领域①：**market-data** 端到端实现（WatchlistPanel + ChartPanel + OrderPanel）
  - [x] `MarketDataPage.tsx` 三栏布局
  - [x] `WatchlistPanel.tsx` 自选股列表（持久化 localStorage）
  - [x] `ChartPanel.tsx` K线图（对接后端 /api/v1/market-data/kline + summary）
  - [x] `OrderPanel.tsx` 快速下单（玻璃态 + 对接后端 /api/v1/portfolio/orders/submit）
  - [x] `services/{klineApi,portfolioApi}.ts` v2.7 后端契约
  - [x] `hooks/{useKLineQuery,useKLineSummary,usePortfolioHooks}.ts`
  - [x] `store/useWatchlistStore.ts` Zustand + persist
- [ ] 领域②：factor 页面（FactorTreePanel、FactorDetailPanel、FactorChartPanel）— **stub 占位**
- [ ] 领域③：strategy 页面（StrategyListPanel、StrategyEditorPanel、StrategyMetaPanel）— **stub 占位**
- [ ] 领域④：backtest 页面（BacktestConfigPanel、BacktestResultPanel、PerformancePanel）— **stub 占位**
- [ ] 领域⑤：portfolio 页面（HoldingsPanel、AllocationChartPanel、RebalancePanel）— **stub 占位**
- [ ] 领域⑥：monitor 页面（AlertListPanel、MonitorDashboardPanel、AlertConfigPanel）— **stub 占位**
- [ ] 领域⑦：report 页面（ReportListPanel、ReportEditorPanel、ReportPreviewPanel）— **stub 占位**
- [ ] 领域⑧：risk 页面（RiskMetricsPanel、RiskChartPanel、StressTestPanel）— **stub 占位**

**交付物**：
- 1/8 领域页面（完整功能）— market-data 端到端
- 7/8 领域页面（占位壳 `DomainPageShell`）— 后续按业务优先级实现

### Phase 4: 性能优化（Week 11-12） — ⏳ 部分完成

**目标**：优化性能（Quantum Background、微交互、数据缓存）

**任务**：
- [x] Quantum Background Web Worker 集成（Comlink 通信 + dynamic DPR + document.hidden 暂停）
- [x] 路由级代码分割（8 领域 React.lazy）
- [x] React Query 缓存策略（staleTime/gcTime 按数据类型分层）
- [x] 跨设备性能自适应（mobile 粒子数减半）
- [ ] Chrome DevTools Performance 报告
- [ ] Lighthouse Score > 90

**交付物**：
- QuantumBackground V3 性能优化
- 路由级懒加载落地

### Phase 5: 测试与上线（Week 13-14） — ⬜ 待启动

**目标**：测试、修复Bug、部署上线

**任务**：
- [ ] 单元测试（Vitest，覆盖率>80%）
- [ ] E2E测试（Playwright，关键流程覆盖）
- [ ] 性能测试（Lighthouse CI、WebPageTest）
- [ ] 无障碍测试（axe-core，WCAG AAA合规）
- [ ] 部署到staging环境
- [ ] 用户验收测试（UAT）
- [ ] 部署到生产环境

**交付物**：
- 测试报告（单元+E2E+性能+无障碍）
- staging环境部署
- 生产环境部署

### 9.1 当前落地清单（2026-06-16）

| 模块 | 文件 | 状态 |
|---|---|---|
| **入口** | `main.tsx` | ✅ Query/Tooltip/Router Provider + QuantumBackground |
| **App 层** | `app/AppLayout.tsx` | ✅ 三栏布局 |
| | `app/PageFallback.tsx` | ✅ 路由级 fallback |
| | `app/DomainPageShell.tsx` | ✅ 7 领域占位壳 |
| | `app/layout/{TopBar,StatusBar}.tsx` | ✅ 导航 + 状态条 |
| **shared/ui** | 11 个 shadcn/ui 组件 | ✅ Button/Card/Input/Tabs/Badge/Tooltip/Dialog/Select/Skeleton/Label/Separator |
| **shared/quantum** | QuantumBackground + GlassPanel + QuantumText | ✅ |
| **shared/styles** | theme.css (HSL vars) | ✅ |
| **shared/config** | domainNav.ts | ✅ 8 领域导航 |
| **shared/utils** | cn.ts (clsx + tailwind-merge) | ✅ |
| **domains/market-data** | 端到端 | ✅ Page + 3 Panel + 3 Hook + 2 Api + 1 Store |
| **domains/{其它 7}** | stub 占位 | ✅ DomainPageShell |
| **infrastructure/cache** | queryClient | ✅ |
| **infrastructure/api** | customInstance | ✅ |
| **CI** | frontend_probe.py | ✅ V3 视觉栈指纹 + 8 领域目录校验 |
| **CI** | .gitlab-ci.yml | ✅ frontend:probe + frontend:build |
| **CI** | .gitea-ci/workflow.yaml | ✅ frontend-probe + frontend-build |
| **规则** | .trae/rules/02-frontend-react.md | ✅ V2.5 V3 视觉栈规范 |
| **规则** | .trae/rules/00-project-overview.md | ✅ V3 视觉栈条目 |

### 9.2 后续 Phase 3 待办（按业务优先级）

1. **Phase 3.2 — portfolio 端到端**（依赖后端 v2.7 portfolio 完整实现 ✅）
2. **Phase 3.3 — backtest 端到端**（依赖后端 backtest 完整实现）
3. **Phase 3.4 — factor 端到端**
4. **Phase 3.5 — strategy 端到端**（含 Monaco 编辑器）
5. **Phase 3.6 — risk 端到端**（v2 独立领域）
6. **Phase 3.7 — monitor 端到端**（WS 实时推送）
7. **Phase 3.8 — report 端到端**

---

## 10. 附录

### 10.1 性能基准（Performance Baseline）

| 指标 | 目标值 | 测量工具 |
|------|--------|----------|
| **首屏加载时间（FCP）** | < 1.5s | Lighthouse |
| **最大内容绘制（LCP）** | < 2.5s | Lighthouse |
| **交互延迟（INP）** | < 200ms | Lighthouse |
| **累积布局偏移（CLS）** | < 0.1 | Lighthouse |
| **Bundle大小（gzip）** | < 500KB | webpack-bundle-analyzer |
| **TanStack Query缓存命中率** | > 80% | React Query DevTools |
| **WebSocket重连成功率** | > 99% | 自定义监控 |
| **Quantum Background帧率** | 60fps | Chrome DevTools Performance |

### 10.2 浏览器兼容性

| 浏览器 | 最低版本 | 说明 |
|--------|----------|------|
| **Chrome** | 90+ | 完全支持 |
| **Firefox** | 88+ | 完全支持 |
| **Safari** | 14+ | 完全支持 |
| **Edge** | 90+ | 完全支持 |
| **IE** | 不支持 | 不兼容（使用现代API） |

### 10.3 文件结构

```
src/
├── components/
│   ├── layout/             # 布局组件
│   │   ├── TopBar.tsx
│   │   ├── LeftSidebar.tsx
│   │   ├── RightPanel.tsx
│   │   └── StatusBar.tsx
│   ├── ui/                 # UI组件（shadcn/ui定制）
│   │   ├── button.tsx
│   │   ├── input.tsx
│   │   ├── card.tsx
│   │   └── ...
│   ├── quantum/            # Quantum特色组件
│   │   ├── QuantumBackground.tsx
│   │   ├── QuantumGlow.tsx
│   │   └── GlassMorphism.tsx
│   ├── charts/             # 图表组件
│   │   ├── LightweightChartWrapper.tsx
│   │   ├── EquityChart.tsx
│   │   └── ...
│   ├── domain/             # 领域组件（8个领域）
│   │   ├── market-data/
│   │   ├── factor/
│   │   ├── strategy/
│   │   ├── backtest/
│   │   ├── portfolio/
│   │   ├── monitor/
│   │   ├── report/
│   │   └── risk/
│   └── shared/             # 共享组件
│       ├── MetricsCard.tsx
│       ├── StatusIndicator.tsx
│       └── TimeRangePicker.tsx
├── store/                  # Zustand Store
│   ├── uiStore.ts
│   └── domain/
│       ├── marketDataStore.ts
│       ├── factorStore.ts
│       └── ...
├── query/                  # TanStack Query
│   ├── queryClient.ts
│   ├── queryKeys.ts
│   └── websocketSync.ts
├── hooks/                  # 自定义Hooks
│   ├── useQuantumEffect.ts
│   ├── useMicroInteraction.ts
│   └── usePerformanceMonitor.ts
├── api/                    # API客户端
│   ├── client.ts
│   ├── websocket.ts
│   └── types.ts
├── workers/                # Web Worker
│   └── particleWorker.ts
├── styles/                 # 样式
│   ├── theme.css           # shadcn/ui主题
│   ├── quantum.css         # Quantum设计系统
│   └── tailwind.css        # Tailwind指令
├── App.tsx                 # 应用根组件
├── main.tsx                # 入口文件
└── vite-env.d.ts           # Vite类型声明
```

---

**文档版本**：v2.0 - Quant Terminal Pro适配版  
**最后更新**：2026-06-16  
**作者**：Software Architect Agent  
**审查者**：待定

---

## 下一步行动

1. **架构评审**：与前端Leader、技术总监评审这份渲染架构设计
2. **性能验证**：POC验证Quantum Background性能（Web Worker方案）
3. **代码规范制定**：制定代码规范（命名、目录结构、Git提交规范）
4. **开发启动**：按照实施路线图，启动Phase 1开发

**预期成果**：
- 一个高性能、可维护、适配Quant Terminal Pro设计的前端渲染架构
- 支持8个领域页面的高效渲染
- Quantum Background 60fps流畅动画
- 微交互流畅（无卡顿）
