# PaneManager 详细设计

## 一、IPaneApi 接口摘要

从 LWC v5 文档中获取的关键方法：

```typescript
interface IPaneApi<Time> {
  // 基础属性
  getHeight(): number;                    // 获取面板高度（像素）
  setHeight(height: number): void;        // 设置面板高度（像素）
  paneIndex(): number;                   // 获取面板索引（0 ~ N-1）
  moveTo(paneIndex: number): void;      // 移动面板到指定索引
  
  // 拉伸因子（控制面板相对大小）
  getStretchFactor(): number;            // 获取拉伸因子（默认1）
  setStretchFactor(stretchFactor: number): void;  // 设置拉伸因子
  
  // 空面板处理
  setPreserveEmptyPane(preserve: boolean): void;  // 是否保留空面板
  preserveEmptyPane(): boolean;          // 获取是否保留空面板
  
  // 内容访问
  getSeries(): ISeriesApi[];            // 获取面板上的所有系列
  getHTMLElement(): HTMLElement | null; // 获取面板DOM元素
  priceScale(priceScaleId: string): IPriceScaleApi; // 获取价格轴
  
  // 扩展能力
  addSeries<T>(...): ISeriesApi;       // 向面板添加系列
  addCustomSeries<T>(...): ISeriesApi;  // 向面板添加自定义系列
  attachPrimitive(primitive): void;      // 挂载自定义绘制原语
  detachPrimitive(primitive): void;       // 卸载自定义绘制原语
}
```

## 二、PaneManager 设计

### 2.1 职责

- 管理 chart 实例的所有 pane 生命周期
- 提供简单的 API 用于添加/删除/调整 pane
- 内部维护 paneIndex → IPaneApi 的映射
- 处理 pane 重新编号（删除 pane 后）

### 2.2 接口设计

```typescript
// src/features/kline/core/PaneManager.ts

import type { IChartApi, IPaneApi, Time } from 'lightweight-charts';

export class PaneManager {
  private _chart: IChartApi;
  private _panes: Map<number, IPaneApi<Time>> = new Map();
  
  constructor(chart: IChartApi) {
    this._chart = chart;
    // 初始化时注册 pane 0（主图）
    const panes = this._chart.panes();
    if (panes.length > 0) {
      this._panes.set(0, panes[0]!);
    }
  }
  
  /**
   * 添加新 pane 到指定索引位置
   * 
   * @param index - 目标索引（0 = 主图，不能删除）
   * @param options - 可选配置
   * @returns IPaneApi - 新创建的 pane API
   * 
   * @example
   * const pane = paneManager.addPane(1); // 在索引1创建新pane
   * pane.setHeight(150); // 设置高度150px
   */
  addPane(index: number, options?: { height?: number; stretchFactor?: number }): IPaneApi<Time> {
    if (index === 0) {
      throw new Error('[PaneManager] Cannot add pane at index 0 (main pane)');
    }
    
    // 1. 添加新 pane（LWC 会将其添加到末尾）
    const newPane = this._chart.addPane();
    const newPaneIndex = this._chart.panes().length - 1;
    
    // 2. 移动到目标索引
    if (newPaneIndex !== index) {
      this._chart.swapPanes(newPaneIndex, index);
    }
    
    // 3. 获取移动后的 pane 引用
    const updatedPanes = this._chart.panes();
    const targetPane = updatedPanes[index];
    
    if (!targetPane) {
      throw new Error(`[PaneManager] Failed to get pane at index ${index}`);
    }
    
    // 4. 应用选项
    if (options?.height) {
      targetPane.setHeight(options.height);
    }
    if (options?.stretchFactor) {
      targetPane.setStretchFactor(options.stretchFactor);
    }
    
    // 5. 注册到内部 map
    this._panes.set(index, targetPane);
    
    return targetPane;
  }
  
  /**
   * 删除指定索引的 pane
   * 
   * @param index - 要删除的 pane 索引（不能删除 0）
   * 
   * @example
   * paneManager.removePane(1); // 删除索引1的pane
   */
  removePane(index: number): void {
    if (index === 0) {
      console.warn('[PaneManager] Cannot remove main pane (index 0)');
      return;
    }
    
    if (!this._panes.has(index)) {
      console.warn(`[PaneManager] Pane ${index} does not exist`);
      return;
    }
    
    // 1. 删除 pane
    this._chart.removePane(index);
    this._panes.delete(index);
    
    // 2. 重新编号：将所有 > index 的 pane 索引减 1
    this._reindexPanes();
  }
  
  /**
   * 删除所有副图 pane（保留 index 0）
   * 
   * @example
   * paneManager.removeAllSubPanes(); // 删除所有副图pane
   */
  removeAllSubPanes(): void {
    const subPaneIndices = Array.from(this._panes.keys())
      .filter(i => i > 0)
      .sort((a, b) => b - a); // 降序删除（避免索引错乱）
    
    for (const index of subPaneIndices) {
      this.removePane(index);
    }
  }
  
  /**
   * 设置 pane 高度
   * 
   * @param index - pane 索引
   * @param height - 高度（像素）
   */
  setPaneHeight(index: number, height: number): void {
    const pane = this._panes.get(index);
    if (!pane) {
      console.warn(`[PaneManager] Pane ${index} not found`);
      return;
    }
    pane.setHeight(height);
  }
  
  /**
   * 设置 pane 拉伸因子
   * 
   * @param index - pane 索引
   * @param stretchFactor - 拉伸因子（默认1）
   */
  setPaneStretchFactor(index: number, stretchFactor: number): void {
    const pane = this._panes.get(index);
    if (!pane) {
      console.warn(`[PaneManager] Pane ${index} not found`);
      return;
    }
    pane.setStretchFactor(stretchFactor);
  }
  
  /**
   * 获取 pane API
   * 
   * @param index - pane 索引
   * @returns IPaneApi | undefined
   */
  getPane(index: number): IPaneApi<Time> | undefined {
    return this._panes.get(index);
  }
  
  /**
   * 获取所有 pane 索引
   */
  getPaneIndices(): number[] {
    return Array.from(this._panes.keys()).sort((a, b) => a - b);
  }
  
  /**
   * 销毁 PaneManager（清理内部状态）
   */
  destroy(): void {
    this._panes.clear();
  }
  
  // ── 私有方法 ──────────────────────────────────────────────────────
  
  /**
   * 重新编号 pane：将所有 > 某个索引的 pane 索引减 1
   * 
   * 删除 pane 后，LWC 会自动重新编号，但我们的内部 map 需要同步更新
   */
  private _reindexPanes(): void {
    const updatedPanes = this._chart.panes();
    const newPanesMap = new Map<number, IPaneApi<Time>>();
    
    // 保留 pane 0
    if (this._panes.has(0)) {
      newPanesMap.set(0, this._panes.get(0)!);
    } else if (updatedPanes.length > 0) {
      newPanesMap.set(0, updatedPanes[0]!);
    }
    
    // 重新映射 pane 1, 2, 3...
    for (let i = 1; i < updatedPanes.length; i++) {
      const oldIndex = this._findOldIndex(i);
      if (oldIndex !== -1 && this._panes.has(oldIndex)) {
        newPanesMap.set(i, this._panes.get(oldIndex)!);
      } else {
        newPanesMap.set(i, updatedPanes[i]!);
      }
    }
    
    this._panes = newPanesMap;
  }
  
  /**
   * 查找新的 pane 索引对应的旧索引
   */
  private _findOldIndex(newIndex: number): number {
    // 简化实现：假设删除后 LWC 的 pane 顺序保持不变
    // 实际情况可能更复杂，需要额外逻辑
    return newIndex;
  }
}
```

