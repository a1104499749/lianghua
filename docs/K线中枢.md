# K线中枢 — K线副图 + 十字光标联动 + 跟随UI 设计文档

> 状态：设计草案 v3
> 日期：2026-06-23
> 参考：lianghua_Old K线实现（v5 原生多 Pane 架构）+ kline-upgrade-system-design.md
> 适用项目：lianghua（V3 SmartWorkspace）
>
> v2 → v3 更新：
> - 取消跟随光标浮动 Tooltip（遮挡K线），改为 CrosshairLabels + OHLCVBar + 时间轴标签三层
> - 新增「前后端计算一致性保证」章节
> - 新增「指标工具栏两行布局」设计
> - 明确 19 指标来源：保留现有 8 个 + 新增 11 个

---

## 一、背景与目标

### 1.1 现状

当前 lianghua 项目的 K线引擎（`market-data/engine/`）已具备：

| 能力 | 状态 | 说明 |
|------|------|------|
| 主图 K线渲染 | ✅ | Candlestick/Line/Area 等 9 种图表类型 |
| 成交量副图 | ✅ | 内置 VolumeManager（主图底部） |
| 叠加指标线 | ⚠️ 部分 | OverlayManager 支持 MA 等叠加线 |
| 独立指标子图 | ❌ 缺失 | MACD/RSI/KDJ/ATR/OBV 等 12 个独立副图 |
| 十字光标联动 | ⚠️ 基础 | CrosshairManager 仅单 pane |
| 十字数值标签 | ❌ 缺失 | 每条指标线与十字线交点处显示数值 |
| 顶部 OHLCVBar | ⚠️ 基础 | 已有第一行，需增强十字悬停 + 第二行指标 |
| 底部时间标签 | ❌ 缺失 | 十字光标处时间轴上的日期标签 |
| 指标注册表 | ❌ 缺失 | 统一管理 overlay + independent 指标 |

### 1.2 目标

在现有 KLineChartEngine 基础上，扩展支持 **19 个技术指标**（7 个主图叠加 + 12 个独立副图），完整实现十字光标联动和三层跟随 UI 系统。

**三层 UI 设计原则**：
- 不使用跟随光标的浮动大 Tooltip（遮挡K线，影响看盘）
- 十字数值标签分散在各指标线旁（不遮挡主图）
- 所有汇总数据在顶部 OHLCVBar 显示
- 日期时间在底部时间轴上显示

### 1.3 技术选型原则

| 原则 | 说明 |
|------|------|
| **LWC v5 原生 Pane** | 用 `chart.addPane()` 而非多 chart 实例，原生支持跨 pane 同步 |
| **统一注册表** | overlay + independent 指标统一注册，一套计算 + 渲染框架 |
| **命令式 DOM 更新** | 十字光标移动频繁，用 ref + 直接操作 DOM，避免 React 重渲染 |
| **引擎内聚** | 所有渲染逻辑封装在 `KLineChartEngine`，外部只传数据和配置 |
| **渐进式增强** | 不破坏现有 API，新增能力为可选 |

---

## 二、旧项目实现深度调研（lianghua_Old）

### 2.1 架构演进：从多 Chart 到单 Chart 多 Pane

**旧版（v4 及之前）**：
```
KLineView
  ├── MainChart (IChartApi)  ── 独立 chart 实例
  ├── SubChart_MACD (IChartApi)  ── 独立 chart 实例
  ├── SubChart_RSI (IChartApi)   ── 独立 chart 实例
  └── CanvasSyncManager  ── 手动同步 crosshair/timeScale
```

问题：
- 需要 CanvasSyncManager 手动管理同步
- `_isSyncing` flag 防止循环触发
- 多个 chart 实例性能开销大
- 布局管理复杂（每个 chart 独立容器）

**新版（v5 原生多 Pane）**：
```
KLineChart (单个 IChartApi)
  ├── Pane 0: Main Pane
  │     ├── CandlestickSeries (主图 K线)
  │     ├── LineSeries (MA/EMA/BOLL 等叠加指标)
  │     └── HistogramSeries (成交量) ← priceScaleId: 'volume'
  ├── Pane 1: MACD Pane
  │     ├── HistogramSeries (MACD 柱)
  │     ├── LineSeries (DIF)
  │     └── LineSeries (DEA)
  ├── Pane 2: RSI Pane
  │     └── LineSeries (RSI 线)
  ├── Pane 3: KDJ Pane
  ├── Pane 4: OBV Pane
  └── ... (最多 6 个副图)
```

优势：
- 原生 crosshair / timeScale 同步，零额外代码
- 单 canvas 渲染，性能更好
- PaneManager 统一管理增删改
- 可拖拽分隔条（`layout.panes.enableResize: true`）

### 2.2 完整指标体系：19 个指标

**文件**：`features/indicators/indicatorRegistry.ts`（约 700+ 行）

**指标来源**：现有项目已有 8 个指标的 UI 配置（MA/MACD/RSI/KDJ/BOLL/SAR/VWAP/ATR），在此基础上扩展到 19 个（新增 11 个）。

| 来源 | 数量 | 指标列表 |
|------|------|---------|
| 现有保留 | 8 | MA, MACD, RSI, KDJ, BOLL, SAR, VWAP, ATR |
| 新增 | 11 | EMA, ENE, EXPMA, OBV, WR, CCI, DMI, BIAS, TRIX, DMA, ROC |
| **合计** | **19** | |

#### Overlay（叠加到主图）—— 7 个

| 指标ID | 名称 | 参数 | 线数 | 说明 | 状态 |
|--------|------|------|------|------|------|
| MA | 移动均线 | p1/p2/p3/p4 (默认5/10/20/60) | 4条 | 简单移动平均 | 现有 |
| EMA | 指数均线 | p1/p2 (默认12/26) | 2条 | 指数移动平均 | 新增 |
| BOLL | 布林带 | period=20, std_dev=2 | 3条 | 上/中/下轨 | 现有 |
| VWAP | 成交量加权均价 | 无参数 | 1条 | 量价结合 | 现有 |
| ENE | ENE轨道 | short=6, long=24, k=6 | 3条 | 上轨/中轨/下轨 | 新增 |
| EXPMA | 指数平滑均线 | p1/p2 (默认12/50) | 2条 | 实际就是EMA | 新增 |
| SAR | 抛物线指标 | af_start=0.02, af_step=0.02, af_max=0.2 | 1条 | 止损点 | 现有 |

#### Independent（独立副图）—— 12 个

| 指标ID | 名称 | 参数 | 线数 | 柱状图 | 说明 | 状态 |
|--------|------|------|------|--------|------|------|
| MACD | 指数平滑异同平均 | fast=12, slow=26, signal=9 | 2条(DIF/DEA) | ✅ MACD柱 | 最常用副图指标 | 现有 |
| RSI | 相对强弱指数 | period=14 | 1条 | ❌ | 超买超卖判断 | 现有 |
| KDJ | 随机指标 | period=9, k_smooth=3, d_smooth=3 | 3条(K/D/J) | ❌ | 超买超卖+背离 | 现有 |
| ATR | 平均真实波幅 | period=14 | 1条 | ❌ | 波动率指标 | 现有 |
| OBV | 能量潮 | 无参数 | 1条 | ❌ | 量能积累 | 新增 |
| WR | 威廉指标 | period=14 | 1条 | ❌ | 超买超卖（反向） | 新增 |
| CCI | 顺势指标 | period=14 | 1条 | ❌ | 趋势强度 | 新增 |
| DMI | 趋向指标 | period=14, smooth=14 | 3条(PDI/MDI/ADX) | ❌ | 多空力量对比 | 新增 |
| BIAS | 乖离率 | p1=6, p2=12, p3=24 | 3条 | ❌ | 偏离均线程度 | 新增 |
| TRIX | 三重指数平均 | period=14, signal=20 | 2条 | ❌ | 趋势过滤 | 新增 |
| DMA | 平行线差 | short=10, long=50, signal=10 | 2条(DMA/AMA) | ❌ | 均线差值 | 新增 |
| ROC | 变动速率 | period=12, signal=6 | 2条(ROC/ROCMA) | ❌ | 价格变化速度 | 新增 |

> **注**：BOLL 是 overlay（叠加在主图），不是独立副图。成交量在主图 pane 内，不是独立副图。

### 2.3 成交量副图：主图 Pane 内的双价格轴

**关键设计**：成交量不是独立 pane，而是在 **主图 pane（pane 0）内** 通过 **独立的 priceScale** 实现。

```typescript
// KLineChart.tsx 第 534-542 行
const volSeries = chart.addSeries(HistogramSeries, {
  priceFormat: { type: 'volume' },
  priceScaleId: 'volume',      // ← 关键：独立的价格刻度 ID
}, 0);  // paneIndex = 0，主图内

chart.priceScale('volume').applyOptions({
  scaleMargins: { top: 0.8, bottom: 0 },  // 占底部 20% 空间
});
```

