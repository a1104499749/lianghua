# P2 阶段架构设计：KLineView 深度重构（10 项）

> 版本: v1.0
> 日期: 2025-07-16
> 作者: Bob (Architect)
> 状态: 待评审
> 依赖: P0/P1 全部完成

---

## 一、实现方案 + 框架选型

### 1.1 总体架构策略：Adapter 模式驱动 + 注册表模式

P2 的核心架构变更是将 KLineChart 从 **if-else 分支驱动** 改为 **Adapter 模式驱动**：

```
当前（分支模式）:
  KLineChart.tsx → if chartType==='line' → LineSeries
                    else if chartType==='heikin_ashi' → useHeikinAshi → CandlestickSeries
                    else → CandlestickSeries

P2（Adapter 模式）:
  KLineChart.tsx → ChartTypeRegistry.get(chartType) → ChartTypeAdapter
                   ├── CandlestickAdapter   (现有 candle 逻辑)
                   ├── LineAdapter           (现有 line 逻辑)
                   ├── HeikinAshiAdapter     (重构 useHeikinAshi)
                   ├── HollowCandleAdapter   (新增)
                   ├── OHLCBarAdapter        (新增)
                   ├── AreaAdapter           (新增)
                   └── TimeShareAdapter      (新增，分时图)
```

**选型决策**:

| 决策点 | 方案 | 理由 |
|--------|------|------|
| 图表类型架构 | Adapter 模式 + Registry | 选 B（已决策），统一接口，易扩展 |
| 成交量内嵌 | lightweight-charts HistogramSeries + scaleMargins | 使用 `priceScale('volume')` 独立比例尺，无需独立 chart |
| 面板分隔条 | 纯 CSS + ResizeObserver | 已有 `PanelSeparator` 模式，复用并增强 |
| 分时图数据 | 5min K线 (`K_5M`) | 已决策，复用现有 klineService |
| 画线工具 | SVG overlay 图层 (Phase 1: 水平线+趋势线) | 不依赖 lightweight-charts 原生 drawing（它不支持） |
| 市场配置 | 纯配置驱动 + 前缀匹配 | 无 UI 组件，纯逻辑层 |
| 指标 Popover | MUI Popover + 受控表单 | 复用现有 IndicatorConfig 的参数编辑逻辑 |

### 1.2 关键设计决策

#### Decision 1: 成交量内嵌方案

**不再使用独立 SubChart 渲染成交量**。而是：
1. `KLineChart` 主图始终添加一个 `HistogramSeries`，绑定到 `'volume'` priceScale
2. `priceScale('volume').applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } })` 占用底部 20%
3. 主图的 priceScale 调整 `scaleMargins: { top: 0.05, bottom: 0.25 }`，为成交量留空间
4. `SubChart` 不再接收成交量数据

#### Decision 2: 面板注册机制

复用并增强 `CanvasSyncManager`：
1. `KLineChart` 初始化时注册 `{ id: 'main', chart, mainSeries }` 到 `CanvasSyncManager`
2. 每个 `SubChart` 面板通过 `useEffect` 注册到同一 `CanvasSyncManager` 实例
3. CanvasSyncManager 通过 React Context（`ChartSyncProvider`）向下传递
4. 管理器处理：crosshairMove → 广播 time → 所有 chart 设置 crosshair position
5. timeScale 同步：`subscribeVisibleLogicalRangeChange` → 所有 chart `setVisibleLogicalRange`

#### Decision 3: Adapter 接口定义

```typescript
interface ChartTypeAdapter<T = CandlestickData<Time>> {
  /** 适配器唯一标识 */
  id: ChartTypeVariant;
  /** 显示名称 */
  label: string;
  /** 将原始 KLineDataPoint[] 转换为所需格式 */
  transform(data: KLineDataPoint[]): T[];
  /** 创建并返回主 series + 配置 */
  createSeries(chart: IChartApi, options?: AdapterOptions): ISeriesApi<SeriesType>;
  /** 返回兼容的指标类型列表 */
  compatibleIndicators: IndicatorType[];
  /** 是否显示成交量 */
  showVolume: boolean;
  /** 适配器特定配置覆盖 */
  chartOptionsOverrides?: DeepPartial<ChartOptions>;
}
```

---

## 二、文件列表

### 2.1 新增文件

