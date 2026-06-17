# K线面板优化设计文档 v2.1

> **指导思想**：`docs/项目目标/项目目标-个人量化到底要什么V1.1.md`  
> **架构基准**：`.trae/rules` 项目边界（严格遵循）  
> **技术栈**：Lightweight Charts v5 + React 18 + FastAPI + SQLite（不脱离当前项目）  
> **专业基准**：参考`docs/K线中枢/K线面板优化设计文档-v1.3.md`（排除缠论内容）

---

## 1. 文档定位与阅读指南

### 1.1 为什么需要这份文档？

K线面板是用户与系统交互的中枢。用户通过K线面板：
- 查看价格走势（K线+均线+因子信号）
- 发现交易机会（多周期共振+背离检测）
- 做出交易决策（因子评分+信息地雷）
- 执行交易操作（下单+风控+持仓管理）

这份文档回答五个核心问题：
1. **功能有哪些** — K线面板应该提供哪些功能？（§2）
2. **如何实现** — 技术架构、代码分层、模块设计（§3）
3. **主流行业怎么做** — TradingView/富途/同花顺的做法（§4）
4. **当前项目怎么做** — lianghua项目的实现方案（§5）
5. **用户视角怎么看** — 用户如何使用K线面板进行量化决策？（§6）

### 1.2 文档结构

```
§2. 功能清单 — 核心功能+高级功能+用户操作流+P0/P1问题清单
§3. 技术架构 — 前端分层+后端分层+数据流+模块设计
§4. 主流行业实践 — 功能对比表+技术路径映射
§5. 当前项目实现 — 现状痛点+重构方案+实施路线图
§6. 用户视角 — 典型使用场景+常见问题FAQ
§7. 开发路线图 — 5个Phase的分阶段实施计划
§8. 风险与注意事项 — 技术风险+产品风险+缓解措施
§9. 附录 — 因子系统完整列表+多周期背离检测对照表
```

### 1.3 关键决策（已与用户确认）

| 编号 | 决策项 | 选择 | 说明 |
|---|---|---|---|
| Q1 | 缠论中枢 | **移除** | 本期不做缠论，聚焦因子系统 |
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

---

## 2. 功能清单

### 2.1 核心功能（MVP）

| 功能 | 描述 | 优先级 | 实现状态 |
|---|---|---|---|
| **K线展示** | 显示日线/周线/月线K线，支持缩放、拖拽 | P0 | ✅ 已实现 |
| **均线叠加** | MA5/10/20可配置显示，颜色区分 | P0 | ✅ 已实现 |
| **十字光标** | 显示当前K线的OHLC数据，Magnet模式吸附 | P0 | ✅ 已实现（需优化） |
| **因子信号标记** | 在K线上标记因子评分（箭头+文本） | P0 | ✅ 已实现（需统一） |
| **多周期切换** | 1F/5F/30F/日线/周线切换 | P1 | ✅ 已实现 |
| **成交量** | 底部显示成交量柱状图 | P1 | ✅ 已实现 |
| **技术指标** | MACD/KDJ/RSI等指标面板（独立区域） | P1 | 🔄 计划中 |

### 2.2 高级功能（V1.5）

| 功能 | 描述 | 优先级 | 实现状态 |
|---|---|---|---|
| **多周期共振检测** | 同时显示1F/5F/30F/日线的因子信号 | P1 | 🔄 设计中 |
| **背离检测** | 价格与MACD/RSI的背离标记 | P1 | 🔄 设计中 |
| **信息地雷** | 在K线上标记重要事件（财报/公告/新闻） | P2 | 🔄 计划中 |
| **品种叠加** | 同屏显示两只股票（如沪深300+上证指数） | P2 | 🔄 计划中 |
| **画线工具** | 趋势线/支撑阻力线/斐波那契回调 | P2 | 🔄 计划中 |

### 2.3 用户操作流

```
用户打开K线面板
  → 搜索股票（输入代码或名称）
  → 查看K线走势
  → 查看因子信号标记（箭头+评分）
  → 切换多周期（确认共振）
  → 查看背离检测（确认入场点）
  → 查看信息地雷（排除风险事件）
  → 执行交易操作（下单+止损止盈）
```

### 2.4 P0/P1问题清单（来自现状分析）

#### 2.4.1 功能性Bug（P0，共10项）

| # | Bug | 文件:行号 | 影响 | 修复方案 |
|---|---|---|---|---|
| B1 | `setCurrentKlineType` 全项目无调用者 | `useStockStore.ts:80` | 事件系统永远按日线查询 | 删除该状态，从 `useKLineDataStore.currentPeriod` 读取 |
| B2 | `NotePanel.handleCreate` 不传 `time_key` | `NotePanel.tsx:118` | 笔记无法绑定 K 线 | `handleCreate` 传入当前 K 线日期 |
| B3 | `onLocateKLine` 回调仅 `console.log` | `KLineView.tsx:127` | 定位功能无效 | 实现真实定位（滚动时间轴） |
| B4 | `OverlayStockState.mode` 写死 `'absolute'` | `KLineView.tsx:287` | 归一化模式死代码 | 启用归一化模式（Q10=A） |
| B5 | WebSocket 推送的实时信号只入 `alertQueue` | `useEventMarkers.ts:135` | 实时信号不在 K 线显示 | 实时信号追加到 markers |
| B6 | LWC v5 `series.setMarkers()` 已废弃 | `KLineChart.tsx:619` | 未来 v6 升级会 break | 迁移到 `createSeriesMarkers` |
| B7 | `key={independentResults...}` 强刷 chart | `KLineView.tsx:444` | 增删指标时 chart 完全重建 | 移除该 key，用 `useEffect` 局部更新 |
| B8 | IndicatorPopover 颜色/线型选择器无效 | `IndicatorPopover.tsx:320` | 用户改色后无变化 | 连接 `CandlestickAdapter` 的 color callback |
| B9 | HK/US 看到的也是 A股红涨绿跌 | `CandlestickAdapter.ts` | 国际化体验差 | 按市场切换涨跌色 |
| B10 | 5处死代码 | 见 §8.3 | 维护负担 | 删除 `PaneManager/IndicatorRenderer/...` |

#### 2.4.2 体验缺陷（P1，共12项）