**布局效果**：
```
┌─────────────────────────────────────┐
│  主图顶部 80%：K线 + 叠加指标         │  ← 默认 priceScale
│                                      │
├─────────────────────────────────────┤  ← 两个 priceScale 共享同一 pane
│  主图底部 20%：成交量柱状图           │  ← priceScaleId: 'volume'
└─────────────────────────────────────┘
```

**为什么不做成独立 pane？**
- 成交量与 K线一一对应，紧密关联
- 不需要独立的时间轴（已经共享）
- 节省垂直空间
- 传统行情软件的标准做法

### 2.4 副图渲染流程：全量重建策略

**文件**：KLineChart.tsx 第 842-1012 行

旧项目采用 **"指标 ID 集合变化时全量重建"** 的策略：

```typescript
// 1. 判断是否需要重建
const activeIds = new Set(resultsToRender.map(r => r.id));
const existingIds = new Set(paneIndexMapRef.current.keys());
const needsRebuild = activeIds.size !== existingIds.size || 
  ![...activeIds].every(id => existingIds.has(id));

if (needsRebuild) {
  // 2. 全量移除所有副图 pane（从后往前删，避免索引错乱）
  const paneCount = chart.panes().length;
  for (let i = paneCount - 1; i >= 1; i--) {
    chart.removePane(i);
  }
  
  // 3. 逐个创建 pane + series
  for (const result of resultsToRender) {
    const pane = chart.addPane();           // 创建新 pane
    const paneIndex = chart.panes().length - 1;
    pane.setStretchFactor(1.0);             // 副图拉伸因子=1
    
    // 3a. 柱状图（仅 MACD 有）
    if (result.histogram) {
      const histSeries = chart.addSeries(HistogramSeries, { ... }, paneIndex);
      (histSeries as any).__seriesId = `${result.id}::histogram`;
    }
    
    // 3b. 所有线系列
    for (const line of result.series) {
      const lineSeries = chart.addSeries(LineSeries, { color, ... }, paneIndex);
      (lineSeries as any).__seriesId = `${result.id}::${line.id}`;
    }
    
    // 记录映射
    paneIndexMapRef.current.set(result.id, paneIndex);
  }
  
  // 4. 调整 chart 总高度
  const totalPaneCount = chart.panes().length;
  const newHeight = MAIN_PANE_HEIGHT + (totalPaneCount - 1) * SUB_PANE_HEIGHT;
  chart.applyOptions({ height: newHeight });
} else {
  // 5. 仅更新数据（ID 集合不变时）
  // 遍历每个 indicator，调用 series.setData 更新数据
}
```

**高度常量**：
```typescript
const MAIN_PANE_HEIGHT = 420;   // 主图高度
const SUB_PANE_HEIGHT = 140;    // 每个副图高度
const MAX_SUB_PANES = 6;        // 最多 6 个副图（防止 canvas 溢出）
```

### 2.5 `__seriesId` 标记机制

**核心桥梁**：每个 series 都被打上 `__seriesId` 自定义属性，这是 crosshair 数据提取的关键。

| series 类型 | seriesId 格式 | 示例 |
|------------|--------------|------|
| Overlay 指标线 | `{indicatorId}_{paramKey}` | `MA_p1`, `BOLL_upper` |
| 独立指标线 | `{indicatorId}::{lineId}` | `MACD::MACD_macd`, `RSI::RSI` |
| 独立指标柱状图 | `{indicatorId}::histogram` | `MACD::histogram` |
| 叠加股票对比 | `{code}` | `SH.600000` |

**为什么需要这个机制？**

LWC v5 的 `param.seriesData` 返回的是 `Map<ISeriesApi, unknown>`，key 是 series 对象本身，不是字符串 ID。我们需要一种方式来识别"这个 series 对应哪个指标的哪条线"。

`__seriesId` 就是这个桥梁：创建 series 时把 ID 打上去，crosshair 时读出来匹配。

### 2.6 十字光标数据提取

**文件**：KLineChart.tsx 第 291-396 行 `handleCrosshairMove` 函数

#### 核心流程

```typescript
const handleCrosshairMove = (param: MouseEventParams<Time>): void => {
  if (!param.time) {
    crosshairLabelsRef.current?.update([]);
    onCrosshairUpdateRef.current?.(null);
    return;
  }

  // ── 1. 构建 CrosshairLabels（指标线交点处的数值标签）──
  const labelItems: CrosshairLabelItem[] = [];
  const cursorX = param.point ? param.point.x : 0;
  const containerRect = containerRef.current?.getBoundingClientRect();
  const chartTop = containerRect ? containerRect.top : 0;

  param.seriesData.forEach((dataPoint, series) => {
    const seriesId = (series as any).__seriesId;
    if (!seriesId || !seriesIdToLabelRef.current.has(seriesId)) return;
    if (!dataPoint || typeof dataPoint !== 'object' || !('value' in dataPoint)) return;

    const { label, color } = seriesIdToLabelRef.current.get(seriesId)!;
    const value = (dataPoint as any).value;

    // 计算 pane 偏移量（多 pane 时必须加！）
    try {
      const paneEl = series.getPane().getHTMLElement();
      const paneRect = paneEl.getBoundingClientRect();
      const paneOffsetY = paneRect.top - chartTop;  // pane 相对 chart 顶部偏移

      const y = series.priceToCoordinate(value);
      if (y === null) return;

      labelItems.push({ label, value, color, x: cursorX, y: paneOffsetY + y });
    } catch { /* skip if pane info unavailable */ }
  });

  crosshairLabelsRef.current?.update(labelItems);

  // ── 2. 提取 OHLCV + 指标值（用于 Tooltip / OHLCVBar）──
  const candleData = param.seriesData.get(mainSeriesRef.current as ISeriesApi<SeriesType>);
  const indicators = extractIndicatorValues(param.seriesData, seriesIdToLabelRef.current);

  if (candleData && 'close' in candleData) {
    // 主图上：有完整 OHLCV
    onCrosshairUpdateRef.current?.({
      time_key: param.time as string,
      open: candleData.open, high: candleData.high,
      low: candleData.low, close: candleData.close,
      volume: candleData.volume ?? 0,
      indicators,
      cursorPoint: { x: ..., y: ... },  // 相对容器坐标
    });
  } else if (indicators.length > 0) {
    // 子图上：只有指标值，OHLCV 为 NaN
    onCrosshairUpdateRef.current?.({
      time_key: param.time as string,
      open: NaN, high: NaN, low: NaN, close: NaN, volume: 0,
      indicators,
      cursorPoint: { x: param.point?.x, y: param.point?.y },
    });
  }
};
```

#### `extractIndicatorValues` 函数

```typescript
function extractIndicatorValues(
  seriesData: Map<ISeriesApi<SeriesType>, unknown>,
  seriesIdToLabel: Map<string, { label: string; color: string }>,
): CrosshairIndicatorValue[] {
  const values: CrosshairIndicatorValue[] = [];
  
  seriesData.forEach((dataPoint, series) => {
    const seriesId = (series as any).__seriesId;
    if (!seriesId || !seriesIdToLabel.has(seriesId)) return;
    
    if (dataPoint && 'value' in dataPoint && typeof dataPoint.value === 'number') {
      // 独立指标：seriesId 含 "::"，显示时加指标名前缀
      // 如 "MACD::MACD_macd" → "MACD-MACD"（实际显示 "MACD-DIF"）
      const displayLabel = seriesId.includes('::')
        ? seriesId.split('::')[0] + '-' + label
        : label;  // overlay 指标直接用 label
      values.push({ label: displayLabel, value: dataPoint.value, color });
    }
  });
  
  return values;
}
```

### 2.7 三层跟随 UI 系统（无浮动 Tooltip）

> **设计原则**：不使用跟随光标的浮动大卡片（遮挡K线，影响看盘）。
> 所有十字光标数据通过三层UI呈现，信息分散但不遮挡主图。

```
┌─────────────────────────────────────────────────────────────┐
│  第一层：OHLCVBar（K线图顶部）                               │
│  第一行：开/高/低/收/量 + 视高/视低                           │
│  第二行：所有指标值（叠加+副图），用各自颜色显示              │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  第二层：CrosshairLabels（各 pane 内指标线旁）                │
│  每条指标线与十字线交点处显示数值标签                          │
│  标签在十字线右侧，背景半透明，文字颜色与线条一致              │
│                                                             │
│  主图：MA5: 12.80  MA10: 12.65  BOLL上轨: 13.20 ...        │
│                                                             │
│  MACD副图：DIF: 0.23  DEA: 0.15                             │
│                                                             │
│  RSI副图：RSI: 56.8                                         │
│                                                             │
├─────────────────────────────────────────────────────────────┤
│  第三层：TimeLabel（K线图底部，时间轴上）                     │
│  十字光标正下方的时间轴上显示日期时间                          │
│  蓝色背景胶囊样式："25 10月 '24 00:00"                      │
└─────────────────────────────────────────────────────────────┘
```

