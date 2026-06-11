# 量化回测平台 React 迁移 — 架构设计 + 任务分解

> 版本: v1.0
> 日期: 2025-07-16
> 作者: Bob (Architect)
> 状态: 待评审

---

## 一、架构决策

### 1.1 Open Questions 建议

#### Q1: 回测/统计/财务在 340px 侧栏是否够用？要不要"弹出到中央面板"？

**建议**: **暂不弹出，右面板扩至 340px + 内部滚动优化。**

理由:
- 改动最小，不破坏现有三栏布局架构
- P0/P1 的 18 项功能均已适配窄栏（卡片+表格+图表的垂直堆叠）
- 如需深度分析，用户可切换为全屏 K 线模式，通过右上角"弹出"按钮将右面板内容临时覆到中央面板（后续 P2 迭代）
- 当前 `LAYOUT.rightPanelWidth` 写死 320px，**本阶段调整为 340px** 即可显著提升信息密度

涉及修改:
- `config/constants.ts`: `LAYOUT.rightPanelWidth` 320 → 340
- `RightPanel.tsx`: 使用 `LAYOUT.rightPanelWidth`

#### Q2: WebV1 KLineView 是 cherry-pick 还是整体替换？

**建议**: **cherry-pick，分期渐进。**

理由:
- 当前 `KLineView` 已稳定运行，核心 K 线渲染正确
- WebV1 共有 18 项增强功能，分 P2 三期实施
- 整体替换风险高、周期长（预估 15d+）
- Cherry-pick 策略:
  - **P2-Phase1 (3d)**: CanvasSyncManager + OHLCVBar 联动（最核心的联动功能）
  - **P2-Phase2 (4.5d)**: TimeShare + HeikinAshi + 图表注册表（补齐图表类型）
  - **P2-Phase3 (8d)**: 绘图工具 + 指标预设 + 回测信号叠加（高级功能）

涉及新增文件规划 (P2，不在本次范围):
```
src/features/kline/core/ChartTypeRegistry.ts     # 图表类型注册表
src/features/kline/core/CompatibilityMatrix.ts    # 兼容性矩阵
src/features/kline/chartTypes/                     # 各图表类型适配器
src/features/kline/components/DrawingToolbar.tsx   # 绘图工具栏
src/features/kline/components/DrawingLayer.tsx     # 绘图图层
```

#### Q3: Chart.js vs lightweight-charts 选型？

**建议**: **双库并存，按场景分工。**

理由:
- `lightweight-charts` 已用于 K 线图（时序金融数据，渲染性能好），不可替代
- `chart.js` + `react-chartjs-2` 已在 `package.json` 中，适合统计类图表（柱状图/饼图/雷达图）
- 具体分工:

| 场景 | 图表库 | 说明 |
|------|--------|------|
| K线图 / 成交量 / 副图指标 | lightweight-charts | 已在使用，不可替换 |
| 权益曲线 | lightweight-charts | 保持 `EquityCurve` 现状（已是 lw-charts） |
| **财务趋势图** (营收/利润/现金流/EPS) | **Chart.js** | 柱状图+折线混合，Chart.js 更优 |
| **成交量分布图** | **Chart.js** | 柱状图分布 |
| 统计雷达图/饼图 (P2) | Chart.js | 多维度对比 |

已确认: `package.json` 中 `chart.js@^4.4.6` 和 `react-chartjs-2@^5.2.0` 已安装。

#### Q4: 用户笔记存储方案？

**建议**: **localStorage 存储，纯前端实现。**

理由:
- 笔记是个人备注，不涉及多端同步或协作
- 后端没有笔记 API，增加后端接口周期长
- 使用 `zustand/middleware/persist` 将笔记持久化到 localStorage
- 存储容量足够（纯文本笔记，单条不超过 10KB）
- 如需后续迁移到后端，service 层接口保持可替换性

数据结构:
```ts
interface UserNote {
  id: string;           // uuid
  stockCode: string;    // 关联股票
  title: string;
  content: string;      // 纯文本
  createdAt: string;    // ISO 8601
  updatedAt: string;    // ISO 8601
}
```

#### Q5: 公告数据源？

**建议**: **复用现有 KLine/Stock API 模式，新增 `/api/announcements/{code}` 端点。**

理由:
- 旧版从 Futu API 获取公告，后端应已有实现或接口预留
- 前端先按 RESTful 模式设计 `announcementService`，返回类型明确
- 若后端尚未实现，前端用 mock 数据先行开发 UI，不阻塞进度

涉及:
- 新增 `services/announcementService.ts`
- 新增 `types/announcement.ts`
- 与后端确认 `GET /api/announcements/{code}` 和 `GET /api/announcements/{code}?page=&pageSize=` 可用

