# 新架构设计：单图表多面板（LWC v5 Pane原生联动）

## 一、当前架构问题分析

### 当前架构（错误）
```
KLineView.tsx
├── ChartSyncProvider (同步上下文)
└── Box ( flexDirection: 'column' )
    ├── KLineChart.tsx (主图)
    │   └── createChart() → chart实例A
    │       ├── pane 0: K线 + 成交量(内嵌)
    │       └── crosshair事件 → CanvasSyncManager
    │
    └── SubChart.tsx (副图)
        └── createChart() → chart实例B
            ├── pane 0: MACD/RSI指标
            └── crosshair事件 → CanvasSyncManager
```

**问题**：
1. **多个独立chart实例** - 每个都有独立的crosshair、timeScale、事件系统
2. **手动同步复杂** - CanvasSyncManager需要监听所有chart的事件，然后手动调用`setCrosshairPosition`/`setVisibleLogicalRange`
3. **同步延迟/竞态** - 跨chart同步有50ms延迟，且可能丢失事件
4. **副图可独立交互** - 即使`handleScroll: false`，timeScale仍可独立缩放
5. **代码复杂** - CanvasSyncManager有200+行，且有多处已知bug

---

## 二、新架构设计（正确）

### 新架构：单图表多面板
```
KLineView.tsx
└── UnifiedChart.tsx (统一图表组件)
    └── createChart() → 单个chart实例
        ├── pane 0: K线 (主图)
        │   ├── Candlestick/Line/Area系列 (主力)
        │   ├── Volume (Histogram, priceScaleId: 'volume')
        │   ├── Overlay Indicators (MA/EMA/BOLL等, 叠加在主图)
        │   └── Overlay Stocks (叠加股票比较线)
        │
        ├── pane 1: MACD (副图指标)
        │   ├── MACD Line (LineSeries)
        │   ├── Signal Line (LineSeries)
        │   └── Histogram (HistogramSeries)
        │
        ├── pane 2: RSI (副图指标)
        │   └── RSI Line (LineSeries)
        │
        └── pane N: 其他独立指标...
```

**优势**：
1. **原生联动** - LWC v5原生支持多面板，crosshair和timeScale自动联动
2. **零延迟** - 不需要手动同步，没有延迟和竞态
3. **代码简化** - 删除CanvasSyncManager（200+行），删除SubChart.tsx（300行）
4. **性能更好** - 单个chart实例，内存占用更少

---

## 三、新文件结构

### 保留的文件
```
src/features/kline/
├── KLineView.tsx              # 修改：使用UnifiedChart替代KLineChart+SubChart
├── KLineChart.tsx             # 重构：改为UnifiedChart（原KLineChart逻辑迁移至此）
├── useIndicatorCalculation.ts  # 保留：指标计算逻辑不变
├── components/
│   ├── OHLCVBar.tsx          # 保留：显示crosshair数据的组件
│   └── CrosshairTooltip.tsx   # 保留：crosshair tooltip组件
├── adapters/                  # 保留：图表类型适配器
│   ├── ChartTypeRegistry.ts
│   └── ... (10个适配器)
├── markets/                   # 保留：市场配置
│   └── MarketRegistry.ts
└── types/
    └── kline.ts              # 保留：类型定义
```

### 新增/重构的文件
```
src/features/kline/
├── UnifiedChart.tsx           # 新增：统一图表组件（核心）
│   ├── 创建单个chart实例
│   ├── 管理多个pane (pane 0 = 主图, pane 1+ = 副图)
│   ├── 处理crosshair事件（查询所有pane数据）
│   └── 计算visibleRange
│
├── core/
│   ├── PaneManager.ts        # 新增：管理pane的创建/删除/排序
│   └── IndicatorPaneRenderer.ts # 新增：渲染独立指标到指定pane
│
└── hooks/
    └── usePaneManager.ts     # 新增：PaneManager的React hook包装
```

### 删除的文件
```
src/features/kline/
├── SubChart.tsx              # 删除：不再需要独立图表实例
└── core/
    └── CanvasSyncManager.ts  # 删除：不再需要手动同步
```

---

## 四、核心组件设计

### 1. UnifiedChart.tsx（统一图表组件）