### 2.3 关键设计决策

#### 决策1：addPane 的实现策略

**问题**：LWC 的 `addPane()` 总是将新 pane 添加到末尾，但我们需要插入到指定索引。

**方案A**（当前实现）：
1. 调用 `addPane()` → pane 在末尾
2. 调用 `swapPanes(lastIndex, targetIndex)` → 移动到目标位置
3. 从 `chart.panes()` 重新获取引用

**优点**：简单直接
**缺点**：需要两次操作，可能有闪烁

**方案B**：
1. 调用 `addPane()` → pane 在末尾
2. 不移动，直接返回末尾的 pane
3. 由调用者决定是否移动

**优点**：更少操作
**缺点**：pane 位置不符合预期

**选择**：方案A（更符合直觉）

#### 决策2：删除 pane 后的重新编号

**问题**：删除 pane 后，LWC 会自动重新编号（例如删除 index=1，原来的 index=2 会变成 index=1）。但我们的内部 `_panes` map 还是旧的索引。

**方案A**（当前实现）：
在 `removePane()` 后调用 `_reindexPanes()` 手动更新内部 map。

**优点**：保持内部状态一致性
**缺点**：实现复杂，需要跟踪索引变化

**方案B**：
不维护内部 `_panes` map，每次都从 `chart.panes()` 获取最新状态。

**优点**：简单，无状态同步问题
**缺点**：每次访问都需要查询 LWC，可能有性能问题

**选择**：方案A（性能更好，且 LWC 操作不频繁）

#### 决策3：pane 高度管理

**问题**：LWC 支持两种高度管理方式：
1. `setHeight(height: number)` - 固定像素高度
2. `setStretchFactor(factor: number)` - 相对拉伸因子

**选择**：优先使用 `setHeight()`（固定像素），因为副图指标通常需要固定高度（如 MACD 150px，RSI 120px）。

## 三、单元测试设计

### 3.1 测试文件

```
src/features/kline/core/__tests__/PaneManager.test.ts
```

### 3.2 测试用例