---

### 1.2 总体实现策略

**渐进式增强，不破坏现有功能。**

1. **先 P0 后 P1**: 每个 P0/P1 项独立可测，互不阻塞
2. **增量修改**: 对现有文件做最小改动，新增文件用独立 feature 目录
3. **共享模式**: 公告、笔记、策略分析 采用统一 pattern（types → service → hooks → components）
4. **Store 扩展**: 新状态优先扩展现有 store，避免创建过多小 store

---

## 二、实现方案

### 2.1 P0 项实现路径

#### P0-1: WebSocket 连接状态指示器

**现状**: `useAppStore.wsStatus` 已有状态，`wsService` 已发送状态变更事件，`Header` 未渲染。

**方案**: 在 Header 右侧（时间左边）增加一个状态指示灯组件 `WsStatusBadge`，从 `useAppStore` 读取 `wsStatus`。

```
文件改动:
  修改: src/components/layout/Header.tsx     # 新增 WsStatusBadge 内联渲染
```

**变色逻辑**:
- `connected` → 绿色圆点 + "已连接"
- `connecting` → 黄色脉冲 + "连接中..."
- `disconnected` → 红色圆点 + "已断开"

同时在 `LeftPanel` 底部增加第二个状态指示器（PRD #4）。

#### P0-2: 删除股票确认 Modal

**现状**: `DeleteStockDialog` 组件已存在于 `src/features/kline/components/DeleteStockDialog.tsx`，`StockCard` 的 `onDelete` 直接调用 `removeStock`。

**方案**: 在 `StockList` 中引入 `DeleteStockDialog`，删除前先查询股票数据统计，展示后再确认。

```
文件改动:
  修改: src/features/stockList/StockList.tsx           # 集成 DeleteStockDialog
  新增: src/features/stockList/hooks/useDeleteStock.ts   # 删除前数据统计查询 hook
  修改: src/services/klineService.ts                   # 新增 getDeleteStats 方法
```

**流程**: 点击 X → 查询统计 → 展示 Modal（含K线数/交易数/时间范围） → 确认 → 删除

#### P0-3: 公告信息列表

**方案**: 全新 feature 模块 `features/announcement/`，按标准 pattern 构建。

```
文件改动:
  新增: src/types/announcement.ts
  新增: src/services/announcementService.ts
  新增: src/features/announcement/hooks/useAnnouncements.ts
  新增: src/features/announcement/components/AnnouncementPanel.tsx
  修改: src/components/layout/RightPanel.tsx   # 新增"公告" Tab
```

**UI**: 卡片列表，每条含标题、日期、类型标签（利好/利空/中性），点击展开详情。

#### P0-4: 基本信息卡片 — 补齐板块字段

**现状**: `FinancePanel` Profile Tab 已有 `profile.sector` 渲染，但 Overview Tab 缺少。

**方案**: 在 Overview Tab 的 `MiniCard` 网格中增加"板块"字段。

```
文件改动:
  修改: src/features/finance/components/FinancePanel.tsx  # Overview增加板块MiniCard
```

#### P0-5: 财务趋势图表

**现状**: `FinanceTrendPoint` 类型已定义，`FinancePanel` 无图表渲染。

**方案**: 在 FinancePanel 中新增 `FinanceTrendChart` 子组件，使用 Chart.js 混合图表（柱状图+折线）。

```
文件改动:
  修改: src/features/finance/components/FinancePanel.tsx      # 集成FinanceTrendChart
  新增: src/features/finance/components/FinanceTrendChart.tsx  # Chart.js趋势图
```

#### P0-6: 交易记录 — 按股票统计表格

**方案**: 在 `TradePanel` 中新增"按股票统计"视图，从 `useTradeSummary()` 的 `by_stock` 字段读取数据。

```
文件改动:
  修改: src/features/trades/components/TradePanel.tsx  # 新增按股票统计视图
```

#### P0-7: 交易记录 — 类型/日期筛选 + 分页

**现状**: `TradeFilter` 类型已支持 `direction`/`start_date`/`end_date`/`page`/`pageSize`，前端未使用。

**方案**: 在 `TradePanel` 中增加筛选栏（方向下拉 + 日期选择器）和分页控件。

```
文件改动:
  修改: src/features/trades/components/TradePanel.tsx  # 新增筛选+分页
  (使用 MUI 原生 Select + TextField type="date"，无需新增依赖)
```

#### P0-8: 回测进度条

**现状**: `WebSocketProgress` 组件已存在于 `features/kline/components/WebSocketProgress.tsx`，`useAppStore` 已有 `progressVisible`/`progressPercent`/`progressMessage`，但 `AppLayout` 未引入。

