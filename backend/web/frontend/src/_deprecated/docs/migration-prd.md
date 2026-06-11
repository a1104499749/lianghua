# 量化回测平台 — Vanilla JS → React 迁移 PRD

> 版本: v1.0  
> 日期: 2025-07-16  
> 作者: Alice (Product Manager)  
> 状态: 待评审

---

## 一、项目信息

| 项目 | 内容 |
|------|------|
| 项目名称 | `quant_backtest_migration` |
| 源技术栈 | Vanilla JS + HTML/CSS + Lightweight Charts + Chart.js |
| 目标技术栈 | Vite + React 18 + TypeScript + MUI v5 + Tailwind CSS + Lightweight Charts |
| 迁移阶段 | 功能全覆盖验证 |
| 原始需求 | 确保 React 前端功能 100% 覆盖旧版 Vanilla JS |

---

## 二、产品目标

1. **功能全覆盖**: React 前端实现旧版全部 53 项功能，无遗漏
2. **架构统一**: 消除旧版 Tab 切换混乱（中央面板 vs 侧面板），建立一致交互模型
3. **专业增强**: 引入 WebV1 KLineView 的高级特性（多图表类型、绘图工具、十字光标联动等）

---

## 三、功能覆盖核对表（53 项）

### 左面板 (Left Panel)

| # | 功能 | 状态 | 说明 |
|---|------|------|------|
| 1 | 股票列表（代码+名称+实时价格+删除按钮+刷新） | ✅ | StockList + StockCard + useStocks hook。**但实时价格未显示** |
| 2 | 股票搜索（代码/名称模糊搜索+搜索下拉建议+键盘导航） | ✅ | StockSearch 完整实现键盘导航和下拉建议 |
| 3 | 模块选择器（8个模块标签切换） | ❌ | 旧版左面板有模块选择器，React 已移至右面板 Tab。**左面板无此控制** |
| 4 | WebSocket 连接状态指示器（在左面板底部） | ❌ | wsService + useWebSocket 已实现，但**无可见的状态指示灯** |

### 中央面板 — K线 (Center Panel — K-Line)

| # | 功能 | 状态 | 说明 |
|---|------|------|------|
| 5 | K线图（lightweight-charts）+ 成交量图 + 指标图 + 子图容器 | ✅ | KLineView → KLineChart（主图）+ SubChart（子图）。指标叠加已有 overlayLines |
| 6 | 图表工具栏（全屏、重置缩放、叠加股票按钮） | ⚠️ | KLineToolbar 有按钮但**全屏和重置缩放仅 UI 框架，无实际功能逻辑** |
| 7 | 多数据叠加控件（叠加股票 chips + 叠加模式选择器） | ✅ | overlayStocks chips 在 KLineView header 中显示，模式通过 overlayStockState.mode 管理 |
| 8 | 数据信息栏（数据条数、来源、更新时间） | ✅ | KLineView 底部 info bar，显示条数/来源/更新时间/叠加指标数/叠加股票数 |

### 中央面板 — 回测 (Center Panel — Backtest)

| # | 功能 | 状态 | 说明 |
|---|------|------|------|
| 9 | 回测配置表单（股票+策略+快慢线+均线类型+周期+日期+资金） | ✅ | BacktestConfig 组件 |
| 10 | 回测进度条（WebSocket 实时进度） | ❌ | BacktestPanel 无进度条。旧版有 progress bar + 百分比 + 详情文字 |
| 11 | 回测结果展示（总收益率/胜率/最大回撤/夏普比率/交易次数/盈利交易） | ✅ | BacktestPanel 的 MetricCard 网格 |
| 12 | 权益曲线 Chart.js 图表 | ⚠️ | EquityCurve 组件存在，但**使用 lightweight-charts 而非 Chart.js** |
| 13 | 交易记录表格（回测生成的交易列表） | ✅ | TradeHistory 组件 |

### 中央面板 — 预警 (Center Panel — Alert)

