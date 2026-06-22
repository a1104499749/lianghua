# Lianghua 量化软件 UI 优化方案

**文档定位**：以用户为中心，从用户交互、功能反应等用户体验角度分析和优化当前项目。

**阅读指南**：
- 产品经理/设计师：重点关注 §1（背景）、§2（功能清单）、§5（用户体验问题）、§6（优化方案）
- 前端开发：重点关注 §3（技术架构）、§6（优化方案）、§7（实施路线图）
- 后端开发：重点关注 §3（技术架构）、§6.3（API充分利用）

**依据文档**：
- `docs/ui/10_UI线框设计_SmartWorkspace_v3.md`
- `docs/ui/10_渲染架构设计_SmartWorkspace_v3.md`
- `docs/API架构升级/前端DDD架构与各领域设计-v2.md`

---

## §1. 背景与目标

### 1.1 当前状态

Lianghua 量化软件已完成 V3 架构升级，采用 DDD（领域驱动设计）前端架构，实现 8 领域 × 三栏布局的 SmartWorkspace。当前已完成：
- ✅ V3 架构重构（无向后兼容）
- ✅ 三栏布局（LeftSidebar + CenterPanel + RightPanel）
- ✅ 8 领域路由与组件注册
- ✅ WebSocket 推送 + React Query 缓存
- ✅ 基础 UI 组件（Button/Dialog/Table/Form 等）

**但是**，通过代码审查发现：
- ❌ 部分领域使用**模拟数据**（market-data FeatureContent）
- ⚠️ 部分操作按钮**无实际功能**（如"新建因子"、"批量回测"、"导出"等）
- ⚠️ 后端 API **未充分利用**（如 signal/score、factor/evaluate、portfolio/trades/summary 等）
- ⚠️ 用户体验**交互反馈不及时**（Loading/Error 状态处理不完善）

### 1.2 优化目标

**以用户为中心**，从以下 3 个维度优化：

| 维度 | 当前问题 | 优化目标 |
|------|---------|----------|
| **数据真实性** | market-data FeatureContent 使用模拟数据 | 接入真实 API（snapshot、realtime、search 等） |
| **功能完整性** | 操作按钮无实际功能 | 补充功能实现或移除无效按钮 |
| **交互反馈** | Loading/Error 状态不完善 | 完善状态处理 + 优化交互反馈 |

**次级目标**：
- API 充分利用：补充分利用后端已有能力
- 视觉设计：优化量化软件专业风格
- 用户交互流程：简化操作流程，提升效率

---

## §2. 功能清单

### 2.1 核心功能（已实现但需优化）

| 功能模块 | 当前状态 | 问题 | 优化优先级 |
|----------|----------|------|------------|
| **K 线图表** | ✅ 已实现（Lightweight Charts v5） | 无 | - |
| **因子列表** | ✅ 已实现（GET /factor/list） | 评价/批量回测按钮无功能 | **P0** |
| **策略列表** | ✅ 已实现（GET /strategy/list） | 信号生成已实现，但规则 CRUD 未完整 | P1 |
| **回测执行** | ✅ 已实现（POST /strategy/backtest） | 结果对比/导出无功能 | P1 |
| **持仓列表** | ✅ 已实现（GET /portfolio/positions） | 模拟下单已实现，但资金流水/历史成交无功能 | P1 |
| **实时行情** | ⚠️ 部分实现（使用模拟数据） | **应使用真实 API**（snapshot/realtime） | **P0** |
| **信号规则** | ⚠️ 部分实现（只显示列表） | 规则 CRUD 未完整实现 | P1 |
| **成交记录** | ⚠️ 部分实现（TradesPanel） | 摘要分析无功能 | P2 |

### 2.2 高级功能（后端已实现，前端未充分利用）

| 功能 | 后端 API | 前端状态 | 优化优先级 |
|------|-----------|----------|------------|
| **因子评分** | `GET /signal/score/{code}` | ❌ 未实现 | **P0** |
| **因子综合评价** | `POST /factor/evaluate` | ❌ 未实现 | P1 |
| **批量因子评价** | `POST /factor/full_evaluation` | ❌ 未实现 | P1 |
| **选出最佳因子** | `GET /factor/best` | ❌ 未实现 | P1 |
| **异步因子计算** | `POST /factor/calc-async` | ⚠️ 可能已实现，需确认 | P1 |
| **读取因子结果** | `GET /factor/results` | ❌ 未实现 | P1 |
| **信号扫描** | `POST /signal/scan` | ❌ 未实现 | P1 |
| **因子相关性分析** | `POST /signal/correlation` | ❌ 未实现 | P2 |
| **成交记录摘要** | `GET /portfolio/trades/summary` | ❌ 未实现 | P2 |
| **持仓快照（实时）** | `GET /portfolio/holdings/snapshot` | ⚠️ 可能已部分实现 | P1 |
| **股票搜索** | `GET /market-data/search` | ❌ 未实现 | **P0** |
| **实时行情订阅** | `POST /market-data/realtime/subscribe` | ❌ 未实现 | P1 |
| **K 线 markers BFF** | `GET /market-data/kline/{code}/markers` | ⚠️ 可能已部分实现 | P1 |
| **futu 状态/额度** | `GET /market-data/futu/status` / `quota` | ⚠️ 可能已显示但不完整 | P2 |

### 2.3 用户操作流（典型场景）

#### 场景 1：查看股票行情 + 技术分析
**当前流程**：
1. 用户在 LeftSidebar 自选股列表点击股票 → URL 变化 → K 线加载
2. CenterPanel 显示 K 线图表（Section 2）
3. CenterPanel 下方 FeatureContent 显示**模拟数据**（实时行情、盘口、技术面信号、资金面、板块信息）
4. RightPanel SmartContext 显示 K 线摘要

**问题**：
- 步骤 3 显示模拟数据，用户无法看到真实行情
- 技术面信号是硬编码的，不是真实计算

**优化后流程**：
1. 用户在 LeftSidebar 自选股列表点击股票 → URL 变化 → K 线加载
2. CenterPanel 显示 K 线图表（Section 2）
3. CenterPanel 下方 FeatureContent 调用 `GET /market-data/snapshot`（或 `snapshot-fallback`）显示**真实行情**
4. FeatureContent 调用技术指标计算（或预设指标）显示**真实技术面信号**
5. RightPanel SmartContext 显示 K 线摘要 + 实时价（WebSocket 推送）

#### 场景 2：因子分析 + 回测
**当前流程**：
1. 用户点击 TopBar "因子" 导航 → URL 变化 → factor 领域激活
2. CenterPanel FeatureContent 显示因子列表（可按分类筛选）
3. 用户点击"命名"按钮 → 调用 LLM 命名（Phase 7）
4. 用户点击"批量回测"按钮 → **无反应**（未实现）

**问题**：
- "批量回测"、"导出因子组合"、"因子相关性矩阵"按钮无功能
- 未充分利用 `POST /factor/evaluate`、`/factor/full_evaluation`、`/factor/best` 等 API