```
src/features/kline/
├── adapters/
│   ├── ChartTypeAdapter.ts               # [NEW] Adapter 接口定义
│   ├── ChartTypeRegistry.ts              # [NEW] 注册表单例
│   ├── CandlestickAdapter.ts             # [NEW] 标准蜡烛图适配器
│   ├── LineAdapter.ts                    # [NEW] 折线图适配器
│   ├── HeikinAshiAdapter.ts              # [NEW] HA适配器（整合useHeikinAshi逻辑）
│   ├── HollowCandleAdapter.ts            # [NEW] 空心蜡烛适配器
│   ├── OHLCBarAdapter.ts                 # [NEW] OHLC美国线适配器
│   ├── AreaAdapter.ts                    # [NEW] 面积图适配器
│   ├── TimeShareAdapter.ts               # [NEW] 分时图适配器
│   └── CompatibilityMatrix.ts            # [NEW] 图表类型×指标兼容矩阵
├── timeshare/
│   └── TimeShareDataProvider.ts          # [NEW] 分时图数据获取+午休处理
├── panels/
│   ├── PanelContainer.tsx                # [NEW] 面板容器（管理主图+副图布局）
│   └── PanelSeparator.tsx                # [NEW] 可拖拽分隔条（从SubChart提出）
├── drawing/
│   ├── DrawingToolbar.tsx                # [NEW] 画线工具栏（竖排）
│   ├── DrawingLayer.tsx                  # [NEW] SVG 画线图层
│   ├── useDrawingTools.ts                # [NEW] 画线状态管理 Hook
│   ├── DrawingManager.ts                 # [NEW] 画线数据持久化（localStorage）
│   └── tools/
│       ├── HorizontalLine.ts             # [NEW] 水平线工具
│       └── TrendLine.ts                  # [NEW] 趋势线工具
├── markets/
│   ├── types.ts                          # [NEW] MarketConfig 接口
│   ├── MarketRegistry.ts                 # [NEW] 注册表单例
│   ├── AShareConfig.ts                   # [NEW] A股配置
│   ├── HKStockConfig.ts                  # [NEW] 港股配置
│   └── USStockConfig.ts                  # [NEW] 美股配置
├── indicators/
│   ├── IndicatorPopover.tsx              # [NEW] 指标参数 Popover 面板
│   ├── IndicatorPresetManager.ts         # [NEW] 预设方案管理
│   └── INDICATOR_PARAM_PRESETS.ts        # [NEW] 内置预设配置
├── stores/
│   └── useBacktestSignalsStore.ts        # [NEW] 回测信号 Zustand Store
└── components/
    ├── StrategyLegend.tsx                # [NEW] 策略图例浮动组件
    └── BacktestSignalMarkers.tsx         # [NEW] 回测信号标记渲染器

src/types/
└── drawing.ts                            # [NEW] 画线工具类型定义
```

**新增文件总计：28 个**

### 2.2 修改文件

| 文件 | 改动摘要 |
|------|---------|
| `src/features/kline/KLineView.tsx` | 引入 `PanelContainer`；集成 `ChartSyncProvider` 包装；接入 MarketConfig；接入回测信号 store |
| `src/features/kline/KLineChart.tsx` | **大幅重构**：移除手动 chartType 分支，改为 `ChartTypeRegistry` 驱动；成交量内嵌主图；注册到 `CanvasSyncManager`；marketConfig 注入颜色 |
| `src/features/kline/SubChart.tsx` | 移除内置 `PanelSeparator`；接入 `CanvasSyncManager` 注册；新增 `marketConfig` prop |
| `src/features/kline/components/ChartTypeSelector.tsx` | 扩展至 7 种图表类型；新增分时图选项（含不可用态）；接入 `MarketConfig` 控制 |
| `src/features/kline/KLineToolbar.tsx` | 新增指标齿轮按钮（弹出 Popover）；接入 `DrawingToolbar` |
| `src/features/kline/hooks/useHeikinAshi.ts` | **重构移除**：计算逻辑迁移至 `HeikinAshiAdapter` |
| `src/features/kline/types/chart.ts` | 新增 `ChartTypeAdapter`、`MarketConfig` 相关类型导入 |
| `src/features/kline/useIndicatorCalculation.ts` | 新增兼容性检查（查询 `CompatibilityMatrix`） |
| `src/features/backtest/components/BacktestPanel.tsx` | 回测完成后推送信号到 `useBacktestSignalsStore` |
| `src/config/constants.ts` | 新增 `CHART_TYPE_EXTENDED_LABELS`、市场配置常量 |
| `src/contexts/ChartSyncContext.tsx` | 扩展 value 类型，支持 `CanvasSyncManager` 实例注入 |
| `src/types/kline.ts` | 新增 `TimeShareDataPoint`、`MarketType` 补充等 |
| `src/types/common.ts` | `ChartTypeVariant` 扩展 7 种类型 |

**修改文件总计：13 个**

### 2.3 删除/废弃文件

| 文件 | 说明 |
|------|------|
| `src/features/kline/hooks/useHeikinAshi.ts` | 逻辑迁入 `HeikinAshiAdapter`，原文件删除 |

### 2.4 文件统计