**方案**: 在 `AppLayout` 中引入 `WebSocketProgress` 组件。`BacktestPanel` 运行回测后通过 `useWebSocket.subscribeByTaskId` 接收进度事件并更新 `useAppStore.setProgress`。

```
文件改动:
  修改: src/components/layout/AppLayout.tsx               # 引入WebSocketProgress
  修改: src/features/backtest/components/BacktestPanel.tsx  # 集成进度订阅逻辑
  新增: src/features/backtest/hooks/useBacktestProgress.ts  # 回测进度Hook
```

#### P0-9: 用户笔记

**方案**: 全新 feature 模块 `features/notes/`，纯 localStorage 存储 + zustand persist。

```
文件改动:
  新增: src/types/note.ts
  新增: src/stores/useNoteStore.ts
  新增: src/features/notes/hooks/useNotes.ts
  新增: src/features/notes/components/NotesPanel.tsx
  新增: src/features/notes/components/NoteEditor.tsx
  新增: src/features/notes/components/NoteHistory.tsx
  修改: src/components/layout/RightPanel.tsx   # 新增"笔记" Tab
```

### 2.2 P1 项实现路径

#### P1-1: 快捷操作面板

**方案**: 在 `DashboardPanel` 中增加快捷操作按钮区，行内实现，不复用独立组件。

```
文件改动:
  修改: src/features/dashboard/components/DashboardPanel.tsx  # 新增QuickActions区
```

#### P1-2: 策略库侧边展示

**方案**: 在 `BacktestPanel` 中增加策略卡片列表（预设策略简介），位于 Config 上方。

```
文件改动:
  修改: src/features/backtest/components/BacktestPanel.tsx  # 新增策略库卡片
```

#### P1-3: 数据状态展示

**方案**: 在 `DashboardPanel` 中增加数据状态卡片区。

```
文件改动:
  修改: src/features/dashboard/components/DashboardPanel.tsx  # 新增DataStatus区
```

#### P1-4: 策略分析组件

**方案**: 全新 feature 模块 `features/strategy-analysis/`。

```
文件改动:
  新增: src/types/strategyAnalysis.ts
  新增: src/features/strategy-analysis/components/StrategyAnalysisPanel.tsx
  修改: src/components/layout/RightPanel.tsx   # 新增"策略分析" Tab
```

#### P1-5: 最近交易列表

**方案**: 在 `DashboardPanel` 中增加最近交易列表组件，复用 `useTrades` hook。

```
文件改动:
  修改: src/features/dashboard/components/DashboardPanel.tsx  # 新增RecentTrades区
```

#### P1-6: 股票列表实时价格显示

**方案**: `StockCard` 通过 WebSocket `price_update` 消息更新实时价格显示。

```
文件改动:
  修改: src/features/stockList/StockCard.tsx   # 显示实时价格
  修改: src/features/stockList/StockList.tsx    # 集成WebSocket价格订阅
  新增: src/features/stockList/hooks/useRealtimePrices.ts  # 实时价格Hook
```

#### P1-7: 资金流向 — 散户净流入

**方案**: 在 `StatsPanel` 资金流向区增加"散户净流入"字段。

```
文件改动:
  修改: src/features/stats/components/StatsPanel.tsx  # 增加散户净流入StatItem
```

#### P1-8: 多因子选股 UI 完善

**方案**: 在 `FactorPanel` 中增加因子权重自定义UI。

```
文件改动:
  修改: src/features/factor/components/FactorPanel.tsx  # 增加权重滑块+因子增删
```

#### P1-9: 统计自定义日期范围

**方案**: 在 `GranularitySelector` 中增加自定义日期范围输入。

```
文件改动:
  修改: src/features/stats/components/GranularitySelector.tsx  # 增加日期选择器
```

---

## 三、文件列表

### 3.1 新增文件（20个）

