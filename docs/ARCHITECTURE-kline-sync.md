# 系统架构设计文档 - K线图联动改进

## 1. 实现方案 + 框架选型

### 1.1 技术栈确认

**继续使用现有框架，无需替换：**
- **前端框架**: React 18 + TypeScript + Vite（保持不变）
- **图表库**: Lightweight Charts v5.2.x（保持不变，但需修复使用方式）
- **状态管理**: Zustand（保持不变）
- **UI组件**: MUI v5（保持不变）

**核心问题根因分析：**

| 问题 | 根因 | 解决方案 |
|------|------|----------|
| 分钟数据不显示 | 前端 adapter 将 `time_key` 作为字符串 `Time` 类型传递给 lightweight-charts，但 intraday 数据需要 `UTCTimestamp`（Unix 秒级时间戳） | 修改 adapter，将 `time_key` 转换为 Unix 时间戳 |
| SubChart 销毁重建 | `IndicatorSubPanel` 的 useEffect 依赖项包含 `result`，导致数据变化时图表实例被销毁重建 | 重构 `IndicatorSubPanel`，稳定 chart 实例，只更新数据 |
| Crosshair 同步价格错误 | `CanvasSyncManager.crosshairHandler` 使用源 chart 的 price 设置目标 chart 的 crosshair，导致价格量级不匹配 | 修改同步逻辑，为每个目标 chart 查找对应时间的数据点，使用正确的 price |
| TimeScale 同步可能卡顿 | 缺少防抖/节流，且数据长度不一致时可能出现问题 | 添加防抖，处理数据长度不一致的情况 |

### 1.2 关键设计决策

#### 决策1：时间格式统一使用 Unix 时间戳（秒级）

**理由：**
- Lightweight-charts v5 官方文档明确要求：intraday 数据必须使用 `UTCTimestamp`（Unix 时间戳，秒级）
- 后端返回 `YYYY-MM-DDTHH:MM:SS` 格式，前端需要转换
- 统一使用时间戳可以简化时区处理（所有时间戳视为 UTC+8 北京时间）

**实现方式：**
```typescript
// 在 adapter 中转换时间格式
function convertTimeKey(timeKey: string): number {
  // timeKey 格式: "2025-01-01T10:30:00" (北京时间 UTC+8)
  // 需要转换为 Unix 时间戳（秒）
  const date = new Date(timeKey);
  return Math.floor(date.getTime() / 1000);
}
```

#### 决策2：SubChart 组件生命周期优化 - 稳定 Chart 实例

**理由：**
- 当前实现每次 `result` 变化都销毁重建 chart，导致同步状态丢失、性能差
- Lightweight-charts 的 chart 实例创建成本高，应该复用

**实现方式：**
- 将 `IndicatorSubPanel` 拆分为：
  - `ChartInstanceManager`：管理 chart 实例的创建/销毁（只在 mount/unmount 时执行）
  - `DataUpdater`：监听 `result` 变化，只更新 series 数据，不重建 chart
- 使用 `useRef` 保持 chart 实例引用
- useEffect 依赖项优化：chart 创建依赖 `panelId` 和 `containerRef`；数据更新依赖 `result`

#### 决策3：Crosshair 同步架构 - 时间对齐 + 各自计算价格

**理由：**
- 主图（股票价格）和副图（MACD 指标）的价格量级不同，不能直接传递 price
- 需要让每个 chart 在同步的时间点上显示自己的价格

**实现方式：**
- 修改 `CanvasSyncManager.crosshairHandler`
- 同步时，对每个目标 chart：
  1. 获取该 chart 的 mainSeries
  2. 在 mainSeries 的数据中查找 `param.time` 对应的数据点
  3. 使用该数据点的 price/value 调用 `setCrosshairPosition`
- 如果找不到对应数据点（如副图数据长度 < 主图），则清除 crosshair

#### 决策4：TimeScale 同步 - 防抖 + 边界处理

**理由：**
- 频繁同步会导致性能问题
- 主副图数据长度可能不同（如主图1000条，副图指标只有500条），需要正确处理边界

**实现方式：**
- 在 `CanvasSyncManager.timeScaleHandler` 中添加防抖（debounce 50ms）
- 同步前检查目标 chart 的数据范围，如果 `logicalRange` 超出数据边界，则调整为基础范围
- 使用 `try-catch` 包裹 `setVisibleLogicalRange` 调用，避免无效范围导致报错

---

## 2. 文件列表及相对路径

### 2.1 需要修改的文件

| 文件路径 | 修改类型 | 说明 |
|----------|----------|------|
| `backend/web/frontend/src/features/kline/adapters/BaseAdapter.ts` | 修改 | 修改 `transform` 方法，将 `time_key` 转换为 Unix 时间戳 |
| `backend/web/frontend/src/features/kline/adapters/CandlestickAdapter.ts` | 修改 | 确认继承的 `transform` 方法正确工作 |
| `backend/web/frontend/src/features/kline/adapters/LineAdapter.ts` | 修改 | 确认继承的 `transform` 方法正确工作 |
| `backend/web/frontend/src/features/kline/SubChart.tsx` | 重构 | 重构 `IndicatorSubPanel` 组件，稳定 chart 实例 |
| `backend/web/frontend/src/features/kline/core/CanvasSyncManager.ts` | 修改 | 修复 crosshair 同步逻辑，添加 timeScale 同步防抖 |
| `backend/web/frontend/src/features/kline/KLineChart.tsx` | 修改 | 确认 adapter 调用正确，添加错误处理 |
| `backend/web/frontend/src/types/kline.ts` | 修改 | 更新 `KLineDataPoint` 类型定义，time_key 可能需要支持 number 类型 |

### 2.2 需要新增的文件

| 文件路径 | 说明 |
|----------|------|
| `backend/web/frontend/src/features/kline/core/DataService.ts` | 新增数据服务类，管理 series 数据查找逻辑 |
| `backend/web/frontend/src/features/kline/hooks/useStableChart.ts` | 新增 hook，管理稳定的 chart 实例生命周期 |