**优化后流程**：
1. 用户点击 TopBar "因子" 导航 → URL 变化 → factor 领域激活
2. CenterPanel FeatureContent 显示因子列表（可按分类筛选）
3. 用户勾选多个因子 → 点击"批量评价" → 调用 `POST /factor/full_evaluation` → 显示 IC/IR 对比表
4. 用户点击"选出最佳" → 调用 `GET /factor/best` → 显示 TOP 5 因子
5. 用户点击"相关性分析" → 调用 `POST /signal/correlation` → 显示相关性热力图
6. 用户点击"批量回测" → 调用 `POST /strategy/backtest`（多策略）→ 显示回测结果对比

#### 场景 3：策略编辑 + 信号生成
**当前流程**：
1. 用户点击 TopBar "策略" 导航 → URL 变化 → strategy 领域激活
2. CenterPanel FeatureContent 显示策略列表
3. 用户点击某策略的"信号"按钮 → 调用 `POST /strategy/signals` → 显示信号统计
4. 用户双击策略 → 叠加到 K 线（通过 StrategyMarkerProvider）

**问题**：
- 信号规则 CRUD 未完整实现（只能查看列表，不能创建/编辑/删除）
- 未充分利用 `GET /signal/rules`、`POST /signal/rules` 等 API

**优化后流程**：
1. 用户点击 TopBar "策略" 导航 → URL 变化 → strategy 领域激活
2. CenterPanel FeatureContent 显示策略列表 + 信号规则列表
3. 用户点击"新建规则" → 弹出 Dialog → 调用 `POST /signal/rules` → 创建规则
4. 用户点击某策略的"信号"按钮 → 调用 `POST /strategy/signals` → 显示信号统计
5. 用户双击策略 → 叠加到 K 线
6. 用户点击"扫描信号" → 调用 `POST /signal/scan` → 显示扫描结果

---

## §3. 技术架构

### 3.1 前端分层（V3 DDD）

```
frontend/src/
├── app/                          # 应用层（布局 + 路由）
│   ├── AppLayout.tsx             # 三栏根布局
│   ├── components/               # 布局组件（LeftSidebar/CenterPanel/RightPanel）
│   └── layout/                  # 顶部栏 + 底部状态栏
├── domains/                     # 领域层（8 领域）
│   ├── market-data/             # 市场数据领域
│   │   ├── components/          # FeatureContent + SmartContextPanel + KLineChart
│   │   ├── hooks/              # useKLineQuery + useRealtimeQuote
│   │   ├── services/           # klineApi.ts（orval 生成）
│   │   ├── store/              # useKLineDataStore + useWatchlistStore
│   │   └── engine/             # KLineChartEngine（Lightweight Charts v5）
│   ├── factor/                 # 因子领域
│   ├── strategy/               # 策略领域
│   ├── backtest/               # 回测领域
│   ├── portfolio/               # 持仓领域
│   ├── monitor/                 # 监控领域
│   ├── report/                  # 报告领域
│   └── risk/                   # 风险领域
├── shared/                      # 共享层
│   ├── components/              # 共享 UI 组件（Button/Dialog/Table/Form）
│   ├── config/                 # 注册表（featureContentRegistry + smartContextRegistry）
│   ├── hooks/                  # 共享 hooks（useWsQuerySync + useFactorCalcWs）
│   ├── store/                  # useGlobalStore（全局导航 + 布局状态）
│   └── utils/                  # 工具函数（cn + toLwcTime + dateRange）
└── infrastructure/              # 基础设施层
    ├── cache/                   # React Query client（queryClient）
    └── api/                    # apiClient.ts + wsService.ts
```

**关键设计**：
- **Container/Engine 分层**：Engine 不知道 store，Container 是唯一桥接
- **注册表模式**：featureContentRegistry + smartContextRegistry 按 currentDomain 动态切换
- **URL 作为单一数据源**：`useLocation` → `useGlobalStore.currentDomain` → 各面板切换

### 3.2 后端分层（V2 DDD）

```
backend/
├── presentation/                # 表现层（FastAPI 路由）
│   ├── api/v1/                # v1 API 路由（9 个模块）
│   │   ├── market_data.py
│   │   ├── factors.py
│   │   ├── strategies.py
│   │   ├── backtests.py
│   │   ├── portfolio.py
│   │   ├── alerts.py
│   │   ├── risks.py
│   │   ├── reports.py
│   │   └── signals.py
│   └── deps.py                # FastAPI Depends() 工厂
├── applications/                # 应用服务层（跨领域编排）
│   ├── market_data/
│   ├── factor/
│   ├── strategy/
│   ├── portfolio/
│   └── signal/
├── domains/                    # 领域层（实体 + 领域服务）
│   ├── chanlun/                # K 线中枢（第 8 个领域）
│   ├── factor/
│   ├── strategy/
│   └── portfolio/
├── infrastructure/              # 基础设施层（Repository 实现）
│   ├── market_data/
│   │   └── futu_repository.py  # 富途 API Repository
│   └── portfolio/
└── core/                        # 核心层（Protocol 定义 + 工具函数）
```

**关键设计**：
- **依赖注入**：Protocol 定义 → infrastructure 实现 → deps.py 工厂 → Depends 注入
- **Application Service 三准则**：跨领域调用 / 事务边界 / 复杂流程编排（5+ 步）
- **异步边界**：futu-api/pandas/numpy 是同步库，路由层用 async def，仓储层用同步实现

### 3.3 数据流

```
用户操作
  ↓
URL 变化（BrowserRouter）
  ↓
useLocation 解析 → useGlobalStore.setCurrentDomain()
  ↓
CenterPanel/RightPanel 注册表切换
  ↓
领域 Hook（useKLineQuery/useFactorList/useStrategyList/...）
  ↓
React Query（orval 生成的 customInstance）
  ↓
后端 API（/api/v1/*）
  ↓
应用服务（applications/*/services.py）
  ↓
领域服务（domains/*/services.py）
  ↓
Repository（infrastructure/*/repositories.py）
  ↓
SQLite 缓存 / futu-api 回源
```

**WebSocket 推送**：
```
后端推送（factor_calc_progress / chanlun_update / ...）
  ↓
WebSocket Service（infrastructure/websocket/）
  ↓
前端 wsService.ts（订阅 + 事件分发）
  ↓
React Query 缓存自动刷新（useWsQuerySync）
  ↓
UI 自动更新
```

---

## §4. 当前状态详细分析

### 4.1 前端各领域状态

#### 4.1.1 market-data（市场数据）— **P0 优先级**

**FeatureContent（`frontend/src/domains/market-data/components/FeatureContent.tsx`）**：
- ❌ **使用模拟数据**：
  - `mockQuoteDetail()` — 模拟实时行情（开盘/最高/最低/昨收/成交量/成交额/换手率/市盈率/市值）
  - `mockOrderBook()` — 模拟盘口数据（买卖五档）
  - `TECH_SIGNALS` — 硬编码技术面信号（MA/MACD/RSI/KDJ/布林带）
  - `CAPITAL_FLOW` — 硬编码资金面（主力净流入/北向资金/融资余额）
  - `SECTOR_INFO` — 硬编码板块/同行信息