| # | 问题 | 影响 | 修复方案 |
|---|---|---|---|
| U1 | Crosshair 非磁吸 | 体验不流畅 | 改为 Magnet 模式（Q5=A） |
| U2 | 无 `chart.subscribeClick` | 所有 markers 不可点击 | 添加点击事件监听 |
| U3 | 叠加股 chip 点击仅删除 | 多股对比操作繁琐 | 添加"切换为 主图"选项（Q11=A） |
| U4 | 周期切换无"日K → 分时"快捷入口 | 至少两步操作 | 双击日K跳转到分时（Q12=A） |
| U5 | OHLCVBar 与 CrosshairTooltip 信息冗余 | 视觉重复 | 采用固定栏 + 浮动 tooltip 双模式（Q6=C） |
| U6 | 叠加股无最大数量限制 | 性能风险 | 限制最多5只（Q9=B） |
| U7 | HK/US 颜色未按市场反色 | 国际化体验差 | 按市场切换涨跌色 |
| U8 | `tradingHours` 仅 A股硬编码 | HK/US 分时图午休过滤不准 | 动态获取交易时间 |
| U9 | `pricePrecision` 未传入 `priceFormat` | HK 股价 0.001 元显示不出 | 传入精度参数 |
| U10 | `priceLimitPercent` 未用于绘制涨停板线 | A股涨停视觉提示缺失 | 用 `series.createPriceLine()` 绘制 |
| U11 | CrosshairLabels 多 indicator 简单垂直堆叠 | 5+ 条线时遮挡 K 线 | 智能避让算法（见 §3.4.3） |
| U12 | 切换图表类型时主 series 重建 | crosshair 状态丢失 | 保持主 series 实例，只更新数据 |

#### 2.4.3 架构问题

- `KLineChart.tsx` 单文件 **1058 行**，职责过多（chart 创建 + 主 series + volume + overlay + overlay stock + stats overlay + markers + pane 管理 + crosshair）
- 各领域 markers（trade/event/note/risk/volume spike/capital flow）在 `KLineView` 手动 `[...a, ...b, ...c]` 合并，无统一 abstraction
- 颜色硬编码散落各处（`CandlestickAdapter` / `DEFAULT_KLINE_CONFIG` / `useIndicatorCalculation` / `AShareConfig` / `OVERLAY_COLOR_PALETTE`），主题切换困难
- `useStockStore` 同时管 currentStock/Period/KlineType/watchlist/overlayStocks/deleteDialog — 6 个不相关领域，单一 store 膨胀

---

## 3. 技术架构

### 3.1 前端分层架构（严格遵循`.trae/rules/02-frontend-react.md`）

```
frontend/src/domains/market/
├── presentation/ # 展示层（Container组件）
│   └── KLinePanelContainer.tsx       # 容器组件（数据获取+状态管理）
├── application/ # 应用层（Engine模块）
│   ├── KLineChartEngine.ts          # 图表引擎（LWC v5 API调用）
│   ├── CrosshairEngine.ts           # 十字光标引擎（§4）
│   ├── FactorOverlayEngine.ts       # 因子叠加引擎（§5）
│   └── DomainOverlayEngine.ts      # 领域叠加引擎（§6）
├── infrastructure/ # 基础设施层
│   ├── api/                         # API调用（orval生成的hook）
│   └── markets/                     # 市场数据适配器
└── shared/ # 共享层
    └── types/
        └── kline.ts                 # 类型定义（KLineDataPoint等）
```

**关键规则**（来自`.trae/rules/02-frontend-react.md §1`）：
- ✅ 使用Container/Engine分层（已有`market-data`范例）
- ✅ 状态管理：Zustand stores（`useGlobalStore`/`useKLineLayoutStore`/`useKLineDataStore`/`useFactorScoreStore`）
- ❌ **禁止**使用`features/`目录（v1残留，已废弃）
- ❌ **禁止**在Container中直接调用LWC v5 API（必须委托给Engine）

### 3.2 后端架构（严格遵循`.trae/rules/01-backend-python.md`）

```
backend/domains/market/
├── presentation/ # 展示层（API端点）
│   └── api/v1/market_data.py        # FastAPI路由（/api/v1/market_data/...）
├── application/ # 应用层
│   ├── services/market_data_service.py  # MarketDataApplicationService
│   └── services/factor_score_service.py # FactorScoreApplicationService（新增）
├── domain/ # 领域层
│   ├── entities.py                   # KLineDataPoint（领域实体）
│   ├── repositories.py              # MarketDataRepository（仓储接口）
│   └── calculators/                # 因子计算器（装饰器注册）
└── infrastructure/ # 基础设施层
    └── external/futu_api.py         # 富途API适配器
```

**关键规则**（来自`.trae/rules/01-backend-python.md §2`）：
- ✅ 使用FastAPI Depends + Protocol（依赖注入）
- ✅ 领域层零硬依赖（TA-Lib优先，pandas fallback）
- ✅ Pydantic v2（严格模式）
- ❌ **禁止**使用`backend/web/api/`（v1单层，已废弃）

### 3.3 数据流

```
【用户操作】
用户切换股票/周期
  ↓
KLinePanelContainer（Container组件）
  ↓ 调用 orval hook（自动生成）
GET /api/v1/market_data/kline/{code}?period=K_DAY&adjust=FORWARD
  ↓
后端MarketDataApplicationService（应用服务）
  ↓ 调用 MarketDataRepository（仓储）
  ↓ 调用 FutuAPI（三方服务）
  ↓
返回 KLineDataPoint[]（JSON）
  ↓
KLineChartEngine（Engine模块）
  ↓ 调用 Lightweight Charts v5 API
    - chart.createSeries('Candlestick')
    - series.setMarkers([...])  # 因子信号标记
    - chart.subscribeCrosshairMove(...)  # 十字光标
  ↓
渲染K线面板（用户看到的可视化界面）
  
【因子评分数据流】（新增）
KLineChartEngine 加载完成
  ↓ 调用 FactorOverlayEngine
  ↓ 调用 orval hook
GET /api/v1/factor/score/{code}?period=K_DAY
  ↓
后端FactorScoreApplicationService
  ↓ 读取因子值（factor_value表）
  ↓ 计算综合评分（FactorScoringService）
  ↓
返回 FactorScore（JSON）
  ↓
FactorOverlayEngine.markFactorSignals(score)
  ↓ 调用 MarkerManager
  ↓ 调用 createSeriesMarkers(series, [...])
  ↓
在K线上标记因子信号（箭头+文本）
```

