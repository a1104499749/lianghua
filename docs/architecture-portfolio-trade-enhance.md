# 系统架构设计文档：持仓UI优化 + 交易记录统计增强

**文档版本**: v1.0  
**创建日期**: 2025-01-18  
**架构师**: 高见远  
**项目**: portfolio-trade-enhance

---

## Part A: 系统设计

### 1. 实现方案

#### 1.1 核心技术挑战

1. **异常百分比显示修复**: 持仓列表显示 `+99.92%` 等异常值，需使用实时快照数据 (`snapshot.change_pct`) 替换 `unrealized_pnl_pct`
2. **持仓UI布局优化**: 在中间空白区域增加成本价和盈亏显示，需调整3列布局
3. **按股票统计视图**: 新增与"交易明细"、"持仓列表"并列的视图，需新增 `ByStockTable` 组件
4. **交易筛选BUG修复**: `category` 状态变化未触发 `applyFilter()`，需修复依赖数组或主动调用
5. **日期选择优化**: 增加默认值和快捷按钮，提升用户体验

#### 1.2 框架和库选择

| 类别 | 选择 | 理由 |
|------|------|------|
| 前端框架 | React 18 + TypeScript | 项目现有栈，类型安全 |
| 构建工具 | Vite | 快速开发体验 |
| UI组件库 | MUI (Material-UI) | 项目现有，提供丰富的Table、Button等组件 |
| 样式方案 | Tailwind CSS + MUI sx prop | 快速布局，MUI内置样式 |
| 数据获取 | React Query (TanStack Query) | 缓存、自动刷新、loading/error状态管理 |
| 日期处理 | date-fns | 轻量级，树摇优化（替代moment.js） |
| HTTP客户端 | Axios | 项目现有，拦截器支持 |

**注意**: 如果项目已使用 `moment.js`，可继续使用，但建议在 `TradeFilter` 中统一使用 `date-fns` 以减小打包体积。

#### 1.3 架构模式

- **特征导向架构 (Feature-Based Architecture)**: 按业务功能组织代码（`features/holdings`、`features/trades`、`features/stockList`）
- **自定义Hooks模式**: 抽取数据获取逻辑到 `hooks/`（如 `useMarketSnapshot`）
- **受控组件模式**: `TradePanel` 管理视图状态，`ByStockTable` 为受控组件
- **组合模式**: `PriceChangeIndicator` 和 `HoldingPnlIndicator` 为可复用展示组件

---

### 2. 文件列表

#### 2.1 新增文件

```
src/
├── hooks/
│   └── useMarketSnapshot.ts          # 公共Hook：批量获取实时快照
├── components/
│   └── common/
│       ├── PriceChangeIndicator.tsx   # 公共组件：显示价格+涨跌幅%
│       └── HoldingPnlIndicator.tsx   # 持仓组件：显示盈亏金额+盈亏%
├── features/
│   └── trades/
│       └── components/
│           ├── ByStockTable.tsx       # 新增组件：按股票统计表格
│           └── TradeFilter.tsx       # 新增组件：交易筛选器（可选）
├── types/
│   └── trade.ts                      # 类型定义：Holding, Snapshot, ByStockItem等
└── utils/
    └── formatters.ts                 # 工具函数：formatPrice, formatChangePct等
```

#### 2.2 改造文件

```
src/
├── features/
│   ├── holdings/
│   │   ├── HoldingsList.tsx          # 改造：使用useMarketSnapshot
│   │   └── HoldingCard.tsx           # 改造：调整布局，显示涨跌幅+盈亏
│   ├── stockList/
│   │   └── StockCard.tsx            # 改造：使用useMarketSnapshot（如未使用）
│   └── trades/
│       └── components/
│           └── TradePanel.tsx        # 改造：修复筛选BUG，增加按股票统计视图
└── services/
    ├── klineService.ts               # 检查：确认getMarketSnapshot方法存在
    └── tradeService.ts               # 检查：确认getTradesSummary方法存在
```

#### 2.3 文件总数

- 新增: 8个文件
- 改造: 5个文件
- 合计: 13个文件

---

### 3. 数据结构和接口

#### 3.1 类型定义 (`src/types/trade.ts`)

