# 富途量化分析系统 — React 迁移架构设计方案

> **Architect**: Bob  
> **Date**: 2025-07-02  
> **Target**: 基于现有 React 代码增量改造，覆盖旧版 Vanilla JS 全部功能，后端 API 不动

---

## Part A: System Design

### 1. Implementation Approach

#### 1.1 核心策略：增量增强现有 React 代码

当前 React 代码已具备良好基础（路由、状态管理、API 层、指标计算、基础 K 线图），采用 **增量增强** 而非重写：

| 方面 | 策略 |
|------|------|
| **已有且正确** | 保留不变（types、services、stores、indicators、基础布局） |
| **已有但需增强** | 在现有组件基础上添加缺失功能 |
| **完全缺失** | 新增组件文件 |
| **临时占位** | 填充实际逻辑（KLineToolbar 按钮无实际功能等） |

#### 1.2 核心技术挑战

| 挑战 | 难度 | 设计方案 |
|------|------|----------|
| **多 Chart 实例十字光标同步** | 高 | ChartSyncContext + subscribeCrosshairMove + setCrosshairPosition 双向绑定 |
| **动态副图增删** | 中 | 基于 activeIndependent 响应式创建/销毁 SubChart 面板 |
| **Heikin-Ashi K 线** | 低 | 前端纯计算转换 (open+close 合成)，无需后端支持 |
| **股票价格叠加对比** | 中 | 多 LineSeries + 独立 priceScale，模式切换重新计算数据 |
| **WebSocket 进度事件** | 中 | useWebSocket + progress 事件 → 对应 store 更新 → ProgressBar 组件 |
| **搜索框键盘导航** | 低 | onKeyDown handler + selectedIndex state + ↑↓Enter 操作 |

#### 1.3 框架选型

| 类别 | 技术 | 理由 |
|------|------|------|
| 构建 | Vite 5 | 已在用，fast HMR |
| UI 框架 | React 18 + TypeScript 5.5 | 已在用 |
| 组件库 | MUI 5 | 已在用，深色主题完整 |
| CSS | Tailwind CSS | 已在用 index.css，辅助布局 |
| 图表 | lightweight-charts v5 | 已在用，K 线 + 副图均基于此 |
| 状态管理 | Zustand v5 | 已在用，简单高效 |
| 数据请求 | @tanstack/react-query + axios | 已在用 |
| 日期 | date-fns | 已在用 |
| 工具 | lodash-es | 已在用（debounce 等） |
| 路由 | react-router-dom v6 | 已在用（但实际通过 state 切换面板） |
| **无需新增额外库** | — | 现有依赖已完全覆盖需求 |

---

### 2. File List

以下列出所有需要 **新增**、**修改** 的文件（基于 `I:/Project/lianghua/web/frontend/src/`）：

#### 2.1 新增文件

```
src/
├── features/kline/
│   ├── components/
│   │   ├── OHLCVBar.tsx                    # OHLCV 数据条（开高低收涨跌幅量）
│   │   ├── CrosshairTooltip.tsx            # 十字光标悬浮数值 tooltip
│   │   ├── ChartTypeSelector.tsx           # K线/分时/Heikin-Ashi 类型切换
│   │   ├── OverlayStockChips.tsx           # 叠加股票 chips 管理
│   │   └── TradeMarkers.tsx                # 交易标记渲染逻辑封装
│   ├── hooks/
│   │   ├── useHeikinAshi.ts                # Heikin-Ashi 数据转换 hook
│   │   └── useOverlayCompare.ts            # 股票叠加对比数据 hook
├── features/indicators/
│   └── components/
│       └── IndicatorParamEditor.tsx        # 指标参数配置 UI（每个指标可调参数）
├── features/stockList/
│   └── components/
│       └── DeleteStockDialog.tsx           # 删除股票确认弹窗（含数据统计）
├── components/common/
│   └── WebSocketProgress.tsx               # WebSocket 进度条组件（通用）
```

#### 2.2 修改文件