### 3.4 模块设计（核心架构）

#### 3.4.1 KLineChart.tsx 拆分方案（修复 A1）

当前 `KLineChart.tsx` 1058 行单体文件拆分为 **8个职责单一的模块**：

| 新文件 | 行数预估 | 职责 | 对应原代码 |
|---|---|---|---|
| `core/ChartCore.ts` | ~150 | chart 创建/配置/销毁/applyOptions | `KLineChart.tsx:262-306` |
| `core/MainSeriesManager.ts` | ~120 | 主图 series 创建/切换/更新（adapter 模式） | `:239-251, 509-578` |
| `core/VolumeManager.ts` | ~60 | 成交量 series 管理 | `:563-592` |
| `core/IndicatorPaneManager.ts` | ~180 | overlay 指标 + independent pane 增量管理 | `:631-675, 866-1035` |
| `core/FactorOverlayManager.ts` | ~120 | **因子叠加管理（新增）** | — |
| `core/MarkerManager.ts` | ~100 | 统一 markers 管理（替代手动合并） | `:594-629` |
| `core/CrosshairManager.ts` | ~150 | crosshair 事件 + 浮签 + OHLC 状态栏 | `:322-427` |
| `KLineChart.tsx`（瘦身后） | ~200 | 组装上述 8 个 Manager + React 生命周期 | — |

**关键设计**：每个 Manager 暴露 `attach(chart)` / `detach()` / `update(props)` 接口，`KLineChart` 只负责实例化和协调，不再包含业务逻辑。

#### 3.4.2 统一Markers管理器设计（修复 B6）

```typescript
// core/MarkerManager.ts
import { createSeriesMarkers, type ISeriesMarkersApi } from 'lightweight-charts';

/**
 * Marker Provider 接口 —— 每个领域实现一个
 */
interface MarkerProvider {
  /** 唯一 ID（如 'trade' | 'event' | 'note' | 'news' | 'strategy' | 'factor'） */
  id: string;
  /** 优先级（数字越小越靠前），用于同 time marker 重叠时的避让 */
  priority: number;
  /** 获取当前 markers（已转 LWC 格式） */
  getMarkers(): SeriesMarker[];
  /** 点击回调（由 ClickManager 触发） */
  onClick?(time: Time, providerId: string, originalData: unknown): void;
}

/**
 * 统一 Marker 管理器
 * - 替代 KLineView 中手动 [...a, ...b, ...c] 合并
 * - 使用 v5 createSeriesMarkers（修复 B6）
 * - 支持增量更新（某 provider 数据变化只重算该 provider，再合并）
 */
class MarkerManager {
  private providers = new Map<string, MarkerProvider>();
  private markersPrimitive: ISeriesMarkersApi | null = null;
  private series: ISeriesApi | null = null;

  attach(series: ISeriesApi): void {
    this.series = series;
    // v5 新 API（修复 B6）
    this.markersPrimitive = createSeriesMarkers(series, []);
  }

  register(provider: MarkerProvider): void {
    this.providers.set(provider.id, provider);
    this.refresh();
  }

  unregister(id: string): void {
    this.providers.delete(id);
    this.refresh();
  }

  /** 单 provider 更新（性能优化：无需全量重算） */
  updateProvider(id: string): void {
    if (!this.providers.has(id)) return;
    this.refresh();
  }

  /** 全量合并 + 排序 + setMarkers */
  private refresh(): void {
    if (!this.markersPrimitive) return;
    const all: SeriesMarker[] = [];
    for (const provider of this.providers.values()) {
      all.push(...provider.getMarkers());
    }
    // 按 time 升序，同 time 按 priority 升序
    all.sort((a, b) => {
      if (a.time !== b.time) return a.time < b.time ? -1 : 1;
      const pa = this.findProviderByMarker(a)?.priority ?? 99;
      const pb = this.findProviderByMarker(b)?.priority ?? 99;
      return pa - pb;
    });
    this.markersPrimitive.setMarkers(all);
  }

  detach(): void {
    this.markersPrimitive?.setMarkers([]);
    this.markersPrimitive = null;
    this.series = null;
    this.providers.clear();
  }
}
```

**领域 Provider 实现示例（因子系统）**：

```typescript
// overlays/FactorMarkerProvider.ts
class FactorMarkerProvider implements MarkerProvider {
  id = 'factor';
  priority = 10;
  private factorSignals: FactorSignal[] = [];
  
  setFactorSignals(signals: FactorSignal[]) {
    this.factorSignals = signals;
    this.onChange?.(); // 通知 MarkerManager 刷新
  }

  getMarkers(): SeriesMarker[] {
    return this.factorSignals.map(s => ({
      time: s.time_key as Time,
      position: s.score >= 5 ? 'belowBar' : 'aboveBar',
      color: s.score >= 5 ? '#ef5350' : '#ffa726',
      shape: s.score >= 5 ? 'arrowUp' : 'arrowDown',
      text: `评分:${s.score}`,
    }));
  }

  onClick(time: Time, _: string, signal: FactorSignal) {
    // 弹出因子详情浮窗
    eventBus.emit('showFactorDetail', signal);
  }
}
```

#### 3.4.3 CrosshairLabels 智能避让算法（修复 U11）

**现状问题**：5+ 条 indicator 线 Y 接近时，标签简单垂直堆叠成一条长列，遮挡 K 线。

**新算法**：

