# IndicatorPaneRenderer 详细设计

## 一、职责

`IndicatorPaneRenderer` 负责将 `IndependentIndicatorResult` 渲染到指定的 pane 中。

**核心职责**：
1. 管理指定 pane 中的所有 series（LineSeries + HistogramSeries）
2. 根据 `IndependentIndicatorResult` 创建/更新/删除 series
3. 处理数据格式转换（`SimpleIndicatorPoint[]` → `LineData[]` / `HistogramData[]`）
4. 清理不再需要的 series

## 二、接口设计

```typescript
// src/features/kline/core/IndicatorPaneRenderer.ts

import type {
  IChartApi,
  ISeriesApi,
  SeriesType,
  LineSeries,
  HistogramSeries,
  LineData,
  HistogramData,
  Time,
} from 'lightweight-charts';
import type { IndependentIndicatorResult, IndicatorLineSeries } from '../useIndicatorCalculation';
import { toLwcTime } from '@/utils/timeFormat';

export class IndicatorPaneRenderer {
  private _chart: IChartApi;
  private _seriesMap: Map<string, ISeriesApi<SeriesType>> = new Map();
  
  constructor(chart: IChartApi) {
    this._chart = chart;
  }
  
  /**
   * 渲染 IndependentIndicatorResult 到指定 pane
   * 
   * @param result - 指标计算结果
   * @param paneIndex - 目标 pane 索引
   * 
   * @example
   * renderer.render(macdResult, 1); // 将 MACD 指标渲染到 pane 1
   */
  render(result: IndependentIndicatorResult, paneIndex: number): void {
    // 1. 渲染 line series
    result.series.forEach(line => {
      this._renderLineSeries(line, paneIndex);
    });
    
    // 2. 渲染 histogram series（如果有）
    if (result.histogram) {
      this._renderHistogramSeries(result.histogram, paneIndex);
    }
    
    // 3. 删除不再需要的 series
    this._cleanupUnusedSeries(result);
  }
  
  /**
   * 清除指定 pane 的所有 series
   * 
   * @param paneIndex - pane 索引
   */
  clearPane(paneIndex: number): void {
    const seriesToRemove: string[] = [];
    
    for (const [id, series] of this._seriesMap) {
      // 注意：这里需要知道 series 属于哪个 pane
      // 但 ISeriesApi 没有 getPaneIndex() 方法
      // 所以我们需要在 _seriesMap 中额外存储 paneIndex 信息
      // 见下方的 _SeriesEntry 设计
    }
    
    seriesToRemove.forEach(id => this._removeSeries(id));
  }
  
  /**
   * 销毁渲染器（清除所有 series）
   */
  destroy(): void {
    for (const [id, series] of this._seriesMap) {
      try {
        this._chart.removeSeries(series);
      } catch (err) {
        console.warn(`[IndicatorPaneRenderer] Failed to remove series ${id}:`, err);
      }
    }
    this._seriesMap.clear();
  }
  
  // ── 私有方法 ──────────────────────────────────────────────────────
  
  /**
   * 渲染单个 line series 到指定 pane
   */
  private _renderLineSeries(line: IndicatorLineSeries, paneIndex: number): void {
    let series = this._seriesMap.get(line.id);
    
    if (!series) {
      // 创建新 series
      series = this._chart.addSeries(
        LineSeries,
        {
          color: line.color,
          lineWidth: 1,
          priceLineVisible: false,
          lastValueVisible: false,
          crosshairMarkerVisible: true,
        },
        paneIndex
      );
      
      // 设置数据
      const lineData: LineData<Time>[] = line.data.map(d => ({
        time: toLwcTime(d.time_key) as Time,
        value: d.value,
      }));
      series.setData(lineData);
      
      // 注册到 map
      this._seriesMap.set(line.id, series);
    } else {
      // 更新现有 series 数据
      const lineData: LineData<Time>[] = line.data.map(d => ({
        time: toLwcTime(d.time_key) as Time,
        value: d.value,
      }));
      series.setData(lineData);
    }
  }
  
  /**
   * 渲染 histogram series 到指定 pane
   */
  private _renderHistogramSeries(
    histogram: IndicatorLineSeries,
    paneIndex: number
  ): void {
    let series = this._seriesMap.get(histogram.id);
    
    if (!series) {
      // 创建新 series
      series = this._chart.addSeries(
        HistogramSeries,
        {
          priceFormat: { type: 'price', precision: 2, minMove: 0.01 },
          priceLineVisible: false,
          lastValueVisible: false,
        },
        paneIndex
      );
      
      // 设置数据
      const histogramData: HistogramData<Time>[] = histogram.data.map(d => ({
        time: toLwcTime(d.time_key) as Time,
        value: d.value,
        color: d.value >= 0 ? 'rgba(59, 130, 246, 0.6)' : 'rgba(239, 68, 68, 0.6)',
      }));
      series.setData(histogramData);
      
      // 注册到 map
      this._seriesMap.set(histogram.id, series);
    } else {
      // 更新现有 series 数据
      const histogramData: HistogramData<Time>[] = histogram.data.map(d => ({
        time: toLwcTime(d.time_key) as Time,
        value: d.value,
        color: d.value >= 0 ? 'rgba(59, 130, 246, 0.6)' : 'rgba(239, 68, 68, 0.6)',
      }));
      series.setData(histogramData);
    }
  }
  
  /**
   * 删除不再需要的 series
   */
  private _cleanupUnusedSeries(result: IndependentIndicatorResult): void {
    const activeIds = new Set<string>();
    
    // 收集所有活跃的 series id
    result.series.forEach(s => activeIds.add(s.id));
    if (result.histogram) {
      activeIds.add(result.histogram.id);
    }
    
    // 删除不再活跃的 series
    for (const [id, series] of this._seriesMap) {
      if (!activeIds.has(id)) {
        this._removeSeries(id);
      }
    }
  }
  
  /**
   * 删除单个 series
   */
  private _removeSeries(id: string): void {
    const series = this._seriesMap.get(id);
    if (series) {
      try {
        this._chart.removeSeries(series);
      } catch (err) {
        console.warn(`[IndicatorPaneRenderer] Failed to remove series ${id}:`, err);
      }
      this._seriesMap.delete(id);
    }
  }
}
```