```
src/types/
├── announcement.ts                                         # 公告类型定义
├── note.ts                                                 # 用户笔记类型定义
└── strategyAnalysis.ts                                     # 策略分析类型定义

src/services/
└── announcementService.ts                                  # 公告API服务

src/stores/
└── useNoteStore.ts                                         # 笔记Zustand Store (persist)

src/features/announcement/
├── hooks/
│   └── useAnnouncements.ts                                 # 公告数据Hook
└── components/
    └── AnnouncementPanel.tsx                                # 公告列表面板

src/features/notes/
├── hooks/
│   └── useNotes.ts                                         # 笔记操作Hook
└── components/
    ├── NotesPanel.tsx                                       # 笔记面板（容器）
    ├── NoteEditor.tsx                                       # 笔记编辑器
    └── NoteHistory.tsx                                      # 笔记历史列表

src/features/strategy-analysis/
└── components/
    └── StrategyAnalysisPanel.tsx                            # 策略分析面板

src/features/stockList/hooks/
├── useDeleteStock.ts                                        # 删除股票统计查询Hook
└── useRealtimePrices.ts                                     # 实时价格WebSocket Hook

src/features/backtest/hooks/
└── useBacktestProgress.ts                                   # 回测进度WebSocket Hook

src/features/finance/components/
└── FinanceTrendChart.tsx                                    # 财务趋势Chart.js图表

src/features/dashboard/components/
└── RecentTrades.tsx                                         # 最近交易列表组件
```

### 3.2 修改文件（19个）

| 文件 | 改动摘要 |
|------|---------|
| `src/config/constants.ts` | `LAYOUT.rightPanelWidth` 320→340, 新增 `STALE_TIMES.announcement` |
| `src/components/layout/AppLayout.tsx` | 引入 `WebSocketProgress` 组件 |
| `src/components/layout/Header.tsx` | 新增 `WsStatusBadge` (WebSocket 状态灯) |
| `src/components/layout/LeftPanel.tsx` | 底部新增 WebSocket 状态指示器 + 快捷操作入口 |
| `src/components/layout/RightPanel.tsx` | 新增"公告"、"笔记"、"策略分析"三个 Tab，更新宽度引用 |
| `src/features/stockList/StockList.tsx` | 集成 `DeleteStockDialog` + WebSocket 价格订阅 |
| `src/features/stockList/StockCard.tsx` | 显示实时价格（价格/涨跌幅） |
| `src/features/backtest/components/BacktestPanel.tsx` | 集成 `useBacktestProgress`，新增策略库卡片 |
| `src/features/trades/components/TradePanel.tsx` | 新增按股票统计表格、筛选栏、分页 |
| `src/features/finance/components/FinancePanel.tsx` | Overview 增加板块字段，集成 `FinanceTrendChart` |
| `src/features/stats/components/StatsPanel.tsx` | 资金流向增加散户净流入 |
| `src/features/stats/components/GranularitySelector.tsx` | 增加自定义日期范围输入 |
| `src/features/dashboard/components/DashboardPanel.tsx` | 新增快捷操作区 + 数据状态区 + 最近交易区 |
| `src/features/factor/components/FactorPanel.tsx` | 增加因子权重自定义 |
| `src/services/klineService.ts` | 新增 `getDeleteStats` 方法 |
| `src/services/backtestService.ts` | 新增 `getDeleteStats` (对应用) |
| `src/stores/useAppStore.ts` | 新增 `quickActions` 相关状态 (可选) |
| `src/types/backtest.ts` | 确保 `BacktestProgress` 完整 |
| `src/types/finance.ts` | 确保 `FinanceTrendPoint` / `FinanceChartType` 完整 |

### 3.3 文件统计

| 类型 | 数量 |
|------|------|
| 新增文件 | 20 |
| 修改文件 | 19 |
| **总计涉及** | **39 个文件** |

---

## 四、数据结构和接口

### 4.1 新类型定义

```typescript
// ===== src/types/announcement.ts =====

export type AnnouncementType = 'positive' | 'negative' | 'neutral';

export interface Announcement {
  id: string;
  stock_code: string;
  stock_name: string;
  title: string;
  content: string;
  announce_type: AnnouncementType;
  publish_date: string;       // ISO 8601
  source: string;
}

export interface AnnouncementFilter {
  stock_code?: string;
  announce_type?: AnnouncementType;
  page?: number;
  pageSize?: number;
}

export interface AnnouncementListResponse {
  items: Announcement[];
  total: number;
}

// ===== src/types/note.ts =====

export interface UserNote {
  id: string;
  stockCode: string;
  title: string;
  content: string;           // 纯文本，最大 10KB
  createdAt: string;         // ISO 8601
  updatedAt: string;         // ISO 8601
}

export interface CreateNoteInput {
  stockCode: string;
  title: string;
  content: string;
}

// ===== src/types/strategyAnalysis.ts =====

export type StrategyCategory = 'trend' | 'mean_reversion' | 'momentum' | 'breakout';

export interface StrategyInfo {
  id: string;
  name: string;
  category: StrategyCategory;
  description: string;
  params: StrategyParam[];
  suitableMarkets: string[];
  riskLevel: 'low' | 'medium' | 'high';
}

export interface StrategyParam {
  name: string;
  type: 'number' | 'select' | 'boolean';
  default: number | string | boolean;
  range?: { min: number; max: number; step?: number };
  options?: { label: string; value: string | number }[];
  description: string;
}
```