| # | 功能 | 状态 | 说明 |
|---|------|------|------|
| 14 | 预警规则列表表格（代码/名称/条件/状态/时间/操作） | ✅ | AlertPanel 卡片形式（非表格但功能等价位） |
| 15 | 触发历史表格（时间/股票/规则/触发值/状态） | ✅ | AlertHistory 组件 |
| 16 | 创建预警 Modal（股票代码/规则名称/指标类型/条件/阈值） | ✅ | AlertRuleForm（Collapse 展开形式）+ ConditionBuilder |

### 中央面板 — 仪表盘 (Center Panel — Dashboard)

| # | 功能 | 状态 | 说明 |
|---|------|------|------|
| 17 | 快速统计（监控股票数/预警规则数/今日触发数） | ✅ | WatchlistMonitor 组件 |
| 18 | 最近预警列表 | ✅ | RecentAlerts 组件 |
| 19 | 回测表现摘要 | ✅ | BacktestSummary 组件 |
| 20 | 快捷操作按钮（获取数据/快速回测/异常检测/行业分析） | ❌ | DashboardPanel **缺少快捷操作区** |

### 中央面板 — 统计 (Center Panel — Stats)

| # | 功能 | 状态 | 说明 |
|---|------|------|------|
| 21 | 股票选择器 + 粒度标签（1/5/30/60分/日/周/月线） | ✅ | useStockStore.currentStock + GranularitySelector |
| 22 | 时间范围选择（近30/90/1年/3年 + 自定义日期） | ⚠️ | GranularitySelector 有预设范围但**缺少自定义日期输入** |
| 23 | 量能统计卡片（平均成交量/最大量/量比） | ✅ | StatsPanel 成交量统计区 |
| 24 | 价格统计卡片（当前价/最高/最低/振幅） | ✅ | StatsPanel 价格统计区（还多了均价和价格区间） |
| 25 | 资金流向卡片（主力净流入/散户净流入/资金流入比） | ⚠️ | 有主力净流入和流入占比，**缺少散户净流入** |
| 26 | 异常事件卡片（总异常数/量价背离/极端量能） | ✅ | StatsPanel 异常检测区（还多了价格突变） |
| 27 | 成交量分布图表 + 价格走势图表（Chart.js） | ⚠️ | DistributionChart 组件存在但未确认图表库；**价格走势图未独立显示** |
| 28 | 多空分析（看多/看空信号列表） | ✅ | StatsPanel bull_signals/bear_signals 渲染 |

### 中央面板 — 因子 (Center Panel — Factor)

| # | 功能 | 状态 | 说明 |
|---|------|------|------|
| 29 | 因子列表侧边栏 + 因子选择器 | ✅ | FactorList + selectedFactor 状态 |
| 30 | 因子值图表、IC 时序图、分层收益对比图、因子衰减分析图 | ✅ | ICAnalysis / LayeredBacktest / FactorDecay 组件 |
| 31 | 多因子选股器（因子选择+权重+等权/IC加权+选股数） | ⚠️ | useStockPicker 支持但**前端UI 缺少多因子组合配置（权重自定义、因子增删）** |

### 中央面板 — 交易记录 (Center Panel — Trades)

| # | 功能 | 状态 | 说明 |
|---|------|------|------|
| 32 | 交易统计摘要（总笔数/买入笔数/卖出笔数/日期范围） | ⚠️ | 有 total_count/buy_count/sell_count，**缺少日期范围显示** |
| 33 | 按股票统计表格（代码/名称/次数/买入金额/卖出金额/净额） | ❌ | TradePanel **缺少按股票聚合统计表** |
| 34 | 交易明细表格 + 筛选（类型、日期范围）+ 分页 | ⚠️ | 有交易明细表，**缺少类型筛选和日期筛选 UI**，分页待确认 |
| 35 | 同步 JSON 到 SQL 按钮 | ✅ | TradePanel 的"同步"按钮 |