- ✅ **布局完整**：实时行情表、盘口数据、技术面信号、资金面、板块/同行（5 个 section）

**SmartContextPanel（`frontend/src/domains/market-data/components/SmartContextPanel.tsx`）**：
- ✅ **接入真实 API**：`useKLineQuery`（GET /market-data/kline，取最近 5 根计算涨跌）
- ⚠️ **操作按钮无功能**：
  - "添加自选" → `onAction('add-to-watchlist')` — 未实现
  - "添加对比" → `onAction('add-to-compare')` — 未实现
  - "查看财报" → `onAction('view-financial-report')` — 未实现

**问题总结**：
1. FeatureContent 显示模拟数据，用户无法看到真实行情
2. 操作按钮无功能，用户点击后无反馈

**优化方案（§6.1）**：
1. 接入 `GET /market-data/snapshot`（或 `snapshot-fallback`）替换模拟数据
2. 接入 `POST /market-data/realtime/subscribe` 实现实时推送
3. 实现操作按钮功能（添加自选/添加对比/查看财报）

#### 4.1.2 factor（因子分析）— **P1 优先级**

**FeatureContent（`frontend/src/domains/factor/components/FeatureContent.tsx`）**：
- ✅ **接入真实 API**：`useFactorList()`（GET /factor/list）显示因子列表
- ✅ **LLM 命名**：`useNameFactor()`（POST /factor/name）已实现
- ⚠️ **批量操作按钮无功能**：
  - "+ 新建因子" → 未实现
  - "批量回测" → 未实现
  - "导出因子组合" → 未实现
  - "因子相关性矩阵" → 未实现

**SmartContextPanel（`frontend/src/domains/factor/components/SmartContextPanel.tsx`）**：
- ✅ **接入真实 API**：`useFactorList()` 显示 TOP 因子 + 因子分布统计
- ⚠️ **操作按钮无功能**：
  - "+ 叠加K线" → `onAction('add-to-kline-overlay')` — 可能已实现，需确认
  - "编辑因子" → `onAction('edit-factor')` — 未实现
  - "批量回测" → `onAction('batch-backtest')` — 未实现

**问题总结**：
1. 批量操作按钮无功能，用户无法批量评价/回测/导出
2. 未充分利用后端 API（evaluate/full_evaluation/best/calc-async/results）

**优化方案（§6.2）**：
1. 实现"批量评价"功能（调用 `POST /factor/full_evaluation`）
2. 实现"选出最佳"功能（调用 `GET /factor/best`）
3. 实现"相关性分析"功能（调用 `POST /signal/correlation`）
4. 实现"批量回测"功能（调用 `POST /strategy/backtest` 多策略）

#### 4.1.3 strategy（策略）— **P1 优先级**

**FeatureContent（`frontend/src/domains/strategy/components/FeatureContent.tsx`）**：
- ✅ **接入真实 API**：
  - `useStrategyList()`（GET /strategy/list）显示策略列表
  - `useGenerateSignals()`（POST /strategy/signals）生成信号
  - `useSignalRules()`（GET /signal/rules）显示信号规则
  - `useSignalStats()`（GET /signal/stats）显示信号统计
- ✅ **K 线叠加**：双击策略 → 叠加/取消叠加到 K 线（通过 StrategyMarkerProvider）
- ⚠️ **批量操作按钮无功能**：
  - "+ 新建策略" → 未实现
  - "批量回测" → 未实现
  - "导出信号" → 未实现
  - "订阅告警" → 未实现

**SmartContextPanel（`frontend/src/domains/strategy/components/SmartContextPanel.tsx`）**：
- ✅ **接入真实 API**：
  - `useSignalStats()` 显示关键指标（规则数/信号总数/已过滤）
  - `useSignalHistory()`（GET /signal/history）显示最近信号 TOP3
- ⚠️ **操作按钮无功能**：
  - "+ 叠K线" → `onAction('add-to-kline-overlay')` — 可能已实现，需确认
  - "编辑策略" → `onAction('edit-strategy')` — 未实现
  - "订阅告警" → `onAction('subscribe-alert')` — 未实现

**问题总结**：
1. 信号规则 CRUD 未完整实现（只能查看列表，不能创建/编辑/删除）
2. 批量操作按钮无功能

**优化方案（§6.3）**：
1. 实现信号规则 CRUD（调用 `POST /signal/rules`、`PUT /signal/rules/{rule_id}`、`DELETE /signal/rules/{rule_id}`）
2. 实现"扫描信号"功能（调用 `POST /signal/scan`）
3. 实现"新建策略"功能（调用 `POST /strategy/...` — 需确认后端是否有对应 API）
4. 实现"订阅告警"功能（WebSocket 推送 + 通知）

#### 4.1.4 backtest（回测）— **P1 优先级**

**FeatureContent（`frontend/src/domains/backtest/components/FeatureContent.tsx`）**：
- ✅ **接入真实 API**：`useRunBacktest()`（POST /strategy/backtest）执行回测
- ✅ **回测配置**：策略选择/初始资金/成交模式（T+1/T+0/自动）
- ✅ **回测结果显示**：总收益/夏普/最大回撤/胜率/交易次数
- ⚠️ **批量操作按钮无功能**：
  - "+ 新建回测" → 未实现（可能与当前配置表单重复）
  - "结果对比" → 未实现
  - "导出报告" → 未实现
  - "蒙特卡洛" → 未实现

**SmartContextPanel（`frontend/src/domains/backtest/components/SmartContextPanel.tsx`）**：
- ⚠️ **需要查看实现** — 可能未完整实现

**问题总结**：
1. 回测结果对比未实现（用户无法对比多策略回测结果）
2. 导出报告未实现（用户无法保存/分享回测结果）

**优化方案（§6.4）**：
1. 实现"结果对比"功能（多策略回测结果对比表 + 图表）
2. 实现"导出报告"功能（PDF/Excel 导出）
3. 实现"蒙特卡洛模拟"功能（调用后端 API — 需确认是否有对应 API）

#### 4.1.5 portfolio（持仓）— **P1 优先级**

**FeatureContent（`frontend/src/domains/portfolio/components/FeatureContent.tsx`）**：
- ✅ **接入真实 API**：
  - `usePortfolioStatus()`（GET /portfolio/status）显示资金账户
  - `usePositions()`（GET /portfolio/positions）显示持仓列表
  - `useSubmitOrder()`（POST /portfolio/orders/submit）提交订单
- ✅ **模拟下单**：买入/卖出表单（价格/数量）
- ✅ **Tab 切换**：总览/交易记录/快照
- ⚠️ **批量操作按钮无功能**：
  - "一键调仓" → 未实现
  - "导出持仓" → 未实现
  - "资金流水" → 未实现
  - "历史成交" → 未实现（TradesPanel 可能已部分实现）

**SmartContextPanel（`frontend/src/domains/portfolio/components/SmartContextPanel.tsx`）**：
- ⚠️ **需要查看实现** — 可能未完整实现

