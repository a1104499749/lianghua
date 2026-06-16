# 文档10/2：Lianghua 量化分析平台 — UI 线框设计（Smart Workspace v3）

> **版本**: V7.0（Smart Workspace v3 — DDD v2 对齐版）
> **日期**: 2026-06-17
> **作者**: UI Designer Agent + Software Architect Agent
> **本文档定位**: **UI 层** — 基于 DDD v2 架构的 Smart Workspace v3 UI 线框设计
> **核心理念**: **左侧自选驱动 + 中间K线策略双核 + 右侧智能上下文 + 自适应尺寸 + DDD v2 合规**
> **关联文档**:
> - [10_渲染架构设计_SmartWorkspace_v3.md](./10_渲染架构设计_SmartWorkspace_v3.md)（v3 渲染架构，**本文档技术基线**）
> - [前端DDD架构与各领域设计-v2.md](../API架构升级/前端DDD架构与各领域设计-v2.md)（前端架构 V2）
> - [09_UI线框设计_SmartWorkspace_v2.md](./09_UI线框设计_SmartWorkspace_v2.md)（v2 前版 UI 线框）
> - [08_8领域UI线框设计稿V2.md](./08_8领域UI线框设计稿V2.md)（8 领域线框 V2，自适应尺寸参考）
> - [06_UI设计方案_Quant_Terminal_Pro.md](./06_UI设计方案_Quant_Terminal_Pro.md)（Quant Terminal Pro 设计系统）
> **技术栈**: React 18 + TypeScript 5 + Vite 6 + Tailwind CSS 3.4 + shadcn/ui + Lightweight Charts v5

---

## 目录

