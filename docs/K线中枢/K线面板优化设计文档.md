# lianghua K 线面板优化设计文档

> **基于 Lightweight Charts v5 的"K 线中枢定位"专业化 K 线面板设计**
>
> - **版本**：v1.0
> - **日期**：2026-06-17
> - **范围**：前端 K 线面板重构 + 后端缠论中枢引擎（新建）
> - **依赖**：Lightweight Charts v5.2+（需 `hitTest` API）、React 18、FastAPI、Prisma
> - **核心特色**：K 线中枢定位（缠论走势级别递归体系）

---

## 目录

- [0. 文档约定](#0-文档约定)
- [1. 背景与目标](#1-背景与目标)
- [2. 调研结论与业界对标](#2-调研结论与业界对标)
- [3. 整体架构设计](#3-整体架构设计)
- [4. 模块 A：十字光标与基础视觉](#4-模块-a十字光标与基础视觉)
- [5. 模块 B：K 线中枢定位（核心）](#5-模块-bk-线中枢定位核心)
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
| Q1 | 中枢数据来源 | **后端新建缠论引擎** | 参考 chan.py 的 CZS 类，本文档含完整后端 API 设计 |
| Q2 | 中枢级别体系 | **走势级别（严格递归）** | 成交→笔→线段→走势→中枢 递归，精确但复杂 |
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
| Q14 | 文档范围 | **前端 + 后端中枢 API 设计** | 含缠论引擎接口 |
| Q15 | 文档输出位置 | `docs\K线中枢` + 沙盒外可下载 |
| Q16 | P0 Bug 修复 | **全部修复（列方案，不实操）** | 见第 9 章 |

### 0.2 术语表

| 术语 | 说明 |
|---|---|
| **LWC** | Lightweight Charts（TradingView 开源图表库） |
| **Primitive** | LWC v5 的自定义图元插件接口（`ISeriesPrimitive`） |
| **Pane** | LWC v5 的图表面板（单 chart 多 pane 架构） |
| **CZS** | chan.py 框架的中枢类（Central Zone of Zhongshu） |
| **ZD/ZG** | 中枢区间低点/高点（zone low/high） |
| **DD/GG** | 波动区间低点/高点（3 段走势的最低/最高价） |
| **Bi（笔）** | 缠论最小单位，由顶底分型连接形成 |
| **Duan（线段）** | 至少 3 笔组成 |
| **ZouShi（走势）** | 至少 2 个同级别中枢 |
| **走势级别** | 严格递归：1F → 5F → 30F → 日线 → 周线 → 月线 |
| **Marker** | LWC v5 的 K 线标记（箭头/圆点/方块），v5 用 `createSeriesMarkers` |
| **信息地雷** | 同花顺概念：K 线下方新闻/事件图标，悬停显示标题，点击展开 |

---

## 1. 背景与目标

### 1.1 现状痛点

基于对 `lianghua/backend/web/frontend/src/features/kline/` 的彻底分析，当前 K 线面板存在以下问题：

#### 1.1.1 功能性 Bug（P0，共 10 项）

| # | Bug | 文件:行号 | 影响 |
|---|---|---|---|
| B1 | `setCurrentKlineType` 全项目无调用者，`currentKlineType` 永远是 `K_DAY` | `useStockStore.ts:80` | 事件系统、FactorSummaryPanel 永远按日线查询；切周/月/分钟 K 后事件 markers 不变 |
| B2 | `NotePanel.handleCreate` 不传 `time_key`，笔记无法绑定 K 线日期 | `NotePanel.tsx:118` | K 线笔记叠加功能事实不可用 |
| B3 | `onLocateKLine` 回调仅 `console.log`，未实现真实定位 | `KLineView.tsx:127` | 事件追溯"定位 K 线"按钮无效 |
| B4 | `OverlayStockState.mode` 写死 `'absolute'`，归一化/涨跌幅模式死代码 | `KLineView.tsx:287` | 多股对比价格差异大时几乎无意义 |
| B5 | WebSocket 推送的实时信号只入 `alertQueue`，不追加到 markers | `useEventMarkers.ts:135` | 实时信号不在 K 线显示 |
| B6 | LWC v5 `series.setMarkers()` 已废弃，应改用 `createSeriesMarkers` | `KLineChart.tsx:619` | 未来 v6 升级会 break |
| B7 | `key={independentResults...}` 强刷 chart | `KLineView.tsx:444` | 增删指标时 chart 完全重建，丢失缩放/平移状态 |
| B8 | IndicatorPopover 颜色/线型选择器"informational only"，实际不生效 | `IndicatorPopover.tsx:320` | 用户改色后无变化，体验差 |
| B9 | HK/US 看到的也是 A 股红涨绿跌，与当地习惯相反 | `CandlestickAdapter.ts` | 国际化体验差 |
| B10 | 5 处死代码：PaneManager/IndicatorRenderer/TimeShareDataProvider/TradeMarkers/StatsOverlay | 见 §8.3 | 维护负担 |

#### 1.1.2 体验缺陷（P1，共 12 项）

| # | 问题 | 影响 |
|---|---|---|
| U1 | Crosshair 非磁吸，hover 在 K 线间隙时浮窗闪烁/消失 | 体验不流畅 |
| U2 | 无 `chart.subscribeClick`，所有 markers 不可点击 | 交易/事件/笔记 marker 无法查看详情 |
| U3 | 叠加股 chip 点击仅删除，无"切换为 主图"选项 | 多股对比时操作繁琐 |
| U4 | 周期切换无"日 K → 分时"快捷入口 | 至少两步操作 |
| U5 | OHLCVBar 与 CrosshairTooltip 信息冗余（hover 时两处都显示 OHLCV） | 视觉重复 |
| U6 | 叠加股无最大数量限制 + 无 loading 态 | 性能风险 |
| U7 | HK/US 颜色未按市场反色 | 国际化体验差 |
| U8 | `tradingHours` 仅 A 股硬编码，HK/US 分时图午休过滤不准 | 数据展示错误 |
| U9 | `pricePrecision` 未传入 `priceFormat`，HK 股价 0.001 元显示不出 | 精度丢失 |
| U10 | `priceLimitPercent` 未用于绘制涨停板线 | A 股涨停视觉提示缺失 |
| U11 | CrosshairLabels 多 indicator 简单垂直堆叠，5+ 条线时遮挡 K 线 | 视觉拥挤 |
| U12 | 切换图表类型时主 series 重建，crosshair 状态丢失 | 切换顿挫感 |

#### 1.1.3 架构问题

- `KLineChart.tsx` 单文件 **1058 行**，职责过多（chart 创建 + 主 series + volume + overlay + overlay stock + stats overlay + markers + pane 管理 + crosshair），难维护
- 各领域 markers（trade/event/note/risk/volume spike/capital flow）在 `KLineView` 手动 `[...a, ...b, ...c]` 合并，无统一 abstraction
- 颜色硬编码散落各处（CandlestickAdapter / DEFAULT_KLINE_CONFIG / useIndicatorCalculation / AShareConfig / OVERLAY_COLOR_PALETTE），主题切换困难
- `useStockStore` 同时管 currentStock/Period/KlineType/watchlist/overlayStocks/deleteDialog — 6 个不相关领域，单一 store 膨胀

### 1.2 设计目标

> **画面优美 · 可交互 · 灵活叠加 · 用户可回测**

| 目标 | 具体含义 | 验收标准 |
|---|---|---|
| **画面优美** | 专业终端级视觉，暗色主题 + 柔和涨跌色 + 智能避让的十字光标浮签 | 对标 TradingView Pro / 富途牛牛视觉水准 |
| **可交互** | 双击/右键/hover/键盘快捷键全覆盖，所有 marker 可点击下钻 | 交易/事件/笔记/新闻/中枢 5 类 marker 全部可点击 |
| **灵活叠加** | 6 大领域（交易/事件/新闻/笔记/策略/多股）统一叠加层，可独立开关 | 叠加层互不干扰，单层刷新不影响其他 |
| **用户可回测** | 策略回测结果（信号 + 净值 + 持仓）可视化叠加，支持点击查看交易详情 | 回测净值独立 pane，不压缩价格可视范围 |
| **核心特色：K 线中枢定位** | 缠论走势级别递归中枢，双层矩形 + 本/次级别嵌套 + 实时增量更新 | 中枢可点击查看详情（级别/区间/段数/进出笔/子中枢） |

### 1.3 范围与排除

**包含**：
- 前端 K 线面板全部重构（模块 A–E）
- 后端缠论中枢引擎新建（笔/线段/走势/中枢递归计算 + API + WebSocket 增量）
- 10 个 P0 Bug 修复方案

**排除**（本期不做，但预留接口）：
- 多周期同列（Q13=B，预留 MultiChartContainer 抽象）
- 独立新闻面板（Q8=B，用详情浮窗替代）
- 实盘交易下单（保持现有范围）
- 移动端适配（保持桌面优先）

---

## 2. 调研结论与业界对标

### 2.1 主流产品功能对比表

| 维度 | TradingView (Web Pro) | 富途牛牛 / moomoo | 同花顺 / 通达信 | 雪球 | Bloomberg | **本系统目标** |
|---|---|---|---|---|---|---|
| 十字光标 | Magnet + Normal 双模式（Strong/Weak 磁吸） | 十字线摘要（顶部固定栏） | ←/→ 启动 + 可拖动对话框 | 基础 + 画线 | 多面板联动 | **Magnet 默认 + 顶部固定栏 + 浮动 tooltip 双模式** |
| OHLC 显示 | 左上状态行 + 按住左键浮动 tooltip | 顶部固定栏 | 左上标题区 + 可拖动对话框 | 浮动浮窗 | 终端固定栏 | **顶部固定栏（主）+ 按 Shift 浮动 tooltip（辅）** |
| 指标数值跟随 | 状态行同步 | 副图跟随 | 主/副图全指标同步 | 跟随 | 全面板联动 | **固定栏多指标同步 + CrosshairLabels 智能避让** |
| 多股票叠加 | 多品种 + 颜色区分 + 百分比归一化 | 品种叠加 + 多股同列 | 叠加后默认百分比坐标 | 支持对比 | 多品种同列 | **5 只上限 + 百分比归一化 + chip 切换主图** |
| 周期切换 | 数字键 + Enter / 字母键 / Alt+数字 | 顶部周期栏 / 右键 | F8 顺向 / Shift+F8 逆向 | 顶部按钮 | 多周期同列 | **按钮 + 双击日 K 跳分时 + 右键降级** |
| 交易记录叠加 | Pine Script 三角箭头 + 背景色块 | 买卖打点 | 五彩 K 线 + 交易系统提示 | 无 | 订单流 | **箭头 + 持仓色块 + 点击下钻** |
| 新闻/事件标记 | 事件标记 | 新闻/公告关联 | **信息地雷**（图标 + 悬停 + 双击展开） | 笔记/讨论关联 | 强新闻流 | **信息地雷模式 + 聚类 + 详情浮窗** |
| 筹码分布 | 第三方指标 | 内置 | F7 调出 | 无 | 无 | **后续迭代** |
| 复权 | 设置切换 | 前/后/不 | Ctrl+Q 前 / Ctrl+B 后 | - | - | **后续迭代** |
| 缠论/中枢 | Pine 社区指标 | 第三方 | 大量公式 | 社区文章 | 无 | **★ 后端递归引擎 + 双层矩形 Primitive** |

### 2.2 缠论中枢可视化方案选型

#### 2.2.1 走势级别递归体系（Q2=B 选定）

缠论存在两套并行的级别体系：
1. **走势级别（严格递归）** ← **本系统选定**
   - 递归链：成交 → 笔（Bi）→ 线段（Duan）→ 1F 走势 → 5F 走势 → 30F 走势 → 日线走势 → 周线走势 → 月线走势
   - 中枢级别 = 形成该中枢的走势级别
   - 精确，适合区间套分析，但计算复杂
2. K 线图级别（简略）
   - 直接按 K 线周期（1F/5F/30F/日线/周线）标注
   - 直观但不严格

**递归关系**：
```
日线走势 → 次级别 30F 走势 → 次次级别 5F 走势 → 1F 走势
（日线次级别也可取 60F，则次次级别为 15F）
```

**中枢定义**：至少 3 段次级别走势类型的价格重叠区域。
- 中枢区间 (ZD, ZG) = 3 段重叠区上下沿
- 波动区间 (DD, GG) = 3 段走势的全部价格范围

#### 2.2.2 双层矩形绘制（Q3=B 选定）

```
        ┌───────── GG (波动高点)
        │ ┌───────┐
        │ │       │
        │ │  ZG   │ ← 中枢区间高点（实色填充）
        │ │ ═════ │
        │ │       │
        │ │  ZD   │ ← 中枢区间低点（实色填充）
        │ │ ───── │
        │ │       │
        │ └───────┘
        └───────── DD (波动低点)
            ↑           ↑
          begin        end
```

- **外层（DD,GG）**：半透明矩形 `rgba(33,150,243,0.08)`，仅边框 `rgba(33,150,243,0.3)` 虚线
- **内层（ZD,ZG）**：实色矩形 `rgba(33,150,243,0.15)` + 实线边框 `#2196f3`
- **级别标签**：Anchored Text 显示在矩形左上角（如 "5F中枢"）

#### 2.2.3 级别颜色区分

| 级别 | 内层填充 | 边框 | 说明 |
|---|---|---|---|
| 1F | `rgba(100,181,246,0.10)` | `rgba(100,181,246,0.4)` | 最浅，低饱和 |
| 5F | `rgba(33,150,243,0.15)` | `#2196f3` | 中等蓝 |
| 30F | `rgba(156,39,176,0.18)` | `#9c27b0` | 深紫 |
| 日线 | `rgba(255,152,0,0.20)` | `#ff9800` | 橙（本级别突出） |
| 周线 | `rgba(255,193,7,0.25)` | `#ffc107` + 粗框 2px | 金色加粗 |
| 月线 | `rgba(244,67,54,0.30)` | `#f44336` + 粗框 3px | 红色最强 |

#### 2.2.4 本级别 + 次级别嵌套（Q4=B 选定）

- **本级别中枢**：实色矩形 + 完整边框 + 级别标签
- **次级别中枢**（通过 `sub_zs_lst`）：半透明小矩形，嵌套在本级别矩形内部
- 用户可在 UI 切换"显示次级别"开关
- 嵌套层级过深（>2 层）时折叠显示，点击展开

#### 2.2.5 中枢生命周期可视化

| 状态 | 可视化 | 说明 |
|---|---|---|
| **normal（形成）** | 标准双层矩形 | 3 段重叠形成 |
| **extended（延伸）** | 矩形沿时间轴延长，颜色不变 | 3 段后继续有段进入未突破 ZG/ZD |
| **expanded（扩展）** | 更粗边框 + 颜色加深一级 | 中枢级别升高，新中枢包含旧中枢 |
| **upgraded（升级）** | 颜色切换到上一级配色 + 边框加粗 | 9 段延伸即升级 |

### 2.3 LWC v5 技术路径映射

| 需求 | LWC v5 技术方案 | 备注 |
|---|---|---|
| 主图 K 线 | `addSeries(CandlestickSeries)` | 现有 |
| 成交量副图 | `addSeries(HistogramSeries, {}, paneIndex=1)` | 现有 |
| 十字光标磁吸 | `crosshair.mode: Magnet` | 修改 |
| 顶部 OHLC 固定栏 | 自建 HTML div + `subscribeCrosshairMove` | 重做 |
| 浮动 tooltip | 自建 HTML div 跟随 `param.point` | 按 Shift 触发 |
| 多 chart/pane 同步 | `setCrosshairPosition` + `subscribeVisibleLogicalRangeChange` | 多周期同列预留 |
| **中枢矩形** | **Series Primitive**（参考 plugin-examples 的 Rectangle Drawing Tool） | 用 CZS.begin/end/low/high 驱动 |
| 中枢色带/波动区间 | Series Primitive（Bands / Shaded Background）画 (DD,GG) | 双层矩形外层 |
| 中枢级别标签 | Anchored Text Primitive | 左上角 |
| 买卖点箭头 | `createSeriesMarkers(series, [...])` | **必须迁移**（B6） |
| 持仓色块 | Series Primitive（Session Highlighting）画 begin→end 背景色 | 交易/策略叠加 |
| 新闻/笔记标记 | `createSeriesMarkers`（小图标）+ Primitive 自定义图标 + hitTest 点击 | 需 v5.2 |
| 净值曲线 | 独立 pane `addSeries(LineSeries, {}, paneIndex=N)` | 策略回测 |
| 多股票叠加归一化 | 百分比数据 `addSeries(LineSeries)` | 修复 B4 |
| 涨跌停线 | `mainSeries.createPriceLine()` | A 股本土化 |
| 点击图元详情 | v5.2 `hitTest` API | 中枢/marker 点击 |

---

## 3. 整体架构设计

### 3.1 模块分层

```
┌─────────────────────────────────────────────────────────────┐
│  交互层 (Interaction Layer)                                  │
│  CrosshairManager | ClickManager | HoverManager | KeyBinder │
├─────────────────────────────────────────────────────────────┤
│  领域叠加层 (Domain Overlay Layer)                           │
│  ┌──────────┬──────────┬──────────┬──────────┬───────────┐  │
│  │  Trade   │  Event   │  News    │  Note    │ Strategy  │  │
│  │ Overlay  │ Overlay  │ Overlay  │ Overlay  │ Overlay   │  │
│  ├──────────┴──────────┴──────────┴──────────┴───────────┤  │
│  │              StockOverlay (多股票叠加)                  │  │
│  └────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────┤
│  Primitive 层 (LWC v5 ISeriesPrimitive)                     │
│  ZhongshuPrimitive | PositionBandPrimitive | NewsIconPrimitive│
│  SessionHighlight | AnchoredText | ShadedBackground          │
├─────────────────────────────────────────────────────────────┤
│  Chart 内核 (LWC v5 单 chart 多 pane)                        │
│  ChartCore | MainSeriesManager | VolumeManager |             │
│  IndicatorPaneManager | OverlayStockManager | NetValueManager│
├─────────────────────────────────────────────────────────────┤
│  状态层 (State Layer)                                        │
│  useCurrentStockStore | useOverlayStockStore | useChanlunStore│
│  useIndicatorStore | useEventStore | useThemeStore | ...     │
└─────────────────────────────────────────────────────────────┘
```

### 3.2 KLineChart.tsx 拆分方案（修复 A1）

当前 `KLineChart.tsx` 1058 行单体文件拆分为 8 个职责单一的模块：

| 新文件 | 行数预估 | 职责 | 对应原代码 |
|---|---|---|---|
| `core/ChartCore.ts` | ~150 | chart 创建/配置/销毁/applyOptions | `KLineChart.tsx:262-306` |
| `core/MainSeriesManager.ts` | ~120 | 主图 series 创建/切换/更新（adapter 模式） | `:239-251, 509-578` |
| `core/VolumeManager.ts` | ~60 | 成交量 series 管理 | `:563-592` |
| `core/IndicatorPaneManager.ts` | ~180 | overlay 指标 + independent pane 增量管理 | `:631-675, 866-1035` |
| `core/OverlayStockManager.ts` | ~120 | 多股票叠加 + 归一化 | `:677-737` |
| `core/CrosshairManager.ts` | ~150 | crosshair 事件 + 浮签 + OHLC 状态栏 | `:322-427` |
| `core/StatsOverlayManager.ts` | ~100 | 支撑压力位 + MA 均线 + 放量信号 | `:739-863` |
| `core/MarkerManager.ts` | ~100 | 统一 markers 管理（替代手动合并） | `:594-629` |
| `KLineChart.tsx`（瘦身后） | ~200 | 组装上述 8 个 Manager + React 生命周期 | — |

**关键设计**：每个 Manager 暴露 `attach(chart)` / `detach()` / `update(props)` 接口，`KLineChart` 只负责实例化和协调，不再包含业务逻辑。

### 3.3 统一 markers 管理器设计（修复 A2 + B6）

```typescript
// core/MarkerManager.ts
import { createSeriesMarkers, type ISeriesMarkersApi } from 'lightweight-charts';

/**
 * Marker Provider 接口 —— 每个领域实现一个
 */
interface MarkerProvider {
  /** 唯一 ID（如 'trade' | 'event' | 'note' | 'news' | 'strategy' | 'risk' | 'volumeSpike'） */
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

**领域 Provider 实现示例**：
```typescript
// overlays/TradeMarkerProvider.ts
class TradeMarkerProvider implements MarkerProvider {
  id = 'trade';
  priority = 10;
  private trades: TradeRecord[] = [];

  setTrades(trades: TradeRecord[]) {
    this.trades = trades;
    this.onChange?.(); // 通知 MarkerManager 刷新
  }

  getMarkers(): SeriesMarker[] {
    return this.trades.map(t => ({
      time: t.time_key as Time,
      position: t.direction === 'buy' ? 'belowBar' : 'aboveBar',
      color: t.direction === 'buy' ? '#ef5350' : '#26a69a',
      shape: t.direction === 'buy' ? 'arrowUp' : 'arrowDown',
      text: `${t.direction === 'buy' ? '买' : '卖'} ${t.shares}`,
    }));
  }

  onClick(time: Time, _: string, originalData: unknown) {
    // 弹出交易详情浮窗
    eventBus.emit('showTradeDetail', originalData);
  }
}
```

### 3.4 主题与颜色集中管理（修复 A3）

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
    // 中枢级别色
    zhongshu: Record<TrendLevel, { fill: string; border: string; }>;
    // 叠加股色板
    overlayPalette: string[];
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

所有颜色硬编码（CandlestickAdapter / DEFAULT_KLINE_CONFIG / useIndicatorCalculation / AShareConfig / OVERLAY_COLOR_PALETTE）统一改为从 `useThemeStore` 读取。

---

## 4. 模块 A：十字光标与基础视觉

### 4.1 磁吸模式 + 全屏十字线（Q5=A）

**配置变更**：
```typescript
// core/ChartCore.ts
createChart(container, {
  crosshair: {
    mode: CrosshairMode.Magnet,  // ← 改为 Magnet（原 Normal）
    vertLine: {
      width: 1,
      color: 'rgba(155,125,255,0.4)',  // 紫色系，不与涨跌色冲突
      style: LineStyle.Dashed,
      labelBackgroundColor: '#9b7dff',
      visible: true,
      labelVisible: true,
    },
    horzLine: {
      width: 1,
      color: 'rgba(155,125,255,0.4)',
      style: LineStyle.Dashed,
      labelBackgroundColor: '#9b7dff',
      visible: true,
      labelVisible: true,
    },
  },
  // ... 其他不变
});
```

**全屏十字线行为**：
- 竖线（vertLine）贯穿主图 + 所有副图（LWC v5 默认行为）
- 横线（horzLine）仅在当前 hover 的 pane 显示（避免视觉干扰）
- OHLC 数值在每个 pane 的价格轴以标签显示

**画线工具切换**：
- 当用户进入"画线模式"时，临时切回 `CrosshairMode.Normal`，便于精确画线
- 画线结束后自动切回 Magnet

### 4.2 顶部 OHLC 状态栏（Q6=C 主模式）

**布局**：固定在图表上方，不随光标移动，多指标同步跟随。

```
┌──────────────────────────────────────────────────────────────────────┐
│ SH.600519 贵州茅台  日K  2026-06-17  开:1685.00 高:1698.00 低:1680.00 │
│ 收:1692.50 涨:+7.50(+0.44%)  量:2.3万手  MA5:1688 MA10:1685 MA20:1670│
│                              MACD:12.5/11.8/0.7  RSI:58.3  KDJ:75/68 │
└──────────────────────────────────────────────────────────────────────┘
```

**实现**：
```typescript
// components/OHLCStatusBar.tsx
interface OHLCStatusBarProps {
  stock: StockInfo;
  period: KLinePeriod;
  crosshairData: CrosshairData | null;  // 十字光标处数据
  snapshot: KLineDataPoint | null;      // 最新 K 线（无 hover 时）
  indicators: Record<string, number | null>;  // 各指标当前值
}

function OHLCStatusBar({ stock, period, crosshairData, snapshot, indicators }: OHLCStatusBarProps) {
  const data = crosshairData ?? snapshot;  // 优先十字光标，无则最新
  const isHovering = crosshairData !== null;
  
  return (
    <Box className="ohlc-status-bar">
      <span className="stock-name">{stock.name} {stock.code}</span>
      <span className="period-badge">{period}</span>
      {isHovering && <span className="date">{formatDate(data.time)}</span>}
      <span className="ohlc">
        开:{data.open} 高:{data.high} 低:{data.low} 收:{data.close}
      </span>
      <span className={`change ${data.close >= data.open ? 'up' : 'down'}`}>
        {formatChange(data.close, data.pre_close)}
      </span>
      <span className="volume">量:{formatVolume(data.volume)}</span>
      <Divider orientation="vertical" flexItem />
      {/* 指标数值跟随 */}
      <Box className="indicators">
        {Object.entries(indicators).map(([id, value]) => (
          <span key={id} className="indicator-value" style={{ color: getIndicatorColor(id) }}>
            {id}:{value?.toFixed(2) ?? '—'}
          </span>
        ))}
      </Box>
    </Box>
  );
}
```

**关键点**：
- 使用 React state（非 imperative DOM），因为状态栏内容多、更新频率可接受（十字光标移动时节流到 60fps）
- 指标数值通过 `CrosshairManager` 在 `subscribeCrosshairMove` 中收集，写入 `useAppStore.crosshairIndicators`
- 无 hover 时显示 `snapshot`（最新 K 线）+ 涨跌幅

### 4.3 浮动 tooltip（Q6=C 辅模式，按 Shift 触发）

**触发**：按住 `Shift` 键时显示浮动详情浮窗，松开消失。

**与固定栏的区别**：
- 固定栏：信息精简（OHLCV + 指标值），始终可见
- 浮动 tooltip：信息详细（含分型/笔/线段/中枢归属），跟随光标，仅 Shift 时显示

**实现**：
```typescript
// components/CrosshairTooltip.tsx（重做）
- 监听 keydown/keyup Shift 事件，切换 visible
- visible 时跟随 param.point 定位（边缘翻转）
- 内容：完整 OHLCV + 视高视低 + 所有指标 + 缠论元素归属（当前 K 线属于哪段笔/线段/走势/中枢）
```

### 4.4 CrosshairLabels 智能避让算法（修复 U11）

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

### 4.5 主题与涨跌色（Q7=A）

**默认**：暗色主题 + A 股红涨绿跌（柔和色调降低情绪压力）

**暗色主题配色**（对标 TradingView）：
| 元素 | 色值 | 说明 |
|---|---|---|
| 背景 | `#131722` | 深蓝灰，非纯黑 |
| 网格线 | `rgba(255,255,255,0.06)` | 极淡虚线 |
| 坐标轴文字 | `#787b86` | 中灰 |
| 涨蜡烛 | `#ef5350`（柔和红） | A 股默认红涨 |
| 跌蜡烛 | `#26a69a`（柔和青绿） | |
| 涨成交量 | `rgba(239,83,80,0.5)` | |
| 跌成交量 | `rgba(38,166,154,0.5)` | |
| 十字光标线 | `rgba(155,125,255,0.4)` | 紫色系，不冲突 |
| 中枢本级别（日线） | `rgba(255,152,0,0.2)` + `#ff9800` 边框 | 橙色突出 |

**切换**：
- 主题切换：明 / 暗 / 中性灰 三档
- 涨跌色切换：红涨绿跌 / 绿涨红跌
- 设置持久化到 `useThemeStore`（zustand persist）

### 4.6 涨跌停板标识（修复 U10）

**A 股涨跌停**：
- 主板 ±10%
- 创业板/科创板 ±20%
- 北交所 ±30%
- ST 股 ±5%

**实现**：
```typescript
// core/MainSeriesManager.ts
function detectLimitUp(data: KLineDataPoint, prevClose: number, limitPercent: number): boolean {
  return data.close >= prevClose * (1 + limitPercent / 100) - 0.001;
}

// 涨停 K 线：边框加粗 + 底色高亮
series.applyOptions({
  borderVisible: true,
  // 通过 CandlestickStyleOptions 无法单独设某根，需用 Primitive
});

// 用 Series Primitive 画涨停底色
class LimitMoveHighlightPrimitive implements ISeriesPrimitive {
  paneViews() {
    return [/* 画涨停 K 线背景色 rgba(239,83,80,0.15) */];
  }
}
```

**跌停同理**（绿色底色）。

**涨停板价格线**：
```typescript
// 在主图上方画虚线标示当日涨停价
const limitUpPrice = prevClose * 1.1;
series.createPriceLine({
  price: limitUpPrice,
  color: 'rgba(239,83,80,0.3)',
  lineStyle: LineStyle.Dashed,
  title: '涨停',
  axisLabelVisible: true,
});
```

---

## 5. 模块 B：K 线中枢定位（核心）

### 5.1 走势级别递归体系（Q2=B）

#### 5.1.1 缠论核心元素

```
成交（Tick）
   ↓ 顶底分型识别
笔（Bi）—— 由相邻顶底分型连接，至少 5 根 K 线
   ↓ 至少 3 笔组成
线段（Duan）—— 至少 3 笔，方向一致
   ↓ 至少 3 段组成
走势（ZouShi）—— 含至少 2 个同级别中枢
   ↓ 3 段次级别走势重叠
中枢（ZhongShu/ZS）—— 价格重叠区域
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

#### 5.1.2 级别定义

```typescript
// types/chanlun.ts
export type TrendLevel = '1F' | '5F' | '30F' | 'DAY' | 'WEEK' | 'MONTH';

// 级别递推关系（次级别 → 本级别）
export const LEVEL_HIERARCHY: TrendLevel[] = ['1F', '5F', '30F', 'DAY', 'WEEK', 'MONTH'];

export function getNextLevel(level: TrendLevel): TrendLevel | null {
  const idx = LEVEL_HIERARCHY.indexOf(level);
  return idx < LEVEL_HIERARCHY.length - 1 ? LEVEL_HIERARCHY[idx + 1] : null;
}

export function getPrevLevel(level: TrendLevel): TrendLevel | null {
  const idx = LEVEL_HIERARCHY.indexOf(level);
  return idx > 0 ? LEVEL_HIERARCHY[idx - 1] : null;
}

// K 线周期 → 默认分析级别映射
export const PERIOD_TO_LEVEL: Record<KLinePeriod, TrendLevel> = {
  '1m': '1F', '3m': '1F', '5m': '5F', '15m': '5F',
  '30m': '30F', '60m': '30F',
  'day': 'DAY', 'week': 'WEEK', 'month': 'MONTH',
  // ... 其他
};
```

### 5.2 中枢数据模型（CZS，参考 chan.py）

```typescript
// types/chanlun.ts

/** 笔（Bi） */
export interface Bi {
  id: string;
  index: number;           // 笔序号
  direction: 'up' | 'down';
  start_time: string;      // 起始时间
  end_time: string;        // 结束时间
  start_price: number;     // 起始价
  end_price: number;       // 结束价
  kline_count: number;     // 包含 K 线数
  level: TrendLevel;       // 笔级别
  is_sure: boolean;        // 是否确定（非最后一段都可能变化）
}

/** 线段（Duan） */
export interface Duan {
  id: string;
  index: number;
  direction: 'up' | 'down';
  start_time: string;
  end_time: string;
  start_price: number;
  end_price: number;
  bi_list: Bi[];           // 组成笔
  level: TrendLevel;
  is_sure: boolean;
}

/** 走势（ZouShi） */
export interface ZouShi {
  id: string;
  level: TrendLevel;
  direction: 'up' | 'down';
  start_time: string;
  end_time: string;
  start_price: number;
  end_price: number;
  zs_list: string[];       // 含的中枢 ID 列表
  is_complete: boolean;    // 是否完成
  is_sure: boolean;
}

/** 中枢（Zhongshu / CZS） */
export interface Zhongshu {
  id: string;
  level: TrendLevel;       // 中枢级别
  begin: string;           // 起始时间（第一段进入时间）
  end: string;             // 结束时间（最后一段离开时间，未离开则 = 最新）
  begin_logical: number;   // 起始 K 线 logical index（前端定位用）
  end_logical: number;     // 结束 K 线 logical index
  zg: number;              // 中枢区间高点（zone high）
  zd: number;              // 中枢区间低点（zone low）
  gg: number;              // 波动区间高点（3 段走势最高价）
  dd: number;              // 波动区间低点（3 段走势最低价）
  bi_in: string;           // 进入中枢的笔 ID
  bi_out: string | null;   // 离开中枢的笔 ID（未离开为 null）
  segment_count: number;   // 中枢内段数（3/5/7/9...）
  type: 'normal' | 'extended' | 'expanded' | 'upgraded';
  sub_zs: Zhongshu[];      // 子中枢列表（嵌套，次级别中枢）
  parent_zs_id: string | null;  // 父中枢 ID
  is_sure: boolean;        // 是否确定（最后形成的中枢可能变化）
  meta: {
    formed_at: string;     // 形成时间
    last_updated: string;  // 最后更新时间
    break_count: number;   // 突破次数
  };
}

/** 缠论完整分析结果 */
export interface ChanlunResult {
  code: string;
  kline_type: KlineType;
  level: TrendLevel;       // 分析级别
  computed_at: string;
  version: string;         // 引擎版本
  bi_list: Bi[];
  duan_list: Duan[];
  zs_list: Zhongshu[];     // 所有级别中枢（扁平，通过 level 区分）
  zou_shi_list: ZouShi[];
  meta: {
    kline_count: number;
    calc_duration_ms: number;
    engine_version: string;
  };
}
```

### 5.3 后端缠论引擎 API 设计（Q1=B, Q14=B）

#### 5.3.1 后端模块结构

```
backend/
├── chanlun/                    # 新建：缠论引擎层
│   ├── __init__.py
│   ├── engine.py               # ChanlunEngine 主类
│   ├── bi_engine.py            # 笔计算（顶底分型 + 笔）
│   ├── duan_engine.py          # 线段计算
│   ├── zoushi_engine.py        # 走势计算
│   ├── zhongshu_engine.py      # 中枢计算（核心）
│   ├── level_resolver.py       # 走势级别递归解析
│   ├── increment_updater.py    # 增量更新（实时 K 线）
│   ├── models.py               # Pydantic 数据模型
│   └── utils.py                # K 线包含处理等工具
├── web/
│   ├── api/
│   │   └── chanlun.py          # 新建：第 16 个 FastAPI Router（8 端点）
│   └── main.py                 # 注册 chanlun_router
```

#### 5.3.2 引擎核心算法（参考 chan.py）

**`backend/chanlun/bi_engine.py`**：
```python
class BiEngine:
    """笔计算引擎"""
    
    def calculate(self, klines: pd.DataFrame) -> list[Bi]:
        """
        1. K 线包含关系处理（前后两 K 线方向 + 高低点包含）
        2. 顶底分型识别（3 根 K 线模式）
        3. 笔构造（相邻顶底分型连接，至少 5 根 K 线）
        4. 笔级别标注
        """
        merged_klines = self._merge_inclusion(klines)
        fx_list = self._find_fx(merged_klines)  # 分型
        bi_list = self._build_bi(fx_list, merged_klines)
        return bi_list
```

**`backend/chanlun/zhongshu_engine.py`**（核心）：
```python
class ZhongshuEngine:
    """中枢计算引擎（走势级别递归）"""
    
    def calculate(
        self, 
        bi_list: list[Bi], 
        duan_list: list[Duan],
        target_level: TrendLevel
    ) -> list[Zhongshu]:
        """
        走势级别递归计算中枢：
        1. 从最小级别（1F）开始，3 段重叠形成 1F 中枢
        2. 1F 中枢 + 走势 → 1F 走势
        3. 3 段 1F 走势重叠 → 5F 中枢
        4. 递归直到 target_level
        5. 标注中枢类型（normal/extended/expanded/upgraded）
        6. 构建 sub_zs 嵌套关系
        """
        all_zs = []
        current_level = '1F'
        while current_level != get_next_level(target_level):
            zs_list = self._build_zs_at_level(bi_list, duan_list, current_level)
            # 标注类型
            for zs in zs_list:
                zs.type = self._classify_zs_type(zs)
            all_zs.extend(zs_list)
            current_level = get_next_level(current_level)
        
        # 构建嵌套
        self._build_nesting(all_zs)
        return all_zs
    
    def _build_zs_at_level(self, bi_list, duan_list, level) -> list[Zhongshu]:
        """在指定级别构建中枢：3 段重叠"""
        segments = self._get_segments_at_level(bi_list, duan_list, level)
        zs_list = []
        i = 0
        while i + 2 < len(segments):
            seg1, seg2, seg3 = segments[i], segments[i+1], segments[i+2]
            # 3 段重叠区间
            zg = min(seg1.high, seg3.high)  # 重叠上沿
            zd = max(seg1.low, seg3.low)    # 重叠下沿
            if zg > zd:  # 有重叠
                zs = Zhongshu(
                    level=level,
                    begin=seg1.start_time,
                    end=seg3.end_time,
                    zg=zg, zd=zd,
                    gg=max(seg1.high, seg2.high, seg3.high),
                    dd=min(seg1.low, seg2.low, seg3.low),
                    bi_in=seg1.id,
                    bi_out=seg3.id if i + 3 < len(segments) else None,
                    segment_count=3,
                    type='normal',
                )
                # 检查延伸（后续段未突破 ZG/ZD）
                j = i + 3
                while j < len(segments):
                    seg = segments[j]
                    if seg.low <= zg and seg.high >= zd:  # 仍在中枢内
                        zs.segment_count += 1
                        zs.end = seg.end_time
                        zs.gg = max(zs.gg, seg.high)
                        zs.dd = min(zs.dd, seg.low)
                        zs.type = 'extended' if zs.segment_count < 9 else 'upgraded'
                        j += 1
                    else:
                        zs.bi_out = seg.id
                        break
                zs_list.append(zs)
                i = j
            else:
                i += 1
        return zs_list
```

**`backend/chanlun/increment_updater.py`**：
```python
class IncrementUpdater:
    """增量更新：实时 K 线加入时，只重算受影响的中枢"""
    
    def update(self, new_kline: KLine, cached_result: ChanlunResult) -> ChanlunResult:
        """
        1. 判断新 K 线是否影响最后几笔
        2. 若影响，重算最后 N 笔（N 通常 ≤ 5）
        3. 重算受影响的中枢（最后 1-2 个）
        4. 保留历史中枢不变（is_sure=True 的不变）
        5. 广播 WebSocket 增量更新
        """
        affected_bi = self._find_affected_bi(new_kline, cached_result.bi_list)
        if not affected_bi:
            return cached_result  # 无影响
        # 重算...
        return updated_result
```

#### 5.3.3 Pydantic 数据模型

**`backend/chanlun/models.py`**：
```python
from pydantic import BaseModel, Field
from typing import Literal, Optional
from datetime import datetime

TrendLevel = Literal['1F', '5F', '30F', 'DAY', 'WEEK', 'MONTH']
ZSType = Literal['normal', 'extended', 'expanded', 'upgraded']

class BiModel(BaseModel):
    id: str
    index: int
    direction: Literal['up', 'down']
    start_time: str
    end_time: str
    start_price: float
    end_price: float
    kline_count: int
    level: TrendLevel
    is_sure: bool = True

class ZhongshuModel(BaseModel):
    id: str
    level: TrendLevel
    begin: str
    end: str
    begin_logical: int
    end_logical: int
    zg: float
    zd: float
    gg: float
    dd: float
    bi_in: str
    bi_out: Optional[str] = None
    segment_count: int
    type: ZSType
    sub_zs: list[str] = []  # 子中枢 ID 列表（避免嵌套序列化）
    parent_zs_id: Optional[str] = None
    is_sure: bool = True
    meta: dict = {}

class ChanlunResultModel(BaseModel):
    code: str
    kline_type: str
    level: TrendLevel
    computed_at: datetime
    version: str
    bi_list: list[BiModel]
    duan_list: list[BiModel]  # 简化复用
    zs_list: list[ZhongshuModel]
    zou_shi_list: list[dict]
    meta: dict

class AnalyzeRequest(BaseModel):
    code: str
    level: TrendLevel = 'DAY'
    kline_type: str = 'K_DAY'
    force_refresh: bool = False
```

#### 5.3.4 FastAPI Router（第 16 个）

**`backend/web/api/chanlun.py`**：
```python
from fastapi import APIRouter, Query, Body
from backend.chanlun.models import AnalyzeRequest, ChanlunResultModel
from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

router = APIRouter(prefix="/api/chanlun", tags=["chanlun"])

_chanlun_engine = None
_cache = None

def set_chanlun_deps(engine, cache):
    global _chanlun_engine, _cache
    _chanlun_engine = engine
    _cache = cache

@router.post("/analyze")
@handle_api_exceptions
async def analyze(req: AnalyzeRequest = Body(...)):
    """触发缠论分析（异步任务）"""
    if _cache.has_result(req.code, req.level, req.kline_type) and not req.force_refresh:
        return api_success({"status": "cached", "result": _cache.get_result(...)})
    task_id = _chanlun_engine.start_analysis(req.code, req.level, req.kline_type)
    return api_success({"task_id": task_id, "status": "running"})

@router.get("/result/{code}")
@handle_api_exceptions
async def get_result(
    code: str,
    level: TrendLevel = Query('DAY'),
    kline_type: str = Query('K_DAY'),
):
    """获取完整缠论分析结果"""
    result = _cache.get_result(code, level, kline_type)
    if not result:
        return api_error(ApiErrorCode.NOT_FOUND, "分析结果不存在，请先触发 /analyze")
    return api_success(result)

@router.get("/zhongshu/{code}")
@handle_api_exceptions
async def get_zhongshu(code: str, level: TrendLevel = Query('DAY'), kline_type: str = Query('K_DAY')):
    """仅获取中枢列表（轻量，前端首屏用）"""
    result = _cache.get_result(code, level, kline_type)
    if not result:
        return api_error(ApiErrorCode.NOT_FOUND, "无缓存")
    return api_success({"zs_list": result.zs_list, "level": level})

@router.get("/bi/{code}")
@handle_api_exceptions
async def get_bi(code: str, level: TrendLevel = Query('DAY'), kline_type: str = Query('K_DAY')):
    """仅获取笔列表"""
    result = _cache.get_result(code, level, kline_type)
    return api_success({"bi_list": result.bi_list})

@router.get("/duan/{code}")
@handle_api_exceptions
async def get_duan(code: str, level: TrendLevel = Query('DAY'), kline_type: str = Query('K_DAY')):
    """仅获取线段列表"""
    result = _cache.get_result(code, level, kline_type)
    return api_success({"duan_list": result.duan_list})

@router.get("/status/{code}")
@handle_api_exceptions
async def get_status(code: str, level: TrendLevel = Query('DAY'), kline_type: str = Query('K_DAY')):
    """分析任务状态"""
    status = _chanlun_engine.get_status(code, level, kline_type)
    return api_success(status)

@router.delete("/cache/{code}")
@handle_api_exceptions
async def clear_cache(code: str, level: TrendLevel = Query(...), kline_type: str = Query(...)):
    """清除缓存"""
    _cache.clear(code, level, kline_type)
    return api_success({"cleared": True})

@router.get("/levels")
@handle_api_exceptions
async def list_levels():
    """支持的级别列表 + 说明"""
    return api_success({
        "levels": ["1F", "5F", "30F", "DAY", "WEEK", "MONTH"],
        "hierarchy": {"1F": "5F", "5F": "30F", "30F": "DAY", "DAY": "WEEK", "WEEK": "MONTH"},
    })
```

**注册到 main.py**：
```python
# backend/web/main.py
from backend.web.api.chanlun import router as chanlun_router, set_chanlun_deps
from backend.chanlun.engine import ChanlunEngine

app.include_router(chanlun_router, prefix=API_PREFIX)

# lifespan 中注入
chanlun_engine = ChanlunEngine(cache=data_cache)
set_chanlun_deps(chanlun_engine, data_cache)
```

#### 5.3.5 数据库表（扩展 data_cache.py）

新增 2 张表：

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
    status TEXT NOT NULL,          -- pending/running/completed/failed
    progress REAL DEFAULT 0,       -- 0-100
    error TEXT,
    started_at TIMESTAMP,
    completed_at TIMESTAMP
);
```

#### 5.3.6 WebSocket 增量更新

**`backend/web/ws.py`** 新增广播函数：
```python
def broadcast_chanlun_update(code: str, level: str, increment: dict):
    """缠论增量更新推送"""
    broadcast({
        "type": "chanlun_update",
        "data": {
            "code": code,
            "level": level,
            "increment": increment,  # {new_zs: [...], updated_zs: [...], removed_zs: [...]}
        },
        "timestamp": datetime.now().isoformat(),
    })
```

**触发时机**：
- 实时 K 线推送（`broadcast_backtest_result` 同款机制）触发 `IncrementUpdater.update()`
- 增量结果广播到前端
- 前端 `ZhongshuPrimitive` 增量更新（只重画受影响的中枢）

#### 5.3.7 orval 自动生成前端 hook

修改 Pydantic schema 后运行 `pnpm run orval`，自动生成：
- `useAnalyzeApiChanlunAnalyzePost`（mutation）
- `useGetResultApiChanlunResultCodeGet`（query）
- `useGetZhongshuApiChanlunZhongshuCodeGet`（query，首屏轻量）
- `useGetBiApiChanlunBiCodeGet`（query）
- `useGetDuanApiChanlunDuanCodeGet`（query）
- `useGetStatusApiChanlunStatusCodeGet`（query，轮询）
- `useClearCacheApiChanlunCacheCodeDelete`（mutation）
- `useGetLevelsApiChanlunLevelsGet`（query）

### 5.4 中枢 Primitive 实现

#### 5.4.1 ZhongshuPrimitive（核心图元）

```typescript
// primitives/ZhongshuPrimitive.ts
import {
  type ISeriesPrimitive,
  type IPrimitivePaneView,
  type PrimitivePaneViewZOrder,
  type Time,
  type IChartApi,
  type ISeriesApi,
} from 'lightweight-charts';

export class ZhongshuPrimitive implements ISeriesPrimitive {
  private paneViews: ZhongshuPaneView[];
  private hitTestData: Map<string, { zs: Zhongshu; bounds: Rect }>;  // hitTest 用

  constructor(
    private series: ISeriesApi<SeriesType>,
    private zhongshuList: Zhongshu[],
    private theme: KLineTheme,
    private showSubLevel: boolean,  // Q4: 是否显示次级别
  ) {
    this.paneViews = [new ZhongshuPaneView(series, zhongshuList, theme, showSubLevel)];
    this.hitTestData = new Map();
  }

  update(zhongshuList: Zhongshu[], showSubLevel: boolean) {
    this.zhongshuList = zhongshuList;
    this.showSubLevel = showSubLevel;
    this.paneViews[0].update(zhongshuList, showSubLevel);
  }

  paneViews(): IPrimitivePaneView[] {
    return this.paneViews;
  }

  priceAxisPaneViews() {
    return [/* ZG/ZD 价格轴标签 */];
  }

  timeAxisPaneViews() {
    return [/* 中枢起止时间轴标签 */];
  }

  // v5.2: 点击命中测试
  hitTest(x: number, y: number): { zsId: string } | null {
    for (const [zsId, bounds] of this.hitTestData) {
      if (x >= bounds.x && x <= bounds.x + bounds.w &&
          y >= bounds.y && y <= bounds.y + bounds.h) {
        return { zsId };
      }
    }
    return null;
  }

  // zOrder: 画在 K 线之下
  zOrder(): PrimitivePaneViewZOrder {
    return 'bottom';
  }
}

class ZhongshuPaneView implements IPrimitivePaneView {
  private renderer = new ZhongshuRenderer();

  update(zhongshuList: Zhongshu[], showSubLevel: boolean) {
    this.renderer.update(zhongshuList, showSubLevel);
  }

  renderer(): IPrimitivePaneRenderer {
    return this.renderer;
  }
}

class ZhongshuRenderer implements IPrimitivePaneRenderer {
  private zsList: Zhongshu[] = [];
  private showSubLevel = false;

  update(zsList: Zhongshu[], showSubLevel: boolean) {
    this.zsList = zsList;
    this.showSubLevel = showSubLevel;
  }

  draw(target: CanvasRenderingTarget2D) {
    target.useBitmapCoordinateSpace((scope) => {
      const ctx = scope.context;
      for (const zs of this.zsList) {
        this.drawZhongshu(ctx, zs, scope);
        // 次级别嵌套
        if (this.showSubLevel && zs.sub_zs) {
          for (const subZs of zs.sub_zs) {
            this.drawZhongshu(ctx, subZs, scope, /* isSub= */ true);
          }
        }
      }
    });
  }

  private drawZhongshu(ctx, zs: Zhongshu, scope, isSub = false) {
    const series = this.series;
    const timeScale = series.chart().timeScale();
    
    // 时间 → X 坐标
    const x1 = timeScale.timeToCoordinate(zs.begin as Time) ?? 0;
    const x2 = timeScale.timeToCoordinate(zs.end as Time) ?? 0;
    
    // 价格 → Y 坐标
    const yZG = series.priceToCoordinate(zs.zg) ?? 0;
    const yZD = series.priceToCoordinate(zs.zd) ?? 0;
    const yGG = series.priceToCoordinate(zs.gg) ?? 0;
    const yDD = series.priceToCoordinate(zs.dd) ?? 0;
    
    const colors = this.theme.colors.zhongshu[zs.level];
    const alpha = isSub ? 0.5 : 1.0;  // 次级别半透明
    
    // 1. 外层（DD,GG）半透明矩形 + 虚线边框
    ctx.fillStyle = hexToRgba(colors.border, 0.05 * alpha);
    ctx.fillRect(x1, Math.min(yGG, yDD), x2 - x1, Math.abs(yDD - yGG));
    ctx.strokeStyle = hexToRgba(colors.border, 0.3 * alpha);
    ctx.setLineDash([4, 4]);
    ctx.strokeRect(x1, Math.min(yGG, yDD), x2 - x1, Math.abs(yDD - yGG));
    
    // 2. 内层（ZD,ZG）实色矩形 + 实线边框
    ctx.fillStyle = hexToRgba(colors.fill, alpha);
    ctx.fillRect(x1, Math.min(yZG, yZD), x2 - x1, Math.abs(yZD - yZG));
    ctx.strokeStyle = colors.border;
    ctx.lineWidth = zs.level === 'WEEK' ? 2 : zs.level === 'MONTH' ? 3 : 1;
    ctx.setLineDash([]);
    ctx.strokeRect(x1, Math.min(yZG, yZD), x2 - x1, Math.abs(yZD - yZG));
    
    // 3. 级别标签（左上角）
    ctx.fillStyle = colors.border;
    ctx.font = '11px Inter, sans-serif';
    ctx.fillText(`${zs.level}中枢 [${zs.segment_count}段]`, x1 + 4, Math.min(yZG, yZD) - 4);
    
    // 4. 记录 hitTest 边界
    this.hitTestData.set(zs.id, {
      x: x1, y: Math.min(yGG, yDD),
      w: x2 - x1, h: Math.abs(yDD - yGG),
    });
  }
}
```

#### 5.4.2 中枢点击交互（需 v5.2 hitTest）

```typescript
// core/ClickManager.ts
chart.subscribeClick((param) => {
  if (!param.point) return;
  
  // 1. 检查是否点击了中枢
  const hit = zhongshuPrimitive.hitTest(param.point.x, param.point.y);
  if (hit) {
    showZhongshuDetail(hit.zsId);
    return;
  }
  
  // 2. 检查是否点击了 marker
  const clickedMarker = markerManager.hitTest(param.point.x, param.point.y);
  if (clickedMarker) {
    clickedMarker.provider.onClick(param.time, clickedMarker.provider.id, clickedMarker.data);
    return;
  }
  
  // 3. 双击检测（日 K → 分时跳转，见 §7.1）
  handleDblClick(param);
});

function showZhongshuDetail(zsId: string) {
  const zs = zhongshuList.find(z => z.id === zsId);
  // 弹出详情浮窗
  eventBus.emit('showZhongshuDetail', {
    level: zs.level,
    begin: zs.begin,
    end: zs.end,
    zg: zs.zg, zd: zs.zd,
    gg: zs.gg, dd: zs.dd,
    segmentCount: zs.segment_count,
    biIn: zs.bi_in,
    biOut: zs.bi_out,
    type: zs.type,
    subZsCount: zs.sub_zs.length,
    isSure: zs.is_sure,
  });
}
```

**中枢详情浮窗内容**：
```
┌─────────────────────────────────────┐
│  5F 中枢 [7段·延伸]                 │
│  ─────────────────────────────────  │
│  区间: ZD 1680.00 / ZG 1695.00      │
│  波动: DD 1675.00 / GG 1700.00      │
│  时间: 2026-06-10 → 2026-06-17      │
│  进笔: #12 (上) 1682→1690           │
│  出笔: #19 (上) 1696→1705 (未确认)  │
│  子中枢: 2 个 [展开 ▼]              │
│  ─────────────────────────────────  │
│  [查看完整走势]  [定位到起止]  [关闭]│
└─────────────────────────────────────┘
```

### 5.5 本级别 + 次级别嵌套显示（Q4=B）

- **本级别中枢**：实色矩形（`alpha=1.0`）+ 完整边框 + 级别标签
- **次级别中枢**（`sub_zs_lst`）：半透明小矩形（`alpha=0.5`）+ 细边框，嵌套绘制
- 嵌套层级过深（>2 层）时折叠，点击 "子中枢: N 个 [展开]" 展开
- UI 开关："显示次级别" checkbox（默认开）

### 5.6 延伸/扩展/升级可视化

| 类型 | 可视化 | 说明 |
|---|---|---|
| `normal` | 标准双层矩形 | 3 段重叠形成 |
| `extended` | 矩形延长，标签显示 `[7段·延伸]` | 同色，仅时间延长 |
| `expanded` | 边框加粗 1.5x + 填充色加深 | 级别升高包含旧中枢 |
| `upgraded` | 颜色切换到上一级配色 + 边框加粗 2x | 9 段延伸升级，标签 `[9段·升级]` |

### 5.7 增量更新与历史回放

**增量更新**（实时 K 线）：
1. WebSocket 收到 `chanlun_update` 消息
2. 解析 `increment: {new_zs, updated_zs, removed_zs}`
3. `ZhongshuPrimitive.update()` 只重画受影响的中枢
4. 未受影响的中枢保持原状（性能优化）

**历史回放**（时间轴拖动）：
- 用户拖动时间轴时，`subscribeVisibleLogicalRangeChange` 触发
- 过滤：只显示 `end_logical < currentLogicalRange.from` 的已确定中枢
- 最后一个中枢（`is_sure=false`）实时显示/隐藏，提示"未确认"

### 5.8 缠论元素叠加（可选，笔/线段绘制）

除中枢外，可选叠加：
- **笔（Bi）**：用 LineSeries 画顶底分型连线，颜色按方向（上红下绿）
- **线段（Duan）**：更粗的 LineSeries
- **走势（ZouShi）**：标注走势起止点

UI 开关：在"中枢面板"提供 checkbox：
- [x] 显示中枢（默认）
- [ ] 显示次级别中枢
- [ ] 显示笔
- [ ] 显示线段
- [ ] 显示走势

---

## 6. 模块 C：领域叠加交互

### 6.1 交易记录叠加

#### 6.1.1 视觉设计

```
          ▲ 买 100    ← 买入箭头（红，belowBar）
    ╔════════════════╗ ← 持仓色块（多头绿 rgba(38,166,154,0.08)）
    ║   K K K K K K  ║
    ╚════════════════╝
                    ▼ 卖 100  ← 卖出箭头（绿，aboveBar）
```

#### 6.1.2 实现

**买卖点箭头**（通过 MarkerManager）：
```typescript
// overlays/TradeMarkerProvider.ts
class TradeMarkerProvider implements MarkerProvider {
  id = 'trade';
  priority = 10;
  
  getMarkers(): SeriesMarker[] {
    return this.trades.map(t => ({
      time: t.time_key as Time,
      position: t.direction === 'buy' ? 'belowBar' : 'aboveBar',
      color: t.direction === 'buy' ? '#ef5350' : '#26a69a',  // A股红买绿卖
      shape: t.direction === 'buy' ? 'arrowUp' : 'arrowDown',
      text: `${t.direction === 'buy' ? '买' : '卖'} ${formatShares(t.shares)}`,
    }));
  }
  
  onClick(time: Time, _: string, trade: TradeRecord) {
    eventBus.emit('showTradeDetail', trade);
  }
}
```

**持仓色块**（PositionBandPrimitive）：
```typescript
// primitives/PositionBandPrimitive.ts
class PositionBandPrimitive implements ISeriesPrimitive {
  constructor(
    private series: ISeriesApi,
    private positions: Position[],  // {code, entryTime, exitTime, direction}
  ) {}
  
  // 画在 K 线背景层
  zOrder() { return 'bottom'; }
  
  draw(ctx, scope) {
    for (const pos of this.positions) {
      const x1 = this.series.chart().timeScale().timeToCoordinate(pos.entryTime);
      const x2 = pos.exitTime 
        ? this.series.chart().timeScale().timeToCoordinate(pos.exitTime)
        : scope.bitmapSize.width;  // 未平仓到右边界
      const color = pos.direction === 'long' 
        ? 'rgba(38,166,154,0.08)'   // 多头绿
        : 'rgba(239,83,80,0.08)';    // 空头红
      ctx.fillStyle = color;
      ctx.fillRect(x1, 0, x2 - x1, scope.bitmapSize.height);
    }
  }
}
```

**点击下钻**：
- 点击箭头 → 弹窗显示：时间/价格/数量/方向/盈亏/持仓时长/关联策略
- 点击色块 → 弹窗显示：该次持仓完整信息（入场→出场 + 最大盈利/最大回撤）

### 6.2 事件/因子信号叠加（12 类，修复 B3/B5/B6）

#### 6.2.1 现有 12 类 marker 保留

| feature_id | shape | position | 颜色 | 文本 |
|---|---|---|---|---|
| `ma_cross` | arrowUp/Down | below/aboveBar | 红/绿 | 金叉/死叉 |
| `ma_align` | circle | below/aboveBar | 红/绿 | 多头/空头排列 |
| `volume_spike` | square | aboveBar | 1.5x黄/2x橙/3x红/5x深红 | 放量Nx |
| `consecutive` | square | below/aboveBar | 红/绿 | 子类型原文 |
| `gap` | arrowUp/Down | above/belowBar | 红/绿 | 跳空向上/向下 |
| `rsi_extreme` | circle | below/aboveBar | 红/绿 | RSI超卖/超买 |
| `macd_cross` | arrowUp/Down | below/aboveBar | 红/绿 | MACD金叉/死叉 |
| `kdj_cross` | arrowUp/Down | below/aboveBar | 红/绿 | KDJ金叉/死叉 |
| `limit_move` | square | aboveBar | 红/绿 | 涨停/跌停 |
| `boll_break` | arrowUp/Down | above/belowBar | 红/绿 | 上轨/下轨突破 |
| `ma_penetrate_3` | circle | inBar | 灰 | 一阳穿三线 |
| `breakout_high` | circle | inBar | 灰 | 突破N日新高 |

#### 6.2.2 修复 B6：迁移到 createSeriesMarkers

所有 markers 通过 `MarkerManager`（内部用 `createSeriesMarkers`）管理，不再用 `series.setMarkers()`。

#### 6.2.3 修复 B5：实时信号自动追加

```typescript
// hooks/useEventMarkers.ts
useSignalAlertListener({
  onAlert: (alert) => {
    // 不再只入 alertQueue，直接追加到 markers
    useEventStore.getState().appendEvent(alert);  // appendEvent 内部转 marker
    notify.info(`新信号: ${alert.feature_id} @ ${alert.code}`);
  },
});
```

#### 6.2.4 修复 B3：onLocateKLine 真实定位

```typescript
// KLineView.tsx
const { renderDialog, open: traceOpen } = useEventTraceDialog({
  onLocateKLine: (timeKey) => {
    // 实现：滚动时间轴到 timeKey
    const chart = chartRef.current?.getChart();
    if (!chart) return;
    const timeScale = chart.timeScale();
    const coordinate = timeScale.timeToCoordinate(timeKey as Time);
    if (coordinate !== null) {
      const visibleRange = timeScale.getVisibleLogicalRange();
      const currentCenter = (visibleRange.from + visibleRange.to) / 2;
      const targetLogical = timeScale.coordinateToLogical(coordinate);
      if (targetLogical !== null) {
        const offset = currentCenter - targetLogical;
        timeScale.setVisibleLogicalRange({
          from: visibleRange.from + offset,
          to: visibleRange.to + offset,
        });
      }
    }
    // 高亮该 K 线 2 秒
    highlightKLine(timeKey, 2000);
  },
});
```

#### 6.2.5 点击 marker 触发追溯

```typescript
// overlays/EventMarkerProvider.ts
class EventMarkerProvider implements MarkerProvider {
  id = 'event';
  priority = 20;
  
  onClick(time: Time, _: string, event: FactorEvent) {
    // 触发事件追溯弹窗
    useEventStore.getState().focusEvent(event);
  }
}
```

### 6.3 新闻/公告叠加（信息地雷，Q8=B）

#### 6.3.1 视觉设计

```
    K K K K K 📰×3 K K K K K    ← K 线下方新闻图标（橙色，带计数）
```

- 图标：📰 或小红旗，橙色 `#ffb74d`
- 同日多条聚类：图标上显示数字（×3）
- 悬停：显示标题列表浮窗
- 点击：弹出新闻详情浮窗（不跳转独立面板，Q8=B）

#### 6.3.2 实现

**NewsIconPrimitive**（自定义图标，不用 marker）：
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

**悬停标题列表浮窗**：
```typescript
chart.subscribeCrosshairMove((param) => {
  const hit = newsIconPrimitive.hitTest(param.point.x, param.point.y);
  if (hit) {
    showNewsTooltip(hit.news);  // 显示标题列表
  } else {
    hideNewsTooltip();
  }
});
```

**点击详情浮窗**：
```typescript
chart.subscribeClick((param) => {
  const hit = newsIconPrimitive.hitTest(param.point.x, param.point.y);
  if (hit) {
    showNewsDetailDialog(hit.news[0]);  // 点击第一条，浮窗内可切换
  }
});
```

**新闻详情浮窗内容**：
```
┌──────────────────────────────────────────┐
│  📰 贵州茅台: 3 条相关新闻               │
│  ──────────────────────────────────────  │
│  [1] 茅台发布2026年中报，净利润同比增长15% │
│      来源：上交所公告 · 2026-06-17 18:30  │
│  [2] 茅台获机构调研，关注新品进展          │
│      来源：证券时报 · 2026-06-17 14:20    │
│  [3] 白酒板块走强，茅台领涨                │
│      来源：财联社 · 2026-06-17 10:15      │
│  ──────────────────────────────────────  │
│  [查看原文]  [关闭]                       │
└──────────────────────────────────────────┘
```

#### 6.3.3 后端 API（待接入）

当前 `Announcement` 类型已定义但无 API。本期前端先做 Primitive + 浮窗，后端 API 后续补：
- `GET /api/announcement/{code}` — 获取个股公告/新闻列表
- `GET /api/announcement/{code}/by_date?date=` — 按日期查询
- 数据源：富途公司公告 API + 第三方新闻聚合（后续）

### 6.4 笔记叠加（双向联动，修复 B2）

#### 6.4.1 修复 B2：NotePanel 创建时传 time_key

```typescript
// features/note/NotePanel.tsx
const handleCreate = () => {
  const newNote = noteStorage.saveNote({
    stock_code: currentStock,
    title: '新建笔记',
    content: '',
    time_key: formatYYYYMMDD(currentDate),  // ← 修复：传入当前 K 线日期
    show_on_chart: true,                      // ← 默认显示
    chart_marker: { color: '#9333ea', position: 'aboveBar', shape: 'circle' },
  });
  addNote(newNote);
  setSelectedNoteId(newNote.id);
};
```

**UI 增强**：NotePanel 增加"K 线日期"选择器（默认当前主图可见最后一根 K 线日期）。

#### 6.4.2 双向联动

**K 线 → 笔记列表**（点击 K 线笔记标记定位）：
```typescript
// overlays/NoteMarkerProvider.ts
class NoteMarkerProvider implements MarkerProvider {
  id = 'note';
  priority = 30;
  
  getMarkers() {
    return this.notes
      .filter(n => n.show_on_chart !== false && n.time_key)
      .map(n => ({
        time: n.time_key as Time,
        position: n.chart_marker?.position ?? 'aboveBar',
        color: n.chart_marker?.color ?? '#9333ea',
        shape: n.chart_marker?.shape ?? 'circle',
        text: '📝',
      }));
  }
  
  onClick(time: Time, _: string, _: unknown) {
    // 定位到笔记面板对应条目（高亮 + 滚动）
    const note = this.notes.find(n => n.time_key === time);
    if (note) {
      useNoteStore.getState().selectNote(note.id);  // 高亮
      // 滚动到该笔记条目
      document.getElementById(`note-${note.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }
}
```

**笔记列表 → K 线**（点击笔记条目跳转 K 线）：
```typescript
// features/note/NotePanel.tsx
const handleNoteClick = (note: Note) => {
  useNoteStore.getState().setSelectedNoteId(note.id);
  if (note.time_key && note.stock_code === currentStock) {
    // 同股：跳转 K 线到该日期
    scrollToKLineDate(note.time_key);
  } else if (note.stock_code !== currentStock) {
    // 跨股：切换股票后跳转
    useStockStore.getState().setCurrentStock(note.stock_code);
    setTimeout(() => scrollToKLineDate(note.time_key), 500);  // 等 K 线加载
  }
};

function scrollToKLineDate(date: string) {
  const chart = chartRef.current?.getChart();
  const timeScale = chart.timeScale();
  const coord = timeScale.timeToCoordinate(date as Time);
  if (coord !== null) {
    const range = timeScale.getVisibleLogicalRange();
    const logical = timeScale.coordinateToLogical(coord);
    const offset = (range.from + range.to) / 2 - logical;
    timeScale.setVisibleLogicalRange({
      from: range.from + offset,
      to: range.to + offset,
    });
  }
  highlightKLine(date, 2000);
}
```

### 6.5 策略回测叠加

#### 6.5.1 三层叠加

```
Pane N+1: 策略净值曲线（归一化，独立 pane）
        ════════════════════════
Pane 0:  主图 K 线
        ╔════════════════╗ ← 持仓色块（背景）
        ║ K K ▲ K K K ▼ K║ ← 信号箭头
        ╚════════════════╝
```

#### 6.5.2 实现

**信号箭头**（通过 MarkerManager）：
```typescript
// overlays/StrategyMarkerProvider.ts
class StrategyMarkerProvider implements MarkerProvider {
  id = 'strategy';
  priority = 15;
  
  getMarkers() {
    return this.signals.map(s => ({
      time: s.time as Time,
      position: s.action === 'buy' ? 'belowBar' : 'aboveBar',
      color: s.action === 'buy' ? '#ef5350' : '#26a69a',
      shape: s.action === 'buy' ? 'arrowUp' : 'arrowDown',
      text: `${s.strategy_name}:${s.action}`,
    }));
  }
  
  onClick(time, _, signal) {
    showSignalDetail(signal);  // 显示该信号对应的策略参数 + 当时因子值
  }
}
```

**持仓色块**（复用 PositionBandPrimitive）：
```typescript
const strategyPositions = signalsToPositions(signals);  // 信号转持仓区间
const positionPrimitive = new PositionBandPrimitive(mainSeries, strategyPositions);
mainSeries.attachPrimitive(positionPrimitive);
```

**净值曲线（独立 pane）**：
```typescript
// core/NetValueManager.ts
class NetValueManager {
  attach(chart: IChartApi, paneIndex: number) {
    this.netValueSeries = chart.addSeries(LineSeries, {
      color: '#9b7dff',
      lineWidth: 2,
      priceScaleId: 'netvalue',
      lastValueVisible: true,
    }, paneIndex);
    chart.priceScale('netvalue').applyOptions({
      scaleMargins: { top: 0.1, bottom: 0.1 },
    });
  }
  
  setData(equityCurve: EquityCurvePoint[]) {
    // 归一化到 100 基准
    const base = equityCurve[0]?.equity ?? 1;
    const data = equityCurve.map(p => ({
      time: p.time as Time,
      value: (p.equity / base) * 100,
    }));
    this.netValueSeries.setData(data);
  }
}
```

**关键约束**：
- 净值曲线**必须独立 pane**，不可叠加主图（量纲不同会压缩价格可视范围）
- 归一化到 100 基准，便于多策略对比
- paneIndex 动态分配（在指标 pane 之后）

#### 6.5.3 回测参数浮窗

点击信号箭头 → 显示：
```
┌──────────────────────────────────────┐
│  MA 交叉策略 · 买入信号              │
│  ──────────────────────────────────  │
│  时间: 2026-06-15                    │
│  价格: 1685.00                       │
│  信号: MA5 上穿 MA10                 │
│  当时因子值:                         │
│    MA5: 1682.30  MA10: 1680.50       │
│    MACD: 12.5/11.8/0.7               │
│  策略参数: fast=5, slow=10, ma_type=EMA │
│  ──────────────────────────────────  │
│  [查看完整回测]  [关闭]              │
└──────────────────────────────────────┘
```

### 6.6 多股票叠加（Q9=B 5只, Q10=A 归一化, Q11=A 切换主图）

#### 6.6.1 修复 B4：启用归一化模式

```typescript
// overlays/StockOverlayManager.ts
class StockOverlayManager {
  private overlaySeries = new Map<string, ISeriesApi>();
  
  update(overlayStocks: OverlayStockState[], mainStockData: KLineDataPoint[], theme: KLineTheme) {
    // 清理已移除的
    for (const [code, series] of this.overlaySeries) {
      if (!overlayStocks.find(s => s.code === code)) {
        this.chart.removeSeries(series);
        this.overlaySeries.delete(code);
      }
    }
    
    // 限制最多 5 只（Q9=B）
    const visibleStocks = overlayStocks.slice(0, 5);
    
    // 更新或创建
    visibleStocks.forEach((stock, idx) => {
      let series = this.overlaySeries.get(stock.code);
      if (!series) {
        series = this.chart.addSeries(LineSeries, {
          color: theme.colors.overlayPalette[idx % 5],
          lineWidth: 2,
          priceScaleId: 'overlay',
          lastValueVisible: true,
          crosshairMarkerVisible: true,
        }, 0);  // 主 pane
        (series as any).__seriesId = stock.code;
        this.overlaySeries.set(stock.code, series);
      }
      
      // 归一化（Q10=A，修复 B4）
      const data = stock.klineData;
      const basePrice = data[0]?.close ?? 1;  // 基准日 = 可见范围第一根
      const normalizedData = data.map(p => ({
        time: p.time as Time,
        value: ((p.close - basePrice) / basePrice) * 100,  // 百分比
      }));
      series.setData(normalizedData);
    });
  }
}
```

#### 6.6.2 chip 交互（Q11=A 切换主图）

```typescript
// components/OverlayStockChip.tsx
function OverlayStockChip({ stock, isMain }) {
  const handleClick = () => {
    if (isMain) return;  // 主图股不可点击
    // 切换为 主图：当前主图股加入叠加，点击股变主图
    const currentMain = useStockStore.getState().currentStock;
    const currentMainInfo = useStockStore.getState().currentStockInfo;
    
    // 当前主图加入叠加
    useStockStore.getState().addOverlayStock({
      code: currentMain,
      name: currentMainInfo?.name,
      color: getNextPaletteColor(),
      mode: 'normalized',
      visible: true,
    });
    
    // 移除被点击股的叠加
    useStockStore.getState().removeOverlayStock(stock.code);
    
    // 切换主图
    useStockStore.getState().setCurrentStock(stock.code);
  };
  
  return (
    <Chip
      label={stock.name}
      color={stock.color}
      onClick={handleClick}
      onDelete={() => useStockStore.getState().removeOverlayStock(stock.code)}
      deleteIcon={<CloseIcon />}
    />
  );
}
```

#### 6.6.3 性能保护

- 最大 5 只（颜色板 5 色循环：橙/紫/青/粉/青绿）
- 5 只并发请求，`Promise.all` + loading 态
- 每只股票独立 React Query（staleTime 60s）
- 超过 5 只时 toast 提示"最多叠加 5 只，请先移除其他"

#### 6.6.4 hover 高亮

```typescript
// 鼠标 hover 叠加线时，该线加粗 + 其他线变淡
chart.subscribeCrosshairMove((param) => {
  if (!param.point) return;
  for (const [code, series] of this.overlaySeries) {
    const data = param.seriesData.get(series);
    if (data) {
      // hover 中的线
      series.applyOptions({ lineWidth: 3 });
    } else {
      series.applyOptions({ lineWidth: 1, color: fadeColor(originalColor, 0.3) });
    }
  }
});
```

---

## 7. 模块 D：周期与导航

### 7.1 日 K → 分时跳转（Q12=A，用 1 分钟数据填充分时面板）

#### 7.1.1 双击跳转

```typescript
// core/ClickManager.ts
let lastClickTime = 0;
let lastClickTimeKey: string | null = null;

chart.subscribeClick((param) => {
  if (!param.time) return;
  const now = Date.now();
  const timeKey = param.time.toString();
  
  // 双击检测：500ms 内同一 K 线
  if (now - lastClickTime < 500 && timeKey === lastClickTimeKey) {
    handleDblClickToTimeshare(param.time);
    lastClickTime = 0;
    return;
  }
  lastClickTime = now;
  lastClickTimeKey = timeKey;
});

function handleDblClickToTimeshare(date: Time) {
  const period = useStockStore.getState().currentPeriod;
  if (period !== 'day') return;  // 仅日 K 支持双击跳分时
  
  // 切换到分时模式（Q12: 用 1 分钟数据填充）
  useStockStore.getState().setChartType('timeshare');
  useStockStore.getState().setCurrentPeriod('1m');
  
  // 等待数据加载后，滚动到该日期
  setTimeout(() => {
    scrollToKLineDate(date.toString());
  }, 500);
}
```

#### 7.1.2 TimeShareAdapter 改造（修复死代码 D3）

```typescript
// adapters/TimeShareAdapter.ts
class TimeShareAdapter implements ChartTypeAdapter {
  // 分时数据未接入，用 K_1M 数据填充（Q12）
  transform(data: KLineDataPoint[]): TimeSharePoint[] {
    // 过滤当日数据（按用户选中的日期）
    const targetDate = useStockStore.getState().timeshareDate;  // 新增 state
    const dayData = data.filter(p => 
      formatDate(p.time) === targetDate
    );
    
    return dayData.map(p => ({
      time: p.time as Time,
      value: p.close,
    }));
  }
  
  createSeries(chart: IChartApi, data: TimeSharePoint[]) {
    const series = chart.addSeries(AreaSeries, {
      lineColor: '#2196f3',
      topColor: 'rgba(33,150,243,0.3)',
      bottomColor: 'rgba(33,150,243,0.0)',
      lineWidth: 2,
    });
    series.setData(data);
    return series;
  }
  
  // 分时图特殊配置
  chartOptionsOverrides = {
    timeScale: {
      timeVisible: true,
      secondsVisible: false,
      // 限制可见范围为交易时段
    },
  };
}
```

#### 7.1.3 分时面板交易时段过滤（修复 U8）

```typescript
// markets/AShareConfig.ts
tradingHours: [
  { start: '09:30', end: '11:30' },
  { start: '13:00', end: '15:00' },
],

// HKStockConfig.ts
tradingHours: [
  { start: '09:30', end: '12:00' },
  { start: '13:00', end: '16:00' },
],

// 分时数据过滤
function filterByTradingHours(data: TimeSharePoint[], hours: TradingHours[]): TimeSharePoint[] {
  return data.filter(p => {
    const time = formatHHMM(p.time);
    return hours.some(h => time >= h.start && time <= h.end);
  });
}
```

### 7.2 日 K → 分钟线降级

```typescript
// 右键菜单
const contextMenu = (
  <Menu open={open}>
    <MenuItem onClick={() => downgradePeriod('1m')}>降级到 1 分钟</MenuItem>
    <MenuItem onClick={() => downgradePeriod('5m')}>降级到 5 分钟</MenuItem>
    <MenuItem onClick={() => downgradePeriod('15m')}>降级到 15 分钟</MenuItem>
    <MenuItem onClick={() => downgradePeriod('30m')}>降级到 30 分钟</MenuItem>
    <MenuItem onClick={() => downgradePeriod('60m')}>降级到 60 分钟</MenuItem>
  </Menu>
);

function downgradePeriod(targetPeriod: KLinePeriod) {
  const stock = useStockStore.getState();
  const visibleRange = chart.timeScale().getVisibleRange();
  const centerTime = visibleRange?.from;  // 保持可见范围中心
  
  stock.setCurrentPeriod(targetPeriod);
  // currentKlineType 自动同步（见 7.3）
  
  // 等数据加载后，滚动到原中心时间
  setTimeout(() => {
    if (centerTime) {
      const coord = chart.timeScale().timeToCoordinate(centerTime);
      // ... 滚动逻辑
    }
  }, 500);
}
```

### 7.3 currentKlineType 同步修复（修复 B1）

```typescript
// stores/useStockStore.ts（重构后）
const PERIOD_TO_KLINETYPE: Record<KLinePeriod, KlineType> = {
  '1m': 'K_1M', '3m': 'K_3M', '5m': 'K_5M', '10m': 'K_10M',
  '15m': 'K_15M', '30m': 'K_30M', '60m': 'K_60M', '120m': 'K_120M',
  'day': 'K_DAY', 'week': 'K_WEEK', 'month': 'K_MON',
  'quarter': 'K_QUARTER', 'year': 'K_YEAR',
};

setCurrentPeriod: (period) => set((state) => {
  const klineType = PERIOD_TO_KLINETYPE[period];
  return {
    currentPeriod: period,
    currentKlineType: klineType,  // ← 同步更新（修复 B1）
  };
}, 'setCurrentPeriod'),
```

**影响**：事件系统（`useEventMarkers`）、FactorSummaryPanel 等所有读取 `currentKlineType` 的地方自动跟随 `currentPeriod`，不再永远查 `K_DAY`。

### 7.4 多周期同列（Q13=B，预留接口）

本期不实现，但架构层预留：

#### 7.4.1 抽象接口

```typescript
// types/multiChart.ts
export interface ChartInstance {
  chart: IChartApi;
  getCode(): string;
  getPeriod(): KLinePeriod;
  scrollToTime(time: Time): void;
  setCrosshair(time: Time, price: number): void;
  destroy(): void;
}

export interface MultiChartContainer {
  instances: ChartInstance[];
  syncCrosshair(source: ChartInstance, time: Time, price: number): void;
  syncVisibleRange(source: ChartInstance, range: LogicalRange): void;
  addInstance(config: ChartConfig): ChartInstance;
  removeInstance(code: string): void;
}
```

#### 7.4.2 预留挂载点

```typescript
// KLineView.tsx
const [multiPeriodMode, setMultiPeriodMode] = useState(false);  // 本期永远 false
const periods: KLinePeriod[] = multiPeriodMode ? ['day', 'week', 'month'] : [currentPeriod];

return (
  <Box>
    {multiPeriodMode ? (
      <MultiChartContainer periods={periods} onSync={...} />
    ) : (
      <SingleChartContainer period={currentPeriod} />
    )}
    {/* 预留切换按钮，本期隐藏 */}
    {/* <Button onClick={() => setMultiPeriodMode(!multiPeriodMode)}>多周期同列</Button> */}
  </Box>
);
```

#### 7.4.3 同步工具函数（实现并单测，但不接入 UI）

```typescript
// utils/chartSync.ts
export function syncCrosshair(source: IChartApi, target: IChartApi) {
  source.subscribeCrosshairMove((param) => {
    if (!param.time || !param.point) {
      target.clearCrosshairPosition();
      return;
    }
    // 找到 target 中对应的 series
    const targetSeries = /* ... */;
    if (targetSeries) {
      const price = param.seriesData.get(/* source main series */)?.close;
      if (price) {
        target.setCrosshairPosition(price, param.time, targetSeries);
      }
    }
  });
}

export function syncVisibleRange(source: IChartApi, target: IChartApi) {
  let isSyncing = false;  // 防止递归
  source.timeScale().subscribeVisibleLogicalRangeChange((range) => {
    if (isSyncing || !range) return;
    isSyncing = true;
    target.timeScale().setVisibleLogicalRange(range);
    isSyncing = false;
  });
}
```

后续迭代只需启用 `multiPeriodMode` 开关即可接入。

---

## 8. 模块 E：架构重构

### 8.1 KLineChart.tsx 拆分（见 §3.2）

### 8.2 createSeriesMarkers 迁移（修复 B6，见 §3.3 MarkerManager）

### 8.3 死代码清理（修复 B10）

| 死代码 | 处理方案 | 文件 |
|---|---|---|
| `PaneManager.ts` (227 行) | **删除** — KLineChart 直接用 LWC v5 原生 `chart.addPane()/removePane()/panes()[i].setStretchFactor()` | `core/PaneManager.ts` |
| `IndicatorRenderer.ts` (121 行) | **删除** — 逻辑已 inline 到 `IndicatorPaneManager` | `core/IndicatorRenderer.ts` |
| `TimeShareDataProvider.ts` (123 行) | **改造为 1 分钟数据 Provider**（Q12，分时数据未接入用 K_1M 填充）| `timeshare/TimeShareDataProvider.ts` |
| `TradeMarkers.tsx` (417 行) | **评估复用**为"标记管理面板"（在 RightPanel 显示所有 marker 列表，可筛选/点击定位） | `components/TradeMarkers.tsx` |
| `useStatsOverlayStore` | **接入或删除**：若有 StatsPanel 计划则接入 `setOverlayData`，否则删除 KLineChart 中的 3 个相关 useEffect | `stores/useStatsOverlayStore.ts` + `KLineChart.tsx:739-863` |

### 8.4 状态 store 重组（修复 A4）

**当前**：`useStockStore` 169 行，管 6 个不相关领域。

**重组后**：

| 新 Store | 职责 | 持久化 |
|---|---|---|
| `useCurrentStockStore` | currentStock / currentStockInfo / currentPeriod / currentKlineType / chartType | ✅ |
| `useWatchlistStore` | watchlist 自选股 | ✅ |
| `useOverlayStockStore` | overlayStocks（多股票叠加）+ mode + 最大 5 只限制 | ❌ |
| `useChanlunStore` | 中枢数据 / 当前分析级别 / 显示开关（本级别/次级别/笔/线段/走势） | ❌ |
| `useThemeStore` | 主题模式 / 涨跌色方案 | ✅ |
| `useNoteStore` | 笔记（保持不变） | ✅ |
| `useEventStore` | 事件（保持不变） | ❌ |
| `useIndicatorStore` | 指标（保持不变，但删除死代码 subPanelHeights） | ❌ |

**迁移策略**：渐进式，先创建新 store，逐步迁移消费者，最后删除 `useStockStore`。

### 8.5 颜色硬编码集中化（修复 A3）

所有颜色统一从 `useThemeStore` 读取：
- `CandlestickAdapter` → 读 `theme.colors.up/down`（修复 B9，HK/US 自动反色）
- `DEFAULT_KLINE_CONFIG` → 合并到 theme
- `useIndicatorCalculation` 颜色板 → 移到 theme
- `AShareConfig/HKStockConfig/USStockConfig` colors → 合并到 theme（按 colorScheme 切换）
- `OVERLAY_COLOR_PALETTE` → 移到 `theme.colors.overlayPalette`

---

## 9. P0 Bug 修复清单（10 项）

| # | Bug | 修复方案 | 文件:行号 | 难度 |
|---|---|---|---|---|
| B1 | `currentKlineType` 永远 K_DAY | `setCurrentPeriod` 内同步 `setCurrentKlineType`，维护 `PERIOD_TO_KLINETYPE` 映射表 | `useStockStore.ts:80` | 🟢 低 |
| B2 | 笔记 `time_key` 缺失 | `NotePanel.handleCreate` 传 `time_key`（当前 K 线日期）+ `show_on_chart: true` + `chart_marker`；UI 加日期选择器 | `NotePanel.tsx:118` | 🟢 低 |
| B3 | `onLocateKLine` 仅 console.log | 实现 `chart.timeScale().setVisibleLogicalRange` 滚动到目标时间 + 高亮 K 线 2 秒 | `KLineView.tsx:127` | 🟡 中 |
| B4 | `OverlayMode` 死代码 | 启用 `normalized` 模式，实现百分比归一化算法（基准日 = 可见范围第一根）| `KLineView.tsx:287` | 🟡 中 |
| B5 | 实时信号不追加 markers | `useSignalAlertListener` 的 `onAlert` 直接调 `appendEvent`（不仅入 alertQueue） | `useEventMarkers.ts:135` | 🟢 低 |
| B6 | `setMarkers` 已废弃 | 全项目替换为 `createSeriesMarkers`，通过 `MarkerManager` 统一管理 | `KLineChart.tsx:619` | 🟡 中 |
| B7 | `key` 强刷 chart | 移除 `key={independentResults...}`，改用 `IndicatorPaneManager` 增量更新（diff activeIds vs existingIds） | `KLineView.tsx:444` | 🔴 高 |
| B8 | 指标颜色不生效 | `IndicatorPopover` 颜色写入 `useIndicatorStore.params[id].color`，`useIndicatorCalculation` 读取该字段（覆盖默认色板） | `IndicatorPopover.tsx:320` + `useIndicatorCalculation.ts` | 🟡 中 |
| B9 | HK/US 颜色未反色 | `CandlestickAdapter` 读 `useThemeStore` 的 `colorScheme`，按市场自动切换 up/down | `CandlestickAdapter.ts` | 🟢 低 |
| B10 | 5 处死代码 | 见 §8.3 | 多文件 | 🟡 中 |

---

## 10. 实施路线图

### Phase 1：基础修复（1-2 周）
- 修复 10 个 P0 Bug（B1-B10）
- 清理 5 处死代码（§8.3）
- 主题与颜色集中管理（§3.4）
- store 重组（§8.4）

**交付物**：稳定的地基，无功能性 Bug，可在此基础上构建新功能。

### Phase 2：十字光标重做（1 周）
- 磁吸模式（§4.1）
- 顶部 OHLC 状态栏（§4.2）
- 浮动 tooltip 双模式（§4.3）
- CrosshairLabels 智能避让（§4.4）
- 涨跌停标识（§4.6）

**交付物**：专业级十字光标体验。

### Phase 3：后端缠论引擎（2-3 周）
- 笔/线段/走势/中枢递归计算（§5.1, §5.3.2）
- FastAPI Router 8 端点（§5.3.4）
- 数据库表（§5.3.5）
- WebSocket 增量更新（§5.3.6）
- orval 生成前端 hook

**交付物**：可用的中枢数据 API，前端可通过 hook 获取。

### Phase 4：中枢 Primitive（1-2 周）
- `ZhongshuPrimitive` 实现（§5.4.1）
- 双层矩形 + 级别颜色（§5.4.1）
- 本/次级别嵌套（§5.5）
- 延伸/扩展/升级可视化（§5.6）
- 增量更新与历史回放（§5.7）
- 点击交互（§5.4.2，需 v5.2 hitTest）

**交付物**：★核心特色——K 线中枢定位可视化。

### Phase 5：领域叠加（2-3 周，可并行）
- 6.1 交易记录（箭头+色块+下钻）
- 6.2 事件/因子信号（迁移+实时追加+点击追溯）
- 6.3 新闻/公告（信息地雷+聚类+详情浮窗）
- 6.4 笔记（双向联动）
- 6.5 策略回测（信号+净值独立 pane+持仓色块）
- 6.6 多股票（归一化+5只上限+切换主图）

**交付物**：6 大领域统一叠加层，全部可点击交互。

### Phase 6：周期导航（1 周）
- 双击日 K 跳分时（§7.1，用 K_1M 填充分时面板）
- 右键降级到分钟线（§7.2）
- 多周期同列接口预留（§7.4）

**交付物**：流畅的周期导航体验 + 多周期同列扩展点。

### 总工期：8-12 周（可并行压缩到 6-8 周）

---

## 11. 风险与注意事项

### 11.1 LWC v5 特定坑

| 坑 | 应对 |
|---|---|
| **Markers API 迁移**：v5 移除 `series.setMarkers()` | 必须用 `createSeriesMarkers`（§3.3 MarkerManager 已封装） |
| **Multi-pane 无比例分配**：只能 `setHeight(px)` 绝对像素 | 自行监听容器 resize 重算各 pane 像素 |
| **pane 自动删除**：最后 series 移除后 pane 消失 | 若需空 pane 占位，放一个透明 series |
| **priceScale 宽度不可控** | 多 pane 时右侧轴宽度可能不一致，接受现状 |
| **`setData()` 可见范围跳变** | 增量加载配合 `setVisibleLogicalRange` 锁定 |
| **无内置 tooltip/legend** | 全部自建 HTML（§4.2/§4.3） |
| **CommonJS 不支持** | Vite 默认 ESM，无影响 |
| **hitTest 需 v5.2+** | 中枢/marker 点击交互需确认 `package.json` 中 `lightweight-charts` 版本 ≥ 5.2 |
| **attribution logo** | v4.2+ 默认显示 TV logo，商用需注意许可 |

### 11.2 缠论走势级别的复杂性风险

| 风险 | 应对 |
|---|---|
| **递归计算性能**：走势级别递归计算量大 | 后端缓存 + 增量更新（§5.3.2 IncrementUpdater），首次计算后台异步 |
| **实时增量正确性**：最后几笔/中枢可能变化 | `is_sure` 字段标记，UI 显示"未确认"提示 |
| **级别混淆**：走势级别 vs K 线图级别 | UI 明确标注"走势级别（递归）"，文档说明（§5.1） |
| **中枢动态变化**：延伸/升级时历史中枢可能消失 | 增量更新只追加/修改，不删除已确定的中枢（`is_sure=true`） |
| **嵌套绘制视觉混乱** | 默认只显示本级别 + 次级别（2 层），更深层折叠（§5.5） |

### 11.3 A 股本土化坑

| 坑 | 应对 |
|---|---|
| **红涨绿跌一致性** | 全局从 `useThemeStore` 读取，蜡烛/成交量/涨跌幅/标记颜色统一 |
| **复权处理** | 本期不做复权切换，后端 `get_history_kline` 默认 `qfq`（前复权） |
| **涨跌停** | `LimitMoveHighlightPrimitive` + `createPriceLine`（§4.6） |
| **午休时段** | 分时数据按 `tradingHours` 配置过滤（§7.1.3，修复 U8） |
| **价格精度** | `priceFormat.precision` 从 `MarketConfig.pricePrecision` 读取（修复 U9） |

### 11.4 交互设计坑

| 坑 | 应对 |
|---|---|
| **十字光标 magnet 与画线冲突** | 画线模式临时切 Normal（§4.1） |
| **多 chart 同步死循环** | `syncCrosshair/syncVisibleRange` 加 `isSyncing` 标志位（§7.4.3） |
| **叠加品种过多** | 硬限制 5 只（Q9=B）+ toast 提示 |
| **净值曲线量纲** | **必须独立 pane**，不可叠加主图（§6.5） |
| **双击误触发** | 500ms 内同一 K 线才判定为双击（§7.1.1） |

### 11.5 版本依赖确认

实施前需确认：
- [ ] `lightweight-charts` 版本 ≥ 5.2（hitTest API）
- [ ] `react` ≥ 18.3
- [ ] 后端 Python ≥ 3.12
- [ ] FastAPI ≥ 0.100
- [ ] Prisma schema 可扩展（新增 chanlun_result / chanlun_task 表）

---

## 12. 附录

### 12.1 调研来源

**Lightweight Charts v5 官方**：
- Welcome the newest Lightweight Charts™ — version 5: https://www.tradingview.com/blog/en/tradingview-lightweight-charts-version-5-50837
- Release Notes: https://tradingview.github.io/lightweight-charts/docs/release-notes
- Migrating from v4 to v5: https://tradingview.github.io/lightweight-charts/docs/migrations/from-v4-to-v5
- Panes 概念: https://tradingview.github.io/lightweight-charts/docs/panes
- Panes 教程: https://tradingview.github.io/lightweight-charts/tutorials/how_to/panes
- Series Primitives: https://tradingview.github.io/lightweight-charts/docs/plugins/series-primitives
- Crosshair 配置: https://tradingview.github.io/lightweight-charts/tutorials/customization/crosshair
- Tooltips 教程: https://tradingview.github.io/lightweight-charts/tutorials/how_to/tooltips
- Set crosshair position（多 chart 同步）: https://tradingview.github.io/lightweight-charts/tutorials/how_to/set-crosshair-position
- ITimeScaleApi: https://tradingview.github.io/lightweight-charts/docs/api/interfaces/ITimeScaleApi
- Plugin Examples: https://tradingview.github.io/lightweight-charts/plugin-examples

**缠论中枢**：
- chan.py (Vespa314): https://github.com/Vespa314/chan.py
- hugo_chan: https://github.com/hugo2046/hugo_chan
- 缠论级别解读: https://zhuanlan.zhihu.com/p/1913174007173349911

**主流产品**：
- TradingView Magnet Mode: https://www.tradingview.com/support/solutions/43000472715
- 富途买卖打点: https://support.futunn.com/topic829
- 同花顺常规操作: http://www.10jqka.com.cn/ad_mar/man/f6-4.htm
- 雪球 K 线画线: https://xueqiu.com/4226803442/215804229

**叠加交互**：
- 新闻标注专利 CN104732567A: https://patents.google.com/patent/CN104732567A/zh
- amCharts Comparison Mode: https://www.amcharts.com/docs/v5/concepts/stock-chart/percent-scale/

**视觉设计**：
- Color Themes for Comfortable Trading: https://justmarkets.com/trading-articles/learning/color-themes-for-comfortable-intraday-trading-and-scalping

### 12.2 数据结构速查

**核心类型**（新增到 `types/chanlun.ts`）：
- `TrendLevel` = '1F' | '5F' | '30F' | 'DAY' | 'WEEK' | 'MONTH'
- `Bi` / `Duan` / `ZouShi` / `Zhongshu` / `ChanlunResult`（见 §5.2）

**LWC v5 关键 API**：
- `createChart(container, options)` — 创建图表
- `chart.addSeries(SeriesType, options, paneIndex)` — 添加 series
- `chart.addPane()` / `chart.removePane(i)` / `chart.panes()[i].setStretchFactor(n)` — pane 管理
- `chart.subscribeCrosshairMove(handler)` — 十字光标移动
- `chart.subscribeClick(handler)` — 点击（需 v5.2）
- `chart.setCrosshairPosition(price, time, series)` / `clearCrosshairPosition()` — 程序化十字光标
- `chart.timeScale().setVisibleLogicalRange({from, to})` — 设置可见范围
- `chart.timeScale().timeToCoordinate(time)` / `coordinateToLogical(x)` — 坐标转换
- `createSeriesMarkers(series, markers)` — v5 markers API
- `series.attachPrimitive(primitive)` / `detachPrimitive(primitive)` — 挂载图元
- `pane.attachPrimitive(primitive)` — pane 级图元

### 12.3 LWC v5 → 本系统技术映射表

| 本系统需求 | LWC v5 API | 实现 Phase |
|---|---|---|
| 主图 K 线 | `addSeries(CandlestickSeries)` | 现有 |
| 成交量 | `addSeries(HistogramSeries, {}, 1)` | 现有 |
| 十字光标磁吸 | `crosshair.mode: Magnet` | Phase 2 |
| OHLC 状态栏 | 自建 HTML + `subscribeCrosshairMove` | Phase 2 |
| 浮动 tooltip | 自建 HTML + Shift 键触发 | Phase 2 |
| **中枢矩形** | `ISeriesPrimitive` + Canvas 绘制 | Phase 4 |
| 中枢点击 | v5.2 `hitTest` | Phase 4 |
| 买卖点箭头 | `createSeriesMarkers` | Phase 5 |
| 持仓色块 | `ISeriesPrimitive`（Session Highlighting） | Phase 5 |
| 新闻信息地雷 | `ISeriesPrimitive`（自定义图标）+ hitTest | Phase 5 |
| 笔记标记 | `createSeriesMarkers` | Phase 5 |
| 净值曲线 | `addSeries(LineSeries, {}, paneIndex=N)` | Phase 5 |
| 多股票叠加 | `addSeries(LineSeries)` + 归一化 | Phase 5 |
| 涨跌停线 | `series.createPriceLine()` | Phase 2 |
| 双击跳分时 | `subscribeClick` + 双击检测 | Phase 6 |
| 多 chart 同步 | `setCrosshairPosition` + `subscribeVisibleLogicalRangeChange` | 预留（§7.4） |

### 12.4 缠论术语速查

| 术语 | 英文 | 说明 |
|---|---|---|
| 分型 | Fractal | 顶分型（3 根 K 线中间最高）/ 底分型（中间最低） |
| 笔 | Bi | 相邻顶底分型连接，至少 5 根 K 线 |
| 线段 | Duan | 至少 3 笔组成，方向一致 |
| 走势 | ZouShi | 含至少 2 个同级别中枢的价格运动 |
| 中枢 | Zhongshu / ZS | 至少 3 段次级别走势的价格重叠区域 |
| 走势级别 | Trend Level | 严格递归：1F → 5F → 30F → 日线 → 周线 → 月线 |
| ZD | Zone Low | 中枢区间低点（重叠区下沿） |
| ZG | Zone High | 中枢区间高点（重叠区上沿） |
| DD | Drawdown Low | 波动区间低点（3 段最低价） |
| GG | Growth High | 波动区间高点（3 段最高价） |
| 中枢延伸 | Extended | 3 段后继续有段进入未突破 ZG/ZD |
| 中枢扩展 | Expanded | 级别升高，新中枢包含旧中枢 |
| 中枢升级 | Upgraded | 9 段延伸即升级 |
| 区间套 | Interval Nesting | 多级别中枢重合区间精确买点 |

### 12.5 文件清单（新增/修改）

**新增文件**：
```
backend/chanlun/                      # 后端缠论引擎（7 文件）
  __init__.py
  engine.py
  bi_engine.py
  duan_engine.py
  zoushi_engine.py
  zhongshu_engine.py
  level_resolver.py
  increment_updater.py
  models.py
  utils.py

backend/web/api/chanlun.py            # 第 16 个 FastAPI Router

frontend/src/
  types/chanlun.ts                    # 缠论类型定义
  types/multiChart.ts                 # 多周期同列接口（预留）
  theme/klineTheme.ts                 # 主题集中管理
  features/kline/
    core/                             # 拆分后的 8 个 Manager
      ChartCore.ts
      MainSeriesManager.ts
      VolumeManager.ts
      IndicatorPaneManager.ts
      OverlayStockManager.ts
      CrosshairManager.ts
      StatsOverlayManager.ts
      MarkerManager.ts
      NetValueManager.ts
      ClickManager.ts
    primitives/                       # LWC v5 图元
      ZhongshuPrimitive.ts
      PositionBandPrimitive.ts
      NewsIconPrimitive.ts
      LimitMoveHighlightPrimitive.ts
      AnchoredTextPrimitive.ts
    overlays/                         # 领域叠加 Provider
      TradeMarkerProvider.ts
      EventMarkerProvider.ts
      NewsIconProvider.ts
      NoteMarkerProvider.ts
      StrategyMarkerProvider.ts
    components/
      OHLCStatusBar.tsx               # 顶部 OHLC 固定栏
      CrosshairTooltip.tsx            # 浮动 tooltip（重做）
      ZhongshuDetailDialog.tsx        # 中枢详情浮窗
      TradeDetailDialog.tsx           # 交易详情浮窗
      NewsDetailDialog.tsx            # 新闻详情浮窗
      SignalDetailDialog.tsx          # 信号详情浮窗
    utils/
      chartSync.ts                    # 多 chart 同步工具（预留）
  stores/
    useCurrentStockStore.ts           # 拆分自 useStockStore
    useWatchlistStore.ts
    useOverlayStockStore.ts
    useChanlunStore.ts                # 新增
    useThemeStore.ts                  # 新增
```

**修改文件**：
```
backend/web/main.py                   # 注册 chanlun_router + 注入依赖
backend/core/data_cache.py            # 新增 chanlun_result / chanlun_task 表
backend/web/ws.py                     # 新增 broadcast_chanlun_update

frontend/src/
  features/kline/KLineChart.tsx       # 1058 行 → ~200 行（瘦身，组装 8 个 Manager）
  features/kline/KLineView.tsx        # 移除 key 强刷，接入 MarkerManager
  features/kline/adapters/TimeShareAdapter.ts  # 改造为 K_1M 填充
  features/kline/adapters/CandlestickAdapter.ts # 读 theme 颜色（修复 B9）
  features/kline/components/CrosshairLabels.tsx # 智能避让算法
  features/note/NotePanel.tsx         # handleCreate 传 time_key（修复 B2）
  features/event/hooks/useEventMarkers.ts # onAlert 调 appendEvent（修复 B5）
  features/event/hooks/useEventTraceDialog.ts # onLocateKLine 实现（修复 B3）
  features/kline/indicators/IndicatorPopover.tsx # 颜色写入 store（修复 B8）
  features/kline/useIndicatorCalculation.ts # 读 store 颜色 + 删除死代码
  stores/useStockStore.ts             # 拆分（修复 A4）
  stores/useIndicatorStore.ts         # 删除 subPanelHeights 死代码
```

**删除文件**（死代码清理）：
```
frontend/src/features/kline/core/PaneManager.ts          # 227 行
frontend/src/features/kline/core/IndicatorRenderer.ts    # 121 行
```

---

> **文档结束**
>
> 本文档基于对主流专业 K 线面板（TradingView / 富途 / 同花顺 / 通达信 / 雪球 / Bloomberg）的深度调研、对 lianghua 现有 K 线代码的彻底分析、以及与用户的 16 项关键决策确认，输出完整的优化设计方案。
>
> **核心特色**：K 线中枢定位（缠论走势级别递归 + 双层矩形 + 本/次级别嵌套 + 实时增量更新）
>
> **实施建议**：按 Phase 1-6 分阶段推进，Phase 1（基础修复）是后续所有功能的地基，务必优先完成。Phase 3（后端缠论引擎）和 Phase 4（中枢 Primitive）是核心特色，建议重点投入。
>
> **下一步**：用户确认文档后，可按 Phase 顺序开始实施。建议每个 Phase 完成后做一次端到端验证（Agent Browser 自测 + 用户验收）。
