# Lianghua 量化分析平台 — 前端 UI 设计文档（v2.0）

## 文档信息

- **项目**：lianghua（量化分析平台）
- **文档类型**：前端 UI 设计规范（主应用 + 因子系统）
- **版本**：v2.0（基于因子系统重构后）
- **创建日期**：2026-06-14
- **前置文档**：
  - [因子系统-架构与边界.md](./因子系统-架构与边界.md) — 概念边界
  - [因子系统-实操规则手册.md](./因子系统-实操规则手册.md) — 因子/事件/评测规则
  - [因子系统-项目落地实操指南.md](./因子系统-项目落地实操指南.md) — 后端模块改造
  - [因子系统-消费端UI设计规范.md](./因子系统-消费端UI设计规范.md) — 因子系统 8 大模块
  - [UI布局.md](./UI布局.md) — 旧版布局（已整合到本文档 §2）

---

## 0. 写本文档的目的

> **回答一个核心问题：Lianghua 的前端长什么样？怎么组织？每个区域做什么、不能做什么？**

本文档**不写**：
- ❌ 具体 React 组件代码（仅给关键 props / 交互）
- ❌ 后端 API 设计
- ❌ 数据库表结构
- ❌ 开发时间表

本文档**只写**：
- ✅ 全局布局（4 区段 + 5 抽屉）
- ✅ 设计语言（颜色 / 字体 / 间距 / 圆角）
- ✅ 通用组件库约定
- ✅ 8 大因子系统消费端模块
- ✅ 状态管理 / 数据流约定
- ✅ 性能与可访问性约束
- ✅ 验收标准

---

## 1. 设计原则

### 1.1 一句话定位

> **专业、克制、可追溯。**
> Lianghua 不是消费级 App，是给专业投资者用的"工具"。每个像素都要为"看清楚数据"服务。

### 1.2 五大原则

| 原则 | 含义 | 落地 |
|------|------|------|
| **数据优先** | 数字、图表、K线是主角，UI 元素让位 | 装饰元素不超过总面积的 5% |
| **深色为底** | 默认深色主题，符合交易员长时间盯盘习惯 | 配色详见 §3.1 |
| **可追溯** | 每个数字 → 原始 K线（架构边界 §6） | 所有数字 hover 高亮，点击打开追溯弹窗 |
| **可折叠** | 屏幕寸土寸金，模块都可隐藏 | 5 个可折叠区段（见 §2.1） |
| **不替用户做决策** | 只展示数据，不做"建议买入/卖出" | 没有红色"强烈推荐"等措辞 |

### 1.3 明确不做的 UI 元素

- ❌ 渐变按钮 / 阴影 / 玻璃拟态
- ❌ 大色块 banner / 营销卡片
- ❌ Emoji 作为图标（仅用于标题点缀）
- ❌ 弹窗遮罩覆盖整个屏幕（应保留主图可见）
- ❌ 自动播放的动画（除数据更新闪烁外）
- ❌ "智能推荐" / "为您精选" 板块

---

## 2. 全局布局

### 2.1 总览图（v2.0 布局）

```
┌─────────────────────────────────────────────────────────────────────┐
│  Header (56px, 不可折叠)                                              │
│  [📊 Lianghua 量化分析平台]            [⚙经典版] [WS●已连] [时间]   │
├──────────┬──────────────────────────────────────────┬───────────────┤
│ Left     │   CenterPanel (flex: 1)                    │  Right        │
│ 240px    │   ┌────────────────────────────────────┐  │  320px        │
│          │   │ ┌──────────┬───────────────────┐  │  │               │
│ 自选股    │   │ │因子展示   │  K线主图+副图       │  │  │  Tab:        │
│ 持仓      │   │ │280px     │  - 事件标记         │  │  │  快捷操作     │
│ ─────    │   │ │可折叠    │  - 因子值线         │  │  │  用户笔记     │
│ OHLCV    │   │ │          │  - 框选统计         │  │  │  信号订阅     │
│ 快照      │   │ │ 名称     │  - 筹码侧栏(日线)  │  │  │  (新增 v2.0)  │
│ ─────    │   │ │ 触发     │                    │  │  │               │
│ 股票列表  │   │ │ 胜率     │  ── 折叠/展开 ──    │  │  │               │
│ ─────    │   │ │ 实时     │  Tab:               │  │  │               │
│ 功能模块  │   │ │          │  K线分析│回测│      │  │  │               │
│ 导航(10) │   │ │          │  预警│因子统计│      │  │  │               │
│          │   │ │          │  信号评测│风控│      │  │  │               │
│          │   │ │          │  交易│财务│仪表盘    │  │  │               │
│          │   │ └──────────┴───────────────────┘  │  │               │
├──────────┴──────────────────────────────────────────┴───────────────┤
│  StatusBar (28px, 不可折叠)                                           │
│  数据条数:12,580 | 来源:Futu OpenD | 市场:A股 | 因子:9 | 更新:14:35:02│
└─────────────────────────────────────────────────────────────────────┘
```