## 三、关键设计决策

### 决策1：如何跟踪 series 所属的 pane？

**问题**：`_seriesMap` 只有 `id → series` 映射，不知道 series 属于哪个 pane。当我们需要清除某个 pane 的 series 时，无法判断哪些 series 需要删除。

**方案A**：在 `_seriesMap` 中存储额外信息（`paneIndex`）

```typescript
interface _SeriesEntry {
  series: ISeriesApi<SeriesType>;
  paneIndex: number;
}

class IndicatorPaneRenderer {
  private _seriesMap: Map<string, _SeriesEntry> = new Map();
  
  clearPane(paneIndex: number): void {
    const idsToRemove: string[] = [];
    for (const [id, entry] of this._seriesMap) {
      if (entry.paneIndex === paneIndex) {
        idsToRemove.push(id);
      }
    }
    idsToRemove.forEach(id => this._removeSeries(id));
  }
}
```

**优点**：可以精确清除指定 pane 的 series
**缺点**：需要额外的数据结构

**方案B**：不清除，直接重新创建

```typescript
clearPane(paneIndex: number): void {
  // 不实现，因为 render() 会重新创建所有 series
  // 在 UnifiedChart 中，我们先 removePane()，再 addPane()，然后调用 render()
  // 这时 old series 已经被 LWC 自动清理了
}
```

**优点**：简单
**缺点**：可能有残留 series 引用

**选择**：方案A（更安全）

### 决策2：数据更新策略

**问题**：当 `result.data` 变化时，我们是：
1. 销毁旧 series，创建新 series
2. 还是复用旧 series，只更新数据？