```typescript
import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import { PaneManager } from '../PaneManager';
import { createChart } from 'lightweight-charts';

describe('PaneManager', () => {
  let container: HTMLDivElement;
  let chart: IChartApi;
  let manager: PaneManager;
  
  beforeEach(() => {
    container = document.createElement('div');
    container.style.width = '800px';
    container.style.height = '600px';
    document.body.appendChild(container);
    
    chart = createChart(container, { width: 800, height: 600 });
    manager = new PaneManager(chart);
  });
  
  afterEach(() => {
    manager.destroy();
    chart.remove();
    document.body.removeChild(container);
  });
  
  it('should initialize with pane 0', () => {
    expect(manager.getPaneIndices()).toEqual([0]);
    expect(manager.getPane(0)).toBeDefined();
  });
  
  it('should add pane at index 1', () => {
    const pane = manager.addPane(1, { height: 150 });
    
    expect(manager.getPaneIndices()).toEqual([0, 1]);
    expect(manager.getPane(1)).toBe(pane);
    expect(pane.getHeight()).toBe(150);
  });
  
  it('should remove pane at index 1', () => {
    manager.addPane(1, { height: 150 });
    manager.removePane(1);
    
    expect(manager.getPaneIndices()).toEqual([0]);
    expect(manager.getPane(1)).toBeUndefined();
  });
  
  it('should not remove pane 0', () => {
    expect(() => manager.removePane(0)).not.toThrow();
    expect(manager.getPaneIndices()).toEqual([0]);
  });
  
  it('should remove all sub panes', () => {
    manager.addPane(1, { height: 150 });
    manager.addPane(2, { height: 120 });
    manager.addPane(3, { height: 100 });
    
    manager.removeAllSubPanes();
    
    expect(manager.getPaneIndices()).toEqual([0]);
  });
  
  it('should set pane height', () => {
    manager.addPane(1, { height: 150 });
    manager.setPaneHeight(1, 200);
    
    expect(manager.getPane(1)?.getHeight()).toBe(200);
  });
  
  it('should reindex panes after removal', () => {
    manager.addPane(1);
    manager.addPane(2);
    manager.addPane(3);
    
    manager.removePane(2); // 删除中间的pane
    
    // 删除后，原来的pane 3应该变成pane 2
    expect(manager.getPaneIndices()).toEqual([0, 1, 2]);
    expect(manager.getPane(2)).toBeDefined();
  });
});
```

## 四、集成到 UnifiedChart

### 4.1 UnifiedChart 中使用 PaneManager

```typescript
// src/features/kline/UnifiedChart.tsx

const UnifiedChart: React.FC<UnifiedChartProps> = (props) => {
  const chartRef = useRef<IChartApi | null>(null);
  const paneManagerRef = useRef<PaneManager | null>(null);
  
  // 1. 创建 chart 和 PaneManager
  useEffect(() => {
    const chart = createChart(containerRef.current!, chartOptions);
    chartRef.current = chart;
    
    paneManagerRef.current = new PaneManager(chart);
    
    return () => {
      paneManagerRef.current?.destroy();
      chart.remove();
    };
  }, []);
  
  // 2. 根据 independentResults 创建/更新 pane
  useEffect(() => {
    const manager = paneManagerRef.current;
    if (!manager) return;
    
    // 2.1 删除所有现有副图 pane
    manager.removeAllSubPanes();
    
    // 2.2 为每个 independentResult 创建 pane
    props.independentResults.forEach((result, index) => {
      const paneIndex = index + 1;
      
      // 创建 pane（高度从(result) 或默认值获取）
      const paneHeight = getDefaultHeight(result.id);
      const pane = manager.addPane(paneIndex, { height: paneHeight });
      
      // 在 pane 中添加系列
      result.series.forEach(line => {
        const series = chartRef.current!.addSeries(
          LineSeries,
          { color: line.color, lineWidth: 1 },
          paneIndex
        );
        series.setData(line.data.map(d => ({
          time: toLwcTime(d.time_key) as Time,
          value: d.value,
        })));
      });
      
      // 添加 histogram（如果有）
      if (result.histogram) {
        const series = chartRef.current!.addSeries(
          HistogramSeries,
          { priceFormat: { type: 'price', precision: 2 } },
          paneIndex
        );
        series.setData(result.histogram.data.map(d => ({
          time: toLwcTime(d.time_key) as Time,
          value: d.value,
          color: getHistogramColor(d.value),
        })));
      }
    });
  }, [props.independentResults]);
  
  // ...
};
```

## 五、风险和注意事项

### 5.1 LWC 版本兼容性

**风险**：当前使用的是 `lightweight-charts@^5.0.0`，需要确认 `addPane()` 返回 `IPaneApi`。

**验证方法**：编写单元测试，实际调用 `addPane()` 并检查返回值类型。

### 5.2 性能考虑

**风险**：频繁添加/删除 pane 可能有性能问题。

**缓解**：在 `UnifiedChart` 中，我们使用 `useEffect` 依赖 `independentResults`，只有当指标列表变化时才重新创建 pane。

### 5.3 Pane 重新编号的复杂性

**风险**：`_reindexPanes()` 的实现可能不正确，导致内部 map 与实际 LWC pane 不一致。

**缓解**：编写充分的单元测试覆盖删除中间 pane、删除最后一个 pane 等边界情况。

## 六、下一步行动

1. **实现 PaneManager.ts** - 按照上述设计编写代码
2. **编写单元测试** - 确保核心逻辑正确
3. **集成测试** - 在简单的 React 应用中测试 PaneManager 与实际 LWC 的交互

等待 team-lead 确认后开始实施。