### 2.2 区段清单

| 区段 | 宽度 / 高度 | 可折叠 | 内容 |
|------|------------|-------|------|
| **Header** | 100% × 56px | ❌ | 品牌、WS 状态、当前时间、经典版切换 |
| **LeftPanel** | 240px（可缩到 32px） | ✅ | Tab、自选股/持仓、OHLCV 快照、10 模块导航 |
| **CenterPanel** | flex: 1 | ❌ | 因子展示 + K线图 + 功能内容区 |
| **RightPanel** | 320px（可缩到 32px） | ✅ | 快捷操作 / 用户笔记 / 信号订阅（三 Tab） |
| **StatusBar** | 100% × 28px | ❌ | 数据条数、来源、市场、当前因子、更新时间 |
| **FactorSummaryPanel** | 280px（可缩到 0） | ✅ | 因子展示面板（模块 ④） |
| **GlobalTaskProgress** | 100% × 自动高度 | 浮层 | 异步任务进度（可关闭） |

### 2.3 折叠规则

| 操作 | 行为 |
|------|------|
| 折叠 LeftPanel | 240px → 32px，保留图标栏，hover 展开 |
| 折叠 RightPanel | 320px → 32px，保留 Tab 图标，hover 展开 |
| 折叠 FactorSummaryPanel | 280px → 0，K线图扩展到全宽 |
| 折叠 CenterPanel K线 | K线图隐藏，功能内容区上移 |
| 关闭所有 | 仅留 Header + StatusBar（极端情况） |

**规则**：折叠状态持久化到 `localStorage`，下次启动恢复。

### 2.4 布局组件映射

| 区段 | 组件 | 关键 props |
|------|------|-----------|
| Header | `Header.tsx` | — |
| LeftPanel | `LeftPanel.tsx` | collapsed: boolean |
| CenterPanel | `CenterPanel.tsx` | klineExpanded, factorPanelVisible |
| RightPanel | `RightPanel.tsx` | activeTab: 'shortcut'\|'note'\|'signal' |
| StatusBar | `StatusBar.tsx` | — |
| FactorSummaryPanel | `FactorSummaryPanel.tsx` | width, onClose |
| GlobalTaskProgress | `GlobalTaskProgress.tsx` | tasks: TaskInfo[] |

---

## 3. 设计语言

### 3.1 颜色（v2.0 主题）

#### 3.1.1 基础调色板

| 用途 | 变量 | 值 | 说明 |
|------|------|---|------|
| 页面背景 | `bgPrimary` | `#0d1117` | 最深，主页面底色 |
| 卡片/面板背景 | `bgPaper` | `#161b22` | 次级，所有面板底色 |
| 卡片悬浮 | `bgCard` | `#21262d` | 卡片/抽屉底色 |
| 悬浮高亮 | `bgHover` | `#1c2129` | 列表项 hover |
| 边框 | `borderColor` | `#30363d` | 所有分割线 |
| 主文字 | `textPrimary` | `#e6edf3` | 主要文字 |
| 次文字 | `textSecondary` | `#8b949e` | 标签、说明 |
| 弱化文字 | `textMuted` | `#484f58` | placeholder、disable |

#### 3.1.2 强调色

| 用途 | 变量 | 值 | 出现场景 |
|------|------|---|---------|
| 主强调 | `accentPrimary` | `#3b82f6`（蓝） | 选中态、按钮、链接 |
| 副强调 | `accentSecondary` | `#8b5cf6`（紫） | 次按钮、辅助高亮 |
| 涨 | `colorUp` | `#f85149`（红） | **A股规则：红涨绿跌** |
| 跌 | `colorDown` | `#3fb950`（绿） | **A股规则：红涨绿跌** |

> **重要**：A 股配色规则与欧美相反（红涨绿跌），**任何涉及涨跌的视觉都必须遵循此规则**。

#### 3.1.3 市场配色

| 市场 | 颜色 | 用途 |
|------|------|------|
| 沪市 SH | `#ef5350` | 股票代码前缀着色 |
| 深市 SZ | `#26a69a` | 股票代码前缀着色 |
| 港股 HK | `#42a5f5` | 股票代码前缀着色 |
| 美股 US | `#ab47bc` | 股票代码前缀着色 |

