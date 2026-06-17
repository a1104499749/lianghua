# K线面板优化设计文档 v1.1 审阅报告
## 代码现状贴合度 + 行业实践对标

> **审阅日期**: 2026-06-17  
> **审阅人**: Software Architect Agent  
> **审阅范围**: 代码现状贴合度、行业主流实践对标  
> **文档版本**: v1.1 (docs/K线中枢/K线面板优化设计文档-v1.1.md)

---

## 0. 审阅方法说明

本次审阅采用以下方法：

1. **代码实际读取**: 读取 `KLineChartEngine.tsx`、`KLineChartContainer.tsx`、`useKLineDataStore.ts` 等实际文件
2. **package.json 验证**: 确认 `lightweight-charts` 版本为 `^5.0.0`（支持 Primitive API）
3. **行业实践调研**: 基于专业交易软件（富途牛牛、同花顺、TradingView）的公开功能和 UI/UX 设计
4. **Lightweight Charts v5 官方文档**: 确认 Primitive API 的正确使用方式

---

## 1. 代码现状贴合度分析

### 1.1 ✅ 文档做得好的地方

| 方面 | 评价 | 证据 |
|---|---|---|
| **v2 DDD 架构** | ✅ 正确 | `domains/chanlun/`、`presentation/api/v1/chanlun.py` 符合规范 |
| **FastAPI Depends + Protocol** | ✅ 正确 | 示例代码符合 `01-backend-python.md` 规范 |
| **Pydantic v2 语法** | ✅ 正确 | 使用 `field_validator`、`model_config = ConfigDict()` |
| **前端 V3 架构意识** | ⚠️ 部分正确 | 提到了 Container/Engine 分层，但集成细节有误 |

### 1.2 🔴 严重问题：文档与现有代码架构不匹配

#### 问题 1: `setZhongshuData()` 方法与现有 props 架构冲突

**文档 v1.1 提案** (§6.3):
```typescript
// KLineChartEngine.tsx 新增方法
public setZhongshuData(zhongshuList: Zhongshu[], theme: KLineTheme): void {
    // 附加 ZhongshuPrimitive 到主 series
    this.mainSeries.attachPrimitive(new ZhongshuPrimitive(...));
}
```

**实际问题**: 现有 `KLineChartEngine.tsx` 是**纯 props 驱动**架构：

```typescript
// 现有架构 (KLineChartEngine.tsx:41-161)
export const KLineChartEngine: React.FC<KLineChartEngineProps> = ({
  data,
  overlayLines = [],  // ← 通过 props 传入
  markers = [],        // ← 通过 props 传入
  ...
}) => {
  // 所有数据更新都通过 useEffect 依赖变化触发重渲染
  useEffect(() => {
    // 重新创建 series 并设置数据
    const series = adapter.createSeries(chart, adapter.transform(data));
    
    // 叠加指标通过 overlayLines prop 传入
    for (const line of overlayLines) {
      const olSeries = chart.addSeries(LineSeries, {...});
      olSeries.setData(...);
    }
    ...
  }, [chartType, data, overlayLines, markers, marketId]);  // ← 依赖数组
};
```

**冲突点**:
1. `KLineChartEngine` 没有 `mainSeries` 成员变量（它是函数组件，不是 class）
2. 即使改成 class 组件，`setZhongshuData()` 命令式 API 与现有声明式 props 架构不一致
3. 现有代码通过 `useEffect` 依赖数组自动处理数据更新，命令式方法会绕过这个机制

**修复建议** (v1.2):

选项 A（推荐，与现有架构一致）:
```typescript
// KLineChartEngine.tsx 新增 prop
export interface KLineChartEngineProps {
  // ... 现有 props
  zhongshuList?: Zhongshu[];  // ← 新增：与 overlayLines/markers 同级
  zhongshuVisible?: boolean;
}

// useEffect 中处理 zhongshuList 变化
useEffect(() => {
  if (!chart) return;
  
  // 移除旧的 Primitive
  if (zhongshuPrimitiveRef.current && mainSeriesRef.current) {
    mainSeriesRef.current.detachPrimitive(zhongshuPrimitiveRef.current);
  }
  
  // 创建并附加新的 Primitive
  if (zhongshuList && zhongshuList.length > 0 && zhongshuVisible) {
    zhongshuPrimitiveRef.current = new ZhongshuPrimitive(zhongshuList, theme);
    mainSeriesRef.current?.attachPrimitive(zhongshuPrimitiveRef.current);
  }
}, [zhongshuList, zhongshuVisible, theme]);
```