### 中央面板 — 财务分析 (Center Panel — Finance)

| # | 功能 | 状态 | 说明 |
|---|------|------|------|
| 36 | 财务数据同步/刷新按钮 | ✅ | FinancePanel 的"同步"按钮 |
| 37 | 报表标签（利润表/资产负债表/现金流量表/公司概况） | ✅ | FinancePanel 5个 Tab |
| 38 | 四张报表表格展示 | ✅ | FinanceTable 通用表格组件 |
| 39 | 趋势图表（营收/利润/现金流/EPS 趋势 Chart.js） | ❌ | FinancePanel **缺少趋势图区域** |

### 中央面板 — 公告 + 基本信息 (Center Panel — Announcement + Basic Info)

| # | 功能 | 状态 | 说明 |
|---|------|------|------|
| 40 | 公告信息列表 | ❌ | **完全缺失，无对应组件** |
| 41 | 基本信息卡片（股票名称/代码/板块/总市值/市盈率/市净率） | ⚠️ | 部分信息在 FinancePanel profile tab，**缺少板块**字段 |

### 右面板 (Right Panel)

| # | 功能 | 状态 | 说明 |
|---|------|------|------|
| 42 | 快捷操作面板（一键获取数据/一键回测/统计分析按钮） | ❌ | **完全缺失。旧版右面板首个 Tab** |
| 43 | 策略库列表（MA均线交叉/多周期MA/MACD金叉/RSI反转） | ⚠️ | BacktestPanel 的 Config 里有策略下拉，但**不是侧边策略库展示** |
| 44 | 数据状态展示（最后获取时间/数据条数/已加载K线类型） | ❌ | **完全缺失** |
| 45 | 回测摘要（总收益率/胜率/最大回撤/夏普比率 右侧摘要） | ⚠️ | BacktestPanel 在右面板显示结果，但不是"摘要卡片"形式 |
| 46 | 最近交易列表（右侧面板最近交易） | ❌ | **缺少。BacktestSummary 在Dashboard中但不显示最近交易明细** |
| 47 | 策略分析（策略类型/参数/适用市场/描述） | ❌ | **完全缺失。旧版右面板第三个Tab** |
| 48 | 风控设置（预设方案/止损/止盈/仓位管理/回撤控制/集中度控制） | ✅ | RiskPanel 完整实现 |
| 49 | 用户笔记（笔记编辑 + 历史笔记列表） | ❌ | **完全缺失** |
| 50 | 指标参数面板（MA/EMA/布林/MACD/RSI/KDJ/ATR/WR/CCI/DMI/BIAS/TRIX/DMA/ROC） | ✅ | IndicatorConfig 支持全部 13 种指标参数配置 |

### 全局 (Global)

| # | 功能 | 状态 | 说明 |
|---|------|------|------|
| 51 | 顶部导航栏（Logo、标题、当前时间、WebSocket状态） | ⚠️ | Header 有 Logo+标题+时间，**缺少 WebSocket 状态指示器** |
| 52 | 删除股票确认 Modal（含数据删除统计） | ❌ | StockCard 有 onDelete 但**无确认弹窗**，旧版有带数据统计的确认 Modal |
| 53 | Loading Overlay + Toast 通知容器 | ✅ | useAppStore 管理 toasts + loadingText |

### 覆盖统计

| 状态 | 数量 | 占比 |
|------|------|------|
| ✅ 已覆盖 | 28 | 52.8% |
| ⚠️ 部分覆盖 | 14 | 26.4% |
| ❌ 缺失 | 11 | 20.8% |
| **总计** | **53** | **100%** |

---

## 四、架构差异分析

### 4.1 中央面板 vs 侧面板 Tab 切换