**问题总结**：
1. 成交记录摘要未充分利用（`GET /portfolio/trades/summary`）
2. 持仓快照未充分利用（`GET /portfolio/holdings/snapshot`）

**优化方案（§6.5）**：
1. 实现"成交记录摘要"功能（调用 `GET /portfolio/trades/summary`）
2. 实现"持仓快照（实时）"功能（调用 `GET /portfolio/holdings/snapshot`）
3. 实现"导出持仓"功能（Excel 导出）
4. 实现"资金流水"功能（调用 `GET /portfolio/trades` + 按日期汇总）

#### 4.1.6 monitor、report、risk — **P2 优先级**

**当前状态**：通过代码搜索发现这 3 个领域已有基础实现（FeatureContent + SmartContextPanel），但功能可能不完整。

**优化方案（§6.6）**：
1. 审查这 3 个领域的实现完整性
2. 补充缺失功能（参考 §2.2 高级功能清单）
3. 优化用户体验（参考 §5 用户体验问题分析）

### 4.2 后端 API 利用情况

#### 4.2.1 已充分利用的 API

| API | 前端调用位置 | 状态 |
|-----|---------------|------|
| `GET /market-data/kline` | `useKLineQuery()` | ✅ 已充分利用 |
| `GET /factor/list` | `useFactorList()` | ✅ 已充分利用 |
| `POST /factor/name` | `useNameFactor()` | ✅ 已充分利用 |
| `GET /strategy/list` | `useStrategyList()` | ✅ 已充分利用 |
| `POST /strategy/signals` | `useGenerateSignals()` | ✅ 已充分利用 |
| `POST /strategy/backtest` | `useRunBacktest()` | ✅ 已充分利用 |
| `GET /portfolio/status` | `usePortfolioStatus()` | ✅ 已充分利用 |
| `GET /portfolio/positions` | `usePositions()` | ✅ 已充分利用 |
| `POST /portfolio/orders/submit` | `useSubmitOrder()` | ✅ 已充分利用 |
| `GET /signal/rules` | `useSignalRules()` | ✅ 已充分利用 |
| `GET /signal/stats` | `useSignalStats()` | ✅ 已充分利用 |
| `GET /signal/history` | `useSignalHistory()` | ✅ 已充分利用 |

#### 4.2.2 未充分利用的 API（**P0/P1 优先级**）

| API | 功能 | 前端状态 | 优化优先级 |
|-----|------|----------|------------|
| `GET /market-data/snapshot` | 实时行情快照 | ❌ 未利用（FeatureContent 使用模拟数据） | **P0** |
| `GET /market-data/snapshot-fallback` | 行情快照（fallback） | ❌ 未利用 | **P0** |
| `GET /market-data/search` | 搜索股票 | ❌ 未利用（LeftSidebar 应有搜索功能） | **P0** |
| `POST /market-data/realtime/subscribe` | 订阅实时行情 | ❌ 未利用 | P1 |
| `GET /market-data/kline/{code}/markers` | K 线 markers BFF | ⚠️ 可能已部分利用 | P1 |
| `GET /factor/evaluate` | 因子综合评价 | ❌ 未利用 | P1 |
| `POST /factor/full_evaluation` | 批量因子评价 | ❌ 未利用 | P1 |
| `GET /factor/best` | 选出最佳因子 | ❌ 未利用 | P1 |
| `POST /factor/calc-async` | 异步因子计算 | ⚠️ 可能已利用 | P1 |
| `GET /factor/results` | 读取因子结果 | ❌ 未利用 | P1 |
| `POST /signal/score` | 因子评分 | ❌ 未利用 | **P0** |
| `POST /signal/scan` | 扫描信号 | ❌ 未利用 | P1 |
| `POST /signal/correlation` | 因子相关性分析 | ❌ 未利用 | P2 |
| `GET /portfolio/trades/summary` | 成交记录摘要 | ❌ 未利用 | P2 |
| `GET /portfolio/holdings/snapshot` | 持仓快照（实时） | ⚠️ 可能已部分利用 | P1 |
| `POST /portfolio/statements/sync` | 同步对账单 | ⚠️ 可能已利用 | P2 |

---

## §5. 用户体验问题详细分析

### 5.1 数据真实性问题（**P0 优先级**）

#### 问题 1：market-data FeatureContent 使用模拟数据

**位置**：`frontend/src/domains/market-data/components/FeatureContent.tsx`

**问题描述**：
- 实时行情表、盘口数据、技术面信号、资金面、板块/同行信息全部使用模拟数据
- 用户无法看到真实行情，无法基于真实数据做决策

**影响**：
- 用户无法信任软件（看到的数据是假的）
- 无法基于真实行情做技术分析
- 无法判断买卖时机

**优化方案（§6.1.1）**：
1. 接入 `GET /market-data/snapshot`（或 `snapshot-fallback`）获取实时行情
2. 接入 `POST /market-data/realtime/subscribe` 订阅实时推送
3. 技术指标计算（MA/MACD/RSI/KDJ/布林带）调用后端 API 或前端计算

### 5.2 功能完整性问题（**P0/P1 优先级**）

#### 问题 2：操作按钮无实际功能

**位置**：所有领域的 FeatureContent（factor/strategy/backtest/portfolio）

**问题描述**：
- 很多操作按钮只有 UI，没有实际功能
- 用户点击后无反馈，体验极差

**影响**：
- 用户以为功能存在，点击后发现无效，产生"被骗"的感觉
- 无法完成完整工作流（如因子分析 → 回测 → 导出报告）

**优化方案（§6.2）**：
1. 补充功能实现（调用后端 API）
2. 如果功能暂时无法实现，先移除按钮或禁用（并添加 Tooltip 说明）
3. 添加 Loading/Error/Success 状态反馈

### 5.3 交互反馈问题（**P1 优先级**）

#### 问题 3：Loading/Error 状态处理不完善

**位置**：所有领域的 FeatureContent + SmartContextPanel

**问题描述**：
- 部分组件有 Loading/Error 状态（如 factor FeatureContent），但部分组件没有
- 错误提示不够友好（如"加载失败：..."，用户不知道该怎么办）

**影响**：
- 用户不知道系统在干什么（没有 Loading 提示）
- 用户不知道出了什么错（错误提示不友好）
- 用户不知道该怎么办（没有错误恢复建议）

**优化方案（§6.7）**：
1. 所有数据请求都添加 Loading/Error/Success 状态
2. 错误提示友好化（说明原因 + 提供解决方案）
3. 添加重试按钮（Error 状态时显示）

### 5.4 API 充分利用问题（**P1 优先级**）

#### 问题 4：后端 API 未充分利用

**位置**：§4.2.2 未充分利用的 API

**问题描述**：
- 后端已实现很多 API（如因子评分、信号扫描、相关性分析等）
- 前端未充分利用这些 API，导致功能缺失

**影响**：
- 用户无法使用高级功能（如因子评分、信号扫描等）
- 软件竞争力下降（同类产品可能有这些功能）

**优化方案（§6.3）**：
1. 补充缺失功能（调用后端 API）
2. 优化数据流（减少不必要的请求）
3. 添加缓存策略（React Query 缓存）

