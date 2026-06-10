# 系统架构设计文档 — Bob（架构师）

> 基于 PRD 需求分析，对现有富途量化分析系统进行三项核心功能增量升级：
> 1. **G1 数据管理闭环** — 股票删除功能（P0）
> 2. **G2 交易分析可视化** — K线图重构 + 交易记录叠加（P0+P1）
> 3. **G3 财务数据一站式** — 财务报表 + 公司概况展示（P0+P1）

---

## Part A: 系统设计

### 1. 实现方案

#### 1.1 现状分析（已有能力 vs 缺失）

| 层 | 已有 | 缺失 |
|----|------|------|
| **后端-数据层** | `DataCache.delete_stock_cascade()` 17表级联删除、`get_stock_data_stats()` 数据统计、4张财务表 + CRUD | 无 |
| **后端-API层** | `web/api/finance.py` 6个接口（income/balance/cashflow/profile/sync/overview）、`/api/trades` 交易记录接口 | 缺少 `DELETE /api/stocks/<code>` 股票删除路由、`GET /api/data_stats/<code>` 数据统计路由 |
| **后端-配置** | `config.py` 已有 `load_stocks()`/`save_stocks()` + `stocks.json` 持久化 | 无 |
| **前端-K线** | `KLineManager` 使用 TradingView LC 4.1，有 candleSeries + volumeSeries + 多股票叠加 | 缺少交易记录 markers 叠加、指标注册表、副图面板 |
| **前端-股票管理** | 股票列表 UI + 搜索添加 | 缺少删除按钮、确认弹窗、删除逻辑 |
| **前端-财务** | — | 缺少 `finance.js` 整个前端模块 |

#### 1.2 核心技术挑战

| 挑战 | 分析 | 解决方案 |
|------|------|----------|
| **级联删除完整性** | 已有 `delete_stock_cascade()` 覆盖17张表，需新增 API 路由暴露给前端 | 在 `data_ops.py` 新增 DELETE 路由，调用已有方法 |
| **config.py 同步** | 删除后需从 `stocks.json` 移除 | 已有 `save_stocks()`，路由中调用即可 |
| **K线 markers 叠加** | TradingView LC 的 `setMarkers()` 只绑定到 CandlestickSeries | 按 code 筛选交易记录 → 格式化为 LC Marker 格式 → `candleSeries.setMarkers()` |
| **交易记录格式映射** | `business_type` 是文本字段（含"买入"/"卖出"），需映射到 markers | 按文本匹配：含"买"→ belowBar/arrowUp/green，含"卖"→ aboveBar/arrowDown/red |
| **副图面板联动** | 需同步多个独立 Chart 的 crosshair/timeScale | `CanvasSyncManager` 通过 `subscribeCrosshairMove` + `subscribeVisibleTimeRangeChange` + `_isSyncing` 防循环 |
| **声明式指标注册** | 参考 WebV1 架构，需支持 MA/EMA/BOLL/MACD/RSI/KDJ 等 | `IndicatorRegistry` 前端 JS 对象，预注册指标计算函数 |
| **财务数据展示** | 后端 API 已就绪，需前端表格/图表渲染 | `finance.js` 模块 + 表格渲染 + Chart.js 图表 |

#### 1.3 框架和库选型

**后端（无新增，保持现有）：**
- Python 3.11 + Flask — 已有
- SQLite — 已有，17+4=21张表
- futu-api (OpenD SDK) — 已有

**前端（无新增，保持原生 JS）：**
- TradingView Lightweight Charts 4.1.0 — 已有，使用 `setMarkers()` 叠加交易标记
- Chart.js 4.4.0 — 已有，用于财务数据图表
- 原生 JavaScript — 已有

> **本项目无需引入任何新的第三方包**

#### 1.4 架构模式

保持现有 MVC 变体架构：

