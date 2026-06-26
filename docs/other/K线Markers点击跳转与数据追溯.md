# K线 Markers 点击跳转与数据追溯设计文档

> 状态：设计草案 v1
> 日期：2026-06-23
> 适用项目：lianghua（V3 SmartWorkspace）
> 依赖：MarkerManager Provider 架构 + react-router v6 + 8 领域注册表

---

## 一、背景与目标

### 1.1 现状

K线图上已有 6 类 markers 渲染：

| 来源 | 标签 | 颜色 | 形状 | 点击跳转目标 |
|------|------|------|------|-------------|
| `factor` | 因子信号 | 绿 | arrowUp/arrowDown | 因子研究 → 对应因子详情 |
| `strategy` | 策略信号 | 绿 | arrowUp/arrowDown | 策略研究 → 对应策略详情 |
| `portfolio` | 持仓买卖 | 蓝 | arrowUp/arrowDown | 持仓组合 → 对应订单/交易 |
| `risk` | 风险事件 | 红 | circle | 风险面板 → 对应风险事件 |
| `backtest` | 回测交易 | 黄 | circle | 回测 → 对应回测交易详情 |
| `monitor` | 预警事件 | 橙 | square | 监控预警 → 对应预警规则 |

**问题**：
- `MarkerProvider` 接口已预留 `onClick?()` 方法，但未实现
- 计划中的 `ClickManager` 不存在
- 点击 marker 无任何反应，用户无法从 K线图直接跳转到对应功能页面
- 无法追溯 marker 对应的原始数据

### 1.2 目标

1. **点击跳转**：点击 K线图上的 marker，跳转到对应领域页面并定位到具体数据
2. **数据追溯**：点击时携带足够的上下文信息（时间、ID、参数等），目标页面可直接展示对应数据
3. **统一框架**：一套点击事件机制 + 跳转规则，6 类 marker 共用
4. **渐进式实现**：先实现点击检测 + 基础跳转，再逐步完善各领域的深度追溯

---

## 二、核心架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        LWC Chart Canvas                         │
│  ┌───┐   ┌───┐   ┌───┐   ┌───┐   ┌───┐   ┌───┐                │
│  │因子│   │策略│   │持仓│   │风险│   │回测│   │预警│  ← markers │
│  └───┘   └───┘   └───┘   └───┘   └───┘   └───┘                │
└──────────────────────────┬──────────────────────────────────────┘
                           │ 点击事件
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                    ClickManager（新增）                          │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │ 1. 监听 chart click 事件                                │    │
│  │ 2. 根据点击位置 + marker 数据，判断点击了哪个 marker      │    │
│  │ 3. 读取 marker 的 _providerId + raw 数据                │    │
│  │ 4. 查找对应 Provider 的 onClick 回调                    │    │
│  │ 5. 执行回调 → 触发跳转 + 数据定位                        │    │
│  └─────────────────────────────────────────────────────────┘    │
└──────────────────────────┬──────────────────────────────────────┘
                           │ 跳转
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                    路由 + 领域注册表                              │
│  /factor   /strategy   /portfolio   /risk   /backtest   /monitor│
│      │          │           │         │        │          │     │
│      ▼          ▼           ▼         ▼        ▼          ▼     │
│  FeatureContent（各领域 FeatureContent 组件，lazy 加载）         │
│  + 接收 URL query 参数（time, id, highlight 等）                 │
│  + 自动定位/高亮对应数据                                         │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 设计原则

| 原则 | 说明 |
|------|------|
| **Provider 自治** | 每个 MarkerProvider 自己决定点击后做什么，MarkerManager 不硬编码跳转逻辑 |
| **URL 驱动** | 跳转通过 URL query 参数传递上下文，目标页面从 URL 读取，不依赖全局状态 |
| **渐进式追溯** | 第一版只跳转到领域页面，后续逐步增加具体数据定位和高亮 |
| **向后兼容** | 不点击 marker 时，现有行为完全不变 |
| **可扩展** | 新增 marker 类型只需实现 Provider 的 onClick，无需修改核心框架 |

---

## 三、点击事件检测机制