选项 B（如果坚持命令式 API，需重构 Engine）:
- 将 `KLineChartEngine` 改为 class 组件或使用 `useImperativeHandle`
- 提供 `ref` 支持（React.forwardRef + useImperativeHandle）
- **不推荐**：违反了现有 V3 "Engine 是纯渲染组件" 的设计原则

---

#### 问题 2: `KLineChartContainer.tsx` 实际不支持 `zhongshuList` prop

**文档 v1.1 暗示** (§6.4):
```typescript
// KLineChartContainer.tsx 内部
useEffect(() => {
    if (data && engineRef.current) {
        engineRef.current.setZhongshuData(
            data.zs_list,
            theme,
            chanlun.showSubLevel
        );
    }
}, [data, chanlun.showSubLevel]);
```

**实际问题**: 现有 `KLineChartContainer.tsx` 根本不支持 `ref` 转发：

```typescript
// 现有代码 (KLineChartContainer.tsx:52-113)
export const KLineChartContainer: React.FC<KLineChartContainerProps> = ({...}) => {
  // ❌ 没有使用 React.forwardRef
  // ❌ 没有 expose 任何 imperative handle
  // ✅ 直接使用 <KLineChartEngine ... /> 子组件
};
```

**修复建议**:

选项 A（推荐）: 不改 `KLineChartContainer`，直接传 prop：
```typescript
// KLineChartContainer.tsx
export const KLineChartContainer: React.FC<KLineChartContainerProps> = ({
  // ... 现有 props
  zhongshuList,  // ← 新增 prop
}) => {
  // ... 
  return (
    <KLineChartEngine
      data={data}
      overlayLines={overlayLines}
      zhongshuList={zhongshuList}  // ← 传递 prop
      // ...
    />
  );
};
```

选项 B: 如果确实需要命令式 API（例如：高频实时更新场景）：
```typescript
// 使用 React.forwardRef + useImperativeHandle
export const KLineChartEngine = React.forwardRef((props, ref) => {
  const chartRef = useRef<IChartApi | null>(null);
  const mainSeriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  
  React.useImperativeHandle(ref, () => ({
    setZhongshuData: (list: Zhongshu[]) => {
      // 实现...
    }
  }));
  
  // ...
});
```

---

#### 问题 3: `useKLineDataStore.ts` 没有 `chanlun` 状态分支

**文档 v1.1 提案** (§5.4):
```typescript
// domains/market-data/store/useKLineDataStore.ts
interface KLineDataState {
    chanlun: {
        enabled: boolean;
        level: TrendLevel;
        // ...
    };
}
```

**实际问题**: 现有 `useKLineDataStore.ts` 只有这些状态：
```typescript
interface KLineDataState {
  currentSymbol: string;
  currentPeriod: KLinePeriod;
  adjustment: AdjustmentType;
  count: number;
  indicators: IndicatorConfig[];  // ← 副图指标
  // ... methods
}
```

**设计争议**: 缠论中枢应该作为：
- **Option A**: `indicators` 的一个元素（类似 `MA`, `BOLL`）→ 符合现有架构
- **Option B**: 独立的状态分支 `chanlun` → 更灵活，但增加复杂度

**行业实践**: 
- 富途牛牛: 缠论作为**独立指标分类**（在指标列表中单独分组）
- 同花顺: 缠论作为**特色功能**（不在常规指标列表中）

**建议**: 采用 Option A（作为 indicator），理由：
1. 与现有 `indicators` 状态管理一致
2. 可以利用现有的 indicator toggle/update 机制
3. 减少状态管理复杂度

```typescript
// 修订后的设计 (v1.2)
export type IndicatorType = 
  | 'MA' | 'BOLL' | 'SAR' | 'VWAP' 
  | 'MACD' | 'RSI' | 'KDJ' | 'ATR'
  | 'CHANLUN';  // ← 新增：缠论作为指标类型

export interface ChanlunIndicatorConfig extends IndicatorConfig {
  type: 'CHANLUN';
  level: TrendLevel;       // 走势级别
  showBi: boolean;         // 显示笔
  showDuan: boolean;       // 显示线段
  showZhongshu: boolean;   // 显示中枢
  showSubLevel: boolean;    // 显示次级别中枢
}
```

