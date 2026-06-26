# 增量PRD：持仓UI优化 + 交易记录统计增强

**文档版本**: v1.0  
**创建日期**: 2025-01-18  
**产品经理**: 许清楚  
**项目**: 量化投资分析平台

---

## 1. 项目信息

### 1.1 项目概述
- **项目名称**: portfolio-trade-enhance
- **编程语言**: TypeScript + React + Vite + MUI
- **原始需求**: 优化持仓列表UI显示、新增交易记录按股票统计视图、修复交易筛选BUG

### 1.2 需求来源
- 用户反馈：持仓列表显示异常、UI布局不合理
- 功能增强：交易记录需要按股票统计视图
- BUG修复：交易分类筛选无响应、日期选择体验差

---

## 2. 产品定义

### 2.1 Product Goals
1. **一致性体验**: 持仓列表与自选股保持一致的实时价格显示逻辑
2. **信息密度优化**: 利用持仓列表中间空白区域，展示更多关键信息（成本价、盈亏）
3. **数据分析增强**: 新增按股票统计视图，支持快速查看每只股票的交易概况
4. **交互体验提升**: 修复筛选BUG，优化日期选择交互

### 2.2 User Stories

1. **As a 投资者**, I want 在持仓列表中看到每只股票的实时涨跌幅, so that 我能快速判断持仓的当日表现
2. **As a 投资者**, I want 在持仓列表中看到成本价和盈亏金额/百分比, so that 我能直观了解持仓的盈利情况
3. **As a 投资者**, I want 在交易记录页面看到按股票统计的视图, so that 我能快速了解每只股票的交易频次和资金流向
4. **As a 投资者**, I want 点击交易分类后自动筛选, and 快速选择日期范围（如最近1年）, so that 我能更高效地筛选交易记录

---

## 3. 需求详细描述

### 需求1: 持仓百分比显示修正 + UI组件复用策略

#### 3.1.1 问题描述
- **现象**: 持仓列表右侧第二行显示 `+99.92%`、`-99.99%` 等异常百分比数值
- **原因**: 当前显示的是 `unrealized_pnl_pct`（浮动盈亏百分比），但计算逻辑可能有误，或者用户期望看到的是**涨跌幅%**（像自选股一样）
- **用户意图**: 持仓列表应该显示实时价格快照（当前价格 + 涨跌幅%），因为持仓和自选股都是股票列表，只是展示维度不同

#### 3.1.2 变更点
1. **数据源变更**: 
   - 当前: `HoldingsList` 通过 `useHoldings()` 获取 `holdings` 数据，包含 `current_price`、`unrealized_pnl_pct`
   - 变更后: `HoldingsList` 已通过 `klineService.getMarketSnapshot(codes)` 获取实时快照，但 `HoldingCard` 没有充分利用
   - **行动**: `HoldingCard` 应该使用实时快照数据（`snapshot[current_price]`、`snapshot[change_pct]`）来显示价格和涨跌幅

2. **显示逻辑变更**:
   - 右侧第二行: 从 `unrealized_pnl_pct` 改为 `snapshot[change_pct]`（涨跌幅%）
   - 右侧第一行: 保持 `current_price`（当前价格）

3. **组件复用策略**（回答用户问题）:
   - **结论**: **不应该**完全公用组件，但应该**抽取公共逻辑**
   - **原因**: 
     - 自选股（`StockCard`）和持仓（`HoldingCard`）的**数据结构不同**（自选股只有code/name，持仓有quantity/avg_cost/market_value等）
     - **展示维度不同**：自选股强调"快捷添加持仓"，持仓强调"持仓详情+盈亏"
     - 但**实时价格快照的获取和显示逻辑**可以复用
   - **方案**: 
     - 创建 `useMarketSnapshot(codes)` hook，供 `StockCard` 和 `HoldingCard` 共用
     - `StockCard` 和 `HoldingCard` 保持独立组件，但都调用 `useMarketSnapshot` 获取实时数据
     - 提取 `PriceChangeIndicator` 组件（显示价格+涨跌幅%的圆角标签），供两者复用

#### 3.1.3 UI设计说明
```
持仓列表项（HoldingCard）布局:
┌─────────────────────────────────────────────────────┐
│ [市场标签] 股票名称 (代码)    │ 当前价格 │ 涨跌幅% │
│ 成本价: XX.XX               │ 盈亏金额  │ 盈亏%   │
│ 持仓数量: XXX               │          │         │
└─────────────────────────────────────────────────────┘

对比自选股（StockCard）布局:
┌─────────────────────────┐
│ [市场标签] 股票名称 (代码) │ 当前价格 │ 涨跌幅% │
└─────────────────────────┘
```