```
┌──────────────────────────────────────────────────────────────┐
│  Frontend (Vanilla JS + TradingView LC + Chart.js)           │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐        │
│  │app.js    │ │kline.js  │ │finance.js│ │trades.js │        │
│  │StockMgr  │ │KLineMgr  │ │(新增)    │ │TradeRec  │        │
│  └──────────┘ │IndReg    │ └──────────┘ └──────────┘        │
│               │SyncMgr   │                                   │
│               │TradeOvl  │                                   │
│               └──────────┘                                   │
├──────────────────────────────────────────────────────────────┤
│  Flask API Layer                                             │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐        │
│  │app.py    │ │data_ops  │ │finance.py│ │trade_rec │        │
│  │/api/stocks│ │(扩展)    │ │(已有)    │ │(已有)    │        │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘        │
├──────────────────────────────────────────────────────────────┤
│  Data Layer                                                  │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐                     │
│  │data_cache│ │futu_client││config    │                     │
│  │SQLite    │ │OpenD SDK  │ │stocks.jsn│                     │
│  └──────────┘ └──────────┘ └──────────┘                     │
└──────────────────────────────────────────────────────────────┘
```

---

### 2. 文件列表

#### 2.1 需要修改的文件

| 文件路径 | 修改内容 |
|----------|----------|
| `web/api/data_ops.py` | 新增 `DELETE /api/stocks/<code>` 路由 + `GET /api/data_stats/<code>` 路由 |
| `web/static/index.html` | stock-item 增加删除按钮 DOM + 删除确认弹窗 DOM + 副图容器 DOM + 财务面板容器 DOM + 引入新 JS 文件 |
| `web/static/css/style.css` | 删除按钮样式 + 确认弹窗样式 + 副图面板样式 + 财务表格样式 |
| `web/static/js/app.js` | `StockManager.deleteStock()` 删除逻辑 + 模块切换时触发财务加载 |
| `web/static/js/kline.js` | `KLineManager` 重构：集成 TradeOverlayRenderer + IndicatorRegistry + CanvasSyncManager |
| `web/static/js/trades.js` | 补充 `loadTradeMarkers(code)` 方法给 KLineManager 调用 |

#### 2.2 需要新建的文件

| 文件路径 | 说明 |
|----------|------|
| `web/static/js/indicator_registry.js` | 声明式指标注册表 `IndicatorRegistry`（P1） |
| `web/static/js/canvas_sync.js` | 跨面板同步管理器 `CanvasSyncManager`（P1） |
| `web/static/js/finance.js` | 财务数据前端模块（数据获取 + 面板渲染 + 同步按钮） |

> **无需新建后端文件**，所有后端能力已在现有代码中实现。

---

### 3. 数据结构和接口

#### 3.1 新增 API 端点

**股票管理（新增）：**

| 方法 | 路由 | 说明 | 新增位置 |
|------|------|------|----------|
| `GET` | `/api/data_stats/<code>` | 获取股票各表数据统计 | `data_ops.py` |
| `DELETE` | `/api/stocks/<code>` | 删除股票（级联删除 + 从配置移除） | `data_ops.py` |

**已有 API（无需修改）：**

| 方法 | 路由 | 说明 | 文件 |
|------|------|------|------|
| `GET` | `/api/stocks` | 获取当前股票列表 | `app.py` |
| `GET` | `/api/trades?code=<code>` | 获取交易记录 | `trade_records.py` |
| `GET` | `/api/finance/<code>/income` | 利润表 | `finance.py` |
| `GET` | `/api/finance/<code>/balance` | 资产负债表 | `finance.py` |
| `GET` | `/api/finance/<code>/cashflow` | 现金流量表 | `finance.py` |
| `GET` | `/api/finance/<code>/profile` | 公司概况 | `finance.py` |
| `POST` | `/api/finance/<code>/sync` | 同步财务数据 | `finance.py` |
| `GET` | `/api/finance/<code>/overview` | 综合概览 | `finance.py` |