### 4.2 Store 扩展方案

```typescript
// ===== src/stores/useNoteStore.ts (NEW) =====

import { create } from 'zustand';
import { persist, devtools } from 'zustand/middleware';
import type { UserNote, CreateNoteInput } from '@/types/note';

interface NoteState {
  notes: UserNote[];
  addNote: (input: CreateNoteInput) => UserNote;
  updateNote: (id: string, content: string) => void;
  deleteNote: (id: string) => void;
  getNotesByStock: (stockCode: string) => UserNote[];
}

export const useNoteStore = create<NoteState>()(
  devtools(
    persist(
      (set, get) => ({
        notes: [],
        addNote: (input) => {
          const note: UserNote = {
            id: crypto.randomUUID(),
            stockCode: input.stockCode,
            title: input.title,
            content: input.content,
            createdAt: new Date().toISOString(),
            updatedAt: new Date().toISOString(),
          };
          set((s) => ({ notes: [note, ...s.notes] }));
          return note;
        },
        updateNote: (id, content) =>
          set((s) => ({
            notes: s.notes.map((n) =>
              n.id === id
                ? { ...n, content, updatedAt: new Date().toISOString() }
                : n,
            ),
          })),
        deleteNote: (id) =>
          set((s) => ({ notes: s.notes.filter((n) => n.id !== id) })),
        getNotesByStock: (stockCode) =>
          get().notes.filter((n) => n.stockCode === stockCode),
      }),
      { name: 'NoteStore' },
    ),
    { name: 'NoteStore' },
  ),
);
```

### 4.3 API 接口契约

```
# ===== 公告 (需与后端确认) =====
GET  /api/announcements/{code}?page=1&pageSize=20&type=positive
Response: { success: true, data: { items: Announcement[], total: number } }

# ===== 删除统计 (需与后端确认) =====
GET  /api/stocks/{code}/delete-stats
Response: {
  success: true,
  data: { klineCount: number, tradeCount: number, dateRange: string }
}

# ===== 实时价格 WebSocket (需与后端确认) =====
# 已有 price_update 消息类型，需确认数据格式:
{ type: "price_update", data: { code: "SH.600519", price: 1850.00, change: 2.35, changePercent: 0.13 } }
```

---

## 五、程序调用流程

### 5.1 删除股票确认流程

```mermaid
sequenceDiagram
    participant User
    participant StockList
    participant useDeleteStock
    participant klineService
    participant DeleteStockDialog
    participant useStockStore
    participant API

    User->>StockList: 点击 StockCard 的 X 按钮
    StockList->>useDeleteStock: queryDeleteStats(code)
    useDeleteStock->>klineService: getDeleteStats(code)
    klineService->>API: GET /api/stocks/{code}/delete-stats
    API-->>klineService: { klineCount, tradeCount, dateRange }
    klineService-->>useDeleteStock: DeleteStockStats
    useDeleteStock-->>StockList: stats data
    StockList->>DeleteStockDialog: open=true, stats, onConfirm, onCancel
    User->>DeleteStockDialog: 点击"确认删除"
    DeleteStockDialog->>StockList: onConfirm()
    StockList->>useStockStore: removeFromWatchlist(code)
    StockList->>API: DELETE /api/stocks/{code} (async)
    StockList->>StockList: toast("删除成功")
    StockList->>DeleteStockDialog: open=false
```

### 5.2 回测进度 WebSocket 流程

```mermaid
sequenceDiagram
    participant User
    participant BacktestPanel
    participant useBacktestProgress
    participant useWebSocket
    participant wsService
    participant useAppStore
    participant WebSocketProgress
    participant Backend

    User->>BacktestPanel: 点击"运行回测"
    BacktestPanel->>Backend: POST /api/backtest/{code} (HTTP)
    Backend-->>BacktestPanel: { task_id: "bt-001" }

    BacktestPanel->>useBacktestProgress: startProgress(taskId)
    useBacktestProgress->>useWebSocket: subscribeByTaskId("bt-001", handler)
    useBacktestProgress->>useAppStore: setProgressVisible(true)

    loop 进度推送
        Backend-->>wsService: WS message { type: "progress", data: { task_id, progress, detail, status } }
        wsService-->>useWebSocket: dispatch to taskId handler
        useWebSocket-->>useBacktestProgress: progress update
        useBacktestProgress->>useAppStore: setProgress({ progress, detail, status })
        useAppStore-->>WebSocketProgress: re-render with new progress
    end

    Backend-->>wsService: WS message { status: "done", progress: 100 }
    wsService-->>useBacktestProgress: complete
    useBacktestProgress->>useAppStore: hideProgress()
    useBacktestProgress->>BacktestPanel: refetch backtest results
```