### 5.5 视觉设计问题（**P2 优先级**）

#### 问题 5：量化软件专业风格不够

**位置**：整体 UI 设计

**问题描述**：
- 当前 UI 风格偏向通用后台管理系统，不够"量化"
- 缺少量化软件特有的视觉元素（如实时行情闪烁、K 线红绿配色、技术指标叠加等）

**影响**：
- 用户不感觉这是专业量化软件
- 用户学习成本高（不熟悉的交互模式）

**优化方案（§6.8）**：
1. 优化颜色系统（红涨绿跌 + 量化软件常用配色）
2. 添加实时行情闪烁动画（价格变化时闪烁）
3. 优化 K 线图表（添加技术指标叠加、画线工具等）

### 5.6 用户交互流程问题（**P1 优先级**）

#### 问题 6：操作流程不够流畅

**位置**：典型用户场景（§2.3）

**问题描述**：
- 用户需要多次点击才能完成一个任务（如因子分析 → 回测 → 导出报告）
- 关键信息不够突出（如实时行情、信号提醒等）

**影响**：
- 用户效率低（多次点击）
- 用户错过关键信息（如信号提醒）

**优化方案（§6.9）**：
1. 简化操作流程（减少不必要的点击）
2. 添加快捷键（如空格暂停/播放 K 线、Ctrl+S 保存策略等）
3. 优化信息层次（关键信息突出显示）

---

## §6. 优化方案

### 6.1 数据真实性优化（**P0 优先级**）

#### 6.1.1 接入实时行情 API

**目标**：替换 market-data FeatureContent 的模拟数据为真实 API

**实施步骤**：

1. **创建 `useSnapshotQuery` Hook**（参考 `useKLineQuery` 实现）：
   ```typescript
   // frontend/src/domains/market-data/hooks/useSnapshotQuery.ts
   import { useQuery } from '@tanstack/react-query';
   import { getSnapshot } from '../services/klineApi';

   export function useSnapshotQuery(codes: string[]) {
     return useQuery({
       queryKey: ['snapshot', codes],
       queryFn: async () => {
         const response = await getSnapshot(codes.join(','));
         return response.data;
       },
       enabled: codes.length > 0,
       refetchInterval: 3000, // 每 3 秒刷新一次
     });
   }
   ```

2. **修改 FeatureContent**，接入 `useSnapshotQuery`：
   ```typescript
   // frontend/src/domains/market-data/components/FeatureContent.tsx
   export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
     const { data: snapshot, isLoading, error } = useSnapshotQuery(symbol ? [symbol] : []);

     // 替换 mockQuoteDetail(symbol) 为真实数据
     const quote = useMemo(() => {
       if (!snapshot || snapshot.rows.length === 0) return null;
       const row = snapshot.rows[0];
       return {
         open: row.open,
         high: row.high,
         low: row.low,
         preClose: row.prev_close,
         volume: row.volume,
         amount: row.amount,
         turnoverRate: row.turnover_rate,
         peRatio: row.pe_ratio,
         marketCap: row.market_cap,
         floatMarketCap: row.float_market_cap,
       };
     }, [snapshot]);

     // ... 渲染逻辑
   };
   ```

3. **接入实时订阅**（可选，优化实时性）：
   ```typescript
   // frontend/src/domains/market-data/hooks/useRealtimeQuote.ts
   import { useEffect } from 'react';
   import { useGlobalStore } from '@shared/store/useGlobalStore';
   import { subscribeRealtime, unsubscribeRealtime } from '../services/klineApi';

   export function useRealtimeQuote(code: string) {
     const currentSymbol = useGlobalStore((s) => s.currentSymbol);

     useEffect(() => {
       if (!code) return;
       // 订阅实时行情
       subscribeRealtime(code);
       return () => {
         // 取消订阅
         unsubscribeRealtime(code);
       };
     }, [code]);
   }
   ```

**验证标准**：
- [ ] FeatureContent 显示真实实时行情（开盘/最高/最低/昨收/成交量/成交额等）
- [ ] 行情数据每 3 秒自动刷新（或 WebSocket 推送）
- [ ] 盘口数据（买卖五档）显示真实数据

#### 6.1.2 接入股票搜索 API

**目标**：在 LeftSidebar 添加股票搜索功能

**实施步骤**：

1. **创建 `useSearchStock` Hook**：
   ```typescript
   // frontend/src/domains/market-data/hooks/useSearchStock.ts
   import { useState, useDebounce } from 'use-debounce';
   import { useQuery } from '@tanstack/react-query';
   import { searchStock } from '../services/klineApi';

   export function useSearchStock(keyword: string) {
     const debouncedKeyword = useDebounce(keyword, 500); // 防抖 500ms
     return useQuery({
       queryKey: ['search', debouncedKeyword],
       queryFn: async () => {
         const response = await searchStock(debouncedKeyword);
         return response.data;
       },
       enabled: debouncedKeyword.length >= 2, // 至少 2 个字符才搜索
     });
   }
   ```

2. **修改 LeftSidebar**，添加搜索框：
   ```typescript
   // frontend/src/app/components/LeftSidebar.tsx
   import { useSearchStock } from '@domains/market-data/hooks/useSearchStock';

   export const LeftSidebar: React.FC<LeftSidebarProps> = ({ className }) => {
     const [searchKeyword, setSearchKeyword] = useState('');
     const { data: searchResults, isLoading } = useSearchStock(searchKeyword);

     return (
       <aside ...>
         {/* 搜索框 */}
         <input
           type="text"
           value={searchKeyword}
           onChange={(e) => setSearchKeyword(e.target.value)}
           placeholder="搜索股票..."
           className="w-full rounded border border-border bg-deep-space-2/60 px-2 py-1 text-xs text-text-primary"
         />

         {/* 搜索结果 */}
         {searchResults && (
           <ul>
             {searchResults.rows.map((row) => (
               <li key={row.code} onClick={() => {
                 // 切换到该股票
                 useGlobalStore.getState().setCurrentSymbol(row.code);
               }}>
                 {row.name} ({row.code})
               </li>
             ))}
           </ul>
         )}
         ...
       </aside>
     );
   };
   ```

**验证标准**：
- [ ] LeftSidebar 顶部显示搜索框
- [ ] 输入股票代码/名称，显示搜索结果
- [ ] 点击搜索结果，切换到该股票

### 6.2 功能完整性优化（**P0/P1 优先级**）

#### 6.2.1 实现因子批量评价功能

**目标**：补充 factor FeatureContent "批量回测" 按钮功能

**实施步骤**：

1. **创建 `useFullEvaluation` Mutation Hook**：
   ```typescript
   // frontend/src/domains/factor/hooks/useFactor.ts
   import { useMutation } from '@tanstack/react-query';
   import { fullEvaluation } from '../services/factorApi';

   export function useFullEvaluation() {
     return useMutation({
       mutationFn: async ({ code, factors }: { code: string; factors: string[] }) => {
         const response = await fullEvaluation({ code, factors });
         return response.data;
       },
     });
   }
   ```