**统一响应格式：**
```json
{
    "code": 0,          // 0=成功, -1=失败
    "data": { ... },    // 业务数据
    "message": "..."    // 错误信息（仅失败时）
}
```

#### 3.2 新增 API 详细定义

**GET /api/data_stats/{code}：**
```
Response:
{
    "code": 0,
    "data": {
        "tables": {
            "kline_cache": 150,
            "capital_flow_cache": 60,
            "trade_records": 30,
            "financial_income": 5,
            "company_profile": 1,
            ...
        },
        "total": 500
    }
}
```

**DELETE /api/stocks/{code}：**
```
Response (成功):
{
    "code": 0,
    "data": {
        "deleted_tables": {"kline_cache": 150, ...},
        "total_deleted": 500
    },
    "message": "已删除 工业富联 (SH.601138) 及 500 条关联数据"
}
```

#### 3.3 交易记录 Marker 映射规则

```javascript
// trade_records.business_type 文本 → LC Marker
function formatTradeMarker(trade) {
    const isBuy = trade.business_type.includes('买');
    return {
        time: trade.settle_date,  // "YYYY-MM-DD" 格式
        position: isBuy ? 'belowBar' : 'aboveBar',
        color: isBuy ? '#3fb950' : '#f85149',
        shape: isBuy ? 'arrowUp' : 'arrowDown',
        text: isBuy 
            ? `买 ¥${trade.price} ×${trade.quantity}` 
            : `卖 ¥${trade.price} ×${trade.quantity}`
    };
}
```

#### 3.4 类图

```mermaid
classDiagram
    class DataCache {
        +db_path: str
        +delete_stock_cascade(code) dict
        +get_stock_data_stats(code) dict
        +save_financial_income(code, records) int
        +save_financial_balance(code, records) int
        +save_financial_cashflow(code, records) int
        +save_company_profile(code, profile) bool
        +get_financial_income(code, limit) list
        +get_financial_balance(code, limit) list
        +get_financial_cashflow(code, limit) list
        +get_company_profile_data(code) dict
        +get_trade_records(code) list
    }

    class FutuClient {
        +host: str
        +port: int
        +get_financials_statements(code, statement_type) Tuple
        +get_company_profile_api(code) Tuple
    }

    class FinanceAPI {
        +get_income(code) Response
        +get_balance(code) Response
        +get_cashflow(code) Response
        +get_profile(code) Response
        +sync_financials(code) Response
        +get_overview(code) Response
    }

    class DataOpsAPI {
        +get_data_stats(code) Response
        +delete_stock(code) Response
        +fetch_all_stocks() Response
        +fetch_single_stock() Response
    }

    class StockManager {
        +deleteStock(code) Promise
        +showDeleteConfirm(code, stats) void
        +removeStockFromDOM(code) void
        +refreshStockList() Promise
    }

    class KLineManager {
        +chart: Chart
        +candleSeries: Series
        +volumeSeries: Series
        +indicatorRegistry: IndicatorRegistry
        +syncManager: CanvasSyncManager
        +init() void
        +loadKlineData(code, period) Promise
        +loadTradeMarkers(code) Promise
        +addIndicator(id, params) void
        +removeIndicator(id) void
    }

    class IndicatorRegistry {
        +indicators: Map
        +register(definition) void
        +unregister(id) void
        +get(id) IndicatorDefinition
        +getAll() IndicatorDefinition[]
        +calculate(id, data, params) Array
    }

    class CanvasSyncManager {
        +charts: Chart[]
        +_isSyncing: boolean
        +addChart(chart) void
        +removeChart(chart) void
        +syncCrosshair(source, param) void
        +syncTimeRange(source, range) void
    }

    class FinanceManager {
        +loadOverview(code) Promise
        +renderIncomeTable(data) void
        +renderBalanceTable(data) void
        +renderCashflowTable(data) void
        +renderProfileCard(data) void
        +renderFinanceChart(data, type) void
        +syncFinancials(code) Promise
    }

    FutuClient --> DataCache : 存储数据
    FinanceAPI --> FutuClient : 调用API
    FinanceAPI --> DataCache : 读写数据
    DataOpsAPI --> DataCache : 读写数据
    DataOpsAPI --> FutuClient : 获取数据
    KLineManager *-- IndicatorRegistry
    KLineManager *-- CanvasSyncManager
    KLineManager --> TradeRecords : 加载markers
    StockManager --> DataOpsAPI : 调用删除
    FinanceManager --> FinanceAPI : 调用财务
```