#### 3.1.4 因子系统专用色

| 用途 | 颜色 | 出现场景 |
|------|------|---------|
| 因子正（高/优） | `#f85149` | 胜率 > 55%、金叉、看多 |
| 因子负（低/差） | `#3fb950` | 胜率 < 45%、死叉、看空 |
| 因子中 | `#8b949e` | 胜率 45-55%、未触发 |
| 样本不足 | `#484f58` | 灰显 + 虚线 |
| 实时触发 | `#fbbf24` | 闪烁 3 次（WebSocket 推送） |

### 3.2 字体

| 用途 | 字体栈 | 字号 | 字重 |
|------|-------|------|------|
| 标题 H1 | 系统字体 | 16px | 600 |
| 标题 H2 | 系统字体 | 14px | 600 |
| 正文 | 系统字体 | 12-13px | 400 |
| 标签 | 系统字体 | 10-11px | 500 |
| 数字 | `'JetBrains Mono', monospace` | 11-13px | 500 |
| 极小 | 系统字体 | 9-10px | 400 |
| K线 tooltip | 系统字体 | 11px | 400 |

**规则**：
- 所有数字（价格、胜率、收益）必须用 monospace 字体
- 单位标识（"万"、"亿"、"%"、"x"）字号比数字小 1-2px
- 中文优先使用系统默认字体（避免加载外部字体延迟首屏）

### 3.3 间距 / 圆角 / 阴影

| 属性 | 值 | 说明 |
|------|---|------|
| 基础间距单位 | 4px | 所有 margin/padding 是 4 的倍数 |
| 面板内边距 | 12-16px | px: 1.5, py: 1 |
| 卡片圆角 | 4px | 极少用，超过 8px 会显得"消费级" |
| 按钮圆角 | 2px | 比卡片更小，工具感更强 |
| Chip 圆角 | 16px | 标签型，可完全圆角 |
| 阴影 | **不用** | 用 1px 边框代替阴影（深色背景阴影不明显） |

### 3.4 交互态

| 元素 | 默认态 | hover | active | disabled |
|------|--------|-------|--------|----------|
| 按钮 | 透明 + 边框 | 边框转强调色 | 背景 8% 强调色 | 灰显 + 不可点 |
| 列表项 | 透明 | `bgHover` | `bgHover` + 左侧 3px 强调色条 | — |
| Chip | 透明 + 边框 | 边框转强调色 | 背景 20% 强调色 | 灰显 |
| 输入框 | 边框 `borderColor` | 边框 `textSecondary` | 边框 `accentPrimary` | 灰显 |

**动画**：所有交互 ≤ 150ms，使用 `transition: all 0.15s ease`。
**禁止**：超过 300ms 的过渡、弹性动画、视差滚动。

---

## 4. 通用组件库

### 4.1 组件清单

| 组件 | 路径 | 职责 |
|------|------|------|
| `<DataTable>` | `@/components/common/DataTable` | 表格（带排序、筛选） |
| `<ChartCard>` | `@/components/common/ChartCard` | 图表卡片（带 title/legend/tooltip） |
| `<StatCard>` | `@/components/common/StatCard` | 单数值卡片 |
| `<StatItemRow>` | `@/components/common/StatItemRow` | 标签-值 横向行 |
| `<TabPanel>` | `@/components/common/TabPanel` | 通用 Tab 容器 |
| `<LoadingSpinner>` | `@/components/common/LoadingSpinner` | 加载中 |
| `<EmptyState>` | `@/components/common/EmptyState` | 空状态 |
| `<ErrorBoundary>` | `@/components/common/ErrorBoundary` | 错误边界 |
| `<ConfirmDialog>` | `@/components/common/ConfirmDialog` | 确认弹窗 |
| `<EventTraceDialog>` | `@/components/common/EventTraceDialog` | 事件追溯弹窗 |
| `<TaskProgressBar>` | `@/components/common/TaskProgressBar` | 单任务进度条 |
| `<HoldingPnlIndicator>` | `@/components/common/HoldingPnlIndicator` | 持仓盈亏 |
| `<PriceChangeIndicator>` | `@/components/common/PriceChangeIndicator` | 涨跌指示 |

### 4.2 设计约定

#### 4.2.1 颜色与主题

- **所有颜色必须从 `@/config/constants.ts` 的 `COLORS` 取**，禁止硬编码 hex
- 涨跌色用 `colorUp`/`colorDown`（A股红涨绿跌），不要写 `red`/`green`
- 自定义颜色用 CSS 变量：`var(--color-up)` 而不是 `#f85149`