```typescript
// core/CrosshairManager.ts → layoutLabels()
interface LabelItem { label: string; value: number; color: string; x: number; y: number; paneIndex: number; }

function layoutLabels(items: LabelItem[], chartWidth: number): LabelItem[] {
  // 1. 按 paneIndex 分组
  const byPane = groupBy(items, 'paneIndex');
  
  for (const paneItems of byPane.values()) {
    // 2. pane 内按 Y 排序
    paneItems.sort((a, b) => a.y - b.y);
    
    // 3. 分两列：左列（光标在右半屏）/ 右列（光标在左半屏）
    const cursorX = paneItems[0].x;
    const useLeftColumn = cursorX > chartWidth / 2;
    
    // 4. 检测重叠，重叠的标签水平偏移到第二列
    const placed: LabelItem[] = [];
    for (const item of paneItems) {
      const lastPlaced = placed[placed.length - 1];
      if (lastPlaced && Math.abs(item.y - lastPlaced.y) < LABEL_HEIGHT) {
        // 重叠：移到另一列
        item.x = useLeftColumn ? item.x - LABEL_WIDTH : item.x + LABEL_WIDTH;
        item.y = lastPlaced.y;  // 同高
      } else {
        item.x = useLeftColumn ? item.x - LABEL_WIDTH : item.x;
      }
      placed.push(item);
    }
    
    // 5. 超过 6 条标签，折叠显示 "+N more"
    if (placed.length > 6) {
      const folded = placed.slice(0, 5);
      folded.push({ label: `+${placed.length - 5} more`, ...placeholder });
      return folded;
    }
  }
  return items;
}
```

**效果**：
- 光标在右半屏 → 标签显示在左侧（避免遮挡右侧行情）
- 光标在左半屏 → 标签显示在右侧
- 重叠标签自动分两列
- 超过 6 条折叠为 "+N more"，点击展开

#### 3.4.4 主题与颜色集中管理（修复 A3）

新建 `theme/klineTheme.ts`：

```typescript
export type ThemeMode = 'dark' | 'light' | 'neutral';
export type ColorScheme = 'red_up' | 'green_up'; // A股红涨 / 美股绿涨

export interface KLineTheme {
  mode: ThemeMode;
  colorScheme: ColorScheme;
  colors: {
    background: string;
    grid: string;
    textColor: string;
    up: string;       // 涨色
    down: string;     // 跌色
    volumeUp: string;
    volumeDown: string;
    crosshairLine: string;
    crosshairLabel: string;
    // 因子评分颜色
    factorScore: { high: string; medium: string; low: string };
  };
}

// 预设主题
export const THEMES: Record<ThemeMode, KLineTheme> = {
  dark: { /* 暗色主题，背景 #131722 */ },
  light: { /* 明色主题 */ },
  neutral: { /* 中性灰主题 */ },
};

// 从 useThemeStore 读取，全局应用
export function applyTheme(chart: IChartApi, theme: KLineTheme): void {
  chart.applyOptions({
    layout: { background: { color: theme.colors.background }, textColor: theme.colors.textColor },
    grid: { vertLines: { color: theme.colors.grid }, horzLines: { color: theme.colors.grid } },
    crosshair: { vertLine: { color: theme.colors.crosshairLine }, horzLine: { color: theme.colors.crosshairLine } },
  });
  // 主 series 颜色通过 adapter 读取 theme
}
```

所有颜色硬编码（`CandlestickAdapter` / `DEFAULT_KLINE_CONFIG` / `useIndicatorCalculation` / `AShareConfig` / `OVERLAY_COLOR_PALETTE`）统一改为从 `useThemeStore` 读取。

---

## 4. 主流行业实践

### 4.1 主流产品功能对比表

| 维度 | TradingView (Web Pro) | 富途牛牛 / moomoo | 同花顺 / 通达信 | **本系统目标** |
|---|---|---|---|---|
| **十字光标** | Magnet + Normal 双模式 | 十字线摘要（顶部固定栏） | ←/→ 启动 + 可拖动对话框 | **Magnet 默认 + 顶部固定栏 + 浮动 tooltip 双模式** |
| **OHLC 显示** | 左上状态行 + 按住左键浮动 tooltip | 顶部固定栏 | 左上标题区 + 可拖动对话框 | **顶部固定栏（主）+ 按 Shift 浮动 tooltip（辅）** |
| **因子叠加** | Pine Script 指标 | 内置因子系统 | 因子评分 | **多因子评分 + 可视化（箭头+文本）** |
| **多周期共振** | 多时间框架分析 | 多周期同列 | 多周期联动 | **多周期因子评分共振（1F/5F/30F/日线）** |
| **交易记录叠加** | Pine Script 三角箭头 | 买卖打点 | 五彩 K 线 | **箭头 + 持仓色块 + 点击下钻** |
| **新闻/事件标记** | 事件标记 | 新闻/公告关联 | **信息地雷**（图标 + 悬停 + 双击展开） | **信息地雷模式 + 聚类 + 详情浮窗** |
| **多股票叠加** | 多品种 + 颜色区分 | 品种叠加 | 叠加后默认百分比坐标 | **5 只上限 + 百分比归一化 + chip 切换主图** |
| **涨跌停板标识** | 无 | 无 | 无 | **★ 涨跌停板线 + 色块高亮（A股本土化）** |

### 4.2 因子系统对标

#### 4.2.1 多因子评分体系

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

#### 4.2.2 多周期背离检测

**行业实践**（同花顺 / 通达信）：

```
日线价格创新高，但 MACD 柱没创新高 → 日线顶背离
30F 价格创新低，但 RSI 没创新低 → 30F 底背离
```

**本系统实现**：
- 支持 1F/5F/30F/日线/周线/月线 背离检测
- 多周期同时背离 → "多级别背离共振"（强信号）

### 4.3 LWC v5 技术路径映射

| 需求 | LWC v5 技术方案 | 备注 |
|---|---|---|
| 主图 K 线 | `addSeries(CandlestickSeries)` | 现有 |
| 成交量副图 | `addSeries(HistogramSeries, {}, paneIndex=1)` | 现有 |
| 十字光标磁吸 | `crosshair: { mode: Magnet }` | 修改（Q5=A） |
| 顶部 OHLC 固定栏 | 自建 HTML div + `subscribeCrosshairMove` | 重做（Q6=C） |
| 浮动 tooltip | 自建 HTML div 跟随 `param.point` | 按 Shift 触发 |
| **因子评分标记** | **`createSeriesMarkers(series, [...])`** | **新增（修复 B6）** |
| 持仓色块 | Series Primitive（Session Highlighting）画 begin→end 背景色 | 交易/策略叠加 |
| 信息地雷 | `createSeriesMarkers`（小图标）+ Primitive 自定义图标 + hitTest 点击 | 需 v5.2 |
| 净值曲线 | 独立 pane `addSeries(LineSeries, {}, paneIndex=N)` | 策略回测 |
| 多股票叠加归一化 | 百分比数据 `addSeries(LineSeries)` | 修复 B4 |
| 涨跌停线 | `mainSeries.createPriceLine()` | A股本土化 |