#### 层 1：OHLCVBar（顶部信息栏）

**位置**：K线图正上方，固定高度
**行为**：
- 默认显示最新一根 K线的 OHLCV + 涨跌幅 + 涨跌额
- 十字光标悬停时，切换为显示光标处的 OHLCV + **所有指标值**（叠加+副图）
- 子图上悬停时，OHLCV 回退到最新值（子图上没有 OHLCV 数据），但指标值仍更新
- 指标值用各自的颜色显示

**两行布局**：
- 第一行：开/高/低/收/量 + 视高/视低（十字悬停时显示视口高低）
- 第二行：涨跌幅/涨跌额（默认） 或 所有指标值（十字悬停时）

从参考截图看：
- 第一行：开: 24.42  高: 25.08  低: 24.16  收: 24.69  量: 0.0万手  视高: 84.95  视低: 5.70
- 第二行：P1: 24.85  P2: 24.25  P3: 23.35  P4: 20.64  MACD-Histogram: 0.01  MACD-MACD: 1.27  MACD-SIGNAL: 1.26  RSI-RSI: 60.87  OBV-OBV: 704305362.00

#### 层 2：CrosshairLabels（指标线交点数值标签）

```
          MA5: 12.80 ──── 标签在指标线与十字线交点右侧
              │
  ────┬───────┼────────── MA5 线
      │       │
      └───────┘ 十字光标竖线
```

**实现要点**：
- 同样是命令式 DOM 更新
- 通过 `series.priceToCoordinate(value)` + pane 偏移量 计算 Y 坐标
- DOM 元素复用（recycle），避免抖动
- 垂直堆叠算法：同一 pane 内标签重叠时自动向下错开
- 每个 pane 独立计算，标签不会跨 pane 显示

**为什么不用浮动 Tooltip？**
- 浮动 Tooltip 体积大，会遮挡 K 线和指标线，影响看盘
- 数值直接显示在指标线旁边，位置对应，一眼就能看出"哪条线当前值是多少"
- 所有汇总数据在顶部 OHLCVBar，不遮挡主图区域

#### 层 3：TimeLabel（底部时间轴标签）

**位置**：十字光标正下方，时间轴（time scale）上
**样式**：蓝色背景胶囊，白色文字，圆角
**内容**：`"25 10月 '24 00:00"` 格式
**实现**：利用 LWC v5 的 `crosshair.vertLine.labelBackgroundColor` 等原生配置，或自定义 HTML overlay

从参考截图看：
- 蓝色实心背景胶囊
- 白色粗体文字
- 显示格式："日 月 '年 时:分"

### 2.8 指标计算层

**文件**：`features/kline/useIndicatorCalculation.ts`

核心 hook：`useIndicatorCalculation(klineData)`

```typescript
// 计算流程
function useIndicatorCalculation(data: KLineDataPoint[]) {
  const { activeOverlay, activeIndependent, params } = useIndicatorStore();
  const overlayLines: IndicatorLineSeries[] = [];
  const independentResults: IndependentIndicatorResult[] = [];

  // 1. 计算 overlay 指标
  for (const indicatorId of activeOverlay) {
    const result = indicatorRegistry.calculate(indicatorId, data, params[indicatorId]);
    const lines = extractLineSeries(indicatorId, result, colors);
    overlayLines.push(...lines);
  }

  // 2. 计算 independent 指标
  for (const indicatorId of activeIndependent) {
    const result = indicatorRegistry.calculate(indicatorId, data, params[indicatorId]);
    const lines = extractLineSeries(indicatorId, result, colors);
    let histogram;
    if (indicatorId === 'MACD' && result.histogram) {
      histogram = { id: 'MACD_histogram', label: 'Histogram', ... };
    }
    independentResults.push({ id: indicatorId, label, series: lines, histogram });
  }

  return { overlayLines, independentResults };
}
```

**关键数据结构**：
```typescript
interface IndicatorLineSeries {
  id: string;          // 如 "MA_p1" / "MACD_macd"
  label: string;       // 显示名称，如 "MA5" / "DIF"
  color: string;
  data: { time_key: string; value: number }[];
}

interface IndependentIndicatorResult {
  id: string;
  label: string;
  series: IndicatorLineSeries[];
  histogram?: IndicatorLineSeries;  // 仅 MACD
}
```

---

## 三、详细设计

### 3.1 整体架构

```
KLineChartEngine (React 组件)
  │
  ├── ChartCore (chart 实例管理)
  │
  ├── PaneManager (pane 生命周期管理)
  │   ├── addPane(index, options)
  │   ├── removePane(index)
  │   ├── setPaneHeight(index, height)
  │   └── getPane(index) → IPaneApi
  │
  ├── MainSeriesManager (主图 K线 + 图表类型适配)
  ├── VolumeManager (成交量，主图 pane 内双价格轴)
  ├── OverlayManager (主图叠加指标：MA/EMA/BOLL/SAR/VWAP/ENE/EXPMA)
  │
  ├── IndependentIndicatorManager (独立副图指标：12 个)
  │   ├── addIndicator(indicatorId, config)
  │   ├── removeIndicator(indicatorId)
  │   ├── updateData(indicatorId, seriesData)
  │   └── getAllSeries() → 用于 crosshair 提取
  │
  ├── CrosshairManager (增强: 跨 pane 数据提取 + 标签位置计算)
  │   ├── subscribe(callback)
  │   ├── registerSeries(seriesId, series, label, color)
  │   └── unregisterSeries(seriesId)
  │
  └── UI 层 (HTML Overlay)
      ├── OHLCVBar (顶部信息栏，十字悬停切换显示)
      ├── CrosshairLabels (各 pane 内指标线数值标签)
      └── TimeLabel (底部时间轴日期标签)
```

**三层 UI 设计原则**：
1. **顶部 OHLCVBar**：汇总所有数据，不遮挡主图
2. **中部 CrosshairLabels**：分散在各指标线旁，位置对应不遮挡
3. **底部 TimeLabel**：时间轴上显示日期，不占主图空间
4. **❌ 无浮动 Tooltip**：取消跟随光标的大卡片，避免遮挡 K 线

### 3.2 指标注册表设计

**文件位置**：`frontend/src/domains/market-data/indicator/indicatorRegistry.ts`

```typescript
export type IndicatorType = 'overlay' | 'independent';

export interface IndicatorSeriesDef {
  id: string;           // 系列 ID，如 "dif", "dea", "k"
  label: string;        // 显示名，如 "DIF", "DEA", "K"
  type: 'line' | 'histogram' | 'area';
  defaultColor: string;
}

export interface IndicatorDefinition {
  id: string;                      // 唯一标识，如 "MACD", "RSI"
  name: string;                    // 中文名称
  type: IndicatorType;             // overlay / independent
  params: IndicatorParamDef[];     // 参数定义
  series: IndicatorSeriesDef[];    // 包含的系列
  hasHistogram?: boolean;          // 是否有柱状图（仅 MACD）
  defaultPaneHeight?: number;      // 独立副图默认高度
  calculate: (data: KLineDataPoint[], params: Record<string, number>) => IndicatorCalcResult;
}

export interface IndicatorParamDef {
  name: string;
  label: string;
  defaultValue: number;
  min: number;
  max: number;
  step: number;
}

export type IndicatorCalcResult = 
  | { time_key: string; value: number }[]  // 单一系列
  | Record<string, { time_key: string; value: number }[]>;  // 多系列

// 注册表单例
export class IndicatorRegistry {
  private _indicators: Map<string, IndicatorDefinition> = new Map();

  register(def: IndicatorDefinition): void;
  get(id: string): IndicatorDefinition | undefined;
  getAll(): IndicatorDefinition[];
  getByType(type: IndicatorType): IndicatorDefinition[];
  calculate(id: string, data: KLineDataPoint[], params: Record<string, number>): IndicatorCalcResult;
}

export const indicatorRegistry = new IndicatorRegistry();
```

### 3.3 数据结构

#### CrosshairDataPoint

```typescript
export interface CrosshairDataPoint {
  time_key: string;
  open: number;      // 子图上悬停时为 NaN
  high: number;      // 子图上悬停时为 NaN
  low: number;       // 子图上悬停时为 NaN
  close: number;     // 子图上悬停时为 NaN
  volume: number;
  /** 所有指标在光标处的值（主图叠加 + 子图独立） */
  indicators?: CrosshairIndicatorValue[];
  /** 可视范围高低价 */
  visibleRange?: { high: number; low: number };
  /** 光标像素位置（相对 chart 容器） */
  cursorPoint?: { x: number; y: number };
}

export interface CrosshairIndicatorValue {
  indicatorId: string;  // 所属指标 ID，如 "MACD", "MA"
  label: string;        // 显示名，如 "MACD-DIF" / "MA5"
  value: number;
  color: string;
}
```

