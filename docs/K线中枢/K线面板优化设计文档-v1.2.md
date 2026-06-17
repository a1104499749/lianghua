# lianghua K 线面板优化设计文档

> **基于 Lightweight Charts v5 的"K 线中枢定位"专业化 K 线面板设计**
>
> - **版本**：v1.2
> - **日期**：2026-06-17
> - **范围**：前端 K 线面板重构 + 后端缠论中枢引擎（新建）+ Bug 关联性修复
> - **设计定位**：宏观架构设计 + Bug 修复与功能开发的关联性设计
> - **核心特色**：K 线中枢定位（缠论走势级别递归体系）+ 8 领域统一叠加
> - **依据文档**：
>   - `docs/API架构升级/后端DDD重构迁移计划-v2.md`
>   - `docs/API架构升级/前端DDD架构与各领域设计-v2.md`
>   - `docs/ui/10_渲染架构设计_SmartWorkspace_v3.md`
>   - `docs/ui/10_UI线框设计_SmartWorkspace_v3.md`
>   - `docs/K线中枢/K线面板优化设计文档-v1.0-Bug验证报告.md`

---

## 目录

- [0. 文档约定](#0-文档约定)
- [1. 文档修订说明](#1-文档修订说明)
- [2. 优化目标与范围](#2-优化目标与范围)
- [3. Bug 关联性修复设计](#3-bug-关联性修复设计)
- [4. 整体架构设计](#4-整体架构设计)
- [5. 后端设计：缠论中枢引擎](#5-后端设计缠论中枢引擎)
- [6. 前端设计：渲染架构](#6-前端设计渲染架构)
- [7. 前端设计：交互架构](#7-前端设计交互架构)
- [8. 8 领域集成方案](#8-8-领域集成方案)
- [9. 技术实现路径](#9-技术实现路径)
- [10. 兼容性考虑](#10-兼容性考虑)
- [11. 测试策略](#11-测试策略)
- [12. 上线计划](#12-上线计划)
- [13. 风险评估与应对措施](#13-风险评估与应对措施)

---

## 0. 文档约定

### 0.1 关键决策（已与用户确认）

| 编号 | 决策项 | 选择 | 说明 |
|---|---|---|---|
| Q1 | 中枢数据来源 | **后端新建缠论引擎** | 完整缠论递归 + 多级别支持 + SQLite 缓存 |
| Q2 | 中枢级别体系 | **走势级别（严格递归）** | 成交→笔→线段→走势→中枢 递归，完整实现 |
| Q3 | 中枢绘制方式 | **双层矩形** | (ZD,ZG) 实色 + (DD,GG) 半透明外框 |
| Q4 | 多级别显示策略 | **本级别 + 次级别嵌套** | 主层显示当前级别，次级别作为子中枢嵌套 |
| Q5 | 十字光标磁吸 | **默认 Magnet** | 吸附 K 线 OHLC，画线时可切 Normal |
| Q6 | OHLC 显示位置 | **固定栏 + 浮动 tooltip 双模式** | 固定栏为主，按住 Shift 显示浮动详情 |
| Q7 | 主题与涨跌色 | **暗色 + A 股红涨绿跌（可切换）** | 提供明/暗/中性三档 + 涨跌色切换 |
| Q8 | 新闻面板 | **K 线标记 + 点击弹出详情浮窗** | 本期不建独立新闻面板 |
| Q9 | 多股票叠加最大数 | **5 只** | 业界共识颜色区分上限 |
| Q10 | 多股票叠加模式 | **百分比归一化（默认）** | 基准日 = 可见范围第一根 K 线 |
| Q11 | 叠加股 chip 交互 | **点击切换为 主图** | 当前主图股自动加入叠加 |
| Q12 | 日 K → 分时跳转 | **双击 K 线 → 分时面板** | 分时数据未接入，**用 1 分钟数据填充分时面板** |
| Q13 | 多周期同列 | **本期不做，预留接口** | 架构层预留 MultiChartContainer 抽象 |
| Q14 | 文档范围 | **前端 + 后端中枢 API 设计 + Bug 修复** | 含缠论引擎接口 + Bug 关联性修复 |
| Q15 | 文档输出位置 | `docs\K线中枢` | |
| Q16 | WebSocket 增量更新 | **启用** | 实时 K 线推送时，只重算受影响的中枢 |
| Q17 | Bug 修复策略 | **关联性修复** | Bug 修复与功能开发联动，避免重复劳动 |

### 0.2 术语表

| 术语 | 说明 |
|---|---|
| **LWC** | Lightweight Charts（TradingView 开源图表库） |
| **Primitive** | LWC v5 的自定义图元插件接口（`ISeriesPrimitive`） |
| **Pane** | LWC v5 的图表面板（单 chart 多 pane 架构） |
| **笔（Bi）** | 缠论最小单位，由顶底分型连接形成 |
| **线段（Duan）** | 至少 3 笔组成 |
| **走势（ZouShi）** | 至少 2 个同级别中枢 |
| **中枢（Zhongshu）** | 至少 3 段次级别走势的价格重叠区域 |
| **走势级别** | 严格递归：1F → 5F → 30F → 日线 → 周线 → 月线 |
| **Marker** | LWC v5 的 K 线标记（箭头/圆点/方块），v5 用 `createSeriesMarkers` |
| **信息地雷** | 同花顺概念：K 线下方新闻/事件图标，悬停显示标题，点击展开 |
| **MarkerProvider** | 前端统一 markers 管理接口，每个领域实现一个 |

### 0.3 架构规范依据

本设计严格遵循以下规范文档：

| 规范文档 | 适用范围 | 关键约束 |
|---|---|---|
| `.trae/rules/00-project-overview.md` | 整体架构 | 5 条硬约束、DDD 分层、禁止事项 |
| `.trae/rules/01-backend-python.md` | 后端设计 | FastAPI Depends + Protocol、Pydantic v2、异步路由 |
| `.trae/rules/02-frontend-react.md` | 前端设计 | V3 SmartWorkspace、Container/Engine 分层、Tailwind token |
| `.trae/rules/03-api-design.md` | API 设计 | `/api/v1/` 前缀、统一响应格式、错误码同步 |

---

## 1. 文档修订说明

### 1.1 V1.2 与 V1.0/V1.1 的主要差异

| 维度 | V1.0 | V1.1 | **V1.2** |
|---|---|---|---|
| **架构合规性** | ❌ 引用 V1/V2 文件 | ✅ 修正为 V3 路径 | ✅ 基于 V3 实际代码验证 |
| **Bug 验证** | ❌ 基于 V1 代码假设 | ⚠️ 标注"待验证" | ✅ 完成验证，区分真实/不存在/部分存在 |
| **Bug 修复策略** | 列方案不实操 | 同 V1.0 | ✅ **关联性修复**：Bug 修复与功能开发联动 |
| **新增问题** | 无 | 无 | ✅ 补充 S1-S4 共 4 项 V3 引入的新 bug |
| **文档结构** | 12 章 | 12 章 | ✅ 13 章（新增兼容性/测试/上线/风险评估） |
| **缠论领域** | `backend/chanlun/` | `backend/domains/chanlun/` | ✅ 同 V1.1，补充 Protocol Repository |
| **WebSocket** | 简单 broadcast | 定义消息格式 | ✅ 补充 signal_alert/event_detected 通道接入 |
| **MarkerManager** | 类设计 | hook 设计 | ✅ MarkerProvider 接口 + 8 领域实现 |

### 1.2 V1.2 核心改进

1. **基于 Bug 验证报告**：所有 bug 条目均经过实际代码验证，区分"真实存在/已修复/部分存在"
2. **关联性修复设计**：将 Bug 修复与缠论中枢、8 领域叠加、WebSocket 增量等功能开发联动
3. **补充 V3 引入的新 bug**：S1（markers 转换错误）、S2（overlayLines 空数据）、S3（independentResults 未消费）、S4（MarkerRenderer 死代码）
4. **完善文档结构**：新增兼容性考虑、测试策略、上线计划、风险评估与应对措施

---

## 2. 优化目标与范围

### 2.1 优化目标

> **画面优美 · 可交互 · 灵活叠加 · 用户可回测 · 中枢定位**

| 目标 | 具体含义 | 验收标准 |
|---|---|---|
| **画面优美** | 专业终端级视觉，暗色主题 + 柔和涨跌色 + 智能避让的十字光标浮签 | 对标 TradingView Pro / 富途牛牛视觉水准 |
| **可交互** | 双击/右键/hover/键盘快捷键全覆盖，所有 marker 可点击下钻 | 交易/事件/笔记/新闻/中枢 5 类 marker 全部可点击 |
| **灵活叠加** | 8 大领域统一叠加层，可独立开关 | 叠加层互不干扰，单层刷新不影响其他 |
| **用户可回测** | 策略回测结果（信号 + 净值 + 持仓）可视化叠加，支持点击查看交易详情 | 回测净值独立 pane，不压缩价格可视范围 |
| **核心特色：K 线中枢定位** | 缠论走势级别递归中枢，双层矩形 + 本/次级别嵌套 + 实时增量更新 | 中枢可点击查看详情（级别/区间/段数/进出笔/子中枢） |
| **Bug 清零** | 修复所有真实存在的 P0/P1 bug + V3 引入的新 bug | Bug 验证报告中所有"真实存在"项清零 |

### 2.2 范围

**包含**：
- 前端 K 线面板重构（模块 A–E）
- 后端缠论中枢引擎新建（**完整缠论递归 + 多级别支持 + SQLite 缓存 + WebSocket 增量更新**）
- **Bug 关联性修复**（B5/B6/B9 + U1/U2/U4/U7/U9/U10/U12 + S1-S4）
- 8 领域统一叠加层（MarkerProvider 接口）

**排除**（本期不做，但预留接口）：
- 多周期同列（预留 MultiChartContainer 抽象）
- 独立新闻面板（用详情浮窗替代）
- 实盘交易下单（保持现有范围）
- 移动端适配（保持桌面优先）

---

## 3. Bug 关联性修复设计

> **核心原则**：Bug 修复不孤立进行，而是与功能开发联动，避免重复劳动。
> **依据**：`docs/K线中枢/K线面板优化设计文档-v1.0-Bug验证报告.md`

### 3.1 Bug 与功能开发的关联矩阵

| Bug ID | 严重性 | 关联功能模块 | 修复时机 | 修复方式 |
|---|---|---|---|---|
| **B6** | 🔴 严重 | MarkerManager（§6.3） | Phase 1 | 迁移到 `createSeriesMarkers`，由 MarkerManager 统一管理 |
| **B9/U7** | 🔴 严重 | CandlestickAdapter 改造（§6.2） | Phase 1 | `createSeries` 接收 market 参数，使用 `market.colors` |
| **U2** | 🔴 严重 | ClickManager（§7.2） | Phase 3 | 实现 `chart.subscribeClick` + hitTest |
| **U9** | 🔴 严重 | KLineChartEngine 改造（§6.2） | Phase 1 | 主 series 设置 `priceFormat: { precision: market.pricePrecision }` |
| **S1** | 🔴 严重 | MarkerProvider 接口（§8.1） | Phase 1 | 废弃 TradeMarker 转换，各领域直接提供 KLineMarker |
| **S2** | 🔴 严重 | 指标计算服务（§6.4） | Phase 2 | 接入后端指标计算 API，填充 overlayLines 数据 |
| **S3** | 🔴 严重 | IndicatorPaneManager（§6.4） | Phase 2 | Engine 消费 independentResults，渲染副图指标 |
| **B5** | 🔴 高 | useWsQuerySync 扩展（§8.3） | Phase 4 | 新增 signal_alert/event_detected 消息路由 |
| **B1** | 🟡 中 | useKLineMarkers 扩展（§8.1） | Phase 1 | BFF 请求增加 period 参数 |
| **B4** | 🟡 中 | StockOverlayManager（§6.5） | Phase 5 | 实现叠加股 + 归一化 |
| **B7** | 🟡 中 | MarkerManager 增量更新（§6.3） | Phase 1 | markers 变化走 diff 更新，不重建 series |
| **U1** | 🟡 中 | CrosshairManager（§7.1） | Phase 3 | crosshair.mode 改为 Magnet |
| **U4** | 🟡 中 | 周期导航（§7.3） | Phase 6 | 双击日 K 跳分时 |
| **U8** | 🟡 中 | TimeShareAdapter 改造（§6.2） | Phase 6 | 消费 tradingHours 过滤分时数据 |
| **U10** | 🟡 中 | LimitMoveHighlight Primitive（§6.6） | Phase 3 | createPriceLine 绘制涨停板 |
| **U12** | 🟡 中 | ChartTypeAdapter 扩展（§6.2） | Phase 1 | 调用 updateSeries 而非 createSeries |
| **S4** | 🟡 中 | MarkerRenderer 清理（§6.3） | Phase 1 | 删除死代码，统一走 MarkerManager |

### 3.2 关联性修复详细设计

#### 3.2.1 Phase 1：基础修复（与 MarkerManager + Adapter 改造联动）

**修复 B6 + S1 + S4 + B7**（MarkerManager 统一管理）：

```typescript
// domains/market-data/engine/MarkerManager.ts（新建）
import { createSeriesMarkers, type ISeriesMarkersApi } from 'lightweight-charts';

interface MarkerProvider {
  id: string;                    // 'trade' | 'event' | 'note' | 'news' | 'strategy' | 'risk' | 'chanlun'
  priority: number;              // 避让优先级
  getMarkers(): SeriesMarker[];  // 已转 LWC 格式
  onClick?(time: Time, data: unknown): void;
}

class MarkerManager {
  private providers = new Map<string, MarkerProvider>();
  private markersApi: ISeriesMarkersApi<Time> | null = null;

  attach(series: ISeriesApi<SeriesType>): void {
    // B6 修复：使用 createSeriesMarkers 替代 setMarkers
    this.markersApi = createSeriesMarkers(series, []);
  }

  registerProvider(provider: MarkerProvider): void {
    this.providers.set(provider.id, provider);
    this.refresh();  // B7 修复：增量更新，不重建 series
  }

  private refresh(): void {
    if (!this.markersApi) return;
    const all = Array.from(this.providers.values())
      .sort((a, b) => a.priority - b.priority)
      .flatMap(p => p.getMarkers());
    this.markersApi.setMarkers(all);  // ISeriesMarkersApi.setMarkers 是 v5 正式 API
  }
}
```

**S1 修复**：废弃 `KLineChartArea.tsx:48` 的 `KLineMarker → TradeMarker` 错误转换，各领域直接实现 `MarkerProvider`，提供 `SeriesMarker[]`。

**S4 修复**：删除 `MarkerRenderer.tsx`（死代码），统一走 `MarkerManager`。

---

**修复 B9/U7 + U9 + U12**（Adapter 接收 market 参数）：

```typescript
// ChartTypeAdapter.ts 接口扩展
export interface ChartTypeAdapter<T = unknown> {
  // U12 修复：新增 updateSeries，避免 series 重建
  createSeries(chart: IChartApi, data: T[], market: MarketConfig): ISeriesApi<SeriesType>;
  updateSeries?(series: ISeriesApi<SeriesType>, data: T[]): void;
}

// CandlestickAdapter.ts 改造
class CandlestickAdapterImpl implements ChartTypeAdapter<CandlestickData<Time>> {
  // B9 修复：接收 market 参数，使用 market.colors
  createSeries(chart: IChartApi, data: CandlestickData<Time>[], market: MarketConfig): ISeriesApi<'Candlestick'> {
    const series = chart.addSeries(CandlestickSeries, {
      upColor: market.colors.up,           // 替代硬编码 '#f85149'
      downColor: market.colors.down,       // 替代硬编码 '#3fb950'
      borderUpColor: market.colors.up,
      borderDownColor: market.colors.down,
      wickUpColor: market.colors.up,
      wickDownColor: market.colors.down,
      // U9 修复：传入 pricePrecision
      priceFormat: { type: 'price', precision: market.pricePrecision, minMove: 1 / Math.pow(10, market.pricePrecision) },
    });
    series.setData(data);
    return series;
  }
}
```

```typescript
// KLineChartEngine.tsx 改造
// U12 修复：chartType 变化时优先调用 updateSeries
useEffect(() => {
  const chart = chartRef.current;
  if (!chart) return;
  const adapter = ChartTypeRegistry.get(chartType);
  const market = MarketRegistry.getAll().find(m => m.id === marketId) ?? MarketRegistry.getDefault();

  if (seriesRef.current && adapter.updateSeries) {
    // 增量更新，不重建 series
    adapter.updateSeries(seriesRef.current, adapter.transform(data));
  } else {
    if (seriesRef.current) chart.removeSeries(seriesRef.current);
    seriesRef.current = adapter.createSeries(chart, adapter.transform(data), market);
  }
  // ...
}, [chartType, data, marketId]);
```

---

**修复 B1**（markers 绑定 period）：

```typescript
// useKLineMarkers.ts 扩展
export function useKLineMarkers(symbol: string, options: UseKLineMarkersOptions = {}): UseKLineMarkersResult {
  const { timeRange = '1Y', refetch = true, refetchInterval = 5000 } = options;
  const markerFilters = useKLineLayoutStore(s => s.markerFilters);
  // B1 修复：从 useKLineDataStore 获取 period
  const period = useKLineDataStore(s => s.currentPeriod);

  const sources = useMemo(() => {
    return (Object.keys(markerFilters) as MarkerSource[]).filter(source => markerFilters[source]);
  }, [markerFilters]);

  const query = useQuery({
    // B1 修复：queryKey 和 queryFn 都传入 period
    queryKey: queryKeys.kline.markers(symbol, sources, period),
    queryFn: () => KLineMarkersBFF.aggregate({ symbol, sources, timeRange, period }),
    // ...
  });
}
```

---

#### 3.2.2 Phase 2：指标功能修复（与 IndicatorPaneManager 联动）

**修复 S2 + S3**（指标数据接入 + 副图渲染）：

```typescript
// KLineChartEngine.tsx 扩展 props
export interface KLineChartEngineProps {
  data: KLineDataPoint[];
  chartType: ChartTypeVariant;
  marketId: 'ashare' | 'hkstock' | 'usstock';
  // S3 修复：新增 independentResults 消费
  independentResults?: IndependentResult[];
  markers?: TradeMarker[];
  overlayLines?: OverlayLine[];
  onCrosshairUpdate?: (u: CrosshairUpdate) => void;
}

// Engine 内部渲染副图
useEffect(() => {
  if (!independentResults || independentResults.length === 0) return;
  const chart = chartRef.current;
  if (!chart) return;

  // S3 修复：为每个 independent result 创建独立 pane
  independentResults.forEach((result, idx) => {
    const paneIndex = idx + 2;  // pane 0=主图, pane 1=成交量
    const lineSeries = chart.addSeries(LineSeries, {}, paneIndex);
    lineSeries.setData(result.data.map(p => ({ time: toLwcTime(p.time) as Time, value: p.value })));
  });
}, [independentResults]);
```

```typescript
// KLineChartArea.tsx 修复 S2（接入后端指标计算）
const { data: indicatorData } = useIndicatorQuery({
  code: effectiveSymbol,
  period,
  indicators: indicators.filter(i => i.enabled),
});

const overlayLines = useMemo(() => {
  // S2 修复：从后端返回数据填充，而非空数组
  return indicatorData?.overlayLines ?? [];
}, [indicatorData]);

const independentResults = useMemo(() => {
  return indicatorData?.independentResults ?? [];
}, [indicatorData]);
```

---

#### 3.2.3 Phase 3：交互修复（与 CrosshairManager + ClickManager 联动）

**修复 U1 + U2 + U10**：

```typescript
// CrosshairManager.ts（新建）
export class CrosshairManager {
  // U1 修复：Magnet 模式
  applyOptions(chart: IChartApi): void {
    chart.applyOptions({ crosshair: { mode: CrosshairMode.Magnet } });
  }
}

// ClickManager.ts（新建）
export class ClickManager {
  // U2 修复：subscribeClick + hitTest
  attach(chart: IChartApi, markerManager: MarkerManager, zhongshuPrimitive: ZhongshuPrimitive | null): void {
    chart.subscribeClick(param => {
      if (!param.point) return;
      // 1. 检查中枢点击
      if (zhongshuPrimitive?.hitTest(param.point.x, param.point.y)) {
        showZhongshuDetail(zhongshuPrimitive.getHitZhongshu());
        return;
      }
      // 2. 检查 marker 点击
      const hit = markerManager.hitTest(param.point.x, param.point.y);
      if (hit) {
        hit.provider.onClick(param.time, hit.data);
      }
    });
  }
}

// LimitMoveHighlight.ts（新建 Primitive）
// U10 修复：绘制涨停板线
export class LimitMoveHighlight implements ISeriesPrimitive {
  constructor(private series: ISeriesApi<'Candlestick'>, private limitPercent: number) {}

  attach(): void {
    // U10 修复：createPriceLine 绘制涨停/跌停线
    const data = this.series.data();
    if (data.length === 0) return;
    const lastClose = data[data.length - 1].close;
    const limitUp = lastClose * (1 + this.limitPercent / 100);
    const limitDown = lastClose * (1 - this.limitPercent / 100);
    this.series.createPriceLine({ price: limitUp, color: '#ef4444', lineStyle: 2, title: '涨停' });
    this.series.createPriceLine({ price: limitDown, color: '#22c55e', lineStyle: 2, title: '跌停' });
  }
}
```

---

#### 3.2.4 Phase 4：WebSocket 通道修复（与缠论增量更新联动）

**修复 B5**（signal_alert/event_detected 接入）：

```typescript
// wsService.ts 扩展 WsMessageType
export type WsMessageType =
  | 'price_update'
  | 'alert_triggered'
  | 'alert'
  | 'backtest_progress'
  | 'backtest_result'
  | 'anomaly_detected'
  | 'anomaly'
  | 'progress'
  | 'system'
  | 'pong'
  // B5 修复：新增 signal_alert / event_detected / chanlun_update
  | 'signal_alert'
  | 'event_detected'
  | 'chanlun_update';

// useWsQuerySync.ts 扩展路由
function routeWsMessageToQuery(msg: WsMessage): void {
  switch (msg.type) {
    // ... 现有 case ...

    // B5 修复：因子信号 → 刷新 K 线 markers（factor 来源）
    case 'signal_alert': {
      const code = (msg.data as { code?: string })?.code;
      if (code) {
        queryClient.invalidateQueries({ queryKey: ['kline', 'markers', code] });
      }
      break;
    }

    // B5 修复：事件检测 → 刷新 K 线 markers（factor 来源）
    case 'event_detected': {
      const code = (msg.data as { code?: string })?.code;
      if (code) {
        queryClient.invalidateQueries({ queryKey: ['kline', 'markers', code] });
      }
      break;
    }

    // 新增：缠论增量更新 → 刷新中枢数据
    case 'chanlun_update': {
      const code = (msg.data as { code?: string })?.code;
      if (code) {
        queryClient.invalidateQueries({ queryKey: ['chanlun', 'zhongshu', code] });
      }
      break;
    }
  }
}
```

---

#### 3.2.5 Phase 5：叠加股修复（与 StockOverlayManager 联动）

**修复 B4**（叠加股 + 归一化）：

```typescript
// StockOverlayManager.ts（新建）
export class StockOverlayManager {
  private overlaySeries = new Map<string, ISeriesApi<'Line'>>();
  private static readonly MAX_OVERLAYS = 5;  // Q9: 最多 5 只

  // B4 修复：实现百分比归一化
  addOverlay(chart: IChartApi, stock: OverlayStock, basePrice: number): void {
    if (this.overlaySeries.size >= MAX_OVERLAYS) {
      throw new Error('叠加股数量超过上限 5 只');
    }
    const series = chart.addSeries(LineSeries, { color: stock.color, lineWidth: 1 });
    // B4 修复：百分比归一化（基准日 = 可见范围第一根）
    const normalizedData = stock.data.map(d => ({
      time: toLwcTime(d.time) as Time,
      value: ((d.close - basePrice) / basePrice) * 100,
    }));
    series.setData(normalizedData);
    this.overlaySeries.set(stock.symbol, series);
  }

  removeOverlay(symbol: string): void {
    const series = this.overlaySeries.get(symbol);
    if (series) {
      this.overlaySeries.delete(symbol);
    }
  }
}
```

---

#### 3.2.6 Phase 6：周期导航修复（与 TimeShareAdapter 联动）

**修复 U4 + U8**：

```typescript
// KLineChartEngine.tsx 新增双击跳分时
// U4 修复：双击日 K → 切换到分时
chart.subscribeClick(param => {
  const now = Date.now();
  if (now - lastClickTime < 500 && param.time === lastClickTime_data) {
    // 双击检测
    onDoubleClickKLine?.(param.time);
  }
  lastClickTime = now;
  lastClickTime_data = param.time;
});

// TimeShareAdapter.ts 改造
// U8 修复：消费 tradingHours 过滤分时数据
class TimeShareAdapterImpl implements ChartTypeAdapter<AreaData<Time>> {
  transform(data: KLineDataPoint[], market?: MarketConfig): AreaData<Time>[] {
    let filtered = data;
    // U8 修复：按 tradingHours 过滤午休时段
    if (market?.tradingHours) {
      filtered = data.filter(d => {
        const time = new Date(d.time_key);
        const hhmm = `${String(time.getHours()).padStart(2, '0')}:${String(time.getMinutes()).padStart(2, '0')}`;
        const inMorning = hhmm >= market.tradingHours.morning.start && hhmm <= market.tradingHours.morning.end;
        const inAfternoon = hhmm >= market.tradingHours.afternoon.start && hhmm <= market.tradingHours.afternoon.end;
        return inMorning || inAfternoon;
      });
    }
    return filtered.map(d => ({ time: toLwcTime(d.time_key) as Time, value: d.close }));
  }
}
```

---

## 4. 整体架构设计

### 4.1 后端架构（v2 DDD）

```
backend/
├── domains/
│   ├── chanlun/              # 第 8 个领域（新建）
│   │   ├── entities.py        # Bi, Duan, Zhongshu, ZouShi（纯数据结构）
│   │   ├── services.py        # ZhongshuEngine, BiEngine（纯计算，无 I/O）
│   │   ├── repositories.py    # Protocol 定义（依赖反转）
│   │   └── models.py          # Pydantic v2（API 输入输出）
│   └── ... （现有 7 个领域）
│
├── applications/
│   └── chanlun/               # 应用服务（跨领域编排，如需）
│
├── infrastructure/
│   └── chanlun/
│       └── repositories.py    # SQLite 实现（缓存计算结果）
│
├── presentation/
│   └── api/v1/
│       └── chanlun.py         # FastAPI Router（第 8 个）
│
└── presentation/
    └── main.py                # 注册 chanlun_router
```

**关键设计决策**：
1. 缠论作为第 8 个领域，**不修改现有 7 个领域**
2. `domains/chanlun/services.py` 只做纯计算，通过 `repositories.py` 定义的 `Protocol` 获取 K 线数据
3. 依赖 `domains/market-data/`，但不直接 `import` 具体实现（依赖反转）
4. 使用 FastAPI `Depends` + `Protocol` 依赖注入（遵循 `01-backend-python.md`）
5. 使用 Pydantic v2 语法（`field_validator`、`model_dump`、`ConfigDict`）

### 4.2 前端架构（V3 SmartWorkspace）

```
frontend/src/domains/market-data/
├── components/
│   ├── KLineChartContainer.tsx    # 唯一 store bridge（V3 规范）
│   ├── KLineChartArea.tsx         # K 线图表区
│   ├── KLineToolbar.tsx           # 工具栏
│   ├── OHLCStatusBar.tsx          # 顶部固定栏（新）
│   ├── CrosshairTooltip.tsx       # 浮动 tooltip（新）
│   └── overlays/                  # 领域叠加层（新）
│       ├── TradeOverlay.tsx
│       ├── EventOverlay.tsx
│       ├── NewsOverlay.tsx
│       ├── NoteOverlay.tsx
│       ├── StrategyOverlay.tsx
│       ├── StockOverlay.tsx
│       └── ChanlunOverlay.tsx     # 中枢叠加（新）
│
├── engine/
│   ├── KLineChartEngine.tsx       # LWC v5 封装（改造）
│   ├── MarkerManager.ts           # 统一 markers 管理（新，修复 B6/S1/S4/B7）
│   ├── CrosshairManager.ts        # 十字光标管理（新，修复 U1）
│   ├── ClickManager.ts            # 点击管理（新，修复 U2）
│   ├── StockOverlayManager.ts     # 叠加股管理（新，修复 B4）
│   ├── IndicatorPaneManager.ts    # 副图指标管理（新，修复 S3）
│   └── types.ts
│
├── primitives/                    # LWC v5 Primitive 实现（新）
│   ├── ZhongshuPrimitive.ts       # 中枢矩形（核心）
│   ├── PositionBandPrimitive.ts   # 持仓色块
│   ├── NewsIconPrimitive.ts       # 新闻图标
│   ├── LimitMoveHighlight.ts      # 涨跌停线（修复 U10）
│   └── AnchoredTextPrimitive.ts   # 级别标签
│
├── adapters/                      # 改造（修复 B9/U7/U12）
│   ├── CandlestickAdapter.ts      # 接收 market 参数
│   ├── HeikinAshiAdapter.ts       # 接收 market 参数
│   └── ...
│
├── store/
│   ├── useKLineDataStore.ts       # 业务状态
│   └── useChanlunStore.ts         # 缠论状态（新）
│
└── types/
    ├── KLinePeriod.ts
    └── ChanlunTypes.ts            # 缠论类型定义（新）
```

### 4.3 前后端协作架构

```
┌─────────────────────────────────────────────────────────┐
│                    前端（React + LWC v5）                │
│                                                        │
│  KLineChartContainer                                   │
│    ↓ props                                             │
│  KLineChartEngine                                     │
│    ↓ attachPrimitive / MarkerManager                  │
│  ZhongshuPrimitive（渲染中枢）                          │
│    ↑                                                  │
│  useChanlunStore（状态管理）                           │
│    ↓ React Query                                      │
│  Orval 生成的 hooks（API 调用）                       │
└───────────────────────┬─────────────────────────────────┘
                        │ HTTP / WebSocket
                        ↓
┌───────────────────────┴─────────────────────────────────┐
│                    后端（FastAPI + SQLite）                │
│                                                        │
│  presentation/api/v1/chanlun.py（FastAPI Router）      │
│    ↓ Depends                                          │
│  applications/chanlun/services.py（应用服务）            │
│    ↓ call                                             │
│  domains/chanlun/services.py（领域服务：纯计算）        │
│    ↓ Protocol                                         │
│  infrastructure/chanlun/repositories.py（SQLite 缓存）  │
│                                                        │
│  WebSocket: chanlun_update（增量更新推送）              │
│  WebSocket: signal_alert / event_detected（B5 修复）   │
└─────────────────────────────────────────────────────────┘
```

---

## 5. 后端设计：缠论中枢引擎

### 5.1 核心功能

后端缠论引擎提供以下核心功能：

1. **完整缠论递归计算**：从 1F 到月线，完整递归计算笔/线段/走势/中枢
2. **多级别支持**：支持 1F/5F/30F/日线/周线/月线 6 个级别
3. **SQLite 缓存**：计算结果持久化，避免重复计算
4. **WebSocket 增量更新**：实时 K 线推送时，只重算受影响的中枢
5. **异步任务**：缠论计算耗时，支持异步触发 + 进度轮询

### 5.2 API 设计（8 个端点）

| API | 方法 | 路径 | 用途 | 响应大小 |
|---|---|---|---|---|
| 触发分析 | `POST` | `/api/v1/chanlun/analyze` | 异步触发缠论计算 | 小（task_id） |
| 获取完整结果 | `GET` | `/api/v1/chanlun/result/{code}` | 前端全量加载 | 大（含 bi/duan/zs） |
| **仅获取中枢** | `GET` | `/api/v1/chanlun/zhongshu/{code}` | **首屏轻量加载** | **小（仅 zs_list）** |
| 仅获取笔 | `GET` | `/api/v1/chanlun/bi/{code}` | 可选叠加笔 | 中 |
| 仅获取线段 | `GET` | `/api/v1/chanlun/duan/{code}` | 可选叠加线段 | 中 |
| 分析状态 | `GET` | `/api/v1/chanlun/status/{code}` | 轮询任务进度 | 小 |
| 清除缓存 | `DELETE` | `/api/v1/chanlun/cache/{code}` | 强制重算 | 小 |
| 支持级别列表 | `GET` | `/api/v1/chanlun/levels` | UI 级别选择器 | 小 |

**设计理由**：
- 首屏只显示中枢，不需要笔和线段 → `/zhongshu/{code}` 轻量
- 用户开启"显示笔"时，再调用 `/bi/{code}` → 按需加载
- 完整结果用于初始化 → `/result/{code}` 全量

### 5.3 缠论递归算法

#### 5.3.1 递归链

```
成交（Tick）
   ↓ 顶底分型识别
笔（Bi）—— 由相邻顶底分型连接，至少 5 根 K 线
   ↓ 至少 3 笔组成
线段（Duan）—— 至少 3 笔，方向一致
   ↓ 至少 3 段组成
走势（ZouShi）—— 含至少 2 个同级别中枢
   ↓ 3 段次级别走势重叠
中枢（Zhongshu / ZS）—— 价格重叠区域
```

**走势级别递归**：
```
1F 走势（含 1F 中枢）
   ↓ 3 段 1F 走势重叠
5F 中枢 → 5F 走势
   ↓ 3 段 5F 走势重叠
30F 中枢 → 30F 走势
   ↓ 3 段 30F 走势重叠
日线中枢 → 日线走势
   ↓ 3 段日线走势重叠
周线中枢 → 周线走势
   ↓ ...
月线中枢 → 月线走势
```

#### 5.3.2 中枢定义

中枢 = 至少 3 段次级别走势的价格重叠区域。

- **中枢区间 (ZD, ZG)** = 3 段重叠区上下沿
- **波动区间 (DD, GG)** = 3 段走势的全部价格范围

#### 5.3.3 中枢生命周期

| 状态 | 说明 |
|---|---|
| **normal（形成）** | 3 段重叠形成 |
| **extended（延伸）** | 3 段后继续有段进入未突破 ZG/ZD |
| **expanded（扩展）** | 中枢级别升高，新中枢包含旧中枢 |
| **upgraded（升级）** | 9 段延伸即升级 |

### 5.4 SQLite 缓存设计

#### 5.4.1 数据库表

```sql
-- 缠论分析结果缓存
CREATE TABLE IF NOT EXISTS chanlun_result (
    code TEXT NOT NULL,
    level TEXT NOT NULL,           -- 1F/5F/30F/DAY/WEEK/MONTH
    kline_type TEXT NOT NULL,      -- K_DAY/K_WEEK/...
    result_json TEXT NOT NULL,     -- 完整 ChanlunResult JSON
    computed_at TIMESTAMP NOT NULL,
    version TEXT NOT NULL,         -- 引擎版本
    kline_count INTEGER,
    PRIMARY KEY (code, level, kline_type)
);

-- 分析任务状态
CREATE TABLE IF NOT EXISTS chanlun_task (
    task_id TEXT PRIMARY KEY,
    code TEXT NOT NULL,
    level TEXT NOT NULL,
    kline_type TEXT NOT NULL,
    status TEXT NOT