```
src/
├── App.tsx                                 # 添加 ChartSyncProvider 包裹
├── main.tsx                                # 无需改动（已正确配置）
├── index.css                               # 无需改动
├── config/constants.ts                     # 添加图表类型枚举、工具函数
├── features/kline/
│   ├── KLineView.tsx                       # ⭐ 重构：集成 OHLCVBar、ChartTypeSelector、CrosshairTooltip、TradeMarkers、OverlayStockChips
│   ├── KLineChart.tsx                      # ⭐ 重构：支持 chartType 切换、叠加股票、十字光标事件 emit、CanvasSync 集成
│   ├── KLineToolbar.tsx                    # ⭐ 重构：工具栏按钮绑定实际功能（全屏/缩放复位/叠加股票）
│   ├── PeriodSelector.tsx                  # 增强：周期切换时保持其他状态
│   ├── SubChart.tsx                        # ⭐ 重构：动态面板管理 + CanvasSync 集成
│   ├── types/chart.ts                      # 增强：添加 ChartType、OverlayCompareData 类型
│   └── hooks/useIndicatorCalculator.ts     # 增强：适配动态参数传递
├── features/indicators/
│   ├── IndicatorConfig.tsx                 # ⭐ 重构：集成 IndicatorParamEditor，支持动态增删指标
│   ├── IndicatorList.tsx                   # 增强：点击指标即切换、展开参数配置
│   └── useIndicatorCalculation.ts          # 增强：支持 overlay 参数传递
├── features/stockList/
│   ├── StockSearch.tsx                     # ⭐ 重构：键盘导航 ↑↓Enter Escape、搜索结果序号缓存
│   ├── StockList.tsx                       # 增强：集成 DeleteStockDialog
│   └── StockCard.tsx                       # 增强：添加删除按钮
├── components/layout/
│   ├── AppLayout.tsx                       # 增强：包裹 ChartSyncProvider
│   ├── Header.tsx                          # 增强：添加 WebSocket 状态指示灯 + 一键操作按钮
│   ├── LeftPanel.tsx                       # 增强：底部添加一键操作区（获取数据/回测/分析）
│   └── StatusBar.tsx                       # 增强：显示 WebSocket 连接状态
├── contexts/ChartSyncContext.tsx           # 增强：添加 registerChart/unregisterChart API
├── hooks/useChartSync.ts                   # 增强：添加 chart 注册表管理
├── hooks/useWebSocket.ts                   # 增强：添加 progress/alert/backtest_result 事件分发
├── stores/useAppStore.ts                   # 增强：添加 wsStatus、progressMessage、progressPercent 状态
├── stores/useStockStore.ts                 # 增强：添加 overlayStocks 管理
├── stores/useIndicatorStore.ts             # 增强：存储 params 格式改为 Record<string, Record<string, number>>
├── types/common.ts                         # 增强：添加 ChartType、WsProgressData 类型
├── types/kline.ts                          # 增强：添加 HeikinAshiDataPoint、ChartTypeVariant
└── services/wsService.ts                   # 增强：WS URL 修正为 /ws（非 /api/ws）
```

#### 2.3 不修改文件（保留原样）

```
src/types/ (backtest, alert, factor, finance, risk, stats, trade)  # 类型定义已完整
src/services/ (除 wsService 外全部)                                 # API 服务层已完整
src/features/backtest/ 全部                                         # 回测模块已实现
src/features/alert/ 全部                                            # 预警模块已实现
src/features/stats/ 全部                                            # 统计模块已实现
src/features/dashboard/ 全部                                        # 仪表盘已实现
src/features/factor/ 全部                                           # 因子模块已实现
src/features/risk/ 全部                                             # 风险模块已实现
src/features/finance/ 全部                                          # 财务模块已实现
src/features/trades/ 全部                                           # 交易模块已实现
src/theme/ 全部                                                     # 主题配置不变
src/hooks/useApi.ts, useDebounce.ts, useLocalStorage.ts            # 通用 hooks 不变
src/components/common/ (除新增外全部)                               # 通用组件不变
```

---

### 3. Data Structures and Interfaces