#### CrosshairLabelItem

```typescript
export interface CrosshairLabelItem {
  label: string;       // 显示名
  value: number;
  color: string;
  x: number;           // X 坐标（相对 chart 容器）
  y: number;           // Y 坐标（相对 chart 容器，含 pane 偏移）
  paneIndex?: number;  // 所在 pane 索引
}
```

#### IndependentIndicatorConfig

```typescript
export interface IndependentIndicatorConfig {
  id: string;                           // 指标 ID，如 "MACD"
  name: string;                         // 显示名
  height?: number;                      // pane 高度（默认 140px）
  minHeight?: number;                   // 最小高度
  series: IndependentSeriesConfig[];    // 线系列
  histogram?: HistogramSeriesConfig;    // 可选柱状图
}

interface IndependentSeriesConfig {
  id: string;          // series ID，如 "dif", "dea"
  label: string;       // 显示名
  color: string;
  type: 'line' | 'area';
  data: { time: Time; value: number }[];
}

interface HistogramSeriesConfig {
  label: string;
  colorUp: string;     // 上涨颜色
  colorDown: string;   // 下跌颜色
  data: { time: Time; value: number; color?: string }[];
}
```

### 3.4 PaneManager 设计

**文件位置**：`frontend/src/domains/market-data/engine/core/PaneManager.ts`

```typescript
export class PaneManager {
  private _chart: IChartApi;
  private _panes: Map<number, IPaneApi<Time>> = new Map();

  constructor(chart: IChartApi) {
    // 初始化 pane 0（主图）
    const panes = this._chart.panes();
    if (panes.length > 0) {
      this._panes.set(0, panes[0]!);
    }
  }

  /** 在指定索引添加 pane（0 = 主图，不可添加/删除） */
  addPane(index: number, options?: {
    height?: number;
    stretchFactor?: number;
  }): IPaneApi<Time>;

  /** 移除指定索引的 pane */
  removePane(index: number): void;

  /** 移除所有子图 pane（保留主图） */
  removeAllSubPanes(): void;

  /** 设置 pane 高度 */
  setPaneHeight(index: number, height: number): void;

  /** 设置 pane 拉伸因子 */
  setStretchFactor(index: number, factor: number): void;

  /** 获取 pane API */
  getPane(index: number): IPaneApi<Time> | undefined;

  /** 获取所有 pane 索引（排序后） */
  getPaneIndices(): number[];

  /** 获取 pane 总数 */
  getPaneCount(): number;

  /** 销毁清理 */
  destroy(): void;

  // ── 内部方法 ──
  private _reindexPanes(): void;  // 删除后重新索引
}
```

### 3.5 IndependentIndicatorManager 设计

**文件位置**：`frontend/src/domains/market-data/engine/core/IndependentIndicatorManager.ts`

```typescript
export class IndependentIndicatorManager {
  private _chart: IChartApi;
  private _paneManager: PaneManager;
  private _crosshairManager: CrosshairManager;
  
  // indicatorId → { paneIndex, seriesMap }
  private _indicatorPanes: Map<string, {
    paneIndex: number;
    series: Map<string, ISeriesApi>;
  }> = new Map();

  constructor(
    chart: IChartApi,
    paneManager: PaneManager,
    crosshairManager: CrosshairManager,
  );

  /**
   * 同步指标列表（全量对比，增量更新）
   * - 新增的：创建 pane + series
   * - 移除的：销毁 pane + series
   * - 保留的：只更新数据
   */
  syncIndicators(configs: IndependentIndicatorConfig[]): void;

  /** 更新单个指标的数据 */
  updateIndicatorData(indicatorId: string, 
    seriesData: Record<string, { time: Time; value: number }[]>): void;

  /** 获取所有已注册的 indicator ID */
  getIndicatorIds(): string[];

  /** 销毁所有副图 */
  destroy(): void;

  // ── 内部方法 ──
  private _createIndicatorPane(config: IndependentIndicatorConfig): number;
  private _removeIndicatorPane(indicatorId: string): void;
  private _updateChartHeight(): void;  // 根据 pane 数量调整总高度
}
```

**关键策略**：
- ID 集合变化时**全量重建**（简单可靠，避免索引错位问题）
- 数据变化时**增量更新**（只调 `setData`，性能好）
- 每个 series 创建时自动注册到 CrosshairManager

### 3.6 CrosshairManager 增强

**文件位置**：`frontend/src/domains/market-data/engine/core/CrosshairManager.ts`

增强点：从"只处理主图"扩展为"处理所有 pane 的所有 series"。

```typescript
export class CrosshairManager {
  private _chart: IChartApi;
  private _mainSeries: ISeriesApi;
  private _containerRef: React.RefObject<HTMLDivElement>;
  
  // seriesId → { series, label, color, indicatorId }
  private _seriesRegistry: Map<string, {
    series: ISeriesApi;
    label: string;
    color: string;
    indicatorId: string;
  }> = new Map();

  private _subscribers: Set<(
    data: CrosshairDataPoint | null,
    labels: CrosshairLabelItem[],
  ) => void> = new Set();

  constructor(
    chart: IChartApi,
    mainSeries: ISeriesApi,
    containerRef: React.RefObject<HTMLDivElement>,
  ) {
    chart.subscribeCrosshairMove(this._handleCrosshairMove.bind(this));
  }

  /** 注册 series（用于 crosshair 数据提取） */
  registerSeries(
    seriesId: string,
    series: ISeriesApi,
    label: string,
    color: string,
    indicatorId: string,
  ): void;

  /** 注销 series */
  unregisterSeries(seriesId: string): void;

  /** 订阅 crosshair 移动 */
  subscribe(callback: (data: CrosshairDataPoint | null, labels: CrosshairLabelItem[]) => void): () => void;

  /** 销毁 */
  destroy(): void;

  // ── 内部方法 ──

  private _handleCrosshairMove(param: MouseEventParams<Time>): void;

  /** 从 param.seriesData 提取 OHLCV + 指标值 */
  private _extractCrosshairData(param: MouseEventParams<Time>): CrosshairDataPoint | null;

  /** 计算所有指标线的交叉标签位置（含 pane 偏移） */
  private _buildLabelItems(param: MouseEventParams<Time>): CrosshairLabelItem[];

  /** 计算 pane 偏移量（缓存优化） */
  private _getPaneOffset(paneEl: HTMLElement): number;
  private _paneOffsetCache: Map<HTMLElement, number> = new Map();
  private _invalidateOffsetCache(): void;
}
```

**`_buildLabelItems` 关键逻辑**：

```typescript
private _buildLabelItems(param: MouseEventParams<Time>): CrosshairLabelItem[] {
  const items: CrosshairLabelItem[] = [];
  const cursorX = param.point?.x ?? 0;
  const containerRect = this._containerRef.current?.getBoundingClientRect();
  const chartTop = containerRect?.top ?? 0;

  param.seriesData.forEach((dataPoint, series) => {
    // 跳过 candlestick 等没有 value 的 series
    if (!dataPoint || typeof dataPoint !== 'object' || !('value' in dataPoint)) return;

    const seriesId = (series as any).__seriesId;
    const registered = this._seriesRegistry.get(seriesId);
    if (!registered) return;

    const value = (dataPoint as any).value;
    if (typeof value !== 'number') return;

    // 计算 pane 偏移量（多 pane 时必须加）
    try {
      const paneEl = series.getPane().getHTMLElement();
      if (!paneEl || !containerRect) return;
      
      const paneOffsetY = this._getPaneOffset(paneEl);
      const y = series.priceToCoordinate(value);
      if (y === null) return;

      items.push({
        label: registered.label,
        value,
        color: registered.color,
        x: cursorX,
        y: paneOffsetY + y,
      });
    } catch { /* skip */ }
  });

  return items;
}
```

### 3.7 TimeLabel（底部时间轴标签）设计

**文件位置**：`frontend/src/domains/market-data/components/CrosshairTimeLabel.tsx`

**功能**：十字光标正下方，时间轴上显示日期时间的蓝色胶囊标签。

**设计来源**：参考截图中十字光标下方的蓝色时间标签 `"25 10月 '24 00:00"`。

**两种实现方案对比**：

| 方案 | 优点 | 缺点 |
|------|------|------|
| **LWC 原生配置** | 零代码，性能最好 | 样式定制能力有限（颜色/字体可调，但布局有限） |
| **自定义 HTML Overlay** | 完全控制样式、格式、动画 | 需要手动计算位置 |

**推荐方案**：先用 LWC 原生配置，不够再升级为自定义 HTML。

#### 方案 A：LWC 原生配置