| 维度 | 旧版 Vanilla JS | 新版 React |
|------|----------------|------------|
| 模块导航 | 左面板模块选择器（8模块） | 右面板 MUI Tabs（9模块） |
| 中央面板 | 所有模块内容在中央面板切换显示 | 中央面板固定显示 KLineView |
| K线可见性 | 切换模块后 K线图隐藏 | K线图始终可见 |
| 回测/预警/统计等 | 在中央面板大屏展示 | 在右面板 320px 窄栏展示 |
| 公告/基本信息 | 中央面板独立 Tab | 缺失 |

**影响分析**:  
- ✅ 新版 K线始终可见，适合以图表为中心的分析工作流  
- ❌ 回测、统计、财务等模块在 320px 侧栏显示空间严重受限，信息密度下降  
- ❌ 旧版中央面板 Tab 布局更适合多模块深度操作（如表单填写、大表格查看）

### 4.2 数据流架构

| 维度 | 旧版 | 新版 |
|------|------|------|
| 状态管理 | 全局变量 + DOM 事件 | Zustand stores (useAppStore, useStockStore, useIndicatorStore) |
| 数据获取 | 全局 fetch 函数 | React Query (@tanstack/react-query) |
| WebSocket | 全局 ws 对象 + 手动回调 | wsService 单例 + useWebSocket hook |
| 图表通信 | 全局变量 canvasSync | KLineView 内 props 传递 |

### 4.3 组件粒度

旧版是单页 HTML 加载 12 个 JS 文件，新版是 20+ feature 模块 + 10 个服务层。新版组件化程度高，但部分功能被"简化"迁移（如 Dashboard 缺快捷操作、Trades 缺按股票统计等）。

---

## 五、WebV1 KLineView 增强功能清单

基于 `I:/Project/WebV1/src/features/stock/components/KLineView/` 源码分析，WebV1 已实现 Phase 1+2（布局重构 + 图表类型系统），以下为当前 `I:/Project/lianghua/web/frontend/src/features/kline/` 的差距：

### 5.1 Phase 1 — 布局与联动（WebV1 已完成，当前缺失）

| # | WebV1 功能 | 当前 React 状态 | 说明 |
|---|-----------|----------------|------|
| V1 | CanvasSyncManager（十字光标全局联动） | ❌ | 当前多 Chart 实例无同步 |
| V2 | MainPanel（K线 + 成交量内嵌底部） | ❌ | 成交量作为 SubChart 但无内嵌 |
| V3 | PanelContainer + PanelSeparator（可拖拽面板） | ❌ | 固定比例，无法拖拽 |
| V4 | OHLCVBar 十字光标联动增强 | ⚠️ | 有 OHLCVBar 但未与光标联动 |
| V5 | SubPanel 接入同步管理器 | ❌ | SubChart 独立渲染不联动 |

### 5.2 Phase 2 — 图表类型（WebV1 已完成，当前缺失）

| # | WebV1 功能 | 当前 React 状态 | 说明 |
|---|-----------|----------------|------|
| V6 | 7种图表类型适配器（Candlestick/HollowCandle/OHLCBar/Line/Area/HeikinAshi/TimeShare） | ⚠️ | 仅 ChartTypeSelector 切换 candle/line/area/hollow/ohlc（5种），**缺少 HeikinAshi 和 TimeShare 分时图** |
| V7 | ChartTypeRegistry 注册表 | ⚠️ | 有 ChartTypeSelector 但无注册表模式 |
| V8 | TimeShareAdapter 分时图（面积+均价线+交易时段处理） | ❌ | **完全缺失。A股核心场景** |
| V9 | 兼容性矩阵（指标与图表类型约束） | ❌ | 无约束，所有指标对全图表类型可用 |

### 5.3 Phase 3+4 — 指标增强 + 绘图工具（WebV1 已完成，当前缺失）

