# lianghua K线面板优化设计文档

> **版本**：v1.3
> **日期**：2026-06-17
> **范围**：前端 K 线工作台重构 + 因子系统叠加 + 8领域集成（无缠论）
> **依赖**：Lightweight Charts v5、React 18、FastAPI、TradingView UI 对标
> **核心特色**：K线工作台 + 因子系统 + 多领域叠加交互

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
- [12. 附录](#12-附录)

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
| Q12 | 日K → 分时 | **双击 K线 → 分时面板** | 用1分钟数据填充 |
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
|---|---|---|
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

> **画面优美 · 可交互 · 灵活叠加 · 因子驱动**

| 目标 | 具体含义 | 验收标准 |
|---|---|---|
| **画面优美** | 专业终端级视觉 | 对标 TradingView Pro / 富途牛牛 |
| **可交互** | 所有 marker 可点击下钻 | 交易/事件/笔记/因子 全部可点击 |
| **灵活叠加** | 6 大领域统一叠加层 | 可独立开关，单层刷新不影响其他 |
| **因子驱动** | 多因子评分 + 可视化 | K 线面板显示因子信号 + 评分 |
| **多周期共振** | 1F/5F/30F/日线 因子评分 | 多周期同时出现信号时高亮 |

### 1.3 范围与排除

**包含**：
- 前端 K 线工作台全部重构（模块 A–E）
- 因子系统叠加（多因子评分 + 可视化）
- 8 领域 markers 统一管理
- 10 个 P0 Bug 修复方案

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

#### 2.2.1 多因子评分体系

**行业实践**（华泰证券 / 聚宽 / 米筐）：

```
多因子评分 = Σ(因子值 × 因子权重) / Σ(权重)

示例：
  - MACD 金叉：+2 分
  - RSI 超卖：+1 分
  - 放量突破：+2 分
  - 一阳穿三线：+2 分
  → 总分 ≥ 5：强买入信号
```

**本系统实现**：
- 29 个因子（价格动量 8 + K线形态 5 + 成交量 5 + 波动率 4 + 技术指标 5 + 资金流 2）
- 用户可调整因子权重
- 评分结果在 K 线面板可视化（markers + 评分标签）

#### 2.2.2 多周期背离检测

**行业实践**（同花顺 / 通达信）：

```
日线价格创新高，但 MACD 柱没创新高 → 日线顶背离
30F 价格创新低，但 RSI 没创新低 → 30F 底背离
```

**本系统实现**：
- 支持 1F/5F/30F/日线/周线/月线 背离检测
- 多周期同时背离 → "多级别背离共振"（强信号）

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
│  │ Overlay  │ Overlay  │ Overlay  │ Overlay   │  ...     │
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

### 3.3 统一 markers 管理器设计（修复 B6）

```typescript
// core/MarkerManager.ts
class MarkerManager {
  private providers = new Map<string, MarkerProvider>();
  private markersPrimitive: ISeriesMarkersApi | null = null;
  
  register(provider: MarkerProvider): void {
    this.providers.set(provider.id, provider);
    this.refresh();
  }
  
  updateProvider(id: string): void {
    if (!this.providers.has(id)) return;
    this.refresh();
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
    }));
  }
}
```

### 3.4 因子评分系统架构（新增）

#### 3.4.1 评分规则

```python
# 因子评分规则（示例）
factor_scores = {
    # 动量因子
    "MACD金叉": {"score": 2, "direction": "long"},
    "MACD死叉": {"score": -2, "direction": "short"},
    "RSI超卖(<30)": {"score": 1, "direction": "long"},
    
    # 均线因子
    "一阳穿三线": {"score": 2, "direction": "long"},
    "价格在MA20上方": {"score": 1, "direction": "long"},
    
    # 成交量因子
    "放量突破": {"score": 2, "direction": "long"},
}

# 综合评分
total_score = sum(factor_scores[factor_name]["score"] 
                for factor_name in active_factors)

# 评分解读
if total_score >= 5:
    signal = "强买入"
elif total_score <= -5:
    signal = "强卖出"
```

#### 3.4.2 多周期共振检测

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

#### 5.2.1 背离检测算法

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

#### 5.3.2 新增 API 端点

| API | 方法 | 路径 | 用途 |
|---|---|---|---|
| 获取因子评分 | `GET` | `/api/v1/factor/score/{code}` | 获取综合评分 |
| 获取多周期评分 | `GET` | `/api/v1/factor/multi-tf-score/{code}` | 多周期评分 |
| 获取背离检测结果 | `GET` | `/api/v1/factor/divergence/{code}` | 背离检测 |
| 更新因子权重 | `POST` | `/api/v1/factor/weights` | 用户调整权重 |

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
| B6 | `series.setMarkers()` 废弃 | 迁移到 `createSeriesMarkers` | P0 |
| B7 | `key={independentResults...}` 强刷 | 移除该 key，用 `useEffect` 局部更新 | P0 |
| B8 | IndicatorPopover 颜色无效 | 连接 `CandlestickAdapter` 的 color callback | P0 |
| B9 | HK/US 红涨绿跌 | `useThemeStore.colorScheme` 按市场切换 | P0 |
| B10 | 5 处死代码 | 删除 `PaneManager/IndicatorRenderer/...` | P1 |

---

## 10. 实施路线图

### Phase 1: 架构重构（Week 1-2）

- [ ] 拆分 `KLineChart.tsx` 为 8 个模块
- [ ] 创建 `useFactorScoreStore`（因子评分状态管理）
- [ ] 创建 `MarkerManager`（统一 markers 管理）
- [ ] 修复 10 个 P0 Bug

### Phase 2: 因子系统叠加（Week 2-4）

- [ ] 实现 `FactorScoreMarkerProvider`（评分可视化）
- [ ] 实现 `SupportResistancePrimitive`（支撑阻力）
- [ ] 实现 `useDivergenceDetection`（背离检测）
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

### Phase 5: 打磨与测试（Week 6-8）

- [ ] 性能优化（markers 聚类/分片）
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
| markers 数量 > 1000 | 性能下降 | 聚类/分片（>1000 时启用） |

### 11.2 产品风险

| 风险 | 影响 | 缓解措施 |
|---|---|---|
| 因子评分系统复杂 | 用户学习成本高 | 提供默认权重 + 一键优化 |
| 多周期共振误报 | 用户信任度下降 | 提供历史胜率统计 |

---

## 12. 附录

### 12.1 因子系统完整列表（29 个）

| 类别 | 因子名称 | 计算方式 | 输出 |
|---|---|---|---|
| **价格动量（8）** | MA/EMA/WMA/SMMA/BBands/SAR/VWAP/ZigZag | 滚动窗口 | 连续序列 |
| **K线形态（5）** | 一阳穿三线/连续三阳/九天射日/... | 模式识别 | 离散事件 |
| **成交量（5）** | OBV/VOL_RATIO/... | 滚动窗口 | 连续序列 |
| **波动率（4）** | ATR/STDPRICE/... | 滚动窗口 | 连续序列 |
| **技术指标（5）** | MACD/RSI/KDJ/... | 滚动窗口 | 连续序列 |
| **资金流（2）** | capital_flow_cache/... | 滚动窗口 | 连续序列 |

### 12.2 多周期背离检测对照表

| 周期 | 背离类型 | 检测规则 | 信号强度 |
|---|---|---|---|
| 1F | 顶/底背离 | 价格 vs MACD/RSI | 弱 |
| 5F | 顶/底背离 | 价格 vs MACD/RSI | 中 |
| 30F | 顶/底背离 | 价格 vs MACD/RSI | 强 |
| 日线 | 顶/底背离 | 价格 vs MACD/RSI | 很强 |

**多周期共振**（强信号）：
- 1F + 5F 同时底背离 → 评分 +3
- 5F + 30F 同时底背离 → 评分 +5
- 1F + 5F + 30F 同时底背离 → 评分 +8（很强买入信号）

---

**文档版本**: V1.3 - K线面板优化设计（无缠论版）
**最后更新**: 2026-06-17
**作者**: Software Architect Agent
**审查者**: 待审
**状态**: 待评审
**配套文档**:
- [10_渲染架构设计_SmartWorkspace_v3.md](../ui/10_渲染架构设计_SmartWorkspace_v3.md)
- [10_UI线框设计_SmartWorkspace_v3.md](../ui/10_UI线框设计_SmartWorkspace_v3.md)
- [前端DDD架构与各个领域设计-v2.md](../API架构升级/前端DDD架构与各个领域设计-v2.md)