```typescript
chart.applyOptions({
  crosshair: {
    vertLine: {
      color: 'rgba(148, 163, 184, 0.5)',
      width: 1,
      style: 2,  // dashed
      labelBackgroundColor: '#3b82f6',  // blue-500
      labelTextColor: '#ffffff',
      labelFontSize: 12,
      labelFontWeight: 600,
      visible: true,
    },
    horzLine: {
      color: 'rgba(148, 163, 184, 0.5)',
      width: 1,
      style: 2,
      labelBackgroundColor: 'transparent',
      labelTextColor: '#94a3b8',
      visible: true,
    },
    mode: CrosshairMode.Normal,
  },
});
```

#### 方案 B：自定义 HTML Overlay（推荐，样式更灵活）

```typescript
export interface TimeLabelHandle {
  update(time: string | null, x: number | null): void;
}

export const CrosshairTimeLabel = forwardRef<TimeLabelHandle>((_props, ref) => {
  const rootRef = useRef<HTMLDivElement>(null);

  useImperativeHandle(ref, () => ({
    update(time: string | null, x: number | null) {
      const root = rootRef.current;
      if (!root) return;

      if (!time || x === null) {
        root.style.display = 'none';
        return;
      }
      root.style.display = '';

      // 格式化："2024-10-25 00:00" → "25 10月 '24 00:00"
      const formatted = formatTimeLabel(time);
      root.textContent = formatted;

      // 水平居中于十字线
      const labelWidth = root.offsetWidth;
      root.style.left = `${x - labelWidth / 2}px`;
      root.style.bottom = '0';  // 贴紧底部时间轴
    },
  }));

  return (
    <div ref={rootRef} className="crosshair-time-label" />
  );
});
```

**样式**：
```css
.crosshair-time-label {
  position: absolute;
  z-index: 10;
  pointer-events: none;
  display: none;
  background: #3b82f6;  /* blue-500 实心蓝 */
  color: #ffffff;
  font-family: 'Inter', system-ui, sans-serif;
  font-size: 12px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 4px;
  white-space: nowrap;
  bottom: 0;
  transform: translateY(50%);
}
```

**时间格式化规则**：
- 日线及以上：`"25 10月 '24"`（日 月 '年）
- 小时/分钟：`"25 10月 '24 14:30"`（日 月 '年 时:分）
- 分时：`"14:30"`（只显示时间）

### 3.8 CrosshairLabels — 每个指标独立的跟随标签（Bar 样式）

**文件位置**：`frontend/src/domains/market-data/components/CrosshairLabels.tsx`

**功能**：每条指标线与十字光标的交点处，都有一个独立的小标签（Bar 样式）跟随光标移动。
**设计原则**：一个指标一个标签，分散显示，不遮挡主图 K 线。

#### 设计说明

```
十字光标竖线
   │
   │  ┌──────────────┐
   │  │ MA5: 12.80   │  ← 每个指标一个独立的 Bar 标签
   │  └──────────────┘
   ├──● MA5 线
   │
   │  ┌──────────────┐
   │  │ MA10: 12.65  │  ← 另一个指标的标签
   │  └──────────────┘
   ├──● MA10 线
   │
```

**关键特性**：
1. **一个指标一个标签**：每条指标线都有自己独立的标签，不是所有指标堆在一个大 Tooltip 里
2. **Bar 样式**：胶囊形/条形背景，左侧贴紧十字线，文字颜色与线条一致
3. **位置对应**：标签的 Y 坐标 = 指标线与十字线交点的 Y 坐标，位置一一对应
4. **不遮挡主图**：标签在十字线右侧（或左侧，靠边时翻转），不会大面积遮挡 K 线
5. **堆叠避让**：同一 pane 内多个标签重叠时，自动向下错开

#### 数据结构

```typescript
export interface CrosshairLabelItem {
  indicatorId: string;   // 所属指标 ID，如 "MA", "MACD"
  seriesId: string;      // 系列 ID，如 "MA_p1", "MACD_DIF"
  label: string;         // 显示名，如 "MA5", "DIF"
  value: number;         // 数值
  color: string;         // 颜色（与线条一致）
  x: number;             // X 坐标（十字线位置）
  y: number;             // Y 坐标（交点位置，含 pane 偏移）
  paneIndex: number;     // 所在 pane 索引
}

export interface CrosshairLabelsHandle {
  update(labels: CrosshairLabelItem[]): void;
}
```

#### 实现要点

```typescript
const LABEL_OFFSET_X = 4;       // 标签距十字线的水平偏移
const LABEL_HEIGHT = 20;        // 标签高度
const LABEL_PADDING_X = 6;      // 水平内边距

export const CrosshairLabels = forwardRef<CrosshairLabelsHandle>((_props, ref) => {
  const rootRef = useRef<HTMLDivElement>(null);

  useImperativeHandle(ref, () => ({
    update(labels: CrosshairLabelItem[]) {
      const root = rootRef.current;
      if (!root) return;

      if (labels.length === 0) {
        root.style.display = 'none';
        return;
      }
      root.style.display = '';

      // DOM 元素复用（recycle）
      const existing = Array.from(root.children) as HTMLDivElement[];
      const needed = labels.length;

      // 不足则创建
      for (let i = existing.length; i < needed; i++) {
        const el = document.createElement('div');
        el.className = 'crosshair-label-bar';
        root.appendChild(el);
      }

      // 多余则隐藏
      for (let i = needed; i < existing.length; i++) {
        existing[i].style.display = 'none';
      }

      // 按 pane 分组，每个 pane 内独立做堆叠避让
      const byPane = new Map<number, CrosshairLabelItem[]>();
      labels.forEach(l => {
        if (!byPane.has(l.paneIndex)) byPane.set(l.paneIndex, []);
        byPane.get(l.paneIndex)!.push(l);
      });

      let globalIndex = 0;
      byPane.forEach((paneLabels) => {
        // 同一 pane 内按 Y 排序，重叠的向下错开
        const sorted = [...paneLabels].sort((a, b) => a.y - b.y);
        const occupiedRanges: { min: number; max: number }[] = [];

        for (const item of sorted) {
          const el = root.children[globalIndex++] as HTMLDivElement;
          el.style.display = '';

          // 计算 Y（堆叠避让）
          let y = item.y - LABEL_HEIGHT / 2;
          for (const range of occupiedRanges) {
            if (y + LABEL_HEIGHT > range.min && y < range.max) {
              y = range.max;  // 向下错开
            }
          }
          occupiedRanges.push({ min: y, max: y + LABEL_HEIGHT });
          occupiedRanges.sort((a, b) => a.min - b.min);

          // 设置内容
          el.innerHTML = `<span class="label-name">${item.label}</span><span class="label-value">${formatValue(item.value)}</span>`;
          
          // 设置位置（默认在十字线右侧）
          el.style.left = `${item.x + LABEL_OFFSET_X}px`;
          el.style.top = `${y}px`;
          
          // 设置颜色
          el.style.backgroundColor = hexToRgba(item.color, 0.85);
          el.style.borderLeft = `2px solid ${item.color}`;
          el.style.color = '#ffffff';
        }
      });
    },
  }));

  return (
    <div ref={rootRef} className="crosshair-labels-container" />
  );
});
```

#### 样式（Bar 标签）

```css
.crosshair-labels-container {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 20;
}

.crosshair-label-bar {
  position: absolute;
  display: flex;
  align-items: center;
  gap: 6px;
  height: 20px;
  padding: 0 6px;
  font-size: 11px;
  font-family: 'Inter', system-ui, sans-serif;
  font-weight: 500;
  white-space: nowrap;
  border-radius: 0 3px 3px 0;  /* 左侧直角贴紧十字线，右侧圆角 */
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.3);
  transition: top 0.03s linear;  /* 平滑跟随 */
}

.crosshair-label-bar .label-name {
  opacity: 0.9;
  font-weight: 400;
}

.crosshair-label-bar .label-value {
  font-weight: 600;
  font-family: 'JetBrains Mono', 'Fira Code', monospace;
}
```

#### 边缘翻转策略

当标签靠近右边界时，翻转到十字线左侧显示：

```typescript
// 判断是否需要翻转（标签宽度 + 偏移 > 容器宽度）
const labelWidth = el.offsetWidth;
const containerWidth = root.clientWidth;

if (item.x + LABEL_OFFSET_X + labelWidth > containerWidth - 4) {
  // 翻转到左侧
  el.style.left = `${item.x - LABEL_OFFSET_X - labelWidth}px`;
  el.style.borderRadius = '3px 0 0 3px';  // 右侧直角，左侧圆角
  el.style.borderLeft = 'none';
  el.style.borderRight = `2px solid ${item.color}`;
} else {
  // 默认在右侧
  el.style.left = `${item.x + LABEL_OFFSET_X}px`;
  el.style.borderRadius = '0 3px 3px 0';
  el.style.borderLeft = `2px solid ${item.color}`;
  el.style.borderRight = 'none';
}
```

### 3.9 OHLCVBar 增强

**文件位置**：`frontend/src/domains/market-data/components/OHLCVBar.tsx`