#### 3.1.4 数据流说明
- **API**: 
  - `GET /api/trades/holdings` → 返回持仓列表（code, name, quantity, avg_cost, current_price, market_value, unrealized_pnl, unrealized_pnl_pct）
  - `POST /api/kline/snapshot` → 批量获取实时价格快照（code → {current_price, change_pct, change_amount}）
- **状态管理**:
  - `useHoldings()` → 获取持仓列表
  - `useMarketSnapshot(codes)` → 获取实时快照（新增hook，供StockCard和HoldingCard共用）
- **数据流**:
  1. `HoldingsList` 获取 `holdings` 数据
  2. 提取 `holdings.map(h => h.code)` 作为 `codes`
  3. 调用 `useMarketSnapshot(codes)` 获取快照
  4. 将快照数据传递给 `HoldingCard`: `snapshot={snapshot[holding.code]}`
  5. `HoldingCard` 使用 `snapshot.current_price` 和 `snapshot.change_pct` 显示

---

### 需求2: 优化持仓UI，中间增加盈亏百分比和成本

#### 3.2.1 问题描述
- **现象**: 持仓列表中间有一大块空白区域（用户截图红框标注）
- **用户意图**: 在UI中间增加"成本价"和"盈亏金额/百分比"，让持仓信息更完整

#### 3.2.2 变更点
1. **布局调整**: 
   - 当前: 3列布局（左：股票信息，中：空白，右：价格+盈亏%）
   - 变更后: 3列布局（左：股票信息，中：成本价+盈亏，右：价格+涨跌幅%）

2. **新增显示字段**:
   - 中间列第一行: `成本价: XX.XX`（来自 `avg_cost`）
   - 中间列第二行: `盈亏: +XXX.XX (+XX.XX%)`（来自 `unrealized_pnl` 和 `unrealized_pnl_pct`）
   - **注意**: 这里的盈亏百分比是**持仓盈亏**（相对于成本价），不是涨跌幅

3. **数据计算**:
   - `unrealized_pnl = (current_price - avg_cost) * quantity`
   - `unrealized_pnl_pct = (current_price - avg_cost) / avg_cost * 100`
   - **关键约束**: 计算逻辑应该和交易记录模块共享算法（可能在 `tradeService.js` 或后端 `/api/trades/holdings` 已计算好）

#### 3.2.3 UI设计说明
```
HoldingCard 新布局（3列）:
┌────────────────┬──────────────────┬─────────────────┐
│ 左列           │ 中列             │ 右列            │
│ [SH] 贵州茅台  │ 成本价: 1850.00  │ 1865.00 (+0.8%)│
│ (600519)      │ 盈亏: +1500 (+0.8│ (价格) (涨跌幅%) │
│ 持仓: 100     │                  │                 │
└────────────────┴──────────────────┴─────────────────┘

颜色规则:
- 涨跌幅%: 涨为红，跌为绿，平为灰
- 盈亏金额/百分比: 盈为红，亏为绿，平为灰
```

#### 3.2.4 数据流说明
- **数据来源**: `/api/trades/holdings` 已返回所有需要的字段
  - `avg_cost`: 成本价
  - `unrealized_pnl`: 浮动盈亏金额
  - `unrealized_pnl_pct`: 浮动盈亏百分比
  - `current_price`: 当前价格（可能过时，需用快照更新）
- **实时更新**: 通过 `useMarketSnapshot(codes)` 获取最新 `current_price` 和 `change_pct`，然后重新计算 `unrealized_pnl` 和 `unrealized_pnl_pct`
- **计算函数**: 应该在 `tradeService.js` 中导出 `calculateUnrealizedPnl(avgCost, currentPrice, quantity)` 函数，供持仓和交易记录共用

#### 3.2.5 待确认问题
- **Q1**: 后端 `/api/trades/holdings` 返回的 `current_price` 是实时价格还是昨日收盘价？
  - 如果是昨日收盘价，前端需要用快照数据替换
  - 如果是实时价格，可以直接使用，但可能需要定期刷新
- **Q2**: `unrealized_pnl_pct` 的计算基准是 `avg_cost` 还是 `prev_close`？
  - 用户截图中显示 `+99.92%` 显然不合理，需要确认计算公式

---

### 需求3: 交易记录新增"按股票统计"视图

#### 3.3.1 需求描述
- **用户意图**: 在交易记录页面新增一个"按股票统计"的视图（与现有"交易明细"、"持仓列表"并列）
- **数据**: 后端 `/api/trades/summary` 已返回 `by_stock` 数据，前端只需新增展示