| 类型 | 数量 |
|------|------|
| 新增文件 | 28 |
| 修改文件 | 13 |
| 删除文件 | 1 |
| **总计涉及** | **42 个文件** |

---

## 三、数据结构和接口

### 3.1 Adapter 接口（核心架构接口）

```typescript
// ===== src/features/kline/adapters/ChartTypeAdapter.ts =====

import type { IChartApi, ISeriesApi, SeriesType, Time, DeepPartial, ChartOptions } from 'lightweight-charts';
import type { KLineDataPoint } from '@/types/kline';
import type { ChartTypeVariant } from '@/types/common';

export type IndicatorCompatibility = 'full' | 'overlay_only' | 'none';

export interface ChartTypeAdapter<T = unknown> {
  id: ChartTypeVariant;
  label: string;
  /** Transform raw K-line data to chart-specific format */
  transform(data: KLineDataPoint[]): T[];
  /** Create the main series on the chart, return the series instance */
  createSeries(chart: IChartApi, data: T[]): ISeriesApi<SeriesType>;
  /** Update existing series data (for live switching) */
  updateSeries?(series: ISeriesApi<SeriesType>, data: T[]): void;
  /** Indicator compatibility level */
  indicatorCompatibility: IndicatorCompatibility;
  /** Whether volume histogram should be shown */
  showVolume: boolean;
  /** Chart options overrides for this type */
  chartOptionsOverrides?: DeepPartial<ChartOptions>;
  /** Whether this type supports overlay stocks */
  supportsOverlayStocks: boolean;
}
```

### 3.2 市场配置接口

```typescript
// ===== src/features/kline/markets/types.ts =====

export interface MarketConfig {
  id: string;
  name: string;
  /** Color scheme */
  colors: {
    up: string;          // 上涨颜色
    down: string;        // 下跌颜色
    volumeUp: string;    // 成交量上涨色
    volumeDown: string;  // 成交量下跌色
  };
  /** Trading session */
  tradingHours: {
    morning: { start: string; end: string };   // "09:30"-"11:30"
    afternoon: { start: string; end: string }; // "13:00"-"15:00"
  };
  /** Price display */
  pricePrecision: number;
  /** Price limit (0 = no limit) */
  priceLimitPercent: number;
  /** Lot size */
  lotSize: number;
  /** Market code prefixes that map to this config */
  prefixes: string[];
  /** Whether time-share chart is available */
  supportsTimeShare: boolean;
}
```

### 3.3 画线工具类型

```typescript
// ===== src/types/drawing.ts =====

export type DrawingToolType = 'cursor' | 'horizontal_line' | 'trend_line';

export interface DrawingPoint {
  x: number;  // canvas x coordinate
  y: number;  // canvas y coordinate
  time: string;
  price: number;
}

export interface DrawingObject {
  id: string;
  type: DrawingToolType;
  stockCode: string;
  points: DrawingPoint[];
  color: string;
  lineWidth: number;
  lineStyle: 'solid' | 'dashed' | 'dotted';
  locked: boolean;
  visible: boolean;
  createdAt: string;
  label?: string;
}

export interface DrawingToolState {
  activeTool: DrawingToolType;
  drawings: DrawingObject[];
  isDrawing: boolean;
  selectedDrawingId: string | null;
}
```

### 3.4 回测信号 Store

```typescript
// ===== src/stores/useBacktestSignalsStore.ts =====

export interface StrategySignal {
  strategyId: string;
  strategyName: string;
  color: string;
  buySignals: BacktestSignalPoint[];
  sellSignals: BacktestSignalPoint[];
  visible: boolean;
}

export interface BacktestSignalPoint {
  time: string;
  price: number;
  type: 'buy' | 'sell';
  quantity?: number;
  pnl?: number;
}

interface BacktestSignalsState {
  signals: Map<string, StrategySignal>;
  addStrategySignals: (strategyId: string, signals: StrategySignal) => void;
  removeStrategySignals: (strategyId: string) => void;
  toggleStrategyVisibility: (strategyId: string) => void;
  clearAllSignals: () => void;
}
```

### 3.5 Mermaid 类图