| # | WebV1 功能 | 当前 React 状态 | 说明 |
|---|-----------|----------------|------|
| V10 | DrawingToolbar + DrawingLayer（画线工具） | ❌ | **完全缺失** |
| V11 | IndicatorConfigPanel（Popover 参数面板） | ❌ | 当前 IndicatorConfig 是右面板完整页，非 Popover |
| V12 | IndicatorPresetManager（指标预设组合） | ❌ | 无预设方案 |
| V13 | ComparisonPanel（多股票对比） | ⚠️ | overlay stocks 部分覆盖但不支持归一化对比 |
| V14 | StrategyLegend（浮动策略图例） | ❌ | 无此功能 |
| V15 | MarketConfig/MarketRegistry（市场配置） | ❌ | 无市场差异化配置 |
| V16 | KlineSettingsPanel（图表设置面板） | ❌ | 无设置面板 |
| V17 | useBacktestSignals（回测信号 K线叠加） | ❌ | **回测信号不叠加到 K线上** |
| V18 | SubIndicatorSelector（副图指标切换器） | ❌ | SubChart 固定渲染所有独立指标 |

---

## 六、优先级排序

### P0 — 必须立即修复（功能性缺失，影响核心使用）

| # | 功能 | 当前状态 | 工作量估计 | 负责模块 |
|---|------|---------|-----------|---------|
| P0-1 | WebSocket 连接状态指示器（Header） | 缺失 | 小 (0.5d) | Header |
| P0-2 | 删除股票确认 Modal（含数据统计） | 缺失 | 中 (1d) | StockList |
| P0-3 | 公告信息列表 | 缺失 | 中 (1.5d) | 新组件 announcement/ |
| P0-4 | 基本信息卡片（含板块字段补齐） | 部分 | 小 (0.5d) | FinancePanel |
| P0-5 | 财务趋势图表（营收/利润/现金流/EPS） | 缺失 | 中 (1.5d) | FinancePanel |
| P0-6 | 交易记录 — 按股票统计表格 | 缺失 | 中 (1d) | TradePanel |
| P0-7 | 交易记录 — 类型筛选 + 日期筛选 + 分页 | 部分 | 中 (1.5d) | TradePanel |
| P0-8 | 回测进度条（WebSocket 实时进度） | 缺失 | 中 (1.5d) | BacktestPanel |
| P0-9 | 用户笔记（编辑器 + 历史列表） | 缺失 | 中 (1.5d) | 新组件 notes/ |

### P1 — 应尽快补齐（影响用户体验和完整性）

| # | 功能 | 当前状态 | 工作量估计 | 负责模块 |
|---|------|---------|-----------|---------|
| P1-1 | 快捷操作面板（一键获取数据/回测/统计） | 缺失 | 中 (1.5d) | DashboardPanel 或新组件 |
| P1-2 | 策略库侧边展示（策略列表卡片） | 部分 | 小 (0.5d) | BacktestPanel |
| P1-3 | 数据状态展示（最后获取/K线类型） | 缺失 | 小 (0.5d) | Dashboard 或独立组件 |
| P1-4 | 策略分析（类型/参数/适用市场/描述） | 缺失 | 中 (1d) | 新组件 strategy-analysis/ |
| P1-5 | 最近交易列表（右侧面板） | 缺失 | 小 (0.5d) | DashboardPanel |
| P1-6 | 股票列表实时价格显示 | 缺失 | 中 (1d) | StockCard |
| P1-7 | 资金流向 — 散户净流入补充 | 部分 | 小 (0.5d) | StatsPanel |
| P1-8 | 多因子选股 UI 完善（权重自定义） | 部分 | 中 (1d) | FactorPanel |
| P1-9 | 统计自定义日期范围输入 | 部分 | 小 (0.5d) | GranularitySelector |

### P2 — 可后续迭代（增强和 WebV1 高级特性）