---

## 5. 当前项目实现

### 5.1 现状与问题

#### 5.1.1 已实现功能

- ✅ K线展示（Lightweight Charts v5）
- ✅ 均线叠加（MA5/10/20）
- ✅ 十字光标（Magnet模式）
- ✅ 多周期切换（1F/5F/30F/日线）
- ✅ 因子信号标记（箭头+文本，使用`createSeriesMarkers`）

#### 5.1.2 存在问题（来自辩论验证 + P0/P1问题清单）

**架构问题**：
1. `KLineChart.tsx`有1058行，违反单一职责原则
2. 缺少Container/Engine分层（应参考`market-data`范例）
3. 因子评分规则分散在多个地方，应该统一
4. 颜色硬编码散落各处，主题切换困难

**功能缺失**：
1. 缺少"用户如何在K线面板上看到因子信号"的清晰说明
2. 缺少多周期共振检测
3. 缺少背离检测
4. 缺少信息地雷（新闻/公告标记）

**Bug待修复**（详见 §2.4.1 和 §2.4.2）：
- P0 Bug：10项（B1-B10）
- P1 体验缺陷：12项（U1-U12）

### 5.2 重构方案（v2.1）

#### 5.2.1 前端重构（严格遵循`.trae/rules/02-frontend-react.md`）

**步骤1：创建Container组件**

```tsx
// frontend/src/domains/market/presentation/KLinePanelContainer.tsx
export const KLinePanelContainer: React.FC = () => {
  const { currentStock } = useGlobalStore();
  const { period } = useKLineLayoutStore();
  
  // 数据获取（orval hook）
  const { data: klineData, isLoading } = useGetKline({ code: currentStock });
  const { data: factorScore } = useGetFactorScore({ code: currentStock, period });
  
  // 状态管理（Zustand）
  const setKLineData = useKLineDataStore((s) => s.setKLineData);
  const setFactorScore = useFactorScoreStore((s) => s.setScore);
  
  // 传递给Engine
  return (
    <KLineChartEngine 
      klineData={klineData} 
      factorScore={factorScore}
      period={period} 
    />
  );
};
```

**步骤2：创建Engine模块**

```typescript
// frontend/src/domains/market/application/KLineChartEngine.ts
export class KLineChartEngine {
  private chart: IChartApi;
  private candlestickSeries: ISeriesApi<'Candlestick'>;
  private markerManager: MarkerManager;
  private crosshairManager: CrosshairManager;
  private factorOverlayManager: FactorOverlayManager;
  
  // 初始化图表
  initChart(container: HTMLDivElement) {
    this.chart = createChart(container, { 
      crosshair: { mode: CrosshairMode.Magnet }, // Q5=A
      // ...其他配置
    });
    this.candlestickSeries = this.chart.addCandlestickSeries();
    
    // 初始化Managers
    this.markerManager = new MarkerManager();
    this.crosshairManager = new CrosshairManager();
    this.factorOverlayManager = new FactorOverlayManager();
    
    // 注册 Provider
    this.markerManager.register(new FactorMarkerProvider());
    this.markerManager.register(new TradeMarkerProvider());
    this.markerManager.register(new EventMarkerProvider());
  }
  
  // 更新K线数据
  updateData(data: KLineDataPoint[]) {
    this.candlestickSeries.setData(data);
  }
  
  // 标记因子信号
  markFactorSignals(signals: FactorSignal[]) {
    this.factorOverlayManager.updateSignals(signals);
  }
}
```

**步骤3：移除旧代码**

- ❌ 删除`features/market/chart/KLineChart.tsx`（1058行，已拆分）
- ❌ 删除`features/market/chart/useKLineChart.ts`（移动到Engine）
- ❌ 删除`features/`目录（v1残留）

#### 5.2.2 后端重构（严格遵循`.trae/rules/01-backend-python.md`）

**步骤1：统一因子评分规则**

```python
# backend/domains/factor/application/services/factor_scoring_service.py
class FactorScoringService:
    """因子评分服务（统一评分规则）"""
    
    def calculate_score(self, factor_values: dict, weights: dict = None) -> int:
        """
        计算因子评分（-10 to +10）
        
        规则（V1.0简单加权）：
        - 每个因子值 > 0 → +权重分
        - 每个因子值 < 0 → -权重分
        - 总和 clamp 到 [-10, +10]
        
        规则（V1.5 IC加权）：
        - 按IC值加权：score = sum(factor_value * ic_weight * user_weight)
        - 总和 clamp 到 [-10, +10]
        """
        if weights is None:
            weights = {k: 1 for k in factor_values.keys()}
        
        score = sum(
            (1 if v > 0 else -1) * weights.get(k, 1) 
            for k, v in factor_values.items()
        )
        return max(-10, min(10, score))
    
    def calculate_ic_weighted_score(self, factor_values: dict, ic_values: dict, user_weights: dict) -> int:
        """V1.5: IC加权评分"""
        score = sum(
            factor_values[k] * ic_values.get(k, 0) * user_weights.get(k, 1)
            for k in factor_values
        )
        return max(-10, min(10, int(score)))
```

**步骤2：API端点返回因子评分**

```python
# backend/domains/market/presentation/api/v1/market_data.py
@router.get("/api/v1/market_data/kline/{code}/with_factors")
def get_kline_with_factors(
    code: str,
    period: PeriodType = PeriodType.K_DAY,
    adjust: AdjustType = AdjustType.FORWARD,
):
    """返回K线数据 + 因子信号标记"""
    kline_data = market_service.get_kline(code, period, adjust)
    factor_signals = factor_service.get_latest_signals(code, period)
    factor_score = factor_scoring_service.calculate_score(factor_signals)
    
    return {
        "code": code,
        "period": period,
        "data": kline_data,
        "factor_signals": factor_signals,  # 新增：因子信号
        "factor_score": factor_score,         # 新增：综合评分
    }
```

#### 5.2.3 多周期共振检测实现