```mermaid
classDiagram
    title P2 KLineView 重构 — 核心类型架构

    class ChartTypeAdapter~T~ {
        <<interface>>
        +ChartTypeVariant id
        +String label
        +transform(KLineDataPoint[]) T[]
        +createSeries(IChartApi, T[]) ISeriesApi~SeriesType~
        +updateSeries?(ISeriesApi, T[]) void
        +IndicatorCompatibility indicatorCompatibility
        +Boolean showVolume
        +DeepPartial~ChartOptions~ chartOptionsOverrides
        +Boolean supportsOverlayStocks
    }

    class ChartTypeRegistry {
        -Map~ChartTypeVariant, ChartTypeAdapter~ _adapters
        +register(ChartTypeAdapter) void
        +get(ChartTypeVariant) ChartTypeAdapter
        +getAll() ChartTypeAdapter[]
        +getAvailableTypes(MarketConfig) ChartTypeVariant[]
    }

    class CandlestickAdapter {
        +id = "candlestick"
        +transform() CandlestickData[]
        +createSeries() ISeriesApi~Candlestick~
        +indicatorCompatibility = "full"
    }

    class HeikinAshiAdapter {
        +id = "heikin_ashi"
        +transform() CandlestickData[]
        +createSeries() ISeriesApi~Candlestick~
        -computeHA(KLineDataPoint[]) CandlestickData[]
    }

    class TimeShareAdapter {
        +id = "timeshare"
        +transform() AreaData[]
        +createSeries() ISeriesApi~Area~
        +indicatorCompatibility = "overlay_only"
        +showVolume = true
    }

    class MarketConfig {
        <<interface>>
        +String id
        +String name
        +MarketColors colors
        +TradingHours tradingHours
        +Number pricePrecision
        +String[] prefixes
        +Boolean supportsTimeShare
    }

    class MarketRegistry {
        -Map~String, MarketConfig~ _configs
        +register(MarketConfig) void
        +resolve(String stockCode) MarketConfig
        +getDefault() MarketConfig
    }

    class CompatibilityMatrix {
        -Map~ChartTypeVariant, Map~IndicatorType, IndicatorCompatibility~~ _matrix
        +isCompatible(ChartTypeVariant, IndicatorType) Boolean
        +getCompatibleIndicators(ChartTypeVariant) IndicatorType[]
    }

    class CanvasSyncManager {
        -Map~String, RegisteredChart~ _charts
        +registerChart(String, IChartApi, ISeriesApi) void
        +unregisterChart(String) void
        +destroy() void
    }

    class DrawingObject {
        +String id
        +DrawingToolType type
        +String stockCode
        +DrawingPoint[] points
        +String color
        +Boolean locked
        +Boolean visible
    }

    class BacktestSignalsStore {
        +Map~String, StrategySignal~ signals
        +addStrategySignals(String, StrategySignal) void
        +removeStrategySignals(String) void
        +toggleStrategyVisibility(String) void
    }

    class PanelContainer {
        +PanelConfig[] panels
        +Number[] panelHeights
        +onHeightChange(Number, Number) void
    }

    ChartTypeRegistry --> ChartTypeAdapter : manages
    CandlestickAdapter ..|> ChartTypeAdapter : implements
    HeikinAshiAdapter ..|> ChartTypeAdapter : implements
    TimeShareAdapter ..|> ChartTypeAdapter : implements
    MarketRegistry --> MarketConfig : manages
    ChartTypeRegistry --> CompatibilityMatrix : queries
    PanelContainer --> CanvasSyncManager : uses
    KLineChart --> ChartTypeRegistry : uses
    KLineChart --> CanvasSyncManager : registers
```

---

## 四、程序调用流程

### 4.1 Adapter 模式图表切换流程

```mermaid
sequenceDiagram
    participant User
    participant ChartTypeSelector
    participant KLineView
    participant KLineChart
    participant ChartTypeRegistry
    participant Adapter
    participant CanvasSyncManager

    User->>ChartTypeSelector: 点击切换图表类型 (e.g. 空心蜡烛)
    ChartTypeSelector->>KLineView: onChange("hollow_candle")
    KLineView->>KLineChart: chartType="hollow_candle"
    KLineChart->>ChartTypeRegistry: get("hollow_candle")
    ChartTypeRegistry-->>KLineChart: HollowCandleAdapter instance
    KLineChart->>Adapter: transform(klineData)
    Adapter-->>KLineChart: HollowCandleData[]
    KLineChart->>KLineChart: removeSeries(oldSeries)
    KLineChart->>Adapter: createSeries(chart, data)
    Adapter-->>KLineChart: ISeriesApi~Candlestick~
    KLineChart->>CanvasSyncManager: update mainSeries ref
    Note over KLineChart: 成交量 HistogramSeries 保持不变
    KLineChart->>CompatibilityMatrix: getCompatibleIndicators("hollow_candle")
    CompatibilityMatrix-->>KLineChart: ["MA","EMA","MACD","RSI",...]
    KLineChart->>KLineChart: 移除不兼容的 overlay indicators
    KLineChart->>KLineChart: chart.timeScale().fitContent()
```

### 4.2 十字光标全局联动流程