#### 3.3.2 变更点
1. **视图切换**: 
   - 当前: 2个视图（交易明细、持仓列表）
   - 变更后: 3个视图（交易明细、持仓列表、**按股票统计**）

2. **新增视图内容**:
   - 表格列: 代码、名称、交易次数、买入金额、卖出金额、净额、操作（查看明细、K线叠加）
   - 数据来源: `GET /api/trades/summary?group_by=stock` → `by_stock` 数组

3. **交互功能**:
   - "查看明细"按钮: 点击后跳转到"交易明细"视图，并自动筛选该股票
   - "K线叠加"按钮: 点击后打开K线图，并叠加该股票的交易点位（未来功能，本期可先禁用或显示"即将推出"）

#### 3.3.3 UI设计说明
```
TradePanel 布局（3个视图切换）:
┌────────────────────────────────────────────────────┐
│ [交易明细] [持仓列表] [按股票统计]                   │  ← 视图切换按钮
├────────────────────────────────────────────────────┤
│ 筛选区（左侧）                                      │
│ - 交易分类: [全部][买入][卖出][分红]...              │
│ - 日期范围: [开始日期] ~ [结束日期] [快捷按钮]       │
│ - [筛选]按钮                                        │
├────────────────────────────────────────────────────┤
│ 按股票统计表格                                      │
│ ┌──────┬──────┬────────┬────────┬────────┬──────┐ │
│ │代码   │名称   │交易次数│买入金额│卖出金额│净额  │操作 │ │
│ ├──────┼──────┼────────┼────────┼────────┼──────┤ │
│ │600519│茅台  │15      │50000  │20000  │30000 │[明细]│ │
│ │000001│平安  │8       │30000  │0      │30000 │[明细]│ │
│ └──────┴──────┴────────┴────────┴────────┴──────┘ │
└────────────────────────────────────────────────────┘
```

#### 3.3.4 数据流说明
- **API**: 
  - `GET /api/trades/summary?group_by=stock&start_date=XXX&end_date=XXX`
  - 响应示例:
    ```json
    {
      "by_stock": [
        {
          "code": "600519",
          "name": "贵州茅台",
          "trade_count": 15,
          "buy_amount": 50000.00,
          "sell_amount": 20000.00,
          "net_amount": 30000.00
        }
      ]
    }
    ```
- **状态管理**:
  - `TradePanel` 组件新增 `view` state: `'details' | 'holdings' | 'by_stock'`
  - `byStockData` state: 存储按股票统计数据
- **数据流**:
  1. 用户点击"按股票统计"按钮 → `setView('by_stock')`
  2. 触发 `fetchByStockData(filter)` → 调用 `tradeService.getTradesSummary(filter)`
  3. 获取数据后更新 `byStockData` state
  4. 渲染 `ByStockTable` 组件

#### 3.3.5 组件设计
- **新增组件**: `ByStockTable.tsx`
  - Props: `data: ByStockItem[]`, `onViewDetail: (code: string) => void`, `onViewKline: (code: string) => void`
  - 使用 MUI `Table` 组件渲染表格
  - "查看明细"按钮: 调用 `onViewDetail(code)`，切换到"交易明细"视图并筛选该股票
  - "K线叠加"按钮: 调用 `onViewKline(code)`，打开K线图（本期可先禁用）

#### 3.3.6 待确认问题
- **Q1**: "K线叠加"功能本期是否需要实现？还是只留按钮，点击后显示"即将推出"？
- **Q2**: "按股票统计"视图是否需要支持排序？如按交易次数、净额排序？
- **Q3**: 是否需要在表格上方显示汇总信息？如"共X只股票，总买入Y元，总卖出Z元"？

---

### 需求4: 交易分类筛选修复 + 日期选择优化

#### 3.4.1 问题描述
- **BUG A**: 交易分类（买入/卖出/分红等）点击后没有反应
  - **原因**: `TradePanel.tsx` 中 `category` state 改变后，`useEffect` 只在 `page` 和 `useFilter` 变化时触发 `applyFilter`。分类改变时没有自动触发筛选。
  - **修复方案**: 在 `category` 变化时自动调用 `applyFilter()`，或者将 `category` 加入 `useEffect` 依赖数组

- **BUG B**: 日期选择体验不好，当前是两个空白的 date input
  - **原因**: 日期范围默认空字符串，没有默认值
  - **优化方案**: 
    - 默认填充最近一年的开始和结束日期
    - 新增快捷选择按钮: 1月、3月、6月、1年、3年、全部（开始到现在）