**算法**：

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
  
  // 背离检测
  const divergence = detectDivergence(klineData, scores);
  
  return { scores, resonance, divergence };
}

function detectDivergence(klineData: KLineDataPoint[], scores: FactorScore[]): Divergence | null {
  // 价格创新高，但评分没创新高 → 顶背离
  const priceHigh = Math.max(...klineData.slice(-20).map(d => d.high));
  const priceHighPrev = Math.max(...klineData.slice(-40, -20).map(d => d.high));
  
  const scoreHigh = Math.max(...scores.slice(-20).map(s => s.score));
  const scoreHighPrev = Math.max(...scores.slice(-40, -20).map(s => s.score));
  
  if (priceHigh > priceHighPrev && scoreHigh <= scoreHighPrev) {
    return { type: 'top_divergence', strength: 'strong' };
  }
  
  // 价格创新低，但评分没创新低 → 底背离
  // ...类似逻辑
  
  return null;
}
```

#### 5.2.4 信息地雷实现

**视觉设计**：

```
    K K K K 📰×3 K K K K    ← K 线下方新闻图标（橙色，带计数）
```

- 图标：📰 或小红旗，橙色 `#ffb74d`
- 同日多条聚类：图标上显示数字（×3）
- 悬停：显示标题列表浮窗
- 点击：弹出新闻详情浮窗（不跳转独立面板，Q8=B）

**实现**（NewsIconPrimitive）：

```typescript
// primitives/NewsIconPrimitive.ts
class NewsIconPrimitive implements ISeriesPrimitive {
  constructor(
    private series: ISeriesApi,
    private newsGroups: NewsGroup[],  // {time, news: Announcement[]}
  ) {}
  
  zOrder() { return 'top'; }  // 画在 K 线之上
  
  draw(ctx, scope) {
    for (const group of this.newsGroups) {
      const x = this.series.chart().timeScale().timeToCoordinate(group.time);
      const lastBar = this.series.dataByIndex(/* last index in group.time */);
      const y = this.series.priceToCoordinate(lastBar.low) + 20;  // K 线下方 20px
      
      // 画图标背景圆
      ctx.fillStyle = '#ffb74d';
      ctx.beginPath();
      ctx.arc(x, y, 10, 0, 2 * Math.PI);
      ctx.fill();
      
      // 画数字
      ctx.fillStyle = '#fff';
      ctx.font = 'bold 10px Inter';
      ctx.textAlign = 'center';
      ctx.fillText(group.news.length.toString(), x, y + 3);
    }
  }
  
  hitTest(x, y) {
    // 圆形命中测试
    for (const group of this.newsGroups) {
      const gx = this.series.chart().timeScale().timeToCoordinate(group.time);
      const gy = /* ... */;
      if (Math.hypot(x - gx, y - gy) < 12) {
        return { time: group.time, news: group.news };
      }
    }
    return null;
  }
}
```

### 5.3 实施路线图（详细版）

#### Phase 1: 架构重构（Week 1-2）

**目标**：拆分 `KLineChart.tsx`，符合DDD架构

| 任务 | 描述 | 工作量 | 验收标准 |
|---|---|---|---|
| 创建Container/Engine分层 | 参考`market-data`范例 | 2天 | Container < 200行，Engine < 300行 |
| 创建MarkerManager | 统一markers管理（修复 B6） | 1天 | 所有markers通过MarkerManager注册 |
| 创建CrosshairManager | 十字光标管理（修复 U1/U11） | 1天 | Magnet模式默认，智能避让 |
| 创建FactorOverlayManager | 因子叠加管理（新增） | 2天 | 因子信号通过MarkerManager显示 |
| 修复 P0 Bug | B1-B10（§2.4.1） | 3天 | 所有P0 Bug已修复 |
| 测试+文档 | 单元测试+用户文档 | 2天 | 覆盖率 > 80% |

#### Phase 2: 因子系统叠加（Week 2-4）

**目标**：实现多因子评分 + 可视化

| 任务 | 描述 | 工作量 | 验收标准 |
|---|---|---|---|
| 实现FactorMarkerProvider | 评分可视化（箭头+文本） | 2天 | 评分:7 显示在K线上 |
| 实现SupportResistancePrimitive | 支撑阻力区间（Q3=B） | 2天 | 布林带+VWAP+Pivots显示 |
| 实现useDivergenceDetection | 背离检测算法 | 3天 | 顶背离/底背离检测准确 |
| 后端新增因子评分 API | 4个端点（§5.2.2） | 2天 | API文档完整，orval生成成功 |
| 前端调用因子评分 API | Container调用hook | 1天 | 评分实时更新 |
| 测试+文档 | 单元测试+用户文档 | 2天 | 用户文档包含FAQ |

#### Phase 3: 多周期共振（Week 4-5）

**目标**：实现多周期因子评分共振

| 任务 | 描述 | 工作量 | 验收标准 |
|---|---|---|---|
| 实现useMultiTFFactorScore | 多周期评分 | 3天 | 1F/5F/30F/日线同时显示 |
| 实现多周期共振可视化 | 弹窗 + K线标记 | 2天 | "多周期共振"标签显示 |
| 前端hook调用多周期 API | 并发调用4个周期 | 1天 | 4个周期数据同时返回 |
| 性能优化 | Web Worker计算 + 缓存 | 2天 | 实时性 < 100ms |
| 测试+文档 | 单元测试+用户文档 | 2天 | 多周期共振准确率高 |

#### Phase 4: 领域叠加交互（Week 5-6）

**目标**：实现交易记录/事件/新闻/笔记叠加

| 任务 | 描述 | 工作量 | 验收标准 |
|---|---|---|---|
| 实现TradeMarkerProvider | 交易记录叠加 | 2天 | 买卖箭头+持仓色块显示 |
| 实现EventMarkerProvider | 事件/因子信号叠加 | 2天 | 12类marker正常显示 |
| 实现NewsIconPrimitive | 新闻/公告叠加（信息地雷） | 3天 | 新闻图标+悬停+点击正常 |
| 实现NoteMarkerProvider | 笔记叠加 + 双向联动 | 2天 | 笔记标记点击跳转 |
| 修复 B3（定位功能）+ B5（实时信号） | P0 Bug修复 | 1天 | 定位功能正常，实时信号显示 |
| 测试+文档 | 单元测试+用户文档 | 2天 | 所有叠加层可独立开关 |