```typescript
// 持仓数据
export interface Holding {
  code: string;
  name: string;
  quantity: number;
  avg_cost: number;
  current_price: number;
  market_value: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
}

// 实时快照
export interface Snapshot {
  code: string;
  current_price: number;
  change_pct: number;
  change_amount: number;
}

// 按股票统计项
export interface ByStockItem {
  code: string;
  name: string;
  trade_count: number;
  buy_amount: number;
  sell_amount: number;
  net_amount: number;
}

// 交易筛选条件
export interface TradeFilter {
  category?: string;
  start_date?: string;
  end_date?: string;
  code?: string;
}

// 交易分类
export type TradeCategory = '全部' | '买入' | '卖出' | '分红' | '红股' | '新股' | '转账' | '费用';

// 交易视图
export type TradeView = 'details' | 'holdings' | 'by_stock';
```

#### 3.2 类图 (Mermaid classDiagram)

```mermaid
classDiagram
    class Holding {
        +code: string
        +name: string
        +quantity: number
        +avg_cost: number
        +current_price: number
        +market_value: number
        +unrealized_pnl: number
        +unrealized_pnl_pct: number
    }
    
    class Snapshot {
        +code: string
        +current_price: number
        +change_pct: number
        +change_amount: number
    }
    
    class ByStockItem {
        +code: string
        +name: string
        +trade_count: number
        +buy_amount: number
        +sell_amount: number
        +net_amount: number
    }
    
    class TradeFilter {
        +category: string
        +start_date: string
        +end_date: string
        +code: string
    }
    
    class useMarketSnapshot {
        +codes: string[]
        +snapshot: Record~string, Snapshot~
        +isLoading: boolean
        +error: Error
        +refetch(): void
    }
    
    class useHoldings {
        +holdings: Holding[]
        +isLoading: boolean
        +error: Error
    }
    
    class useTradesSummary {
        +filter: TradeFilter
        +data: ByStockItem[]
        +isLoading: boolean
        +error: Error
    }
    
    class HoldingsList {
        +holdings: Holding[]
        +snapshot: Record~string, Snapshot~
        +render(): JSX.Element
    }
    
    class HoldingCard {
        +holding: Holding
        +snapshot: Snapshot
        +render(): JSX.Element
    }
    
    class PriceChangeIndicator {
        +price: number
        +changePct: number
        +changeAmount: number
        +render(): JSX.Element
    }
    
    class HoldingPnlIndicator {
        +unrealizedPnl: number
        +unrealizedPnlPct: number
        +render(): JSX.Element
    }
    
    class TradePanel {
        +view: TradeView
        +filter: TradeFilter
        +onViewChange(view: TradeView): void
        +onFilterChange(filter: TradeFilter): void
        +render(): JSX.Element
    }
    
    class TradeFilterComponent {
        +filter: TradeFilter
        +onFilterChange(filter: TradeFilter): void
        +render(): JSX.Element
    }
    
    class ByStockTable {
        +data: ByStockItem[]
        +onViewDetail(code: string): void
        +onViewKline(code: string): void
        +render(): JSX.Element
    }
    
    class StockCard {
        +code: string
        +name: string
        +snapshot: Snapshot
        +render(): JSX.Element
    }
    
    %% Relationships
    HoldingsList "1" *-- "*" HoldingCard : contains
    HoldingCard --> Snapshot : uses
    HoldingCard --> Holding : displays
    HoldingCard --> PriceChangeIndicator : uses
    HoldingCard --> HoldingPnlIndicator : uses
    StockCard --> Snapshot : uses
    StockCard --> PriceChangeIndicator : uses
    TradePanel "1" *-- "1" TradeFilterComponent : contains
    TradePanel "1" *-- "1" ByStockTable : contains (when view=by_stock)
    ByStockTable --> ByStockItem : displays
    useMarketSnapshot --> Snapshot : returns
    useHoldings --> Holding : returns
    useTradesSummary --> ByStockItem : returns
    HoldingsList --> useMarketSnapshot : calls
    HoldingsList --> useHoldings : calls
    TradePanel --> useTradesSummary : calls
```

---

### 4. 程序调用流程

#### 4.1 持仓列表加载流程 (需求1+需求2)