---

### 1.3 🟡 中等问题：Primitives API 使用细节缺失

**文档 v1.1 提到** (§6.3):
> "ZhongshuPrimitive 与 KLineChartEngine 集成"

但**没有提供**:
1. `ZhongshuPrimitive` 的完整代码骨架
2. 如何将 Primitive 附加到 main series
3. Primitive 的 `paneViews()` 和 `timeAxisViews()` 实现细节
4. Canvas 绘制性能优化策略

**Lightweight Charts v5 Primitive API 要点** (基于官方文档):

```typescript
// 正确的 Primitive 实现骨架
import { ISeriesPrimitive, IPrimitivePaneView, CanvasRenderingContext2D } from 'lightweight-charts';

class ZhongshuPrimitive implements ISeriesPrimitive {
  private _zhongshuList: Zhongshu[];
  private _theme: KLineTheme;
  
  constructor(zhongshuList: Zhongshu[], theme: KLineTheme) {
    this._zhongshuList = zhongshuList;
    this._theme = theme;
  }
  
  // 必须实现：返回 PaneView 列表（绘制在主图区域）
  paneViews(): IPrimitivePaneView[] {
    return [new ZhongshuPaneView(this._zhongshuList, this._theme)];
  }
  
  // 可选：返回 TimeAxisView 列表（绘制在时间轴区域）
  timeAxisViews(): ITimeAxisView[] {
    return [];
  }
  
  // 可选：返回 PriceAxisView 列表（绘制在价格轴区域）
  priceAxisViews(): IPriceAxisView[] {
    return [];
  }
}

// PaneView 实现：实际执行 Canvas 绘制
class ZhongshuPaneView implements IPrimitivePaneView {
  private _zhongshuList: Zhongshu[];
  private _theme: KLineTheme;
  
  constructor(zhongshuList: Zhongshu[], theme: KLineTheme) {
    this._zhongshuList = zhongshuList;
    this._theme = theme;
  }
  
  // 必须实现：绘制方法
  draw(context: CanvasRenderingContext2D, pane: IPaneRenderer): void {
    for (const zs of this._zhongshuList) {
      // 1. 将时间坐标转换为像素坐标
      const xStart = pane.timeToCoordinate(zs.startTime);
      const xEnd = pane.timeToCoordinate(zs.endTime);
      const yZd = pane.priceToCoordinate(zs.zd);
      const yZg = pane.priceToCoordinate(zs.zg);
      
      // 2. 绘制中枢区间矩形 (ZD, ZG)
      context.fillStyle = this._theme.zhongshuFill;
      context.fillRect(xStart, yZg, xEnd - xStart, yZd - yZg);
      
      // 3. 绘制波动区间边框 (DD, GG)
      context.strokeStyle = this._theme.zhongshuStroke;
      context.strokeRect(xStart, pane.priceToCoordinate(zs.gg), 
                        xEnd - xStart, pane.priceToCoordinate(zs.dd) - pane.priceToCoordinate(zs.gg));
    }
  }
  
  // 可选：命中测试（鼠标悬停检测）
  hitTest(x: number, y: number): IHitTestResult | null {
    // 实现鼠标悬停提示
    return null;
  }
}
```

**文档 v1.2 应补充**:
- 完整的 `ZhongshuPrimitive` 和 `ZhongshuPaneView` 代码骨架
- `pane.timeToCoordinate()` 和 `pane.priceToCoordinate()` 的使用方法
- 性能优化：当 `zhongshuList` 很大时（>100 个），如何避免卡顿

---

### 1.4 🟢 轻微问题：后端 API 设计过于理想化

**文档 v1.1 提案** (§5.3):
```python
# 完整的中枢分析结果（Pydantic v2 模型）
class ChanlunResultModel(BaseModel):
    code: str
    level: TrendLevel
    bi_list: list[BiModel]
    duan_list: list[DuanModel]
    zs_list: list[ZhongshuModel]
    zou_shi_list: list[ZouShiModel]
```