#### 4.2.2 间距

- 使用 MUI 的 `sx` 系统：`p: 1` (= 8px), `p: 1.5` (= 12px), `p: 2` (= 16px)
- 禁止用 `padding: '13px'` 这种魔数

#### 4.2.3 字体

- 全局引入 `'JetBrains Mono', monospace`（monospace 数字）
- 系统字体走浏览器默认（避免网络字体）

### 4.3 复合组件

#### 4.3.1 `<DataTable>` 用法

```tsx
<DataTable
  data={rows}
  columns={[
    { id: 'name', label: '名称', sortable: true, render: (r) => r.name_zh },
    { id: 'win_rate', label: '胜率', align: 'right',
      render: (r) => <WinRateCell value={r.win_rate} insufficient={r.sample_size < 5} /> },
  ]}
  onRowClick={(row) => openTrace(row)}
  emptyState={<EmptyState message="暂无数据" />}
/>
```

#### 4.3.2 `<ChartCard>` 用法

```tsx
<ChartCard
  title="累计收益率"
  toolbar={<TimeRangeChips value={range} onChange={setRange} />}
  height={180}
>
  <Line data={cumulativeData} options={lineOptions} />
</ChartCard>
```

---

## 5. 因子系统消费端 UI（8 大模块）

> 本节是 [因子系统-消费端UI设计规范.md](./因子系统-消费端UI设计规范.md) 的精简版，重点是组件实现层面的约定。

### 5.1 模块清单

| # | 模块 | 位置 | 组件 | 状态 |
|---|------|------|------|------|
| ① | K线事件标记 | K线主图 markers | `KLineChart.setMarkers` | ✅ v1.0 |
| ② | 因子值副图 | K线图独立 Pane | `FactorPaneManager` | ✅ v1.0 |
| ③ | 框选统计 | K线图浮卡 | `SelectionStats` | ⏸ v1.1 |
| ④ | 因子展示面板 | K线图左侧 280px | `FactorSummaryPanel` | ✅ v1.0 |
| ⑤ | 信号预警面板 | 中栏 Tab | `AlertPanel` | ✅ v1.0 |
| ⑥ | 订阅配置面板 | 右侧 Tab | `SignalSubscriptionPanel` | ✅ v1.0 |
| ⑦ | 评测面板 | 中栏 Tab | `EvaluationPanel` | ✅ v1.0 |
| ⑧ | 事件追溯弹窗 | 全局 Modal | `EventTraceDialog` | ✅ v1.0 |

### 5.2 模块 ④：因子展示面板（FactorSummaryPanel）— 核心

**位置**：`@/features/event/components/FactorSummaryPanel.tsx`

**职责**：
- 展示当前股票 + 当前 K线类型下所有因子的统计摘要
- 每行：因子名 + 触发次数 + 胜率 + 实时情况
- 6 大类分组（均线/动量/成交量/形态/技术/资金流）
- 勾选 → 控制 K线图 markers 叠加
- 点击胜率 → 打开 EventTraceDialog

**数据源**：
- `evaluationService.listEvaluations` → 胜率
- `eventService.listEvents` → 最近事件

**Props**：
```ts
interface FactorSummaryPanelProps {
  width?: number;          // 默认 280
  onWidthChange?: (w: number) => void;
  collapsed?: boolean;     // 可折叠
}
```

### 5.3 模块 ⑤：信号预警面板（AlertPanel）— 实时

**位置**：`@/features/alert/components/AlertPanel.tsx`

**职责**：
- 实时信号触发的通知列表 + 历史信号查询
- WebSocket 推送（`signal_alert` 消息）
- 每个信号显示历史胜率
- 点任意信号 → 查看完整历史触发日期
- 同一 (code, feature_id, sub_type) cooldown 内不重复推送

**数据流**：
```
event_engine (后端)
  ↓ WebSocket signal_alert
useEventStore
  ↓
AlertPanel (实时插入新卡片)
```

**Props**：无（全局单例）

### 5.4 模块 ⑥：订阅配置面板（SignalSubscriptionPanel）— 配置

**位置**：`@/features/event/components/SignalSubscriptionPanel.tsx`

**职责**：
- 每股票独立选配预警信号
- 参数可调（快线周期、放量倍数等）
- 配置持久化到 `signal_subscription` 表
- 保存即触发预计算

**位置**：RightPanel 的第 3 个 Tab（"信号订阅"）

**规则**：
- 配置按 `(code, kline_type)` 隔离
- 参数范围约束（前端校验）
- 不允许新增算法（算法由后端 Python 类提供）