```mermaid
sequenceDiagram
    participant User
    participant HoldingsList
    participant useHoldings
    participant useMarketSnapshot
    participant klineService
    participant Backend
    
    User->>HoldingsList: 打开持仓页面
    HoldingsList->>useHoldings: call useHoldings()
    useHoldings->>Backend: GET /api/trades/holdings
    Backend-->>useHoldings: returns holdings[]
    useHoldings-->>HoldingsList: returns {holdings, isLoading, error}
    
    HoldingsList->>HoldingsList: extract codes from holdings
    HoldingsList->>useMarketSnapshot: call useMarketSnapshot(codes)
    useMarketSnapshot->>klineService: POST /api/kline/snapshot {codes}
    klineService-->>useMarketSnapshot: returns snapshot{}
    useMarketSnapshot-->>HoldingsList: returns {snapshot, isLoading, error}
    
    HoldingsList->>HoldingCard: render with holding + snapshot[code]
    HoldingCard->>PriceChangeIndicator: render price + changePct
    HoldingCard->>HoldingPnlIndicator: render unrealizedPnl + pct
    HoldingCard-->>User: 显示持仓卡片（3列布局）
```

#### 4.2 交易筛选修复流程 (需求4-BUG A)

```mermaid
sequenceDiagram
    participant User
    participant TradePanel
    participant TradeFilterComponent
    participant tradeService
    participant Backend
    
    User->>TradePanel: 打开交易记录页面
    TradePanel->>TradeFilterComponent: render with filter
    TradeFilterComponent-->>User: 显示筛选器（分类+日期）
    
    User->>TradeFilterComponent: 点击"买入"分类
    TradeFilterComponent->>TradeFilterComponent: setCategory('买入')
    TradeFilterComponent->>TradePanel: onFilterChange({...filter, category: '买入'})
    TradePanel->>TradePanel: setFilter({...filter, category: '买入'})
    TradePanel->>TradePanel: useEffect triggers applyFilter()
    TradePanel->>tradeService: getTrades(filter)
    tradeService->>Backend: GET /api/trades?category=买入&...
    Backend-->>tradeService: returns trades[]
    tradeService-->>TradePanel: returns {data, isLoading, error}
    TradePanel-->>User: 显示筛选后的交易记录
```

#### 4.3 按股票统计视图流程 (需求3)

```mermaid
sequenceDiagram
    participant User
    participant TradePanel
    participant useTradesSummary
    participant tradeService
    participant Backend
    participant ByStockTable
    
    User->>TradePanel: 点击"按股票统计"按钮
    TradePanel->>TradePanel: setView('by_stock')
    TradePanel->>useTradesSummary: call useTradesSummary(filter)
    useTradesSummary->>tradeService: getTradesSummary(filter)
    tradeService->>Backend: GET /api/trades/summary?group_by=stock&...
    Backend-->>tradeService: returns {by_stock: []}
    tradeService-->>useTradesSummary: returns {data, isLoading, error}
    useTradesSummary-->>TradePanel: returns {data, isLoading, error}
    
    TradePanel->>ByStockTable: render with data
    ByStockTable-->>User: 显示按股票统计表格
    
    User->>ByStockTable: 点击"查看明细"按钮
    ByStockTable->>TradePanel: onViewDetail(code)
    TradePanel->>TradePanel: setView('details') + setFilter({...filter, code})
    TradePanel-->>User: 切换到交易明细视图，筛选该股票
```

---

### 5. 待明确事项 (Anything UNCLEAR)

#### 5.1 高优先级问题 (需产品/后端确认)

1. **Q1**: 后端 `/api/trades/holdings` 返回的 `current_price` 是实时价格还是昨日收盘价？
   - 如果是收盘价，前端需用快照数据替换
   - 如果是实时价格，可直接使用，但需确认刷新频率

2. **Q2**: `unrealized_pnl_pct` 的计算公式是什么？为什么会出现 `+99.92%` 异常值？
   - 需后端提供计算公式，或前端按 `(current_price - avg_cost) / avg_cost * 100` 重新计算

3. **Q5**: "K线叠加"功能本期是否需要实现？
   - 如果实现，需设计K线图页面和交易点位叠加逻辑
   - 如果不实现，按钮置灰或移除

4. **Q8**: 日期快捷按钮的"全部"应该从什么时候开始？
   - 选项A: 固定从 `2020-01-01` 开始
   - 选项B: 从数据库最早交易日期开始（需后端提供API）

#### 5.2 中优先级问题 (影响UX设计)

5. **Q11**: 实时价格快照的刷新频率应该是多少？
   - 选项A: 30秒
   - 选项B: 1分钟
   - 选项C: 用户停留在页面时刷新（监听 `visibilitychange`）

6. **Q3**: 持仓列表的"盈亏金额/百分比"应该显示在中间列的哪个位置？
   - 选项A: 上方（成本价下方）
   - 选项B: 下方（持仓数量下方）

7. **Q9**: 是否需要在快捷按钮上方显示"已选择: 最近1年"这样的提示文字？
   - 是/否，影响UI设计