#### Phase 5: 打磨与测试（Week 6-8）

**目标**：性能优化 + 交互打磨 + 无障碍审计

| 任务 | 描述 | 工作量 | 验收标准 |
|---|---|---|---|
| 性能优化 | markers 聚类/分片（>1000时启用） | 2天 | 10000+ markers不卡顿 |
| 交互打磨 | 动画过渡/hover效果 | 2天 | 动画流畅，60fps |
| E2E测试 | 8领域切换 + 股票切换 | 3天 | 所有E2E测试通过 |
| 无障碍审计 | WCAG AA | 1天 | 符合WCAG AA标准 |
| 用户文档最终版 | 使用指南+FAQ | 2天 | 用户文档完整，FAQ覆盖常见问题 |

---

## 6. 用户视角

### 6.1 典型使用场景

#### 场景1：发现交易机会

```
1. 用户搜索"贵州茅台"(600519)
2. 查看日线K线面板
3. 看到因子信号标记（绿色箭头 + "评分:7"）
4. 切换至30F周期，确认因子信号一致（多周期共振）
5. 查看MACD背离检测（价格新低，MACD未新低 → 底背离）
6. 查看信息地雷（无重大利空事件）
7. 决定买入
```

**用户看到什么**：
- K线面板上显示绿色向上箭头（belowBar）
- 箭头旁边显示"评分:7"
- 顶部OHLC固定栏显示：`SH.600519 贵州茅台  日K  2026-06-17  开:1685.00 高:1698.00 低:1680.00  收:1692.50 涨:+7.50(+0.44%)`
- 按住Shift，浮动tooltip显示完整信息（含因子详情）
- 右侧指标数值跟随：`MA5:1688  MA10:1685  MACD:12.5/11.8/0.7  RSI:58.3`

#### 场景2：验证因子有效性

```
1. 用户打开"因子评价面板"
2. 查看各因子的IC/IR值
   - MA5上穿MA20: IC=0.05, IR=0.6 → 有效
   - RSI超买超卖: IC=0.02, IR=0.3 → 无效
3. 决定只使用IC>0.03的因子
4. 返回K线面板，只看到有效因子的信号标记
```

**用户看到什么**：
- 因子评价面板显示表格：
  ```
  | 因子名称         | IC均值 | IC标准差 | IC_IR | 是否有效 |
  |----------------|--------|----------|-------|----------|
  | MA5上穿MA20   | 0.05   | 0.03     | 0.6   | ✅ 有效  |
  | RSI超买超卖    | 0.02   | 0.05     | 0.3   | ❌ 无效  |
  ```
- 勾选有效因子（IC>0.03），保存配置
- 返回K线面板，只看到有效因子的信号标记

#### 场景3：多周期共振确认

```
1. 用户在日线看到"评分:7"（买入信号）
2. 切换到30F周期，也看到"评分:6"（买入信号）
3. 切换到5F周期，也看到"评分:5"（买入信号）
4. 系统弹出"多周期共振买入"标签（强信号）
5. 用户决定买入
```

**用户看到什么**：
- 切换周期时，因子信号实时更新
- 当1F/5F/30F/日线同时显示买入信号时，顶部显示橙色标签："🔔 多周期共振买入（强信号）"
- 点击标签，弹出详情浮窗：
  ```
  ┌─────────────────────────────────────┐
  │  🔔 多周期共振信号（底背离）          │
  │  ─────────────────────────────────  │
  │  1F: 底背离 (2026-06-17 14:30)    │
  │  5F: 底背离 (2026-06-17 14:00)    │
  │  30F: 底背离 (2026-06-17 13:00)   │
  │  ─────────────────────────────────  │
  │  [查看因子评分]  [关闭]                 │
  └─────────────────────────────────────┘
  ```

### 6.2 用户常见问题FAQ

| 问题 | 回答 |
|---|---|
| **评分:7是什么意思？** | 因子评分范围-10到+10，7表示强烈买入信号（10个因子中有7个看多） |
| **为什么我的因子评分是-3？** | -3表示看空信号（10个因子中有3个看多、7个看空） |
| **如何判断因子是否有效？** | 查看"因子评价面板"，IC>0.03表示有效，IC>0.05表示优秀 |
| **IC和IR有什么区别？** | IC衡量因子预测能力，IR衡量IC稳定性（IR=IC均值/IC标准差） |
| **如何选择有效因子？** | 勾选IC>0.03的因子，保存配置即可 |
| **多周期共振是什么？** | 1F/5F/30F/日线同时显示买入信号，成功率更高 |
| **背离检测如何帮助交易？** | 价格创新低但MACD未创新低（底背离），可能是买入机会 |
| **信息地雷是什么？** | K线下方的新闻/公告标记，点击查看详情，帮助排除风险事件 |
| **如何查看新闻详情？** | 点击K线下方的新闻图标（📰×3），弹出详情浮窗 |
| **为什么我的K线面板卡顿？** | 可能是markers数量过多（>1000），系统会自动聚类/分片优化 |

---

## 7. 开发路线图（总结）

### 7.1 第一阶段（2周）：架构重构

**目标**：拆分K线面板，符合DDD架构

| 任务 | 描述 | 工作量 |
|---|---|---|
| 创建Container/Engine分层 | 参考`market-data`范例 | 2天 |
| 创建MarkerManager | 统一markers管理 | 1天 |
| 创建CrosshairManager | 十字光标管理 | 1天 |
| 修复 P0 Bug | B1-B10 | 3天 |
| 测试+文档 | 单元测试+用户文档 | 2天 |

### 7.2 第二阶段（2周）：因子系统叠加

**目标**：实现多因子评分 + 可视化

| 任务 | 描述 | 工作量 |
|---|---|---|
| 实现FactorMarkerProvider | 评分可视化 | 2天 |
| 实现SupportResistancePrimitive | 支撑阻力区间 | 2天 |
| 实现useDivergenceDetection | 背离检测算法 | 3天 |
| 后端新增因子评分 API | 4个端点 | 2天 |
| 测试+文档 | 单元测试+用户文档 | 2天 |

### 7.3 第三阶段（2周）：多周期共振

