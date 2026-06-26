# Lianghua 量化分析平台 - React 迁移系统架构设计

> 架构师：高见远 (Bob) | 日期：2025-06-11 | 版本：v1.0

---

## Part A: 系统设计

### 1. 实现方案

#### 1.1 核心技术挑战

| 挑战 | 详细说明 | 解决方案 |
|------|----------|----------|
| **图表引擎迁移** | 旧版使用全局单例模式管理 TradingView Lightweight Charts，React 中需转换为组件生命周期管理 | 使用 `useRef` + `useEffect` 管理图表实例，`useCallback` 绑定事件，卸载时自动清理 |
| **跨面板图表同步** | CanvasSyncManager 是全局单例，管理多个 chart 的 crosshair/timeScale 联动 | 使用 React Context 提供同步管理器，通过 `useSyncManager` Hook 暴露注册/注销方法 |
| **指标注册表迁移** | 旧版 `IndicatorRegistry` 是静态全局对象，17 种指标的计算函数内联定义 | 转为 TypeScript 类 + 模块化注册，每种指标独立文件，通过 `registerIndicator()` 声明式注册 |
| **状态管理复杂性** | 旧版 `AppState` 是一个巨大的全局对象，包含页面、股票、指标、WebSocket 等状态 | 拆分为多个 Zustand store：`useAppStore`（页面状态）、`useStockStore`（股票/自选）、`useIndicatorStore`（指标配置） |
| **渐进式迁移兼容** | 新旧版本需同时运行，Flask 路由需支持切换 | Flask 新增 `/react` 路由指向 `frontend/dist`，`/` 保持旧版，构建时输出到 `web/static/react/` |
| **API 响应格式适配** | 后端 API 返回格式不统一：有的是 `{code, data}` 有的是 `{code, error}` | 前端 API 服务层统一适配，TanStack Query 的 `queryFn` 中做格式归一化 |

#### 1.2 框架与库选型

| 类别 | 选择 | 版本 | 选型理由 |
|------|------|------|----------|
| **构建工具** | Vite | ^5.4 | 已初始化，HMR 快速，原生 ESM 支持 |
| **UI 框架** | React | ^18.3 | PRD 指定，Concurrent Features 支持 |
| **类型系统** | TypeScript | ~5.5 | PRD 指定，编译期类型安全 |
| **组件库** | MUI | ^5.16 | PRD 指定，深色主题开箱即用，丰富的表格/表单组件 |
| **服务端状态** | TanStack Query | ^5.59 | 已安装，自动缓存/重试/后台刷新，适合量化数据获取 |
| **客户端状态** | Zustand | ^2.5（需安装） | 轻量（1KB），无 Provider 包裹，支持 devtools，比 Redux 简洁 |
| **路由** | React Router | ^6.28 | 已安装，支持懒加载 |
| **K 线图表** | TradingView Lightweight Charts | ^5.0 | 已安装，与旧版一致，避免图表迁移风险 |
| **统计图表** | Chart.js + react-chartjs-2 | ^4.4 / ^5.2 | 已安装，与旧版一致，用于回测/统计/因子等模块 |
| **HTTP 客户端** | Axios | ^1.7 | 已安装，拦截器机制成熟 |
| **日期处理** | date-fns | ^3.6 | 已安装，tree-shaking 友好 |
| **工具库** | lodash-es | ^4.17（需安装） | 常用工具函数（debounce/cloneDeep），ESM 原生支持 |
| **开发测试** | Vitest + React Testing Library | P2阶段 | Vite 原生测试，无需额外配置 |

#### 1.3 架构模式

采用 **Feature-Based Architecture**（功能模块化架构）：

```
src/
├── components/       # 跨功能共享的 UI 组件
│   ├── common/       # 通用组件（ErrorBoundary, LoadingSpinner 等）
│   └── layout/       # 布局组件（AppLayout, Header 等）
├── features/         # 功能模块（核心业务逻辑）
│   ├── kline/        # K线图表模块
│   ├── indicators/   # 技术指标模块
│   ├── stockList/    # 股票列表模块
│   ├── backtest/     # 回测模块
│   ├── alert/        # 预警模块
│   ├── stats/        # 统计分析模块
│   ├── risk/         # 风险管理模块
│   ├── factor/       # 因子分析模块
│   ├── trades/       # 交易记录模块
│   ├── finance/      # 财务数据模块
│   └── dashboard/    # 仪表盘模块
├── hooks/            # 全局自定义 Hooks
├── services/         # API 服务层（Axios 封装 + 各模块服务）
├── stores/           # Zustand 客户端状态管理
├── types/            # TypeScript 类型定义
├── theme/            # MUI 主题配置
├── utils/            # 工具函数
└── config/           # 应用配置常量
```

**每个 feature 模块内部结构**：
```
features/kline/
├── components/       # 模块内组件
│   ├── KLineChart.tsx
│   ├── KLineToolbar.tsx
│   └── PeriodSelector.tsx
├── hooks/            # 模块内 Hooks
│   └── useKLine.ts
├── services/         # 模块内 API 调用（调用全局 apiClient）
│   └── klineService.ts
├── types/            # 模块内类型（可选，复杂模块独立定义）
│   └── index.ts
└── index.ts          # 模块导出入口
```

#### 1.4 数据流架构