#### 5.3 低优先级问题 (P2功能)

8. **Q6**: "按股票统计"视图是否需要支持排序？
9. **Q7**: 是否需要在表格上方显示汇总信息？
10. **Q10**: 如果用户手动选择日期，快捷按钮的状态如何反馈？
11. **Q12**: 是否需要在页面标题或Tab上显示数据更新时间？
12. **Q13**: 如果后端API返回错误，前端应该如何展示错误信息？

#### 5.4 假设与决策

- **假设1**: 后端API `/api/trades/holdings`、`/api/trades/summary`、`/api/kline/snapshot` 已稳定可用，返回格式符合PRD描述
- **假设2**: 项目已安装 React Query、MUI、Tailwind CSS，无需新增基础设施配置
- **决策1**: 使用 `date-fns` 替代 `moment.js` 处理日期（如果项目未使用 `moment.js`）
- **决策2**: 实时快照刷新频率暂定为30秒，使用 React Query 的 `refetchInterval`
- **决策3**: "K线叠加"功能本期不实现，按钮置灰，hover显示"即将推出"

---

## Part B: 任务分解

### 6. 依赖包列表

```
# 新增依赖
- @tanstack/react-query@^5.8.0: 数据获取与缓存
- date-fns@^3.6.0: 日期处理（如果项目未使用moment.js）

# 已有依赖（确认已安装）
- react@^18.2.0: UI框架
- typescript@^5.3.0: 类型系统
- @mui/material@^5.14.0: UI组件库
- tailwindcss@^3.3.0: 样式方案
- axios@^1.6.0: HTTP客户端
- react-router-dom@^6.20.0: 路由管理
```

---

### 7. 任务列表 (有序、含依赖关系)

#### 任务划分说明

按照"最大5个任务、每个任务至少3个文件"的规则，将13个文件划分为4个任务：

- **T01**: 项目基础设施与类型定义 (4个文件)
- **T02**: 公共Hooks与组件 (3个文件)
- **T03**: 持仓列表优化 (3个文件)
- **T04**: 交易记录筛选修复与按股票统计 (3个文件)

#### T01: 项目基础设施与类型定义

| 属性 | 值 |
|------|------|
| **Task ID** | T01 |
| **Task Name** | 项目基础设施与类型定义 |
| **Source Files** | `package.json`, `src/types/trade.ts`, `src/utils/formatters.ts` |
| **Dependencies** | 无 |
| **Priority** | P0 |

**任务说明**:
1. 检查 `package.json`，确认是否已安装 `@tanstack/react-query` 和 `date-fns`，如未安装则添加
2. 创建 `src/types/trade.ts`，定义 `Holding`、`Snapshot`、`ByStockItem`、`TradeFilter` 等类型
3. 创建 `src/utils/formatters.ts`，实现 `formatPrice(price: number): string`、`formatChangePct(pct: number): string`、`calculateUnrealizedPnl(avgCost: number, currentPrice: number, quantity: number): {pnl: number, pnlPct: number}` 等工具函数

**交付物**:
- `package.json` (可能修改)
- `src/types/trade.ts` (新增)
- `src/utils/formatters.ts` (新增)

---

#### T02: 公共Hooks与组件

| 属性 | 值 |
|------|------|
| **Task ID** | T02 |
| **Task Name** | 公共Hooks与组件 |
| **Source Files** | `src/hooks/useMarketSnapshot.ts`, `src/components/common/PriceChangeIndicator.tsx`, `src/components/common/HoldingPnlIndicator.tsx` |
| **Dependencies** | T01 |
| **Priority** | P0 |

**任务说明**:
1. 创建 `src/hooks/useMarketSnapshot.ts`:
   - 输入: `codes: string[]`
   - 输出: `{snapshot: Record<string, Snapshot>, isLoading: boolean, error: Error, refetch: () => void}`
   - 实现: 使用 React Query 的 `useQuery` 调用 `klineService.getMarketSnapshot(codes)`，设置 `refetchInterval: 30000`（30秒刷新）
2. 创建 `src/components/common/PriceChangeIndicator.tsx`:
   - Props: `{price: number, changePct: number, changeAmount: number}`
   - 渲染: MUI `Chip` 组件，显示 `价格 (涨跌幅%)`，颜色规则：涨红跌绿平灰