```mermaid
sequenceDiagram
    participant User
    participant MainChart as KLineChart (主图)
    participant CSM as CanvasSyncManager
    participant SubChart1 as SubChart (MACD)
    participant SubChart2 as SubChart (RSI)

    Note over CSM: 所有 chart 初始化时已注册

    User->>MainChart: 鼠标在主图上移动
    MainChart->>MainChart: crosshairMove event fires
    MainChart->>CSM: 广播 crosshairMove(time, point)
    CSM->>CSM: _isSyncing = true (防循环)
    CSM->>SubChart1: setCrosshairPosition(price, time)
    SubChart1->>SubChart1: 十字光标定位到相同时刻
    CSM->>SubChart2: setCrosshairPosition(price, time)
    SubChart2->>SubChart2: 十字光标定位到相同时刻
    CSM->>CSM: _isSyncing = false

    User->>MainChart: 鼠标滚轮缩放
    MainChart->>MainChart: visibleLogicalRangeChange fires
    MainChart->>CSM: 广播 visibleLogicalRange
    CSM->>SubChart1: setVisibleLogicalRange(range)
    CSM->>SubChart2: setVisibleLogicalRange(range)
    Note over SubChart1,SubChart2: 所有副图 timeScale 同步

    User->>MainChart: 鼠标离开图表
    MainChart->>CSM: crosshairMove(null)
    CSM->>SubChart1: clearCrosshairPosition()
    CSM->>SubChart2: clearCrosshairPosition()
```

### 4.3 回测信号 → K线叠加流程

```mermaid
sequenceDiagram
    participant BacktestPanel
    participant useBacktestSignalsStore
    participant KLineView
    participant KLineChart
    participant StrategyLegend

    BacktestPanel->>BacktestPanel: 回测完成，收到 BacktestResult
    BacktestPanel->>useBacktestSignalsStore: addStrategySignals(strategyId, { buySignals, sellSignals, color })
    useBacktestSignalsStore-->>KLineView: signals 变化触发 re-render

    KLineView->>KLineChart: backtestSignals={ strategyId → markers[] }

    loop 每个策略信号
        KLineChart->>KLineChart: 创建 markers[] 数组
        Note over KLineChart: buy→green▲ arrowUp, sell→red▼ arrowDown
        KLineChart->>KLineChart: candleSeries.setMarkers(allMarkers)
    end

    KLineView->>StrategyLegend: strategies={ name, color, visible, count }
    StrategyLegend->>StrategyLegend: 渲染浮动图例 (右上角)

    User->>StrategyLegend: 点击切换某策略可见性
    StrategyLegend->>useBacktestSignalsStore: toggleStrategyVisibility(id)
    useBacktestSignalsStore-->>KLineChart: signals 更新
    KLineChart->>KLineChart: 重新计算 markers（仅可见策略）
```

### 4.4 画线工具交互流程

```mermaid
sequenceDiagram
    participant User
    participant DrawingToolbar
    participant DrawingLayer as DrawingLayer (SVG)
    participant useDrawingTools
    participant DrawingManager
    participant localStorage

    User->>DrawingToolbar: 点击"趋势线"工具
    DrawingToolbar->>useDrawingTools: setActiveTool("trend_line")
    useDrawingTools->>DrawingLayer: cursor = "crosshair"

    User->>DrawingLayer: 在图表上点击 (第1点)
    DrawingLayer->>useDrawingTools: addPoint(time, price, x, y)
    useDrawingTools->>useDrawingTools: isDrawing = true

    User->>DrawingLayer: 移动鼠标到目标位置
    DrawingLayer->>DrawingLayer: 实时预览线 (半透明)

    User->>DrawingLayer: 点击 (第2点)
    DrawingLayer->>useDrawingTools: addPoint(time, price, x, y)
    useDrawingTools->>useDrawingTools: finalize drawing → DrawingObject
    useDrawingTools->>DrawingManager: saveDrawing(drawing)
    DrawingManager->>localStorage: persist to "drawings_{stockCode}"
    useDrawingTools->>DrawingLayer: re-render all drawings

    User->>DrawingLayer: 拖拽端点小圆点
    DrawingLayer->>useDrawingTools: updatePoint(drawingId, pointIndex, x, y)
    useDrawingTools->>DrawingManager: updateDrawing(drawing)
    DrawingManager->>localStorage: persist update

    User->>DrawingLayer: 右键画线 → 删除
    DrawingLayer->>useDrawingTools: deleteDrawing(drawingId)
    useDrawingTools->>DrawingManager: deleteDrawing(id)
    DrawingManager->>localStorage: persist deletion
```

---

## 五、任务列表

> ⚠️ **硬性约束**: 最多 5 个任务。T01 固定为基础设施。