**职责**：
- 创建并管理单个`IChartApi`实例
- 根据`independentResults`创建/更新pane
- 管理所有series（主图+副图）
- 处理crosshair移动事件
- 计算visibleRange并通知父组件

**接口设计**：
```typescript
interface UnifiedChartProps {
  data: KLineDataPoint[];                    // K线数据
  chartType?: ChartTypeVariant;               // 图表类型
  showVolume?: boolean;                      // 是否显示成交量
  overlayLines?: IndicatorLineSeries[];       // 叠加指标（主图）
  independentResults?: IndependentIndicatorResult[]; // 独立指标（副图）
  markers?: TradeMarker[];                   // 交易标记
  overlayStocks?: OverlayStockRenderData[];  // 叠加股票
  onCrosshairUpdate?: (data: CrosshairDataPoint | null) => void;
  onChartReady?: (chart: IChartApi) => void;
}
```

**核心逻辑**：
```typescript
const UnifiedChart: React.FC<UnifiedChartProps> = (props) => {
  const chartRef = useRef<IChartApi | null>(null);
  const mainSeriesRef = useRef<ISeriesApi<SeriesType> | null>(null);
  const paneManagerRef = useRef<PaneManager | null>(null);
  
  // 1. 创建chart实例（单次）
  useEffect(() => {
    const chart = createChart(container, options);
    chartRef.current = chart;
    
    // 创建PaneManager
    paneManagerRef.current = new PaneManager(chart);
    
    return () => {
      chart.remove();
      paneManagerRef.current?.destroy();
    };
  }, []);
  
  // 2. 创建/更新主图series (pane 0)
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    
    // 创建/更新K线系列
    const series = adapter.createSeries(chart, transformedData);
    mainSeriesRef.current = series;
    
    // 创建/更新成交量系列 (pane 0, priceScaleId: 'volume')
    if (showVolume) {
      const volSeries = chart.addSeries(HistogramSeries, {
        priceFormat: { type: 'volume' },
        priceScaleId: 'volume',
      }, 0); // paneIndex = 0
    }
    
    // 创建/更新叠加指标系列 (pane 0)
    overlayLines.forEach(line => {
      const series = chart.addSeries(LineSeries, lineOptions, 0);
    });
  }, [chartReady, chartType, showVolume, overlayLines]);
  
  // 3. 创建/更新副图pane和series
  useEffect(() => {
    const chart = chartRef.current;
    const paneManager = paneManagerRef.current;
    if (!chart || !paneManager) return;
    
    // 清除现有副图pane (保留pane 0)
    paneManager.removeAllPanesExcept(0);
    
    // 为每个independentResult创建pane
    independentResults.forEach((result, index) => {
      const paneIndex = index + 1; // pane 1, 2, 3...
      
      // 创建pane
      paneManager.addPane(paneIndex);
      
      // 添加series到pane
      result.series.forEach(line => {
        chart.addSeries(LineSeries, lineOptions, paneIndex);
      });
      
      // 添加histogram到pane
      if (result.histogram) {
        chart.addSeries(HistogramSeries, histOptions, paneIndex);
      }
    });
  }, [independentResults]);
  
  // 4. 处理crosshair移动
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    
    const handleCrosshairMove = (param) => {
      if (param.time) {
        const timeStr = normalizeTimeToString(param.time);
        const point = findDataPoint(data, timeStr);
        
        if (point) {
          // 查询所有指标值（主图+副图）
          const indicators = collectAllIndicatorValues(
            overlayLines,
            independentResults,
            timeStr
          );
          
          onCrosshairUpdate?.({
            time_key: point.time_key,
            open: point.open,
            high: point.high,
            low: point.low,
            close: point.close,
            volume: point.volume,
            indicators,
            visibleRange: visibleRangeRef.current,
          });
        }
      }
    };
    
    chart.subscribeCrosshairMove(handleCrosshairMove);
    return () => chart.unsubscribeCrosshairMove(handleCrosshairMove);
  }, [data, overlayLines, independentResults]);
  
  // ... 其他effects
};
```

---

### 2. PaneManager.ts（管理pane的创建/删除/排序）

**职责**：
- 跟踪所有pane的状态
- 创建/删除pane
- 重新排序pane
- 调整pane高度