### 5.3 用户笔记 CRUD 流程

```mermaid
sequenceDiagram
    participant User
    participant NotesPanel
    participant NoteEditor
    participant NoteHistory
    participant useNoteStore
    participant localStorage

    Note: All storage is local (localStorage via zustand/persist)

    User->>NotesPanel: 打开笔记 Tab
    NotesPanel->>NoteEditor: render (currentStock)
    NotesPanel->>NoteHistory: render (notes for currentStock)
    NoteHistory->>useNoteStore: getNotesByStock(currentStock)
    useNoteStore-->>NoteHistory: UserNote[]

    User->>NoteEditor: 输入标题和内容，点击保存
    NoteEditor->>useNoteStore: addNote({ stockCode, title, content })
    useNoteStore->>localStorage: persist new note
    useNoteStore-->>NoteHistory: re-render with new note

    User->>NoteHistory: 点击某条笔记
    NoteHistory->>NoteEditor: loadNote(note)
    User->>NoteEditor: 修改内容，点击更新
    NoteEditor->>useNoteStore: updateNote(id, newContent)
    useNoteStore->>localStorage: persist update

    User->>NoteHistory: 点击删除
    NoteHistory->>useNoteStore: deleteNote(id)
    useNoteStore->>localStorage: persist deletion
```

### 5.4 公告加载流程

```mermaid
sequenceDiagram
    participant RightPanel
    participant AnnouncementPanel
    participant useAnnouncements
    participant announcementService
    participant API

    RightPanel->>AnnouncementPanel: mount (activeTab === 'announcement')
    AnnouncementPanel->>useAnnouncements: useAnnouncements(currentStock)
    useAnnouncements->>announcementService: getAnnouncements(code, filter)
    announcementService->>API: GET /api/announcements/{code}
    API-->>announcementService: { items, total }
    announcementService-->>useAnnouncements: Announcement[]
    useAnnouncements-->>AnnouncementPanel: { data, isLoading }

    AnnouncementPanel->>AnnouncementPanel: render announcement cards
    User->>AnnouncementPanel: 点击展开/切换类型筛选
    AnnouncementPanel->>useAnnouncements: refetch with new filter
```

---

## 六、任务列表

> ⚠️ **硬性约束**: 最多 5 个任务。每个任务至少包含 3 个相关文件。T01 固定为项目基础设施。