```
┌─────────────────────────────────────────────────────────────┐
│                    React Component Layer                     │
│  (UI 渲染、用户交互、事件处理)                                │
├─────────────┬───────────────────────────┬───────────────────┤
│  Zustand    │   TanStack Query          │   React Context   │
│  (客户端状态)│   (服务端状态)             │   (跨组件共享)     │
│  - 页面状态  │   - K线数据缓存           │   - 图表同步管理器  │
│  - 股票列表  │   - 指标数据              │   - WebSocket 实例  │
│  - 指标配置  │   - 回测结果              │                   │
│  - UI 偏好   │   - 预警规则              │                   │
├─────────────┴───────────────────────────┴───────────────────┤
│                    Service Layer (API)                       │
│  apiClient (Axios) → 各模块 Service 函数                     │
├─────────────────────────────────────────────────────────────┤
│                    Flask Backend (API)                        │
│  /api/indicator, /api/alert, /api/stats, ...                │
└─────────────────────────────────────────────────────────────┘
```

---

### 2. 文件列表

以下是 `web/frontend/src/` 下需要创建/修改的完整文件列表：

```
web/frontend/
├── index.html                              # 入口 HTML
├── package.json                            # 依赖配置（需更新：添加 zustand, lodash-es）
├── vite.config.ts                          # Vite 配置（需更新：proxy, 构建输出路径）
├── tsconfig.json                           # TypeScript 配置
├── tsconfig.node.json                      # Node TypeScript 配置
├── src/
│   ├── main.tsx                            # 应用入口（React root 挂载）
│   ├── App.tsx                             # 根组件（Router + Theme + QueryClient）
│   ├── index.css                           # 全局样式
│   ├── vite-env.d.ts                       # Vite 类型声明
│   │
│   ├── config/                             # 【新增】应用配置
│   │   ├── constants.ts                    # 常量（颜色、尺寸、API 路径）
│   │   └── queryClient.ts                  # TanStack Query Client 配置
│   │
│   ├── theme/                              # 主题（已有，需完善）
│   │   ├── palette.ts                      # ✅ 色板定义
│   │   ├── typography.ts                   # ✅ 字体定义
│   │   └── theme.ts                        # ✅ MUI 主题
│   │
│   ├── types/                              # 类型定义（已有，需补充）
│   │   ├── common.ts                       # ✅ 通用类型
│   │   ├── kline.ts                        # ✅ K线类型
│   │   ├── indicator.ts                    # ✅ 指标类型
│   │   ├── backtest.ts                     # ✅ 回测类型
│   │   ├── alert.ts                        # ✅ 预警类型
│   │   ├── stats.ts                        # ✅ 统计类型
│   │   ├── risk.ts                         # ✅ 风险类型
│   │   ├── factor.ts                       # ✅ 因子类型
│   │   ├── finance.ts                      # ✅ 财务类型
│   │   ├── trade.ts                        # ✅ 交易类型
│   │   └── stock.ts                        # 【新增】股票列表类型
│   │
│   ├── services/                           # API 服务层（已有，需完善）
│   │   ├── apiClient.ts                    # ✅ Axios 客户端
│   │   ├── klineService.ts                 # ✅ K线服务
│   │   ├── indicatorService.ts             # ✅ 指标服务
│   │   ├── backtestService.ts              # ✅ 回测服务
│   │   ├── alertService.ts                 # ✅ 预警服务
│   │   ├── statsService.ts                 # ✅ 统计服务
│   │   ├── riskService.ts                  # ✅ 风险服务
│   │   ├── factorService.ts                # ✅ 因子服务
│   │   ├── financeService.ts               # ✅ 财务服务
│   │   ├── tradeService.ts                 # ✅ 交易服务
│   │   ├── stockService.ts                 # 【新增】股票搜索/管理服务
│   │   └── wsService.ts                    # ✅ WebSocket 服务
│   │
│   ├── stores/                             # 【新增】Zustand 状态管理
│   │   ├── useAppStore.ts                  # 应用全局状态（当前页面、加载状态等）
│   │   ├── useStockStore.ts                # 股票列表状态（当前股票、自选股列表）
│   │   └── useIndicatorStore.ts            # 指标配置状态（激活指标、参数）
│   │
│   ├── hooks/                              # 全局 Hooks（已有，需补充）
│   │   ├── useApi.ts                       # ✅ API Hook 封装
│   │   ├── useDebounce.ts                  # ✅ 防抖 Hook
│   │   ├── useLocalStorage.ts              # ✅ 本地存储 Hook
│   │   ├── useWebSocket.ts                 # ✅ WebSocket Hook
│   │   └── useChartSync.ts                 # 【新增】图表同步 Hook
│   │
│   ├── contexts/                           # 【新增】React Context
│   │   └── ChartSyncContext.tsx            # 图表同步管理器 Context
│   │
│   ├── components/                         # 共享组件（已有，需补充）
│   │   ├── common/
│   │   │   ├── ErrorBoundary.tsx           # ✅ 错误边界
│   │   │   ├── LoadingSpinner.tsx          # ✅ 加载指示器
│   │   │   ├── ChartCard.tsx               # ✅ 图表卡片
│   │   │   ├── DataTable.tsx               # ✅ 数据表格
│   │   │   ├── TabPanel.tsx                # ✅ Tab 面板
│   │   │   ├── ConfirmDialog.tsx           # 【新增】确认对话框
│   │   │   └── EmptyState.tsx              # 【新增】空状态组件
│   │   └── layout/
│   │       ├── AppLayout.tsx               # ✅ 主布局
│   │       ├── Header.tsx                  # ✅ 头部导航
│   │       ├── LeftPanel.tsx               # ✅ 左侧面板
│   │       ├── CenterPanel.tsx             # ✅ 中心面板
│   │       ├── RightPanel.tsx              # ✅ 右侧面板
│   │       └── StatusBar.tsx               # ✅ 状态栏
│   │
│   ├── features/                           # 功能模块
│   │   ├── kline/                          # ✅ K线图表模块（已有）
│   │   │   ├── components/
│   │   │   │   ├── KLineChart.tsx
│   │   │   │   ├── KLineToolbar.tsx
│   │   │   │   ├── PeriodSelector.tsx
│   │   │   │   └── KLineView.tsx
│   │   │   └── hooks/
│   │   │       └── useKLine.ts
│   │   │
│   │   ├── indicators/                     # ✅ 技术指标模块（已有）
│   │   │   ├── components/
│   │   │   │   ├── IndicatorConfig.tsx
│   │   │   │   └── IndicatorList.tsx
│   │   │   ├── hooks/
│   │   │   │   └── useIndicators.ts
│   │   │   └── indicatorRegistry.ts
│   │   │
│   │   ├── stockList/                      # ✅ 股票列表模块（已有）
│   │   │   ├── components/
│   │   │   │   ├── StockCard.tsx
│   │   │   │   ├── StockList.tsx
│   │   │   │   └── StockSearch.tsx
│   │   │   └── hooks/
│   │   │       └── useStocks.ts
│   │   │
│   │   ├── backtest/                       # 【新增】回测模块
│   │   │   ├── components/
│   │   │   │   ├── BacktestPanel.tsx       # 回测主面板
│   │   │   │   ├── BacktestConfig.tsx      # 回测配置
│   │   │   │   ├── StrategySelector.tsx    # 策略选择器
│   │   │   │   ├── EquityCurve.tsx         # 收益曲线图
│   │   │   │   └── TradeHistory.tsx        # 交易历史表格
│   │   │   └── hooks/
│   │   │       └── useBacktest.ts
│   │   │
│   │   ├── alert/                          # 【新增】预警模块
│   │   │   ├── components/
│   │   │   │   ├── AlertPanel.tsx          # 预警主面板
│   │   │   │   ├── AlertRuleForm.tsx       # 预警规则表单
│   │   │   │   ├── ConditionBuilder.tsx    # 条件构建器
│   │   │   │   └── AlertHistory.tsx        # 预警历史列表
│   │   │   └── hooks/
│   │   │       └── useAlerts.ts
│   │   │
│   │   ├── stats/                          # 【新增】统计分析模块
│   │   │   ├── components/
│   │   │   │   ├── StatsPanel.tsx          # 统计主面板
│   │   │   │   ├── GranularitySelector.tsx # 粒度选择器
│   │   │   │   └── DistributionChart.tsx   # 分布图
│   │   │   └── hooks/
│   │   │       └── useStats.ts
│   │   │
│   │   ├── risk/                           # 【新增】风险管理模块
│   │   │   ├── components/
│   │   │   │   ├── RiskPanel.tsx           # 风险主面板
│   │   │   │   ├── StopLossConfig.tsx      # 止损配置
│   │   │   │   ├── PositionCalculator.tsx  # 仓位计算器
│   │   │   │   └── PresetSelector.tsx      # 预设方案
│   │   │   └── hooks/
│   │   │       └── useRisk.ts
│   │   │
│   │   ├── factor/                         # 【新增】因子分析模块
│   │   │   ├── components/
│   │   │   │   ├── FactorPanel.tsx         # 因子主面板
│   │   │   │   ├── FactorList.tsx          # 因子列表
│   │   │   │   ├── ICAnalysis.tsx          # IC 分析
│   │   │   │   ├── LayeredBacktest.tsx     # 分层回测
│   │   │   │   └── FactorDecay.tsx         # 因子衰减
│   │   │   └── hooks/
│   │   │       └── useFactor.ts
│   │   │
│   │   ├── trades/                         # 【新增】交易记录模块
│   │   │   ├── components/
│   │   │   │   ├── TradePanel.tsx          # 交易主面板
│   │   │   │   ├── TradeList.tsx           # 交易列表
│   │   │   │   ├── TradeSummary.tsx        # 交易摘要
│   │   │   │   └── PositionList.tsx        # 持仓列表
│   │   │   └── hooks/
│   │   │       └── useTrades.ts
│   │   │
│   │   ├── finance/                        # 【新增】财务数据模块
│   │   │   ├── components/
│   │   │   │   ├── FinancePanel.tsx        # 财务主面板
│   │   │   │   ├── IncomeStatement.tsx     # 利润表
│   │   │   │   ├── BalanceSheet.tsx        # 资产负债表
│   │   │   │   ├── CashFlow.tsx            # 现金流量表
│   │   │   │   └── CompanyOverview.tsx     # 公司概况
│   │   │   └── hooks/
│   │   │       └── useFinance.ts
│   │   │
│   │   └── dashboard/                      # 【新增】仪表盘模块
│   │       ├── components/
│   │       │   ├── DashboardPanel.tsx      # 仪表盘主面板
│   │       │   ├── MarketOverview.tsx      # 市场概览
│   │       │   ├── WatchlistMonitor.tsx    # 自选股监控
│   │       │   ├── RecentAlerts.tsx        # 最近预警
│   │       │   └── BacktestSummary.tsx     # 回测摘要
│   │       └── hooks/
│   │           └── useDashboard.ts
│   │
│   └── utils/                              # 【新增】工具函数
│       ├── format.ts                       # 格式化工具（金额/百分比/日期）
│       ├── market.ts                       # 市场工具（代码解析/颜色映射）
│       └── chartHelpers.ts                 # 图表辅助工具
```