```mermaid
classDiagram
    direction TB

    %% ── Common / Shared Types ──
    class KLineDataPoint {
        +string time
        +number open
        +number high
        +number low
        +number close
        +number volume
        +number turnover?
    }

    class HeikinAshiDataPoint {
        +string time
        +number open
        +number high
        +number low
        +number close
        +number volume
    }

    class ChartTypeVariant {
        <<enumeration>>
        candlestick
        line
        heikin_ashi
    }

    class StockInfo {
        +string code
        +string name
        +MarketType market
    }

    class OHLCVSnapshot {
        +number open
        +number high
        +number low
        +number close
        +number prevClose?
        +number change
        +number changePercent
        +number volume
    }

    class CrosshairDataPoint {
        +Time time
        +number open
        +number high
        +number low
        +number close
        +number volume
    }

    class TradeMarker {
        +Time time
        +string position
        +string color
        +string shape
        +string text
    }

    class OverlayStockState {
        +string code
        +string name
        +string color
        +OverlayMode mode
        +boolean visible
        +KLineDataPoint[] data
    }

    class WsProgressEvent {
        +string task_id
        +number progress
        +string status
        +string detail?
        +number current?
        +number total?
    }

    %% ── Store Classes ──
    class AppStore {
        +string currentPage
        +boolean isLoading
        +WsStatus wsStatus
        +WsProgressEvent? progress
        +Toast[] toasts
        +setCurrentPage(page)
        +setWsStatus(status)
        +setProgress(progress)
        +addToast(msg, type)
    }

    class StockStore {
        +string currentStock
        +KLinePeriod currentPeriod
        +ChartTypeVariant chartType
        +StockInfo[] watchlist
        +OverlayStockState[] overlayStocks
        +setChartType(type)
        +addOverlayStock(stock)
        +removeOverlayStock(code)
        +updateOverlayMode(code, mode)
    }

    class IndicatorStore {
        +string[] activeOverlay
        +string[] activeIndependent
        +Record~string, Record~string, number~~ params
        +toggleIndicator(id, type)
        +updateParam(indicatorId, paramName, value)
    }

    %% ── Service Classes ──
    class KLineService {
        +getStocks() StockInfo[]
        +getKLine(code, params) KLineDataPoint[]
        +getKLineWithMA(code, params) KLineWithMAData[]
        +searchStocks(query) StockInfo[]
    }

    class WsService {
        -WebSocket socket
        -WsStatus status
        +connect()
        +disconnect()
        +send(data)
        +onMessage(handler)
        +onStatusChange(handler)
    }

    class TradeService {
        +getTrades(code, params) TradeRecord[]
    }

    %% ── Chart Components ──
    class KLineChart {
        -IChartApi chart
        -ISeriesApi candleSeries
        -ISeriesApi volumeSeries
        -Map overlaySeriesMap
        -Map overlayStockSeriesMap
        +setChartType(type)
        +addOverlayStock(data, color)
        +removeOverlayStock(code)
        +setMarkers(markers)
        +subscribeCrosshair(callback)
    }

    class SubChart {
        -Map~string, IChartApi~ subCharts
        +addPanel(indicatorId, result)
        +removePanel(indicatorId)
        +syncCrosshair(time)
    }

    class OHLCVBar {
        +OHLCVSnapshot snapshot
    }

    class CrosshairTooltip {
        +CrosshairDataPoint data
        +boolean visible
    }

    class IndicatorParamEditor {
        +IndicatorDefinition definition
        +Record params
        +onChange(params)
    }

    class StockSearch {
        +string query
        +StockInfo[] results
        +number selectedIndex
        +onSelect(stock)
    }

    class DeleteStockDialog {
        +string code
        +string name
        +DataStats stats
        +boolean open
    }

    %% ── Relationships ──
    AppStore --> WsProgressEvent : tracks
    StockStore --> OverlayStockState : manages
    StockStore --> StockInfo : references
    IndicatorStore --> IndicatorDefinition : references
    KLineChart --> KLineDataPoint : renders
    KLineChart --> TradeMarker : displays
    KLineChart --> ChartTypeVariant : uses
    KLineChart --> HeikinAshiDataPoint : converts to
    SubChart --> KLineDataPoint : input
    OHLCVBar --> OHLCVSnapshot : displays
    CrosshairTooltip --> CrosshairDataPoint : displays
    KLineService --> KLineDataPoint : returns
    WsService --> WsProgressEvent : emits
    StockSearch --> StockInfo : displays
    DeleteStockDialog --> StockInfo : references
```

---

### 4. Program Call Flow

#### 4.1 选择股票 → 加载 K 线 → 应用指标 → 副图联动

```mermaid
sequenceDiagram
    actor User
    participant StockSearch as StockSearch
    participant StockStore as useStockStore
    participant KLineView as KLineView
    participant ReactQuery as React Query
    participant KLineAPI as klineService
    participant KLineChart as KLineChart
    participant IndicatorHook as useIndicatorCalculation
    participant IndicatorReg as indicatorRegistry
    participant SubChart as SubChart
    participant CanvasSync as ChartSyncContext
    participant TradeAPI as tradeService
    participant OHLCV as OHLCVBar

    User->>StockSearch: 输入代码或选择搜索结果
    StockSearch->>StockStore: setCurrentStock(code)
    StockStore->>KLineView: currentStock changed → re-render

    KLineView->>ReactQuery: useQuery(['kline', code, period])
    ReactQuery->>KLineAPI: GET /api/kline/{code}?type=day
    KLineAPI-->>ReactQuery: KLineDataPoint[]
    ReactQuery-->>KLineView: klineData

    par 并行加载
        KLineView->>TradeAPI: GET /api/trades?code={code}
        TradeAPI-->>KLineView: TradeRecord[]
    end

    KLineView->>IndicatorHook: useIndicatorCalculation(klineData)
    IndicatorHook->>IndicatorReg: calculate(MA, data, params)
    IndicatorReg-->>IndicatorHook: overlay lines
    IndicatorHook->>IndicatorReg: calculate(MACD, data, params)
    IndicatorReg-->>IndicatorHook: independent result
    IndicatorHook-->>KLineView: { overlayLines, independentResults }

    KLineView->>KLineChart: data + overlayLines + chartType + markers
    KLineChart->>KLineChart: 根据 chartType 转换数据
    KLineChart->>KLineChart: 设置蜡烛/分时/HeikinAshi series
    KLineChart->>KLineChart: 设置成交量 series
    KLineChart->>KLineChart: 添加叠加指标线 series
    KLineChart->>KLineChart: 添加叠加股票线 series
    KLineChart->>KLineChart: 设置交易 markers
    KLineChart->>CanvasSync: registerChart('main', chart)

    KLineView->>SubChart: independentResults
    loop 每个活跃独立指标
        SubChart->>SubChart: 创建 IndicatorSubPanel
        SubChart->>SubChart: 渲染 LineSeries / HistogramSeries
        SubChart->>CanvasSync: registerChart(indicatorId, subChart)
    end

    KLineView->>OHLCV: 最后一条 K 线数据

    User->>KLineChart: 移动十字光标
    KLineChart->>CanvasSync: setCrosshairTime(time)
    CanvasSync->>SubChart: broadcast crosshairTime
    SubChart->>SubChart: 所有副图同步十字光标位置
    KLineChart->>KLineView: crosshair data point
    KLineView->>KLineView: 更新 CrosshairTooltip (OHLCV 数值)
```