### 5.5 模块 ⑦：评测面板（EvaluationPanel）— 矩阵

**位置**：`@/features/event/components/EvaluationPanel.tsx`

**职责**：
- 信号 × 持有期 胜率矩阵
- 排序：按胜率 / 按事件数 / 按均收益
- 方向过滤：全部 / 仅多 / 仅空
- 点击格 → 打开 EventTraceDialog

**数据源**：
- `evaluationService.listEvaluations({code, kline_type})` → 全量评测

### 5.6 模块 ⑧：事件追溯弹窗（EventTraceDialog）— 核心

**位置**：`@/components/common/EventTraceDialog.tsx`

**职责**：
- 全局弹窗，任何数字点进来的统一入口
- 显示"数字 → 来源表 → 原始 K线"的完整追溯链
- 支持"定位到K线"

**追溯链展示**：
```
① 事件: MA5×MA10金叉 @ 2024-06-08
   direction=+1, trigger_price=1682.50
   ↓
② 因子值: MA(close,5)=1680.20, MA(close,10)=1678.90
   来源: factor_value 表
   ↓
③ 原始K线: time_key=2024-06-08, open=1675.50, ...
   来源: kline_cache 表
```

**Props**：
```ts
interface EventTraceDialogProps {
  event: FactorEvent | null;
  onClose: () => void;
  onLocateKLine?: (timeKey: string) => void;
  onOverlayToChart?: (events: FactorEvent[]) => void;
}
```

### 5.7 模块① K线事件标记

**位置**：`@/features/kline/KLineChart.tsx`（已集成）

**实现位置**：
- 数据从 `useEventStore.markers` 取
- 形状：`arrowUp` / `arrowDown` / `circle` / `square`（LWC v5 兼容）
- 颜色：按 `direction` 字段映射（涨/跌/中性）

### 5.8 模块② 因子值副图

**位置**：`@/features/kline/core/PaneManager.ts`（已集成）

**新增 Pane 类型**：`factor-pane`
- 数据从 `useFactorValueStore.values` 取
- 渲染方式：单线 / 柱状 / 双线（按因子类别）
- 阈值线：可配

### 5.9 模块③ 框选统计（v1.1 计划）

**位置**：`@/features/kline/components/SelectionStats.tsx`（待开发）

**职责**：
- 拖动选择区间 → 浮动卡片
- 显示 11 类统计（实操手册 §3）
- 分级计算（≤5000 根前端算，>20000 根后端算）

---

## 6. 状态管理

### 6.1 Zustand Stores

| Store | 文件 | 职责 | 关键字段 |
|-------|------|------|---------|
| `useAppStore` | `@/stores/useAppStore` | 应用路由、WS 状态 | `currentPage`, `wsStatus` |
| `useStockStore` | `@/stores/useStockStore` | 当前股票、K线类型 | `currentStock`, `currentKlineType` |
| `useIndicatorStore` | `@/stores/useIndicatorStore` | 17 个技术指标配置 | `indicators[]` |
| `useEventStore` | `@/stores/useEventStore` | 事件数据、markers | `events[]`, `markers[]`, `overlayEnabled` |
| `useEvaluationStore` | `@/stores/useEvaluationStore` | 评测数据 | `matrix`, `rows` |
| `useSubscriptionStore` | `@/stores/useSubscriptionStore` | 订阅配置 | `subscriptions[]` |
| `useNoteStore` | `@/stores/useNoteStore` | 用户笔记 | `notes[]` |
| `useStatsOverlayStore` | `@/stores/useStatsOverlayStore` | K线叠加层 | `overlayData` |
| `useFactorValueStore` | `@/features/factor/store/useFactorValueStore` | 因子值 | `values: Record<FactorId, number[]>` |
| `useFactorSummaryStore` | `@/features/event/store/useFactorSummaryStore` | 因子展示数据 | `summary: FactorSummary` |

### 6.2 TanStack Query Keys

```
['stocks']                                  // 股票列表
['kline', code, period, range]              // K线
['kline-ohlcv', code, period]               // 最新一根 K线
['factor-stats', 'values', code, kline_type, factor_ids]  // 因子值
['factor-stats', 'evaluations', code, kline_type, feature_ids]  // 评测
['factor-stats', 'recent-events', code, kline_type]        // 最近事件
['events', code, kline_type, feature_id, sub_type]         // 事件列表
['events/evaluation', code, kline_type, feature_id]       // 评测
['subscription', code, kline_type]                         // 订阅
['alerts', code]                                           // 预警
['stats', code, ...]                                       // 旧统计（已废弃）
['risk', ...]                                              // 风险
['backtest', ...]                                          // 回测
['trades', ...]                                            // 交易
```