---

### 4. 程序调用流程

#### 4.1 股票删除流程

```mermaid
sequenceDiagram
    participant U as 用户
    participant FE as app.js (StockManager)
    participant API as Flask API (data_ops.py)
    participant Cache as DataCache
    participant DB as SQLite
    participant CFG as config.py / stocks.json

    U->>FE: 点击删除按钮(×)
    FE->>API: GET /api/data_stats/{code}
    API->>Cache: get_stock_data_stats(code)
    Cache->>DB: SELECT COUNT(*) FROM 17张表 WHERE code=?
    DB-->>Cache: {kline_cache: 150, trade_records: 30, ...}
    Cache-->>API: stats dict
    API-->>FE: {code:0, data:{tables:{...}, total:500}}

    FE->>U: 显示确认弹窗（含数据统计详情）
    U->>FE: 确认删除

    FE->>API: DELETE /api/stocks/{code}
    API->>Cache: delete_stock_cascade(code)
    Cache->>DB: BEGIN TRANSACTION
    Cache->>DB: DELETE FROM kline_cache WHERE code=?
    Cache->>DB: DELETE FROM capital_flow_cache WHERE code=?
    Cache->>DB: DELETE FROM ... (17张表)
    Cache->>DB: COMMIT
    DB-->>Cache: {deleted: {kline_cache:150, ...}, total: 500}
    Cache-->>API: result

    API->>CFG: load_stocks() → 移除该 code → save_stocks()
    CFG-->>API: ok

    API-->>FE: {code:0, data:{total_deleted:500}}
    FE->>FE: 从 DOM 移除 stock-item
    FE->>FE: 如果删除的是当前选中股票，切换到列表中第一个
    FE->>U: Toast "已删除 工业富联 及 500 条关联数据"
```

#### 4.2 K线图渲染 + 交易记录叠加流程

```mermaid
sequenceDiagram
    participant U as 用户
    participant KLM as KLineManager
    participant API as Flask API
    participant LC as TradingView LC
    participant IR as IndicatorRegistry
    participant SM as CanvasSyncManager

    U->>KLM: 选择股票 + 周期
    KLM->>API: GET /api/kline/{code}?type={period}
    API-->>KLM: K线数据
    KLM->>LC: candleSeries.setData(candles)
    KLM->>LC: volumeSeries.setData(volumes)

    Note over KLM: P0: 交易记录叠加
    KLM->>API: GET /api/trades?code={code}
    API-->>KLM: 交易记录列表
    KLM->>KLM: formatMarkers(trades)
    Note over KLM: buy → {time, position:'belowBar', color:'#3fb950', shape:'arrowUp', text:'买 ¥12.50 ×1000'}
    Note over KLM: sell → {time, position:'aboveBar', color:'#f85149', shape:'arrowDown', text:'卖 ¥15.20 ×1000'}
    KLM->>LC: candleSeries.setMarkers(markers)

    Note over KLM: P1: 指标叠加
    U->>KLM: 添加 MA 指标
    KLM->>IR: get('MA')
    IR-->>KLM: IndicatorDefinition
    KLM->>KLM: calculate MA(data, params)
    KLM->>LC: chart.addLineSeries({data: maData, color: '#f59e0b'})

    Note over KLM: P1: 副图面板
    U->>KLM: 添加 MACD 副图
    KLM->>KLM: createSubChart('MACD')
    KLM->>SM: addChart(mainChart)
    KLM->>SM: addChart(subChart)
    KLM->>LC: mainChart.subscribeCrosshairMove(handler)
    Note over SM: crosshair 事件 → _isSyncing 防循环 → 同步到其他 chart
```