| ID | 名称 | 描述 | 依赖 | 优先级 | 涉及文件 |
|----|------|------|------|--------|---------|
| **T01** | **基础架构：Adapter 注册表 + MarketConfig + 类型扩展** | (1) 定义 `ChartTypeAdapter` 接口; (2) 实现 `ChartTypeRegistry` 单例; (3) 实现 7 个 Adapter: `CandlestickAdapter` / `LineAdapter` / `HeikinAshiAdapter` (整合 useHeikinAshi) / `HollowCandleAdapter` / `OHLCBarAdapter` / `AreaAdapter` / `TimeShareAdapter`; (4) 实现 `CompatibilityMatrix` 兼容性矩阵; (5) 实现 `MarketConfig` 接口 + `MarketRegistry` + 3 个市场配置文件; (6) 扩展 `ChartTypeVariant` 类型 + `CHART_TYPE_EXTENDED_LABELS`; (7) 删除废弃的 `useHeikinAshi.ts`; (8) 新增 `TimeShareDataProvider.ts` (5min K线 + 午休处理) | 无 | P2 | `adapters/ChartTypeAdapter.ts`(新), `adapters/ChartTypeRegistry.ts`(新), `adapters/CandlestickAdapter.ts`(新), `adapters/LineAdapter.ts`(新), `adapters/HeikinAshiAdapter.ts`(新), `adapters/HollowCandleAdapter.ts`(新), `adapters/OHLCBarAdapter.ts`(新), `adapters/AreaAdapter.ts`(新), `adapters/TimeShareAdapter.ts`(新), `adapters/CompatibilityMatrix.ts`(新), `markets/types.ts`(新), `markets/MarketRegistry.ts`(新), `markets/AShareConfig.ts`(新), `markets/HKStockConfig.ts`(新), `markets/USStockConfig.ts`(新), `timeshare/TimeShareDataProvider.ts`(新), `types/common.ts`(改), `config/constants.ts`(改), `hooks/useHeikinAshi.ts`(删) |
| **T02** | **面板重构：成交量内嵌 + 面板容器 + 全局联动** | (1) **重构 KLineChart.tsx**: 移除手动 chartType 分支，接入 `ChartTypeRegistry`；成交量 HistogramSeries 嵌入主图 (独立 'volume' priceScale, scaleMargins)；所有 chart 初始化时注册到 `CanvasSyncManager`；(2) 提取 `PanelContainer.tsx` 管理主图+副图布局；(3) 提取 `PanelSeparator.tsx` 为独立组件；(4) 重构 `SubChart.tsx` 移除内置分隔条，接入 `CanvasSyncManager` 注册；(5) 增强 `CanvasSyncManager` 支持 mouseLeave 清除十字光标；(6) `KLineView.tsx` 引入 `PanelContainer` + `ChartSyncProvider` 包装；(7) `ChartTypeSelector.tsx` 扩展至 7 种类型 + 分时图不可用态；(8) MarketConfig 注入颜色方案 (涨跌色) | T01 | P2 | `KLineChart.tsx`(重大重构), `KLineView.tsx`(改), `SubChart.tsx`(重构), `panels/PanelContainer.tsx`(新), `panels/PanelSeparator.tsx`(新), `core/CanvasSyncManager.ts`(增强), `contexts/ChartSyncContext.tsx`(改), `ChartTypeSelector.tsx`(改), `types/chart.ts`(改), `types/kline.ts`(改) |
| **T03** | **指标交互增强：Popover 面板 + 预设方案管理** | (1) `IndicatorPopover.tsx`: MUI Popover + 参数编辑表单 (周期/颜色/线型) + 即时预览 + 应用/恢复默认; (2) `INDICATOR_PARAM_PRESETS.ts`: 3 套内置预设 (经典/短线/中长线); (3) `IndicatorPresetManager.ts`: 保存/加载/删除自定义预设 (localStorage); (4) `KLineToolbar.tsx` 集成 IndicatorPopover 触发 (齿轮图标); (5) `useIndicatorCalculation.ts` 增加兼容性检查 (查询 CompatibilityMatrix) | T02 | P2 | `indicators/IndicatorPopover.tsx`(新), `indicators/INDICATOR_PARAM_PRESETS.ts`(新), `indicators/IndicatorPresetManager.ts`(新), `KLineToolbar.tsx`(改), `useIndicatorCalculation.ts`(改), `stores/useIndicatorStore.ts`(改) |
| **T04** | **回测信号叠加 + 画线工具 (Phase 1)** | (1) `useBacktestSignalsStore.ts`: Zustand store 管理多策略信号; (2) `StrategyLegend.tsx`: 浮动图例 (右上角, 复选框控制显示/隐藏); (3) `BacktestSignalMarkers.tsx`: 信号标记渲染 (buy▲/sell▼); (4) `BacktestPanel.tsx` 回测完成后推送信号; (5) `KLineView.tsx` 接入回测信号; (6) 画线工具: `DrawingToolbar.tsx` (竖排工具栏) + `DrawingLayer.tsx` (SVG overlay) + `useDrawingTools.ts` + `DrawingManager.ts` (localStorage 持久化) + `HorizontalLine.ts` + `TrendLine.ts`; (7) `types/drawing.ts` 画线类型定义; (8) `KLineToolbar.tsx` 集成 DrawingToolbar | T02 | P2 | `stores/useBacktestSignalsStore.ts`(新), `StrategyLegend.tsx`(新), `BacktestSignalMarkers.tsx`(新), `BacktestPanel.tsx`(改), `KLineView.tsx`(改), `drawing/DrawingToolbar.tsx`(新), `drawing/DrawingLayer.tsx`(新), `drawing/useDrawingTools.ts`(新), `drawing/DrawingManager.ts`(新), `drawing/tools/HorizontalLine.ts`(新), `drawing/tools/TrendLine.ts`(新), `types/drawing.ts`(新), `KLineToolbar.tsx`(改) |
| **T05** | **集成测试 + 性能优化 + 全量回归** | (1) 7 种图表类型切换测试 (含分时图午休渲染); (2) 面板联动测试: 十字光标全局同步 + timeScale 缩放/平移; (3) 面板分隔条拖拽测试; (4) 指标 Popover 交互测试 + 预设方案一键切换; (5) 画线工具 CRUD + localStorage 持久化; (6) 回测信号叠加显示 + 多策略切换; (7) 市场切换测试 (A股/港股/美股颜色+时段); (8) 性能: ResizeObserver 无泄漏, CanvasSyncManager 清理, 60fps 拖拽; (9) 兼容性矩阵回归 (切换类型后不兼容指标隐藏); (10) P0/P1 已有功能回归测试 | T03, T04 | P2 | 所有 T01-T04 涉及文件 (约 40 个文件回归) |