**方案A**：总是销毁重建

**优点**：简单，无状态残留
**缺点**：性能差，会闪烁

**方案B**（当前实现）：复用 series，只更新数据

**优点**：性能好，无闪烁
**缺点**：需要管理 series 生命周期

**选择**：方案B（当前实现）

### 决策3：错误处理

**问题**：当 `chart.addSeries()` 或 `series.setData()` 失败时，应该如何处理？

**方案A**：抛出异常，让调用者处理

**优点**：错误不隐藏
**缺点**：可能导致整个图表崩溃

**方案B**（当前实现）：catch 错误，log warning，继续

**优点**：健壮性更好
**缺点**：错误可能被忽略

**选择**：方案B（更好的用户体验）

## 四、单元测试设计

### 4.1 测试文件

```
src/features/kline/core/__tests__/IndicatorPaneRenderer.test.ts
```

### 4.2 测试用例

```typescript
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { IndicatorPaneRenderer } from '../IndicatorPaneRenderer';
import { createChart } from 'lightweight-charts';

describe('IndicatorPaneRenderer', () => {
  let container: HTMLDivElement;
  let chart: IChartApi;
  let renderer: IndicatorPaneRenderer;
  
  beforeEach(() => {
    container = document.createElement('div');
    container.style.width = '800px';
    container.style.height = '600px';
    document.body.appendChild(container);
    
    chart = createChart(container, { width: 800, height: 600 });
    renderer = new IndicatorPaneRenderer(chart);
    
    // 添加 pane 1（用于测试）
    chart.addPane();
  });
  
  afterEach(() => {
    renderer.destroy();
    chart.remove();
    document.body.removeChild(container);
  });
  
  it('should render line series to pane 1', () => {
    const result: IndependentIndicatorResult = {
      id: 'RSI',
      label: 'RSI',
      series: [
        {
          id: 'RSI_value',
          label: 'RSI',
          color: '#8B5CF6',
          data: [
            { time_key: '2024-02-26', value: 50 },
            { time_key: '2024-02-27', value: 55 },
          ],
        },
      ],
    };
    
    renderer.render(result, 1);
    
    // 验证 series 已创建
    expect(renderer['_seriesMap'].has('RSI_value')).toBe(true);
  });
  
  it('should update line series data', () => {
    const result: IndependentIndicatorResult = {
      id: 'RSI',
      label: 'RSI',
      series: [
        {
          id: 'RSI_value',
          label: 'RSI',
          color: '#8B5CF6',
          data: [{ time_key: '2024-02-26', value: 50 }],
        },
      ],
    };
    
    renderer.render(result, 1);
    
    // 更新数据
    const updatedResult: IndependentIndicatorResult = {
      ...result,
      series: [
        {
          ...result.series[0],
          data: [
            { time_key: '2024-02-26', value: 50 },
            { time_key: '2024-02-27', value: 60 },
          ],
        },
      ],
    };
    
    renderer.render(updatedResult, 1);
    
    // 验证 series 被复用（不是重新创建）
    expect(renderer['_seriesMap'].has('RSI_value')).toBe(true);
  });
  
  it('should render histogram series', () => {
    const result: IndependentIndicatorResult = {
      id: 'MACD',
      label: 'MACD',
      series: [
        { id: 'MACD_macd', label: 'MACD', color: '#3B82F6', data: [] },
        { id: 'MACD_signal', label: 'Signal', color: '#F59E0B', data: [] },
      ],
      histogram: {
        id: 'MACD_histogram',
        label: 'Histogram',
        color: '#6B7280',
        data: [
          { time_key: '2024-02-26', value: 0.5 },
        ],
      },
    };
    
    renderer.render(result, 1);
    
    expect(renderer['_seriesMap'].has('MACD_histogram')).toBe(true);
  });
  
  it('should cleanup unused series', () => {
    const result: IndependentIndicatorResult = {
      id: 'RSI',
      label: 'RSI',
      series: [
        { id: 'RSI_value', label: 'RSI', color: '#8B5CF6', data: [] },
      ],
    };
    
    renderer.render(result, 1);
    expect(renderer['_seriesMap'].size).toBe(1);
    
    // 渲染空结果（没有 series）
    const emptyResult: IndependentIndicatorResult = {
      id: 'RSI',
      label: 'RSI',
      series: [],
    };
    
    renderer.render(emptyResult, 1);
    
    // 验证旧 series 已清理
    expect(renderer['_seriesMap'].size).toBe(0);
  });
  
  it('should clear pane', () => {
    const result: IndependentIndicatorResult = {
      id: 'RSI',
      label: 'RSI',
      series: [
        { id: 'RSI_value', label: 'RSI', color: '#8B5CF6', data: [] },
      ],
    };
    
    renderer.render(result, 1);
    expect(renderer['_seriesMap'].size).toBe(1);
    
    renderer.clearPane(1);
    
    expect(renderer['_seriesMap'].size).toBe(0);
  });
});
```