### 2.3 文件结构图

```
backend/web/frontend/src/features/kline/
├── KLineChart.tsx                      # 主K线图组件（修改）
├── SubChart.tsx                        # 副图组件（重构）
├── adapters/                           # 适配器目录
│   ├── BaseAdapter.ts                  # 基础适配器（修改 transform）
│   ├── CandlestickAdapter.ts           # 蜡烛图适配器（确认）
│   ├── LineAdapter.ts                  # 线图适配器（确认）
│   └── ...
├── core/                               # 核心逻辑目录
│   ├── CanvasSyncManager.ts            # 画布同步管理器（修改）
│   ├── DataService.ts                  # 数据服务（新增）
│   └── IndicatorRenderer.ts           # 指标渲染器（确认）
├── hooks/                              # Hooks 目录
│   └── useStableChart.ts              # 稳定Chart Hook（新增）
└── types/                              # 类型定义目录
    └── kline.ts                       # K线类型定义（修改）
```

---

## 3. 数据结构和接口设计

### 3.1 类图（Mermaid）

```mermaid
classDiagram
    class CanvasSyncManager {
        -_charts: Map~string, RegisteredChart~
        -_crosshairSyncing: boolean
        -_timeScaleSyncing: boolean
        -_syncSource: string
        +registerChart(id: string, chart: IChartApi, mainSeries?: ISeriesApi)~void~
        +unregisterChart(id: string): void
        +setMainSeries(id: string, series: ISeriesApi): void
        +destroy(): void
        +getVisibleLogicalRange(id: string): LogicalRange~null~
        -_crosshairHandler(param: MouseEventParams): void
        -_timeScaleHandler(logicalRange: LogicalRange): void
        -_findDataPointAtTime(series: ISeriesApi, time: Time)~object~null~
    }
    
    class RegisteredChart {
        +id: string
        +chart: IChartApi
        +mainSeries: ISeriesApi~null~
        +cleanup: () => void
    }
    
    class DataService {
        -_seriesDataCache: Map~string, object[]~
        +registerSeriesData(seriesId: string, data: object[]): void
        +getDataPointAtTime(seriesId: string, time: Time)~object~null~
        +clearCache(): void
    }
    
    class IndicatorSubPanel {
        -containerRef: Ref~HTMLDivElement~
        -chartRef: Ref~IChartApi~
        -seriesRef: Ref~Map~string, ISeriesApi~~
        -dataVersion: number
        +effect_createChart(): void
        +effect_updateData(): void
        +effect_updateHeight(): void
    }
    
    class BaseAdapter {
        +transform(data: KLineDataPoint[]): CandlestickData[]~LineData[]~
        +createSeries(chart: IChartApi): ISeriesApi
        +showVolume: boolean
    }
    
    CanvasSyncManager "1" *-- "0..n" RegisteredChart
    CanvasSyncManager --> DataService : uses
    IndicatorSubPanel --> CanvasSyncManager : registers with
    IndicatorSubPanel --> BaseAdapter : uses
    BaseAdapter --> DataService : registers data with
```

### 3.2 关键接口定义

#### 3.2.1 时间格式工具函数

```typescript
// backend/web/frontend/src/utils/timeFormat.ts

/**
 * 将 time_key 转换为 Unix 时间戳（秒级）
 * @param timeKey - 时间字符串，格式 "2025-01-01" 或 "2025-01-01T10:30:00"
 * @returns Unix 时间戳（秒）
 */
export function timeKeyToTimestamp(timeKey: string): number;

/**
 * 判断是否为日内数据（包含时间部分）
 * @param timeKey - 时间字符串
 * @returns 是否包含时间部分
 */
export function isIntradayTimeKey(timeKey: string): boolean;
```

#### 3.2.2 Adapter 接口（修改）

```typescript
// backend/web/frontend/src/features/kline/adapters/BaseAdapter.ts

export abstract class BaseAdapter<T extends SeriesType> {
    /**
     * 将数据转换为 Lightweight Charts 格式
     * @param data - 原始K线数据
     * @returns 转换后的数据（time 为 Unix 时间戳秒级）
     */
    transform(data: KLineDataPoint[]): Array<T['__series_data_type']> {
        return data.map(d => ({
            time: timeKeyToTimestamp(d.time_key), // 修改：转换为时间戳
            // ... 其他字段
        }));
    }
    
    abstract createSeries(chart: IChartApi): ISeriesApi<T>;
    
    get showVolume(): boolean {
        return false;
    }
}
```

#### 3.2.3 DataService 接口（新增）

```typescript
// backend/web/frontend/src/features/kline/core/DataService.ts

export class DataService {
    private _seriesDataCache: Map<string, object[]> = new Map();
    
    /**
     * 注册 series 数据，用于后续查找
     * @param seriesId - series 标识符（如 'main', 'sub-macd'）
     * @param data - series 数据数组
     */
    registerSeriesData(seriesId: string, data: object[]): void {
        this._seriesDataCache.set(seriesId, data);
    }
    
    /**
     * 在指定 series 数据中查找时间点对应的数据项
     * @param seriesId - series 标识符
     * @param time - 时间点（Unix 时间戳秒级）
     * @returns 数据项或 null
     */
    getDataPointAtTime(seriesId: string, time: number): object | null {
        const data = this._seriesDataCache.get(seriesId);
        if (!data) return null;
        
        // 二分查找（数据已按时间排序）
        let left = 0;
        let right = data.length - 1;
        
        while (left <= right) {
            const mid = Math.floor((left + right) / 2);
            const midTime = this._extractTime(data[mid]);
            
            if (midTime === time) {
                return data[mid];
            } else if (midTime < time) {
                left = mid + 1;
            } else {
                right = mid - 1;
            }
        }
        
        return null;
    }
    
    /**
     * 清除缓存
     */
    clearCache(): void {
        this._seriesDataCache.clear();
    }
    
    /**
     * 从数据项中提取时间
     */
    private _extractTime(dataPoint: object): number {
        if ('time' in dataPoint && typeof dataPoint.time === 'number') {
            return dataPoint.time;
        }
        return 0;
    }
}
```