#### 3.4.2 变更点

##### BUG修复: 交易分类筛选
1. **问题代码** (推测):
   ```tsx
   const [category, setCategory] = useState('全部');
   
   useEffect(() => {
     applyFilter();  // 只在 page 和 useFilter 变化时触发
   }, [page, useFilter]);
   
   const handleCategoryChange = (newCategory) => {
     setCategory(newCategory);
     // BUG: 这里没有调用 applyFilter()，而且 useEffect 也没有监听 category
   };
   ```

2. **修复方案**:
   ```tsx
   useEffect(() => {
     applyFilter();  // 监听 category, startDate, endDate, page 的变化
   }, [category, startDate, endDate, page]);
   
   // 或者更简单：category 变化时直接调用 applyFilter
   const handleCategoryChange = (newCategory) => {
     setCategory(newCategory);
     applyFilter();  // 立即触发筛选
   };
   ```

##### 日期选择优化
1. **默认值**:
   - 开始日期: `moment().subtract(1, 'year').format('YYYY-MM-DD')`（一年前）
   - 结束日期: `moment().format('YYYY-MM-DD')`（今天）

2. **快捷按钮**:
   - 布局: 在日期输入框下方或右侧显示一排按钮
   - 按钮列表: `[1月, 3月, 6月, 1年, 3年, 全部]`
   - 点击逻辑: 
     - `1月`: 开始=`moment().subtract(1, 'month')`, 结束=`moment()`
     - `3月`: 开始=`moment().subtract(3, 'months')`, 结束=`moment()`
     - `6月`: 开始=`moment().subtract(6, 'months')`, 结束=`moment()`
     - `1年`: 开始=`moment().subtract(1, 'year')`, 结束=`moment()`
     - `3年`: 开始=`moment().subtract(3, 'years')`, 结束=`moment()`
     - `全部`: 开始=`'2020-01-01'`（或数据库最早日期）, 结束=`moment()`

3. **UI设计**:
   ```
   日期范围筛选:
   ┌─────────────────────────────────────────────────────┐
   │ 开始日期: [2024-01-18]  ~  结束日期: [2025-01-18]    │
   │ [1月] [3月] [6月] [1年] [3年] [全部]                │  ← 快捷按钮
   └─────────────────────────────────────────────────────┘
   ```

#### 3.4.3 数据流说明
- **状态管理**:
  - `category`: 当前选中的交易分类（'全部' | '买入' | '卖出' | '分红' | '红股' | '新股' | '转账' | '费用'）
  - `startDate`: 开始日期（string, format: 'YYYY-MM-DD'）
  - `endDate`: 结束日期（string, format: 'YYYY-MM-DD'）
  - `filter`: 计算属性，`{ category, start_date: startDate, end_date: endDate }`
- **筛选触发**:
  - 方案A: `category/startDate/endDate` 变化时自动触发 `applyFilter()`（推荐）
  - 方案B: 保留"筛选"按钮，但分类和日期变化时按钮变为高亮（提示用户点击）
- **推荐方案**: 方案A（自动筛选），因为用户期望点击分类后立即看到结果

#### 3.4.4 待确认问题
- **Q1**: 日期快捷按钮的"全部"应该从什么时候开始？是从数据库最早交易日期，还是固定从2020-01-01开始？
- **Q2**: 是否需要在快捷按钮上方显示"已选择: 最近1年"这样的提示文字？
- **Q3**: 如果用户手动选择日期，快捷按钮的状态如何反馈？（如：不高亮任何按钮，或高亮匹配的按钮）

---

## 4. 组件复用策略（回答用户核心问题）

### 4.1 用户问题回顾
> "持仓和自选股的UI组件是否应该公用？还是持仓需要单独写一个UI组件？"

### 4.2 分析与结论

#### 不应该完全公用组件，但应该抽取公共逻辑和公共UI组件

**原因**:
1. **数据结构不同**:
   - 自选股（`Stock`): `code, name, market`
   - 持仓（`Holding`): `code, name, quantity, avg_cost, current_price, market_value, unrealized_pnl, unrealized_pnl_pct`

2. **展示维度不同**:
   - 自选股: 强调"快捷添加持仓"，信息简洁（只显示价格+涨跌幅）
   - 持仓: 强调"持仓详情+盈亏"，信息丰富（显示成本价、盈亏、数量等）

3. **交互行为不同**:
   - 自选股: 点击后可能跳转到K线图，或显示"添加持仓"按钮
   - 持仓: 点击后可能展开详情，或显示"卖出"按钮