**当前状态**：已有基础实现
**增强点**：
1. 十字光标悬停时切换为显示光标处数据
2. 第二行显示指标值（十字悬停时）或涨跌幅（默认）
3. 指标值用各自的颜色显示

```typescript
interface OHLCVBarProps {
  snapshot: OHLCVSnapshot | null;
  crosshairData?: CrosshairDataPoint | null;
}

const OHLCVBar: React.FC<OHLCVBarProps> = ({ snapshot, crosshairData }) => {
  // 判断是否在主图上悬停（有 OHLCV 数据）
  const isHoveringMain = crosshairData && !isNaN(crosshairData.open) && !isNaN(crosshairData.close);
  // OHLCV 数据源：十字悬停在主图上用光标数据，否则用最新快照
  const ohlcvSource = isHoveringMain ? crosshairData : (snapshot ?? null);
  // 是否正在悬停（包括子图）
  const isHovering = crosshairData !== null && crosshairData !== undefined;
  // 颜色
  const isUp = ohlcvSource ? ohlcvSource.close >= ohlcvSource.open : false;
  const changeColor = isUp ? 'var(--color-up)' : 'var(--color-down)';

  return (
    <div className="ohlcv-bar">
      {/* 第一行：OHLCV + 视口高低 */}
      <div className="ohlcv-row">
        <Stat label="开" value={ohlcvSource ? fmt(ohlcvSource.open) : '--'} />
        <Stat label="高" value={ohlcvSource ? fmt(ohlcvSource.high) : '--'} />
        <Stat label="低" value={ohlcvSource ? fmt(ohlcvSource.low) : '--'} />
        <Stat label="收" value={ohlcvSource ? fmt(ohlcvSource.close) : '--'} color={changeColor} />
        <Stat label="量" value={ohlcvSource ? fmtVol(ohlcvSource.volume) : '--'} />
        {/* 悬停时显示视口高低 */}
        {isHovering && crosshairData?.visibleRange && (
          <>
            <Stat label="视高" value={fmt(crosshairData.visibleRange.high)} color="var(--color-up)" />
            <Stat label="视低" value={fmt(crosshairData.visibleRange.low)} color="var(--color-down)" />
          </>
        )}
      </div>

      {/* 第二行：涨跌幅（默认）或 指标值（十字悬停时） */}
      <div className="ohlcv-row">
        {isHovering && crosshairData?.indicators && crosshairData.indicators.length > 0 ? (
          // 十字悬停：显示所有指标值
          crosshairData.indicators.map((ind, i) => (
            <Stat key={`${ind.indicatorId}-${ind.label}-${i}`} label={ind.label} value={fmt(ind.value)} color={ind.color} />
          ))
        ) : (
          // 默认：显示涨跌幅 / 涨跌额
          snapshot && snapshot.prevClose !== undefined && (
            <>
              <Stat label="涨跌幅" value={fmtPct(snapshot.changePercent)} color={changeColor} />
              <Stat label="涨跌额" value={fmt(snapshot.change)} color={changeColor} />
            </>
          )
        )}
      </div>
    </div>
  );
};
```

### 3.10 前后端计算一致性保证

> **核心问题**：前端算轻量指标用于可视化，后端算全量因子用于选股/回测。
> 如何保证同一组 K 线数据，前端算出的 MA5 和后端因子 `ma_cross_5_20` 中的 MA5 值完全一致？

#### 3.10.1 一致性分层

| 层级 | 指标 | 一致性要求 | 验证方式 |
|------|------|-----------|---------|
| **强一致** | MA, EMA, MACD, RSI, KDJ, BOLL, ATR, OBV | 误差 < 1e-6 | 单元测试 + 在线抽样校验 |
| **弱一致** | SAR, VWAP, CCI, DMI, WR, BIAS, TRIX, DMA, ROC, ENE, EXPMA | 误差 < 1e-4 | 单元测试 |
| **不一致（设计上）** | 背离类因子、横截面因子、IC/IR 等 | N/A | 后端独有，前端不实现 |

**为什么 MA/MACD/RSI 需要强一致？**
- 这些是最常用的指标，用户可能在前端看图和后端回测之间切换
- 如果 MA5 数值对不上，用户会质疑系统可靠性
- 算法简单，实现强一致的成本低

#### 3.10.2 一致性保证手段

##### 手段 1：算法同源 — 以 TA-Lib 为金标准

```
后端（Python）：TA-Lib → 手写 fallback（与 TA-Lib 对齐）
前端（TypeScript）：自研实现 → 算法描述与 TA-Lib 完全一致
```

**关键对齐点**：

| 指标 | 对齐要点 |
|------|---------|
| **SMA（简单移动平均）** | 前 N-1 个值为 NaN，第 N 个开始有值 |
| **EMA（指数移动平均）** | 初值 = 前 N 期 SMA，之后用 α = 2/(N+1) 递推（与 TA-Lib 一致） |
| **RSI** | Wilder 平滑（α = 1/N），初值 = 前 N 期平均涨跌 |
| **MACD** | EMA(fast) - EMA(slow)，DEA = EMA(MACD, signal)，柱 = (MACD-DEA)*2 |
| **KDJ** | RSV = (C-Ln)/(Hn-Ln)*100，K = SMA(RSV, k_smooth)，D = SMA(K, d_smooth)，J = 3K-2D |
| **BOLL** | 中轨 = SMA(N)，上轨 = 中轨 + std_dev * STD(N)，下轨 = 中轨 - std_dev * STD(N) |
| **ATR** | Wilder 平滑，TR = max(H-L, |H-C_prev|, |L-C_prev|) |

**为什么不用前端也用 TA-Lib（wasm）？**
- 增加包体积（TA-Lib wasm ~500KB）
- 19 个指标手写代码量不大（约 1000 行）
- 手写实现更可控，可按需优化

##### 手段 2：单元测试 — 黄金数据集

```
测试数据集：3 只股票 × 3 种周期 × 500 根 K线 = 4500 条测试用例
          （SH.600000 日线、SZ.000001 60分钟、HK.00700 30分钟等）

后端输出：TA-Lib 计算的 19 个指标值（JSON 文件，作为黄金标准）
前端测试：读取相同 K 线数据，计算后与黄金标准逐根对比
断言：强一致指标 |前端 - 后端| < 1e-6，弱一致指标 < 1e-4
```

```typescript
// 测试示例：MA 一致性
import { ma } from '@market-data/indicator/ma';
import goldenData from './golden/ma_golden.json';

describe('MA 前后端一致性', () => {
  it('SH.600000 日线 MA5 与 TA-Lib 误差 < 1e-6', () => {
    const klineData = goldenData.kline;
    const expected = goldenData.ma5;  // 后端 TA-Lib 输出
    const result = ma(klineData, 5);
    
    expect(result.length).toBe(expected.length);
    for (let i = 0; i < result.length; i++) {
      if (isNaN(expected[i].value)) {
        expect(isNaN(result[i].value)).toBe(true);
      } else {
        expect(Math.abs(result[i].value - expected[i].value)).toBeLessThan(1e-6);
      }
    }
  });
});
```

##### 手段 3：在线抽样校验（开发模式）

开发环境下，每隔 N 次指标计算，随机抽取一根 K 线的某个指标值，
通过 API 与后端计算结果对比。不一致时在 console 输出警告。

```typescript
// 仅在 dev 模式启用
if (import.meta.env.DEV) {
  let calcCount = 0;
  
  export async function verifyConsistencySpotCheck(
    indicatorId: string,
    klineData: KLineDataPoint[],
    params: Record<string, number>,
    frontendResult: number,
    dataIndex: number,
  ) {
    calcCount++;
    if (calcCount % 100 !== 0) return;  // 每 100 次抽 1 次
    
    try {
      const backendResult = await api.getFactorValue({
        code: klineData[0].code,
        factor: indicatorId,
        time_key: klineData[dataIndex].time_key,
        params,
      });
      
      const diff = Math.abs(frontendResult - backendResult);
      if (diff > 1e-6) {
        console.warn(
          `[指标一致性警告] ${indicatorId} 第 ${dataIndex} 根 ` +
          `前端=${frontendResult} 后端=${backendResult} 误差=${diff}`,
        );
      }
    } catch {
      // 网络错误忽略，不影响用户体验
    }
  }
}
```

##### 手段 4：NaN 边界处理一致

| 边界情况 | 处理方式 |
|---------|---------|
| **数据不足** | 前 N-1 根为 NaN（与 TA-Lib 一致） |
| **零成交量** | 成交量为 0 时，VWAP/OBV 等的处理 |
| **停牌/缺值** | 直接跳过，不参与计算（用前值？还是 NaN？需与后端对齐） |
| **除权除息** | 前复权数据计算，后端用同样的复权数据 |

#### 3.10.3 不一致的预期与说明

以下情况允许不一致，不属于 bug：