#### 3.2.4 CanvasSyncManager 接口（修改）

```typescript
// backend/web/frontend/src/features/kline/core/CanvasSyncManager.ts

export class CanvasSyncManager {
    private _charts: Map<string, RegisteredChart> = new Map();
    private _dataService: DataService; // 新增：用于查找数据点
    private _crosshairSyncing: boolean = false;
    private _timeScaleSyncing: boolean = false;
    private _syncSource: string | null = null;
    private _timeScaleDebounceTimer: number | null = null; // 新增：防抖计时器
    
    constructor(dataService: DataService) {
        this._dataService = dataService;
    }
    
    /**
     * 注册图表
     */
    registerChart(id: string, chart: IChartApi, mainSeries?: ISeriesApi): void {
        // ... 现有逻辑
    }
    
    /**
     * 设置主 series（用于 crosshair 同步）
     */
    setMainSeries(id: string, series: ISeriesApi): void {
        // ... 现有逻辑
    }
    
    /**
     * 注销图表
     */
    unregisterChart(id: string): void {
        // ... 现有逻辑
    }
    
    /**
     * 销毁所有注册
     */
    destroy(): void {
        // ... 现有逻辑
        if (this._timeScaleDebounceTimer) {
            clearTimeout(this._timeScaleDebounceTimer);
        }
    }
    
    /**
     * Crosshair 同步处理（修改）
     */
    private _crosshairHandler(sourceId: string, param: MouseEventParams): void {
        if (this._crosshairSyncing) return;
        
        // mouseLeave - 清除所有其他图表的 crosshair
        if (!param.time || !param.seriesData || param.seriesData.size === 0) {
            this._charts.forEach((entry, chartId) => {
                if (chartId === sourceId) return;
                entry.chart.clearCrosshairPosition();
            });
            return;
        }
        
        this._crosshairSyncing = true;
        this._syncSource = sourceId;
        
        try {
            const time = param.time as number; // 修改为 number 类型
            
            this._charts.forEach((entry, chartId) => {
                if (chartId === sourceId) return;
                if (!entry.mainSeries) return;
                
                try {
                    // 查找该 chart 在数据时间点上的数据项
                    const dataPoint = this._dataService.getDataPointAtTime(
                        `${chartId}-main`,
                        time
                    );
                    
                    if (dataPoint) {
                        // 使用找到的数据项的 price/value
                        const price = this._extractValue(dataPoint);
                        entry.chart.setCrosshairPosition(price, time, entry.mainSeries);
                    } else {
                        // 找不到数据点，清除 crosshair
                        entry.chart.clearCrosshairPosition();
                    }
                } catch (e) {
                    // 忽略错误（可能是 chart 已销毁）
                }
            });
        } finally {
            setTimeout(() => {
                this._crosshairSyncing = false;
                this._syncSource = null;
            }, 50);
        }
    }
    
    /**
     * TimeScale 同步处理（修改 - 添加防抖）
     */
    private _timeScaleHandler(sourceId: string, logicalRange: LogicalRange | null): void {
        if (this._timeScaleSyncing) return;
        if (!logicalRange) return;
        
        // 防抖：延迟 50ms 执行，如果期间再次触发则取消上一次
        if (this._timeScaleDebounceTimer) {
            clearTimeout(this._timeScaleDebounceTimer);
        }
        
        this._timeScaleDebounceTimer = window.setTimeout(() => {
            this._timeScaleSyncing = true;
            this._syncSource = sourceId;
            
            try {
                this._charts.forEach((entry, chartId) => {
                    if (chartId === sourceId) return;
                    
                    try {
                        // 检查 logicalRange 是否在目标 chart 数据范围内
                        const targetRange = entry.chart.timeScale().getVisibleLogicalRange();
                        if (targetRange) {
                            // 调整 logicalRange 以适应目标 chart
                            const adjustedRange = this._adjustLogicalRange(logicalRange, targetRange);
                            entry.chart.timeScale().setVisibleLogicalRange(adjustedRange);
                        } else {
                            entry.chart.timeScale().setVisibleLogicalRange(logicalRange);
                        }
                    } catch (e) {
                        // 忽略错误（可能是范围无效或 chart 已销毁）
                    }
                });
            } finally {
                setTimeout(() => {
                    this._timeScaleSyncing = false;
                    this._syncSource = null;
                }, 50);
            }
        }, 50);
    }
    
    /**
     * 调整 logicalRange 以适应目标 chart 的数据范围
     */
    private _adjustLogicalRange(sourceRange: LogicalRange, targetRange: LogicalRange): LogicalRange {
        // 简化实现：直接使用源范围，如果超出目标范围则截断
        return {
            from: Math.max(sourceRange.from, targetRange.from),
            to: Math.min(sourceRange.to, targetRange.to)
        };
    }
    
    /**
     * 从数据项中提取数值
     */
    private _extractValue(dataPoint: object): number {
        if ('value' in dataPoint && typeof dataPoint.value === 'number') return dataPoint.value;
        if ('close' in dataPoint && typeof dataPoint.close === 'number') return dataPoint.close;
        return 0;
    }
}
```

#### 3.2.5 IndicatorSubPanel 组件（重构）