#### 推荐方案: 分层复用

```
组件层级结构:
┌─────────────────────────────────────────────┐
│ 公共Hook                                     │
│ `useMarketSnapshot(codes)`                   │
│ - 输入: codes[]                              │
│ - 输出: { [code]: { current_price, change_% }│
└─────────────────────────────────────────────┘
                    ↓ 被调用
┌──────────────────┐        ┌──────────────────┐
│ StockCard        │        │ HoldingCard       │
│ (自选股卡片)      │        │ (持仓卡片)         │
│ - 简洁显示        │        │ - 详细显示         │
│ - 调用            │        │ - 调用             │
│ useMarketSnapshot│        │ useMarketSnapshot  │
└──────────────────┘        └──────────────────┘
         ↓ 内部使用                 ↓ 内部使用
┌──────────────────┐        ┌──────────────────┐
│ PriceChangeIndicator          │ HoldingPnlIndicator         │
│ (公共组件)                    │ (持仓专用组件)              │
│ - 显示价格+涨跌幅%            │ - 显示盈亏金额+盈亏%        │
│ - 红涨绿跌                    │ - 红盈绿亏                  │
└──────────────────┘        └──────────────────┘
```

**复用点**:
1. **Hook复用**: `useMarketSnapshot(codes)` → `StockCard` 和 `HoldingCard` 都调用
2. **组件复用**: `PriceChangeIndicator` → 显示价格和涨跌幅的标签（自选股和持仓的右列都用到）
3. **工具函数复用**: `formatPrice(price)`, `formatChangePct(pct)`, `calculateUnrealizedPnl(...)` → 在 `tradeService.js` 或 `utils/formatters.ts` 中导出

**不复用点**:
1. **卡片组件**: `StockCard` 和 `HoldingCard` 保持独立（因为布局和交互差异大）
2. **数据结构**: 不使用统一的 `Stock` interface（持仓需要扩展字段）

### 4.3 实施步骤
1. **Step 1**: 创建 `useMarketSnapshot(codes)` hook
2. **Step 2**: 提取 `PriceChangeIndicator` 组件
3. **Step 3**: 改造 `HoldingCard`，使用 `useMarketSnapshot` 获取实时数据
4. **Step 4**: 改造 `StockCard`，也使用 `useMarketSnapshot`（如果之前是单独获取的）
5. **Step 5**: 新增 `HoldingPnlIndicator` 组件（显示盈亏金额+百分比）

---

## 5. 技术规范

### 5.1 Requirements Pool

#### P0 (Must Have)
- [ ] 修复持仓列表显示异常百分比的BUG（需求1）
- [ ] 持仓列表中间增加成本价和盈亏显示（需求2）
- [ ] 修复交易分类筛选无响应的BUG（需求4-BUG A）
- [ ] 日期选择增加默认值和快捷按钮（需求4-BUG B）

#### P1 (Should Have)
- [ ] 新增"按股票统计"视图（需求3）
- [ ] 抽取 `useMarketSnapshot` hook 和实现组件复用（需求1-组件策略）

#### P2 (Nice to Have)
- [ ] "按股票统计"视图的排序功能（需求3-待确认Q2）
- [ ] "按股票统计"视图的汇总信息（需求3-待确认Q3）
- [ ] "K线叠加"功能（需求3-待确认Q1）

### 5.2 API变更说明

#### 后端无需变更（所有数据已有）
- `GET /api/trades/holdings` → 已返回持仓数据
- `GET /api/trades/summary?group_by=stock` → 已返回按股票统计数据
- `POST /api/kline/snapshot` → 已支持批量获取实时快照

#### 前端新增/改造API调用
- 新增 `useMarketSnapshot(codes)` hook → 调用 `klineService.getMarketSnapshot(codes)`
- 改造 `HoldingsList` → 调用 `useMarketSnapshot(holdings.map(h => h.code))`
- 新增 `ByStockTable` 组件 → 调用 `tradeService.getTradesSummary(filter)`

### 5.3 文件变更清单

#### 新增文件
- `src/hooks/useMarketSnapshot.ts` → 公共hook
- `src/components/common/PriceChangeIndicator.tsx` → 公共组件
- `src/components/common/HoldingPnlIndicator.tsx` → 持仓盈亏组件
- `src/features/trades/components/ByStockTable.tsx` → 按股票统计表格
- `src/features/trades/components/TradeFilter.tsx` → 筛选组件（可选，将筛选逻辑从TradePanel抽取）