#### 4.2 叠加股票对比流程

```mermaid
sequenceDiagram
    actor User
    participant Toolbar as KLineToolbar
    participant Dialog as OverlayStockDialog
    participant StockStore as useStockStore
    participant KLineView as KLineView
    participant API as klineService
    participant Chart as KLineChart
    participant Chips as OverlayStockChips

    User->>Toolbar: 点击"叠加股票"
    Toolbar->>Dialog: 打开叠加股票搜索对话框
    User->>Dialog: 搜索 + 选择股票
    Dialog-->>User: 确认
    Dialog->>StockStore: addOverlayStock(code, name)

    StockStore->>KLineView: overlayStocks changed
    KLineView->>API: GET /api/kline/{overlayCode}?type={period}
    API-->>KLineView: overlay KLineDataPoint[]

    KLineView->>Chart: addOverlayStock(data, color, mode)
    Chart->>Chart: 创建 LineSeries + 独立 priceScale
    alt mode === 'normalized'
        Chart->>Chart: 归一化为 0-100
    else mode === 'percent'
        Chart->>Chart: 涨跌幅百分比
    else mode === 'absolute'
        Chart->>Chart: 绝对价格
    end
    Chart->>Chart: setData(overlayLineData)

    KLineView->>Chips: 渲染叠加股票 chips
    User->>Chips: 切换叠加模式 (absolute/normalized/percent)
    Chips->>StockStore: updateOverlayMode(code, mode)
    StockStore->>Chart: re-calc overlay data
    User->>Chips: 移除叠加股票
    Chips->>StockStore: removeOverlayStock(code)
    StockStore->>Chart: removeOverlayStock(code)
    Chart->>Chart: chart.removeSeries(series)
```

#### 4.3 WebSocket 进度事件处理流程

```mermaid
sequenceDiagram
    participant Backend as Flask WebSocket
    participant WsService as wsService (singleton)
    participant WsHook as useWebSocket
    participant AppStore as useAppStore
    participant ProgressBar as WebSocketProgress
    participant Toast as Toast

    Backend->>WsService: {"type":"progress","task_id":"backtest","progress":45,"detail":"回测中 SH.600519...","status":"running"}
    WsService->>WsHook: onMessage → 按 type 分发

    alt task_id === 'backtest' or 'backtest_all'
        WsHook->>AppStore: setProgress({progress:45, detail:"...", status:"running"})
        AppStore->>ProgressBar: progress state → 渲染进度条
        alt status === 'done'
            AppStore->>Toast: addToast("回测完成", "success")
            AppStore->>ProgressBar: 2秒后自动隐藏
        else status === 'error'
            AppStore->>Toast: addToast("回测错误: ...", "error")
        end
    else task_id === 'data_fetch'
        WsHook->>AppStore: setProgress({progress, current, total, status})
        AppStore->>ProgressBar: 渲染获取数据进度
    else type === 'alert'
        WsHook->>AppStore: addToast("预警触发: ...", "warning")
        WsHook->>AlertPanel: 更新预警历史列表
    else type === 'backtest_result'
        WsHook->>BacktestPanel: 更新回测结果
    end
```

---

### 5. Anything UNCLEAR

| # | 问题 | 当前假设 |
|---|------|----------|
| 1 | **分时图数据源**：旧版 Vanilla JS 无分时图，任务提了需要。后端 `/api/kline` 是否支持 `type=line` 或分时数据端点？ | 假设分时图使用 `type=1m` 当天数据用 LineSeries 渲染 |
| 2 | **Heikin-Ashi** 是否纯前端计算即可？ | 是，公式: HA_Close = (O+H+L+C)/4, HA_Open = (prev_HA_Open + prev_HA_Close)/2, HA_High = max(H, HA_Open, HA_Close), HA_Low = min(L, HA_Open, HA_Close) |
| 3 | **Detail Tabs (新闻/公告/资金流/笔记)**：旧版 index.html 是否有对应 HTML？从 Vanilla JS 代码中未找到这些 tab 的实现 | 假设作为底部可折叠面板实现，资金流使用 `/api/capital_flow/{code}` 端点 |
| 4 | **预警条件支持多条件 AND/OR 组合**：旧版仅支持单条件，PRD 提到 ConditionBuilder | 先实现单条件，预留多条件接口 |
| 5 | **WS URL**：当前 `wsService.ts` 使用 `/api/ws`，但 Flask 端点是 `/ws` | **需要修正为 `/ws`** |
| 6 | **股票删除 API**：旧版调用 `/api/stocks/{code}` (DELETE) 和 `/api/data_stats/{code}` (GET) | 假设这两个端点都可用 |