```typescript
// backend/web/frontend/src/features/kline/SubChart.tsx

const IndicatorSubPanel: React.FC<{
    result: IndependentIndicatorResult;
    height: number;
    panelId: string;
}> = ({ result, height, panelId }) => {
    const containerRef = useRef<HTMLDivElement>(null);
    const chartRef = useRef<IChartApi | null>(null);
    const seriesRef = useRef<Map<string, ISeriesApi<'Line' | 'Histogram'>>>(new Map());
    const dataVersionRef = useRef(0);
    
    const chartSync = useOptionalChartSyncContext();
    const dataService = useDataService(); // 新增：获取 DataService 实例
    
    // Effect 1: 创建 Chart 实例（只在 mount 时执行一次）
    useEffect(() => {
        if (!containerRef.current) return;
        
        const container = containerRef.current;
        const chart = createChart(container, {
            // ... chart 配置（同现有代码）
        });
        
        chartRef.current = chart;
        
        // 注册到 CanvasSyncManager
        if (chartSync) {
            chartSync.registerChart(panelId, chart);
        }
        
        // 监听 resize
        const resizeObserver = new ResizeObserver((entries) => {
            const { width } = entries[0].contentRect;
            chart.applyOptions({ width });
        });
        resizeObserver.observe(container);
        
        return () => {
            resizeObserver.disconnect();
            if (chartSync) chartSync.unregisterChart(panelId);
            chart.remove();
            chartRef.current = null;
            seriesRef.current.clear();
        };
    }, [panelId]); // 只依赖 panelId，确保 chart 实例稳定
    
    // Effect 2: 更新数据（当 result 变化时，只更新数据不重建 chart）
    useEffect(() => {
        const chart = chartRef.current;
        if (!chart) return;
        
        // 清除旧 series
        seriesRef.current.forEach((series) => {
            try { chart.removeSeries(series); } catch {}
        });
        seriesRef.current.clear();
        
        // 添加 histogram series
        if (result.histogram) {
            const histData = result.histogram.data.map(p => ({
                time: timeKeyToTimestamp(p.time_key),
                value: p.value,
                color: getHistogramColor(p.value)
            }));
            const histSeries = chart.addSeries(HistogramSeries, {
                // ... 配置
            });
            histSeries.setData(histData);
            seriesRef.current.set(result.histogram.id, histSeries);
            
            // 注册数据到 DataService
            dataService.registerSeriesData(`${panelId}-histogram`, histData);
        }
        
        // 添加 line series
        for (const line of result.series) {
            const lineData = line.data.map(p => ({
                time: timeKeyToTimestamp(p.time_key),
                value: p.value
            }));
            const lineSeries = chart.addSeries(LineSeries, {
                // ... 配置
            });
            lineSeries.setData(lineData);
            seriesRef.current.set(line.id, lineSeries);
            
            // 注册数据到 DataService
            dataService.registerSeriesData(`${panelId}-${line.id}`, lineData);
        }
        
        // 设置主 series（用于 crosshair 同步）
        if (chartSync && seriesRef.current.size > 0) {
            const firstSeries = seriesRef.current.values().next().value;
            chartSync.setMainSeries(panelId, firstSeries);
        }
        
        chart.timeScale().fitContent();
        
        dataVersionRef.current += 1;
    }, [result, panelId]); // 依赖 result 和 panelId
    
    // Effect 3: 更新高度（当 height 变化时）
    useEffect(() => {
        const chart = chartRef.current;
        if (!chart) return;
        
        chart.applyOptions({ height });
    }, [height]);
    
    return (
        <Box ref={containerRef} sx={{ /* ... */ }} />
    );
};
```

---

## 4. 程序调用流程

### 4.1 分钟数据加载并显示的流程

```mermaid
sequenceDiagram
    participant User as 用户
    participant UI as KLineChart
    participant Adapter as BaseAdapter
    participant Chart as Lightweight Charts
    participant API as 后端API
    
    User->>UI: 切换周期（如 1分钟）
    UI->>API: GET /api/kline/{code}?type=1m
    API-->>UI: 返回数据（time_key: "2025-01-01T10:30:00"）
    UI->>Adapter: transform(data)
    Adapter->>Adapter: timeKeyToTimestamp("2025-01-01T10:30:00")
    Note over Adapter: 转换为 Unix 时间戳：1735702200
    Adapter-->>UI: 返回转换后的数据（time: 1735702200）
    UI->>Chart: setData(transformedData)
    Chart->>Chart: 渲染K线图
    Note over Chart: 使用 UTCTimestamp 正确显示日内数据
```

### 4.2 主副图联动缩放流程

```mermaid
sequenceDiagram
    participant User as 用户
    participant MainChart as 主图 Chart
    participant SyncManager as CanvasSyncManager
    participant SubChart as 副图 Chart
    
    User->>MainChart: 鼠标滚轮缩放
    MainChart->>MainChart: timeScale 变化
    MainChart->>SyncManager: subscribeVisibleLogicalRangeChange(logicalRange)
    SyncManager->>SyncManager: _timeScaleHandler('main', logicalRange)
    Note over SyncManager: 防抖 50ms
    SyncManager->>SubChart: setVisibleLogicalRange(logicalRange)
    SubChart->>SubChart: 时间轴同步缩放
    Note over SubChart: 显示相同时间范围
```

### 4.3 主副图联动十字光标流程

```mermaid
sequenceDiagram
    participant User as 用户
    participant MainChart as 主图 Chart
    participant SyncManager as CanvasSyncManager
    participant DataService as DataService
    participant SubChart as 副图 Chart
    
    User->>MainChart: 鼠标移动到K线上
    MainChart->>MainChart: subscribeCrosshairMove(param)
    Note over param: time: 1735702200, seriesData: Map{mainSeries: dataPoint}
    MainChart->>SyncManager: _crosshairHandler('main', param)
    SyncManager->>SyncManager: _crosshairSyncing = true
    SyncManager->>DataService: getDataPointAtTime('sub-macd-main', 1735702200)
    DataService-->>SyncManager: dataPoint {time: 1735702200, value: 0.5}
    SyncManager->>SubChart: setCrosshairPosition(0.5, 1735702200, macdSeries)
    Note over SubChart: 副图显示十字光标在正确位置
    SyncManager->>SyncManager: _crosshairSyncing = false（延迟50ms）
```

---

## 5. 任务列表（有序、含依赖关系）

### 5.1 任务概览