| ID | 名称 | 描述 | 依赖 | 优先级 | 涉及文件 |
|----|------|------|------|--------|---------|
| **T01** | **项目基础设施（类型 + 服务 + Store + 全局 Layout）** | (1) 新增 `types/announcement.ts` `types/note.ts` `types/strategyAnalysis.ts` 类型定义; (2) 新增 `services/announcementService.ts`; (3) 新增 `stores/useNoteStore.ts` (zustand/persist); (4) `config/constants.ts`: `LAYOUT.rightPanelWidth` 320→340, 新增 `STALE_TIMES.announcement`; (5) `AppLayout.tsx` 引入 `WebSocketProgress` 全局进度条; (6) `Header.tsx` 新增 WS 状态指示灯; (7) `LeftPanel.tsx` 底部加 WS 状态 + 快捷操作入口; (8) `RightPanel.tsx` 新增"公告""笔记""策略分析" Tab (占位) | 无 | P0 | `types/announcement.ts`(新), `types/note.ts`(新), `types/strategyAnalysis.ts`(新), `services/announcementService.ts`(新), `stores/useNoteStore.ts`(新), `config/constants.ts`(改), `AppLayout.tsx`(改), `Header.tsx`(改), `LeftPanel.tsx`(改), `RightPanel.tsx`(改) |
| **T02** | **P0 存量模块补齐（删除确认 + 交易筛选分页 + 统计/财务增强）** | (1) `StockList` 集成 `DeleteStockDialog` + 新增 `useDeleteStock` hook + `klineService.getDeleteStats`; (2) `TradePanel` 新增按股票统计表格 (`TradeSummary.by_stock`) + 类型/日期筛选栏 + 分页控件; (3) `FinancePanel` Overview 补板块字段 + 新增 `FinanceTrendChart` 组件 (Chart.js 柱状图: 营收/利润/现金流/EPS 趋势); (4) `StatsPanel` 资金流向补"散户净流入"字段; (5) `GranularitySelector` 补自定义日期范围输入 | T01 | P0 | `StockList.tsx`(改), `useDeleteStock.ts`(新), `klineService.ts`(改), `TradePanel.tsx`(改), `FinancePanel.tsx`(改), `FinanceTrendChart.tsx`(新), `StatsPanel.tsx`(改), `GranularitySelector.tsx`(改) |
| **T03** | **P0 全新模块（回测进度 + 公告 + 笔记 + 策略分析）** | (1) `useBacktestProgress` hook + `BacktestPanel` 集成 WebSocket 实时进度订阅; (2) `AnnouncementPanel` (卡片列表 + 类型筛选 + 展开详情) + `useAnnouncements` hook; (3) `NotesPanel` (编辑器 + 历史列表) + `NoteEditor` + `NoteHistory` + `useNotes` hook; (4) `StrategyAnalysisPanel` (策略类型/参数/适用市场/风险等级); (5) `RightPanel` Tab 内容对接完成; (6) 公告 mock 数据（如后端未就绪） | T01 | P0 | `useBacktestProgress.ts`(新), `BacktestPanel.tsx`(改), `AnnouncementPanel.tsx`(新), `useAnnouncements.ts`(新), `NotesPanel.tsx`(新), `NoteEditor.tsx`(新), `NoteHistory.tsx`(新), `useNotes.ts`(新), `StrategyAnalysisPanel.tsx`(新), `RightPanel.tsx`(改) |
| **T04** | **P1 增强（仪表盘快捷操作 + 实时价格 + 策略库 + 因子权重）** | (1) `DashboardPanel` 新增快捷操作按钮区 + 数据状态展示区 + `RecentTrades` 最近交易列表; (2) `StockCard` 显示实时价格/涨跌幅 + `useRealtimePrices` WebSocket Hook; (3) `BacktestPanel` 新增策略库侧边卡片展示; (4) `FactorPanel` 增加因子权重自定义 UI (Slider + 因子增删); (5) `LeftPanel` 快捷操作入口联动 DashboardPanel | T02, T03 | P1 | `DashboardPanel.tsx`(改), `RecentTrades.tsx`(新), `StockCard.tsx`(改), `useRealtimePrices.ts`(新), `BacktestPanel.tsx`(改), `FactorPanel.tsx`(改), `LeftPanel.tsx`(改) |
| **T05** | **集成测试 + 边界处理 + 全量回归** | (1) 所有 53 项功能覆盖核对 (对照 PRD 清单); (2) 边界情况修复: 空状态/加载态/错误态/断网态; (3) 回归测试现有功能确保不被破坏; (4) 340px 侧栏渲染性能检查; (5) 公告数据源最终对接 (如后端已 ready); (6) WebSocket 连通性测试 (进度/价格/状态) | T04 | P1 | 所有 T01-T04 涉及文件 (约 35 个文件回归验证) |

**P0 总预估**: ~8.5 人天 (T01+T02+T03) | **P1 总预估**: ~5 人天 (T04+T05) | **合计**: ~13.5 人天

---

## 七、依赖包列表

### 7.1 无需新增 npm 包

当前 `package.json` 已覆盖所有需求:

| 包名 | 用途 | 版本 |
|------|------|------|
| `chart.js` | 财务趋势图 (柱状+折线混合) | ^4.4.6 |
| `react-chartjs-2` | Chart.js React 封装 | ^5.2.0 |
| `@mui/material` | UI 组件 (DatePicker, Select, Dialog, Tabs...) | ^5.16.7 |
| `@mui/icons-material` | 图标 | ^5.16.7 |
| `date-fns` | 日期格式化 | ^3.6.0 |
| `zustand` | 状态管理 + persist 中间件 | ^5.0.14 |
| `lightweight-charts` | K 线图渲染 | ^5.0.0 |

**结论**: 无需 `npm install` 任何新包。

备注:
- MUI v5 的 `DatePicker` 需要 `@mui/x-date-pickers`，但当前用原生 `<input type="date">` 或 MUI `TextField type="date"` 即可，不增加依赖。
- 笔记编辑器使用 MUI `TextField multiline`，不引入富文本编辑器。

---

## 八、共享知识

### 8.1 命名规范

```
组件文件: PascalCase.tsx          # AnnouncementPanel.tsx
Hook 文件: useXxx.ts / camelCase  # useAnnouncements.ts
类型文件: camelCase.ts            # announcement.ts
服务文件: xxxService.ts           # announcementService.ts
Store文件: useXxxStore.ts         # useNoteStore.ts
```

### 8.2 组件模式 (与现有代码一致)

```tsx
// 特征模块结构
src/features/{name}/
├── hooks/
│   └── use{Name}.ts           # React Query hooks
└── components/
    └── {Name}Panel.tsx         # 主面板组件

// 服务层 (纯函数，无 React 依赖)
src/services/{name}Service.ts

// 类型集中管理
src/types/{name}.ts

// Store (Zustand + devtools)
src/stores/use{Name}Store.ts
```