**图例**：✅ = 已有文件（需完善） | 【新增】 = 需要新建的文件

---

### 3. 数据结构和接口

```mermaid
classDiagram
    direction TB

    %% ====== 类型定义层 ======
    class KLineDataPoint {
        +string time
        +number open
        +number high
        +number low
        +number close
        +number volume
        +number? turnover
    }

    class IndicatorDefinition {
        +string id
        +string name
        +OverlayType type
        +ParamDef[] params
        +calculate(data: KLineDataPoint[], params: Record~string, number~) IndicatorResult[]
    }

    class IndicatorResult {
        +string time
        +number? value
        +number? value2
        +number? value3
        +Record~string, number~? extra
    }

    class StockInfo {
        +string code
        +string name
        +MarketType market
        +string? industry
    }

    class AlertRule {
        +string id
        +string stockCode
        +string indicator
        +CompareOperator operator
        +number threshold
        +boolean enabled
        +string? createdAt
    }

    class BacktestConfig {
        +string stockCode
        +string strategy
        +string startDate
        +string endDate
        +Record~string, number~ params
    }

    class BacktestResult {
        +string id
        +BacktestConfig config
        +EquityPoint[] equity
        +TradeRecord[] trades
        +BacktestSummary summary
    }

    class RiskConfig {
        +StopLossType stopLossType
        +number stopLossValue
        +TakeProfitType takeProfitType
        +number takeProfitValue
        +number maxDrawdown
        +number maxPosition
    }

    class FactorInfo {
        +string id
        +string name
        +string category
        +string description
    }

    class FinanceData {
        +string stockCode
        +string reportDate
        +Record~string, number~ items
    }

    %% ====== 服务层 ======
    class ApiClient {
        +get(url: string, params?) Promise
        +post(url: string, data?) Promise
        +put(url: string, data?) Promise
        +delete(url: string) Promise
    }

    class KLineService {
        +fetchKLine(code: string, params: KLineParams) Promise~KLineDataPoint[]~
        +fetchStockList() Promise~StockInfo[]~
        +searchStocks(keyword: string) Promise~StockInfo[]~
    }

    class IndicatorService {
        +fetchIndicatorData(code: string, indicatorId: string, params?) Promise
        +calculateLocally(id: string, data: KLineDataPoint[], params?) IndicatorResult[]
    }

    class BacktestService {
        +runBacktest(config: BacktestConfig) Promise~BacktestResult~
        +fetchBacktestHistory() Promise~BacktestResult[]~
        +exportBacktestJSON(result: BacktestResult) void
    }

    class AlertService {
        +fetchRules() Promise~AlertRule[]~
        +createRule(rule: Omit~AlertRule, "id"~) Promise~AlertRule~
        +updateRule(id: string, rule: Partial~AlertRule~) Promise~AlertRule~
        +deleteRule(id: string) Promise~void~
        +toggleRule(id: string, enabled: boolean) Promise~void~
    }

    class StatsService {
        +fetchStats(code: string, granularity: string, range?) Promise
    }

    class RiskService {
        +fetchConfig() Promise~RiskConfig~
        +saveConfig(config: RiskConfig) Promise~void~
        +fetchPresets() Promise~Record~string, RiskConfig~~
    }

    class FactorService {
        +fetchFactors() Promise~FactorInfo[]~
        +calculateIC(factorId: string, stockCodes: string[]) Promise
        +runLayeredBacktest(factorId: string, layers: number) Promise
    }

    class FinanceService {
        +fetchIncomeStatement(code: string) Promise~FinanceData[]~
        +fetchBalanceSheet(code: string) Promise~FinanceData[]~
        +fetchCashFlow(code: string) Promise~FinanceData[]~
        +fetchCompanyOverview(code: string) Promise
    }

    class TradeService {
        +fetchTrades(params?) Promise
        +fetchSummary() Promise
        +fetchPositions() Promise
    }

    %% ====== Store 层 ======
    class AppStore {
        +string currentPage
        +boolean isLoading
        +string? loadingText
        +setCurrentPage(page: string) void
        +setLoading(loading: boolean, text?: string) void
    }

    class StockStore {
        +string currentStock
        +string currentPeriod
        +StockInfo[] watchlist
        +Record~string, StockInfo~ searchCache
        +setCurrentStock(code: string) void
        +setCurrentPeriod(period: string) void
        +addToWatchlist(stock: StockInfo) void
        +removeFromWatchlist(code: string) void
    }

    class IndicatorStore {
        +string[] activeOverlay
        +string[] activeIndependent
        +Record~string, number[]~ params
        +toggleIndicator(id: string) void
        +updateParams(id: string, params: number[]) void
    }

    %% ====== 图表同步 ======
    class ChartSyncManager {
        +IChartApi[] charts
        +boolean _isSyncing
        +addChart(chart: IChartApi) void
        +removeChart(chart: IChartApi) void
        +clearCharts() void
        +syncCrosshair(source: IChartApi, param: object) void
        +syncTimeScale(source: IChartApi) void
    }

    %% ====== 关系 ======
    ApiClient <-- KLineService
    ApiClient <-- BacktestService
    ApiClient <-- AlertService
    ApiClient <-- StatsService
    ApiClient <-- RiskService
    ApiClient <-- FactorService
    ApiClient <-- FinanceService
    ApiClient <-- TradeService

    KLineService ..> KLineDataPoint : returns
    IndicatorService ..> IndicatorDefinition : uses
    IndicatorService ..> IndicatorResult : returns
    BacktestService ..> BacktestConfig : accepts
    BacktestService ..> BacktestResult : returns
    AlertService ..> AlertRule : CRUD
    RiskService ..> RiskConfig : manages
    FactorService ..> FactorInfo : manages
    FinanceService ..> FinanceData : returns

    IndicatorStore --> IndicatorDefinition : references
    StockStore --> StockInfo : manages
```