2. **修改 Factor FeatureContent**，实现"批量评价"按钮：
   ```typescript
   // frontend/src/domains/factor/components/FeatureContent.tsx
   export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
     const [selectedFactors, setSelectedFactors] = useState<string[]>([]);
     const fullEvaluationMutation = useFullEvaluation();

     const handleBatchEvaluate = () => {
       if (!symbol || selectedFactors.length === 0) return;
       fullEvaluationMutation.mutate({ code: symbol, factors: selectedFactors });
     };

     return (
       <div>
         {/* 因子列表（添加复选框） */}
         {filteredFactors.map((factor) => (
           <div key={factor.name}>
             <input
               type="checkbox"
               checked={selectedFactors.includes(factor.name)}
               onChange={(e) => {
                 if (e.target.checked) {
                   setSelectedFactors([...selectedFactors, factor.name]);
                 } else {
                   setSelectedFactors(selectedFactors.filter((f) => f !== factor.name));
                 }
               }}
             />
             <span>{factor.name}</span>
           </div>
         ))}

         {/* 批量评价按钮 */}
         <button
           onClick={handleBatchEvaluate}
           disabled={fullEvaluationMutation.isPending || selectedFactors.length === 0}
         >
           {fullEvaluationMutation.isPending ? '评价中...' : '批量评价'}
         </button>

         {/* 评价结果 */}
         {fullEvaluationMutation.data && (
           <table>
             <thead>
               <tr>
                 <th>因子</th>
                 <th>IC</th>
                 <th>IR</th>
               </tr>
             </thead>
             <tbody>
               {fullEvaluationMutation.data.results.map((r) => (
                 <tr key={r.factor}>
                   <td>{r.factor}</td>
                   <td>{r.ic.toFixed(4)}</td>
                   <td>{r.ir.toFixed(4)}</td>
                 </tr>
               ))}
             </tbody>
           </table>
         )}
       </div>
     );
   };
   ```

**验证标准**：
- [ ] 因子列表添加复选框（支持多选）
- [ ] 点击"批量评价"按钮，调用 `POST /factor/full_evaluation`
- [ ] 显示评价结果（IC/IR 对比表）

#### 6.2.2 实现信号规则 CRUD 功能

**目标**：补充 strategy FeatureContent 信号规则的新建/编辑/删除功能

**实施步骤**：

1. **创建 `useSaveRule` 和 `useDeleteRule` Mutation Hooks**：
   ```typescript
   // frontend/src/domains/strategy/hooks/useSignal.ts
   import { useMutation, useQueryClient } from '@tanstack/react-query';
   import { saveRule, deleteRule } from '../services/signalApi';

   export function useSaveRule() {
     const queryClient = useQueryClient();
     return useMutation({
       mutationFn: async (rule: RuleSpec) => {
         const response = await saveRule(rule);
         return response.data;
       },
       onSuccess: () => {
         // 刷新规则列表
         queryClient.invalidateQueries({ queryKey: ['signal', 'rules'] });
       },
     });
   }

   export function useDeleteRule() {
     const queryClient = useQueryClient();
     return useMutation({
       mutationFn: async (ruleId: string) => {
         const response = await deleteRule(ruleId);
         return response.data;
       },
       onSuccess: () => {
         queryClient.invalidateQueries({ queryKey: ['signal', 'rules'] });
       },
     });
   }
   ```

2. **修改 Strategy FeatureContent**，添加"新建规则"按钮和 Dialog：
   ```typescript
   // frontend/src/domains/strategy/components/FeatureContent.tsx
   import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@shared/components/ui';

   export const FeatureContent: React.FC<StrategyFeatureContentProps> = ({ symbol }) => {
     const [ruleDialogOpen, setRuleDialogOpen] = useState(false);
     const [editingRule, setEditingRule] = useState<RuleSpec | null>(null);
     const saveRuleMutation = useSaveRule();
     const deleteRuleMutation = useDeleteRule();

     const handleSaveRule = (rule: RuleSpec) => {
       saveRuleMutation.mutate(rule);
       setRuleDialogOpen(false);
     };

     const handleDeleteRule = (ruleId: string) => {
       if (confirm('确定删除该规则？')) {
         deleteRuleMutation.mutate(ruleId);
       }
     };

     return (
       <div>
         {/* 信号规则列表 */}
         {rules.map((rule) => (
           <div key={rule.id}>
             <span>{rule.name}</span>
             <button onClick={() => {
               setEditingRule(rule);
               setRuleDialogOpen(true);
             }}>编辑</button>
             <button onClick={() => handleDeleteRule(rule.id)}>删除</button>
           </div>
         ))}

         {/* 新建规则按钮 */}
         <button onClick={() => {
           setEditingRule(null);
           setRuleDialogOpen(true);
         }}>+ 新建规则</button>

         {/* 规则编辑 Dialog */}
         <Dialog open={ruleDialogOpen} onOpenChange={setRuleDialogOpen}>
           <DialogContent>
             <DialogHeader>
               <DialogTitle>{editingRule ? '编辑规则' : '新建规则'}</DialogTitle>
             </DialogHeader>
             {/* 规则编辑表单 */}
             <RuleEditForm
               rule={editingRule}
               onSave={handleSaveRule}
               isSaving={saveRuleMutation.isPending}
             />
           </DialogContent>
         </Dialog>
       </div>
     );
   };
   ```

**验证标准**：
- [ ] 信号规则列表添加"编辑"和"删除"按钮
- [ ] 点击"新建规则"按钮，弹出 Dialog
- [ ] Dialog 中填写规则信息，点击保存，调用 `POST /signal/rules`
- [ ] 点击"编辑"按钮，弹出 Dialog（预填充规则信息），点击保存，调用 `PUT /signal/rules/{rule_id}`
- [ ] 点击"删除"按钮，确认后调用 `DELETE /signal/rules/{rule_id}`

### 6.3 API 充分利用优化（**P1 优先级**）

#### 6.3.1 实现因子评分功能

**目标**：在 factor SmartContextPanel 或 FeatureContent 中添加因子评分显示

**实施步骤**：

1. **创建 `useFactorScore` Query Hook**：
   ```typescript
   // frontend/src/domains/factor/hooks/useFactor.ts
   import { useQuery } from '@tanstack/react-query';
   import { getFactorScore } from '../services/factorApi';

   export function useFactorScore(code: string, period: string = 'K_DAY', lastN: number = 60) {
     return useQuery({
       queryKey: ['factorScore', code, period, lastN],
       queryFn: async () => {
         const response = await getFactorScore(code, period, lastN);
         return response.data;
       },
       enabled: !!code,
     });
   }
   ```

2. **修改 Factor SmartContextPanel**，添加因子评分显示：
   ```typescript
   // frontend/src/domains/factor/components/SmartContextPanel.tsx
   export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
     const { data: scoreData, isLoading, error } = useFactorScore(symbol);

     return (
       <div>
         {/* 因子评分 */}
         {scoreData && (
           <section>
             <h3>因子评分</h3>
             <dl>
               <dt>综合评分</dt>
               <dd>{scoreData.total_score.toFixed(2)}</dd>
               <dt>排名</dt>
               <dd>{scoreData.rank}/{scoreData.total}</dd>
             </dl>
           </section>
         )}
         ...
       </div>
     );
   };
   ```