### 3.1 为什么需要 ClickManager

**LWC v5 的限制**：
- `createSeriesMarkers` 插件只负责渲染，不提供 marker 点击事件
- chart 的 `subscribeClick` 只返回点击的坐标和时间，不返回点击了哪个 marker
- 需要自己实现"点击坐标 → marker 命中检测"逻辑

**ClickManager 的职责**：
1. 监听 chart 点击事件
2. 根据点击位置，在所有 markers 中查找命中的 marker
3. 调用对应 Provider 的 `onClick` 回调

### 3.2 命中检测算法

```
点击坐标 (x, y)
    ↓
获取点击时间（LWC 自动换算：x → time）
    ↓
查找该时间点的所有 markers（同时间可能有多个）
    ↓
对每个 marker，计算其在 Y 轴上的位置
（根据 position: aboveBar / belowBar / inBar 计算 Y 坐标）
    ↓
判断点击 Y 是否在 marker 图标范围内
（marker 图标大小约 8-12px，设置 4px 容差）
    ↓
返回所有命中的 markers（按优先级排序，取第一个）
```

### 3.3 ClickManager 实现

**文件位置**：`frontend/src/domains/market-data/engine/core/ClickManager.ts`

```typescript
import type { IChartApi, ISeriesApi, Time } from 'lightweight-charts';

export interface MarkerClickEvent {
  time: Time;
  providerId: string;
  marker: SeriesMarker<Time> & { _providerId?: string; raw?: unknown };
  /** 点击在 chart 容器内的像素坐标 */
  point: { x: number; y: number };
}

export type MarkerClickHandler = (event: MarkerClickEvent) => void;

const MARKER_HIT_TOLERANCE = 6;  // 点击容差（像素）

export class ClickManager {
  private _chart: IChartApi;
  private _series: ISeriesApi<SeriesType, Time>;
  private _handlers: Set<MarkerClickHandler> = new Set();
  private _markerProvider: () => (SeriesMarker<Time> & { _providerId?: string })[];

  constructor(
    chart: IChartApi,
    series: ISeriesApi<SeriesType, Time>,
    /** 获取当前所有 markers 的函数（由 MarkerManager 提供） */
    markerProvider: () => (SeriesMarker<Time> & { _providerId?: string })[],
  ) {
    this._chart = chart;
    this._series = series;
    this._markerProvider = markerProvider;

    // 订阅 chart 点击事件
    this._chart.subscribeClick(this._handleClick.bind(this));
  }

  /** 订阅 marker 点击 */
  subscribe(handler: MarkerClickHandler): () => void {
    this._handlers.add(handler);
    return () => this._handlers.delete(handler);
  }

  /** 销毁 */
  destroy(): void {
    this._chart.unsubscribeClick(this._handleClick.bind(this));
    this._handlers.clear();
  }

  // ── 内部方法 ──

  private _handleClick(param: MouseEventParams<Time>): void {
    if (!param.time || !param.point) return;

    const allMarkers = this._markerProvider();
    const hitMarkers = this._findHitMarkers(param.time, param.point.y, allMarkers);

    if (hitMarkers.length === 0) return;

    // 取第一个命中的（优先级最高的）
    const hit = hitMarkers[0];
    const event: MarkerClickEvent = {
      time: param.time,
      providerId: hit._providerId ?? 'unknown',
      marker: hit,
      point: param.point,
    };

    this._handlers.forEach(handler => handler(event));
  }

  /**
   * 查找命中的 markers
   * 算法：
   * 1. 找到点击时间点附近的 markers
   * 2. 计算每个 marker 的 Y 坐标
   * 3. 判断点击 Y 是否在 marker 范围内
   */
  private _findHitMarkers(
    time: Time,
    clickY: number,
    markers: (SeriesMarker<Time> & { _providerId?: string })[],
  ): (SeriesMarker<Time> & { _providerId?: string })[] {
    // 筛选同时间的 markers
    const sameTimeMarkers = markers.filter(m => m.time === time);
    if (sameTimeMarkers.length === 0) return [];

    const hits: (SeriesMarker<Time> & { _providerId?: string })[] = [];

    for (const marker of sameTimeMarkers) {
      const markerY = this._calculateMarkerY(marker, clickY);
      if (Math.abs(clickY - markerY) <= MARKER_HIT_TOLERANCE) {
        hits.push(marker);
      }
    }

    return hits;
  }

  /**
   * 估算 marker 的 Y 坐标
   * 注意：精确计算需要知道 K 线的高低价位置，这里用近似算法
   * - aboveBar: 在 K 线上方一定距离
   * - belowBar: 在 K 线下方一定距离
   * - inBar: 在 K 线内部（用收盘价近似）
   */
  private _calculateMarkerY(marker: SeriesMarker<Time>, referenceY: number): number {
    // 简化版：根据 position 做偏移估算
    // 更精确的实现需要获取该 K 线的 OHLC 数据来计算
    switch (marker.position) {
      case 'aboveBar':
        return referenceY - 15;  // 估算 K 线上方 15px
      case 'belowBar':
        return referenceY + 15;  // 估算 K 线下方 15px
      case 'inBar':
      default:
        return referenceY;  // K 线内部
    }
  }
}
```