#### 4.3 财务数据同步 + 展示流程

```mermaid
sequenceDiagram
    participant U as 用户
    participant FE as finance.js (FinanceManager)
    participant API as Flask API (finance.py)
    participant FC as FutuClient
    participant Cache as DataCache
    participant DB as SQLite

    U->>FE: 切换到财务模块 / 点击"同步财务数据"
    FE->>API: POST /api/finance/{code}/sync
    API->>FC: get_financials_statements(code, statement_type=1)
    FC-->>API: 利润表数据
    API->>Cache: save_financial_income(code, records)
    Cache->>DB: INSERT OR REPLACE INTO financial_income

    API->>FC: get_financials_statements(code, statement_type=2)
    FC-->>API: 资产负债表数据
    API->>Cache: save_financial_balance(code, records)

    API->>FC: get_financials_statements(code, statement_type=3)
    FC-->>API: 现金流量表数据
    API->>Cache: save_financial_cashflow(code, records)

    API->>FC: get_company_profile_api(code)
    FC-->>API: 公司概况
    API->>Cache: save_company_profile(code, profile)

    API-->>FE: {code:0, data:{income:5, balance:5, cashflow:5, profile:true}}

    FE->>API: GET /api/finance/{code}/overview
    API->>Cache: get_financial_income + balance + cashflow + profile
    API-->>FE: 综合财务数据

    FE->>FE: renderIncomeTable(data.income)
    FE->>FE: renderBalanceTable(data.balance)
    FE->>FE: renderCashflowTable(data.cashflow)
    FE->>FE: renderProfileCard(data.profile)
    FE->>FE: renderFinanceChart(data, 'revenue')
    FE->>U: 展示三表 + 公司概况 + 趋势图表
```

---

### 5. 待明确事项

| # | 事项 | 假设 | 影响 |
|---|------|------|------|
| 1 | 富途 `get_financials_statements` 的 `statement_type` 枚举值 | 1=利润表, 2=资产负债表, 3=现金流量表（已验证） | 无风险 |
| 2 | `business_type` 字段是否稳定包含"买入"/"卖出"文本 | 假设稳定，通过 `includes('买')` 匹配 | 若有其他类型需扩展映射 |
| 3 | 财务数据面板位置 | 放在独立模块标签页（与 K线、回测等平级） | index.html 布局调整 |
| 4 | 删除操作是否需要并发锁 | 假设单用户场景，无需额外锁 | 多用户场景需加锁 |
| 5 | 副图面板数量上限 | 假设最多同时展示 3 个副图（MACD + RSI + KDJ） | HTML 布局需预留空间 |
| 6 | 指标计算精度 | 前端 JS 计算，与后端 pandas 计算可能有微小差异 | 可接受范围 |

---

## Part B: 任务分解

### 6. 需要的依赖包

**后端（Python）：** 无新增依赖
- `futu-api` — 已有
- `flask` — 已有
- `sqlite3` — 标准库
- `pandas` — 已有

**前端（JavaScript）：** 无新增依赖
- `lightweight-charts@4.1.0` — 已有（CDN）
- `chart.js@4.4.0` — 已有（CDN）
- 原生 JavaScript — 已有

---

### 7. 任务列表（按依赖顺序）

#### T01: 股票删除功能（后端路由 + 前端 UI）

**Task ID**: T01
**Task Name**: 股票删除 — 后端路由 + 前端删除按钮 + 确认弹窗
**Priority**: P0
**Dependencies**: 无