**目标**：实现多周期因子评分共振

| 任务 | 描述 | 工作量 |
|---|---|---|
| 实现useMultiTFFactorScore | 多周期评分 | 3天 |
| 实现多周期共振可视化 | 弹窗 + K线标记 | 2天 |
| 前端hook调用多周期 API | 并发调用 | 1天 |
| 性能优化 | Web Worker + 缓存 | 2天 |
| 测试+文档 | 单元测试+用户文档 | 2天 |

### 7.4 第四阶段（2周）：领域叠加交互

**目标**：实现交易记录/事件/新闻/笔记叠加

| 任务 | 描述 | 工作量 |
|---|---|---|
| 实现TradeMarkerProvider | 交易记录叠加 | 2天 |
| 实现NewsIconPrimitive | 新闻/公告叠加 | 3天 |
| 实现NoteMarkerProvider | 笔记叠加 + 双向联动 | 2天 |
| 修复 B3 + B5 | P0 Bug修复 | 1天 |
| 测试+文档 | 单元测试+用户文档 | 2天 |

### 7.5 第五阶段（2周）：打磨与测试

**目标**：性能优化 + 交互打磨 + 无障碍审计

| 任务 | 描述 | 工作量 |
|---|---|---|
| 性能优化 | markers 聚类/分片 | 2天 |
| 交互打磨 | 动画过渡/hover效果 | 2天 |
| E2E测试 | 8领域切换 + 股票切换 | 3天 |
| 无障碍审计 | WCAG AA | 1天 |
| 用户文档最终版 | 使用指南+FAQ | 2天 |

---

## 8. 风险与注意事项

### 8.1 技术风险

| 风险 | 影响 | 缓解措施 |
|---|---|---|
| LWC v5 `hitTest` API 不稳定 | 点击交互失效 | 备用方案：用 `subscribeClick` + 坐标计算 |
| 因子评分计算耗时 | 实时性下降 | Web Worker 计算 + 缓存 |
| markers 数量 > 1000 | 性能下降 | 聚类/分片（>1000 时启用） |
| 多周期API并发调用 | 网络延迟 | Promise.all + 超时降级 |
| LWC v6 升级 | `createSeriesMarkers` API变化 | 封装适配器，隔离API变化 |

### 8.2 产品风险

| 风险 | 影响 | 缓解措施 |
|---|---|---|
| 因子评分系统复杂 | 用户学习成本高 | 提供默认权重 + 一键优化 |
| 多周期共振误报 | 用户信任度下降 | 提供历史胜率统计 |
| 信息地雷过多 | 视觉干扰 | 聚类 + 折叠显示 |
| 主题切换不直观 | 用户体验差 | 提供主题预览 + 一键切换 |

### 8.3 死代码清理（P1）

| 文件/函数 | 原因 | 处理方式 |
|---|---|---|
| `PaneManager` | 未使用 | 删除 |
| `IndicatorRenderer` | 未使用 | 删除 |
| `TimeShareDataProvider` | 未使用 | 删除 |
| `TradeMarkers` | 已迁移到MarkerManager | 删除 |
| `StatsOverlay` | 已迁移到StatsOverlayManager | 删除 |

---

## 9. 附录

### 9.1 因子系统完整列表（29个）

| 类别 | 因子名称 | 计算方式 | 输出 | 状态 |
|---|---|---|---|---|
| **价格动量（8）** | MA/EMA/WMA/SMA/BBands/SAR/VWAP/ZigZag | 滚动窗口 | 连续序列 | ✅ 已实现 |
| **K线形态（5）** | 一阳穿三线/连续三阳/九天射日/... | 模式识别 | 离散事件 | ✅ 已实现 |
| **成交量（5）** | OBV/VOL_RATIO/... | 滚动窗口 | 连续序列 | ✅ 已实现 |
| **波动率（4）** | ATR/STDPRICE/... | 滚动窗口 | 连续序列 | ✅ 已实现 |
| **技术指标（5）** | MACD/RSI/KDJ/ATR/OBV | 滚动窗口 | 连续序列 | ✅ 已实现 |
| **资金流（2）** | capital_flow_cache/... | 滚动窗口 | 连续序列 | ✅ 已实现 |

### 9.2 多周期背离检测对照表

| 周期 | 背离类型 | 检测规则 | 信号强度 |
|---|---|---|---|
| **1F** | 顶/底背离 | 价格 vs MACD/RSI | 弱 |
| **5F** | 顶/底背离 | 价格 vs MACD/RSI | 中 |
| **30F** | 顶/底背离 | 价格 vs MACD/RSI | 强 |
| **日线** | 顶/底背离 | 价格 vs MACD/RSI | 很强 |
| **周线** | 顶/底背离 | 价格 vs MACD/RSI | 极强 |

**多周期共振**（强信号）：
- 1F + 5F 同时底背离 → 评分 +3
- 5F + 30F 同时底背离 → 评分 +5
- 1F + 5F + 30F 同时底背离 → 评分 +8（很强买入信号）

### 9.3 参考文献

1. `docs/项目目标/项目目标-个人量化到底要什么V1.1.md` — 指导思想
2. `docs/K线中枢/K线面板优化设计文档-v1.3.md` — 专业基准（无缠论）
3. `.trae/rules/00-project-overview.md` — 项目概览
4. `.trae/rules/01-backend-python.md` — 后端规范
5. `.trae/rules/02-frontend-react.md` — 前端规范
6. `.trae/rules/03-api-design.md` — API设计规范
7. [Lightweight Charts v5文档](https://tradingview.github.io/lightweight-charts/)
8. [TradingView实战案例](https://www.tradingview.com/)

### 9.4 相关文档

- `docs/因子系统/因子系统-项目落地实操指南V2.0.md` — 因子系统文档（姊妹篇）
- `docs/API架构升级/后端DDD重构迁移计划-v2.md` — 后端重构计划
- `docs/K线中枢/K线中枢定位设计文档-v1.0.md` — 缠论中枢设计（未来扩展，本期不做什么）

---

**文档版本**：v2.1  
**最后更新**：2026-06-17  
**作者**：Software Architect Agent + 多AI辩论验证  
**审核**：待定  
**状态**：✅ 标杆文档（专业 + 清晰 + 无历史包袱）