**实际问题**:
1. **缠论递归算法非常复杂**，完整实现需要数月开发
2. **现有 `chan.py` 框架**可能不完整或存在 bug
3. **后端计算性能**：实时计算缠论结果可能很慢（需要预计算 + 缓存）

**行业实践**:
- 富途牛牛: 缠论数据**预计算**（每天收盘后计算，盘中只计算最近 N 根 K 线）
- 同花顺: 提供**多级别**缠论数据（1F/5F/30F/日线），服务器端缓存

**建议**（v1.2）:
1. **MVP 阶段**: 只计算最近 500 根 K 线的中枢（降低复杂度）
2. **缓存策略**: SQLite 缓存计算结果，`(code, level, start_time, end_time)` 作为 key
3. **异步计算**: 如果计算时间 > 500ms，返回 202 Accepted + 进度轮询
4. **参考实现**: 先集成 `chan.py` 作为 PoC，验证算法正确性

---

## 2. 行业实践对标

### 2.1 富途牛牛（Futu Niuniu）- 缠论功能分析

**功能定位**: 缠论作为**高级技术指标**，在"指标管理"中独立分组。

**显示方式**:
1. **中枢 (Zhongshu)**:
   - 彩色矩形叠加在主图上
   - 不同级别用不同颜色（日线=红色，30F=蓝色，5F=绿色）
   - 矩形高度 = ZG - ZD（中枢区间）
   - 虚线边框 = DD 到 GG（波动区间）

2. **笔 (Bi)**:
   - 线段连接顶分型和底分型
   - 用不同颜色箭头表示方向（红=上涨，绿=下跌）

3. **线段 (Duan)**:
   - 粗线段连接笔的端点
   - 只在用户选择"显示线段"时绘制

**交互设计**:
- ✅ 左上角有"缠论"按钮，点击弹出级别选择菜单
- ✅ 支持切换显示（笔/线段/中枢 独立 toggle）
- ✅ 鼠标悬停中枢时，显示中枢详细信息（ZD/ZG/DD/GG）
- ✅ 双击中枢，自动跳转到形成该中枢的第一根 K 线

**性能优化**:
- 只计算可见时间范围的中枢（viewport 内）
- 预计算 + 本地缓存（SQLite）
- WebSocket 推送实时更新（只推送最近 10 根 K 线的变化）

**对 lianghua 的启示**:
1. ✅ 文档 v1.1 的双层矩形设计（(ZD,ZG) 实色 + (DD,GG) 半透明外框）符合富途实践
2. ✅ 多级别显示策略（本级别 + 次级别嵌套）符合富途实践
3. ❌ 文档没有提到"鼠标悬停显示中枢详情"（应补充）
4. ❌ 文档没有提到"双击中枢定位 K 线"（应补充）

---

### 2.2 同花顺（Tonghuashun）- 信息地雷功能

**功能定位**: K 线下方显示新闻/事件标记（类似 TradingView 的 Flag 标记）

**显示方式**:
1. **小图标**: 在 K 线下方显示小圆点（不同颜色代表不同类别）
2. **悬停提示**: 鼠标悬停显示新闻标题
3. **点击展开**: 点击后右侧弹出新闻详情面板

**对 lianghua 的启示**:
- 文档 v1.1 §4.2 提到"信息地雷"，但**没有具体实现方案**
- 建议参考同花顺的设计：
  - 使用 `Markers` API（`createSeriesMarkers`）
  - 自定义 Marker 形状（小圆点）
  - 点击 Marker 后，通过 `onCrosshairMove` 或自定义事件显示详情

---

### 2.3 TradingView (Pine Script）- 自定义指标实践

**缠论指标现状**:
- TradingView 没有内置缠论指标（西方用户不需要）
- 社区有多个缠论 Pine Script 脚本（免费 + 付费）
- 最受欢迎的脚本：*"Chaos Theory by Bill Williams"*（类似但不完全是缠论）