**Source Files（修改）：**
- `web/api/data_ops.py` — 新增 `GET /api/data_stats/<code>` 和 `DELETE /api/stocks/<code>` 两个路由
- `web/static/index.html` — stock-item 增加删除按钮 DOM + 底部删除确认弹窗 DOM
- `web/static/css/style.css` — `.stock-delete-btn` 样式 + `.modal-overlay` 弹窗样式
- `web/static/js/app.js` — 新增 `StockManager` 对象（deleteStock/showDeleteConfirm/removeStockFromDOM）

**实现要点：**
1. `data_ops.py`: `GET /api/data_stats/<code>` 调用已有的 `_cache.get_stock_data_stats(code)`
2. `data_ops.py`: `DELETE /api/stocks/<code>` 调用 `_cache.delete_stock_cascade(code)` + `config.save_stocks()`
3. `index.html`: stock-item 模板中增加 `<button class="stock-delete-btn" data-code="..." title="删除股票">×</button>`
4. `index.html`: 底部新增 `<div id="deleteConfirmModal">` 弹窗结构
5. `app.js`: `StockManager.deleteStock(code)` 流程：获取统计 → 弹窗确认 → 调用 DELETE API → 更新 DOM

**验收标准：**
- 点击×弹出确认弹窗，显示各表数据量统计
- 确认后调用 DELETE API，成功后从 DOM 移除该股票条目
- 删除的若是当前选中股票，自动切换到列表第一项
- stocks.json 同步更新

---

#### T02: K线图交易记录叠加（P0 核心）

**Task ID**: T02
**Task Name**: K线 — 交易记录 markers 叠加渲染
**Priority**: P0
**Dependencies**: T01（需删除功能不影响 K 线切换）

**Source Files（修改）：**
- `web/static/js/kline.js` — 新增 `loadTradeMarkers(code)` 方法 + `formatMarkers(trades)` 格式化 + 在 `loadKlineData` 完成后自动调用
- `web/static/js/trades.js` — 补充 `getTradesByCode(code)` 查询方法（供 KLineManager 调用）

**实现要点：**
1. `kline.js`: `loadTradeMarkers(code)` 方法：
   - 调用 `GET /api/trades?code={code}` 获取交易记录
   - 过滤当前 code 的记录
   - 调用 `formatMarkers(trades)` 转换格式
   - `candleSeries.setMarkers(markers)` 设置标记
2. `formatMarkers(trades)`:
   - `business_type` 含"买"→ `{position:'belowBar', color:'#3fb950', shape:'arrowUp'}`
   - `business_type` 含"卖"→ `{position:'aboveBar', color:'#f85149', shape:'arrowDown'}`
   - text 显示：`买 ¥{price} ×{quantity}` 或 `卖 ¥{price} ×{quantity}`
3. 在 `loadKlineData()` 成功后自动调用 `loadTradeMarkers(code)`
4. 切换股票/周期时清除旧 markers 再重新加载

**验收标准：**
- K 线图上显示绿色向上箭头（买入）和红色向下箭头（卖出）
- 鼠标悬停 markers 显示交易价格和数量
- 切换股票和周期时 markers 自动刷新

---

#### T03: 前端指标注册表 + 副图面板联动（P1）

**Task ID**: T03
**Task Name**: K线 — IndicatorRegistry + CanvasSyncManager + 副图面板
**Priority**: P1
**Dependencies**: T02

**Source Files（新建）：**
- `web/static/js/indicator_registry.js` — `IndicatorRegistry` 声明式指标注册表
- `web/static/js/canvas_sync.js` — `CanvasSyncManager` 跨面板同步

**Source Files（修改）：**
- `web/static/js/kline.js` — 集成 IndicatorRegistry + CanvasSyncManager；新增 `createSubChart(type)` 方法
- `web/static/index.html` — 副图容器 `<div id="subChartContainer">` + 引入新 JS 文件
- `web/static/css/style.css` — 副图面板样式

**实现要点：**
1. **IndicatorRegistry**:
   - 预注册指标：MA(period)、EMA(period)、BOLL(period, stddev)、MACD(fast, slow, signal)、RSI(period)、KDJ(period, k, d)
   - 每个指标定义：`{id, name, type:'overlay'|'independent', params:[], calculate(data, params)}`
   - `calculate()` 返回 `[{time, value}]` 数组（overlay）或 MACD 等结构