---

### 4. 程序调用流程

#### 4.1 应用初始化

```mermaid
sequenceDiagram
    participant main as main.tsx
    participant App as App.tsx
    participant QueryClient as TanStack Query
    participant Theme as MUI Theme
    participant Router as React Router
    participant Layout as AppLayout
    participant Stores as Zustand Stores

    main->>App: createRoot().render()
    App->>QueryClient: new QueryClient({...})
    App->>Theme: ThemeProvider(theme)
    App->>Router: BrowserRouter
    App->>Layout: <AppLayout />
    Layout->>Stores: useAppStore() 初始化
    Layout->>Layout: 渲染 Header + 三栏
    Layout->>Layout: LeftPanel: 股票列表
    Layout->>Layout: CenterPanel: K线图表
    Layout->>Layout: RightPanel: Tab 导航
```

#### 4.2 K线数据加载

```mermaid
sequenceDiagram
    participant Stock as StockList 组件
    participant Store as StockStore
    participant KLine as KLineView 组件
    participant Hook as useKLine Hook
    participant Query as TanStack Query
    participant Service as KLineService
    participant API as Flask Backend

    Stock->>Store: setCurrentStock("SH.601138")
    Store->>KLine: 触发 re-render (currentStock 变化)
    KLine->>Hook: useKLine(currentStock, period)
    Hook->>Query: useQuery(["kline", code, period])
    Query->>Service: fetchKLine(code, {type: period})
    Service->>API: GET /api/kline/SH.601138?type=day
    API-->>Service: {code: 0, data: [...klineData]}
    Service-->>Query: KLineDataPoint[]
    Query-->>Hook: {data, isLoading, error}
    Hook-->>KLine: KLineDataPoint[]
    KLine->>KLine: TradingView chart.setData(data)
    KLine->>KLine: 计算并叠加指标
```

