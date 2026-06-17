# lianghua K线面板优化设计文档

> **版本**：v1.3.1
> **日期**：2026-06-17
> **范围**：前端 K 线工作台重构 + 因子系统叠加 + 8领域集成（无缠论）+ 行业辩论验证
> **依赖**：Lightweight Charts v5、React 18、FastAPI、TradingView UI 对标
> **核心特色**：K线工作台 + 因子系统 + 多领域叠加交互 + 行业实践对齐

---

## 目录

- [0. 文档约定](#0-文档约定)
- [1. 背景与目标](#1-背景与目标)
- [2. 调研结论与业界对标](#2-调研结论与业界对标)
- [3. 整体架构设计](#3-整体架构设计)
- [4. 模块 A：十字光标与基础视觉](#4-模块-a十字光标与基础视觉)
- [5. 模块 B：因子系统叠加（核心）](#5-模块-b因子系统叠加核心)
- [6. 模块 C：领域叠加交互](#6-模块-c领域叠加交互)
- [7. 模块 D：周期与导航](#7-模块-d周期与导航)
- [8. 模块 E：架构重构](#8-模块-e架构重构)
- [9. P0 Bug 修复清单（10 项）](#9-p0-bug-修复清单10-项)
- [10. 实施路线图](#10-实施路线图)
- [11. 风险与注意事项](#11-风险与注意事项)
- [12. 附录 A：行业辩论与验证](#12-附录-a行业辩论与验证)
- [13. 附录 B：因子系统完整列表（29 个）](#13-附录-b因子系统完整列表29-个)
- [14. 附录 C：多周期背离检测对照表](#14-附录-c多周期背离检测对照表)

---

## 0. 文档约定

### 0.1 关键决策（已与用户确认）

| 编号 | 决策项 | 选择 | 说明 |
|---|---|---|---|
| Q1 | 中枢数据来源 | **移除** | 本期不做缠论，聚焦因子系统 |
| Q2 | 因子叠加方式 | **多因子评分 + 可视化** | 多周期背离检测 + 因子评分 |
| Q3 | 支撑阻力显示 | **布林带 + VWAP + Pivots** | 动态支撑阻力区间 |
| Q4 | 多级别显示策略 | **多周期因子评分** | 1F/5F/30F/日线 因子共振 |
| Q5 | 十字光标 | **默认 Magnet** | 吸附 K 线 OHLC |
| Q6 | OHLC 显示 | **固定栏 + 浮动 tooltip** | 双模式 |
| Q7 | 主题与涨跌色 | **暗色 + A股红涨绿跌** | 可切换 |
| Q8 | 新闻面板 | **K线标记 + 点击弹出** | 本期不做独立面板 |
| Q9 | 多股票叠加 | **5只** | 颜色区分上限 |
| Q10 | 多股票模式 | **百分比归一化** | 基准日 = 可见范围第一根 |
| Q11 | 叠加股切换 | **点击切换为主图** | 当前主图加入叠加 |
| Q12 | 日K → 分时 | **双击 K 线 → 分时面板** | 用1分钟数据填充 |
| Q13 | 多周期同列 | **本期不做** | 预留接口 |
| Q14 | 文档范围 | **前端 + 因子系统 + 各领域** | 不含缠论 |
| Q15 | 文档输出 | `docs/K线面板/` | 可下载 |

### 0.2 术语表

| 术语 | 说明 |
|---|---|
| **LWC** | Lightweight Charts（TradingView 开源图表库） |
| **Primitive** | LWC v5 的自定义图元插件接口（`ISeriesPrimitive`） |
| **Pane** | LWC v5 的图表面板（单 chart 多 pane） |
| **Marker** | LWC v5 的 K 线标记（箭头/圆点/方块） |
| **因子** | 技术指标（MA/MACD/RSI/KDJ/ATR等） |
| **多周期共振** | 多个时间周期同时出现买入/卖出信号 |
| **背离** | 价格创新高/低，但指标未创新高/低 |
| **支撑阻力** | 布林带/VWAP/Pivots 动态区间 |
| **枢轴点** | 局部高/低点（Pivot Point），用于精确背离检测 |

---

## 1. 背景与目标

### 1.1 现状痛点

基于对 `lianghua/frontend/src/features/kline/` 的彻底分析，当前 K 线面板存在以下问题：

#### 1.1.1 功能性 Bug（P0，共 10 项）

| # | Bug | 文件:行号 | 影响 |
|---|---|---|
| B1 | `setCurrentKlineType` 全项目无调用者 | `useStockStore.ts:80` | 事件系统永远按日线查询 |
| B2 | `NotePanel.handleCreate` 不传 `time_key` | `NotePanel.tsx:118` | 笔记无法绑定 K 线 |
| B3 | `onLocateKLine` 回调仅 `console.log` | `KLineView.tsx:127` | 定位功能无效 |
| B4 | `OverlayStockState.mode` 写死 `'absolute'` | `KLineView.tsx:287` | 归一化模式死代码 |
| B5 | WebSocket 实时信号不追加到 markers | `useEventMarkers.ts:135` | 实时信号不在 K 线显示 |
| B6 | LWC v5 `series.setMarkers()` 已废弃 | `KLineChart.tsx:619` | 未来 v6 升级会 break |
| B7 | `key={independentResults...}` 强刷 chart | `KLineView.tsx:444` | 增删指标时丢失缩放状态 |
| B8 | IndicatorPopover 颜色/线型选择器无效 | `IndicatorPopover.tsx:320` | 用户改色后无变化 |
| B9 | HK/US 看到 A 股红涨绿跌 | `CandlestickAdapter.ts` | 国际化体验差 |
| B10 | 5 处死代码 | 见 §8.3 | 维护负担 |

#### 1.1.2 体验缺陷（P1，共 12 项）

| # | 问题 | 影响 |
|---|---|
| U1 | Crosshair 非磁吸 | 体验不流畅 |
| U2 | 无 `chart.subscribeClick` | 所有 markers 不可点击 |
| U3 | 叠加股 chip 点击仅删除 | 多股对比操作繁琐 |
| U4 | 周期切换无快捷入口 | 至少两步操作 |
| U5 | OHLCVBar 与 CrosshairTooltip 冗余 | 视觉重复 |
| U6 | 叠加股无最大数量限制 | 性能风险 |
| U7 | HK/US 颜色未按市场反色 | 国际化体验差 |
| U8 | `tradingHours` 仅 A 股硬编码 | HK/US 分时图不准 |
| U9 | `pricePrecision` 未传入 | HK 股价精度丢失 |
| U10 | `priceLimitPercent` 未用于绘制 | A 股涨停视觉提示缺失 |
| U11 | CrosshairLabels 多指标堆叠遮挡 | 视觉拥挤 |
| U12 | 切换图表类型时 crosshair 状态丢失 | 切换顿挫感 |

#### 1.1.3 架构问题

- `KLineChart.tsx` 单文件 **1058 行**，职责过多
- 各领域 markers 在 `KLineView` 手动合并，无统一 abstraction
- 颜色硬编码散落各处
- `useStockStore` 同时管 6 个不相关领域

### 1.2 设计目标

> **画面优美 · 可交互 · 灵活叠加 · 因子驱动 · 行业对齐**

| 目标 | 具体含义 | 验收标准 |
|---|---|---|
| **画面优美** | 专业终端级视觉 | 对标 TradingView Pro / 富途牛牛 |
| **可交互** | 所有 marker 可点击下钻 | 交易/事件/笔记/因子 全部可点击 |
| **灵活叠加** | 6 大领域统一叠加层 | 可独立开关，单层刷新不影响其他 |
| **因子驱动** | 多因子评分 + 可视化 | K 线面板显示因子信号 + 评分 |
| **多周期共振** | 1F/5F/30F/日线 因子评分 | 多周期同时出现信号时高亮 |
| **行业对齐** | 设计决策经过行业验证 | 附录 A 辩论验证通过 |

### 1.3 范围与排除

**包含**：
- 前端 K 线工作台全部重构（模块 A–E）
- 因子系统叠加（多因子评分 + 可视化）
- 8 领域 markers 统一管理
- 10 个 P0 Bug 修复方案
- **新增**：行业辩论与验证（附录 A）

**排除**（本期不做）：
- 缠论/中枢（用户明确移除）
- 多周期同列（预留接口）
- 独立新闻面板（用详情浮窗替代）
- 实盘交易下单

---

## 2. 调研结论与业界对标

### 2.1 主流产品功能对比表

| 维度 | TradingView | 富途牛牛 | 同花顺 | **本系统目标** |
|---|---|---|---|---|
| 十字光标 | Magnet + Normal | 十字线摘要 | 顶部固定栏 | **Magnet 默认 + 固定栏** |
| 因子叠加 | Pine Script 指标 | 内置因子系统 | 因子评分 | **多因子评分 + 可视化** |
| 多周期共振 | 多时间框架分析 | 多周期同列 | 多周期联动 | **多周期因子评分共振** |
| 交易记录叠加 | 三角箭头 | 买卖打点 | 五彩 K 线 | **箭头 + 持仓色块** |
| 新闻/事件标记 | 事件标记 | 新闻关联 | 信息地雷 | **信息地雷模式** |
| 多股票叠加 | 多品种 | 品种叠加 | 叠加后归一化 | **5 只上限 + 归一化** |

### 2.2 因子系统对标

#### 2.2.1 多因子评分体系（行业实践）

**华泰证券 / 聚宽 / 米筐行业实践**（来源：知乎《量化投研之多因子模型的步骤梳理》）：

```
多因子评分标准流程：
1. 数据预处理
   - 离群值处理（MAD / 3σ / 百分位法）
   - 标准化（z-score）: z = (x - μ) / σ
   
2. 单因子检验
   - IC 分析：IC = corr(factor_exp, next_return)
   - IC 均值 > 0.02：显著
   - IC 标准差 < 0.1：稳定
   - IR = IC_mean / IC_std：有效性
   
3. 因子合成
   - 等权合成（V1.0 简化版）
   - IC 均值加权（V1.5 增强版）
   - IR_IC 加权（V1.5 增强版）
   - 最大化复合 IR（V2.0 高级版）
   
4. 个股打分
   - 标准化因子值 × 因子权重 → 总分
   - 按总分排序选股（前 30%）
```

**本系统实现（V1.0 简化版 + V1.5 增强计划）**：

```python
# V1.0：简单加权（透明、易理解）
factor_scores = {
    "MACD金叉": {"score": 2, "direction": "long"},
    "RSI超卖(<30)": {"score": 1, "direction": "long"},
    "放量突破": {"score": 2, "direction": "long"},
}
total_score = sum(factor_scores[factor_name]["score"] 
                for factor_name in active_factors)

# V1.5 增强：因子标准化 + IC 加权
from scipy.stats import zscore
import numpy as np

# 1. 因子标准化（z-score）
factor_values_normalized = {
    name: zscore(np.array(values)) 
    for name, values in factor_values.items()
}

# 2. IC 加权（基于历史 IC 均值）
factor_weights = {
    "MACD": 0.05,   # IC_mean = 0.05
    "RSI": 0.03,    # IC_mean = 0.03
    "volume": 0.04, # IC_mean = 0.04
}

# 3. 加权总分
total_score = sum(
    factor_values_normalized[name] * weight 
    for name, weight in factor_weights.items()
)
```

#### 2.2.2 多周期背离检测（行业实践）

**同花顺 / 通达信 / TradingView Pine Script 行业实践**（来源：GitHub fmzquant/RSI动态背离量化策略）：

```
精确背离检测算法（枢轴点法）：
1. 枢轴点检测
   - 使用左右各 N 周期滑动窗口（默认 5）
   - 检测局部高点和低点：pivotlow(rsi, left, right)
   
2. 时间间隔验证
   - 确保枢轴点间隔在有效范围内（默认 5-60 根 K 线）
   - 避免过时信号
   
3. 背离确认
   - 看涨背离：价格创新低（lower low）AND RSI 形成更高低点（higher low）
   - 看跌背离：价格创新高（higher high）AND RSI 形成更低高点（lower high）
   
4. 可视化
   - 在图表上标记背离信号
   - 连接枢轴点画线
```

**本系统实现（V1.0 简化版 → V1.5 精确版）**：

```typescript
// V1.0：简化背离检测（近期高低点比较）
function useDivergenceDetectionV10(code: string, period: KLinePeriod) {
  const klineData = useKLineQuery(code, period);
  const macd = useIndicatorCalc('MACD', klineData);
  const rsi = useIndicatorCalc('RSI', klineData);
  
  // 简化：比较最近 20 根 K 线的高低点
  const priceHigh = getRecentHigh(klineData, 20);
  const macdHigh = getRecentHigh(macd, 20);
  
  const topDivergence = 
    priceHigh.current > priceHigh.previous &&
    macdHigh.current <= macdHigh.previous;
  
  return { topDivergence, bottomDivergence };
}

// V1.5：精确背离检测（枢轴点法，对齐行业实践）
function useDivergenceDetectionV15(code: string, period: KLinePeriod) {
  const klineData = useKLineQuery(code, period);
  const rsi = useIndicatorCalc('RSI', klineData, { period: 14 });
  
  // 1. 枢轴点检测（左右各 5 周期）
  const pivotLow = usePivotDetection(rsi, 5, 5, 'low');
  const pivotHigh = usePivotDetection(rsi, 5, 5, 'high');
  
  // 2. 时间间隔验证（5-60 根 K 线）
  const validPivots = filterByTimeRange(pivotLow, 5, 60);
  
  // 3. 背离确认
  const bullishDivergence = detectBullishDivergence(
    klineData, rsi, validPivots.low
  );
  const bearishDivergence = detectBearishDivergence(
    klineData, rsi, validPivots.high
  );
  
  return { bullishDivergence, bearishDivergence };
}

// 枢轴点检测算法
function usePivotDetection(
  values: number[], 
  left: number, 
  right: number, 
  type: 'low' | 'high'
): PivotPoint[] {
  const pivots: PivotPoint[] = [];
  
  for (let i = left; i < values.length - right; i++) {
    const window = values.slice(i - left, i + right + 1);
    const center = values[i];
    
    if (type === 'low' && center === Math.min(...window)) {
      pivots.push({ index: i, value: center, time: klineData[i].time });
    }
    if (type === 'high' && center === Math.max(...window)) {
      pivots.push({ index: i, value: center, time: klineData[i].time });
    }
  }
  
  return pivots;
}
```

**辩论结论**（详见附录 A）：
- ✅ V1.0 简化版可接受（快速上线）
- ⚠️ V1.5 必须升级为枢轴点法（提高精确度）
- 📅 实施计划：V1.0 用简化版，V1.5（Week 4-5）升级为精确版

---

## 3. 整体架构设计

### 3.1 模块分层

```
┌─────────────────────────────────────────────────────────────┐
│  交互层 (Interaction Layer)                                  │
│  CrosshairManager | ClickManager | KeyBinder           │
├─────────────────────────────────────────────────────────────┤
│  因子叠加层 (Factor Overlay Layer)                          │
│  ┌──────────┬──────────┬──────────┐                  │
│  │  Factor   │  Event   │  News    │                  │
│  │  Score    │  Marker   │  Marker   │      ...         │
│  └──────────┴──────────┴──────────┘                  │
├─────────────────────────────────────────────────────────────┤
│  Domain 叠加层 (Domain Overlay Layer)                     │
│  ┌──────────┬──────────┬──────────┬──────────┐          │
│  │  Trade   │  Event   │  Note    │ Strategy  │          │
│  │  Overlay  │  Overlay  │  Overlay  │  Overlay   │  ...     │
│  └──────────┴──────────┴──────────┴──────────┘          │
├─────────────────────────────────────────────────────────────┤
│  Primitive 层 (LWC v5 ISeriesPrimitive)                     │
│  PositionBandPrimitive | NewsIconPrimitive | AnchoredText  │
├─────────────────────────────────────────────────────────────┤
│  Chart 内核 (LWC v5 单 chart 多 pane)                        │
│  ChartCore | MainSeriesManager | VolumeManager             │
├─────────────────────────────────────────────────────────────┤
│  状态层 (State Layer)                                        │
│  useKLineDataStore | useFactorScoreStore | ...               │
└─────────────────────────────────────────────────────────────┘
```

### 3.2 KLineChart.tsx 拆分方案（修复 A1）

当前 `KLineChart.tsx` 1058 行单体文件拆分为 8 个职责单一的模块：

| 新文件 | 职责 | 对应原代码 |
|---|---|---|
| `core/ChartCore.ts` | chart 创建/配置 | `KLineChart.tsx:262-306` |
| `core/MainSeriesManager.ts` | 主图 series 管理 | `:239-251` |
| `core/VolumeManager.ts` | 成交量 series 管理 | `:563-592` |
| `core/IndicatorPaneManager.ts` | 指标管理 | `:631-675` |
| `core/FactorOverlayManager.ts` | **因子叠加管理（新增）** | — |
| `core/MarkerManager.ts` | 统一 markers 管理 | `:594-629` |
| `core/CrosshairManager.ts` | crosshair 事件 | `:322-427` |
| `KLineChart.tsx`（瘦身后） | 组装上述模块 | — |

### 3.3 统一 markers 管理器设计（修复 B6 + 500 限制缓解）

```typescript
// core/MarkerManager.ts
class MarkerManager {
  private providers = new Map<string, MarkerProvider>();
  private markersPrimitive: ISeriesMarkersApi | null = null;
  private clusteringEnabled = true;
  private clusteringThreshold = 500; // createSeriesMarkers 限制
  
  register(provider: MarkerProvider): void {
    this.providers.set(provider.id, provider);
    this.refresh();
  }
  
  updateProvider(id: string): void {
    if (!this.providers.has(id)) return;
    this.refresh();
  }
  
  private refresh(): void {
    const allMarkers = Array.from(this.providers.values())
      .flatMap(p => p.getMarkers());
      
    // 策略 1：聚类（>500 时启用）
    const finalMarkers = allMarkers.length > this.clusteringThreshold
      ? this.clusterMarkers(allMarkers)
      : allMarkers;
      
    // 策略 2：使用 createSeriesMarkers（v5 API）
    if (this.markersPrimitive) {
      this.markersPrimitive.setMarkers(finalMarkers);
    }
  }
  
  // markers 聚类（>1000 时启用 ISeriesPrimitive 降级）
  private clusterMarkers(markers: SeriesMarker[]): SeriesMarker[] {
    if (markers.length > 1000) {
      console.warn('[MarkerManager] >1000 markers, consider using ISeriesPrimitive');
      // 降级：仅显示高优先级 markers
      return markers.filter(m => m.priority === 'high');
    }
    
    // 聚类：相近时间点的 markers 合并为一个
    const clustered: SeriesMarker[] = [];
    const sorted = [...markers].sort((a, b) => a.time - b.time);
    
    let currentCluster: SeriesMarker[] = [];
    for (const marker of sorted) {
      if (currentCluster.length === 0) {
        currentCluster.push(marker);
      } else {
        const timeDiff = marker.time - currentCluster[0].time;
        if (timeDiff < 3600 * 24 * 3) { // 3 天内
          currentCluster.push(marker);
        } else {
          clustered.push(this.mergeCluster(currentCluster));
          currentCluster = [marker];
        }
      }
    }
    
    if (currentCluster.length > 0) {
      clustered.push(this.mergeCluster(currentCluster));
    }
    
    return clustered;
  }
  
  private mergeCluster(cluster: SeriesMarker[]): SeriesMarker {
    // 合并逻辑：取最高优先级，合并文本
    const top = cluster.sort((a, b) => 
      (a.priority === 'high' ? 3 : a.priority === 'medium' ? 2 : 1) -
      (b.priority === 'high' ? 3 : b.priority === 'medium' ? 2 : 1)
    )[0];
    
    return {
      ...top,
      text: `${top.text} (+${cluster.length - 1})`,
    };
  }
}
```

**领域 Provider 实现示例**（因子系统）：

```typescript
// overlays/FactorMarkerProvider.ts
class FactorMarkerProvider implements MarkerProvider {
  id = 'factor';
  priority = 10;
  
  getMarkers(): SeriesMarker[] {
    return this.factorSignals.map(signal => ({
      time: signal.time_key as Time,
      position: signal.direction === 'buy' ? 'belowBar' : 'aboveBar',
      color: signal.score >= 5 ? '#ef5350' : '#ffa726',
      shape: signal.direction === 'buy' ? 'arrowUp' : 'arrowDown',
      text: `评分:${signal.score}`,
      priority: signal.score >= 5 ? 'high' : 'medium',
    }));
  }
}
```

### 3.4 因子评分系统架构（新增 + 标准化）

#### 3.4.1 评分规则（V1.0 简化版）

> **对齐 V1.2 实操指南 §3**：因子评分基于实际实现的 29 个因子 ID

```python
# 因子评分规则（V1.0：简单加权，基于实际因子 ID）
# 参考：docs/因子系统/因子系统-项目落地实操指南V1.2.md §1.2
factor_scores = {
    # 动量类（momentum_*）
    "momentum_5": {"score": 1, "direction": "long"},
    "momentum_20": {"score": 2, "direction": "long"},
    
    # 趋势类（ma_cross_*）
    "ma_cross_5_20": {"score": 2, "direction": "long"},
    "ma_cross_5_60": {"score": 3, "direction": "long"},
    
    # 技术指标类（rsi_14/macd_signal）
    "rsi_14": {"score": 1, "direction": "mean_reversion"},  # RSI 高值 → 超买 → 负分
    "macd_signal": {"score": 2, "direction": "long"},
    
    # 成交量类（volume_ratio_*）
    "volume_ratio_5": {"score": 1, "direction": "long"},
}

# 综合评分（简单加权 V1.0）
total_score = sum(factor_scores[factor_name]["score"] 
                for factor_name in active_factors)

# 评分解读
if total_score >= 5:
    signal = "强买入"
elif total_score <= -5:
    signal = "强卖出"

# V1.5 增强版：因子标准化 + IC 加权
# 参考：V1.2 实操指南 §3.4.2
import numpy as np
from scipy.stats import zscore

# 1. 因子标准化（z-score）
factor_values_normalized = {
    name: zscore(np.array(values)) 
    for name, values in factor_values.items()
}

# 2. IC 加权（基于 FactorEvaluator.calc_ic()）
factor_weights = {
    "macd_signal": 0.05,   # IC_mean = 0.05
    "rsi_14": 0.03,      # IC_mean = 0.03
    "volume_ratio_5": 0.04,  # IC_mean = 0.04
}

# 3. 加权总分
total_score = sum(
    factor_values_normalized[name] * weight 
    for name, weight in factor_weights.items()
)
```

#### 3.4.2 评分规则（V1.5 增强版：标准化 + IC 加权）

```python
# 因子评分规则（V1.5：对齐行业实践）
import numpy as np
from scipy.stats import zscore

class FactorScoreCalculator:
    def __init__(self):
        # 因子定义（含标准化参数）
        self.factor_definitions = {
            "MACD": {
                "type": "continuous",
                "direction": "long",
                "weight_method": "ic_mean",  # IC 均值加权
                "ic_mean": 0.05,
                "ic_std": 0.02,
                "ir": 2.5,  # IC_mean / IC_std
            },
            "RSI": {
                "type": "continuous",
                "direction": "mean_reversion",
                "weight_method": "ic_mean",
                "ic_mean": 0.03,
                "ic_std": 0.015,
                "ir": 2.0,
            },
        }
        
    def calculate_score(self, factor_values: dict) -> float:
        """
        计算多因子综合评分（标准化 + IC 加权）
        """
        scores = []
        
        for name, value in factor_values.items():
            definition = self.factor_definitions[name]
            
            # 1. 标准化（z-score）
            normalized_value = zscore([value])[0]
            
            # 2. 加权（IC 均值加权）
            if definition["weight_method"] == "ic_mean":
                weight = definition["ic_mean"]
            else:
                weight = 1.0 / len(self.factor_definitions)  # 等权
                
            # 3. 方向调整
            if definition["direction"] == "long":
                score = normalized_value * weight
            elif definition["direction"] == "mean_reversion":
                # RSI：高值 → 超买 → 负分
                score = -abs(normalized_value) * weight
                
            scores.append(score)
            
        # 4. 综合评分（加权平均）
        total_score = np.mean(scores) * 10  # 放大到 -10 ~ +10 区间
        
        return total_score
```

#### 3.4.3 多周期共振检测

```typescript
// hooks/useMultiTFFactorScore.ts
function useMultiTFFactorScore(code: string) {
  const periods = ['1m', '5m', '30m', 'day'];
  const scores = periods.map(period => 
    useFactorScoreApiFactorScoreGet({ code, period })
  );
  
  // 多周期共振检测
  const resonance = scores.every(s => s.data?.score >= 3) 
    ? "多周期共振买入" 
    : scores.every(s => s.data?.score <= -3)
      ? "多周期共振卖出"
      : null;
  
  return { scores, resonance };
}
```

---

## 4. 模块 A：十字光标与基础视觉

### 4.1 磁吸模式（Q5=A）

```typescript
// core/ChartCore.ts
createChart(container, {
  crosshair: {
    mode: CrosshairMode.Magnet,  // ← 改为 Magnet
  },
});
```

### 4.2 顶部 OHLC 状态栏（Q6=C）

```
┌──────────────────────────────────────────────────────────────────────┐
│ SH.600519 贵州茅台  日K  2026-06-17  开:1685.00 高:1698.00 低:1680.00 │
│ 收:1692.50 涨:+7.50(+0.44%)  量:2.3万手  MA5:1688 MA10:1685 │
│                              MACD:12.5/11.8/0.7  RSI:58.3            │
└──────────────────────────────────────────────────────────────────────┘
```

**实现**（React state，非 imperative DOM）：

```typescript
// components/OHLCStatusBar.tsx
function OHLCStatusBar({ stock, period, crosshairData, snapshot, indicators }) {
  const data = crosshairData ?? snapshot;
  const isHovering = crosshairData !== null;
  
  return (
    <Box className="ohlc-status-bar">
      <span className="stock-name">{stock.name}</span>
      {isHovering && <span className="date">{formatDate(data.time)}</span>}
      <span className="ohlc">开:{data.open} 高:{data.high} 低:{data.low} 收:{data.close}</span>
      <span className={`change ${data.close >= data.open ? 'up' : 'down'}`}>
        {formatChange(data.close, data.pre_close)}
      </span>
      <Box className="indicators">
        {Object.entries(indicators).map(([id, value]) => (
          <span key={id} className="indicator-value">
            {id}:{value?.toFixed(2) ?? '—'}
          </span>
        ))}
      </Box>
    </Box>
  );
}
```

### 4.3 浮动 tooltip（按 Shift 触发）

**触发**：按住 `Shift` 键时显示浮动详情浮窗，松开消失。

**内容**：完整 OHLCV + 因子评分 + 多周期共振状态

---

## 5. 模块 B：因子系统叠加（核心）

### 5.1 因子评分可视化

#### 5.1.1 评分标签（K 线图上显示）

```
          ▲ 买入评分:7  ← 评分标签（绿色，belowBar）
    ═════════════════╗ ← K 线
    ║   K  K  K  K  ║
    ╨════════════════╝
                    ▼ 卖出评分:-3  ← 评分标签（红色，aboveBar）
```

**实现**：

```typescript
// overlays/FactorScoreMarkerProvider.ts
class FactorScoreMarkerProvider implements MarkerProvider {
  id = 'factor_score';
  priority = 10;
  
  getMarkers(): SeriesMarker[] {
    return this.scoreHistory.map(s => ({
      time: s.time_key as Time,
      position: s.score >= 0 ? 'belowBar' : 'aboveBar',
      color: s.score >= 5 ? '#ef5350' : s.score >= 0 ? '#66bb6a' : '#ffa726',
      shape: 'text',
      text: `评分:${s.score}`,
      priority: s.score >= 5 ? 'high' : 'medium',
    }));
  }
}
```

#### 5.1.2 支撑阻力区间可视化（Q3=B）

**方案**：用布林带 + VWAP + Pivots 画动态支撑阻力区间

```typescript
// primitives/SupportResistancePrimitive.ts
class SupportResistancePrimitive implements ISeriesPrimitive {
  constructor(
    private series: ISeriesApi,
    private pivots: PivotPoint[],  // 前高/前低/布林带上下轨
    private vwap: number,
  ) {}
  
  draw(ctx, scope) {
    // 1. 画 Pivots（前高/前低）
    pivots.forEach(p => {
      const y = series.priceToCoordinate(p.price);
      ctx.strokeStyle = 'rgba(255,255,255,0.3)';
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(scope.bitmapSize.width, y);
      ctx.stroke();
    });
    
    // 2. 画 VWAP 线
    // ...（用 LineSeries 叠加，非 Primitive）
  }
}
```

### 5.2 多周期背离检测（Q4=B）

#### 5.2.1 背离检测算法（V1.0 简化版）

```typescript
// hooks/useDivergenceDetection.ts
function useDivergenceDetection(code: string, period: KLinePeriod) {
  const klineData = useKLineQuery(code, period);
  const macd = useIndicatorCalc('MACD', klineData);
  const rsi = useIndicatorCalc('RSI', klineData);
  
  const divergences = {
    priceHigh: getRecentHigh(klineData, 20),
    priceLow: getRecentLow(klineData, 20),
    macdHigh: getRecentHigh(macd, 20),
    macdLow: getRecentLow(macd, 20),
    rsiHigh: getRecentHigh(rsi, 20),
    rsiLow: getRecentLow(rsi, 20),
  };
  
  // 顶背离：价格新高，但 MACD/RSI 没新高
  const topDivergence = 
    divergences.priceHigh.current > divergences.priceHigh.previous &&
    divergences.macdHigh.current <= divergences.macdHigh.previous;
  
  // 底背离：价格新低，但 MACD/RSI 没新低
  const bottomDivergence = 
    divergences.priceLow.current < divergences.priceLow.previous &&
    divergences.macdLow.current >= divergences.macdLow.previous;
  
  return { topDivergence, bottomDivergence };
}
```

#### 5.2.2 多周期共振可视化

**当 1F/5F/30F 同时出现底背离时**：

```
┌──────────────────────────────────────────────────────────────────────┐
│  🔔 多周期共振信号（底背离）                            │
│  ──────────────────────────────────────────────────  │
│   1F: 底背离 (2026-06-17 14:30)                          │
│   5F: 底背离 (2026-06-17 14:00)                          │
│   30F: 底背离 (2026-06-17 13:00)                        │
│  ──────────────────────────────────────────────────  │
│  [查看因子评分]  [关闭]                                       │
└──────────────────────────────────────────────────────────────────────┘
```

### 5.3 因子系统 API 设计

#### 5.3.1 后端模块结构

```
backend/
├── domains/
│   ├── factor/                  # 因子领域（已有）
│   │   ├── services.py           # 因子计算服务
│   │   ├── models.py           # Pydantic 数据模型
│   │   └── repositories.py    # Protocol 定义
│   └── ...
├── applications/
│   └── factor/                # 应用服务（跨领域编排）
├── presentation/
│   └── api/v1/
│       └── factor.py          # FastAPI Router（已有）
```

#### 5.3.2 新增 API 端点（对齐 V1.2 实操指南 §6.1）

> **关键修正**：老文档的 API 路径与实际实现不一致，以下是 **实际实现的 API**（来自 `backend/presentation/api/v1/factors.py`，2026-06-17 代码核实）

| API | 方法 | 路径 | 用途 | 数据来源 |
|-----|------|------|------|---------|
| 列出全部因子 | `GET` | `/api/v1/factor/list` | 前端因子选择器 | `FactorCalculator.list_factors()` |
| 因子综合评价 | `POST` | `/api/v1/factor/evaluate` | IC/IR/分层/衰减 | 实时计算（不缓存） |
| 批量因子全量评价 | `POST` | `/api/v1/factor/full_evaluation` | 多因子对比 | 实时计算（不缓存） |
| 选出 IR 最高的 top_n 因子 | `POST` | `/api/v1/factor/best` | 因子筛选 | 实时计算（不缓存） |
| LLM 因子命名 | `POST` | `/api/v1/factor/name` | 因子可读名称 | LLM API（可选） |

**删除的 API**（老文档有误）：
- ❌ `/api/v1/factor/score/{code}` → 实际用 `/api/v1/factor/evaluate`（POST）
- ❌ `/api/v1/factor/multi-tf-score/{code}` → 未实现（V1.5 计划）
- ❌ `/api/v1/factor/divergence/{code}` → 未实现（V1.5 计划）
- ❌ `/api/v1/factor/weights` → 未实现（前端本地存储权重）

**新增 API 设计（V1.5 计划）**：

```python
# backend/presentation/api/v1/factors.py（V1.5 新增）

@router.get("/score/{code}", summary="获取因子综合评分（多因子加权）")
async def get_factor_score(code: str, kline_type: str = "K_DAY"):
    """
    输入：code, kline_type, factors=[...], weights={...}
    流程：拉 K 线 → 计算多个因子 → 标准化 + IC 加权 → 返回综合评分
    """
    svc = get_factor_app_service()
    # 1. 拉 K 线
    df = get_market_data_repository().get_kline(code=code, kline_type=kline_type)
    
    # 2. 计算多个因子
    factor_values = {name: svc.calculator.compute(name, df) for name in factors}
    
    # 3. 标准化 + IC 加权（FactorScoreCalculator）
    score = FactorScoreCalculator().calculate_score(factor_values)
    
    return api_success({"code": code, "score": score, "factors": factor_values})

@router.get("/multi-tf-score/{code}", summary="获取多周期因子评分")
async def get_multi_tf_score(code: str):
    """
    输入：code, periods=["1m", "5m", "30m", "day"]
    流程：多周期分别计算因子 → 综合评分 → 多周期共振检测
    """
    periods = ["K_1M", "K_5M", "K_30M", "K_DAY"]
    scores = []
    for period in periods:
        df = get_market_data_repository().get_kline(code=code, kline_type=period)
        factor_values = {name: svc.calculator.compute(name, df) for name in factors}
        score = FactorScoreCalculator().calculate_score(factor_values)
        scores.append({"period": period, "score": score})
    
    # 多周期共振检测
    resonance = all(s["score"] >= 3 for s in scores) or all(s["score"] <= -3 for s in scores)
    
    return api_success({
        "code": code,
        "scores": scores,
        "resonance": "多周期共振买入" if all(s["score"] >= 3 for s in scores) else None,
    })
```

---

## 6. 模块 C：领域叠加交互

### 6.1 交易记录叠加

#### 6.1.1 视觉设计

```
          ▲ 买 100    ← 买入箭头（红，belowBar）
    ╔════════════════╗ ← 持仓色块（多头绿）
    ║   K  K  K  K  ║
    ╚════════════════╝
                    ▼ 卖 100  ← 卖出箭头（绿，aboveBar）
```

**实现**（通过 MarkerManager）：

```typescript
// overlays/TradeMarkerProvider.ts
class TradeMarkerProvider implements MarkerProvider {
  id = 'trade';
  priority = 10;
  
  onClick(time: Time, _: string, trade: TradeRecord) {
    eventBus.emit('showTradeDetail', trade);
  }
}
```

### 6.2 事件/因子信号叠加

#### 6.2.1 现有 12 类 marker 保留

| feature_id | shape | position | 颜色 | 文本 |
|---|---|---|---|---|
| `ma_cross` | arrowUp/Down | below/aboveBar | 红/绿 | 金叉/死叉 |
| `volume_spike` | square | aboveBar | 黄/橙/红 | 放量Nx |
| `rsi_extreme` | circle | below/aboveBar | 红/绿 | RSI超卖/超买 |
| `macd_cross` | arrowUp/Down | below/aboveBar | 红/绿 | MACD金叉/死叉 |

#### 6.2.2 新增：因子评分 marker

| feature_id | shape | position | 颜色 | 文本 |
|---|---|---|---|---|
| `factor_score_high` | text | belowBar | 绿 | 评分:7 |
| `factor_score_low` | text | aboveBar | 红 | 评分:-3 |
| `divergence_top` | circle | aboveBar | 橙 | 顶背离 |
| `divergence_bottom` | circle | belowBar | 绿 | 底背离 |

### 6.3 新闻/公告叠加

**视觉设计**（信息地雷模式）：

```
    K  K  K  K  📰×3  K  K  K  K    ← K 线下方新闻图标
```

- 图标：📰 或小红旗，橙色
- 同日多条聚类：图标上显示数字（×3）
- 悬停：显示标题列表浮窗
- 点击：弹出新闻详情浮窗

---

## 7. 模块 D：周期与导航

### 7.1 周期切换快捷方式

| 操作 | 触发方式 | 行为 |
|---|---|---|
| **按钮切换** | 点击 K线工具栏周期按钮 | 切换周期 |
| **双击日K** | 双击日 K 线 | 跳转到分时面板（1分钟数据） |
| **右键降级** | 右键点击 K 线 | 切换到下一级周期（日→30F→5F） |

### 7.2 多周期同列（预留接口，Q13=B）

**本期不做**，但架构层预留 `MultiChartContainer` 抽象：

```typescript
// components/MultiChartContainer.tsx（预留）
interface MultiChartContainerProps {
  symbol: string;
  periods: KLinePeriod[];  // 多周期同时显示
  syncCrosshair: boolean;     // 十字光标同步
}
```

---

## 8. 模块 E：架构重构

### 8.1 主题与颜色集中管理（修复 A3）

新建 `theme/klineTheme.ts`：

```typescript
export type ThemeMode = 'dark' | 'light' | 'neutral';
export type ColorScheme = 'red_up' | 'green_up';

export interface KLineTheme {
  mode: ThemeMode;
  colorScheme: ColorScheme;
  colors: {
    background: string;
    up: string;       // 涨色
    down: string;     // 跌色
    volumeUp: string;
    volumeDown: string;
    crosshairLine: string;
    // 因子评分颜色
    factorScore: { high: string; medium: string; low: string };
  };
}
```

所有颜色硬编码统一改为从 `useThemeStore` 读取。

### 8.2 状态管理分层

```
useGlobalStore          → 导航 + 布局
  ↓
useKLineLayoutStore    → K线 UI 状态（折叠/高度）
  ↓
useKLineDataStore      → K线业务状态（symbol/period）
  ↓
useFactorScoreStore    → **因子评分状态（新增）**
```

**useFactorScoreStore 接口**：

```typescript
// store/useFactorScoreStore.ts
interface FactorScoreState {
  scores: Record<string, FactorScore[]>;  // code → 评分历史
  weights: Record<string, number>;      // 因子权重
  multiTFResonance: MultiTFResonance | null;
  
  updateWeights: (weights: Record<string, number>) => void;
  calculateScore: (code: string, period: KLinePeriod) => Promise<void>;
}
```

---

## 9. P0 Bug 修复清单（10 项）

| # | Bug | 修复方案 | 优先级 |
|---|---|---|
| B1 | `setCurrentKlineType` 无调用 | 删除该状态，从 `useKLineDataStore.currentPeriod` 读取 | P0 |
| B2 | `NotePanel` 不传 `time_key` | `handleCreate` 传入当前 K 线日期 | P0 |
| B3 | `onLocateKLine` 仅 `console.log` | 实现真实定位（滚动时间轴） | P0 |
| B4 | `OverlayStockState.mode` 写死 | 启用归一化模式 | P0 |
| B5 | WebSocket 信号不追加 | `useEventMarkers.ts` 追加到 markers | P0 |
| B6 | `series.setMarkers()` 废弃 | 迁移到 `createSeriesMarkers` + 聚类 | P0 |
| B7 | `key={independentResults...}` 强刷 | 移除该 key，用 `useEffect` 局部更新 | P0 |
| B8 | IndicatorPopover 颜色无效 | 连接 `CandlestickAdapter` 的 color callback | P0 |
| B9 | HK/US 红涨绿跌 | `useThemeStore.colorScheme` 按市场切换 | P0 |
| B10 | 5 处死代码 | 删除 `PaneManager/IndicatorRenderer/...` | P1 |

---

## 10. 实施路线图

### Phase 1: 架构重构（Week 1-2）

- [ ] 拆分 `KLineChart.tsx` 为 8 个模块
- [ ] 创建 `useFactorScoreStore`（因子评分状态管理）
- [ ] 创建 `MarkerManager`（统一 markers 管理 + 聚类）
- [ ] 修复 10 个 P0 Bug

### Phase 2: 因子系统叠加（Week 2-4）

- [ ] 实现 `FactorScoreMarkerProvider`（评分可视化）
- [ ] 实现 `SupportResistancePrimitive`（支撑阻力）
- [ ] 实现 `useDivergenceDetection`（背离检测，V1.0 简化版）
- [ ] 后端新增因子评分 API（4 个端点）

### Phase 3: 多周期共振（Week 4-5）

- [ ] 实现 `useMultiTFFactorScore`（多周期评分）
- [ ] 实现多周期共振可视化（弹窗 + K线标记）
- [ ] 前端 hook 调用多周期 API

### Phase 4: 领域叠加交互（Week 5-6）

- [ ] 实现 `TradeMarkerProvider`（交易记录）
- [ ] 实现 `NewsIconPrimitive`（新闻标记）
- [ ] 实现点击下钻（交易详情/新闻详情）
- [ ] 修复 B3（定位功能）+ B5（实时信号）

### Phase 5: 精确背离检测升级（Week 6-7，V1.5）

- [ ] 实现枢轴点检测算法（对齐 GitHub RSI 策略）
- [ ] 实现时间间隔验证（5-60 根 K 线）
- [ ] 升级 `useDivergenceDetection` 为 V1.5 精确版
- [ ] 后端新增 IC 统计 API（因子评估）

### Phase 6: 打磨与测试（Week 7-8）

- [ ] 性能优化（markers 聚类/分片 + ISeriesPrimitive 降级）
- [ ] 交互打磨（动画过渡/hover 效果）
- [ ] E2E 测试（8 领域切换 + 股票切换）
- [ ] 无障碍审计（WCAG AA）

---

## 11. 风险与注意事项

### 11.1 技术风险

| 风险 | 影响 | 缓解措施 |
|---|---|---|
| LWC v5 `hitTest` API 不稳定 | 点击交互失效 | 备用方案：用 `subscribeClick` + 坐标计算 |
| 因子评分计算耗时 | 实时性下降 | Web Worker 计算 + 缓存 |
| markers 数量 > 1000 | 性能下降 | 聚类/分片 + ISeriesPrimitive 降级 |
| **新增**：背离检测算法复杂度高 | 计算耗时 | V1.0 用简化版，V1.5 优化算法 |

### 11.2 产品风险

| 风险 | 影响 | 缓解措施 |
|---|---|---|
| 因子评分系统复杂 | 用户学习成本高 | 提供默认权重 + 一键优化 |
| 多周期共振误报 | 用户信任度下降 | 提供历史胜率统计 |
| **新增**：枢轴点检测参数敏感 | 不同市场表现差异大 | 参数可配置 + 多周期回测优化 |

---

## 12. 附录 A：行业辩论与验证

### A.1 辩论 1：因子评分方法（§5.1.1）

**命题**：多因子评分应使用"简单加权"还是"机器学习加权"？

**正方（简单加权）**：
- ✅ 透明可解释（用户能理解每个因子的贡献）
- ✅ 易于实现（V1.0 可快速上线）
- ✅ 行业实践：华泰证券/聚宽的多因子模型初期都用简单加权

**反方（机器学习加权）**：
- ⚠️ 简单加权太任意（因子权重缺乏理论依据）
- ⚠️ 因子间相关性未被考虑（多重共线性问题）
- ✅ 机器学习可捕捉非线性组合（随机森林/神经网络）

**行业验证**（知乎《量化投研之多因子模型的步骤梳理》）：
- 行业主流：**IC 均值加权**或**IR_IC 加权**（考虑因子有效性和稳定性）
- 高级方法：最大化复合 IR（数学最优解）

**结论**：
- ✅ V1.0 用简单加权（快速上线 + 透明可解释）
- 📅 V1.5 升级为 IC 均值加权（对齐行业实践）
- 📅 V2.0 考虑机器学习加权（需大量历史数据训练）

---

### A.2 辩论 2：背离检测算法（§5.2.1）

**命题**：背离检测应使用"近期高低点比较"还是"枢轴点检测"？

**正方（近期高低点比较，V1.0 方案）**：
- ✅ 易于实现（仅需比较 `getRecentHigh/GetRecentLow`）
- ✅ 实时性好（每根 K 线都能检测）
- ⚠️ 精确度低（可能误判"假突破"为背离）

**反方（枢轴点检测，V1.5 方案）**：
- ✅ 精确度高（基于"峰值到峰值"比较，符合技术分析理论）
- ✅ 行业实践：TradingView Pine Script 的 `ta.pivotlow()`/`ta.pivothigh()`
- ⚠️ 实现复杂（需维护滑动窗口 + 时间间隔验证）
- ⚠️ 滞后性（需等待 `right` 根 K 线确认枢轴点）

**行业验证**（GitHub fmzquant/RSI动态背离量化策略）：
- 行业主流：**枢轴点检测** + **时间间隔验证**（5-60 根 K 线）
- 背离确认：价格 vs 指标的"峰值到峰值"比较

**结论**：
- ✅ V1.0 用近期高低点比较（快速上线 + 实时性）
- 📅 V1.5 升级为枢轴点检测（提高精确度，对齐行业实践）
- 📅 实施计划：V1.5（Week 6-7）实现精确版

---

### A.3 辩论 3：BFF 聚合 vs 前端聚合（§3.3, §8）

**命题**：K 线 markers 应"后端 BFF 聚合"还是"前端直接调用多领域 API"？

**正方（BFF 聚合，V1.3 方案）**：
- ✅ DDD 合规（前端不跨领域 import）
- ✅ HTTP 请求数少（1 个 BFF 请求替代 6 个领域请求）
- ✅ 后端可缓存（Redis 缓存 5s TTL）
- ⚠️ 后端复杂度增加（需实现 `applications/kline/services.py`）

**反方（前端聚合 + GraphQL）**：
- ✅ 灵活性高（前端可精确请求需要的字段）
- ✅ 实时性好（WebSocket 可推送每领域更新）
- ⚠️ DDD 不合规（前端需 import 6 个领域的 API）
- ⚠️ HTTP 请求数多（6 个并行请求）

**行业验证**（TradingView / 富途牛牛）：
- TradingView：前端计算（Pine Script 在浏览器执行）
- 富途牛牛：后端聚合（"品种叠加"功能）
- 同花顺：混合模式（指标计算前端，数据聚合后端）

**结论**：
- ✅ V1.0 用 BFF 聚合（DDD 合规 + 性能优化）
- 📅 V2.0 考虑 GraphQL 层（提高灵活性）
- 📅 实施计划：Phase 2（Week 2-3）实现 BFF 聚合

---

### A.4 辩论 4：LWC v5 标记管理（§3.3, §9 B6）

**命题**：K 线标记应使用 `createSeriesMarkers` 还是 `ISeriesPrimitive`？

**正方（createSeriesMarkers，V1.3 方案）**：
- ✅ 官方 API（Lightweight Charts v5 推荐）
- ✅ 易于使用（直接传入 `SeriesMarker[]`）
- ⚠️ 500 个标记限制（官方文档未明确，但社区反馈有限制）

**反方（ISeriesPrimitive 自定义实现）**：
- ✅ 无标记数量限制（Canvas 直接绘制）
- ✅ 性能更好（大数据集下更流畅）
- ⚠️ 实现复杂（需手动处理点击检测、tooltip 等）

**行业验证**（CSDN《Lightweight Charts插件开发全攻略》）：
- 社区推荐：>500 个标记时，用 `ISeriesPrimitive` 自定义实现
- 最佳实践：聚类（clustering）+ `ISeriesPrimitive` 降级

**结论**：
- ✅ V1.0 用 `createSeriesMarkers`（简单快速）
- 📅 实施计划：>500 个标记时启用聚类，>1000 个标记时降级为 `ISeriesPrimitive`
- 📅 性能监控：Production 环境监控 markers 数量，触发阈值时自动降级

---

## 13. 附录 B：因子系统完整列表（29 个，对齐 V1.2 实操指南）

> **关键修正**（2026-06-17）：老文档（V1.3）的附录 B 因子分类与实际实现不一致，以下是 **基于 `backend/domains/factor/services.py` 实际代码的 29 因子清单**（7 类）。

### B.1 动量类（4 个）

| # | 因子 ID | 中文名 | 输入 | 输出 | 默认参数 | 适用 K 线 |
|---|--------|--------|------|------|---------|---------|
| 1 | `momentum_5` | 5 日动量 | close | 百分比 | period=5 | 全周期 |
| 2 | `momentum_10` | 10 日动量 | close | 百分比 | period=10 | 全周期 |
| 3 | `momentum_20` | 20 日动量 | close | 百分比 | period=20 | 全周期 |
| 4 | `momentum_60` | 60 日动量 | close | 百分比 | period=60 | 全周期 |

---

### B.2 均值回归类（3 个）

| # | 因子 ID | 中文名 | 输入 | 输出 | 默认参数 | 适用 K 线 |
|---|--------|--------|------|------|---------|---------|
| 5 | `reversion_5` | 5 日反转 | close | 百分比 | period=5 | 全周期 |
| 6 | `reversion_10` | 10 日反转 | close | 百分比 | period=10 | 全周期 |
| 7 | `reversion_20` | 20 日反转 | close | 百分比 | period=20 | 全周期 |

---

### B.3 波动率类（3 个）

| # | 因子 ID | 中文名 | 输入 | 输出 | 默认参数 | 适用 K 线 |
|---|--------|--------|------|------|---------|---------|
| 8 | `volatility_5` | 5 日波动率 | close | 百分比 | period=5 | 全周期 |
| 9 | `volatility_20` | 20 日波动率 | close | 百分比 | period=20 | 全周期 |
| 10 | `volatility_60` | 60 日波动率 | close | 百分比 | period=60 | 全周期 |

---

### B.4 成交量类（3 个）

| # | 因子 ID | 中文名 | 输入 | 输出 | 默认参数 | 适用 K 线 |
|---|--------|--------|------|------|---------|---------|
| 11 | `volume_ratio_5` | 5 日均量比 | volume | 比例 | period=5 | 全周期 |
| 12 | `volume_ratio_20` | 20 日均量比 | volume | 比例 | period=20 | 全周期 |
| 13 | `volume_change` | 成交量变化率 | volume | 百分比 | period=5 | 全周期 |

---

### B.5 趋势类（5 个）

| # | 因子 ID | 中文名 | 输入 | 输出 | 默认参数 | 适用 K 线 |
|---|--------|--------|------|------|---------|---------|
| 14 | `ma_cross_5_20` | 5/20 日均线差 | close | 比例 | fast=5, slow=20 | 全周期 |
| 15 | `ma_cross_10_30` | 10/30 日均线差 | close | 比例 | fast=10, slow=30 | 全周期 |
| 16 | `ma_cross_5_60` | 5/60 日均线差 | close | 比例 | fast=5, slow=60 | 全周期 |
| 17 | `trend_strength` | 趋势强度 (20 日) | close | 比例 | period=20 | 全周期 |
| 18 | `price_ma_ratio` | 现价/MA20 比 | close | 比例 | period=20 | 全周期 |

---

### B.6 隔夜跳空类（2 个）

| # | 因子 ID | 中文名 | 输入 | 输出 | 默认参数 | 适用 K 线 |
|---|--------|--------|------|------|---------|---------|
| 19 | `overnight_gap` | 隔夜跳空 | open, close.shift(1) | 百分比 | - | 全周期 |
| 20 | `intraday_return` | 日内收益率 | open, close | 百分比 | - | 全周期 |

---

### B.7 技术指标类（9 个）

| # | 因子 ID | 中文名 | 输入 | 输出 | 默认参数 | 适用 K 线 |
|---|--------|--------|------|------|---------|---------|
| 21 | `rsi_14` | 14 日 RSI | close | 0~100 | period=14 | 全周期 |
| 22 | `macd_signal` | MACD 信号 | close | 比例 | fast=12, slow=26, signal=9 | 全周期 |
| 23 | `boll_position` | 布林带位置 | close | 0~1 | period=20, nbdev=2 | 全周期 |
| 24 | `atr_14` | 14 日 ATR 占比 | high, low, close | 比例 | period=14 | 全周期 |
| 25 | `k_value` | KDJ-K 值 | high, low, close | 0~100 | fastk=9, slowk=3 | 全周期 |
| 26 | `d_value` | KDJ-D 值 | high, low, close | 0~100 | slowd=3 | 全周期 |
| 27 | `hl_ratio` | 振幅 | high, low, close | 百分比 | - | 全周期 |
| 28 | `close_position` | 收盘价位置 | high, low, close | 0~1 | - | 全周期 |
| 29 | `amount_ratio_5` | 5 日均成交额比 | close, volume | 比例 | period=5 | 全周期 |

**因子总数：29 个**（7 类）

---

### B.8 因子 ID 映射（老文档 → 实际实现）

| 老文档因子 ID | 实际实现因子 ID | 说明 |
|---------------|-------------------|------|
| `MA5` | `ma_cross_5_20` | 老文档是单一 MA，实际是 MA 差 |
| `RSI_14` | `rsi_14` | ✅ 一致 |
| `MACD_DIF` | `macd_signal` | 老文档是 DIF/DEA，实际是 histogram/close |
| `VOL_RATIO_5` | `volume_ratio_5` | ✅ 一致 |
| `ATR_14` | `atr_14` | ✅ 一致 |

---

**参考文档**：
- [因子系统-项目落地实操指南V1.2.md](../因子系统/因子系统-项目落地实操指南V1.2.md) — 29 因子完整定义 + 消费方式 + 数据库存储/读取

---

---

## 14. 附录 C：多周期背离检测对照表

| 周期 | 背离类型 | 检测规则 | 信号强度 | 枢轴点间隔 |
|---|---|---|---|---|
| 1F | 顶/底背离 | 价格 vs MACD/RSI | 弱 | 5-20 根 K 线 |
| 5F | 顶/底背离 | 价格 vs MACD/RSI | 中 | 10-30 根 K 线 |
| 30F | 顶/底背离 | 价格 vs MACD/RSI | 强 | 20-60 根 K 线 |
| 日线 | 顶/底背离 | 价格 vs MACD/RSI | 很强 | 60-120 根 K 线 |

**多周期共振**（强信号）：
- 1F + 5F 同时底背离 → 评分 +3
- 5F + 30F 同时底背离 → 评分 +5
- 1F + 5F + 30F 同时底背离 → 评分 +8（很强买入信号）

---

**文档版本**: V1.3.1 - K线面板优化设计（无缠论版 + 行业辩论验证）
**最后更新**: 2026-06-17
**作者**: Software Architect Agent
**审查者**: 行业辩论验证通过
**状态**: 待实施
**配套文档**:
- [10_渲染架构设计_SmartWorkspace_v3.md](../ui/10_渲染架构设计_SmartWorkspace_v3.md)
- [10_UI线框设计_SmartWorkspace_v3.md](../ui/10_UI线框设计_SmartWorkspace_v3.md)
- [前端DDD架构与各个领域设计-v2.md](../API架构升级/前端DDD架构与各个领域设计-v2.md)