---

## Part B: Task Decomposition

### 6. Required Packages

当前 `package.json` 依赖已全面覆盖，**无需新增 npm 包**：

```
- react@^18.3.1              # UI 框架
- react-dom@^18.3.1           # DOM 渲染
- react-router-dom@^6.28.0    # 路由
- @mui/material@^5.16.7       # MUI 组件库
- @mui/icons-material@^5.16.7 # MUI 图标
- @emotion/react@^11.13.0     # MUI 依赖
- @emotion/styled@^11.13.0    # MUI 依赖
- lightweight-charts@^5.0.0   # K 线图表（核心）
- chart.js@^4.4.6             # 统计图表
- react-chartjs-2@^5.2.0      # Chart.js React 封装
- @tanstack/react-query@^5.59.0  # 数据请求管理
- axios@^1.7.7                # HTTP 客户端
- zustand@^5.0.14             # 状态管理
- date-fns@^3.6.0             # 日期处理
- lodash-es@^4.18.1           # 工具函数
```

---

### 7. Task List (ordered by dependency)

#### T01: 项目基础设施修正 + 核心类型 & Store 增强

| 字段 | 内容 |
|------|------|
| **Task ID** | T01 |
| **Task Name** | 基础设施修正 + 核心类型扩展 + 全局状态增强 |
| **Priority** | P0 |
| **Dependencies** | 无 |
| **Blocked By** | — |

**涉及文件**（修改 11 个，新增 0 个）：

| 文件 | 操作 | 具体内容 |
|------|------|----------|
| `src/services/wsService.ts` | 修改 | **WS URL 修正**：`/api/ws` → `/ws`；增加更完整的消息类型（progress/anomaly/backtest_result/alert/pong） |
| `src/hooks/useWebSocket.ts` | 修改 | 增加 `subscribeByTaskId(taskId, handler)` 方法，用于监听 progress 事件；增加 `lastMessage` 状态暴露 |
| `src/stores/useAppStore.ts` | 修改 | 新增字段：`wsStatus: WsStatus`、`progressMessage: string`、`progressPercent: number`、`progressVisible: boolean`；新增 actions：`setWsStatus`、`setProgress`、`hideProgress` |
| `src/stores/useStockStore.ts` | 修改 | 新增字段：`chartType: ChartTypeVariant`（默认 `'candlestick'`）、`overlayStocks: OverlayStockState[]`；新增 actions：`setChartType`、`addOverlayStock`、`removeOverlayStock`、`updateOverlayMode`、`clearOverlayStocks` |
| `src/stores/useIndicatorStore.ts` | 修改 | params 类型改为 `Record<string, Record<string, number>>`（从 `Record<string, number[]>`）；新增 `updateParam(indicatorId, paramName, value)` 单个参数更新方法 |
| `src/types/common.ts` | 修改 | 新增类型：`ChartTypeVariant = 'candlestick' \| 'line' \| 'heikin_ashi'`；`WsProgressEvent` 接口；`OverlayMode = 'absolute' \| 'normalized' \| 'percent'` |
| `src/types/kline.ts` | 修改 | 新增：`HeikinAshiDataPoint` 接口；`OHLCVSnapshot` 接口；`CrosshairDataPoint` 接口；`TradeMarker` 接口；`OverlayStockState` 接口 |
| `src/config/constants.ts` | 修改 | 新增：`CHART_TYPE_LABELS` 映射、`OVERLAY_COLOR_PALETTE` 颜色数组、`OVERLAY_MODES` 选项配置 |
| `src/features/kline/types/chart.ts` | 修改 | 新增：`ChartPanelRef` 接口（含 `setCrosshairTime`、`getChart` 方法） |
| `src/contexts/ChartSyncContext.tsx` | 修改 | 新增：`registerChart(id, chartApi)`、`unregisterChart(id)` → 所有已注册 chart 同步十字光标 |
| `src/hooks/useChartSync.ts` | 修改 | 新增：`chartRegistry: Map<string, IChartApi>`；`registerChart`/`unregisterChart`/`broadcastCrosshair` 方法 |

---

#### T02: K 线图核心系统重构（图表类型 + OHLCV + 十字光标 + 交易标记）

| 字段 | 内容 |
|------|------|
| **Task ID** | T02 |
| **Task Name** | K 线图核心系统：多图表类型、OHLCVBar、CrosshairTooltip、TradeMarkers、CanvasSync |
| **Priority** | P0 |
| **Dependencies** | T01 |

**涉及文件**（新增 5 个，修改 2 个）：