| # | 功能 | 当前状态 | 工作量估计 | 说明 |
|---|------|---------|-----------|------|
| P2-1 | K线全屏/重置缩放按钮功能逻辑 | 部分 | 小 (0.5d) | KLineToolbar |
| P2-2 | WebV1 Phase 1: 面板联动 + 成交量内嵌 | 缺失 | 大 (3d) | KLineView 重构 |
| P2-3 | WebV1 Phase 1: 可拖拽面板分隔条 | 缺失 | 中 (1d) | PanelSeparator |
| P2-4 | WebV1 Phase 2: TimeShare 分时图 | 缺失 | 大 (3d) | chartTypes/ |
| P2-5 | WebV1 Phase 2: HeikinAshi + 兼容性矩阵 | 缺失 | 中 (1.5d) | chartTypes/ |
| P2-6 | WebV1 Phase 3: 指标参数 Popover 面板 | 缺失 | 中 (2d) | IndicatorConfigPanel |
| P2-7 | WebV1 Phase 3: 指标预设方案管理 | 缺失 | 中 (1.5d) | IndicatorPresetManager |
| P2-8 | WebV1 Phase 4: 绘图工具系统 | 缺失 | 大 (5d) | DrawingToolbar/DrawingLayer |
| P2-9 | MarketConfig 市场差异化配置 | 缺失 | 中 (2d) | markets/ |
| P2-10 | 回测信号 K线叠加 | 缺失 | 中 (1.5d) | useBacktestSignals |
| P2-11 | WebV1 十字光标全局联动 | 缺失 | 大 (2d) | CanvasSyncManager |
| P2-12 | 模块选择器回到左面板（可选） | 通过 | 小 (0.5d) | LeftPanel |

---

## 七、工作量总览

| 优先级 | 项数 | 总预估工作量 |
|--------|------|------------|
| P0 | 9 项 | ~10.5 人天 |
| P1 | 9 项 | ~8 人天 |
| P2 | 12 项 | ~23 人天 |
| **合计** | **30 项** | **~41.5 人天** |

---

## 八、UI 设计稿（布局建议）

```
┌──────────────────────────────────────────────────────────┐
│ Header: 📊 Lianghua 量化分析平台  │ 时间 │ 🟢 WebSocket │
├────────┬───────────────────────────────┬──────────────────┤
│LeftPnl │         CenterPanel           │    RightPanel    │
│ 260px  │         flex:1                │     340px        │
├────────┤                               │                  │
│Search  │   ┌───────────────────────┐   │ [回测|预警|统计  │
│        │   │    OHLCV Bar          │   │  风险|因子|交易  │
│Stock   │   ├───────────────────────┤   │  财务|仪表盘]    │
│List    │   │                       │   │                  │
│        │   │    KLineChart         │   │  (Tab内容)       │
│  • SH  │   │    (主图+叠加指标)     │   │                  │
│  • SZ  │   │    + Volume 嵌入      │   │                  │
│        │   ├───────────────────────┤   │                  │
│Refresh │   │    SubChart 1 (MACD)  │   │                  │
│        │   ├───────────────────────┤   │                  │
│[快捷   │   │    SubChart 2 (RSI)   │   │                  │
│ 操作]  │   ├───────────────────────┤   │                  │
│        │   │ 数据: 500条 │ 更新:.. │   │                  │
└────────┴───────────────────────────────┴──────────────────┘
```

建议改动:
1. LeftPanel 底部增加「快捷操作」区（替代旧版右面板快捷操作）
2. RightPanel 宽度从 320px 扩至 340px，改善信息密度
3. Header 增加 WebSocket 状态灯

---

## 九、Open Questions

1. **Layout 取舍**: 回测/统计/财务等模块放在 340px 侧栏是否足够？是否需要支持"弹出到中央面板"模式？
2. **WebV1 KLineView 合并策略**: 是分阶段 cherry-pick 还是整体替换当前 KLineView？
3. **Chart.js 迁移**: 旧版多处使用 Chart.js（权益曲线/成交量分布/价格走势/财务趋势），新版是否统一用 lightweight-charts 还是保留 Chart.js？
4. **用户笔记存储**: 笔记存储方案（localStorage / 后端 API）？
5. **公告数据源**: 公告信息从哪个 API 获取？后端是否已实现？