| 任务ID | 任务名称 | 优先级 | 依赖 | 预计工时 |
|--------|----------|--------|------|----------|
| T01 | 修复时间格式 - 前端 Adapter 转换 | P0 | 无 | 0.5天 |
| T02 | 修复时间格式 - 验证所有周期数据 | P0 | T01 | 0.5天 |
| T03 | 重构 SubChart - 稳定 Chart 实例 | P0 | 无 | 1天 |
| T04 | 修复 Crosshair 同步 - 时间对齐逻辑 | P1 | T01 | 1天 |
| T05 | 修复 TimeScale 同步 - 防抖和边界处理 | P1 | T03 | 0.5天 |
| T06 | 新增 DataService - 数据点查找服务 | P1 | T01 | 0.5天 |
| T07 | 集成测试 - 主副图联动功能 | P1 | T04, T05, T06 | 1天 |

### 5.2 详细任务分解

#### T01: 修复时间格式 - 前端 Adapter 转换

**目标：** 修改 `BaseAdapter.transform` 方法，将 `time_key` 转换为 Unix 时间戳（秒级）

**涉及文件：**
- `backend/web/frontend/src/utils/timeFormat.ts`（新增）
- `backend/web/frontend/src/features/kline/adapters/BaseAdapter.ts`（修改）
- `backend/web/frontend/src/features/kline/adapters/CandlestickAdapter.ts`（确认）
- `backend/web/frontend/src/features/kline/adapters/LineAdapter.ts`（确认）

**具体步骤：**
1. 新增 `timeFormat.ts`，实现 `timeKeyToTimestamp` 和 `isIntradayTimeKey` 工具函数
2. 修改 `BaseAdapter.transform`，调用 `timeKeyToTimestamp(d.time_key)` 转换时间
3. 确认所有继承 `BaseAdapter` 的适配器都正确使用 `transform` 方法
4. 修改类型定义 `KLineDataPoint`，确保 `time_key` 可以是 `string` 或 `number`

**验收标准：**
- `transform` 方法返回的数据中，`time` 字段为 Unix 时间戳（秒级）
- 日线数据（`YYYY-MM-DD`）也能正确转换

---

#### T02: 修复时间格式 - 验证所有周期数据

**目标：** 验证所有8个周期（1m/5m/15m/30m/60m/day/week/month）的数据都能正常显示

**涉及文件：**
- `backend/web/frontend/src/features/kline/KLineChart.tsx`（修改 - 添加错误处理）
- `backend/web/frontend/src/features/kline/adapters/BaseAdapter.ts`（修改 - 添加日志）

**具体步骤：**
1. 在 `KLineChart` 中添加数据加载错误处理，显示"加载中"和"加载失败"状态
2. 在 `BaseAdapter.transform` 中添加日志，输出转换前后的时间格式
3. 手动测试所有8个周期，确认数据能正常显示
4. 如果某个周期仍有问题，调试并修复

**验收标准：**
- 所有8个周期的数据都能在图表上正确渲染
- 无"加载异常"提示
- 控制台无错误信息

---

#### T03: 重构 SubChart - 稳定 Chart 实例

**目标：** 重构 `IndicatorSubPanel` 组件，稳定 chart 实例，避免数据变化时销毁重建

**涉及文件：**
- `backend/web/frontend/src/features/kline/SubChart.tsx`（重构）
- `backend/web/frontend/src/features/kline/hooks/useStableChart.ts`（新增）

**具体步骤：**
1. 将 `IndicatorSubPanel` 的 useEffect 拆分为三个：
   - Effect 1: 创建 Chart 实例（依赖 `panelId`）
   - Effect 2: 更新数据（依赖 `result`）
   - Effect 3: 更新高度（依赖 `height`）
2. 新增 `useStableChart` hook，封装 chart 实例的创建/销毁逻辑
3. 确保 chart 实例在 `result` 变化时不会被销毁
4. 添加清理逻辑，在组件卸载时销毁 chart

**验收标准：**
- 切换指标或数据更新时，chart 实例保持稳定
- 无闪烁或重新加载现象
- 内存无泄漏（重复切换指标后内存不增长）

---

#### T04: 修复 Crosshair 同步 - 时间对齐逻辑

**目标：** 修改 `CanvasSyncManager.crosshairHandler`，实现"只同步时间，各图独立计算价格"的逻辑

**涉及文件：**
- `backend/web/frontend/src/features/kline/core/CanvasSyncManager.ts`（修改）
- `backend/web/frontend/src/features/kline/core/DataService.ts`（新增）
- `backend/web/frontend/src/contexts/ChartSyncContext.tsx`（修改 - 提供 DataService）

**具体步骤：**
1. 新增 `DataService` 类，实现 `registerSeriesData` 和 `getDataPointAtTime` 方法
2. 修改 `CanvasSyncManager`，注入 `DataService` 实例
3. 修改 `_crosshairHandler`，使用 `DataService.getDataPointAtTime` 查找目标 chart 的数据点
4. 使用查找到的数据点的 price/value 调用 `setCrosshairPosition`
5. 在 `ChartSyncContext` 中创建 `DataService` 实例，提供给 `CanvasSyncManager`

**验收标准：**
- 鼠标在主图上移动，副图显示对应时间的 crosshair，价格正确（副图指标值）
- 鼠标在副图上移动，主图显示对应时间的 crosshair，价格正确（股票价格）
- 无价格量级不匹配的问题（如 MACD 的 -5 显示在主图上）

---

#### T05: 修复 TimeScale 同步 - 防抖和边界处理

**目标：** 修改 `CanvasSyncManager.timeScaleHandler`，添加防抖和边界处理

**涉及文件：**
- `backend/web/frontend/src/features/kline/core/CanvasSyncManager.ts`（修改）

**具体步骤：**
1. 在 `CanvasSyncManager` 中添加 `_timeScaleDebounceTimer` 属性
2. 修改 `_timeScaleHandler`，添加防抖逻辑（延迟 50ms）
3. 在同步前检查目标 chart 的数据范围，调整 `logicalRange` 避免超出边界
4. 使用 `try-catch` 包裹 `setVisibleLogicalRange` 调用