### 6.3 切换股票时的清理规则

| Store | 行为 |
|-------|------|
| `useEventStore` | 清空 `events`, `markers`；触发新股票的事件拉取 |
| `useFactorValueStore` | 清空 `values`；触发新股票的因子值拉取 |
| `useEvaluationStore` | 清空 `matrix`, `rows`；触发新股票的评测拉取 |
| `useSubscriptionStore` | **不清空**（按需懒加载新股票的配置） |
| `useIndicatorStore` | 不清空（指标配置跨股票共用） |
| `useNoteStore` | 不清空（笔记按股票分页加载） |

**原则**：
- ✅ 清空"当前股票数据"型 store
- ❌ 不清空"用户配置"型 store
- ❌ 不取消旧股票的后台计算任务（架构边界 §5.3）

---

## 7. 数据流

### 7.1 单向数据流

```
后端 API
   ↓ (TanStack Query 缓存 + 后台刷新)
Stores / Hooks
   ↓ (订阅)
组件 (React)
   ↓ (用户交互)
回调 / Action
   ↓ (更新 Store / 触发 mutation)
后端 API
```

### 7.2 实时数据流（WebSocket）

```
event_engine (后端)
   ↓ WS message: { type: "signal_alert", data: {...} }
wsService.ts (前端)
   ↓
useAppStore / useEventStore
   ↓
AlertPanel (实时插入新卡片)
KLineChart (追加新 markers)
FactorSummaryPanel (更新"实时情况"字段)
```

### 7.3 追溯数据流（用户点击数字）

```
任意数字（如"5日胜率 62%"）
   ↓ 用户点击
EventTraceDialog
   ↓
loadEventDetail(event_id)
   ↓
后端 /api/events/<id>/detail
   ↓
返回 { event, factor_values, kline }
   ↓
EventTraceDialog 渲染 3 段追溯链
```

---

## 8. 性能约束

### 8.1 渲染性能

| 场景 | 目标 | 测量方式 |
|------|------|---------|
| K线图首屏（含 markers） | < 1s | Lighthouse |
| 切换股票 → 全部面板更新 | < 2s | 自定义埋点 |
| 因子展示面板渲染（29 行） | < 100ms | React DevTools |
| 评测矩阵渲染（10×4） | < 200ms | React DevTools |
| 事件追溯弹窗打开 | < 100ms | 自定义埋点 |
| 框选统计 ≤ 5000 根 | < 50ms | 自定义埋点 |
| 框选统计 5000-20000 根 | < 200ms | 自定义埋点 |

### 8.2 内存占用

| 对象 | 上限 | 释放时机 |
|------|------|---------|
| K线数据 | 当前股票 + 历史 5 年 | 切换股票时清空 |
| 因子值 | 29 因子 × 当前股票 | 切换股票时清空 |
| 事件列表 | 当前股票 + 200 条 | 切换股票时清空 |
| 评测结果 | 当前股票 + 10 feature | 切换股票时清空 |

### 8.3 渲染优化

- 列表项必须加 `key`（用 `event_id` 或 `(feature_id, sub_type)`）
- 大列表（> 100 项）使用 `react-window` 虚拟滚动（计划中）
- 图表使用 `requestAnimationFrame` 节流
- WebSocket 消息做 debounce（100ms）

---

## 9. 可访问性（基础）

| 维度 | 要求 | 落地 |
|------|------|------|
| 键盘导航 | 所有交互可 Tab 到达 | MUI 默认支持 |
| 焦点可见 | 自定义 focus ring | `:focus-visible` |
| 颜色对比 | 文字 / 背景 ≥ 4.5:1 | 见 §3.1 |
| 屏幕阅读器 | 关键数字加 `aria-label` | 中栏 Tab、胜率等 |
| 动画减弱 | 支持 `prefers-reduced-motion` | 全局 CSS |

**当前局限**：图表（K线/曲线）的可访问性较差，依赖 tooltip 文字说明。

---

## 10. 错误处理

### 10.1 错误边界

| 层级 | 兜底 |
|------|------|
| 整个 App | `<ErrorBoundary>` 显示"出错了" + 刷新按钮 |
| 单个面板 | `<ErrorBoundary>` 显示"面板加载失败" + 重试按钮 |
| API 错误 | TanStack Query 自动重试 3 次 |

### 10.2 空状态