> **注**：上述 Y 坐标计算是简化版。精确实现需要：
> 1. 从主 series 获取该时间点的 OHLC 数据
> 2. 通过 `series.priceToCoordinate()` 计算 high/low/close 的 Y 坐标
> 3. 根据 marker 的 position 精确计算图标位置

### 3.4 与 MarkerManager 集成

在 `MarkerManager` 中集成 ClickManager：

```typescript
// MarkerManager.ts 新增
export class MarkerManager {
  private _clickManager: ClickManager | null = null;
  private _providerClickHandlers: Map<string, (event: MarkerClickEvent) => void> = new Map();

  /** 挂载到 series（同时初始化 ClickManager） */
  attach(series: ISeriesApi<SeriesType, Time>): void {
    // ... 现有 attach 逻辑 ...

    // 初始化 ClickManager
    this._clickManager = new ClickManager(
      this._chart,
      series,
      () => this._getAllMarkers(),  // 提供当前所有 markers
    );

    // 订阅点击事件 → 分发给对应 Provider
    this._clickManager.subscribe((event) => {
      const provider = this._providers.get(event.providerId);
      if (provider?.onClick) {
        provider.onClick(event.time, event.providerId, event.marker.raw);
      }
      // 同时触发全局点击回调（用于外部扩展）
      this._clickHandlers.forEach(h => h(event));
    });
  }

  /** 注册 Provider 的点击处理（内部调用） */
  private _setupProviderClick(providerId: string): void {
    const provider = this._providers.get(providerId);
    if (!provider?.onClick) return;

    // Provider 的 onClick 由 ClickManager 通过 providerId 路由
    // 不需要额外注册，ClickManager.subscribe 里已处理
  }

  /** 外部订阅 marker 点击（可选，用于全局统计/埋点等） */
  subscribeClick(handler: MarkerClickHandler): () => void {
    this._clickHandlers.add(handler);
    return () => this._clickHandlers.delete(handler);
  }
}
```

---

## 四、跳转规则与数据追溯

### 4.1 跳转方式

**使用 `react-router-dom v6` 的 `useNavigate` + URL query 参数**

```typescript
// 跳转示例
navigate({
  pathname: `/factor`,
  search: `?highlight=${factorName}&time=${timeKey}&from=kline`,
});
```

**为什么用 URL query 而不是全局状态？**
1. 可分享：URL 可以直接复制分享给别人，打开就是同样的状态
2. 可回退：浏览器后退按钮可以回到之前的状态
3. 解耦：目标页面不需要知道 marker 的存在，只需要读 URL 参数
4. 刷新不丢：刷新页面后高亮状态仍然保留

### 4.2 各 Marker 类型的跳转规则

#### 4.2.1 因子信号 (factor)

**跳转目标**：`/factor`（因子研究页面）

**URL 参数**：
```
/factor?highlight=momentum_10&time=2024-10-25&from=kline&symbol=SH.600000
```