#### 4.3 技术指标切换

```mermaid
sequenceDiagram
    participant User as 用户
    participant Config as IndicatorConfig
    participant Store as IndicatorStore
    participant Registry as IndicatorRegistry
    participant Chart as KLineChart
    participant Sync as ChartSyncManager

    User->>Config: 勾选 MACD 指标
    Config->>Store: toggleIndicator("MACD")
    Store->>Store: activeIndependent.push("MACD")
    Store->>Chart: 触发 re-render
    Chart->>Registry: IndicatorRegistry.get("MACD")
    Registry-->>Chart: {type: "independent", params: [12,26,9]}
    Chart->>Chart: 创建子图表 (MACD 面板)
    Chart->>Registry: calculate("MACD", klineData, params)
    Registry-->>Chart: MACD/Signal/Histogram 数据
    Chart->>Chart: 渲染 MACD 系列
    Chart->>Sync: syncManager.addChart(macdChart)
    Sync->>Sync: 绑定 crosshair/timeScale 同步事件
```

#### 4.4 回测执行

```mermaid
sequenceDiagram
    participant User as 用户
    participant Config as BacktestConfig
    participant Panel as BacktestPanel
    participant Hook as useBacktest Hook
    participant Query as TanStack Query Mutation
    participant Service as BacktestService
    participant API as Flask Backend
    participant WS as WebSocket

    User->>Config: 选择策略 + 设置参数
    User->>Panel: 点击"开始回测"
    Panel->>Hook: mutate(backtestConfig)
    Hook->>Query: useMutation()
    Query->>Service: runBacktest(config)
    Service->>API: POST /api/backtest/run {...}
    API->>WS: 广播回测进度
    WS-->>Hook: onProgress: {progress: 45%}
    Hook-->>Panel: 更新进度条
    API-->>Service: BacktestResult
    Service-->>Query: 成功
    Query-->>Panel: 渲染收益曲线 + 交易历史
```

#### 4.5 预警规则管理

```mermaid
sequenceDiagram
    participant User as 用户
    participant Form as AlertRuleForm
    participant Builder as ConditionBuilder
    participant Panel as AlertPanel
    participant Hook as useAlerts Hook
    participant Query as TanStack Query
    participant Service as AlertService
    participant API as Flask Backend

    User->>Builder: 设置条件 (RSI > 70)
    Builder->>Form: {indicator: "RSI", operator: ">", value: 70}
    User->>Form: 选择股票 + 启用
    User->>Panel: 点击"保存规则"
    Panel->>Hook: createRule(ruleData)
    Hook->>Query: useMutation()
    Query->>Service: createRule(ruleData)
    Service->>API: POST /api/alert/rule {...}
    API-->>Service: AlertRule (with id)
    Service-->>Query: 成功
    Query->>Query: invalidateQueries(["alerts"])
    Query-->>Panel: 刷新预警列表
```

---

### 5. 待明确事项

| # | 问题 | 影响范围 | 我的建议默认方案 |
|---|------|----------|-----------------|
| Q1 | Zustand 是否引入？还是使用 React Context + useReducer？ | 状态管理 | 引入 Zustand（~1KB），比 Context+Reducer 更简洁，支持 devtools |
| Q2 | 构建输出路径：是输出到 `web/static/react/` 还是保持 `web/frontend/dist/`？ | 部署/路由 | 输出到 `web/static/react/`，Flask 直接静态文件服务，`/react` 路径 |
| Q3 | 旧版 JS 中有些 API 端点在后端 `app.py` 中直接定义（非蓝图），这些如何处理？ | API 层 | 统计 `app.py` 中所有直接路由端点，一并在前端服务层覆盖 |
| Q4 | Chart.js 图表是否需要统一封装为通用组件，还是各模块各自封装？ | 图表组件 | 统一封装 `ChartCard` + `ChartFactory`，各模块传入 config 即可 |
| Q5 | 指标计算在前端还是后端？旧版部分指标前端计算（MA/EMA/BOLL），部分后端计算 | 指标系统 | 保持现有分工：简单指标前端计算（indicatorRegistry.ts），复杂指标后端 API |
| Q6 | 图表同步是否作为 P0 任务？旧版 canvas_sync.js 约 120 行，迁移成本不高 | 同步功能 | 图表同步归入 P1（R14），P0 阶段先确保单图表正常工作 |