**验收标准：**
- 缩放操作流畅无卡顿
- 主副图时间轴始终保持对齐
- 无 console 错误信息（如因范围无效导致的报错）

---

#### T06: 新增 DataService - 数据点查找服务

**目标：** 实现 `DataService` 类，提供高效的数据点查找功能

**涉及文件：**
- `backend/web/frontend/src/features/kline/core/DataService.ts`（新增）

**具体步骤：**
1. 实现 `DataService` 类
2. 实现 `registerSeriesData` 方法，缓存 series 数据
3. 实现 `getDataPointAtTime` 方法，使用二分查找提高性能
4. 实现 `clearCache` 方法，用于清理缓存
5. 编写单元测试，验证二分查找的正确性

**验收标准：**
- `getDataPointAtTime` 能正确查找时间点对应的数据项
- 查找性能高效（1000条数据 < 1ms）
- 边界情况处理正确（时间点不存在、数据为空等）

---

#### T07: 集成测试 - 主副图联动功能

**目标：** 进行全面集成测试，确保主副图联动功能正常工作

**涉及文件：**
- 所有修改后的文件
- 可能需要新增测试文件

**具体步骤：**
1. 测试数据展示：所有8个周期数据都能正常显示
2. 测试联动缩放：主图缩放副图同步，副图缩放主图同步
3. 测试联动十字光标：主图移动鼠标副图显示，副图移动鼠标主图显示
4. 测试性能：1000条数据渲染时间 < 500ms
5. 测试内存泄漏：重复切换指标，内存不增长

**验收标准：**
- 所有功能测试通过
- 性能满足要求
- 无内存泄漏

---

## 6. 依赖包列表

### 6.1 现有依赖（无需新增）

- `lightweight-charts`: ^5.2.0（保持不变）
- `react`: ^18.2.0（保持不变）
- `typescript`: ^5.0.0（保持不变）
- `@mui/material`: ^5.14.0（保持不变）
- `zustand`: ^4.4.0（保持不变）

### 6.2 可能新增的依赖

**无需新增依赖包。** 所有功能都使用现有库或原生 JavaScript 实现。

---

## 7. 共享知识

### 7.1 跨文件约定

#### 7.1.1 时间格式约定

**所有时间在点对点传递时，统一使用 Unix 时间戳（秒级）。**

- **后端返回**: `time_key` 字段格式为 `string`：`"2025-01-01"`（日线）或 `"2025-01-01T10:30:00"`（分钟线，北京时间 UTC+8）
- **前端 Adapter 转换**: 在 `BaseAdapter.transform` 中，将 `time_key` 统一转换为 `number`（Unix 时间戳秒级）
- **Lightweight Charts 使用**: `time` 字段类型为 `UTCTimestamp`（即 `number`，Unix 时间戳秒级）
- **Crosshair 同步**: `param.time` 类型为 `number`（Unix 时间戳秒级）

**工具函数（已验证）：**
```typescript
// backend/web/frontend/src/utils/timeFormat.ts

/**
 * 将 time_key 转换为 Unix 时间戳（秒级）
 * 
 * @param timeKey - 时间字符串
 *   日线格式: "2025-01-01"
 *   分钟线格式: "2025-01-01T10:30:00" (北京时间 UTC+8)
 * @returns Unix 时间戳（秒级）
 */
export function timeKeyToTimestamp(timeKey: string): number {
    if (timeKey.includes('T')) {
        // 分钟线格式: "2025-01-01T10:30:00"
        // JavaScript Date 会将其解析为本地时间（在中国=UTC+8，正确）
        const date = new Date(timeKey);
        return Math.floor(date.getTime() / 1000);
    } else {
        // 日线格式: "2025-01-01"
        // JavaScript Date 会将其解析为 UTC midnight（正确）
        const date = new Date(timeKey);
        return Math.floor(date.getTime() / 1000);
    }
}

/**
 * 判断是否为日内数据（包含时间部分）
 */
export function isIntradayTimeKey(timeKey: string): boolean {
    return timeKey.includes('T');
}
```

**验证方式**：在浏览器控制台执行以下代码，确认时间解析正确：
```javascript
console.log(new Date("2025-01-01T10:30:00")); // 应该显示 2025-01-01 10:30:00 GMT+8 (中国时区)
console.log(new Date("2025-01-01")); // 应该显示 2025-01-01 00:00:00 GMT+8 (中国时区，但实际是UTC midnight)
```

#### 7.1.2 时区处理约定

**富途 API 返回的时间是北京时间（UTC+8），前端转换时 JavaScript 会自动处理时区。**

- **富途 API 返回格式**: `"2025-01-01 10:30:00"` (空格分隔，无时区信息)
- **后端转换格式**: `"2025-01-01T10:30:00"` (ISO格式，无时区信息)
- **前端解析**: `new Date("2025-01-01T10:30:00")` 在浏览器中会被解析为**本地时间**
  - 如果浏览器时区是 UTC+8 (中国)，则解析结果正确：`2025-01-01 10:30:00 UTC+8`
  - 如果浏览器时区是 UTC-5 (美国东部)，则解析结果错误：`2025-01-01 10:30:00 UTC-5`
- **解决方案**: 假设用户浏览器时区为 UTC+8 (中国用户)，或者后端返回时区信息

**当前实现（假设浏览器时区为 UTC+8）：**
```typescript
export function timeKeyToTimestamp(timeKey: string): number {
    if (timeKey.includes('T')) {
        // "2025-01-01T10:30:00" - 浏览器解析为本地时间
        // 假设浏览器时区 = UTC+8，则解析正确
        const date = new Date(timeKey);
        return Math.floor(date.getTime() / 1000);
    } else {
        // "2025-01-01" - 解析为 UTC midnight (正确)
        const date = new Date(timeKey);
        return Math.floor(date.getTime() / 1000);
    }
}
```

**更好的方案（不依赖浏览器时区）：**
- 后端在 `time_key` 中添加时区信息：`"2025-01-01T10:30:00+08:00"`
- 或者后端直接返回 Unix 时间戳（秒级）