1. **数据精度差异**：浮点数计算误差 < 1e-6 属于正常
2. **边界值处理**：前 N 根数据不足时的 NaN 行为
3. **算法版本差异**：后端升级 TA-Lib 版本后，前端需要同步更新
4. **数据来源差异**：前端用本地缓存数据，后端用最新数据库数据（可能有细微差异）

---

### 3.11 指标工具栏两行布局设计

> **问题**：现有 8 个指标按钮一行可以放下，但扩展到 19 个后一行放不下。
> 需要设计两行布局，同时不与周期按钮和设置图标冲突。

#### 3.11.1 现有布局分析

**当前 KLineToolbar 一行结构**：
```
[MA MACD RSI KDJ BOLL SAR VWAP ATR] | [1分 3分 5分 15分 30分 60分 日 周 月 季 年] | [设置]
   指标组（8个）                           周期组（11个）                        设置按钮
```

**问题**：
- 19 个指标按钮一行约需 400-500px 宽度
- 周期组 11 个按钮约需 300px
- 设置按钮约 60px
- 总宽度约 800px，小屏幕（<1200px）会换行错乱

#### 3.11.2 推荐方案：指标两行 + 周期设置右侧固定

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  第一行：MA  MACD  RSI  KDJ  BOLL  SAR  VWAP  ATR   │  周期组  [设置]     │
│  第二行：EMA  ENE  EXPMA  OBV  WR  CCI  DMI  BIAS  │                        │
│           TRIX  DMA  ROC                          │                        │
└─────────────────────────────────────────────────────────────────────────────┘
   左侧：指标按钮组（两行，可滚动）        右侧：周期 + 设置（固定，不换行）