2. **CanvasSyncManager**:
   - `charts[]` 管理多个 Chart 实例
   - `syncCrosshair(source, param)`: 将 source chart 的 crosshair 位置同步到其他 chart
   - `syncTimeRange(source, range)`: 将 visible time range 同步
   - `_isSyncing` 标志位防止循环触发
3. **副图面板**:
   - `KLineManager.createSubChart(type)` 创建独立 LC Chart 实例
   - 注册到 CanvasSyncManager
   - MACD: HistogramSeries (DIF-DEA) + LineSeries (MACD Signal)
   - RSI/KDJ: LineSeries

**验收标准：**
- 指标注册表可注册/查询/计算指标
- 副图面板与主图 crosshair 同步联动
- MACD/RSI/KDJ 副图正确显示

---

#### T04: 财务数据前端面板

**Task ID**: T04
**Task Name**: 财务数据 — finance.js 模块 + 面板渲染 + 集成
**Priority**: P0
**Dependencies**: T01

**Source Files（新建）：**
- `web/static/js/finance.js` — `FinanceManager` 对象（API 调用 + 面板渲染 + 同步按钮）

**Source Files（修改）：**
- `web/static/index.html` — 财务模块标签页 + 面板容器 DOM + 引入 `finance.js`
- `web/static/css/style.css` — 财务表格样式 + 指标卡片样式
- `web/static/js/app.js` — 模块切换逻辑中，切换到 finance 模块时调用 `FinanceManager.loadOverview()`

**实现要点：**
1. **finance.js** `FinanceManager`:
   - `loadOverview(code)`: 调用 `GET /api/finance/{code}/overview`
   - `renderIncomeTable(data)`: 渲染利润表（报告期 | 营业收入 | 营业成本 | 毛利 | 净利润 | EPS）
   - `renderBalanceTable(data)`: 渲染资产负债表
   - `renderCashflowTable(data)`: 渲染现金流量表
   - `renderProfileCard(data)`: 渲染公司概况卡片
   - `renderFinanceChart(data, type)`: 使用 Chart.js 绘制收入/利润趋势图
   - `syncFinancials(code)`: 调用 `POST /api/finance/{code}/sync`，显示 loading，完成后自动加载
2. **index.html**: 新增 finance 模块标签，包含同步按钮、表格容器、图表容器
3. **app.js**: 在模块切换 switch case 中增加 'finance' 分支

**验收标准：**
- 点击同步按钮调用富途 API 获取财务数据并存入 SQLite
- 三张报表以表格形式展示，支持时间范围筛选
- 公司概况以卡片形式展示
- 收入/利润趋势图使用 Chart.js 渲染

---

#### T05: 集成测试 + 全流程联调

**Task ID**: T05
**Task Name**: 全模块集成联调 + Bug 修复
**Priority**: P0
**Dependencies**: T01, T02, T04（T03 为 P1 可并行）

**Source Files（修改 — 视 bug 而定）：**
- `web/static/js/app.js` — 全局状态管理完善
- `web/static/index.html` — 布局微调
- `web/static/css/style.css` — 样式微调
- 各模块 JS 文件 — Bug 修复

**实现要点：**
1. **端到端流程测试**：
   - 股票删除 → 列表更新 → 切换其他股票 → K线正常加载
   - K线加载 → 交易记录 markers 显示 → 切换周期 markers 刷新
   - 财务同步 → 数据展示 → 切换股票重新加载
2. **边界情况**：
   - 删除最后一支股票的处理
   - 无交易记录时 markers 为空
   - 财务数据为空时的友好提示
   - 网络错误的 toast 提示
3. **样式优化**：
   - 确认弹窗居中、遮罩层
   - 响应式布局适配