| 文件 | 操作 | 具体内容 |
|------|------|----------|
| `src/features/kline/KLineChart.tsx` | **重构** | 1. 新增 `chartType` prop，根据 `ChartTypeVariant` 切换 CandlestickSeries / LineSeries / HeikinAshi 计算+渲染；2. 新增 `overlayStocks` prop，管理叠加股票 LineSeries（独立 priceScale）；3. 新增 `markers` prop，调用 `candleSeries.setMarkers()`；4. `subscribeCrosshairMove` 回调中向 CanvasSync 广播 `setCrosshairTime`，同时向父组件回调 `onCrosshairMove(dataPoint)`；5. ResizeObserver 中同时更新 chart 宽高；6. 接收 `onChartReady(chartApi)` 回调用于注册到 CanvasSync |
| `src/features/kline/KLineView.tsx` | **重构** | 1. 集成 OhlcvBar → 显示最后一条 K 线数据；2. 集成 ChartTypeSelector → 切换 K 线/分时/Heikin-Ashi；3. 集成 CrosshairTooltip → 十字光标移动时显示 OHLCV 数值；4. 集成 OverlayStockChips → 叠加股票管理；5. 集成 TradeMarkers 数据加载；6. 数据加载完成后自动加载交易记录 → 传入 markers；7. 使用 `useWebSocket` 监听 progress 事件显示进度条；8. KLineChart `onChartReady` 回调注册到 CanvasSync |
| `src/features/kline/components/OHLCVBar.tsx` | **新增** | 展示当前选中 bar 的开/高/低/收/涨跌/涨跌幅/成交量，使用 MUI Box + Typography，颜色根据涨跌区分（涨红跌绿），支持从 `KLineDataPoint[]` 提取最后一条或从 `CrosshairDataPoint` 获取 |
| `src/features/kline/components/CrosshairTooltip.tsx` | **新增** | 绝对定位浮层，显示 `open/high/low/close/volume` 数值，跟随十字光标位置，通过 `CrosshairDataPoint` prop 驱动 |
| `src/features/kline/components/ChartTypeSelector.tsx` | **新增** | 三个图标按钮组（K线/折线/HeikinAshi），使用 MUI ToggleButtonGroup，切换时调用 `setChartType` |
| `src/features/kline/components/TradeMarkers.tsx` | **新增** | 封装交易标记逻辑：从 `TradeRecord[]` 转换为 LC `SeriesMarker[]` 格式（买=belowBar 绿色箭头，卖=aboveBar 红色箭头），暴露 `formatMarkers(trades)` 工具函数 |
| `src/features/kline/hooks/useHeikinAshi.ts` | **新增** | 纯计算 hook：输入 `KLineDataPoint[]`，输出 `HeikinAshiDataPoint[]`。公式：HA_Close = (O+H+L+C)/4, HA_Open = (prev_HA_Open + prev_HA_Close)/2, HA_High = max(H, HA_Open, HA_Close), HA_Low = min(L, HA_Open, HA_Close) |

---

#### T03: 指标系统增强 + 股票叠加对比 + 动态副图管理

| 字段 | 内容 |
|------|------|
| **Task ID** | T03 |
| **Task Name** | 指标参数配置 UI + 动态副图增删 + 股票叠加对比 |
| **Priority** | P1 |
| **Dependencies** | T02 |

**涉及文件**（新增 2 个，修改 4 个）：

| 文件 | 操作 | 具体内容 |
|------|------|----------|
| `src/features/indicators/IndicatorConfig.tsx` | **重构** | 1. 列表项点击 = 切换指标开关（toggle active）；2. 每个指标项展开显示 `IndicatorParamEditor`；3. 参数修改实时触发重算；4. 独立指标激活时自动创建 SubChart panel，取消时移除 |
| `src/features/indicators/components/IndicatorParamEditor.tsx` | **新增** | MUI 表单组件：根据 `IndicatorDefinition.params` 动态渲染输入控件（数字输入/滑块），修改后调用 `updateParam` action，支持 reset to default |
| `src/features/kline/SubChart.tsx` | **重构** | 1. 改为接收 `independentResults[]` + CanvasSync context；2. 每个 active 指标创建独立 `IChartApi` 实例；3. 指标取消激活时销毁对应 chart 实例；4. 所有 subChart 在创建时 `registerChart(CanvasSync)`，销毁时 `unregisterChart`；5. 监听 `crosshairTime` 同步十字光标；6. 面板高度支持拖拽调整 |
| `src/features/kline/components/OverlayStockChips.tsx` | **新增** | 显示已叠加股票列表的 chips（带颜色标识），每个 chip 有移除按钮。叠加模式切换下拉（absolute/normalized/percent）。添加按钮触发搜索弹窗 |
| `src/features/kline/hooks/useOverlayCompare.ts` | **新增** | 管理叠加股票数据加载：输入 `overlayStocks[]` + `currentPeriod`，通过 `useQueries` 并行加载各叠加股票的 K 线数据，根据 `overlayMode` 转换数据格式 |
| `src/features/indicators/useIndicatorCalculation.ts` | 修改 | params 适配新格式 `Record<string, Record<string, number>>`；overlay 指标支持动态参数传递；返回结果增加 param 信息 |

---

#### T04: 股票搜索增强 + 删除确认对话框 + WebSocket 进度条