**验证标准**：
- [ ] factor SmartContextPanel 显示因子评分（综合评分 + 排名）
- [ ] 评分数据来自 `GET /signal/score/{code}`

#### 6.3.2 实现信号扫描功能

**目标**：在 strategy FeatureContent 中添加信号扫描功能

**实施步骤**：

1. **创建 `useScanSignals` Mutation Hook**：
   ```typescript
   // frontend/src/domains/strategy/hooks/useSignal.ts
   import { useMutation } from '@tanstack/react-query';
   import { scanSignals } from '../services/signalApi';

   export function useScanSignals() {
     return useMutation({
       mutationFn: async ({ code, klineType, ruleIds }: { code: string; klineType: string; ruleIds?: string[] }) => {
         const response = await scanSignals({ code, kline_type: klineType, rule_ids: ruleIds });
         return response.data;
       },
     });
   }
   ```

2. **修改 Strategy FeatureContent**，添加"扫描信号"按钮：
   ```typescript
   // frontend/src/domains/strategy/components/FeatureContent.tsx
   export const FeatureContent: React.FC<StrategyFeatureContentProps> = ({ symbol }) => {
     const scanSignalsMutation = useScanSignals();

     const handleScanSignals = () => {
       if (!symbol) return;
       scanSignalsMutation.mutate({ code: symbol, klineType: klineType });
     };

     return (
       <div>
         {/* 扫描信号按钮 */}
         <button onClick={handleScanSignals} disabled={scanSignalsMutation.isPending}>
           {scanSignalsMutation.isPending ? '扫描中...' : '扫描信号'}
         </button>

         {/* 扫描结果 */}
         {scanSignalsMutation.data && (
           <section>
             <h3>扫描结果</h3>
             <ul>
               {scanSignalsMutation.data.signals.map((signal, idx) => (
                 <li key={idx}>
                   {signal.time_key} - {signal.direction} - {signal.code}
                 </li>
               ))}
             </ul>
           </section>
         )}
       </div>
     );
   };
   ```

**验证标准**：
- [ ] 点击"扫描信号"按钮，调用 `POST /signal/scan`
- [ ] 显示扫描结果（时间/方向/代码）

### 6.4 交互反馈优化（**P1 优先级**）

#### 6.4.1 完善 Loading/Error/Success 状态

**目标**：所有数据请求都添加完整的状态处理

**实施步骤**：

1. **统一 Loading 状态 UI**：
   ```typescript
   // frontend/src/shared/components/ui/LoadingSpinner.tsx
   import { Loader2 } from 'lucide-react';

   export function LoadingSpinner({ size = 'default' }: { size?: 'small' | 'default' | 'large' }) {
     const sizeClass = {
       small: 'h-3 w-3',
       default: 'h-5 w-5',
       large: 'h-8 w-8',
     }[size];

     return (
       <div className="flex items-center justify-center p-4">
         <Loader2 className={`${sizeClass} animate-spin text-quantum-blue-light`} />
         <span className="ml-2 text-sm text-text-secondary">加载中...</span>
       </div>
     );
   }
   ```

2. **统一 Error 状态 UI**：
   ```typescript
   // frontend/src/shared/components/ui/ErrorDisplay.tsx
   import { AlertCircle } from 'lucide-react';

   export function ErrorDisplay({ error, onRetry }: { error: Error; onRetry?: () => void }) {
     return (
       <div className="flex flex-col items-center justify-center p-4 text-center">
         <AlertCircle className="h-8 w-8 text-destructive" />
         <p className="mt-2 text-sm font-medium text-destructive">加载失败</p>
         <p className="mt-1 text-xs text-text-secondary">{error.message}</p>
         {onRetry && (
           <button
             onClick={onRetry}
             className="mt-3 rounded border border-destructive px-3 py-1 text-xs text-destructive transition-colors hover:bg-destructive/10"
           >
             重试
           </button>
         )}
       </div>
     );
   }
   ```

3. **修改所有数据请求组件**，使用统一的 Loading/Error UI：
   ```typescript
   // frontend/src/domains/factor/components/FeatureContent.tsx
   export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
     const { data, isLoading, error } = useFactorList();

     if (isLoading) return <LoadingSpinner />;
     if (error) return <ErrorDisplay error={error} onRetry={() => queryClient.invalidateQueries(['factor', 'list'])} />;

     return (
       <div>
         {/* 正常渲染逻辑 */}
       </div>
     );
   };
   ```

**验证标准**：
- [ ] 所有数据请求组件都有 Loading 状态 UI
- [ ] 所有数据请求组件都有 Error 状态 UI
- [ ] Error 状态显示友好错误提示 + 重试按钮

### 6.5 视觉设计优化（**P2 优先级**）

#### 6.5.1 优化颜色系统

**目标**：红涨绿跌 + 量化软件常用配色

**实施步骤**：

1. **修改 `theme.css`**，添加红涨绿跌配色：
   ```css
   /* frontend/src/shared/styles/theme.css */
   :root {
     /* 红涨绿跌（中国 A 股习惯）*/
     --color-up: 255, 77, 77;        /* #FF4D4D 红 */
     --color-down: 0, 195, 118;      /* #00C376 绿 */
     --color-up-bg: 255, 77, 77, 0.1;
     --color-down-bg: 0, 195, 118, 0.1;

     /* 量化软件常用配色 */
     --color-quantum-blue: 0, 102, 255;    /* #0066FF 量子蓝 */
     --color-quantum-cyan: 0, 255, 255;   /* #00FFFF 量子青 */
     --color-quantum-purple: 153, 102, 255; /* #9966FF 量子紫 */
     --color-quantum-green: 0, 255, 128;   /* #00FF80 量子绿 */
   }
   ```

2. **修改组件**，使用红涨绿跌配色：
   ```typescript
   // frontend/src/shared/utils/cn.ts
   export function cn(...classes: (string | boolean | undefined)[]) {
     return classes.filter(Boolean).join(' ');
   }

   // 在组件中使用
   <span className={cn(
     'tabular-nums',
     change >= 0 ? 'text-[rgb(var(--color-up))]' : 'text-[rgb(var(--color-down))]',
   )}>
     {change >= 0 ? '+' : ''}{change.toFixed(2)}
   </span>
   ```

**验证标准**：
- [ ] 实时行情、K 线图表、持仓列表等都使用红涨绿跌配色
- [ ] 颜色系统统一（不硬编码颜色值）

#### 6.5.2 添加实时行情闪烁动画

**目标**：价格变化时闪烁，提升实时感

**实施步骤**：