- [一、v2 → v3 UI 变更概览](#一v2--v3-ui-变更概览)
- [二、全局布局规范（Smart Workspace v3）](#二全局布局规范smart-workspace-v3)
- [三、TopBar 全局导航](#三topbar-全局导航)
- [四、LeftSidebar 三段式设计](#四leftsidebar-三段式设计)
- [五、CenterPanel 三段式设计](#五centerpanel-三段式设计)
- [六、RightPanel 两段式设计](#六rightpanel-两段式设计)
- [七、StatusBar 状态栏](#七statusbar-状态栏)
- [八、Smart Context 智能上下文映射](#八smart-context-智能上下文映射)
- [九、8领域 FeatureContent 详细线框](#九8领域-featurecontent-详细线框)
- [十、组件规范与交互设计](#十组件规范与交互设计)
- [十一、响应式与适配策略](#十一响应式与适配策略)
- [十二、实施路线图](#十二实施路线图)
- [附录：设计决策记录 ADR](#附录设计决策记录-adr)

---

## 一、v2 → v3 UI 变更概览

### 1.1 v3 核心变更

**Smart Workspace v3 = Smart Workspace v2 布局 + 自适应尺寸 + DDD v2 合规 + K 线 3 类布局**

| 维度 | v2 (Smart Workspace) | v3 (DDD v2 对齐) | 变更原因 |
|---|---|---|---|
| **尺寸策略** | 固定 px（TopBar 56px, LeftSidebar 260px, RightPanel 300px, MarketInsight 80px） | **全自适应**（`w:auto, h:auto`，仅设 min/max 约束） | 用户要求"不写死 UI 框大小" |
| **K 线区域** | 8 领域统一显示 K 线 | **3 类布局**（K 线主导/辅助/可选） | report 不需要 K 线 |
| **组件归属** | 扁平 `components/` 目录 | **领域专属** `domains/{x}/components/` | DDD v2 §6 各领域增量 |
| **Smart Context** | `components/right-panel/smart-context/` | `domains/{x}/components/SmartContextPanel.tsx` | DDD v2 §6 |
| **FeatureContent** | `components/center-panel/feature-content/` | `domains/{x}/components/FeatureContent.tsx` | DDD v2 §6 |
| **K 线 markers** | 前端聚合（5 个独立请求） | **BFF 聚合**（1 个请求） | DDD v2 §4.4 方案 A |
| **状态管理** | GlobalStore 单一 store | **拆分**：GlobalStore + useKLineLayoutStore + useKLineDataStore | DDD v2 §4.3 |

### 1.2 v3 不变项（保持 v2）

- ✅ 三栏三段式布局理念（LeftSidebar 三段 / CenterPanel 三段 / RightPanel 两段）
- ✅ K 线左右分栏（StrategyMonitor LEFT + KLineChart RIGHT）
- ✅ Smart Context 智能上下文理念
- ✅ MarketInsight 市场消息面
- ✅ 8 领域划分与命名
- ✅ 技术栈（React 18 + TS 5 + Vite 6 + Tailwind + shadcn/ui + LW Charts v5）

### 1.3 v3 设计原则

```
┌─────────────────────────────────────────────────────────────┐
│  Principle 1: 自选股驱动 (Watchlist-Driven)                   │
│  → 左侧栏核心是自选股列表，用户通过选股驱动整个界面数据流        │
│                                                              │
│  Principle 2: K线策略双核 (Dual-Core K-Line+Strategy)         │
│  → 中间栏核心区域左右分栏：左边策略监控，右边K线图表            │
│                                                              │
│  Principle 3: 智能上下文 (Context-Aware)                      │
│  → 右侧栏内容根据TopBar选择的领域动态变化                       │
│                                                              │
│  Principle 4: 市场感知 (Market-Aware)                         │
│  → Market Insight提供实时市场上下文                           │
│                                                              │
│  Principle 5: 自适应尺寸 (Auto-Size) ★ v3 新增                │
│  → 所有大模块不写死UI框大小，根据内部组件自动扩展              │
│                                                              │
│  Principle 6: DDD v2 合规 (DDD-Compliant) ★ v3 新增           │
│  → 组件归属领域目录，跨领域通过BFF聚合                         │
└─────────────────────────────────────────────────────────────┘
```

---

## 二、全局布局规范（Smart Workspace v3）

### 2.1 整体布局结构（v3 自适应版）

```
┌──────────────────────────────────────────────────────────────────────┐
│ TopBar (h:auto, py:12px, fixed)                                       │
│ Logo | Search | [8 Domain Nav] | Notifications | User Avatar        │
├──────────┬─────────────────────────────────────────┬─────────────────┤
│ LeftBar  │          CenterPanel (flex:1)           │  RightPanel     │
│ (w:auto, │                                         │  (w:auto,       │
│  min:200,│ ┌─────────────────────────────────────┐ │   min:240,     │
│  max:280)│ │ MarketInsight (h:auto, max:200)     │ │   max:360)     │
│          │ │ 新闻/消息面 · 市场摘要               │ │                 │
│ Watchlist│ └─────────────────────────────────────┘ │ Settings+Notes │
│ (h:auto) │ ═══════ drag to resize ══════════════════ │ (h:auto)       │
│          │ ┌─────────────────┬───────────────────┐ │                 │
│ QuickAct │ │ StrategyMonitor  │ KLineChart       │ │ Smart Context  │
│ (h:auto) │ │ (胜率矩阵+预警)  │ (蜡烛图+markers)  │ │ (dynamic,      │
│ [K][F][P]│ │ (w:auto,         │ (flex:1,         │ │  per domain,   │
│ [R]      │ │  min:28%,        │  min:45%)        │ │  flex:1)       │
│          │ │  max:55%)        │                  │ │                 │
│ Modules  │ └─────────────────┴───────────────────┘ │                 │
│ (h:auto) │ ═══════ drag to resize ══════════════════ │                 │
│ [8 items]│ ┌─────────────────────────────────────┐ │                 │
│          │ │ FeatureContent (h:auto, min:200)    │ │                 │
│          │ │ 根据 TopBar 当前领域动态渲染           │ │                 │
│          │ └─────────────────────────────────────┘ │                 │
├──────────┴─────────────────────────────────────────┴─────────────────┤
│ StatusBar (h:auto, py:6px): MarketStatus | Connection | LastUpdate    │
└──────────────────────────────────────────────────────────────────────┘
```

### 2.2 v3 尺寸规范（自适应）

| 区域 | v2 尺寸（固定） | v3 尺寸（自适应） | 可调整 | 说明 |
|------|----------------|------------------|--------|------|
| **TopBar** | h: 56px | `h:auto, py:12px` | 固定 | 按内容自动扩展 |
| **LeftSidebar** | w: 260px | `w:auto, min:200px, max:280px` | 可折叠到 48px 图标模式 | 三段式布局 |
| **CenterPanel** | flex: 1 | `flex:1` | — | 三段式布局 |
| **RightPanel** | w: 300px | `w:auto, min:240px, max:360px` | 可完全折叠 | 两段式布局 |
| **StatusBar** | h: 28px | `h:auto, py:6px` | 固定 | 按内容自动扩展 |
| **MarketInsight** | h: 80px | `h:auto, max:200px, overflow-y:auto` | 可折叠到 0 | 默认展开 |
| **StrategyMonitor** | w: 42% | `w:auto, min:28%, max:55%` | 可拖拽调整 | 左右分栏 LEFT |
| **KLineChart** | w: 58% | `flex:1, min:45%` | 可拖拽调整 | 左右分栏 RIGHT |
| **FeatureContent** | flex: 1 | `h:auto, min-h:200px` | — | 动态内容区 |

### 2.3 按钮/组件自适应规范

| 元素 | v3 尺寸策略 | CSS |
|---|---|---|
| 所有按钮 | `h:auto, px:12px, py:6px`（按文字+图标扩展） | `height: auto; padding: 6px 12px;` |
| 所有卡片 | `p:auto`（按内容扩展） | `padding: auto;` |
| 所有列表 | `h:auto`（按条目数扩展，超 max-h 滚动） | `height: auto; max-height: Npx; overflow-y: auto;` |
| 所有输入框 | `h:auto, py:6px, px:12px` | `height: auto;` |
| 所有 Tab | `h:auto, px:12px, py:6px`（按文字宽度） | `height: auto;` |

### 2.4 颜色区域编码（保持 v2）

| 区域 | 背景色 | 边框色 | 功能语义 |
|------|-------|--------|---------|
| LeftSidebar-Watchlist | `purple-100` (#EEEDFE) | `purple-600` | 自选股列表 |
| LeftSidebar-QuickActions | `teal-100` (#E1F5EE) | `teal-600` | 快捷操作按钮 |
| LeftSidebar-Modules | `amber-100` (#FAEEDA) | `amber-600` | 功能模块导航 |
| Center-MarketInsight | `pink-100` (#FBEAF0) | `pink-600` | 市场/新闻面 |
| Center-KLineArea | `blue-100` (#E6F1FB) | `blue-600` | K线工作区 |
| Center-FeatureContent | `teal-100` (#E1F5EE) | `teal-600` | 领域功能内容 |
| Right-Settings | `coral-100` (#F5C4B3) | `coral-600` | 全局设置 |
| Right-SmartContext | `red-100` (#FCEBEB) | `red-600` | 智能上下文 |

---

## 三、TopBar 全局导航

### 3.1 结构（v3 自适应）

```
┌─────────────────────────────────────────────────────────────────────┐
│ [lianghua] │ 🔍 Search stocks... │ 行情 │因子│策略│回测│持仓│监控│报告│风控 │ 🔔 │ 👤 │
└─────────────────────────────────────────────────────────────────────┘
   w:auto        w:auto               8个Domain Nav (w:auto)        w:auto w:auto
```

### 3.2 8个领域导航项（保持 v2）

| 序号 | 领域 | 图标 | 标签 | 用户视角 | 颜色 |
|------|------|------|------|---------|------|
| 1 | market-data | 📊 | 行情 | 看数据 | blue |
| 2 | factor | 🔬 | 因子 | 找信号 | green |
| 3 | strategy | ⚡ | 策略 | 写规则 | coral |
| 4 | backtest | 🧪 | 回测 | 验证想法 | amber |
| 5 | portfolio | 💼 | 持仓 | 管理交易 | red |
| 6 | monitor | 🔔 | 监控 | 实时预警 | pink |
| 7 | report | 📄 | 报告 | 自动生成 | purple |
| 8 | risk | ⚠️ | 风控 | 风险感知 | blue-dark |

### 3.3 交互行为（保持 v2）

- **点击切换**：点击领域标签 → 中间 FeatureContent + 右侧 Smart Context 同时切换（无页面刷新）
- **当前高亮**：选中领域底部有 2px 彩色下划线 + 文字加粗
- **快捷键**：`Alt+1~8` 快速切换领域
- **搜索框**：支持股票代码/名称/拼音首字母搜索，回车直接跳转到该股票

---

## 四、LeftSidebar 三段式设计

### 4.1 整体结构（v3 自适应）

```
┌──────── LeftSidebar (w:auto, min:200, max:280) ─────────┐
│                                                          │
│ ┌─ Section 1: Watchlist (h:auto) ─────────────────────┐ │
│ │ 自选股 / 持仓          [▼ 分组]                      │ │
│ │ ┌─ Search (h:auto) ───────────────────────────────┐  │ │
│ │ │ 🔍 输入代码或名称搜索...                         │  │ │
│ │ └──────────────────────────────────────────────────┘  │ │
│ │ ┌─ 工业富联 SH601138 (h:auto) ────────────────────┐  │ │
│ │ │ 72.90  +0.65%        [× 删除]                    │  │ │
│ │ └──────────────────────────────────────────────────┘  │ │
│ │ ┌─ 比亚迪 SZ002594 (h:auto) ─────────────────────┐  │ │
│ │ │ 89.64  -1.30%        [× 删除]                    │  │ │
│ │ └──────────────────────────────────────────────────┘  │ │
│ │ ... (最多显示8条，超出滚动)                          │ │
│ └──────────────────────────────────────────────────────┘ │
│                                                          │
│ ┌─ Section 2: Quick Actions (h:auto) ─────────────────┐ │
│ │  [📈K线] [📊因子] [📍持仓] [📋刷新]                  │ │
│ └──────────────────────────────────────────────────────┘ │
│                                                          │
│ ┌─ Section 3: Function Modules (h:auto) ──────────────┐ │
│ │ 〰 K线工作台    (current: ●)                         │ │
│ │ ◎ 因子中心                                            │ │
│ │ ▲ 策略实验室                                          │ │
│ │ ▣ 回测引擎                                            │ │
│ │ ▶ 交易账本                                            │ │
│ │ ☰ 财务看板                                            │ │
│ │ ◉ 监控预警                                            │ │
│ │ ☁ 自动报告                                            │ │
│ │ ⚠ 风险仪表盘                                          │ │
│ │                                                      │ │
│ │      [一键刷新]                                       │ │
│ │   SZ.002594 昨收时间                                 │ │
│ └──────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────┘
```

### 4.2 Section 1: 自选股列表 (Watchlist)

#### 数据结构（保持 v2）

```typescript
interface WatchlistItem {
  symbol: string;        // "SZ002594"
  name: string;          // "比亚迪"
  market: "SH" | "SZ";   // 交易所
  price: number;         // 89.64
  change: number;        // -1.30 (百分比)
  changeAmount: number;  // -1.17 (绝对值)
  volume: number;        // 成交量
  turnover: number;      // 换手率
  isHeld: boolean;       // 是否持仓
}
```

#### 交互设计（保持 v2）

| 操作 | 触发方式 | 行为 |
|------|---------|------|
| **选择股票** | 点击列表项 | → 更新 GlobalStore.currentSymbol + KLineDataStore.currentSymbol → 中间栏所有内容更新 |
| **搜索** | 在搜索框输入 | → 实时过滤列表（支持代码/名称/拼音） |
| **添加** | 搜索后点"+" | → 加入自选组 |
| **删除** | 点"×"或右键 | → 移除出列表（确认弹窗） |
| **分组切换** | Tab: 自选/持仓/关注 | → 过滤显示不同分组 |
| **排序** | 点击表头 | → 按涨跌幅/价格/成交量排序 |
| **拖拽排序** | 拖拽列表项 | → 调整显示顺序 |

#### 视觉细节（保持 v2）

- **涨跌颜色**：上涨 = `green-600` (#1D9E75)，下跌 = `red-600` (#E24B4A)，平盘 = `gray-600`
- **当前选中**：左侧 3px 彩色竖条 + 浅色背景高亮
- **持仓标记**：持有股票显示小"持"badge 在名称旁
- **闪烁提醒**：价格变动超过 ±2% 时，该项背景脉冲闪烁 1 次

### 4.3 Section 2: 快捷操作 (Quick Actions)

4 个大按钮，每个 `h:auto, px:12px, py:6px`：

| 按钮 | 图标 | 功能 | 快捷键 |
|------|------|------|--------|
| **K** | 📈 | 跳转 K 线工作台（最大化 K 线区域） | `Alt+K` |
| **F** | 📊 | 跳转因子中心 | `Alt+F` |
| **P** | 💼 | 打开持仓详情 | `Alt+P` |
| **R** | 🔄 | 刷新所有数据 | `F5` |

### 4.4 Section 3: 功能模块 (Function Modules)

9 个模块入口，参考腾讯牛客的左侧菜单样式：

```typescript
interface ModuleItem {
  id: DomainType;
  icon: string;
  label: string;
  labelEn: string;
  color: string;
  badge?: {
    count: number;
    type: 'alert' | 'info' | 'success';
  };
}

const MODULES: ModuleItem[] = [
  { id: 'market-data', icon: '〰', label: 'K线工作台', color: '#7F77DD' },
  { id: 'factor',      icon: '◎', label: '因子中心',   color: '#1D9E75' },
  { id: 'strategy',    icon: '▲', label: '策略实验室', color: '#D85A30' },
  { id: 'backtest',    icon: '▣', label: '回测引擎',   color: '#BA7517' },
  { id: 'portfolio',   icon: '▶', label: '交易账本',   color: '#E24B4A' },
  { id: 'financials',  icon: '☰', label: '财务看板',   color: '#639922' },
  { id: 'monitor',     icon: '◉', label: '监控预警',   color: '#D4537E' },
  { id: 'report',      icon: '☁', label: '自动报告',   color: '#534AB7' },
  { id: 'risk',        icon: '⚠', label: '风险仪表盘', color: '#185FA5' },
];
```

- **当前模块高亮**：左侧彩色圆点 + 文字加粗 + 浅色背景
- **点击效果**：同时更新 TopBar 导航 + CenterPanel FeatureContent + RightPanel SmartContext

---

## 五、CenterPanel 三段式设计

### 5.1 Section 1: Market Insight（市场消息面）

#### v3 布局（自适应）

```
┌─ Market Insight (h:auto, max:200, overflow-y:auto) ───────────┐
│                                                                  │
│  Market Insight                                                   │
│  快速理解市场在发生什么 · 实时行情 · 多周期K线 · 即时下单              │
│                                                [◎ 偏好] [+ 自选]   │
│  [市场摘要] 上证 +0.42% | 深证 +0.15% | 创业板 +0.68% | 北向 +12.3亿  │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

#### 内容规格（保持 v2）

| 元素 | 说明 | 数据源 |
|------|------|--------|
| **标题行** | "Market Insight" + 一句话描述 | 静态文案 |
| **操作按钮** | `[偏好]` 设置关注板块/个股 | localStorage |
| **操作按钮** | `[+ 自选]` 快速添加到自选 | → LeftSidebar |
| **摘要行** | 大盘指数 + 涨跌 + 北向资金 | 富途 API / WebSocket |
| **滚动快讯** | 最新 3-5 条财联社/新浪财经快讯 | RSS / API 轮询 |

#### v3 折叠机制

- **默认展开**（`h:auto, max:200px`）
- **点击折叠按钮** → 收起到一个 `h:auto` 的条（只显示标题 + 闪烁的新消息数 badge）
- **完全隐藏** → 通过设置面板关闭此区域
- **拖拽分隔条** → 调整高度范围 0 ~ 200px

### 5.2 Section 2: 策略监控 + K线工作区（★ 核心差异化区域，v3 自适应版）

这是**整个产品最具价值的区域**。采用**左右分栏布局**：

```
┌─ K-Line Workspace (flex:1, min-h:300) ─────────────────────────────┐
│                                                                        │
│  ┌─ 实时策略监控 (LEFT, w:auto, min:28%, max:55%) ──┐  ┌─ K线图表 (RIGHT, flex:1, min:45%) ────┐  │
│  │                                                 │  │  价格                                   │  │
│  │  ┌─ 胜率矩阵 (h:auto) ─────────────┐            │  │  140.00 ┤                              │  │
│  │  │ 多头胜率  72.3%                  │            │  │  120.00 ┤    ╱╲                       │  │
│  │  │ 空头胜率  45.1%                  │            │  │  100.00 ┤  ╱  ╲  ╱╲                   │  │
│  │  │ 震荡胜率  61.8%                  │            │  │   80.00 ┤ ╱    ╲╱  ╲                  │  │
│  │  └─────────────────────────────────┘            │  │   60.00 ┤╲         ╲                  │  │
│  │                                                 │  │   40.00 ┤  ╲    ╱   ╲                │  │
│  │  ┌─ 关键指标 (h:auto) ─────────────┐            │  │   20.00 ┤   ╲╱     ╲ ╱              │  │
│  │  │ Sharpe 1.82  MaxDD -8.3%        │            │  │     0 ─┴────┬────┬──┴──── B          │  │
│  │  │ 总胜率 68.4%                     │            │  │            │    │      S             │  │
│  │  └─────────────────────────────────┘            │  │  ───────────┴────┴──────────          │  │
│  │                                                 │  │  MA ▬▬ MACD RSI KDJ 工具栏            │  │
│  │  ┌─ 预警提示 (h:auto) ─────────────┐            │  │                                       │  │
│  │  │ ● MACD金叉信号触发               │            │  │  ★ markers (BFF聚合: 6领域)            │  │
│  │  │ ● RSI超买警告 >80                │            │  │  🟢因子 🟢策略 🔵持仓 🔴风险           │  │
│  │  │ ○ 成交量异常放大                  │            │  │  🟡回测 🟠预警                         │  │
│  │  └─────────────────────────────────┘            │  │                                       │  │
│  │                                                 │  │                                       │  │
│  │  ┌─ 最近信号 (h:auto) ─────────────┐            │  │                                       │  │
│  │  │ 06-15 BUY   +2.3%               │            │  │                                       │  │
│  │  │ 06-12 SELL  -0.8%               │            │  │                                       │  │
│  │  │ 06-08 BUY   +1.5%               │            │  │                                       │  │
│  │  └─────────────────────────────────┘            │  │                                       │  │
│  └─────────────────────────────────────────────────┘  └───────────────────────────────────────┘  │
│                                                                        │
│  [MA ▼] [MACD] [RSI] [KDJ] [ATR] [画线▼] [日K▼] [分时] [⚙]          │
└────────────────────────────────────────────────────────────────────────┘
```

#### 5.2.1 LEFT: 实时策略监控面板 (StrategyMonitorPanel)

**v3 宽度比例**：`w:auto, min:28%, max:55%`（默认约 42%）

包含 4 个子面板（从上到下，每个 `h:auto`）：

##### 子面板A：胜率矩阵 (WinRateMatrix)

| 字段 | 格式 | 颜色 | 数据来源 |
|------|------|------|---------|
| 多头胜率 | 百分比，如 72.3% | 绿色 | 策略引擎历史统计 |
| 空头胜率 | 百分比，如 45.1% | 红色 | 策略引擎历史统计 |
| 震荡胜率 | 百分比，如 61.8% | 琥珀 | 策略引擎历史统计 |

**混合模式实现**：
- **内嵌模式（默认）**：紧凑显示在 StrategyMonitorPanel 顶部，`h:auto`
- **展开模式**：点击"详情"按钮 → 弹出独立浮层或扩展为完整面板

##### 子面板B：关键指标 (KeyMetrics)

| 指标 | 格式 | 含义 |
|------|------|------|
| Sharpe | 1.82 | 风险调整收益 |
| MaxDD | -8.3% | 最大回撤 |
| 总胜率 | 68.4% | 所有信号的综合胜率 |
| 年化收益 | 24.5% | 策略年化收益率 |
| 盈亏比 | 2.1 | 平均盈利/平均亏损 |

##### 子面板C：预警提示 (AlertFeed)

实时显示最新预警：
- **红色●** = 重要预警（需要立即关注）
- **黄色●** = 一般提醒
- **灰色○** = 已处理/已读

每条预警格式：`[时间] [来源] [预警描述]`

##### 子面板D：最近信号 (RecentSignals)

最近 N 条策略信号的时间线：
- `06-15 BUY +2.3%` → 绿色表示盈利
- `06-12 SELL -0.8%` → 红色表示亏损
- 点击可跳转到 K 线图对应位置

#### 5.2.2 RIGHT: K线图表区 (KLineChartArea)

**v3 宽度比例**：`flex:1, min:45%`（默认约 58%）

基于 **TradingView Lightweight Charts v5** 渲染。

##### K线图层级（从底到顶）

```
Layer 1: 主图网格 + 坐标轴
Layer 2: OHLCV 蜡烛图 (Candlestick Series)
Layer 3: 叠加指标线 (MA/BOLL/SAR/VWAP)
Layer 4: overlayLines (因子值时序叠加线)
Layer 5: markers (★ v3: BFF聚合 6领域 markers)
Layer 6: StrategyMonitorOverlay (策略监控浮层)
Layer 7: 十字光标 + Tooltip
```

##### v3 markers 来源（BFF 聚合）

| 来源 | 颜色 | 形状 | 含义 |
|---|---|---|---|
| factor | 🟢 绿色 | circle | 因子信号 |
| strategy | 🟢 绿色/🔴红色 | arrowUp/arrowDown | 策略信号 |
| portfolio | 🔵 蓝色/🔴红色 | arrowUp/arrowDown | 持仓买卖 |
| risk | 🔴 红色 | diamond | 风险事件 |
| backtest | 🟡 黄色 | circle | 回测交易 |
| monitor | 🟠 橙色 | square | 预警事件 |

##### K线工具栏

位于 K 线图表下方，一行排列（`h:auto, py:6px`）：

| 组 | 按钮 | 功能 |
|----|------|------|
| **主指标** | MA ▼ | 均线系统选择（MA5/10/20/60/120/250） |
| | MACD | 副图指标开关 |
| | RSI | 副图指标开关 |
| | KDJ | 副图指标开关 |
| | ATR | 副图指标开关 |
| **工具** | 画线 ▼ | 趋势线/水平线/斐波那契/矩形 |
| **周期** | 日K ▼ | 1分/5分/15分/30分/60分/日/周/月 |
| **其他** | ⚙️ | K线设置（样式/主题/更多指标） |

### 5.3 Section 3: FeatureContent（动态功能区，v3 自适应）

这是根据**TopBar当前选择的领域**动态渲染的区域。

#### v3 FeatureContent 高度策略

- `h:auto, min-h:200px`（按领域内容自动扩展）
- 最大高度 `max-h:50%`（不超过 CenterPanel 一半，超出滚动）

#### 各领域 FeatureContent 概述

| 领域 | FeatureContent 主要内容 | v3 高度策略 |
|------|------------------------|------------|
| **market-data** | 详细行情表 + 板块成分 + 同行对比 | `h:auto, min:200` |
| **factor** | 29因子筛选表格 + 因子IC/IR热力图 | `h:auto, min:200` |
| **strategy** | 策略编辑器（代码/可视化） + 参数面板 | `h:auto, min:200` |
| **backtest** | 回测参数配置 + 结果展示区 | `h:auto, min:200` |
| **portfolio** | 持仓列表 + P&L分析 + 资产配置图 | `h:auto, min:200` |
| **monitor** | 预警规则管理 + 触发历史时间线 | `h:auto, min:200` |
| **report** | 报告模板库 + 生成进度队列 + 预览区 | `h:auto, min:200` |
| **risk** | VaR/CVaR仪表盘 + 风险敞口热力图 | `h:auto, min:200` |

> 详细线框见[第九章](#九8领域-featurecontent-详细线框)

---

## 六、RightPanel 两段式设计

### 6.1 整体结构（v3 自适应）

```
┌─ RightPanel (w:auto, min:240, max:360) ────────────────────┐
│                                                              │
│ ┌─ Section 1: Global Settings + Notes (h:auto) ───────────┐ │
│ │  全局设置                                                │ │
│ │  ┌─ Theme/Language/API Config (h:auto) ──────────────┐  │ │
│ │  │ 深色模式 · 中文 · 富途OpenD                         │  │ │
│ │  └────────────────────────────────────────────────────┘  │ │
│ │  ┌─ Quick Notes (h:auto) ────────────────────────────┐  │ │
│ │  │ 📌 今日关注: 半导体板块                            │  │ │
│ │  │ 📌 策略V2 待验证回测                               │  │ │
│ │  │ 📌 关注比亚迪Q2财报                                │  │ │
│ │  └────────────────────────────────────────────────────┘  │ │
│ └──────────────────────────────────────────────────────────┘ │
│                                                              │
│ ┌─ Section 2: Smart Context (flex:1, dynamic) ────────────┐ │
│ │  智能上下文                                              │ │
│ │  当前: factor domain                                     │ │
│ │  ┌─ Per-Domain Content (h:auto) ─────────────────────┐  │ │
│ │  │                                                     │  │ │
│ │  │  (根据TopBar领域自动切换的内容)                      │  │ │
│ │  │                                                     │  │ │
│ │  └─────────────────────────────────────────────────────┘  │ │
│ └──────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────┘
```

### 6.2 Section 1: 全局设置 + 笔记 (自适应区域)

#### 全局设置卡片

| 设置项 | 类型 | 选项 |
|--------|------|------|
| 主题 | Toggle | 深色 / 浅色 / 跟随系统 |
| 语言 | Select | 中文 / English |
| API状态 | Indicator | 富途OpenD: 已连接 / 未连接 |
| 数据刷新频率 | Select | 实时(WS) / 5s / 15s / 30s / 手动 |

#### 快速笔记

- 支持 Markdown 格式的简短笔记
- 最多保存 10 条，按时间倒序
- 支持 `📌` pin 重要笔记置顶
- 数据存储在 localStorage

### 6.3 Section 2: 智能上下文 (Smart Context)

**这是 v3 最有创新性的设计点（保持 v2 理念）。**

右侧下方区域的内容**完全由 TopBar 当前选择的领域决定**。用户切换领域时，右侧内容自动切换，无需手动操作。

完整的 8 领域映射见[第八章](#八smart-context-智能上下文映射)。

---

## 七、StatusBar 状态栏

### 7.1 v3 结构（自适应）

```
┌─ StatusBar (h:auto, py:6px) ──────────────────────────────────┐
│ ● 市场状态: 交易中 (距收盘 3h 32m) │ ● 富途API: 已连接 (延迟 12ms) │
│ ● WebSocket: 推送中 (38/s) │ 最后更新: 2026-06-17 00:23:11 │ CPU: 12% MEM: 245MB │
└──────────────────────────────────────────────────────────────────┘
```

### 7.2 元素说明（保持 v2）

| 元素 | 说明 | 更新频率 |
|------|------|---------|
| **市场状态** | 交易中/已休市/节假日 | 每分钟 |
| **API连接** | 富途OpenD连接状态 + 延迟 | 每5秒 |
| **WebSocket** | 推送状态 + 消息速率 | 实时 |
| **最后更新** | 最近一次数据更新时间 | 实时 |
| **系统性能** | CPU/内存占用 | 每10秒 |

---

## 八、Smart Context 智能上下文映射

### 8.1 v3 映射总表（对齐 DDD v2 §6）

| 当前领域 | Smart Context 标题 | 核心内容 | 数据源 | 关键操作 | v3 组件归属 |
|----------|-------------------|---------|--------|---------|------------|
| **① market-data** | Stock Detail Card | 实时行情 + 财务摘要 + 关键指标 + 板块归属 + 同行对比 | 富途API | 添加自选 / 添加对比 / 查看财报 | `domains/market-data/components/SmartContextPanel` |
| **② factor** | Factor Analysis Panel | 因子值时序(mini) + IC/IR统计 + 相关性TOP3 + 当前选中因子详情 | 因子引擎(29因子) | 添加到K线叠加 / 编辑因子 / 批量回测 | `domains/factor/components/SmartContextPanel` |
| **③ strategy** | Strategy Monitor Panel | 实时信号流 + 参数调试 + 版本对比 + 信号历史回溯 | 策略引擎 + WS | 启停策略 / 编辑参数 / 查看回测 | `domains/strategy/components/SmartContextPanel` |
| **④ backtest** | Backtest Result Panel | 收益曲线 + 撮要指标(Sharpe/MaxDD) + 交易明细 + 月度收益分解 | vectorbt + WS | 导出报告 / 调整参数 / 应用策略 | `domains/backtest/components/SmartContextPanel` |
| **⑤ portfolio** | Position Management Panel | 持仓列表 + 盈亏分布(P&L) + 资产配置饼图 + 行业暴露分析 | PDF交割单 + SQLite | 买入/卖出 / 查看详情 / 导出 | `domains/portfolio/components/SmartContextPanel` |
| **⑥ monitor** | Alert Dashboard | 预警规则列表 + 触发历史 + 级别分布 + 静默/激活状态 | Event Detector + WS | 新建规则 / 编辑 / 确认/静默 | `domains/monitor/components/SmartContextPanel` |
| **⑦ report** | Report Library | 报告模板选择 + 生成进度队列 + 预览 + 导出选项 | TX Doc API | 生成报告 / 预览 / 导出PDF/HTML | `domains/report/components/SmartContextPanel` |
| **⑧ risk** | Risk Dashboard | VaR/CVaR指标 + 风险敞口热力图 + 压力测试结果 + 事件日志 | 风控模块 | 查看详情 / 设置阈值 / 导出报告 | `domains/risk/components/SmartContextPanel` |

### 8.2 v3 Smart Context 组件接口

```typescript
interface SmartContextProps {
  domain: DomainType;           // 当前领域
  symbol: string;               // 当前选中的股票
  onAction?: (action: string, payload?: any) => void;  // 操作回调
}

// 8个领域各自实现 SmartContextPanel（在 domains/{x}/components/）
type SmartContextPanel = ComponentType<SmartContextProps>;

// v3 注册表（shared/config/smartContextRegistry.ts）
const SMART_CONTEXT_REGISTRY: Record<DomainType, SmartContextDescriptor> = {
  'market-data': { component: lazy(() => import('@/domains/market-data/components/SmartContextPanel')), ... },
  'factor':      { component: lazy(() => import('@/domains/factor/components/SmartContextPanel')), ... },
  'strategy':    { component: lazy(() => import('@/domains/strategy/components/SmartContextPanel')), ... },
  'backtest':    { component: lazy(() => import('@/domains/backtest/components/SmartContextPanel')), ... },
  'portfolio':   { component: lazy(() => import('@/domains/portfolio/components/SmartContextPanel')), ... },
  'monitor':     { component: lazy(() => import('@/domains/monitor/components/SmartContextPanel')), ... },
  'report':      { component: lazy(() => import('@/domains/report/components/SmartContextPanel')), ... },
  'risk':        { component: lazy(() => import('@/domains/risk/components/SmartContextPanel')), ... },
};
```

---

## 九、8领域 FeatureContent 详细线框

### 9.1 领域① market-data（看数据）

**FeatureContent**: 详细行情数据面板

```
┌─ FeatureContent: market-data (h:auto, min:200) ─────────────────┐
│                                                                     │
│  ┌─ 实时行情表 (h:auto) ──────────┐  ┌─ 盘口数据(TOP5) (h:auto) ─┐  │
│  │ 开盘  88.20  最高  90.50       │  │  卖五  90.50  125手       │  │
│  │ 最低  87.05  昨收  89.64       │  │  卖四  90.35  234手       │  │
│  │ 成交量  52.3万  成交额 47.2亿   │  │  卖三  90.20  567手       │  │
│  │ 换手率  1.23%  市盈率  22.5    │  │  卖二  90.10  890手       │  │
│  │ 市值  2580亿  流通值 2100亿    │  │  卖一  90.00  1.2k手      │  │
│  └───────────────────────────────┘  │  买一  89.95  980手       │  │
│                                     │  买二  89.85  756手       │  │
│  ┌─ 技术面信号 (h:auto) ──────────┐  │  买三  89.70  543手       │  │
│  │ MA5↑ MA10↑ MA20↑ (多头排列)     │  │  买四  89.55  321手       │  │
│  │ MACD 金叉区域                  │  │  买五  89.40  156手       │  │
│  │ RSI 58 (中性偏强)              │  └───────────────────────────┘  │
│  │ KDJ J值上穿K (金叉)            │                                 │
│  │ 布林带 中轨附近运行             │  ┌─ 板块/同行 (h:auto) ──────┐  │
│  └───────────────────────────────┘  │  所属: 新能源汽车           │  │
│                                     │  板块涨幅: +1.23%          │  │
│  ┌─ 资金面 (h:auto) ──────────────┐  │  排名: 5/128              │  │
│  │ 主力净流入: +2.3亿             │  │  同行:                     │  │
│  │ 北向资金: 持续增持 (+0.5%)      │  │  宁德时代 +1.5%           │  │
│  │ 融资余额: 52.3亿 (↑1.2%)       │  │  长城汽车 -0.8%           │  │
│  └───────────────────────────────┘  │  广汽集团 +0.3%           │  │
│                                     └───────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

### 9.2 领域② factor（找信号）

**FeatureContent**: 因子筛选与分析面板

```
┌─ FeatureContent: factor (h:auto, min:200) ────────────────────────┐
│                                                                      │
│  ┌─ 因子筛选器 (h:auto) ──────────────────────────────────────────┐   │
│  │ 分类: [全部] [价格动量(8)] [K线形态(5)] [成交量(5)] [...]    │   │
│  │ 状态: [全部] [已启用(18)] [待审(5)] [已禁用(6)]              │   │
│  │ 排序: IC ↓ | IR ↓ | 胜率 ↓ | 最近更新                       │   │
│  └───────────────────────────────────────────────────────────────┘   │
│                                                                      │
│  ┌─ 因子列表 (h:auto, max:400, overflow-y:auto) ─────────────────┐   │
│  │ 因子名          IC值    IR值   胜率   状态    操作            │   │
│  │ ─────────────────────────────────────────────────────────────│   │
│  │ 动量_20日       0.042   0.89   72%   ✅启用  [编辑] [叠K线]  │   │
│  │ 波动率_反转     0.038   0.76   65%   ✅启用  [编辑] [叠K线]  │   │
│  │ 成交量_OBV      0.015   0.45   54%   ⏳待审  [审核] [编辑]   │   │
│  │ 均线_多头排列   0.051   1.02   78%   ✅启用  [编辑] [叠K线]  │   │
│  │ RSI_超卖       -0.008  -0.21   41%   ❌禁用  [启用] [编辑]   │   │
│  │ KDJ_金叉        0.029   0.63   61%   ✅启用  [编辑] [叠K线]  │   │
│  │ ... (共29个因子，分页显示，每页10条)                          │   │
│  └───────────────────────────────────────────────────────────────┘   │
│                                                                      │
│  [+ 新建因子]  [批量回测]  [导出因子组合]  [因子相关性矩阵]          │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

### 9.3 领域③ strategy（写规则）

**FeatureContent**: 策略编辑器面板

```
┌─ FeatureContent: strategy (h:auto, min:200) ────────────────────────┐
│                                                                       │
│  ┌─ 策略列表 (h:auto) ──────┐  ┌─ 策略编辑器 (h:auto) ──────────────┐  │
│  │                          │  │                                     │  │
│  │ ● 双均线策略             │  │  策略名称: [双均线交叉_v2        ]  │  │
│  │   (运行中)              │  │  描述:   [MA5上穿MA20买入...    ]  │  │
│  │                          │  │                                     │  │
│  │ ○ RSI反转策略           │  │  ┌─ 表达式编辑器 (h:auto) ──────┐  │  │
│  │   (已暂停)              │  │  │  BUY WHEN:                    │  │  │
│  │                          │  │  │    ma(CLOSE, 5) > ma(CLOSE, 20) │  │  │
│  │ ○ 布林突破策略           │  │  │    AND rsi(CLOSE, 14) < 70    │  │  │
│  │   (未启动)              │  │  │                               │  │  │
│  │                          │  │  │  SELL WHEN:                   │  │  │
│  │ ○ 量价配合策略           │  │  │    ma(CLOSE, 5) < ma(CLOSE, 20) │  │  │
│  │   (未启动)              │  │  │                               │  │  │
│  │ [+ 新建策略]            │  │  └───────────────────────────────┘  │  │
│  │                          │  │                                     │  │
│  │                          │  │  参数: MA_short=5  MA_long=20  RSI=14 │  │
│  │                          │  │  止损: -5%  止盈: +15%  仓位: 30%   │  │
│  └──────────────────────────┘  │                                     │  │
│                                │  [验证语法] [回测] [启动实盘] [保存版本] │  │
│                                └─────────────────────────────────────┘  │
│                                                                       │
└───────────────────────────────────────────────────────────────────────┘
```

### 9.4 领域④ backtest（验证想法）

**FeatureContent**: 回测配置与结果面板

```
┌─ FeatureContent: backtest (h:auto, min:200) ─────────────────────────┐
│                                                                        │
│  ┌─ 回测参数配置 (h:auto) ──────────────────────────────────────────┐   │
│  │ 策略: [双均线交叉_v2 ▼]  股票池: [自选股/全A/自定义...]         │   │
│  │ 时间范围: [2024-01-01] ~ [2026-06-17]                           │   │
│  │ 初始资金: [1,000,000]  手续费: [0.025%]  滑点: [0.1%]          │   │
│  │ 基准: [沪深300 ▼]  重平衡: [每日/每周/每月]                      │   │
│  │                                                                   │   │
│  │                              [▶ 开始回测]                       │   │
│  └────────────────────────────────────────────────────────────────┘   │
│                                                                        │
│  ┌─ 回测进度 (h:auto) ─────────────────────────────────────────────┐   │
│  │ 回测进度: ██████████████░░░ 65%                                 │   │
│  │ 2023-01-01 → 2025-06-15  剩余: 35%                              │   │
│  └────────────────────────────────────────────────────────────────┘   │
│                                                                        │
│  ┌─ 回测结果 (h:auto) ─────────────────────────────────────────────┐   │
│  │ ┌─ 收益曲线 (h:auto) ──────┐  ┌─ 核心指标 (h:auto) ─────────┐    │   │
│  │ │ 策略 vs 基准              │  │  总收益:  +45.2%           │    │   │
│  │ │    ↗  策略线              │  │  年化收益: +22.8%           │    │   │
│  │ │    ╱  基准线(沪深300)     │  │  最大回撤: -12.3%          │    │   │
│  │ │   ╱                      │  │  Sharpe: 1.65              │    │   │
│  │ │  ╱                       │  │  Calmar: 1.85              │    │   │
│  │ │ ╱                        │  │  胜率: 62.5%               │    │   │
│  │ │                          │  │  盈亏比: 1.92              │    │   │
│  │ └──────────────────────────┘  └─────────────────────────────┘    │   │
│  │                                                                   │   │
│  │ [交易明细] [月度收益] [风险分析] [导出报告] [应用到策略]          │   │
│  └────────────────────────────────────────────────────────────────┘   │
│                                                                        │
└────────────────────────────────────────────────────────────────────────┘
```

### 9.5 领域⑤~⑧ 简要线框

由于篇幅原因，领域⑤~⑧的详细线框遵循相同的设计模式：

| 领域 | FeatureContent 核心元素 | 关键交互 |
|------|------------------------|---------|
| **⑤ portfolio** | 持仓列表(代码/数量/成本/现价/盈亏) + P&L分布直方图 + 资产配置饼图 + 行业暴露热力图 | 买入/卖出弹窗 → 同步更新K线markers（BFF聚合） |
| **⑥ monitor** | 预警规则列表(名称/条件/级别/状态) + 时间线视图(触发历史) + 级别分布饼图 | 新建规则向导 → 触发时K线闪光 + Smart Context更新 |
| **⑦ report** | 模板库(日报/周报/月报/自定义) + 生成队列(进度条) + 报告预览(iframe) + 导出选项 | 选择模板 → 配置参数 → 生成 → 预览 → 导出PDF/HTML/TXDoc |
| **⑧ risk** | VaR/CVaR数字仪表盘 + 风险敞口热力图(行业/风格因子) + 压力测试结果表 + 风险事件日志 | 设置阈值 → 超限时K线红色警告 + 预警推送到monitor |

---

## 十、组件规范与交互设计

### 10.1 v3 核心组件清单（对齐 DDD v2 §3 目录结构）

```
src/
├── app/                                    # 表现层
│   ├── components/
│   │   ├── AppLayout.tsx                   # 根布局容器
│   │   ├── TopBar.tsx                      # 顶部导航栏
│   │   ├── LeftSidebar.tsx                 # 左侧栏（三段式）
│   │   ├── CenterPanel.tsx                 # 中间面板（三段式）
│   │   ├── RightPanel.tsx                  # 右侧栏（两段式）
│   │   ├── StatusBar.tsx                   # 状态栏
│   │   └── ResizableDivider.tsx            # 可拖拽分隔条
│   │
│   └── pages/                              # 8 领域路由
│
├── domains/                                # 8 个业务领域
│   ├── market-data/
│   │   ├── components/
│   │   │   ├── FeatureContent.tsx          # ★ market-data FeatureContent
│   │   │   ├── SmartContextPanel.tsx       # ★ market-data SmartContext
│   │   │   ├── KLineChartContainer.tsx     # K线渲染容器
│   │   │   ├── KLineChartArea.tsx          # K线图表区（RIGHT 58%）
│   │   │   ├── MarkerRenderer.tsx          # markers 渲染器
│   │   │   ├── OverlayLineRenderer.tsx     # 叠加线渲染器
│   │   │   └── KLineToolbar.tsx            # K线工具栏
│   │   ├── engine/                         # KLineChartEngine
│   │   ├── store/
│   │   │   ├── useWatchlistStore.ts
│   │   │   └── useKLineDataStore.ts        # ★ K线业务状态
│   │   └── (hooks/services/types/utils)
│   │
│   ├── factor/
│   │   ├── components/
│   │   │   ├── FeatureContent.tsx          # ★ factor FeatureContent
│   │   │   ├── SmartContextPanel.tsx       # ★ factor SmartContext
│   │   │   ├── FactorMarkerAdapter.tsx     # 因子信号 → KLineMarker
│   │   │   └── WinRateMatrix.tsx           # 胜率矩阵（StrategyMonitor LEFT）
│   │   └── (hooks/services/types/utils)
│   │
│   ├── strategy/
│   │   ├── components/
│   │   │   ├── FeatureContent.tsx          # ★ strategy FeatureContent
│   │   │   ├── SmartContextPanel.tsx       # ★ strategy SmartContext
│   │   │   ├── StrategyMonitorPanel.tsx    # 策略监控面板（LEFT 42%）
│   │   │   ├── KeyMetricsCard.tsx          # 关键指标卡
│   │   │   ├── AlertFeed.tsx               # 预警信息流
│   │   │   ├── RecentSignalsList.tsx       # 最近信号列表
│   │   │   └── StrategyMonitorOverlay.tsx  # 策略监控浮层
│   │   └── (hooks/services/types/utils)
│   │
│   ├── backtest/
│   │   ├── components/
│   │   │   ├── FeatureContent.tsx          # ★ backtest FeatureContent
│   │   │   ├── SmartContextPanel.tsx       # ★ backtest SmartContext
│   │   │   └── BacktestMarkerAdapter.tsx
│   │   └── (hooks/services/types/utils)
│   │
│   ├── portfolio/
│   │   ├── components/
│   │   │   ├── FeatureContent.tsx          # ★ portfolio FeatureContent
│   │   │   ├── SmartContextPanel.tsx       # ★ portfolio SmartContext
│   │   │   └── PortfolioMarkerAdapter.tsx
│   │   └── (hooks/services/types/utils)
│   │
│   ├── monitor/
│   │   ├── components/
│   │   │   ├── FeatureContent.tsx          # ★ monitor FeatureContent
│   │   │   ├── SmartContextPanel.tsx       # ★ monitor SmartContext
│   │   │   └── AlertMarkerAdapter.tsx
│   │   └── (hooks/services/types/utils)
│   │
│   ├── report/
│   │   ├── components/
│   │   │   ├── FeatureContent.tsx          # ★ report FeatureContent
│   │   │   ├── SmartContextPanel.tsx       # ★ report SmartContext
│   │   │   └── klineSnapshot.ts            # K线快照导出
│   │   └── (hooks/services/types/utils)
│   │
│   └── risk/
│       ├── components/
│       │   ├── FeatureContent.tsx          # ★ risk FeatureContent
│       │   ├── SmartContextPanel.tsx       # ★ risk SmartContext
│       │   └── RiskMarkerAdapter.tsx
│       └── (hooks/services/types/utils)
│
├── shared/                                 # 共享内核
│   ├── components/
│   │   ├── ui/                             # shadcn/ui（11 个）
│   │   ├── quantum/                        # 量子视觉（3 个）
│   │   └── kline/                          # ★ v3 新增：K线外壳组件
│   │       ├── KLineSection.tsx            # 通用K线区域外壳
│   │       ├── KLineCollapseBar.tsx        # 折叠/展开控制条
│   │       ├── KLineWorkspace.tsx          # K线工作区（左右分栏容器）
│   │       ├── MarketInsight.tsx           # 市场消息面
│   │       ├── MarkerLegend.tsx            # markers图例
│   │       └── index.ts
│   │
│   ├── store/
│   │   ├── useGlobalStore.ts               # ★ v3：仅导航 + 布局
│   │   ├── useKLineLayoutStore.ts          # ★ v3 新增：K线布局 UI 状态
│   │   ├── useAppStore.ts
│   │   ├── useNotificationStore.ts
│   │   └── uiStore.ts
│   │
│   ├── config/
│   │   ├── domainNav.ts                    # 8 领域导航配置
│   │   ├── smartContextRegistry.ts         # ★ Smart Context 注册表
│   │   ├── featureContentRegistry.ts       # ★ FeatureContent 注册表
│   │   └── constants.ts
│   │
│   ├── hooks/
│   │   ├── useApi.ts
│   │   ├── useWebSocket.ts
│   │   ├── useKLineMarkers.ts              # ★ v3 新增：BFF 聚合 markers
│   │   └── useDebounce.ts
│   │
│   ├── types/
│   │   ├── api.ts
│   │   ├── common.ts
│   │   ├── errorCodes.ts
│   │   └── kline.ts                        # ★ KLineMarker / OverlayLine
│   │
│   ├── utils/
│   │   ├── format.ts
│   │   ├── formatters.ts
│   │   ├── cn.ts
│   │   └── markerClustering.ts             # ★ markers 聚类
│   │
│   ├── services/                           # apiClient / wsService
│   ├── theme/                              # palette / typography
│   └── styles/                             # theme.css
│
└── infrastructure/
    ├── api/
    │   ├── customInstance.ts
    │   └── generated/                      # orval 产物
    ├── cache/
    │   ├── queryClient.ts
    │   └── queryKeys.ts                    # ★ v3 分层 Query Keys
    ├── bff/                                # ★ v3 新增：BFF 聚合
    │   └── klineMarkers.ts
    ├── monitoring/                         # OpenTelemetry
    └── llm/                                # Ollama
```

### 10.2 v3 交互状态机

#### 股票切换流程（v3）

```
用户点击自选股 / 搜索选择股票
    ↓
LeftSidebar: 高亮选中项
    ↓
GlobalStore: currentSymbol = "SZ002594"
KLineDataStore: currentSymbol = "SZ002594"  ★ v3 同步业务状态
    ↓
并行更新 (3路):
  ├── CenterPanel.MarketInsight → 更新市场摘要
  ├── CenterPanel.KLineWorkspace →
  │   ├── StrategyMonitorPanel → 更新胜率矩阵/预警/信号
  │   └── KLineChartArea → 重新加载K线数据 + ★ BFF聚合markers
  ├── RightPanel.SmartContext → 根据当前领域更新内容
  └── StatusBar → 更新最后更新时间
```

#### 领域切换流程（v3）

```
用户点击 TopBar 领域导航 / LeftSidebar 功能模块
    ↓
GlobalStore: currentDomain = "factor"
    ↓
并行更新 (3路):
  ├── TopBar → 高亮当前领域
  ├── CenterPanel.FeatureContent → 渲染因子的FeatureContent
  │   └── (如果需要) KLineWorkspace.StrategyMonitorPanel → 更新策略相关数据
  └── RightPanel.SmartContext → 切换到 FactorAnalysisPanel
      (无页面刷新！仅组件替换，从 domains/factor/components/ 加载)
```

### 10.3 v3 拖拽调整尺寸

以下分隔线支持拖拽调整相邻区域的尺寸：

| 分隔线位置 | 调整方向 | 影响区域 | v3 约束 |
|-----------|---------|---------|---------|
| MarketInsight ↔ KLineWorkspace | 垂直 | MarketInsight 高度 | 0 ~ 200px |
| KLineWorkspace ↔ FeatureContent | 垂直 | KLineWorkspace vs FeatureContent 高度比 | KLine min:300, Feature min:200 |
| StrategyMonitor ↔ KLineChart | 水平 | 左右分栏宽度比 | 28% ~ 55% |

---

## 十一、响应式与适配策略

### 11.1 v3 断点定义（自适应优化）

| 断点 | 宽度 | LeftBar | Center | RightBar | 布局策略 |
|------|------|---------|--------|----------|---------|
| **≥1440px** | Full HD+ | `w:auto, min:200, max:280` | flex:1 | `w:auto, min:240, max:360` | 三栏完整 |
| **1280~1439px** | Laptop | `w:auto, min:200, max:240` | flex:1 | `w:auto, min:240, max:300` | 三栏稍窄 |
| **1024~1279px** | Tablet-L | `w:auto, min:200` | flex:1 | 折叠 | 右侧折叠到浮层 |
| **768~1023px** | Tablet-P | 图标模式(48px) | flex:1 | 隐藏 | 左侧变图标栏 |
| **<768px** | Mobile | 隐藏 | 100vw | 隐藏 | 单栏全屏 |

### 11.2 小屏幕降级方案

当右侧面板折叠时，Smart Context 内容以 **Bottom Sheet（底部抽屉）** 或 **Modal（弹窗）** 的形式呈现。

---

## 十二、实施路线图

### Phase 1: DDD v2 架构对齐 + 布局骨架（Week 1-2）

- [ ] 创建 `shared/components/kline/`（KLineSection/CollapseBar/Workspace/MarketInsight/MarkerLegend）
- [ ] 创建 `shared/store/useKLineLayoutStore.ts` + `useGlobalStore.ts`（精简版）
- [ ] 创建 `shared/types/kline.ts` + `shared/utils/markerClustering.ts`
- [ ] 创建 `shared/config/smartContextRegistry.ts` + `featureContentRegistry.ts`
- [ ] 创建 `infrastructure/cache/queryKeys.ts`（分层 Query Keys）
- [ ] 创建 `infrastructure/bff/klineMarkers.ts`
- [ ] 创建 `domains/market-data/store/useKLineDataStore.ts`
- [ ] 实现 `app/components/AppLayout.tsx`（三栏三段式 + 自适应）
- [ ] 集成 `react-resizable-panels`（3 条可拖拽分隔线）

### Phase 2: 左侧栏 + 右侧设置区（Week 2-3）

- [ ] 实现 `WatchlistSection`（搜索 + 虚拟列表 + 股票项）
- [ ] 连接富途API获取自选股实时行情
- [ ] 实现 `QuickActionsSection`（4 个快捷按钮）
- [ ] 实现 `ModulesSection`（9 个模块入口 + 当前高亮）
- [ ] 实现右侧 `SettingsSection`（主题/语言/笔记）
- [ ] 实现 `SmartContextContainer` 框架（Suspense + 注册表）

### Phase 3: 中间栏核心工作区（Week 3-5）

- [ ] 实现 `MarketInsight`（新闻摘要 + 快讯 ticker）
- [ ] 实现 `KLineWorkspace` 左右分栏（自适应）
- [ ] 实现 `StrategyMonitorPanel`（4 个子面板：胜率/指标/预警/信号）
- [ ] 集成 Lightweight Charts v5 到 `KLineChartArea`
- [ ] 实现 `KLineToolbar`（指标/周期/工具）
- [ ] 实现 `MarkerRenderer` + `OverlayLineRenderer`（★ BFF 聚合）
- [ ] 实现跨分栏联动（点击信号 → K 线定位）
- [ ] 集成 WebSocket 实时数据流

### Phase 4: 8领域 FeatureContent + SmartContext（Week 5-9）

每对（FeatureContent + SmartContext）并行开发：
- [ ] Week 5: market-data（详细行情 + 股票详情卡片）
- [ ] Week 6: factor（因子筛选表格 + 因子分析面板）
- [ ] Week 7: strategy（策略编辑器 + 策略上下文面板）
- [ ] Week 8: backtest（回测配置结果 + 结果面板）
- [ ] Week 9: portfolio + monitor + report + risk（剩余 4 领域）

### Phase 5: 后端 BFF + 数据流（Week 9-10）

- [ ] 后端实现 `applications/kline/services.py`（KLineMarkerApplicationService）
- [ ] 后端实现 `GET /api/v1/market_data/kline/{code}/markers` 端点
- [ ] 后端编排 6 个领域（factor/portfolio/risk/backtest/strategy/alert）
- [ ] 后端 Redis 缓存（5s TTL）
- [ ] 前端 `useKLineMarkers` 端到端验证

### Phase 6: 打磨 & 上线（Week 10-12）

- [ ] 性能优化（虚拟滚动、memo、query 优化、BFF 缓存）
- [ ] 交互打磨（动画过渡、hover 效果、快捷键）
- [ ] 响应式适配（断点测试、小屏幕降级）
- [ ] E2E 测试（8 领域切换 + 股票切换 + 所有面板交互）
- [ ] 性能测试（markers > 1000 时 60fps、内存占用、WebSocket 延迟）
- [ ] 无障碍审计（WCAG AA 合规检查）

---

## 附录：设计决策记录 ADR

### ADR-v3-UI-001: 自适应尺寸（不写死 px）

**状态**: 已接受 (2026-06-17)

**背景**:
- v2 写死了大量 px（TopBar 56px, LeftSidebar 260px, RightPanel 300px, MarketInsight 80px）
- 用户明确要求"所有大模块都不要写死UI框大小，UI大小是根据里面的UI组件按钮自动扩展展开大小的"

**决策**:
v3 所有大模块采用自适应尺寸：
1. `w:auto, h:auto`（按内容自动扩展）
2. 仅设置 `min-w/min-h` 保证可用性，`max-w/max-h` 防止过大
3. 按钮 `h:auto, px:12px, py:6px`

**后果**:
- ✅ 满足用户"不写死 UI 框大小"要求
- ✅ 不同分辨率自适应
- ⚠️ 需要更精细的 CSS 控制（flex/min/max 组合）

### ADR-v3-UI-002: 保持 v2 三栏三段式布局

**状态**: 已接受 (2026-06-17)

**背景**:
- v2 的三栏三段式布局（LeftSidebar 三段 / CenterPanel 三段 / RightPanel 两段）成熟
- v2 的 K 线左右分栏（StrategyMonitor LEFT + KLineChart RIGHT）是核心差异化
- v2 的 Smart Context 智能上下文理念创新

**决策**:
v3 保持 v2 的布局理念，仅做以下调整：
1. 尺寸从固定 px 改为自适应
2. 组件归属从扁平 `components/` 改为领域专属 `domains/{x}/components/`
3. K 线 markers 从前端聚合改为 BFF 聚合
4. 状态管理从单一 GlobalStore 拆分为 3 个 Store

**后果**:
- ✅ 保持 v2 的布局优势和用户体验
- ✅ 对齐 DDD v2 架构
- ✅ 满足自适应尺寸要求
- ⚠️ 组件迁移工作量较大

### ADR-v3-UI-003: Smart Context 组件归属领域目录

**状态**: 已接受 (2026-06-17)

**背景**:
- v2 的 Smart Context 组件在扁平 `components/right-panel/smart-context/` 目录
- DDD v2 §6 要求各领域组件归属 `domains/{x}/components/`

**决策**:
v3 将 Smart Context 组件迁移到领域目录：
1. `domains/market-data/components/SmartContextPanel.tsx`
2. `domains/factor/components/SmartContextPanel.tsx`
3. ...（8 领域各有）
4. 通过 `shared/config/smartContextRegistry.ts` 统一注册和懒加载

**后果**:
- ✅ DDD v2 合规，领域边界清晰
- ✅ 组件可独立测试
- ⚠️ 需要注册表统一管理

### ADR-v3-UI-004: K 线 markers 采用 BFF 聚合

**状态**: 已接受 (2026-06-17)

**背景**:
- v2 的 MarkerRenderer 直接 import 5 个领域的 queryKeys，违反 DDD v2 §8.2
- 前端跨领域 import 导致组件耦合

**决策**:
v3 采用 DDD v2 §4.4 方案 A（后端 BFF 聚合）：
1. 前端 `useKLineMarkers(symbol)` 调用单一 BFF 接口
2. 后端 `applications/kline/services.py` 编排 6 个领域
3. 前端不跨领域 import

**后果**:
- ✅ DDD 合规
- ✅ HTTP 请求数从 5 个减少到 1 个
- ⚠️ 需要后端实现 BFF 接口

### ADR-v3-UI-005: K 线状态拆分为 UI 状态 + 业务状态

**状态**: 已接受 (2026-06-17)

**背景**:
- v2 的 GlobalStore 混了导航状态、布局状态、K 线状态、watchlist 状态
- DDD v2 §4.3 明确要求拆分

**决策**:
v3 将 K 线状态拆分为两个 Store：
1. `shared/store/useKLineLayoutStore.ts` — UI 状态（折叠/高度/markerFilters）
2. `domains/market-data/store/useKLineDataStore.ts` — 业务状态（symbol/period/adjustment/indicators）

**后果**:
- ✅ UI 状态与业务状态分离
- ✅ useKLineLayoutStore 可被 8 领域共享
- ⚠️ 需要同步两个 Store 的 currentSymbol

---

**文档版本**: V7.0 - Smart Workspace v3 UI 线框设计（DDD v2 对齐版）
**最后更新**: 2026-06-17
**作者**: UI Designer Agent + Software Architect Agent
**审查者**: 待审
**状态**: 待评审
**配套文档**:
- [10_渲染架构设计_SmartWorkspace_v3.md](./10_渲染架构设计_SmartWorkspace_v3.md)（v3 渲染架构）
- [前端DDD架构与各领域设计-v2.md](../API架构升级/前端DDD架构与各领域设计-v2.md)（前端架构 V2）
- [09_UI线框设计_SmartWorkspace_v2.md](./09_UI线框设计_SmartWorkspace_v2.md)（v2 前版 UI 线框）
- [08_8领域UI线框设计稿V2.md](./08_8领域UI线框设计稿V2.md)（8 领域线框 V2，自适应尺寸参考）

---

## 下一步行动

1. **设计评审**: 与产品经理、前端 Leader 评审 v3 三栏三段式 + 自适应尺寸 + DDD v2 合规
2. **技术验证**: 验证自适应尺寸方案（Tailwind flex + min/max-w/h）+ BFF 聚合端到端
3. **后端 BFF**: 实现 `GET /api/v1/market_data/kline/{code}/markers` 聚合接口
4. **原型制作**: Figma 高保真原型，重点展示三栏三段式 + 自适应 + DDD v2 合规
5. **开发启动**: 按照 Phase 1-6 实施路线图启动

**预期成果**:
- 三栏三段式 + 自适应尺寸的量化交易平台界面
- K 线中枢 + 胜率矩阵 + 新闻消息面三位一体
- 8 领域智能上下文 RightPanel（DDD v2 合规）
- K 线 markers BFF 聚合（DDD v2 §4.4 方案 A）
- 与 DDD v2 架构完全对齐