```

**布局特点**：
- 左侧指标区：两行，最多显示 19 个按钮
- 右侧功能区：周期按钮 + 设置图标，垂直居中，始终在右侧
- 左右之间用分隔线分开
- 超窄屏（<600px）时指标区可横向滚动

#### 3.11.3 指标分组与排序

**第一行：常用高频指标（8个 = 现有保留）**
MA | MACD | RSI | KDJ | BOLL | SAR | VWAP | ATR

**第二行：扩展指标（11个 = 新增）**
EMA | ENE | EXPMA | OBV | WR | CCI | DMI | BIAS | TRIX | DMA | ROC

**排序原则**：
1. 使用频率高的放第一行
2. 同类型指标放一起（如趋势类、量能类、震荡类）
3. 第一行 8 个 = 现有指标，保证向后兼容

#### 3.11.4 实现方案

```tsx
// KLineToolbar.tsx
export const KLineToolbar: React.FC<KLineToolbarProps> = ({ className }) => {
  const indicators = useKLineDataStore((s) => s.indicators);
  const toggleIndicator = useKLineDataStore((s) => s.toggleIndicator);
  const currentPeriod = useKLineDataStore((s) => s.currentPeriod);
  const setCurrentPeriod = useKLineDataStore((s) => s.setCurrentPeriod);
  const [settingsOpen, setSettingsOpen] = useState(false);

  return (
    <div className={cn('flex h-auto items-stretch gap-1', className)}>
      {/* 左侧：指标按钮组（两行） */}
      <div className="flex flex-col gap-0.5 rounded bg-deep-space/60 p-1">
        {/* 第一行：常用指标 */}
        <div className="flex items-center gap-0.5">
          {INDICATOR_ROW_1.map((btn) => (
            <IndicatorButton key={btn.type} type={btn.type} label={btn.label} />
          ))}
        </div>
        {/* 第二行：扩展指标 */}
        <div className="flex items-center gap-0.5">
          {INDICATOR_ROW_2.map((btn) => (
            <IndicatorButton key={btn.type} type={btn.type} label={btn.label} />
          ))}
        </div>
      </div>

      {/* 分隔线 */}
      <div className="mx-0.5 h-auto w-px self-stretch bg-border/60" />

      {/* 右侧：周期 + 设置（垂直居中） */}
      <div className="flex flex-1 items-center justify-between gap-1">
        {/* 周期按钮组 */}
        <div className="flex items-center gap-0.5 rounded bg-deep-space/60 p-0.5" role="tablist">
          {KLINE_PERIOD_OPTIONS.map((p) => (
            <PeriodButton key={p.value} period={p.value} label={p.label} />
          ))}
        </div>

        {/* 设置按钮 */}
        <button
          type="button"
          onClick={() => setSettingsOpen(true)}
          className="flex items-center gap-1 rounded border border-border bg-deep-space/60 px-2 py-1 text-[10px] text-text-secondary hover:text-text-primary"
        >
          <Settings className="h-3 w-3" />
          <span>设置</span>
        </button>
      </div>

      <KLineSettingsPanel open={settingsOpen} onOpenChange={setSettingsOpen} />
    </div>
  );
};
```

#### 3.11.5 响应式策略

| 屏幕宽度 | 布局方式 |
|---------|---------|
| **>= 1200px** | 完整两行布局，所有按钮可见 |
| **800-1200px** | 周期按钮精简（去掉"季/年"等低频周期） |
| **600-800px** | 指标区横向滚动，周期只显示常用 5 个 |
| **< 600px** | 指标只显示第一行，第二行滚动查看；周期变下拉 |

#### 3.11.6 与 Markers 工具栏的关系

从参考截图看，K线图下方还有一行 Markers 工具栏：
```
Markers: [● 因子信号 (81)] [● 策略信号] [● 持仓买卖 (7)] [● 风险事件] [● 回测交易] [● 预警事件]
```

**整体垂直布局**：
```
┌──────────────────────────────────────────┐
│  OHLCVBar（顶部信息栏，两行）             │
├──────────────────────────────────────────┤
│  KLineToolbar（指标两行 + 周期 + 设置）   │
├──────────────────────────────────────────┤
│                                          │
│  K线主图 + 副图（LWC chart）              │
│                                          │
├──────────────────────────────────────────┤
│  Markers 工具栏（一行）                   │
└──────────────────────────────────────────┘
```

---

## 四、集成到 KLineChartEngine

### 4.1 引擎内部集成

```typescript
// KLineChartEngine.tsx
export function KLineChartEngine({
  data,
  chartType = 'candlestick',
  showVolume = true,
  overlayIndicators = [],          // 叠加指标数据
  independentIndicators = [],      // 独立副图数据
  onCrosshairUpdate,               // crosshair 回调（向上传递给 OHLCVBar）
  onViewportNeedMoreData,          // 视口左侧边界触发更多数据
  ...
}: KLineChartEngineProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const labelsRef = useRef<CrosshairLabelsHandle>(null);
  const timeLabelRef = useRef<TimeLabelHandle>(null);

  // 管理器 refs
  const paneManagerRef = useRef<PaneManager | null>(null);
  const indMgrRef = useRef<IndependentIndicatorManager | null>(null);
  const crosshairMgrRef = useRef<CrosshairManager | null>(null);
  const overlayMgrRef = useRef<OverlayManager | null>(null);
  const volumeMgrRef = useRef<VolumeManager | null>(null);

  // ── 初始化 chart + 管理器 ──
  useEffect(() => {
    if (!containerRef.current) return;
    const container = containerRef.current;

    const chart = createChart(container, {
      width: container.clientWidth,
      height: 500,  // 初始高度，后续根据副图数量调整
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        panes: { enableResize: true },  // 允许拖拽调整 pane 高度
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: {
          style: 2,  // dashed
          labelBackgroundColor: '#3b82f6',  // 时间轴标签蓝色背景
          labelTextColor: '#ffffff',
        },
        horzLine: { style: 2 },
      },
      // ...
    });

    chartRef.current = chart;

    // 初始化管理器
    paneManagerRef.current = new PaneManager(chart);
    crosshairMgrRef.current = new CrosshairManager(chart, mainSeries, containerRef);
    overlayMgrRef.current = new OverlayManager(chart, crosshairMgrRef.current);
    volumeMgrRef.current = new VolumeManager(chart, crosshairMgrRef.current);
    indMgrRef.current = new IndependentIndicatorManager(
      chart, paneManagerRef.current, crosshairMgrRef.current,
    );

    // 订阅 crosshair
    const unsub = crosshairMgrRef.current.subscribe((data, labels) => {
      // 更新十字标签（命令式，零 React 重渲染）
      labelsRef.current?.update(labels);
      // 更新底部时间标签
      if (data?.time_key && data?.cursorPoint) {
        timeLabelRef.current?.update(data.time_key, data.cursorPoint.x);
      } else {
        timeLabelRef.current?.update(null, null);
      }
      // 向上传递（用于 OHLCVBar React 组件）
      onCrosshairUpdate?.(data);
    });

    // 订阅视口变化（左侧边界触发加载更多）
    chart.timeScale().subscribeVisibleLogicalRangeChange(handleVisibleRangeChange);

    return () => {
      unsub();
      indMgrRef.current?.destroy();
      overlayMgrRef.current?.destroy();
      volumeMgrRef.current?.destroy();
      crosshairMgrRef.current?.destroy();
      paneManagerRef.current?.destroy();
      chart.remove();
    };
  }, []);

  // ── 独立指标变化时同步 ──
  useEffect(() => {
    indMgrRef.current?.syncIndicators(independentIndicators);
  }, [independentIndicators]);

  // ── 叠加指标变化时同步 ──
  useEffect(() => {
    overlayMgrRef.current?.syncOverlays(overlayIndicators);
  }, [overlayIndicators]);

  return (
    <div ref={containerRef} className="kline-chart-container relative">
      {/* LWC chart canvas 自动渲染在此容器内 */}

      {/* HTML Overlay: 各 pane 内指标线数值标签 */}
      <CrosshairLabels ref={labelsRef} />

      {/* HTML Overlay: 底部时间轴标签 */}
      <CrosshairTimeLabel ref={timeLabelRef} />
    </div>
  );
}
```

### 4.2 外部使用方式

```tsx
// KLineChartArea.tsx
function KLineChartArea() {
  const { code, period } = useParams();
  const { data } = useTieredKLineFetch(code, period);
  
  // 指标状态（实际用 zustand store）
  const [activeOverlay, setActiveOverlay] = useState<string[]>(['MA']);
  const [activeIndependent, setActiveIndependent] = useState<string[]>(['MACD', 'RSI']);
  const [crosshairData, setCrosshairData] = useState<CrosshairDataPoint | null>(null);

  // 计算指标（useMemo 缓存）
  const { overlayLines, independentResults } = useIndicatorCalculation(data, {
    activeOverlay,
    activeIndependent,
  });

  const snapshot = useMemo(() => computeSnapshot(data), [data]);

  return (
    <div className="kline-area flex flex-col">
      {/* 顶部 OHLCV 信息栏 */}
      <OHLCVBar snapshot={snapshot} crosshairData={crosshairData} />

      {/* K线图引擎 */}
      <KLineChartEngine
        data={data}
        overlayIndicators={overlayLines}
        independentIndicators={independentResults}
        onCrosshairUpdate={setCrosshairData}
        onViewportNeedMoreData={(earliestTime) => {
          // 触发加载更多历史数据
          prefetchMoreHistory(code, period, earliestTime);
        }}
      />
    </div>
  );
}
```

---

## 五、性能优化策略

| 优化点 | 策略 | 预期收益 |
|--------|------|---------|
| **命令式 DOM 更新** | crosshair 移动时只更新 DOM style/innerHTML，不触发 React 重渲染 | 60fps 流畅移动 |
| **DOM 元素复用** | CrosshairLabels 复用已有 div，只增删差量 | 减少 DOM 抖动 |
| **pane 偏移缓存** | crosshair 移动时缓存 paneRect，pane 高度变化时才重新计算 | 减少 layout thrashing |
| **全量重建 + 增量更新** | ID 集合变化时全量重建，数据变化时只更新 setData | 兼顾可靠性和性能 |
| **LWC 虚拟化** | 利用 LWC 内置的虚拟化渲染 | 大数据量下仍流畅 |
| **指标计算缓存** | useMemo 缓存指标计算结果，K线数据不变时不重算 | 减少重复计算 |
| **批量 setData** | 指标数据变化时批量更新，避免多次单条更新 | 减少重绘次数 |

---

## 六、实施路线图

### Phase 1：基础能力（核心联动）

| 任务 | 说明 | 预计工作量 |
|------|------|-----------|
| PaneManager | 实现 pane 增删改管理 | 小 |
| CrosshairManager 增强 | 支持多 pane 数据提取 + label 位置计算 + series 注册 | 中 |
| CrosshairLabels | 各 pane 内指标线数值标签 + 堆叠算法 | 中 |
| TimeLabel | 底部时间轴蓝色胶囊标签 | 小 |
| OHLCVBar 增强 | 十字悬停切换显示 OHLCV + 所有指标值（两行） | 小 |
| KLineToolbar 两行布局 | 指标按钮两行，第一行8个常用+第二行11个扩展 | 小 |

**交付物**：主图 + 成交量 + 叠加指标 + 十字光标 + 三层 UI 全联动

### Phase 2：独立指标副图

| 任务 | 说明 | 预计工作量 |
|------|------|-----------|
| IndependentIndicatorManager | 独立指标 pane 管理（同步/更新/销毁） | 中 |
| 指标计算层 | 19 个指标的计算函数（7 overlay + 12 independent） | 大 |
| 指标注册表 | indicatorRegistry + useIndicatorCalculation hook | 中 |
| MACD 指标适配 | DIF/DEA + 柱状图 | 小 |
| RSI/KDJ 指标适配 | RSI 线 + K/D/J 三条线 | 小 |
| ATR/OBV/WR/CCI/BOLL/SAR/VWAP | 单系列指标，批量实现 | 中 |
| DMI/BIAS/TRIX/DMA/ROC/EMA/ENE/EXPMA | 多系列指标，批量实现 | 中 |
| 一致性单元测试 | 黄金数据集 + 前后端逐根对比 | 中 |

**交付物**：19 个指标全部可用 + 前后端一致性验证通过

### Phase 3：交互增强

| 任务 | 说明 |
|------|------|
| Pane 拖拽调整高度 | 利用 LWC v5 `enableResize` |
| 指标配置面板增强 | 新增 11 个指标的参数配置 |
| 指标排序 | 拖动调整子图顺序 |
| 指标预设 | 常用指标组合一键切换 |
| 全屏模式 | K线图全屏显示 |
| 在线抽样校验 | dev 模式下的一致性抽查 |

---

## 七、关键文件映射（旧 → 新）

| 旧项目文件 | 新项目对应位置 | 复用策略 |
|-----------|---------------|---------|
| `features/indicators/indicatorRegistry.ts` | `domains/market-data/indicator/indicatorRegistry.ts` | 移植计算函数，重写类型定义 |
| `features/kline/useIndicatorCalculation.ts` | `domains/market-data/hooks/useIndicatorCalculation.ts` | 逻辑复用，适配新数据结构 |
| `features/kline/core/PaneManager.ts` | `domains/market-data/engine/core/PaneManager.ts` | 直接复用，改动小 |
| `features/kline/components/CrosshairTooltip.tsx` | `domains/market-data/components/CrosshairTooltip.tsx` | 复用核心逻辑，MUI → Tailwind |
| `features/kline/components/CrosshairLabels.tsx` | `domains/market-data/components/CrosshairLabels.tsx` | 复用核心逻辑 |
| `features/kline/components/OHLCVBar.tsx` | `domains/market-data/components/OHLCVBar.tsx` | 已有，增强十字悬停 |
| `features/kline/KLineChart.tsx` | `domains/market-data/engine/KLineChartEngine.tsx` | 引擎层集成 |
| `features/kline/KLineView.tsx` | `domains/market-data/components/KLineChartArea.tsx` | 容器层 |
| `stores/useIndicatorStore.ts` | `domains/market-data/store/useIndicatorStore.ts` | 新建 zustand store |

---

## 八、风险与注意事项

| 风险 | 影响 | 应对策略 |
|------|------|---------|
| **pane 重索引与 series 映射错位** | 删除中间 pane 后，pane 索引变化 | ID 集合变化时全量重建，简单可靠 |
| **priceToCoordinate 返回 null** | 标签不显示 | 增加 null 检查，跳过该标签 |
| **getBoundingClientRect 触发 reflow** | 高频 crosshair 下卡顿 | 缓存 pane 偏移，pane resize 时才失效 |
| **多指标标签重叠严重** | 视觉混乱 | 垂直堆叠算法 + 最大标签数限制（如 10 个） |
| **Tooltip 边缘翻转判断不准** | Tooltip 被裁剪 | 先用估算值快速计算，再用实际测量值微调 |
| **LWC v5 pane API 稳定性** | 版本升级可能破坏 | 锁定 LWC 版本，升级前充分测试 |
| **副图太多导致 canvas 过高** | 性能下降 + 布局问题 | 限制最大副图数量（6 个），超出提示 |

---

## 九、总结

### 核心设计思想

> **用 LWC v5 原生多 Pane 替代多 Chart 实例**（零同步开销），
> **用 `__seriesId` 标记串联所有 series**（统一 crosshair 识别），
> **用命令式 DOM 更新处理高频十字移动**（零 React 重渲染），
> **用三层 UI 分散信息不遮挡主图**（顶部 OHLCVBar + 旁侧 Labels + 底部 TimeLabel），
> **用黄金数据集保证前后端一致**（TA-Lib 为金标准，单元测试 + 抽样校验）。

### 一句话概括

> 单 Canvas 多 Pane，原生同步零开销；
> 十九指标全覆盖，叠加副图一套框架；
> 三层 UI 不遮挡，顶栏旁标底日期；
> 前后一致有保障，金标准 + 单元测。