1. **创建 `usePriceFlash` Hook**：
   ```typescript
   // frontend/src/shared/hooks/usePriceFlash.ts
   import { useState, useEffect, useRef } from 'react';

   export function usePriceFlash(currentPrice: number) {
     const [flash, setFlash] = useState<'up' | 'down' | null>(null);
     const prevPrice = useRef(currentPrice);

     useEffect(() => {
       if (currentPrice > prevPrice.current) {
         setFlash('up');
       } else if (currentPrice < prevPrice.current) {
         setFlash('down');
       }
       prevPrice.current = currentPrice;

       // 500ms 后取消闪烁
       const timer = setTimeout(() => setFlash(null), 500);
       return () => clearTimeout(timer);
     }, [currentPrice]);

     return flash;
   }
   ```

2. **修改实时行情显示组件**，添加闪烁动画：
   ```typescript
   // frontend/src/domains/market-data/components/SmartContextPanel.tsx
   export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol }) => {
     const { data } = useKLineQuery(symbol ? { code: symbol, kline_type: 'K_DAY', count: 5 } : null);
     const latestPrice = data?.rows?.[data.rows.length - 1]?.close ?? 0;
     const flash = usePriceFlash(latestPrice);

     return (
       <div>
         <span
           className={cn(
             'font-mono text-sm font-bold tabular-nums',
             flash === 'up' && 'animate-flash-up',
             flash === 'down' && 'animate-flash-down',
           )}
         >
           {latestPrice.toFixed(2)}
         </span>
       </div>
     );
   };
   ```

3. **添加 CSS 动画**：
   ```css
   /* frontend/src/shared/styles/theme.css */
   @keyframes flash-up {
     0% { background-color: rgba(var(--color-up), 0.3); }
     100% { background-color: transparent; }
   }

   @keyframes flash-down {
     0% { background-color: rgba(var(--color-down), 0.3); }
     100% { background-color: transparent; }
   }

   .animate-flash-up {
     animation: flash-up 0.5s ease-out;
   }

   .animate-flash-down {
     animation: flash-down 0.5s ease-out;
   }
   ```

**验证标准**：
- [ ] 实时行情价格变化时有闪烁动画
- [ ] 上涨闪烁红色，下跌闪烁绿色

---

## §7. 实施路线图

### 7.1 第一阶段（**P0 优先级**，预计 1-2 周）

| 任务 | 涉及文件 | 验证标准 |
|------|----------|----------|
| **接入实时行情 API** | `useSnapshotQuery.ts`<br/>`FeatureContent.tsx` | FeatureContent 显示真实实时行情 |
| **接入股票搜索 API** | `useSearchStock.ts`<br/>`LeftSidebar.tsx` | LeftSidebar 显示搜索框 + 搜索结果 |
| **实现因子批量评价** | `useFullEvaluation.ts`<br/>`FeatureContent.tsx` | 因子列表多选 + 批量评价结果显示 |

### 7.2 第二阶段（**P1 优先级**，预计 2-3 周）

| 任务 | 涉及文件 | 验证标准 |
|------|----------|----------|
| **实现信号规则 CRUD** | `useSaveRule.ts`<br/>`useDeleteRule.ts`<br/>`FeatureContent.tsx` | 信号规则新建/编辑/删除功能完整 |
| **实现因子评分** | `useFactorScore.ts`<br/>`SmartContextPanel.tsx` | factor SmartContextPanel 显示因子评分 |
| **实现信号扫描** | `useScanSignals.ts`<br/>`FeatureContent.tsx` | 点击"扫描信号"按钮，显示扫描结果 |
| **完善状态处理** | `LoadingSpinner.tsx`<br/>`ErrorDisplay.tsx`<br/>所有数据请求组件 | 所有组件都有 Loading/Error/Success 状态 |

### 7.3 第三阶段（**P2 优先级**，预计 1-2 周）

| 任务 | 涉及文件 | 验证标准 |
|------|----------|----------|
| **优化颜色系统** | `theme.css`<br/>所有组件 | 红涨绿跌配色统一 |
| **添加实时闪烁动画** | `usePriceFlash.ts`<br/>`SmartContextPanel.tsx`<br/>`theme.css` | 价格变化时有闪烁动画 |
| **实现成交记录摘要** | `useTradesSummary.ts`<br/>`FeatureContent.tsx` | portfolio FeatureContent 显示成交摘要 |
| **实现持仓快照（实时）** | `useHoldingsSnapshot.ts`<br/>`SmartContextPanel.tsx` | 持仓列表显示实时行情 |

---

## §8. 附录

### 8.1 技术细节

#### 8.1.1 React Query 缓存策略

```typescript
// frontend/src/shared/cache/queryClient.ts
import { QueryClient } from '@tanstack/react-query';

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // 缓存 5 分钟
      staleTime: 5 * 60 * 1000,
      // 缓存 10 分钟
      cacheTime: 10 * 60 * 1000,
      // 窗口聚焦时不重新获取
      refetchOnWindowFocus: false,
      // 网络重连时重新获取
      refetchOnReconnect: true,
    },
  },
});
```

#### 8.1.2 WebSocket 事件处理

```typescript
// frontend/src/shared/hooks/useWsQuerySync.ts
import { useEffect } from 'react';
import { queryClient } from '@shared/cache/queryClient';
import { useAppStore } from '@shared/store/useAppStore';

export function useWsQuerySync() {
  const wsStatus = useAppStore((s) => s.wsStatus);

  useEffect(() => {
    if (wsStatus !== 'connected') return;

    // 监听 WebSocket 事件
    const handleFactorCalcProgress = (event: CustomEvent) => {
      const { code, kline_type, progress } = event.detail;
      // 因子计算进度更新，可以选择性刷新 UI
      console.log(`Factor calc progress: ${code} ${kline_type} ${progress}%`);
    };

    const handleKLineUpdate = (event: CustomEvent) => {
      const { code, kline_type, data } = event.detail;
      // K 线数据更新，刷新缓存
      queryClient.invalidateQueries({ queryKey: ['kline', code, kline_type] });
    };

    window.addEventListener('ws:factor_calc_progress', handleFactorCalcProgress as any);
    window.addEventListener('ws:kline_update', handleKLineUpdate as any);

    return () => {
      window.removeEventListener('ws:factor_calc_progress', handleFactorCalcProgress as any);
      window.removeEventListener('ws:kline_update', handleKLineUpdate as any);
    };
  }, [wsStatus]);
}
```

### 8.2 参考资料

- **Lianghua 项目文档**：
  - `docs/ui/10_UI线框设计_SmartWorkspace_v3.md`
  - `docs/ui/10_渲染架构设计_SmartWorkspace_v3.md`
  - `docs/API架构升级/前端DDD架构与各领域设计-v2.md`
  - `docs/因子系统-架构与边界.md`
  - `docs/信号预警与统计分析统一架构设计-v2.0.md`

- **技术规范**：
  - `.trae/rules/00-project-overview.md`
  - `.trae/rules/01-backend.md`
  - `.trae/rules/02-frontend.md`
  - `.trae/rules/03-api-contract.md`

- **行业标准**：
  - TradingView（K 线图表标杆）
  - 富途牛牛（实时行情 + 量化分析）
  - 同花顺（A 股量化软件标杆）

---

**文档版本**：v1.0  
**最后更新**：2026-06-22  
**作者**：WorkBuddy AI  
**审核**：待 Edward 审核