| 场景 | 显示 |
|------|------|
| 未选股票 | "请先在左侧选择股票"（居中、12px、textMuted） |
| 选股票但无数据 | "暂无数据，请先加载 K线" |
| 选股票有数据但无因子 | "暂无因子值数据。请先在'信号订阅'面板保存订阅，触发预计算" |
| 选股票有数据但无事件 | "暂无事件数据" |
| 选股票有数据但无评测 | "暂无评测数据（样本不足）" |

### 10.3 加载态

| 场景 | 显示 |
|------|------|
| 首屏 K线加载 | 全屏 spinner（中央） |
| 切股票 | 主区域 spinner（保持旧内容半透明） |
| 单面板加载 | 面板内 spinner（24px） |
| 异步任务（预计算） | Header 下方的进度条 |

---

## 11. 国际化（计划中）

**当前**：所有文案中文硬编码
**目标**：抽取到 `i18n.ts`，支持 `zh-CN` / `en-US` 切换

| 优先级 | 模块 |
|-------|------|
| P0 | Header、左侧导航、Tab 标签 |
| P1 | 表头、按钮、空状态文案 |
| P2 | Tooltip、错误信息 |
| P3 | 文档、帮助 |

> **本期不做**：K线 tooltip 内的 K线数据（OHLCV）国际化，因为数字本身无歧义。

---

## 12. 测试

### 12.1 单元测试（Vitest）

| 组件 | 覆盖 |
|------|------|
| `FactorSummaryPanel` | 过滤、搜索、排序、空态 |
| `EvaluationPanel` | 排序、过滤、点击追溯 |
| `EventTraceDialog` | 3 段追溯链渲染 |
| `useFactorStats` hook | 聚合、缺失处理 |
| `eventToMarker` | 10 种事件类型转换 |

### 12.2 集成测试

| 场景 | 工具 |
|------|------|
| 切换股票 → 全部面板更新 | Playwright |
| 保存订阅 → K线 markers 出现 | Playwright |
| WebSocket 推送 → AlertPanel 实时显示 | Playwright + mock WS |

### 12.3 视觉回归

- 关键页面截图（Lightroom / Storybook）
- 因子展示面板深色/浅色主题对比
- K线 + markers + 副图组合

---

## 13. 模块间交互矩阵

| 从 → 到 | K线标记 | 因子副图 | 框选统计 | 因子展示 | 预警面板 | 订阅配置 | 评测面板 | 追溯弹窗 |
|---------|--------|---------|---------|---------|---------|---------|---------|---------|
| **K线标记** | — | — | — | — | — | 开关控制 | — | 点击标记 |
| **因子副图** | — | — | — | — | — | 添加/移除 | — | — |
| **框选统计** | 叠加标记 | — | — | — | — | — | — | 点击数字 |
| **因子展示** | 勾选控制 | — | — | — | — | 勾选控制 | — | 点击胜率 |
| **预警面板** | 叠加标记 | — | — | — | — | — | — | 点击历史 |
| **订阅配置** | 开关控制 | 添加/移除 | — | — | 开关控制 | — | — | — |
| **评测面板** | — | — | — | — | — | — | — | 点击格 |
| **追溯弹窗** | 定位 K线 | — | — | — | — | — | — | — |

---

## 14. 验收总表

### 14.1 主应用验收

- [ ] 三栏布局：240px / flex / 320px
- [ ] Header 56px、StatusBar 28px、固定
- [ ] 所有区段可折叠，状态持久化
- [ ] 深色主题统一，A股红涨绿跌
- [ ] 所有颜色从 `COLORS` 取，无硬编码
- [ ] 数字用 monospace 字体

### 14.2 因子系统 8 模块验收

- [ ] 模块①：10 种事件标记可渲染、可开关、可点击追溯
- [ ] 模块②：因子值线图正确、可添加/移除、阈值线正确
- [ ] 模块③：框选交互正常、统计正确、分级计算策略生效
- [ ] 模块④：29 个因子分组展示、4 字段正确、K线类型联动
- [ ] 模块⑤：实时推送、胜率展示、去重规则生效
- [ ] 模块⑥：配置正确持久化、参数校验生效、保存触发预计算
- [ ] 模块⑦：胜率矩阵正确、排序/过滤生效、点击可追溯
- [ ] 模块⑧：统一入口、追溯链完整、定位到K线

### 14.3 跨模块验收

- [ ] 切换股票 → 全部面板跟随切换，不取消旧任务
- [ ] 切换 K线周期 → 同上（含因子展示面板降维）
- [ ] 保存订阅配置 → markers、预警、预计算、因子展示四者同步
- [ ] 从任意入口点击数字 → 统一进入追溯弹窗
- [ ] 追溯弹窗"定位到K线" → K线正确滚动并高亮
- [ ] 资金流相关在分钟线灰显 + 提示
- [ ] 深色主题下所有 UI 可读
- [ ] 因子展示面板可折叠/展开