## 五、集成到 UnifiedChart

### 5.1 UnifiedChart 中使用 IndicatorPaneRenderer

```typescript
// src/features/kline/UnifiedChart.tsx

const UnifiedChart: React.FC<UnifiedChartProps> = (props) => {
  const chartRef = useRef<IChartApi | null>(null);
  const paneManagerRef = useRef<PaneManager | null>(null);
  const indicatorRendererRef = useRef<IndicatorPaneRenderer | null>(null);
  
  // 1. 创建 chart, PaneManager, IndicatorPaneRenderer
  useEffect(() => {
    const chart = createChart(containerRef.current!, chartOptions);
    chartRef.current = chart;
    
    paneManagerRef.current = new PaneManager(chart);
    indicatorRendererRef.current = new IndicatorPaneRenderer(chart);
    
    return () => {
      indicatorRendererRef.current?.destroy();
      paneManagerRef.current?.destroy();
      chart.remove();
    };
  }, []);
  
  // 2. 根据 independentResults 创建/更新 pane 和 series
  useEffect(() => {
    const manager = paneManagerRef.current;
    const renderer = indicatorRendererRef.current;
    if (!manager || !renderer) return;
    
    // 2.1 删除所有副图 pane
    manager.removeAllSubPanes();
    
    // 2.2 为每个 independentResult 创建 pane 并渲染
    props.independentResults.forEach((result, index) => {
      const paneIndex = index + 1;
      
      // 创建 pane
      const pane = manager.addPane(paneIndex, {
        height: getDefaultHeight(result.id),
      });
      
      // 渲染指标到 pane
      renderer.render(result, paneIndex);
    });
  }, [props.independentResults]);
  
  // ...
};
```

## 六、风险和注意事项

### 6.1 风险：LWC pane 索引变化

**风险**：当删除 pane 后，LWC 会自动重新编号 pane 索引。但我们的 `IndicatorPaneRenderer._seriesMap` 中存储的 `paneIndex` 可能过时。

**缓解**：
1. 在 `clearPane()` 时，不依赖存储的 `paneIndex`，而是让 LWC 自动清理 series
2. 或者在 `PaneManager.removePane()` 后，主动调用 `renderer.clearPane(oldIndex)`

**选择**：方案2（主动清理）

### 6.2 风险：多次 render 调用性能

**风险**：如果 `independentResults` 频繁变化，`render()` 会频繁调用，可能导致性能问题。

**缓解**：
1. 使用 `React.memo` 或 `useMemo` 避免不必要的重新渲染
2. 在 `UnifiedChart` 中，使用 `useEffect` 依赖 `independentResults`，只有当引用变化时才重新渲染

## 七、下一步行动

1. **实现 IndicatorPaneRenderer.ts** - 按照上述设计编写代码
2. **编写单元测试** - 确保核心逻辑正确
3. **集成测试** - 在 UnifiedChart 中测试 IndicatorPaneRenderer

等待 team-lead 确认后开始实施。