**验证方式**：在浏览器控制台执行：
```javascript
// 在中国（UTC+8）浏览器中：
const d1 = new Date("2025-01-01T10:30:00");
console.log(d1.toString()); // "2025-01-01 10:30:00 GMT+8" (正确)

// 如果显示 "2025-01-01 02:30:00 GMT+0"，说明浏览器在 UTC 时区，需要修改代码
```

#### 7.1.3 Series 数据注册约定

**所有 series 在创建数据后，必须注册到 `DataService`，以便 crosshair 同步时查找数据点。**

- **注册时机**: 在 `IndicatorSubPanel` 的 "更新数据" effect 中，创建 series 后立即注册
- **注册格式**: `dataService.registerSeriesData('{panelId}-{seriesId}', data)`
- **查找时机**: 在 `CanvasSyncManager._crosshairHandler` 中，同步前查找数据点

**示例：**
```typescript
// IndicatorSubPanel - Effect 2: 更新数据
const lineData = line.data.map(p => ({
    time: timeKeyToTimestamp(p.time_key),
    value: p.value
}));
const lineSeries = chart.addSeries(LineSeries, { /* config */ });
lineSeries.setData(lineData);
seriesRef.current.set(line.id, lineSeries);

// 注册数据到 DataService
dataService.registerSeriesData(`${panelId}-${line.id}`, lineData);
```

#### 7.1.4 Chart 实例生命周期约定

**Chart 实例应该在组件 mount 时创建，unmount 时销毁。数据更新时只更新 series 数据，不重建 chart。**

- **创建**: 在 `useEffect(() => { ... }, [panelId])` 中创建（依赖 `panelId`）
- **更新数据**: 在 `useEffect(() => { ... }, [result])` 中更新（依赖 `result`）
- **更新高度**: 在 `useEffect(() => { ... }, [height])` 中更新（依赖 `height`）
- **销毁**: 在创建 chart 的 effect 的 cleanup 函数中销毁

**禁止：**
- 禁止在 `result` 变化时销毁重建 chart
- 禁止在 `height` 变化销毁重建 chart（应该只调用 `chart.applyOptions({ height })`）

---

### 7.2 性能优化建议

#### 7.2.1 大数据量处理

**如果 1000 条数据导致性能问题，可以考虑以下优化：**

1. **虚拟化渲染**: Lightweight Charts 本身支持大数据量渲染，通常不需要额外优化
2. **数据分页**: 如果数据量超过 5000 条，可以考虑分页加载
3. **Web Worker**: 将指标计算放到 Web Worker 中，避免阻塞主线程

#### 7.2.2 防抖/节流

**需要防抖/节流的场景：**

1. **TimeScale 同步**: 已经添加防抖（50ms）
2. **Crosshair 同步**: 不需要防抖，但需要锁（`_crosshairSyncing`）避免循环同步
3. **Resize 监听**: 使用 `ResizeObserver`，浏览器会自动节流

---

### 7.3 错误处理约定

#### 7.3.1 Chart 操作错误处理

**所有 Chart 操作都应该用 `try-catch` 包裹，避免图表已销毁导致的报错。**

```typescript
try {
    entry.chart.setCrosshairPosition(price, time, entry.mainSeries);
} catch (e) {
    // 忽略错误（可能是 chart 已销毁）
    console.warn('setCrosshairPosition failed:', e);
}
```

#### 7.3.2 数据加载错误处理

**数据加载失败时，应该显示友好的错误提示，而不是"加载异常"。**

```typescript
if (data.length === 0) {
    return <Box>暂无数据</Box>;
}

if (error) {
    return (
        <Box>
            数据加载失败，请重试
            <Button onClick={retry}>重试</Button>
        </Box>
    );
}

if (loading) {
    return <Box>加载中...</Box>;
}
```

---

## 8. 待明确事项

### 8.1 ✅ 时区处理细节 - 已明确

**已确认：**
- 富途 API 返回格式：`"2025-01-01 10:30:00"` (空格分隔，无时区)
- 后端转换格式：`"2025-01-01T10:30:00"` (ISO格式，无时区)
- 前端解析：`new Date("2025-01-01T10:30:00")` 在浏览器中解析为**本地时间**
  - 中国浏览器 (UTC+8)：解析正确 `2025-01-01 10:30:00 UTC+8` ✅
  - 美国浏览器 (UTC-5)：解析错误 `2025-01-01 10:30:00 UTC-5` ❌

**待决定：**
- 方案A：假设用户浏览器时区为 UTC+8 (中国用户) - 当前方案
- 方案B：后端返回时区信息 `"2025-01-01T10:30:00+08:00"` - 更通用但需改后端
- 方案C：后端直接返回 Unix 时间戳（秒级）- 最简单但不直观

**建议：** 先使用方案A，如果发现时区问题再改方案B或C。

---

### 8.2 ✅ Lightweight Charts v5 的 setCrosshairPosition API 细节 - 已明确

**已确认（查看 `node_modules/lightweight-charts/dist/typings.d.ts`）：**
```typescript
setCrosshairPosition(price: number, horizontalPosition: HorzScaleItem, seriesApi: ISeriesApi<SeriesType, HorzScaleItem>): void;
```

**结论：**
- `price: number` - 必填，不能为 `undefined` 或 `null`
- `horizontalPosition: HorzScaleItem` - 时间（Unix 时间戳秒级）
- `seriesApi: ISeriesApi` - 目标 series

**这意味着设计方案（为每个目标 chart 查找对应时间的数据点，使用正确的 price）是正确的。**

---

### 8.3 副图数据长度不一致的处理 - 待验证

**问题：** 主图有 1000 条数据，副图指标只有 500 条（因为前面 500 条数据不够计算指标），如何处理？

**当前方案：** 在 `CanvasSyncManager._adjustLogicalRange` 中调整范围，避免超出目标 chart 的数据边界。

**需要明确：**
- 调整范围后，用户看到的图表时间轴会对齐吗？
- 还是会出现主图显示 1000-2000，副图显示 500-1500 的情况？