### 8.3 错误处理策略

```tsx
// 所有数据获取遵循统一模式:
const { data, isLoading, error } = useApiQuery(...);

// 加载态
if (isLoading) return <CircularProgress />;

// 错误态
if (error) return <Typography color="error">{error.message}</Typography>;

// 空数据态
if (!data) return <EmptyState text="暂无数据" />;

// 正常渲染
return <DataView data={data} />;
```

### 8.4 颜色与主题

- 始终使用 `COLORS` 常量 (`@/config/constants`)，不硬编码颜色
- 涨: `COLORS.colorUp` (#f85149 红色，A股习惯)
- 跌: `COLORS.colorDown` (#3fb950 绿色)
- 所有 MUI 组件使用 `sx` prop + COLORS 引用

### 8.5 API 约定

- 所有 API 路径以 `/api/` 为前缀（Vite proxy）
- axios 响应拦截器自动解包 `response.data`
- 错误通过 throw Error 传播，React Query 捕获
- WebSocket 消息格式: `{ type: string, data: unknown, timestamp: string }`

### 8.6 TypeScript 严格度

- 已有 `tsconfig.json` 配置 `strict: true`
- 所有新增文件需保持严格类型
- Props 使用 `interface` 而非 `type`（与现有一致）
- 避免 `any`，优先使用 `unknown` + 类型守卫

---

## 九、待明确事项

以下问题需要产品经理 (Alice) 或后端团队确认：

### 9.1 需后端确认（阻塞项）

| # | 问题 | 影响任务 | 备注 |
|---|------|---------|------|
| 1 | `GET /api/announcements/{code}` 是否已实现？返回格式？ | T01, T04 | 如未实现，前端先 mock 数据开发 |
| 2 | `GET /api/stocks/{code}/delete-stats` 是否已实现？ | T02 | 如未实现，前端可在删除前查询现有数据估算 |
| 3 | WebSocket `price_update` 消息的确切数据格式？ | T02, T07 | 需确认字段名和数据类型 |
| 4 | WebSocket `progress` 消息中 `task_id` 是否与 HTTP 回测请求返回值一致？ | T04 | 确认 task_id 关联机制 |

### 9.2 需产品确认

| # | 问题 | 建议 |
|---|------|------|
| 1 | 公告列表是否需要分页？ | 建议: 默认 20 条/页，支持加载更多 |
| 2 | 笔记是否支持富文本（加粗/列表等）？ | 建议: P0 阶段纯文本，P2 引入富文本 |
| 3 | 快捷操作按钮的具体操作有哪些？ | 建议: 获取数据/快速回测/异常检测/行业分析 (对应旧版) |
| 4 | 左面板是否保留额外的 WS 状态指示器？ | 建议: 是，Header + LeftPanel 双处显示 |

### 9.3 低风险假设

以下为合理假设，无明显风险：

- `FinanceTrendPoint` 类型已定义且与后端数据匹配
- `TradeSummary.by_stock` 字段后端已返回
- `useAppStore` 的 progress 机制（setProgress/hideProgress）在回测场景正常工作
- localStorage 有足够空间存储笔记数据（预计 <100KB）

---

## 十、任务依赖图

```mermaid
graph TD
    T01["T01: 项目基础设施<br/>(类型+服务+Store+Layout)"] --> T02["T02: P0 存量模块补齐<br/>(删除确认+交易+财务+统计)"]
    T01 --> T03["T03: P0 全新模块<br/>(回测进度+公告+笔记+策略分析)"]
    T02 --> T04["T04: P1 增强<br/>(仪表盘+实时价格+策略库+因子)"]
    T03 --> T04
    T04 --> T05["T05: 集成测试<br/>(53项核对+回归+对接)"]

    style T01 fill:#3b82f6,color:#fff
    style T02 fill:#3b82f6,color:#fff
    style T03 fill:#3b82f6,color:#fff
    style T04 fill:#8b5cf6,color:#fff
    style T05 fill:#8b5cf6,color:#fff
```

**图例**: 🔵 P0 (T01-T03) | 🟣 P1 (T04-T05)

**关键路径**: T01 → T02 → T04 → T05 (串行路径，~8.5d)
**并行机会**: T02 和 T03 可同时启动（均只依赖 T01），缩短总工期 ~2.5d

---

> **文档结束** — 此架构设计已包含完整的实现路径、文件列表、数据结构、调用流程和任务分解。工程师应严格按照任务列表 T01→T05 顺序实施。