#### 改造文件
- `src/features/holdings/HoldingsList.tsx` → 使用useMarketSnapshot
- `src/features/holdings/HoldingCard.tsx` → 调整布局，显示涨跌幅+盈亏
- `src/features/stockList/StockCard.tsx` → 使用useMarketSnapshot（如果之前未使用）
- `src/features/trades/components/TradePanel.tsx` → 修复筛选BUG，增加按股票统计视图，优化日期选择

#### 删除文件
- 无

---

## 6. UI设计详细说明

### 6.1 持仓列表（HoldingCard）- 新布局

#### 当前布局（问题）
```
┌─────────────────────────────────────────────────────┐
│ [SH] 贵州茅台 (600519)            1865.00  +99.92% │
│ 持仓: 100股                      ↑异常的盈亏百分比│
└─────────────────────────────────────────────────────┘
```

#### 新布局（优化后）
```
┌─────────────────────────────────────────────────────┐
│ [SH] 贵州茅台 (600519)            1865.00  +0.80%  │
│ 成本价: 1850.00  盈亏: +1500.00    (价格)   (涨跌幅%)│
│ 持仓: 100股      (+0.81%)                      │
└─────────────────────────────────────────────────────┘

详细说明:
- 左列（宽度40%）: 
  - 第一行: [市场标签] 股票名称 (代码)
  - 第二行: 成本价: 1850.00 (灰色)
  - 第三行: 持仓: 100股 (灰色)
  
- 中列（宽度30%）:
  - 第一行: 盈亏: +1500.00 (红色，表示盈利)
  - 第二行: (+0.81%) (红色)

- 右列（宽度30%）:
  - 第一行: 1865.00 (当前价格，红色)
  - 第二行: +0.80% (涨跌幅%，红色)
```