---

## Part B: 任务分解

### 6. 依赖包清单

**已有依赖**（package.json 中已声明）：
```json
{
  "react": "^18.3.1",
  "react-dom": "^18.3.1",
  "react-router-dom": "^6.28.0",
  "@mui/material": "^5.16.7",
  "@mui/icons-material": "^5.16.7",
  "@emotion/react": "^11.13.0",
  "@emotion/styled": "^11.13.0",
  "@tanstack/react-query": "^5.59.0",
  "axios": "^1.7.7",
  "chart.js": "^4.4.6",
  "react-chartjs-2": "^5.2.0",
  "lightweight-charts": "^5.0.0",
  "date-fns": "^3.6.0",
  "typescript": "~5.5.4",
  "vite": "^5.4.11",
  "@vitejs/plugin-react": "^4.3.4"
}
```

**需新增依赖**：
```json
{
  "zustand": "^5.0.0": "轻量客户端状态管理",
  "lodash-es": "^4.17.21": "工具函数（debounce/cloneDeep）",
  "@types/lodash-es": "^4.17.12": "lodash-es 类型定义"
}
```

**P2 阶段可选依赖**：
```json
{
  "vitest": "^2.0.0": "单元测试框架",
  "@testing-library/react": "^16.0.0": "React 组件测试",
  "@testing-library/jest-dom": "^6.0.0": "DOM 断言",
  "msw": "^2.0.0": "API Mock",
  "playwright": "^1.40.0": "E2E 测试"
}
```

---

### 7. 任务列表（按依赖顺序）

#### T01: 项目基础设施 + 类型定义 + API 服务层
- **Task ID**: T01
- **Task Name**: 项目基础设施搭建（配置 + 类型 + 服务层 + 状态管理）
- **Source Files**:
  - `package.json`（更新依赖：zustand, lodash-es）
  - `vite.config.ts`（更新 proxy 和构建输出配置）
  - `src/config/constants.ts`（新建）
  - `src/config/queryClient.ts`（新建）
  - `src/types/common.ts`（完善）
  - `src/types/stock.ts`（新建）
  - `src/types/kline.ts`（完善）
  - `src/types/indicator.ts`（完善）
  - `src/types/backtest.ts`（完善）
  - `src/types/alert.ts`（完善）
  - `src/types/stats.ts`（完善）
  - `src/types/risk.ts`（完善）
  - `src/types/factor.ts`（完善）
  - `src/types/finance.ts`（完善）
  - `src/types/trade.ts`（完善）
  - `src/services/apiClient.ts`（完善拦截器）
  - `src/services/klineService.ts`（完善）
  - `src/services/stockService.ts`（新建）
  - `src/services/indicatorService.ts`（完善）
  - `src/services/backtestService.ts`（完善）
  - `src/services/alertService.ts`（完善）
  - `src/services/statsService.ts`（完善）
  - `src/services/riskService.ts`（完善）
  - `src/services/factorService.ts`（完善）
  - `src/services/financeService.ts`（完善）
  - `src/services/tradeService.ts`（完善）
  - `src/services/wsService.ts`（完善）
  - `src/stores/useAppStore.ts`（新建）
  - `src/stores/useStockStore.ts`（新建）
  - `src/stores/useIndicatorStore.ts`（新建）
  - `src/utils/format.ts`（新建）
  - `src/utils/market.ts`（新建）
  - `src/hooks/useApi.ts`（完善）
  - `src/hooks/useWebSocket.ts`（完善）
  - `src/hooks/useChartSync.ts`（新建）
  - `src/contexts/ChartSyncContext.tsx`（新建）
- **Dependencies**: 无（基础任务）
- **Priority**: P0

#### T02: 布局系统 + 主题 + 路由 + 入口
- **Task ID**: T02
- **Task Name**: 应用入口 + MUI 主题 + 三栏布局 + 路由配置
- **Source Files**:
  - `src/main.tsx`（更新：QueryClientProvider + ThemeProvider）
  - `src/App.tsx`（更新：路由配置 + 全局 Provider）
  - `src/theme/palette.ts`（验证色板）
  - `src/theme/typography.ts`（验证字体）
  - `src/theme/theme.ts`（验证主题）
  - `src/components/layout/AppLayout.tsx`（完善三栏布局）
  - `src/components/layout/Header.tsx`（完善）
  - `src/components/layout/LeftPanel.tsx`（完善）
  - `src/components/layout/CenterPanel.tsx`（完善）
  - `src/components/layout/RightPanel.tsx`（完善 + Tab 导航）
  - `src/components/layout/StatusBar.tsx`（完善）
  - `src/components/common/ErrorBoundary.tsx`（验证）
  - `src/components/common/LoadingSpinner.tsx`（完善）
  - `src/components/common/ConfirmDialog.tsx`（新建）
  - `src/components/common/EmptyState.tsx`（新建）
  - `src/index.css`（更新全局样式）
- **Dependencies**: T01
- **Priority**: P0