| 参数 | 说明 | 类型 |
|------|------|------|
| `highlight` | 高亮的因子名称 | string |
| `time` | 信号时间 | string (ISO date) |
| `from` | 来源（用于埋点/统计） | string |
| `symbol` | 股票代码 | string |

**目标页面行为**：
1. 自动切换到对应因子的详情
2. 在因子时序图上高亮对应时间点
3. 显示该因子在该时间点的数值和排名

**Provider 实现**：
```typescript
// FactorMarkerProvider.ts
export class FactorMarkerProvider implements MarkerProvider {
  id = 'factor';
  priority = 10;

  constructor(
    private _navigate: NavigateFunction,
    private _symbol: string,
  ) {}

  onClick(time: Time, _providerId: string, rawData: unknown): void {
    const factorData = rawData as { factorName: string; score: number };
    this._navigate({
      pathname: '/factor',
      search: new URLSearchParams({
        highlight: factorData.factorName,
        time: String(time),
        from: 'kline',
        symbol: this._symbol,
      }).toString(),
    });
  }
}
```

#### 4.2.2 策略信号 (strategy)

**跳转目标**：`/strategy`（策略研究页面）

**URL 参数**：
```
/strategy?highlight=strategy_name&time=2024-10-25&signal=1&from=kline
```

| 参数 | 说明 |
|------|------|
| `highlight` | 策略名称/ID |
| `time` | 信号时间 |
| `signal` | 信号方向 (1=买入, -1=卖出) |
| `from` | 来源 |

**目标页面行为**：
1. 定位到对应策略
2. 显示该信号的详细信息（触发条件、当时的指标值等）
3. 在策略回测曲线上高亮该时间点

#### 4.2.3 持仓买卖 (portfolio)

**跳转目标**：`/portfolio`（持仓组合页面）

**URL 参数**：
```
/portfolio?highlight=order_12345&time=2024-10-25&tab=orders&from=kline
```

| 参数 | 说明 |
|------|------|
| `highlight` | 订单/交易 ID |
| `time` | 成交时间 |
| `tab` | 激活哪个 tab（orders/positions/trades） |
| `from` | 来源 |

**目标页面行为**：
1. 切换到对应 tab（订单/持仓/交易记录）
2. 高亮对应订单/交易记录
3. 显示该笔交易的详细信息

#### 4.2.4 风险事件 (risk)

**跳转目标**：`/risk`（风险面板）

**URL 参数**：
```
/risk?highlight=stop_loss_001&time=2024-10-25&type=stop_loss&from=kline
```

| 参数 | 说明 |
|------|------|
| `highlight` | 风险事件 ID |
| `time` | 事件触发时间 |
| `type` | 风险类型（stop_loss/take_profit/drawdown等） |
| `from` | 来源 |

**目标页面行为**：
1. 定位到对应风险事件
2. 显示事件详情（触发原因、当时的持仓、风险指标等）

#### 4.2.5 回测交易 (backtest)

**跳转目标**：`/backtest`（回测页面）

**URL 参数**：
```
/backtest?highlight=backtest_001&time=2024-10-25&trade_id=trade_123&from=kline
```

| 参数 | 说明 |
|------|------|
| `highlight` | 回测 ID |
| `time` | 交易时间 |
| `trade_id` | 具体交易 ID |
| `from` | 来源 |

**目标页面行为**：
1. 定位到对应回测
2. 高亮该笔交易
3. 显示交易详情（入场/出场、盈亏、原因等）

#### 4.2.6 预警事件 (monitor)

**跳转目标**：`/monitor`（监控预警页面）

**URL 参数**：
```
/monitor?highlight=alert_001&time=2024-10-25&rule=price_breakout&from=kline
```

| 参数 | 说明 |
|------|------|
| `highlight` | 预警事件 ID |
| `time` | 预警触发时间 |
| `rule` | 预警规则名称/ID |
| `from` | 来源 |

**目标页面行为**：
1. 定位到对应预警规则/事件
2. 显示预警详情（触发条件、当时的数据、处理状态等）

### 4.3 跳转参数汇总表