**验收标准：**
- 三个 P0 功能全流程无报错
- 边界情况有友好提示
- UI 样式统一、交互流畅

---

### 8. 共享知识

```
## API 响应格式
所有 API 统一使用：
{
    "code": 0,          // 0=成功, -1=失败
    "data": { ... },    // 业务数据
    "message": "..."    // 错误信息（仅失败时）
}

## 数据库
- 所有表通过 `code` 字段关联股票（格式: "SH.601138", "SZ.002594", "HK.01211"）
- 时间字段使用 ISO 8601 格式 "YYYY-MM-DD HH:MM:SS" 或 "YYYY-MM-DD"
- SQLite 事务保证级联删除原子性
- 17 张业务表 + 4 张财务表 = 21 张表

## config.py
- `DEFAULT_STOCKS` 作为初始默认值
- 运行时通过 `load_stocks()` 读取 `data/stocks.json`
- 删除股票时：`stocks = load_stocks() → del stocks[name] → save_stocks(stocks)`
- `STOCKS` 全局变量在模块加载时初始化

## 前端 JS 模块规范
- 全局对象模式：`KLineManager`, `StockManager`, `FinanceManager`, `IndicatorRegistry`, `CanvasSyncManager`
- 工具函数在 `Utils` 对象中（apiRequest, showToast, showLoading, formatDate, formatNumber 等）
- `AppState` 全局状态管理（currentPage, currentStock, currentPeriod 等）
- API 调用使用 `Utils.apiRequest(url, options)` 封装 fetch

## TradingView Lightweight Charts 注意事项
- 一个 Chart 可有多个 Series，每个 Series 指定 `priceScaleId`
- `setMarkers()` 只能绑定到 CandlestickSeries，markers 必须按 time 升序
- crosshair: `chart.subscribeCrosshairMove(handler)`
- timeScale: `chart.timeScale().subscribeVisibleTimeRangeChange(handler)`
- 防循环同步：`_isSyncing` 标志位

## 富途 API 约定
- 所有调用前 `_rate_limit()` 限流
- 返回值: `Tuple[bool, pd.DataFrame]` 或 `Tuple[bool, dict]`
- 连接 OpenD: host=127.0.0.1, port=11111
- statement_type: 1=利润表, 2=资产负债表, 3=现金流量表

## 交易记录 business_type 映射
- 含"买"→ 买入（绿色向上箭头，K线下方）
- 含"卖"→ 卖出（红色向下箭头，K线上方）
- settle_date 格式: "YYYY-MM-DD"（与 K 线 time_key 格式一致）
```

---

### 9. 任务依赖图

```mermaid
graph TD
    T01["T01: 股票删除功能<br/>后端路由 + 前端 UI"] --> T02["T02: K线交易记录叠加<br/>markers 渲染"]
    T01 --> T04["T04: 财务数据面板<br/>finance.js 模块"]
    T02 --> T03["T03: 指标注册表 + 副图<br/>IndicatorRegistry<br/>+ CanvasSyncManager"]
    T02 --> T05["T05: 集成测试<br/>全流程联调"]
    T04 --> T05
    T03 -.-> T05

    style T01 fill:#1e3a5f,stroke:#3b82f6,color:#fff
    style T02 fill:#1e3a5f,stroke:#3b82f6,color:#fff
    style T03 fill:#2d1b4e,stroke:#a78bfa,color:#fff
    style T04 fill:#1e3a5f,stroke:#3b82f6,color:#fff
    style T05 fill:#3d1b1b,stroke:#f85149,color:#fff
```

**说明：**
- **T01 是基础**：不阻塞其他任务但提供删除能力
- **T02 + T04 可并行**：K线 markers 和财务面板互相独立
- **T03 为 P1**：虚线表示可选，可在 T02 之后或与 T04 并行
- **T05 是收尾**：等待 T01/T02/T04 完成后联调
- **关键路径**: T01 → T02 → T05 或 T01 → T04 → T05