### 14.4 性能验收

- [ ] K线图首屏 < 1s
- [ ] 切换股票 → 全部面板更新 < 2s
- [ ] 因子展示面板渲染 < 100ms
- [ ] 评测矩阵渲染 < 200ms
- [ ] 事件追溯弹窗打开 < 100ms

---

## 15. 与其他文档的关系

| 文档 | 关系 |
|------|------|
| [因子系统-架构与边界.md](./因子系统-架构与边界.md) | 本文档的"边界"依据 |
| [因子系统-实操规则手册.md](./因子系统-实操规则手册.md) | 本文档的"数据"依据 |
| [因子系统-项目落地实操指南.md](./因子系统-项目落地实操指南.md) | 本文档的"模块"依据 |
| [因子系统-消费端UI设计规范.md](./因子系统-消费端UI设计规范.md) | 本文档的"模块"详细版 |
| [UI布局.md](./UI布局.md) | 旧版布局文档（已整合到 §2） |
| [ARCHITECTURE_DESIGN.md](./ARCHITECTURE_DESIGN.md) | 整体架构，UI 是其中一环 |

---

**文档版本**：v2.0
**编制日期**：2026年6月14日
**生效日期**：本 UI 设计文档从本文档发布起生效
**变更原则**：任何对 UI 布局、组件、状态管理的修改必须先更新本文档，再实现代码

---

## 附录 A：关键设计决策记录

### A.1 为什么用 Zustand 而不是 Redux？

- 更轻量（< 1KB）
- 无 boilerplate（无 action / reducer / dispatch）
- 与 React Query 配合：Query 管服务端状态，Zustand 管客户端状态
- 选择性订阅减少重渲染

### A.2 为什么 FactorSummaryPanel 放在 K线图左侧而不是下方 Tab？

- 用户的核心任务是"看 K线 + 看因子"
- Tab 需要切换，遮挡 K线
- 左侧并排，K线不消失，因子摘要永远可见
- 280px 宽度足够展示 4 个核心字段

### A.3 为什么 A 股配色是红涨绿跌？

- A 股市场惯例（中国大陆习惯）
- 港股也是红涨绿跌
- 美股是绿涨红跌，需要做市场识别（边界 §3.3）
- 当前 v2.0 仅支持 A 股，固定使用红涨绿跌

### A.4 为什么 StatsPanel 改为 FactorStatsPanel？

- 原 StatsPanel 数据源是 `stats_algorithms.py`（已废弃）
- 因子系统要求所有统计从 `factor_value` / `event_evaluation` 表读取
- 避免重复计算已缓存的因子值
- 保持与架构边界 §4.2 "算法只写一份" 的原则

### A.5 为什么不用阴影？

- 深色背景上阴影对比度低，效果差
- 用 1px 边框代替，专业感更强
- 性能更好（不需要 box-shadow 重绘）

---

## 附录 B：常用样式片段

### B.1 卡片样式

```tsx
<Box sx={{
  bgcolor: COLORS.bgPaper,
  border: `1px solid ${COLORS.borderColor}`,
  borderRadius: 1,           // 4px
  p: 1.5,                    // 12px
}}>
  ...
</Box>
```

### B.2 标题样式

```tsx
<Typography sx={{
  fontSize: 13,
  fontWeight: 600,
  color: COLORS.textPrimary,
}}>
  标题
</Typography>
```

### B.3 标签样式

```tsx
<Typography sx={{
  fontSize: 10,
  color: COLORS.textMuted,
  textTransform: 'uppercase',
  letterSpacing: 0.5,
}}>
  LABEL
</Typography>
```

### B.4 数字单元格

```tsx
<Typography sx={{
  fontSize: 12,
  fontFamily: "'JetBrains Mono', monospace",
  fontWeight: 600,
  color: pctColor(value),    // 涨红跌绿
}}>
  {value.toFixed(2)}
</Typography>
```

### B.5 Chip 选中态

```tsx
<Chip
  label="选项"
  size="small"
  variant={active ? 'filled' : 'outlined'}
  sx={{
    bgcolor: active ? `${COLORS.accentPrimary}30` : 'transparent',
    color: active ? COLORS.accentPrimary : COLORS.textSecondary,
    borderColor: COLORS.borderColor,
    fontSize: 11,
    height: 24,
  }}
/>
```