3. 创建 `src/components/common/HoldingPnlIndicator.tsx`:
   - Props: `{unrealizedPnl: number, unrealizedPnlPct: number}`
   - 渲染: 显示 `盈亏金额 (盈亏%)`，颜色规则：盈红亏绿平灰

**交付物**:
- `src/hooks/useMarketSnapshot.ts` (新增)
- `src/components/common/PriceChangeIndicator.tsx` (新增)
- `src/components/common/HoldingPnlIndicator.tsx` (新增)

---

#### T03: 持仓列表优化

| 属性 | 值 |
|------|------|
| **Task ID** | T03 |
| **Task Name** | 持仓列表优化 |
| **Source Files** | `src/features/holdings/HoldingsList.tsx`, `src/features/holdings/HoldingCard.tsx`, `src/features/stockList/StockCard.tsx` |
| **Dependencies** | T02 |
| **Priority** | P0 |

**任务说明**:
1. 改造 `src/features/holdings/HoldingsList.tsx`:
   - 调用 `useHoldings()` 获取 `holdings`
   - 调用 `useMarketSnapshot(holdings.map(h => h.code))` 获取 `snapshot`
   - 将 `holding` 和 `snapshot[holding.code]` 传递给 `HoldingCard`
2. 改造 `src/features/holdings/HoldingCard.tsx`:
   - 调整布局为3列（左：股票信息，中：成本价+盈亏，右：价格+涨跌幅%）
   - 使用 `snapshot.current_price` 和 `snapshot.change_pct` 显示右列
   - 使用 `holding.avg_cost` 和 `holding.unrealized_pnl` 显示中列
   - 使用 `PriceChangeIndicator` 组件显示右列
   - 使用 `HoldingPnlIndicator` 组件显示中列
3. 改造 `src/features/stockList/StockCard.tsx` (如未使用 `useMarketSnapshot`):
   - 调用 `useMarketSnapshot([code])` 获取快照
   - 使用 `PriceChangeIndicator` 组件显示价格+涨跌幅

**交付物**:
- `src/features/holdings/HoldingsList.tsx` (改造)
- `src/features/holdings/HoldingCard.tsx` (改造)
- `src/features/stockList/StockCard.tsx` (改造)

---

#### T04: 交易记录筛选修复与按股票统计

| 属性 | 值 |
|------|------|
| **Task ID** | T04 |
| **Task Name** | 交易记录筛选修复与按股票统计 |
| **Source Files** | `src/features/trades/components/TradePanel.tsx`, `src/features/trades/components/TradeFilter.tsx`, `src/features/trades/components/ByStockTable.tsx` |
| **Dependencies** | T01 |
| **Priority** | P0 (筛选修复) + P1 (按股票统计) |

**任务说明**:
1. 改造 `src/features/trades/components/TradePanel.tsx`:
   - 修复BUG: 将 `category`、`startDate`、`endDate` 加入 `useEffect` 依赖数组，或在 `handleCategoryChange` 中主动调用 `applyFilter()`
   - 优化日期选择: 设置默认值为最近1年（`date-fns: subYears(new Date(), 1)`），新增快捷按钮（1月/3月/6月/1年/3年/全部）
   - 新增视图: 增加 `view` state (`'details' | 'holdings' | 'by_stock'`)，点击"按股票统计"按钮时 `setView('by_stock')`
   - 新增状态: `byStockData` state，存储按股票统计数据
   - 新增效果: `useEffect` 监听 `view` 和 `filter`，当 `view === 'by_stock'` 时调用 `fetchByStockData()`
2. 新增 `src/features/trades/components/TradeFilter.tsx` (可选，但推荐):
   - Props: `{filter: TradeFilter, onFilterChange: (filter: TradeFilter) => void}`
   - 渲染: 交易分类Chip组、日期范围DatePicker、快捷按钮
   - 逻辑: 分类变化、日期变化、快捷按钮点击时调用 `onFilterChange()`
3. 新增 `src/features/trades/components/ByStockTable.tsx`:
   - Props: `{data: ByStockItem[], onViewDetail: (code: string) => void, onViewKline: (code: string) => void}`
   - 渲染: MUI `Table` 组件，列定义见PRD 6.2节
   - 操作: "查看明细"按钮调用 `onViewDetail(code)`，"K线叠加"按钮置灰（本期不实现）

**交付物**:
- `src/features/trades/components/TradePanel.tsx` (改造)
- `src/features/trades/components/TradeFilter.tsx` (新增)
- `src/features/trades/components/ByStockTable.tsx` (新增)

---

### 8. 共享知识 (Cross-Cutting Concerns)