**P2 总预估**: T01(3d) + T02(3d) + T03(3.5d) + T04(4d) + T05(2d) = **15.5 人天**

**关键路径**: T01 → T02 → T03 → T05 (12.5d 串行)
**并行机会**: T03 和 T04 可部分并行（都仅依赖 T02，共享指标状态但无直接依赖）

---

## 六、任务依赖图

```mermaid
graph TD
    T01["T01: 基础架构<br/>Adapter+Market+类型扩展<br/>3d"] --> T02["T02: 面板重构<br/>成交量内嵌+联动+容器<br/>3d"]
    T02 --> T03["T03: 指标交互<br/>Popover+预设方案<br/>3.5d"]
    T02 --> T04["T04: 信号+画线<br/>回测叠加+画线工具<br/>4d"]
    T03 --> T05["T05: 集成测试<br/>回归+性能优化<br/>2d"]
    T04 --> T05

    style T01 fill:#ef4444,color:#fff
    style T02 fill:#ef4444,color:#fff
    style T03 fill:#f59e0b,color:#fff
    style T04 fill:#f59e0b,color:#fff
    style T05 fill:#3b82f6,color:#fff
```

**图例**: 🔴 高优先级 (T01-T02) | 🟡 中优先级 (T03-T04) | 🔵 集成测试 (T05)

---

## 七、依赖包列表

### 7.1 需新增

| 包名 | 版本 | 用途 | 说明 |
|------|------|------|------|
| `uuid` | `^10.0.0` | 画线对象 ID 生成 | `crypto.randomUUID()` 也可用但 uuid 更通用 |

### 7.2 无需新增

`lightweight-charts` v5、`chart.js`、`@mui/material`、`zustand`、`date-fns` 已全部覆盖需求。

**结论**: 仅需 `npm install uuid` (或使用浏览器原生 `crypto.randomUUID()` 零依赖)。

---

## 八、共享知识

### 8.1 Adapter 实现规范

```typescript
// 每个 Adapter 必须：
// 1. 实现 ChartTypeAdapter 接口
// 2. 在构造函数中调用 ChartTypeRegistry.register(this)
// 3. transform() 为纯函数，不依赖外部状态
// 4. createSeries() 返回 ISeriesApi，不管理生命周期

// 示例结构：
export class HollowCandleAdapter implements ChartTypeAdapter<CandlestickData<Time>> {
  id: ChartTypeVariant = 'hollow_candle';
  label = '空心蜡烛';
  indicatorCompatibility: IndicatorCompatibility = 'full';
  showVolume = true;
  supportsOverlayStocks = true;

  transform(data: KLineDataPoint[]): CandlestickData<Time>[] {
    return data.map(d => ({
      time: d.time as Time,
      open: d.open, high: d.high, low: d.low, close: d.close,
    }));
  }

  createSeries(chart: IChartApi, data: CandlestickData<Time>[]): ISeriesApi<'Candlestick'> {
    const series = chart.addSeries(CandlestickSeries, {
      // 空心蜡烛: 上涨空心(透明填充)，下跌实心
      upColor: 'transparent',
      downColor: '#ef4444',
      borderUpColor: '#22c55e',
      borderDownColor: '#ef4444',
      wickUpColor: '#22c55e',
      wickDownColor: '#ef4444',
    });
    series.setData(data);
    return series;
  }
}
```