| 字段 | 内容 |
|------|------|
| **Task ID** | T04 |
| **Task Name** | 股票搜索键盘导航 + 删除股票弹窗 + 全局进度条 + Header 增强 |
| **Priority** | P1 |
| **Dependencies** | T01（可与 T02/T03 并行） |

**涉及文件**（新增 2 个，修改 5 个）：

| 文件 | 操作 | 具体内容 |
|------|------|----------|
| `src/features/stockList/StockSearch.tsx` | **重构** | 1. 新增 `selectedIndex` state（默认 -1）；2. `onKeyDown` 处理 ↑↓（移动 selectedIndex 并 scrollIntoView）、Enter（选中后触发 onSelect）、Escape（关闭下拉）；3. 搜索结果项增加 `isActive` (index === selectedIndex) 视觉高亮；4. 支持搜索 loading 状态展示 |
| `src/features/stockList/components/DeleteStockDialog.tsx` | **新增** | MUI Dialog 组件：显示股票名称/代码、数据统计（K线数/回测数/交易记录数，通过 `/api/data_stats/{code}` 获取）、确认/取消按钮、删除中 loading 状态。确认后调用 `DELETE /api/stocks/{code}` |
| `src/features/stockList/StockCard.tsx` | 修改 | 新增删除按钮（✕），点击触发 DeleteStockDialog |
| `src/components/common/WebSocketProgress.tsx` | **新增** | 通用浮动进度条组件：从 `useAppStore` 读取 `progressPercent`、`progressMessage`、`progressVisible`；底部固定定位；支持不同 task_id 显示不同图标和颜色；自动隐藏逻辑（done/error 后 2 秒） |
| `src/components/layout/Header.tsx` | 修改 | 添加 WebSocket 状态指示灯（绿色圆点=已连接、红色=断开）；点击可重连；WS 状态从 `useAppStore.wsStatus` 读取 |
| `src/components/layout/StatusBar.tsx` | 修改 | 底部状态栏：显示 WS 连接状态文字、活跃的 progress 信息、当前股票代码 |
| `src/components/layout/LeftPanel.tsx` | 修改 | 在左侧面板底部添加一键操作按钮区：「一键获取数据」(调用 POST /api/fetch_all)、「一键回测」(调用 POST /api/backtest_all)、「统计分析」(切换到 stats 面板) |

---

#### T05: 集成联调 + 布局优化 + Detail Tabs + 全屏/缩放复位

| 字段 | 内容 |
|------|------|
| **Task ID** | T05 |
| **Task Name** | 全应用集成联调：ChartSyncProvider 包裹、工具栏功能接线、Detail Tabs、最终调试 |
| **Priority** | P2 |
| **Dependencies** | T02, T03, T04 |

**涉及文件**（新增 0 个，修改 5 个）：

| 文件 | 操作 | 具体内容 |
|------|------|----------|
| `src/App.tsx` | 修改 | 用 `ChartSyncProvider` 包裹 `AppLayout` |
| `src/features/kline/KLineToolbar.tsx` | **重构** | 工具栏按钮接线：全屏按钮 → `containerRef.requestFullscreen()`；缩放复位 → `chart.timeScale().fitContent()`；叠加股票 → 打开叠加搜索弹窗 |
| `src/components/layout/CenterPanel.tsx` | 修改 | 在 K线图底部添加 Detail Tabs 面板（新闻/公告/资金流/笔记），使用 MUI Tabs + TabPanel。资金流 Tab 调用 `/api/capital_flow/{code}` 渲染；新闻/公告/笔记 Tab 先展示占位内容 |
| `src/features/kline/KLineView.tsx` | 修改 | 全屏/缩放复位功能接线（接收来自 toolbar 的回调，或通过 ref 暴露 chart API） |
| `src/App.tsx` | 修改 | 在应用顶层初始化 WebSocket（通过 useEffect 调用 wsService.connect()），监听全局 ws 事件 |

---

### 8. Shared Knowledge

跨文件约定，工程师实现时必须遵守：

```markdown
## API 调用规范
- 所有 HTTP 请求通过 axios apiClient（`src/services/apiClient.ts`），自动 unwrap response.data
- API 端点前缀统一为 `/api/`，无需绝对路径
- 错误处理：apiClient 拦截器已统一处理，service 层无需重复 try/catch

## WebSocket
- WebSocket URL: `ws://host/ws` 或 `wss://host/ws`（**不是 /api/ws**）
- 消息格式: `{ type: string, ... }`
- 支持消息类型: ping/pong, progress, alert, anomaly, backtest_result
- 心跳: 每 30 秒发送 `{"type":"ping"}`
- 重连: 指数退避，最大 30 秒间隔，最多 10 次