#### 8.1 API响应格式

所有后端API响应使用统一格式：
```typescript
interface ApiResponse<T> {
  code: number;  // 0表示成功，非0表示错误
  data: T;
  message: string;
}
```

前端使用 `axios` 拦截器统一处理：
- `code === 0`: 返回 `response.data.data`
- `code !== 0`: 抛出错误，显示 `response.data.message`

#### 8.2 错误处理

- **网络错误**: 显示"网络异常，请稍后重试"提示（MUI `Snackbar`）
- **API错误**: 显示 `message` 字段（MUI `Alert`）
- **加载状态**: 使用 React Query 的 `isLoading` 显示骨架屏（MUI `Skeleton`）

#### 8.3 颜色规范

| 状态 | 颜色代码 | 使用场景 |
|------|----------|----------|
| 涨/盈 | `#f44336` (Red) | 涨跌幅% > 0，盈亏金额 > 0 |
| 跌/亏 | `#4caf50` (Green) | 涨跌幅% < 0，盈亏金额 < 0 |
| 平 | `#9e9e9e` (Grey) | 涨跌幅% = 0，盈亏金额 = 0 |

#### 8.4 日期格式

- **API传递**: `YYYY-MM-DD` (如 `2025-01-18`)
- **UI显示**: `YYYY-MM-DD` (如 `2025-01-18`)
- **快捷按钮**: 使用 `date-fns` 的 `subMonths`、`subYears` 等函数计算

#### 8.5 性能优化

- **快照请求去重**: `useMarketSnapshot` 使用 React Query 的 `staleTime: 30000`（30秒内不重复请求）
- **持仓列表虚拟滚动**: 如果持仓数量超过50，使用 `react-window` 实现虚拟滚动（P2功能）
- **按股票统计表格分页**: 如果统计数据超过100条，使用 MUI `TablePagination` 分页（P2功能）

---

### 9. 任务依赖图 (Mermaid Graph)

```mermaid
graph TD
    T01[T01: 项目基础设施与类型定义] --> T02[T02: 公共Hooks与组件]
    T02 --> T03[T03: 持仓列表优化]
    T01 --> T04[T04: 交易记录筛选修复与按股票统计]
    
    style T01 fill:#e1f5fe
    style T02 fill:#f3e5f5
    style T03 fill:#e8f5e9
    style T04 fill:#fff3e0
```

**依赖说明**:
- **T01 → T02**: T02 的 `useMarketSnapshot` 依赖 T01 的 `Snapshot` 类型和 `formatters` 工具函数
- **T02 → T03**: T03 的 `HoldingCard` 依赖 T02 的 `PriceChangeIndicator` 和 `HoldingPnlIndicator` 组件
- **T01 → T04**: T04 的 `ByStockTable` 依赖 T01 的 `ByStockItem` 类型

**并行说明**:
- **T03 和 T04 可并行**: T03 依赖 T02，T04 依赖 T01，两者无直接依赖，可在 T02 完成后并行开发

---

## 附录

### A.1 风险与缓解措施

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 实时快照API频率限制 | 用户看到过时数据 | 增加retry逻辑，显示"加载中"状态 |
| 持仓数据量大导致快照请求超时 | 页面加载慢 | 分页加载持仓，或批量请求快照（每次20只） |
| 后端API返回格式变化 | 前端解析错误 | 使用TypeScript类型检查，增加单元测试 |

### A.2 测试计划

#### 单元测试
- `useMarketSnapshot` hook:  Mock `klineService.getMarketSnapshot`，测试加载/成功/失败状态
- `calculateUnrealizedPnl` 函数: 测试各种边界情况（avgCost=0, currentPrice=0等）
- `formatPrice`、`formatChangePct` 函数: 测试格式化输出

#### 集成测试
- `HoldingsList` + `useMarketSnapshot`: 测试数据获取和组件渲染
- `TradePanel` 视图切换 + 筛选逻辑: 测试视图切换和筛选触发

#### E2E测试
- 用户点击交易分类 → 表格自动刷新
- 用户点击"按股票统计" → 表格正确显示
- 用户点击"查看明细" → 跳转到交易明细并筛选

### A.3 部署计划

1. **开发环境**: 本地开发，连接后端dev环境
2. **测试环境**: 部署到test环境，进行集成测试
3. **生产环境**: 部署到prod环境，灰度发布（先发布10%流量）

---

**文档结束**

_本文档由架构师高见远创建，如有疑问请联系。_