| Marker 类型 | 目标路径 | highlight | time | 特有参数 |
|------------|---------|-----------|------|---------|
| factor | `/factor` | factorName | ✅ | symbol |
| strategy | `/strategy` | strategyName | ✅ | signal |
| portfolio | `/portfolio` | orderId | ✅ | tab |
| risk | `/risk` | eventId | ✅ | type |
| backtest | `/backtest` | backtestId | ✅ | trade_id |
| monitor | `/monitor` | alertId | ✅ | rule |

---

## 五、目标页面数据追溯实现

### 5.1 通用模式：URL Query → 状态 → 高亮

每个领域的 FeatureContent 组件都遵循相同的模式：

```tsx
// 通用模式
export function FeatureContent({ domain, symbol }: FeatureContentProps) {
  const location = useLocation();
  const params = new URLSearchParams(location.search);

  // 从 URL 读取追溯参数
  const highlight = params.get('highlight');
  const highlightTime = params.get('time');
  const from = params.get('from');  // 来源标记，可选

  // 组件内部状态
  const [highlightedItem, setHighlightedItem] = useState<string | null>(null);
  const [highlightedTime, setHighlightedTime] = useState<string | null>(null);

  // URL 变化 → 同步状态
  useEffect(() => {
    setHighlightedItem(highlight);
    setHighlightedTime(highlightTime);
  }, [highlight, highlightTime]);

  // 渲染时高亮对应项
  return (
    <div className="feature-content">
      {/* 列表/表格中高亮 */}
      <ItemList
        items={items}
        highlightedId={highlightedItem}
        highlightedTime={highlightedTime}
      />
      {/* 详情面板自动展开 */}
      {highlightedItem && (
        <DetailPanel itemId={highlightedItem} autoExpand />
      )}
    </div>
  );
}
```

### 5.2 高亮视觉效果

**列表项高亮**：
- 背景色：`bg-quantum-blue/10`
- 左边框：`border-l-2 border-quantum-blue`
- 轻微放大/阴影动画

**时间点高亮**：
- 图表上对应时间点显示标记
- 表格中对应行闪烁一下（吸引注意）

**清除高亮**：
- 用户点击其他地方时清除
- 或者 URL 中没有 highlight 参数时不高亮

### 5.3 第一版 vs 后续版本

| 版本 | 能力 | 说明 |
|------|------|------|
| **v1（第一版）** | 跳转到对应领域页面 | 只切换路由，目标页面不做特殊处理 |
| **v2** | 跳转到 + 列表高亮 | 目标页面高亮对应条目 |
| **v3** | 跳转到 + 详情展开 | 自动展开对应数据的详情面板 |
| **v4** | 跳转到 + 时间定位 | 图表/表格自动滚动到对应时间点 |
| **v5** | 完整追溯链路 | 从 marker → 原始数据 → 计算过程 全链路追溯 |

---

## 六、集成到现有架构

### 6.1 MarkerProvider 接口更新

现有 `MarkerProvider` 接口已有 `onClick` 可选方法，无需修改接口，只需实现。

### 6.2 Provider 注入 navigate

**问题**：Provider 是纯类，不在 React 组件树中，无法直接使用 `useNavigate`。

**解决方案**：通过构造函数传入 navigate 函数。

```typescript
// KLineChartContainer.tsx 或 KLineChartArea.tsx
function KLineChartContainer() {
  const navigate = useNavigate();
  const symbol = useParams().code ?? '';

  // 创建 Provider 时注入 navigate
  const factorProvider = useMemo(
    () => new FactorMarkerProvider(navigate, symbol),
    [navigate, symbol],
  );

  // ... 其他 Provider

  return (
    <KLineChartEngine
      markerProviders={[factorProvider, strategyProvider, ...]}
      ...
    />
  );
}
```

### 6.3 集成到 KLineChartEngine