## K 线数据格式
- 时间字段: `time` (string, ISO 8601 或 YYYY-MM-DD)
- OHLCV: open, high, low, close, volume (均为 number)
- 涨跌判断: close >= open → 阳线 (红色 #f85149), close < open → 阴线 (绿色 #3fb950)
- 成交量颜色: 与 K 线颜色一致

## 颜色约定
- 涨/阳线: `COLORS.colorUp` (#f85149)
- 跌/阴线: `COLORS.colorDown` (#3fb950)
- 叠加股票颜色序列: ['#f97316', '#8b5cf6', '#06b6d4', '#ec4899', '#14b8a6']
- 图表背景: `COLORS.bgSecondary` (#161b22)
- 网格线: `rgba(59, 130, 246, 0.1)`

## 状态管理规范
- Zustand store 通过 devtools middleware 包裹（已有）
- 持久化 store（useStockStore）通过 persist middleware
- 组件内状态优先使用 React useState/useReducer
- 跨组件共享状态使用 Zustand

## 组件设计规范
- 每个 feature 模块：components/ + hooks/ 分离
- 图表组件通过 ref + imperative handle 暴露方法
- MUI sx prop 用于样式，避免独立 CSS 文件
- 使用 COLORS 常量，不硬编码颜色值

## 时间格式
- API 请求/响应: ISO 8601 (YYYY-MM-DD)
- 图表 time 字段: YYYY-MM-DD 或 Unix timestamp（1m/5m 等分时）
- 前端显示: date-fns format 函数

## 指标系统
- indicatorRegistry 是全局单例，在模块加载时自动 init
- 指标计算纯前端执行（不依赖后端）
- 参数默认值定义在 DEFAULT_INDICATOR_PARAMS (types/indicator.ts)
```

---

### 9. Task Dependency Graph

```mermaid
graph TD
    T01[T01: 基础设施修正 + 类型扩展 + Store 增强] --> T02[T02: K线图核心系统重构]
    T01 --> T04[T04: 股票搜索增强 + 删除弹窗 + WS进度条]
    T02 --> T03[T03: 指标系统增强 + 股票叠加 + 动态副图]
    T02 --> T05[T05: 集成联调 + 布局优化 + Detail Tabs]
    T03 --> T05
    T04 --> T05
```

**说明**：
- T01 是所有任务的基石（类型+Store+WS 修正），必须先完成
- T02 和 T04 可并行开发（K 线图系统 vs 搜索/进度条 互不依赖）
- T03 依赖 T02（需要在新的 KLineChart API 基础上开发指标叠加功能）
- T05 是最终集成任务，依赖所有前置任务

---

## 附录：与旧版 Vanilla JS 功能覆盖对照表

| 旧版功能 | 文件 | React 实现 | 覆盖任务 |
|----------|------|-----------|----------|
| 全局状态管理 | app.js | useAppStore + useStockStore | T01 |
| 页面路由切换 | app.js (NavigationManager) | useAppStore.currentPage | T01 |
| 股票搜索(↑↓Enter) | app.js (StockSelector) | StockSearch.tsx | T04 |
| WebSocket 连接 | app.js (WebSocketManager) | useWebSocket + wsService | T01 |
| 一键操作(数据获取) | app.js (OneClickOps) | LeftPanel 底部按钮 | T04 |
| K 线图 | kline.js | KLineChart.tsx | T02 |
| 周期切换 | kline.js | PeriodSelector.tsx | T02 |
| 叠加指标(MA/EMA/BOLL/SAR/VWAP) | kline.js | KLineChart + overlayLines | T03 |
| 副图指标(MACD/RSI/KDJ等) | kline.js | SubChart.tsx | T03 |
| OHLCVBar | — | OHLCVBar.tsx (新增) | T02 |
| 图表类型切换(K线/分时/HA) | — | ChartTypeSelector.tsx (新增) | T02 |
| 股票价格叠加对比 | kline.js (addOverlayStock) | OverlayStockChips + useOverlayCompare | T03 |
| 交易标记 markers | kline.js (loadTradeMarkers) | TradeMarkers.tsx | T02 |
| 画布同步 CanvasSync | canvas_sync.js | ChartSyncContext + useChartSync | T02 |
| 十字光标 tooltip | — | CrosshairTooltip.tsx (新增) | T02 |
| 全屏/缩放复位 | kline.js | KLineToolbar.tsx | T05 |
| 指标注册表 | indicator_registry.js | indicatorRegistry.ts (已完成) | — |
| 指标参数 UI | app.js (updateIndicatorParams) | IndicatorParamEditor.tsx | T03 |
| 回测面板 | backtest.js | features/backtest/ (已完成) | — |
| 预警面板 | alert.js | features/alert/ (已完成) | — |
| 统计面板 | stats.js | features/stats/ (已完成) | — |
| 仪表盘 | dashboard.js | features/dashboard/ (已完成) | — |
| 因子面板 | factor.js | features/factor/ (已完成) | — |
| 风险面板 | risk.js | features/risk/ (已完成) | — |
| 财务面板 | finance.js | features/finance/ (已完成) | — |
| 交易记录 | trades.js | features/trades/ (已完成) | — |
| Detail Tabs (新闻/公告/资金流/笔记) | — | CenterPanel 底部 Tabs | T05 |
| 删除股票确认 | app.js (StockManager) | DeleteStockDialog.tsx | T04 |
| WS 进度条 | app.js (handleProgress) | WebSocketProgress.tsx | T04 |