**接口设计**：
```typescript
class PaneManager {
  private _chart: IChartApi;
  private _panes: Map<number, IPaneApi<Time>> = new Map();
  
  constructor(chart: IChartApi) {
    this._chart = chart;
  }
  
  /**
   * 添加pane到指定索引
   */
  addPane(index: number): IPaneApi<Time> {
    const pane = this._chart.addPane();
    // 移动到指定index
    this._chart.swapPanes(this._chart.panes().length - 1, index);
    this._panes.set(index, pane);
    return pane;
  }
  
  /**
   * 删除指定pane（保留pane 0）
   */
  removePane(index: number): void {
    if (index === 0) return; // 不能删除主图pane
    this._chart.removePane(index);
    this._panes.delete(index);
    // 重新编号pane
    this._renumberPanes();
  }
  
  /**
   * 删除所有副图pane（保留pane 0）
   */
  removeAllPanesExcept(mainPaneIndex: number): void {
    const paneIndices = Array.from(this._panes.keys())
      .filter(i => i !== mainPaneIndex)
      .sort((a, b) => b - a); // 降序删除
    
    paneIndices.forEach(i => this.removePane(i));
  }
  
  /**
   * 调整pane高度
   */
  setPaneHeight(paneIndex: number, height: number): void {
    const pane = this._panes.get(paneIndex);
    if (pane) {
      pane.setHeight(height);
    }
  }
  
  /**
   * 销毁
   */
  destroy(): void {
    this._panes.clear();
  }
  
  private _renumberPanes(): void {
    // 重新编号逻辑...
  }
}
```

---

### 3. IndicatorPaneRenderer.ts（渲染独立指标到指定pane）

**职责**：
- 将`IndependentIndicatorResult`渲染到指定pane
- 管理series的创建/更新/删除

**接口设计**：
```typescript
class IndicatorPaneRenderer {
  private _chart: IChartApi;
  private _seriesMap: Map<string, ISeriesApi<SeriesType>> = new Map();
  
  constructor(chart: IChartApi) {
    this._chart = chart;
  }
  
  /**
   * 渲染独立指标到指定pane
   */
  render(result: IndependentIndicatorResult, paneIndex: number): void {
    // 1. 渲染line series
    result.series.forEach(line => {
      this._renderLineSeries(line, paneIndex);
    });
    
    // 2. 渲染histogram series
    if (result.histogram) {
      this._renderHistogramSeries(result.histogram, paneIndex);
    }
    
    // 3. 删除不再需要的series
    this._cleanupUnusedSeries(result);
  }
  
  private _renderLineSeries(line: IndicatorLineSeries, paneIndex: number): void {
    let series = this._seriesMap.get(line.id);
    
    if (!series) {
      // 创建新series
      series = this._chart.addSeries(LineSeries, {
        color: line.color,
        lineWidth: 1,
        priceLineVisible: false,
        lastValueVisible: false,
        crosshairMarkerVisible: true,
      }, paneIndex);
      series.setData(line.data.map(d => ({
        time: toLwcTime(d.time_key) as Time,
        value: d.value,
      })));
      this._seriesMap.set(line.id, series);
    } else {
      // 更新现有series数据
      series.setData(line.data.map(d => ({
        time: toLwcTime(d.time_key) as Time,
        value: d.value,
      })));
    }
  }
  
  private _renderHistogramSeries(
    histogram: IndicatorLineSeries,
    paneIndex: number
  ): void {
    // 类似_renderLineSeries的逻辑...
  }
  
  private _cleanupUnusedSeries(result: IndependentIndicatorResult): void {
    const activeIds = new Set<string>();
    result.series.forEach(s => activeIds.add(s.id));
    if (result.histogram) activeIds.add(result.histogram.id);
    
    for (const [id, series] of this._seriesMap) {
      if (!activeIds.has(id)) {
        this._chart.removeSeries(series);
        this._seriesMap.delete(id);
      }
    }
  }
  
  destroy(): void {
    this._seriesMap.forEach((series, id) => {
      try { this._chart.removeSeries(series); } catch {}
    });
    this._seriesMap.clear();
  }
}
```

---

## 五、迁移策略

### 阶段1：创建新组件（并行开发，不影响现有功能）
1. 创建`UnifiedChart.tsx` - 新统一图表组件
2. 创建`PaneManager.ts` - pane管理类
3. 创建`IndicatorPaneRenderer.ts` - 指标渲染器