**建议：** 实现后手动测试，观察实际效果。如果时间轴不对齐，可能需要更复杂的逻辑（如基于时间而非索引的同步）。

---

### 8.4 多副图场景的性能

**问题：** 如果有 5 个副图（MACD、RSI、KDJ、VOLUME、OBV），crosshair 同步时需要查找 5 次数据点，会影响性能吗？

**当前方案：** `DataService.getDataPointAtTime` 使用二分查找，1000 条数据约 10 次比较，5 个副图就是 50 次比较，性能影响可以忽略。

**需要明确：**
- 实际测试时，是否有性能问题？
- 如果有的话，可以考虑缓存查找结果（但会增加复杂度）。

---

### 8.5 现有代码的回归测试

**问题：** 修改了 `BaseAdapter.transform` 和 `CanvasSyncManager`，是否会影响现有功能（如日线数据的显示、VOLUME 指标的显示等）？

**需要明确：**
- 需要回归测试哪些功能？
- 是否有自动化测试可以运行？

**建议：** 在 T07（集成测试）中，除了测试新功能，也要测试现有功能的回归。

---

## 9. 附录：关键代码片段

### 9.1 timeKeyToTimestamp 完整实现

```typescript
// backend/web/frontend/src/utils/timeFormat.ts

/**
 * 将 time_key 转换为 Unix 时间戳（秒级）
 * 
 * @param timeKey - 时间字符串或时间戳
 *   字符串格式: "2025-01-01" (日线) 或 "2025-01-01T10:30:00" (分钟线)
 *   数字格式: Unix 时间戳（秒级）
 * @returns Unix 时间戳（秒级）
 * 
 * @example
 * timeKeyToTimestamp("2025-01-01") // => 1735689600 (2025-01-01 00:00:00 UTC)
 * timeKeyToTimestamp("2025-01-01T10:30:00") // => 1735702200 (2025-01-01 02:30:00 UTC = 2025-01-01 10:30:00 +08:00)
 */
export function timeKeyToTimestamp(timeKey: string | number): number {
    if (typeof timeKey === 'number') {
        return timeKey; // 已经是时间戳
    }
    
    // 处理字符串格式
    if (timeKey.includes('T')) {
        // 分钟线格式: "2025-01-01T10:30:00" (北京时间 UTC+8）
        // JavaScript Date 构造函数会将其解析为本地时间（可能是 UTC 或其他时区）
        // 所以需要手动解析并调整时区
        
        // 方法1：直接替换 'T' 为 ' '，然后按 UTC 解析
        const utcString = timeKey.replace('T', ' ') + '+08:00';
        const date = new Date(utcString);
        return Math.floor(date.getTime() / 1000);
    } else {
        // 日线格式: "2025-01-01"
        // JavaScript Date 会将其解析为 UTC 时间的 00:00:00
        const date = new Date(timeKey);
        return Math.floor(date.getTime() / 1000);
    }
}

/**
 * 判断是否为日内数据（包含时间部分）
 */
export function isIntradayTimeKey(timeKey: string): boolean {
    return timeKey.length > 10 && timeKey.includes('T');
}

/**
 * 将 Unix 时间戳（秒级）转换回 time_key 字符串（用于日志或显示）
 */
export function timestampToTimeKey(timestamp: number, isIntraday: boolean = false): string {
    const date = new Date(timestamp * 1000);
    
    if (isIntraday) {
        // 格式: "2025-01-01T10:30:00"
        return date.toISOString().replace('Z', '').replace('.000', '');
    } else {
        // 格式: "2025-01-01"
        return date.toISOString().split('T')[0];
    }
}
```

### 9.2 DataService 完整实现

```typescript
// backend/web/frontend/src/features/kline/core/DataService.ts

/**
 * DataService - 管理 series 数据，提供高效的数据点查找功能
 * 
 * 用于在 crosshair 同步时，根据时间查找对应的数据点。
 */
export class DataService {
    private _seriesDataCache: Map<string, object[]> = new Map();
    
    /**
     * 注册 series 数据
     * @param seriesId - series 标识符（如 'main', 'sub-macd-histogram'）
     * @param data - series 数据数组（已按时间排序）
     */
    registerSeriesData(seriesId: string, data: object[]): void {
        this._seriesDataCache.set(seriesId, data);
    }
    
    /**
     * 查找指定时间在 series 数据中对应的数据点
     * @param seriesId - series 标识符
     * @param time - 时间点（Unix 时间戳秒级）
     * @returns 数据项或 null（如果未找到）
     */
    getDataPointAtTime(seriesId: string, time: number): object | null {
        const data = this._seriesDataCache.get(seriesId);
        if (!data || data.length === 0) {
            return null;
        }
        
        // 二分查找
        let left = 0;
        let right = data.length - 1;
        
        while (left <= right) {
            const mid = Math.floor((left + right) / 2);
            const midTime = this._extractTime(data[mid]);
            
            if (midTime === time) {
                return data[mid];
            } else if (midTime < time) {
                left = mid + 1;
            } else {
                right = mid - 1;
            }
        }
        
        // 未找到精确匹配，返回最接近的（可选）
        // 这里返回 null，让调用方决定如何处理
        return null;
    }
    
    /**
     * 清除所有缓存
     */
    clearCache(): void {
        this._seriesDataCache.clear();
    }
    
    /**
     * 清除指定 series 的缓存
     */
    clearSeriesCache(seriesId: string): void {
        this._seriesDataCache.delete(seriesId);
    }
    
    /**
     * 从数据项中提取时间
     */
    private _extractTime(dataPoint: object): number {
        if ('time' in dataPoint && typeof dataPoint.time === 'number') {
            return dataPoint.time;
        }
        return 0;
    }
}
```

---

**文档版本**: v1.0  
**创建日期**: 2025-01-XX  
**创建人**: 高见远 (Gao) - 架构师  
**审核人**: 待定  
**下次评审**: 待定