#### T03: 核心功能模块（K线 + 指标 + 股票列表）
- **Task ID**: T03
- **Task Name**: K线图表 + 技术指标系统 + 股票列表 + WebSocket 实时数据
- **Source Files**:
  - `src/features/kline/components/KLineChart.tsx`（完善 TradingView 封装）
  - `src/features/kline/components/KLineToolbar.tsx`（完善）
  - `src/features/kline/components/KLineView.tsx`（完善集成）
  - `src/features/kline/components/PeriodSelector.tsx`（完善）
  - `src/features/kline/hooks/useKLine.ts`（完善 TanStack Query 集成）
  - `src/features/indicators/indicatorRegistry.ts`（完善：迁移 17 种指标计算）
  - `src/features/indicators/components/IndicatorConfig.tsx`（完善）
  - `src/features/indicators/components/IndicatorList.tsx`（完善）
  - `src/features/indicators/hooks/useIndicators.ts`（完善）
  - `src/features/stockList/components/StockCard.tsx`（完善市场颜色）
  - `src/features/stockList/components/StockList.tsx`（完善）
  - `src/features/stockList/components/StockSearch.tsx`（完善搜索功能）
  - `src/features/stockList/hooks/useStocks.ts`（完善）
  - `src/utils/chartHelpers.ts`（新建：图表辅助工具）
- **Dependencies**: T01, T02
- **Priority**: P0

#### T04: P1 业务功能模块（回测 + 预警 + 统计 + 风险 + 因子 + 仪表盘）
- **Task ID**: T04
- **Task Name**: P1 业务模块迁移（回测/预警/统计/风险/因子/仪表盘/图表同步）
- **Source Files**:
  - `src/features/backtest/components/BacktestPanel.tsx`（新建）
  - `src/features/backtest/components/BacktestConfig.tsx`（新建）
  - `src/features/backtest/components/StrategySelector.tsx`（新建）
  - `src/features/backtest/components/EquityCurve.tsx`（新建）
  - `src/features/backtest/components/TradeHistory.tsx`（新建）
  - `src/features/backtest/hooks/useBacktest.ts`（新建）
  - `src/features/alert/components/AlertPanel.tsx`（新建）
  - `src/features/alert/components/AlertRuleForm.tsx`（新建）
  - `src/features/alert/components/ConditionBuilder.tsx`（新建）
  - `src/features/alert/components/AlertHistory.tsx`（新建）
  - `src/features/alert/hooks/useAlerts.ts`（新建）
  - `src/features/stats/components/StatsPanel.tsx`（新建）
  - `src/features/stats/components/GranularitySelector.tsx`（新建）
  - `src/features/stats/components/DistributionChart.tsx`（新建）
  - `src/features/stats/hooks/useStats.ts`（新建）
  - `src/features/risk/components/RiskPanel.tsx`（新建）
  - `src/features/risk/components/StopLossConfig.tsx`（新建）
  - `src/features/risk/components/PositionCalculator.tsx`（新建）
  - `src/features/risk/components/PresetSelector.tsx`（新建）
  - `src/features/risk/hooks/useRisk.ts`（新建）
  - `src/features/factor/components/FactorPanel.tsx`（新建）
  - `src/features/factor/components/FactorList.tsx`（新建）
  - `src/features/factor/components/ICAnalysis.tsx`（新建）
  - `src/features/factor/components/LayeredBacktest.tsx`（新建）
  - `src/features/factor/components/FactorDecay.tsx`（新建）
  - `src/features/factor/hooks/useFactor.ts`（新建）
  - `src/features/dashboard/components/DashboardPanel.tsx`（新建）
  - `src/features/dashboard/components/MarketOverview.tsx`（新建）
  - `src/features/dashboard/components/WatchlistMonitor.tsx`（新建）
  - `src/features/dashboard/components/RecentAlerts.tsx`（新建）
  - `src/features/dashboard/components/BacktestSummary.tsx`（新建）
  - `src/features/dashboard/hooks/useDashboard.ts`（新建）
- **Dependencies**: T01, T02, T03
- **Priority**: P1

#### T05: P2 模块 + 性能优化 + 集成测试 + 旧代码归档
- **Task ID**: T05
- **Task Name**: P2 模块（交易/财务）+ 性能优化 + Flask 路由切换 + 旧代码归档
- **Source Files**:
  - `src/features/trades/components/TradePanel.tsx`（新建）
  - `src/features/trades/components/TradeList.tsx`（新建）
  - `src/features/trades/components/TradeSummary.tsx`（新建）
  - `src/features/trades/components/PositionList.tsx`（新建）
  - `src/features/trades/hooks/useTrades.ts`（新建）
  - `src/features/finance/components/FinancePanel.tsx`（新建）
  - `src/features/finance/components/IncomeStatement.tsx`（新建）
  - `src/features/finance/components/BalanceSheet.tsx`（新建）
  - `src/features/finance/components/CashFlow.tsx`（新建）
  - `src/features/finance/components/CompanyOverview.tsx`（新建）
  - `src/features/finance/hooks/useFinance.ts`（新建）
  - `src/App.tsx`（更新：React.lazy 懒加载）
  - `web/app.py`（更新：添加 /react 路由，新版构建输出路径）
  - `web/static/` 目录（迁移完成后备份归档）
- **Dependencies**: T01, T02, T03, T04
- **Priority**: P2

---

### 8. 共享知识（跨文件约定）

#### 8.1 API 响应格式
```typescript
// 后端 API 统一响应格式（部分接口可能不完全一致，前端服务层做适配）
interface ApiResponse<T> {
  code: number;       // 0=成功, -1=失败
  data: T;            // 业务数据
  error?: string;     // 错误信息（部分接口用 error）
  message?: string;   // 消息（部分接口用 message）
}
```

#### 8.2 命名约定
- **组件文件**: PascalCase（如 `KLineChart.tsx`）
- **Hook 文件**: camelCase，`use` 前缀（如 `useKLine.ts`）
- **Service 文件**: camelCase，`Service` 后缀（如 `klineService.ts`）
- **Store 文件**: camelCase，`use` 前缀 + `Store` 后缀（如 `useAppStore.ts`）
- **Type 文件**: camelCase（如 `kline.ts`）
- **CSS 类名**: BEM 或 Tailwind-like（MUI sx prop 优先）