### 阶段2：逐步替换（功能开关）
1. 在`KLineView.tsx`中添加功能开关（feature flag）
2. 开关打开时使用`UnifiedChart`，关闭时使用旧的`KLineChart`+`SubChart`
3. 测试新架构功能

### 阶段3：删除旧代码
1. 确认新架构稳定后，删除`KLineChart.tsx`（或重命名为`UnifiedChart`）
2. 删除`SubChart.tsx`
3. 删除`CanvasSyncManager.ts`
4. 删除`ChartSyncContext.tsx`和`ChartSyncProvider`

---

## 六、任务分解（T1-T5）

### T1: 创建PaneManager类 [P0]
**描述**：实现`PaneManager.ts`，管理pane的创建/删除/排序

**文件**：
- `src/features/kline/core/PaneManager.ts` (新增)

**依赖**：无

**验收标准**：
- `PaneManager`可以创建/删除pane
- `PaneManager`可以调整pane高度
- 单元测试覆盖核心方法

---

### T2: 创建IndicatorPaneRenderer类 [P0]
**描述**：实现`IndicatorPaneRenderer.ts`，渲染独立指标到指定pane

**文件**：
- `src/features/kline/core/IndicatorPaneRenderer.ts` (新增)

**依赖**：T1（需要理解pane索引）

**验收标准**：
- `IndicatorPaneRenderer`可以将`IndependentIndicatorResult`渲染到指定pane
- series数据更新正确
- 删除指标时清理series

---

### T3: 创建UnifiedChart组件 [P0]
**描述**：实现`UnifiedChart.tsx`，新的统一图表组件

**文件**：
- `src/features/kline/UnifiedChart.tsx` (新增，从KLineChart.tsx迁移逻辑)

**依赖**：T1, T2

**验收标准**：
- `UnifiedChart`创建单个chart实例
- 主图（K线+成交量+叠加指标）在pane 0
- 副图指标在pane 1, 2, 3...
- crosshair移动时正确查询所有指标值
- visibleRange计算正确

---

### T4: 修改KLineView使用UnifiedChart [P1]
**描述**：修改`KLineView.tsx`，使用新的`UnifiedChart`替代`KLineChart`+`SubChart`

**文件**：
- `src/features/kline/KLineView.tsx` (修改)

**依赖**：T3

**验收标准**：
- `KLineView`渲染`UnifiedChart`而不是`KLineChart`+`SubChart`
- 所有功能正常工作（指标、标记、叠加股票等）
- 没有regression

---

### T5: 清理旧代码 [P2]
**描述**：删除不再需要的旧代码

**文件**：
- `src/features/kline/KLineChart.tsx` (删除或重命名)
- `src/features/kline/SubChart.tsx` (删除)
- `src/features/kline/core/CanvasSyncManager.ts` (删除)
- `src/contexts/ChartSyncContext.tsx` (删除)

**依赖**：T4

**验收标准**：
- 所有旧代码已删除
- 没有broken imports
- 应用正常运行

---

## 七、风险和注意事项

### 风险1：LWC v5 Pane API兼容性
- **风险**：当前使用的是`lightweight-charts@^5.0.0`，需要确认`paneIndex`参数在`addSeries`中可用
- **缓解**：已通过文档确认API存在，但需要在实际代码中验证

### 风险2：从多chart到单chart的迁移复杂度
- **风险**：当前代码深度依赖多个chart实例，迁移可能引入regression
- **缓解**：使用feature flag逐步迁移，保留旧代码直到新架构稳定

### 风险3：性能指标变化
- **风险**：单chart多pane的性能可能不如多chart（所有series在一个chart中）
- **缓解**：LWC v5针对多pane优化过，应该性能更好。需要benchmark验证

---

## 八、时间估算

- T1 (PaneManager): 4小时
- T2 (IndicatorPaneRenderer): 4小时
- T3 (UnifiedChart): 8小时
- T4 (KLineView修改): 4小时
- T5 (清理): 2小时

**总计**: 22小时

---

## 九、下一步行动

请确认架构设计方案，然后我开始实施T1（创建PaneManager类）。

需要你提供的输入：
1. 确认新架构方向是否正确
2. 是否有我遗漏的考虑点
3. 是否需要调整任务优先级或分解

等待你的指示。