### 8.2 图表初始化统一模式（P2 后）

```typescript
// KLineChart.tsx 内部重构后的初始化：
const adapter = ChartTypeRegistry.get(chartType);
const transformedData = adapter.transform(rawData);

// Create chart (one-time)
const chart = createChart(container, {
  ...DEFAULT_CHART_OPTIONS,
  ...adapter.chartOptionsOverrides,
  // Inject market colors
  layout: {
    background: { type: ColorType.Solid, color: bgColor },
    textColor: marketConfig.colors.textMain,
  },
});

// Create main series via adapter
const series = adapter.createSeries(chart, transformedData);

// Always embed volume (if adapter.showVolume)
if (adapter.showVolume) {
  const volSeries = chart.addSeries(HistogramSeries, {
    priceFormat: { type: 'volume' },
    priceScaleId: 'volume',
  });
  chart.priceScale('volume').applyOptions({
    scaleMargins: { top: 0.8, bottom: 0 },
  });
  volSeries.setData(volumeData);
}

// Register with CanvasSyncManager
canvasSyncManager.registerChart('main', chart, series);
```

### 8.3 颜色与主题约定

- 始终通过 `marketConfig.colors` 获取涨跌颜色，不硬编码
- A股: `up=#f85149` (红涨), `down=#3fb950` (绿跌)
- 美股: `up=#22c55e` (绿涨), `down=#ef4444` (红跌)
- 所有 Adapter 通过 `chartOptionsOverrides` 注入颜色，不做 hard-code

### 8.4 错误处理策略

- CanvasSyncManager 广播失败: 静默 catch，不中断其他 chart
- localStorage 画线数据损坏: 返回空数组，不 crash
- 分时图非交易时段: 显示空状态提示，不报错
- Adapter transform 空数据: 返回空数组，图表显示 loading skeleton

### 8.5 TypeScript 严格度

- 所有 Adapter 必须严格实现 `ChartTypeAdapter` 泛型接口
- `ChartTypeRegistry.get()` 返回类型通过泛型推断
- 禁止 `any`，优先使用 `unknown` + 类型守卫
- Props 使用 `interface`（与现有一致）

---

## 九、待明确事项

### 9.1 需后端确认

| # | 问题 | 影响任务 | 备注 |
|---|------|---------|------|
| 1 | 分时图 API: `GET /api/kline/{code}?type=K_5M` 是否返回当日分钟数据？是否包含前收盘价字段？ | T01, T02 | 决定 TimeShareDataProvider 的数据转换逻辑 |
| 2 | 美股/港股 K 线数据是否已有市场前缀标识（如 `US.AAPL`, `HK.00700`）？ | T01 | 决定 MarketRegistry 的前缀匹配策略 |
| 3 | 回测 API 返回的 `BacktestResult` 中，`trades` 数组是否包含 `strategy_id` 字段？ | T04 | 决定多策略信号的区分方式 |

### 9.2 需产品确认

| # | 问题 | 建议 |
|---|------|------|
| 1 | 画线工具 Phase 1 是否确定仅交付水平线+趋势线？ | 建议确定，其余 5 种工具延后至 P3 |
| 2 | 指标 Popover 的"即时预览"是否需要防抖？ | 建议 200ms 防抖，避免频繁重算指标 |
| 3 | 分时图是否需要成交量分布图（分时量）？ | 建议 Phase 1 不包含，仅价格面积图+均价线 |

### 9.3 技术风险

| 风险 | 等级 | 缓解措施 |
|------|------|---------|
| lightweight-charts v5 `setMarkers` API TS 类型缺失 | 低 | 已有 workaround（类型断言），沿用 |
| CanvasSyncManager 事件循环（_isSyncing 机制失效） | 中 | 增加 setTimeout 50ms 延迟释放锁，已在 useChartSync 中验证 |
| Adapter 切换时 chart.removeSeries 可能抛异常 | 低 | try-catch 包裹，静默恢复 |
| 分时图 5min 数据量过大导致午休空洞处理复杂 | 中 | TimeShareDataProvider 统一过滤非交易时段数据点 |

---

> **文档结束** — P2 架构设计已完成，包含完整的 Adapter 模式架构、面板重构方案、画线工具设计、回测信号数据流和 5 个实现任务。工程师应严格按照 T01→T05 顺序实施。