#### 8.3 主题色板常量
```typescript
// src/config/constants.ts
export const COLORS = {
  bgPrimary: '#0d1117',     // 页面主体背景
  bgSecondary: '#161b22',   // 面板、图表背景
  bgCard: '#21262d',        // 卡片、表格行
  accentPrimary: '#3b82f6', // 按钮、链接、活跃
  accentSecondary: '#8b5cf6',
  colorUp: '#f85149',       // 涨色
  colorDown: '#3fb950',     // 跌色
  textPrimary: '#e6edf3',
  textSecondary: '#8b949e',
  textMuted: '#484f58',
  borderColor: '#30363d',
  // 市场颜色
  marketSH: '#ef5350',      // 上海
  marketSZ: '#26a69a',      // 深圳
  marketHK: '#42a5f5',      // 香港
  marketUS: '#ab47bc',      // 美国
} as const;
```

#### 8.4 布局尺寸常量
```typescript
export const LAYOUT = {
  headerHeight: 56,
  statusBarHeight: 28,
  leftPanelWidth: 240,
  rightPanelWidth: 320,
} as const;
```

#### 8.5 TanStack Query 缓存策略
```typescript
// src/config/queryClient.ts
export const STALE_TIMES = {
  kline: 30_000,          // K线数据 30s
  indicators: 30_000,     // 指标数据 30s
  stockList: 300_000,     // 股票列表 5min
  backtest: 60_000,       // 回测结果 1min
  alerts: 10_000,         // 预警规则 10s（需实时性）
  stats: 60_000,          // 统计数据 1min
  risk: 300_000,          // 风险配置 5min
  factors: 120_000,       // 因子数据 2min
  finance: 300_000,       // 财务数据 5min
  trades: 30_000,         // 交易记录 30s
} as const;
```

#### 8.6 WebSocket 消息格式
```typescript
// 旧版 WebSocket 消息格式（需保持兼容）
interface WSMessage {
  type: 'progress' | 'anomaly' | 'backtest_result' | 'alert' | 'price_update';
  data: unknown;
}
```

#### 8.7 Flask 路由兼容
```python
# web/app.py 中新增路由（T05 阶段执行）
@app.route('/react')
@app.route('/react/<path:path>')
def serve_react(path='index.html'):
    return send_from_directory('static/react', path)
```

---

### 9. 任务依赖图

```mermaid
graph TD
    T01["T01: 项目基础设施<br/>类型 + 服务层 + 状态管理 + 工具"]
    T02["T02: 布局系统<br/>主题 + 三栏布局 + 路由 + 入口"]
    T03["T03: 核心功能<br/>K线 + 指标 + 股票列表 + WS"]
    T04["T04: P1 业务模块<br/>回测/预警/统计/风险/因子/仪表盘"]
    T05["T05: P2 + 优化<br/>交易/财务 + 性能 + 归档"]

    T01 --> T02
    T01 --> T03
    T02 --> T03
    T03 --> T04
    T01 --> T04
    T02 --> T04
    T04 --> T05

    style T01 fill:#1f6feb,stroke:#58a6ff,color:#fff
    style T02 fill:#1f6feb,stroke:#58a6ff,color:#fff
    style T03 fill:#238636,stroke:#3fb950,color:#fff
    style T04 fill:#9e6a03,stroke:#d29922,color:#fff
    style T05 fill:#6e40c9,stroke:#a371f7,color:#fff
```

**依赖说明**：
- T01 是所有任务的基础（类型定义、服务层、状态管理）
- T02 和 T03 有部分并行空间：T02 完成布局后 T03 可开始开发组件
- T04 依赖 T03 的核心组件（K线、指标注册表）和 T02 的布局（Tab 导航）
- T05 是最后阶段，依赖所有前置任务完成

---

## 附录 A: 旧版模块 → React 模块映射表

| 旧版文件 | React 模块 | 迁移复杂度 | 说明 |
|----------|------------|-----------|------|
| `app.js` (50KB) | stores/ + components/layout/ | 高 | 全局状态拆分为 Zustand stores，UI 部分分散到布局组件 |
| `kline.js` (30KB) | features/kline/ | 高 | TradingView 封装为核心组件，需处理生命周期 |
| `indicator.js` (20KB) | features/indicators/ | 中 | 计算逻辑迁移到 indicatorRegistry.ts |
| `indicator_registry.js` (24KB) | features/indicators/indicatorRegistry.ts | 中 | 注册模式直接迁移为 TS 类 |
| `canvas_sync.js` (5KB) | contexts/ChartSyncContext.tsx | 低 | 全局单例转为 React Context |
| `backtest.js` (12KB) | features/backtest/ | 中 | 配置面板 + Chart.js 图表 |
| `alert.js` (12KB) | features/alert/ | 中 | CRUD 表单 + 条件构建器 |
| `stats.js` (17KB) | features/stats/ | 中 | 粒度选择 + Chart.js 分布图 |
| `risk.js` (9KB) | features/risk/ | 低 | 配置表单 + 计算器 |
| `factor.js` (28KB) | features/factor/ | 高 | 多个子视图 + Chart.js 图表 |
| `trades.js` (14KB) | features/trades/ | 中 | 表格 + 分页 + K线标记 |
| `finance.js` (19KB) | features/finance/ | 中 | 三表展示 + 格式化 |
| `dashboard.js` (8KB) | features/dashboard/ | 低 | 聚合多个数据源的概览 |