#### 颜色规则
- **涨跌幅%** (右列): 
  - 涨 (>0): 红色 (#f44336)
  - 跌 (<0): 绿色 (#4caf50)
  - 平 (=0): 灰色 (#9e9e9e)
- **盈亏金额/百分比** (中列):
  - 盈 (>0): 红色
  - 亏 (<0): 绿色
  - 平 (=0): 灰色

### 6.2 交易记录页面（TradePanel）- 新布局

#### 当前布局
```
┌─────────────────────────────────────────────────────┐
│ [交易明细] [持仓列表]                                 │
├─────────────────────────────────────────────────────┤
│ 左侧筛选区 | 右侧表格区                               │
└─────────────────────────────────────────────────────┘
```

#### 新布局（增加"按股票统计"视图）
```
┌─────────────────────────────────────────────────────┐
│ [交易明细] [持仓列表] [按股票统计]                     │
├─────────────────────────────────────────────────────┤
│ 左侧筛选区                                           │
│ - 交易分类: [全部][买入][卖出][分红][红股][新股][转账][费用]│
│ - 日期范围: [开始] ~ [结束]                          │
│            [1月][3月][6月][1年][3年][全部]            │
│ - [筛选]按钮 (可选，如果改为自动筛选则移除)             │
├─────────────────────────────────────────────────────┤
│ 右侧内容区 (根据view切换)                            │
│ - view='details': 交易明细表格                       │
│ - view='holdings': 持仓列表                         │
│ - view='by_stock': 按股票统计表格 (新增)             │
└─────────────────────────────────────────────────────┘
```

#### "按股票统计"表格列定义
| 列名 | 字段 | 宽度 | 对齐 | 备注 |
|------|------|------|------|------|
| 代码 | code | 80px | 左 | 点击可排序 |
| 名称 | name | 100px | 左 | - |
| 交易次数 | trade_count | 80px | 右 | 点击可排序 |
| 买入金额 | buy_amount | 100px | 右 | 格式化显示（如50,000.00） |
| 卖出金额 | sell_amount | 100px | 右 | 格式化显示 |
| 净额 | net_amount | 100px | 右 | 买入-卖出，红正绿负 |
| 操作 | actions | 120px | 中 | [查看明细] [K线叠加] |

#### 操作按钮说明
- **查看明细**: 
  - 点击后: `setView('details')` + `setFilter({...filter, code: row.code})`
  - 效果: 切换到"交易明细"视图，并筛选该股票的交易记录
- **K线叠加** (本期可不实现):
  - 点击后: 打开K线图页面，并传递参数 `?code=600519&overlay_trades=true`
  - 效果: K线图上叠加该股票的交易点位（买入↓ 卖出↑）
  - 本期方案: 按钮置灰，hover显示"即将推出"，或移除按钮

### 6.3 日期快捷选择按钮

#### 布局位置
- **方案A**: 在日期输入框下方，单独一行
- **方案B**: 在日期输入框右侧，同一行
- **推荐**: 方案A（更清晰，不拥挤）

#### 按钮状态反馈
- **未选中任何快捷按钮**: 所有按钮灰色边框
- **选中某个快捷按钮**: 该按钮高亮（主色边框+背景）
- **用户手动选择日期**: 所有快捷按钮恢复未选中状态

#### 快捷按钮点击逻辑
```typescript
const handleQuickDate = (range: string) => {
  const end = moment();
  let start;
  
  switch(range) {
    case '1月': start = moment().subtract(1, 'month'); break;
    case '3月': start = moment().subtract(3, 'months'); break;
    case '6月': start = moment().subtract(6, 'months'); break;
    case '1年': start = moment().subtract(1, 'year'); break;
    case '3年': start = moment().subtract(3, 'years'); break;
    case '全部': start = moment('2020-01-01'); break; // TODO: 确认起始日期
  }
  
  setStartDate(start.format('YYYY-MM-DD'));
  setEndDate(end.format('YYYY-MM-DD'));
  setActiveQuickRange(range); // 记录当前选中的快捷按钮
  applyFilter(); // 立即触发筛选
};
```

---

## 7. 数据流详细说明

### 7.1 持仓列表数据流（需求1+需求2）

#### 数据获取流程
```
1. HoldingsList.tsx mount
   ↓
2. call useHoldings() → GET /api/trades/holdings
   → returns: holdings[{code, name, quantity, avg_cost, current_price, market_value, unrealized_pnl, unrealized_pnl_pct}]
   ↓
3. extract codes: holdings.map(h => h.code)
   ↓
4. call useMarketSnapshot(codes) → POST /api/kline/snapshot {codes}
   → returns: snapshot{600519: {current_price: 1865.00, change_pct: 0.80, change_amount: 15.00}}
   ↓
5. pass snapshot to HodingCard: snapshot={snapshot[holding.code]}
   ↓
6. HodingCard renders:
   - Right column: snapshot.current_price, snapshot.change_pct
   - Middle column: holding.avg_cost, holding.unrealized_pnl, holding.unrealized_pnl_pct
```

#### 实时刷新机制
- **方案A**: 定时刷新（如每30秒）
  - 实现: `useMarketSnapshot` 内部使用 `setInterval` 或 `useQuery` 的 `refetchInterval`
  - 优点: 简单
  - 缺点: 浪费请求（用户可能不在看）
  
- **方案B**: 当用户停留在持仓页面时刷新
  - 实现: `useMarketSnapshot` 监听 `document.visibilityState` 或 `focus` 事件
  - 优点: 节省请求
  - 缺点: 复杂

- **推荐**: 方案A（简单优先，后续优化）

### 7.2 交易记录数据流（需求3+需求4）

#### 按股票统计视图数据流
```
1. User clicks "按股票统计" button
   ↓
2. setView('by_stock')
   ↓
3. useEffect(() => { if(view==='by_stock') fetchByStockData(); }, [view, filter])
   ↓
4. call tradeService.getTradesSummary(filter) → GET /api/trades/summary?group_by=stock&start_date=XXX&end_date=YYY
   → returns: {by_stock: [{code, name, trade_count, buy_amount, sell_amount, net_amount}]}
   ↓
5. setByStockData(response.by_stock)
   ↓
6. render ByStockTable component
```

#### 交易筛选数据流（修复BUG）
```
当前BUG流程:
1. User clicks "买入" category chip
   ↓
2. setCategory('买入')  // category state changed, but no filter applied
   ↓
3. User must click "筛选" button manually
   ↓
4. applyFilter() called → GET /api/trades?category=买入&...

修复后流程（方案A - 自动筛选）:
1. User clicks "买入" category chip
   ↓
2. setCategory('买入')
   ↓
3. useEffect(() => { applyFilter(); }, [category, startDate, endDate, page])
   ↓ (自动触发)
4. applyFilter() called → GET /api/trades?category=买入&...
```

---

## 8. 待确认问题汇总

### 8.1 需求1（持仓百分比显示修正）
- **Q1**: 后端 `/api/trades/holdings` 返回的 `current_price` 是实时价格还是昨日收盘价？
- **Q2**: `unrealized_pnl_pct` 的计算公式是什么？为什么会出现 `+99.92%` 这样的异常值？

### 8.2 需求2（持仓UI优化）
- **Q3**: 持仓列表的"盈亏金额/百分比"应该显示在中间列的哪个位置？上方还是下方？
- **Q4**: 是否需要在持仓列表上方增加"合计"行，显示总市值、总盈亏？

### 8.3 需求3（按股票统计）
- **Q5**: "K线叠加"功能本期是否需要实现？
- **Q6**: "按股票统计"视图是否需要支持排序？
- **Q7**: 是否需要在表格上方显示汇总信息？

### 8.4 需求4（交易筛选修复）
- **Q8**: 日期快捷按钮的"全部"应该从什么时候开始？
- **Q9**: 是否需要在快捷按钮上方显示"已选择: 最近1年"这样的提示文字？
- **Q10**: 如果用户手动选择日期，快捷按钮的状态如何反馈？

### 8.5 跨需求问题
- **Q11**: 实时价格快照的刷新频率应该是多少？（30秒？1分钟？）
- **Q12**: 是否需要在页面标题或Tab上显示数据更新时间？
- **Q13**: 如果后端API返回错误，前端应该如何展示错误信息？（如快照获取失败）

---

## 9. 实施优先级与排期建议

### 9.1 第一阶段（P0 - 必须完成）
1. **需求4-BUG A**: 修复交易分类筛选无响应（0.5天）
2. **需求4-BUG B**: 日期选择增加默认值和快捷按钮（1天）
3. **需求1**: 修复持仓列表显示异常百分比（1天）
4. **需求2**: 持仓列表中间增加成本价和盈亏显示（1.5天）

**合计**: 4天

### 9.2 第二阶段（P1 - 应该完成）
5. **需求3**: 新增"按股票统计"视图（2天）
6. **组件复用**: 抽取 `useMarketSnapshot` hook 和 `PriceChangeIndicator` 组件（1天）

**合计**: 3天

### 9.3 第三阶段（P2 - 可选完成）
7. **需求3-增强**: "按股票统计"排序、汇总信息（1天）
8. **需求3-未来**: "K线叠加"功能（待定）

**合计**: 1天+待定

---

## 10. 风险与依赖

### 10.1 技术风险
- **风险1**: 实时快照API（`/api/kline/snapshot`）可能有频率限制或超时问题
  - **缓解**: 增加错误处理和retry逻辑，显示"加载中"或"获取失败"状态
  
- **风险2**: 持仓数据量可能很大（如100+只股票），导致快照请求超时
  - **缓解**: 分页加载持仓列表，或批量请求快照（每次最多20只股票）

### 10.2 依赖关系
- **依赖1**: 后端API `/api/trades/holdings` 和 `/api/trades/summary` 必须稳定可用
- **依赖2**: 实时快照API `/api/kline/snapshot` 必须返回正确格式的数据
- **依赖3**: 前端路由系统必须支持在"交易明细"和"按股票统计"之间切换并传递参数

### 10.3 测试建议
- **单元测试**: 
  - `useMarketSnapshot` hook
  - `calculateUnrealizedPnl` 函数
  - `formatPrice`, `formatChangePct` 格式化函数
  
- **集成测试**:
  - `HoldingsList` + `useMarketSnapshot` 集成
  - `TradePanel` 视图切换 + 筛选逻辑
  
- **E2E测试**:
  - 用户点击交易分类 → 表格自动刷新
  - 用户点击"按股票统计" → 表格正确显示
  - 用户点击"查看明细" → 跳转到交易明细并筛选

---

## 11. 附录

### 11.1 相关文件清单
- `I:/Project/lianghua/backend/web/frontend/src/features/stockList/StockCard.tsx` → 自选股卡片（参考）
- `I:/Project/lianghua/backend/web/frontend/src/features/holdings/HoldingsList.tsx` → 持仓列表（需改造）
- `I:/Project/lianghua/backend/web/frontend/src/features/holdings/HoldingCard.tsx` → 持仓卡片（需改造）
- `I:/Project/lianghua/backend/web/frontend/src/features/trades/components/TradePanel.tsx` → 交易面板（需改造）
- `I:/Project/lianghua/backend/web/frontend/src/components/layout/LeftPanel.tsx` → 左侧栏（可能不需改动）

### 11.2 关键术语表
- **涨跌幅%**: 当日股价相对于前一收盘价的变动百分比
- **盈亏%**: 持仓相对于成本价的盈利百分比
- **实时快照**: 当前时刻的股票价格、涨跌幅等数据
- **按股票统计**: 将交易记录按股票代码分组，统计每只股票的交易次数、买入金额、卖出金额等

---

**文档结束**

_本文档由产品经理许清楚创建，如有疑问请联系。_