```typescript
// KLineChartEngine.tsx
interface KLineChartEngineProps {
  // ... 现有 props ...
  markerProviders?: MarkerProvider[];  // 新增：外部 Provider 列表
  onMarkerClick?: (event: MarkerClickEvent) => void;  // 新增：全局点击回调
}

export function KLineChartEngine({ ..., markerProviders = [], onMarkerClick }: Props) {
  // ...

  useEffect(() => {
    if (!markerManagerRef.current) return;

    // 注册外部 Providers
    markerProviders.forEach(p => {
      markerManagerRef.current!.registerProvider(p);
    });

    // 订阅全局点击回调
    if (onMarkerClick) {
      const unsub = markerManagerRef.current!.subscribeClick(onMarkerClick);
      return () => unsub();
    }
  }, [markerProviders, onMarkerClick]);

  // ...
}
```

---

## 七、实施路线图

### Phase 1：点击检测基础框架

| 任务 | 说明 | 预计工作量 |
|------|------|-----------|
| ClickManager | 实现点击事件监听 + marker 命中检测 | 中 |
| MarkerManager 集成 | 在 MarkerManager 中集成 ClickManager | 小 |
| Provider onClick 路由 | 点击事件分发到对应 Provider | 小 |

**交付物**：点击 marker 能在 console 打印出点击了哪个 provider 的哪个 marker

### Phase 2：基础跳转

| 任务 | 说明 | 预计工作量 |
|------|------|-----------|
| FactorMarkerProvider.onClick | 因子信号跳转到 /factor | 小 |
| StrategyMarkerProvider.onClick | 策略信号跳转到 /strategy | 小 |
| TradeMarkerProvider.onClick | 持仓买卖跳转到 /portfolio | 小 |
| risk/backtest/monitor 跳转 | 剩余 3 类 marker 的跳转 | 小 |

**交付物**：6 类 marker 点击都能跳转到对应领域页面

### Phase 3：目标页面高亮

| 任务 | 说明 | 预计工作量 |
|------|------|-----------|
| 通用 highlight hook | 封装 useHighlightFromUrl hook | 小 |
| factor 页面高亮 | 因子页面支持 highlight 参数 | 中 |
| strategy 页面高亮 | 策略页面支持 highlight 参数 | 中 |
| portfolio 页面高亮 | 持仓页面支持 highlight 参数 | 中 |
| risk/backtest/monitor 高亮 | 剩余 3 个领域的高亮 | 中 |

**交付物**：点击 marker 跳转到目标页面并高亮对应条目

### Phase 4：深度追溯

| 任务 | 说明 |
|------|------|
| 时间点定位 | 目标页面图表/表格自动滚动到对应时间 |
| 详情自动展开 | 自动展开对应数据的详情面板 |
| 追溯链路可视化 | 从 marker 到原始数据的全链路追溯 |
| 埋点统计 | 统计 marker 点击率、跳转转化率等 |

---

## 八、风险与注意事项

| 风险 | 影响 | 应对策略 |
|------|------|---------|
| **点击命中检测不准确** | 用户点击了但没反应，体验差 | 增加容差范围（6px），优化 Y 坐标计算算法，加视觉反馈 |
| **同一时间多个 marker 重叠** | 不知道点击了哪个 | 按 priority 排序取第一个，或者显示一个选择器 |
| **LWC v5 API 变更** | 版本升级后点击事件失效 | 封装 ClickManager 隔离外部依赖，升级时只改这一层 |
| **目标页面参数不统一** | 各领域 highlight 参数名不一致 | 制定统一规范，写在文档里，code review 检查 |
| **URL 参数污染** | 用户跳转后 URL 里一直带 highlight 参数 | 提供"清除高亮"按钮，或离开页面时自动清除 |
| **性能影响** | 每次点击都要遍历所有 markers | 同时间 markers 数量少（一般 < 5 个），性能可忽略 |

---

## 九、总结

### 核心设计思想

> **Provider 自治，ClickManager 居中调度** — 每个 Provider 自己决定点击后做什么，
> **URL 驱动，渐进式追溯** — 跳转通过 URL 参数传递上下文，目标页面逐步增强追溯能力。

### 一句话概括

> 点击检测靠 ClickManager，
> 跳转规则各 Provider 自己管；
> URL 参数传上下文，
> 目标页面读 URL 做高亮；
> 六个领域一套框架，
> 五阶段实施逐步强。