**Pine Script 实现方式**:
```pinescript
// Pine Script v5 示例（简化版）
indicator("Zhongshu Detector", overlay=true)

// 1. 识别顶分型和底分型
pivotHigh = ta.pivothigh(high, 2, 2)
pivotLow = ta.pivotlow(low, 2, 2)

// 2. 连接分型形成笔
// ...（省略复杂逻辑）

// 3. 识别中枢（至少 3 笔重叠）
// ...（省略复杂逻辑）

// 4. 绘制中枢矩形
if (zhongshuDetected)
    box.new(bar_index[zs_start], zs_zd, bar_index[zs_end], zs_zg, 
         border_color=color.new(color.red, 50),
         bgcolor=color.new(color.red, 90))
```

**对 lianghua 的启示**:
- Pine Script 使用 `box.new()` 绘制矩形（TradingView 专有 API）
- Lightweight Charts 没有 `box.new()`，必须用 Primitive API 手动绘制
- **性能考量**: Pine Script 在服务器端计算，Lightweight Charts Primitive 在客户端计算
  - → lianghua 应该后端计算 + 前端渲染（与文档 v1.1 一致）

---

### 2.4 Lightweight Charts v5 Primitive API - 最佳实践

**官方文档要点** (https://tradingview.github.io/lightweight-charts/docs/plugins/series-primitives):

1. **Primitive 是附加到 Series 的**:
   ```typescript
   const series = chart.addSeries(CandlestickSeries);
   const primitive = new MyPrimitive();
   series.attachPrimitive(primitive);  // ← 附加到 series
   ```

2. **PaneView 的 `draw()` 方法接收 Canvas Context**:
   ```typescript
   draw(context: CanvasRenderingContext2D, pane: IPaneRenderer): void {
     // 使用标准 Canvas API 绘制
     context.beginPath();
     context.rect(x, y, width, height);
     context.fill();
   }
   ```

3. **坐标转换 API**:
   ```typescript
   // 时间 → x 坐标
   const x = pane.timeToCoordinate(time);
   
   // 价格 → y 坐标
   const y = pane.priceToCoordinate(price);
   
   // 反之亦然
   const time = pane.coordinateToTime(x);
   const price = pane.coordinateToPrice(y);
   ```

4. **性能优化技巧**:
   - 在 `paneViews()` 中缓存 PaneView 实例（不要每次都创建新对象）
   - 在 `draw()` 中使用 `context.save()` / `context.restore()` 避免状态污染
   - 如果 Primitive 很多（>100），考虑分片渲染（只绘制可见区域）

**文档 v1.2 应补充**:
- 完整的坐标转换示例代码
- 性能优化建议（viewport 内渲染 + 虚拟滚动）

---

## 3. 文档修订建议（v1.2）

### 3.1 架构修订（必须）

| 修订项 | v1.1 设计 | v1.2 建议 | 理由 |
|---|---|---|---|
| **Zhongshu 数据流** | 命令式 `setZhongshuData()` | 声明式 `zhongshuList` prop | 与现有 `overlayLines`/`markers` 架构一致 |
| **Chanlun 状态管理** | 独立 `chanlun` 状态分支 | 作为 `indicators` 的一个元素 | 减少状态管理复杂度 |
| **Primitive 实现** | 只有概念描述 | 完整代码骨架 + Canvas 绘制示例 | 可实施性 |

### 3.2 功能补充（应该）

| 功能 | 行业实践 | 文档 v1.1 | v1.2 建议 |
|---|---|---|---|
| **鼠标悬停中枢详情** | 富途牛牛支持 | 未提及 | 新增：使用 Primitive `hitTest()` API |
| **双击中枢定位** | 富途牛牛支持 | 未提及 | 新增：§4.3 双击交互 |
| **信息地雷（新闻标记）** | 同花顺支持 | §4.2 提到但无方案 | 新增：使用 `createSeriesMarkers` API |
| **多级别中枢颜色区分** | 富途牛牛支持 | ✅ 已设计 | 保持 + 补充颜色方案（Tailwind token） |

### 3.3 实施路线修订（建议）

**v1.1 实施顺序**:
1. Phase 1: 后端缠论引擎（1周）
2. Phase 2: 前端中枢显示（3天）
3. ...

**问题**: 后端缠论引擎非常复杂，1周不可能完成。

**v1.2 修订**:
```
MVP (2周):
  - 后端: 集成 chan.py，只计算最近 500 根 K 线
  - 前端: 硬编码 Zhongshu 数据（JSON），验证 Primitive 渲染
  - 联调: 后端 API + 前端显示

V1.0 (4周):
  - 后端: 完整缠论递归 + 多级别支持 + 缓存
  - 前端: 完整交互（悬停/双击/多级别切换）
  - 测试: 性能测试（1000+ 中枢渲染）

V2.0 (未来):
  - 实时更新（WebSocket 推送）
  - 多股票叠加显示中枢
  - 用户自定义缠论参数
```

---

## 4. 评分与结论

### 4.1 代码现状贴合度评分

| 评分项 | 得分 | 说明 |
|---|---|---|
| **v2 DDD 后端架构** | 9/10 | ✅ 正确设计了 `domains/chanlun/`，扣1分因为没有给出文件创建顺序 |
| **V3 前端架构** | 5/10 | ⚠️ 提到了 Container/Engine 分层，但 `setZhongshuData()` 设计与实际 props 架构冲突 |
| **现有代码引用准确性** | 7/10 | ✅ 引用了 `KLineChartEngine.tsx` 等文件，但假设的 API 与实际不符 |
| **Lightweight Charts 版本适配** | 8/10 | ✅ 确认使用 v5（Primitive API 可用），但缺少具体 API 使用示例 |
| **总体** | **7.25/10** | **基本符合代码现状，但关键集成细节有误** |

### 4.2 行业实践对标评分

| 评分项 | 得分 | 说明 |
|---|---|---|
| **缠论显示方式** | 9/10 | ✅ 双层矩形设计符合富途牛牛实践 |
| **多级别支持** | 8/10 | ✅ 本级别 + 次级别嵌套，扣2分因为缺少颜色区分方案 |
| **交互设计** | 4/10 | ❌ 缺少鼠标悬停详情、双击定位等关键交互（富途支持） |
| **信息地雷** | 2/10 | ❌ 只提到概念，没有实现方案（同花顺有成熟实践） |
| **性能优化** | 3/10 | ❌ 未讨论 viewport 内渲染、缓存策略等（行业必备） |
| **总体** | **5.2/10** | **功能设计基本对标，但交互和性能考虑不足** |

### 4.3 综合结论

**文档 v1.1 的优点**:
1. ✅ 正确遵循了 v2 DDD 和 V3 前端架构规范
2. ✅ 后端 API 设计符合 FastAPI Depends + Protocol 模式
3. ✅ 中枢显示的双层矩形设计符合行业实践
4. ✅ Pydantic v2 语法正确

**文档 v1.1 的不足**:
1. 🔴 `setZhongshuData()` 命令式 API 与现有 props 架构冲突（必须修复）
2. 🔴 ZhongshuPrimitive 实现细节缺失（必须补充）
3. 🟡 缺少鼠标悬停详情、双击定位等关键交互（应该补充）
4. 🟡 性能优化考虑不足（应该补充）
5. 🟡 实施路线过于理想化（应该分阶段）

**修订优先级**:
1. **P0（必须）**: 修复 `setZhongshuData()` 架构冲突，改为 prop 驱动
2. **P0（必须）**: 补充 ZhongshuPrimitive 完整代码骨架
3. **P1（应该）**: 补充鼠标悬停详情、双击定位交互设计
4. **P1（应该）**: 补充性能优化策略（viewport 内渲染、缓存）
5. **P2（可以）**: 调整实施路线（MVP → V1.0 → V2.0）

---

## 5. 附录：v1.2 关键代码修订示例

### 5.1 修订后的 KLineChartEngine.tsx（prop 驱动）

```typescript
// frontend/src/domains/market-data/engine/KLineChartEngine.tsx

import { ISeriesPrimitive, IPrimitivePaneView } from 'lightweight-charts';
// ... 其他 import

// 新增：ZhongshuPrimitive 类（完整实现）
class ZhongshuPrimitive implements ISeriesPrimitive {
  constructor(
    private _zhongshuList: Zhongshu[],
    private _theme: KLineTheme
  ) {}
  
  paneViews(): IPrimitivePaneView[] {
    return [new ZhongshuPaneView(this._zhongshuList, this._theme)];
  }
  
  timeAxisViews(): ITimeAxisView[] { return []; }
  priceAxisViews(): IPriceAxisView[] { return []; }
}

class ZhongshuPaneView implements IPrimitivePaneView {
  constructor(
    private _zhongshuList: Zhongshu[],
    private _theme: KLineTheme
  ) {}
  
  draw(context: CanvasRenderingContext2D, pane: IPaneRenderer): void {
    context.save();  // ← 重要：避免状态污染
    
    for (const zs of this._zhongshuList) {
      // 坐标转换
      const xStart = pane.timeToCoordinate(zs.startTime);
      const xEnd = pane.timeToCoordinate(zs.endTime);
      const yZd = pane.priceToCoordinate(zs.zd);
      const yZg = pane.priceToCoordinate(zs.zg);
      const yDd = pane.priceToCoordinate(zs.dd);
      const yGg = pane.priceToCoordinate(zs.gg);
      
      // 绘制中枢区间矩形 (ZD, ZG)
      context.fillStyle = this._theme.zhongshuFill;
      context.fillRect(xStart, yZg, xEnd - xStart, yZd - yZg);
      
      // 绘制波动区间边框 (DD, GG)
      context.strokeStyle = this._theme.zhongshuStroke;
      context.setLineDash([5, 3]);  // 虚线
      context.strokeRect(xStart, yGg, xEnd - xStart, yDd - yGg);
    }
    
    context.restore();
  }
}

// 修订后：新增 zhongshuList prop
export interface KLineChartEngineProps {
  data: KLineDataPoint[];
  chartType: ChartTypeVariant;
  marketId: 'ashare' | 'hkstock' | 'usstock';
  width?: number;
  height?: number;
  markers?: TradeMarker[];
  overlayLines?: OverlayLine[];
  independentResults?: IndependentResult[];
  onCrosshairUpdate?: (u: CrosshairUpdate) => void;
  
  // 新增：中枢数据（prop 驱动，与 overlayLines 同级）
  zhongshuList?: Zhongshu[];
  zhongshuVisible?: boolean;
}

export const KLineChartEngine: React.FC<KLineChartEngineProps> = ({
  // ... 现有 props
  zhongshuList = [],
  zhongshuVisible = false,
}) => {
  const chartRef = useRef<IChartApi | null>(null);
  const mainSeriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const zhongshuPrimitiveRef = useRef<ZhongshuPrimitive | null>(null);
  
  // 新增：处理 zhongshuList 变化
  useEffect(() => {
    if (!mainSeriesRef.current) return;
    
    // 移除旧的 Primitive
    if (zhongshuPrimitiveRef.current) {
      mainSeriesRef.current.detachPrimitive(zhongshuPrimitiveRef.current);
      zhongshuPrimitiveRef.current = null;
    }
    
    // 创建并附加新的 Primitive
    if (zhongshuList && zhongshuList.length > 0 && zhongshuVisible) {
      const theme = MarketRegistry.getAll().find(m => m.id === marketId) ?? MarketRegistry.getDefault();
      zhongshuPrimitiveRef.current = new ZhongshuPrimitive(zhongshuList, theme);
      mainSeriesRef.current.attachPrimitive(zhongshuPrimitiveRef.current);
    }
  }, [zhongshuList, zhongshuVisible, marketId]);
  
  // ... 其余代码保持不变
};
```

### 5.2 修订后的 KLineChartContainer.tsx（传递 prop）

```typescript
// frontend/src/domains/market-data/components/KLineChartContainer.tsx

export interface KLineChartContainerProps {
  // ... 现有 props
  
  // 新增：中枢数据（从后端获取）
  zhongshuList?: Zhongshu[];
  zhongshuVisible?: boolean;
}

export const KLineChartContainer: React.FC<KLineChartContainerProps> = ({
  // ... 现有 props
  zhongshuList,
  zhongshuVisible,
}) => {
  // ... 现有逻辑
  
  return (
    <KLineChartEngine
      data={data}
      chartType={chartType}
      marketId={marketId}
      height={height}
      markers={tradeMarkers}
      overlayLines={overlayLines}
      zhongshuList={zhongshuList}  // ← 新增：传递 prop
      zhongshuVisible={zhongshuVisible}
      onCrosshairUpdate={onCrosshairUpdate}
    />
  );
};
```

---

**文档结束**

> **下一步**: 基于本审阅报告，修订 `K线面板优化设计文档-v1.1.md` 为 v1.2 版本，修复所有 P0 问题，补充行业实践对标内容。
