# Lianghua 前端迁移架构文档

## 文档信息

| 项目 | 内容 |
|------|------|
| 文档名称 | Lianghua 量化回测分析平台 - React 迁移架构设计 |
| 版本 | 1.2 |
| 日期 | 2026-06-11 |
| 状态 | UI 布局独立文档化 - 引用 UI布局.md |

---

## 第一部分：现状分析

### 1.1 项目概述

Lianghua 是一个股票量化分析平台，提供 K 线图表展示、技术指标分析、回测策略执行、风险管理、因子分析、交易记录管理等功能。数据源主要通过 Futu OpenAPI 获取，后端使用 Flask 框架，前端采用原生 JavaScript 实现。

**核心功能模块：**

| 模块 | 功能描述 |
|------|----------|
| K 线图表 | TradingView Lightweight Charts 实现的主图表，支持多周期切换 |
| 技术指标 | 19 种技术指标（MA/EMA/BOLL/MACD/RSI/KDJ 等），支持叠加和独立子图 |
| 回测系统 | 策略回测执行、收益曲线、交易历史 |
| 预警系统 | 预警规则管理、历史记录、实时推送 |
| 统计分析 | 量价统计、时序分析、注释管理 |
| 风险管理 | 止损止盈配置、仓位控制、回撤限制 |
| 因子分析 | 因子列表、IC 分析、分层回测、因子衰减、多因子选股 |
| 交易记录 | 真实交易记录查询、统计、K 线标记 |
| 财务数据 | 利润表、资产负债表、现金流量表、公司概况 |
| 仪表盘 | 市场概览、自选股监控、回测摘要 |
| 指标注册表 | 声明式指标注册，支持客户端计算 |
| 图表同步 | 跨面板十字线/时间轴同步 |

---

### 1.2 现有前端架构

#### 1.2.1 技术栈

| 层次 | 技术选型 |
|------|----------|
| 核心语言 | 原生 JavaScript (ES6+) |
| 模块系统 | 全局单例模式（无模块化） |
| 图表库 | TradingView Lightweight Charts + Chart.js |
| HTTP 通信 | 原生 fetch API |
| 实时通信 | 原生 WebSocket |
| 样式方案 | 单一 CSS 文件（2000+ 行） |
| 构建工具 | 无（直接加载静态文件） |

#### 1.2.2 目录结构

```
lianghua/
├── web/
│   ├── app.py                    # Flask 入口，路由注册
│   ├── ws.py                     # WebSocket 模块
│   ├── static/
│   │   ├── index.html            # 单页 HTML (79.8KB)
│   │   ├── css/
│   │   │   └── style.css         # 全局样式 (2000+ 行)
│   │   └── js/
│   │       ├── app.js            # 全局状态 + 工具函数
│   │       ├── kline.js          # K 线图表管理
│   │       ├── indicator.js      # 技术指标管理
│   │       ├── indicator_registry.js  # 指标注册表
│   │       ├── canvas_sync.js    # 图表同步管理
│   │       ├── backtest.js       # 回测模块
│   │       ├── alert.js          # 预警模块
│   │       ├── stats.js          # 统计模块
│   │       ├── risk.js           # 风险管理
│   │       ├── factor.js         # 因子分析
│   │       ├── trades.js         # 交易记录
│   │       ├── finance.js        # 财务数据
│   │       └── dashboard.js      # 仪表盘
│   └── api/
│       ├── indicators.py         # 指标 API 蓝图
│       ├── alerts.py             # 预警 API 蓝图
│       ├── stats.py              # 统计 API 蓝图
│       ├── data_ops.py           # 数据操作 API 蓝图
│       ├── risk.py               # 风险 API 蓝图
│       ├── factors.py            # 因子 API 蓝图
│       ├── trade_records.py      # 交易记录 API 蓝图
│       └── finance.py            # 财务数据 API 蓝图
├── config.py                     # 配置文件
└── data/
    ├── quant_cache.db            # SQLite 缓存
    └── stocks.json               # 股票列表
```

#### 1.2.3 前端架构模式

```
┌─────────────────────────────────────────────────────┐
│                    index.html                        │
│  ┌─────────┐  ┌──────────────────┐  ┌────────────┐  │
│  │ 左侧面板 │  │    中心面板       │  │  右侧面板   │  │
│  │ (240px)  │  │    (flex:1)      │  │  (320px)    │  │
│  │          │  │                  │  │             │  │
│  │ ·股票列表 │  │ ·K线图表         │  │ ·财务数据    │  │
│  │ ·模块选择 │  │ ·子图表区域       │  │ ·交易记录    │  │
│  │          │  │ ·Tab 切换        │  │ ·指标配置    │  │
│  └─────────┘  └──────────────────┘  └────────────┘  │
│                    ┌──────────┐                      │
│                    │ 状态栏    │                      │
│                    └──────────┘                      │
└─────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────┐
│                    app.js (全局状态)                  │
│  ┌──────────────────────────────────────────────┐   │
│  │ AppState: { currentStock, currentPeriod, ... }│   │
│  │ Utils: { apiRequest, showToast, ... }         │   │
│  └──────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────┘
                          │
          ┌───────────────┼───────────────┐
          ▼               ▼               ▼
    ┌──────────┐   ┌──────────┐   ┌──────────┐
    │ kline.js │   │indicator │   │backtest  │
    │ (单例)   │   │.js (单例)│   │.js (单例)│
    └──────────┘   └──────────┘   └──────────┘
          │               │               │
          ▼               ▼               ▼
    ┌──────────┐   ┌──────────┐   ┌──────────┐
    │ Trading  │   │ indicator│   │ Chart.js │
    │ View     │   │_registry │   │          │
    └──────────┘   └──────────┘   └──────────┘
```

**关键特征：**
- **全局单例模式**：每个模块导出一个全局对象（如 `KLineManager`, `TradeRecords`）
- **直接 DOM 操作**：通过 `document.getElementById` / `querySelector` 操作 DOM
- **全局状态**：`AppState` 对象存储当前股票、周期、WebSocket 状态等
- **事件驱动**：模块间通过函数调用通信，无事件总线

---

### 1.3 UI 布局结构

> **完整的 UI 布局设计（三栏总览、左侧栏、K 线图表详细 UI、各功能模块、右侧栏、颜色系统）详见 [`docs/UI布局.md`](UI布局.md)。**

以下为关键布局参数摘要：

| 区域 | 宽度 | 核心内容 |
|------|------|----------|
| Header | 56px | 品牌 + 时间 + WebSocket 状态 |
| LeftPanel | 240px | 搜索框 + 股票列表 + **9 个功能模块导航** |
| CenterPanel | flex:1 | K 线工具栏 + OHLCV 栏 + K 线主图 + 子图 + 功能内容区 |
| RightPanel | 320px | **快捷操作 + 用户笔记**（横向并排按钮） |
| StatusBar | 28px | 数据状态 |

**关键交互：**
- K 线图永远显示，支持折叠/展开
- 功能内容区：点击左侧 9 个模块导航动态切换
- 右侧栏：固定两个横向按钮（详见 [UI布局.md §6](UI布局.md)）

> 各模块 UI 布局详述（K线分析、策略回测、预警系统、统计分析、因子分析、交易记录、仪表盘、财务数据、风险管理）、左侧栏、右侧栏、颜色系统 → 详见 [`docs/UI布局.md`](UI布局.md) §3-§7。

### 1.4 功能模块架构概要

> 各模块的 UI 布局详见 [`UI布局.md`](UI布局.md) §5，后端 API 详见下文 §1.5。本节仅记录前端架构关键设计。

**全局状态（Vanilla JS AppState → React Zustand 迁移）：**

| 状态字段 | Vanilla JS | React 迁移目标 |
|----------|-----------|---------------|
| `currentStock` | `AppState.currentStock` | `useStockStore` (Zustand) |
| `currentPeriod` | `AppState.currentPeriod` | `useChartStore` (Zustand) |
| `ws` | `AppState.ws` | `useWebSocket` Hook |
| `indicatorParams` | `AppState.indicatorParams` | `useIndicatorStore` (Zustand) |
| 服务端数据缓存 | `fetch` 手动管理 | TanStack Query 自动缓存 |

**指标系统架构（IndicatorRegistry）：**

| 类型 | 指标 | 渲染位置 |
|------|------|----------|
| 叠加型 Overlay | MA, EMA, BOLL, SAR, VWAP, ENE, EXPMA | K 线主图（MainPanel） |
| 独立型 Independent | MACD, RSI, KDJ, ATR, OBV, WR, CCI, DMI, BIAS, TRIX, DMA, ROC | 子图表区域（SubPanel） |

设计原则：声明式注册 `register({ id, name, type, params[], calculate() })`，客户端计算 <10ms，Map 存储 O(1) 查找。

**图表同步（CanvasSyncManager）：**

管理多面板图表数组，通过 `_isSyncing` 标志防止循环触发。同步内容：十字线位置 + 可见时间范围。核心方法：`addChart()`, `removeChart()`, `syncCrosshair()`, `syncTimeRange()`, `fitAllContent()`。

> 完整的 K 线图表架构（4 层设计、面板系统、指标注册表）详见 [`kline-upgrade-system-design.md`](kline-upgrade-system-design.md)。

---

### 1.5 后端 API 概览

#### 1.5.1 API 蓝图架构

```
┌─────────────────────────────────────────────────────────────┐
│                      Flask App (app.py)                      │
│                                                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │ 内联路由      │  │ WebSocket   │  │ Scheduler   │         │
│  │ /api/stocks  │  │ /api/ws     │  │ 定时任务     │         │
│  │ /api/kline   │  │             │  │             │         │
│  │ /api/backtest│  └─────────────┘  └─────────────┘         │
│  └─────────────┘                                            │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐   │
│  │                 8 个 API 蓝图                          │   │
│  ├──────────────┬──────────────┬──────────────┬─────────┤   │
│  │ indicators   │ alerts       │ stats        │data_ops │   │
│  │ /api/indicat │ /api/alert/* │ /api/stats/* │/api/fetc│   │
│  │ or/<code>    │              │              │h_*      │   │
│  ├──────────────┼──────────────┼──────────────┼─────────┤   │
│  │ risk         │ factors      │trade_records │finance  │   │
│  │ /api/risk/*  │ /api/factors │ /api/trades/*│/api/fin │   │
│  │              │ /*           │              │ance/*   │   │
│  └──────────────┴──────────────┴──────────────┴─────────┘   │
└─────────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                    数据层                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │ DataCache    │  │ FutuClient   │  │ AlertEngine  │       │
│  │ (SQLite)     │  │ (OpenD)      │  │ (预警引擎)    │       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
└─────────────────────────────────────────────────────────────┘
```

#### 1.5.2 API 端点完整列表

**内联路由 (app.py)：**
| 方法 | 路径 | 功能 |
|------|------|------|
| GET | `/api/stocks` | 获取股票列表 |
| GET | `/api/kline/<code>` | K 线数据 |
| GET | `/api/kline/<code>/with_ma` | K 线 + 均线数据 |
| POST | `/api/backtest/<code>` | 执行回测 |
| POST | `/api/backtest_all` | 全量回测 |
| GET | `/api/anomaly/<code>` | 异常检测 |
| GET | `/api/capital_flow/<code>` | 资金流向 |
| GET | `/api/backtest_results` | 回测结果列表 |
| GET | `/api/industry/<code>` | 行业数据 |
| GET | `/api/industry/<code>/analysis` | 行业分析 |
| GET | `/api/multi_period/<code>` | 多周期分析 |
| GET | `/api/optimize/<code>` | 参数优化 |
| POST | `/api/fetch_all` | 全量数据拉取 |
| GET | `/api/ws/status` | WebSocket 状态 |
| * | `/api/scheduler/*` | 调度器管理 |

**指标蓝图 (indicators.py)：**
| 方法 | 路径 | 功能 |
|------|------|------|
| GET | `/api/indicator/<code>` | 获取指标数据 |

**预警蓝图 (alerts.py)：**
| 方法 | 路径 | 功能 |
|------|------|------|
| GET | `/api/alert/rules` | 获取规则列表 |
| POST | `/api/alert/rule` | 创建规则 |
| DELETE | `/api/alert/rule/<id>` | 删除规则 |
| PUT | `/api/alert/rule/<id>/toggle` | 切换启用状态 |
| GET | `/api/alert/history` | 预警历史 |

**统计蓝图 (stats.py)：**
| 方法 | 路径 | 功能 |
|------|------|------|
| GET | `/api/stats/<code>` | 统计数据 |
| GET | `/api/stats/<code>/intraday` | 日内统计 |
| POST | `/api/stats/<code>/custom` | 自定义统计 |
| GET | `/api/stats/<code>/granularity` | 粒度统计 |
| GET/POST | `/api/annotations/<code>` | 注释 CRUD |
| DELETE | `/api/annotations/<code>/<id>` | 删除注释 |
| GET | `/api/data_summary` | 数据概要 |
| GET | `/api/fetch_log` | 拉取日志 |

**数据操作蓝图 (data_ops.py)：**
| 方法 | 路径 | 功能 |
|------|------|------|
| POST | `/api/fetch_stock` | 拉取单只股票数据 |
| POST | `/api/fetch_all` | 全量数据拉取 |
| GET | `/api/fetch_status` | 拉取状态 |
| POST | `/api/backtest_all` | 全量回测 |
| GET | `/api/backtest_status` | 回测状态 |
| GET | `/api/backtest_results` | 回测结果 |
| GET | `/api/kline_types` | K 线类型列表 |
| GET | `/api/search_stocks` | 搜索股票 |
| GET | `/api/data_stats/<code>` | 数据统计 |
| DELETE | `/api/stocks/<code>` | 删除股票 |

**风险蓝图 (risk.py)：**
| 方法 | 路径 | 功能 |
|------|------|------|
| GET | `/api/risk/config` | 获取配置 |
| POST | `/api/risk/config` | 更新配置 |
| POST | `/api/risk/reset` | 重置配置 |
| GET | `/api/risk/presets` | 预设方案列表 |
| POST | `/api/risk/apply_preset` | 应用预设 |

**因子蓝图 (factors.py)：**
| 方法 | 路径 | 功能 |
|------|------|------|
| GET | `/api/factors/list` | 因子列表 |
| POST | `/api/factors/calculate` | 计算因子值 |
| POST | `/api/factors/ic_analysis` | IC 分析 |
| POST | `/api/factors/layer_backtest` | 分层回测 |
| POST | `/api/factors/factor_decay` | 因子衰减 |
| POST | `/api/factors/pick_stocks` | 多因子选股 |
| POST | `/api/factors/clear_cache` | 清除缓存 |

**交易记录蓝图 (trade_records.py)：**
| 方法 | 路径 | 功能 |
|------|------|------|
| GET | `/api/trades` | 交易记录列表 |
| GET | `/api/trades/summary` | 交易摘要 |
| GET | `/api/trades/stock/<code>` | 股票交易记录 |
| GET | `/api/trades/holdings` | 持仓记录 |
| GET | `/api/trades/kline_markers/<code>` | K 线标记 |
| POST | `/api/trades/sync` | 同步交易数据 |

**财务蓝图 (finance.py)：**
| 方法 | 路径 | 功能 |
|------|------|------|
| GET | `/api/finance/<code>/income` | 利润表 |
| GET | `/api/finance/<code>/balance` | 资产负债表 |
| GET | `/api/finance/<code>/cashflow` | 现金流量表 |
| GET | `/api/finance/<code>/profile` | 公司概况 |
| GET | `/api/finance/<code>/overview` | 综合概览 |
| POST | `/api/finance/<code>/sync` | 同步财务数据 |

---

## 第二部分：目标架构设计

### 2.1 技术栈选型

| 类别 | 选型 | 版本 | 选型理由 |
|------|------|------|----------|
| UI 框架 | React | 18.x | 组件化、生态成熟、TypeScript 支持 |
| 类型系统 | TypeScript | 5.x | 类型安全、IDE 支持、重构友好 |
| 构建工具 | Vite | 5.x | 快速热更新、ESM 原生支持 |
| UI 组件库 + CSS | MUI (Material UI) | 5.x | 丰富的组件集、主题系统完善、sx 样式系统 |
| 图表库 | TradingView Lightweight Charts | 5.x | 保持现有 K 线能力 |
| 辅助图表 | Chart.js + react-chartjs-2 | 4.x | 保持现有图表能力 |
| 状态管理 | TanStack Query (React Query) | 5.x | 服务端状态管理、缓存、自动重试 |
| 路由 | React Router | 6.x | 官方推荐、嵌套路由支持 |
| HTTP 客户端 | Axios | 1.x | 拦截器、请求取消、类型支持 |
| WebSocket | 自定义 Hook 封装 | - | 保持现有实时通信能力 |

---

### 2.2 目录结构设计

采用**同目录结构**，React 前端与 Flask 后端共存于同一项目根目录：

```
lianghua/
├── web/
│   ├── app.py                    # Flask 入口（保持不变）
│   ├── ws.py                     # WebSocket 模块（保持不变）
│   ├── api/                      # Flask API 蓝图（保持不变）
│   │   ├── indicators.py
│   │   ├── alerts.py
│   │   ├── stats.py
│   │   ├── data_ops.py
│   │   ├── risk.py
│   │   ├── factors.py
│   │   ├── trade_records.py
│   │   └── finance.py
│   ├── static/                   # 旧静态文件（迁移完成后归档）
│   │   ├── index.html
│   │   ├── css/
│   │   └── js/
│   └── frontend/                 # ⭐ 新增 React 前端
│       ├── package.json
│       ├── tsconfig.json
│       ├── vite.config.ts
│       ├── index.html            # Vite 入口 HTML
│       ├── public/
│       │   └── favicon.ico
│       └── src/
│           ├── main.tsx          # React 入口
│           ├── App.tsx           # 根组件
│           ├── vite-env.d.ts
│           ├── assets/           # 静态资源
│           ├── components/       # 通用组件
│           │   ├── layout/
│           │   │   ├── AppLayout.tsx        # 三栏布局容器
│           │   │   ├── Header.tsx           # 顶部导航栏
│           │   │   ├── LeftPanel.tsx        # 左侧面板（搜索+股票列表+模块导航）
│           │   │   ├── CenterPanel.tsx      # 中心面板（工具栏+K线图+子图+功能内容区）
│           │   │   ├── RightPanel.tsx       # 右侧面板（快捷操作+用户笔记，横向并排）
│           │   │   └── StatusBar.tsx        # 底部状态栏
│           │   ├── centerPanel/     # CenterPanel 子组件
│           │   │   ├── Toolbar.tsx          # K 线工具栏（周期/指标/折叠）
│           │   │   ├── KLineArea.tsx        # K 线图表区域（可折叠）
│           │   │   ├── SubChartArea.tsx     # 子图表区域
│           │   │   ├── FeatureContent.tsx   # 功能内容区（动态切换）
│           │   │   └── features/           # 功能内容区子组件
│           │   │       ├── BacktestFeature.tsx   # 回测功能
│           │   │       ├── AlertFeature.tsx      # 预警功能
│           │   │       ├── StatsFeature.tsx      # 统计功能
│           │   │       ├── RiskFeature.tsx       # 风险功能
│           │   │       ├── FactorFeature.tsx     # 因子功能
│           │   │       ├── TradeFeature.tsx      # 交易功能
│           │   │       ├── FinanceFeature.tsx    # 财务功能
│           │   │       └── DashboardFeature.tsx  # 仪表盘功能
│           │   ├── rightPanel/      # RightPanel 子组件
│           │   │   ├── DataFetchPanel.tsx  # 一键拉取数据面板
│           │   │   └── NotesPanel.tsx     # 笔记面板（CRUD+K线叠加）
│           │   ├── charts/
│           │   │   ├── KLineChart.tsx       # K 线图表组件
│           │   │   ├── SubChart.tsx         # 子图表容器
│           │   │   ├── ChartSync.tsx        # 图表同步管理
│           │   │   └── TradeMarkers.tsx     # 交易标记叠加
│           │   ├── common/
│           │   │   ├── DataTable.tsx        # 通用数据表格
│           │   │   ├── ChartCard.tsx        # 图表卡片容器
│           │   │   ├── TabPanel.tsx         # Tab 切换面板
│           │   │   ├── FilterBar.tsx        # 筛选工具栏
│           │   │   ├── LoadingSpinner.tsx   # 加载状态
│           │   │   └── ErrorBoundary.tsx    # 错误边界
│           │   └── feedback/
│           │       ├── Toast.tsx            # 提示消息
│           │       └── ConfirmDialog.tsx    # 确认对话框
│           ├── features/         # 功能模块（按领域划分）
│           │   ├── kline/
│           │   │   ├── KLineView.tsx        # K 线主视图
│           │   │   ├── KLineToolbar.tsx     # K 线工具栏
│           │   │   ├── PeriodSelector.tsx   # 周期选择器
│           │   │   ├── StockCompare.tsx     # 股票对比
│           │   │   └── useKLine.ts          # K 线 Hook
│           │   ├── indicators/
│           │   │   ├── IndicatorList.tsx    # 指标列表
│           │   │   ├── IndicatorConfig.tsx  # 指标配置面板
│           │   │   ├── OverlayIndicator.tsx # 叠加指标渲染
│           │   │   ├── SubIndicator.tsx     # 子图指标渲染
│           │   │   ├── useIndicators.ts     # 指标 Hook
│           │   │   └── indicatorRegistry.ts # 指标注册表
│           │   ├── backtest/
│           │   │   ├── BacktestPanel.tsx    # 回测面板
│           │   │   ├── BacktestConfig.tsx   # 回测配置
│           │   │   ├── BacktestResults.tsx  # 回测结果
│           │   │   ├── EquityCurve.tsx      # 收益曲线
│           │   │   └── useBacktest.ts       # 回测 Hook
│           │   ├── alerts/
│           │   │   ├── AlertRuleList.tsx    # 规则列表
│           │   │   ├── AlertRuleForm.tsx    # 规则表单
│           │   │   ├── AlertHistory.tsx     # 预警历史
│           │   │   └── useAlerts.ts         # 预警 Hook
│           │   ├── stats/
│           │   │   ├── StatsPanel.tsx       # 统计面板
│           │   │   ├── GranularityTabs.tsx  # 粒度选择
│           │   │   ├── DistributionChart.tsx# 分布图表
│           │   │   ├── AnnotationList.tsx   # 注释列表
│           │   │   └── useStats.ts          # 统计 Hook
│           │   ├── risk/
│           │   │   ├── RiskConfigForm.tsx   # 风险配置表单
│           │   │   ├── PresetSelector.tsx   # 预设选择器
│           │   │   ├── StopLossConfig.tsx   # 止损配置
│           │   │   ├── TakeProfitConfig.tsx # 止盈配置
│           │   │   └── useRisk.ts           # 风险 Hook
│           │   ├── factors/
│           │   │   ├── FactorList.tsx       # 因子列表
│           │   │   ├── FactorChart.tsx      # 因子图表
│           │   │   ├── ICAnalysis.tsx       # IC 分析
│           │   │   ├── LayerBacktest.tsx    # 分层回测
│           │   │   ├── FactorDecay.tsx      # 因子衰减
│           │   │   ├── StockPicker.tsx      # 多因子选股
│           │   │   └── useFactors.ts        # 因子 Hook
│           │   ├── trades/
│           │   │   ├── TradeList.tsx        # 交易记录列表
│           │   │   ├── TradeSummary.tsx     # 交易摘要
│           │   │   ├── HoldingsList.tsx     # 持仓列表
│           │   │   ├── TradeFilters.tsx     # 交易筛选
│           │   │   └── useTrades.ts         # 交易 Hook
│           │   ├── finance/
│           │   │   ├── FinancePanel.tsx     # 财务面板
│           │   │   ├── IncomeStatement.tsx  # 利润表
│           │   │   ├── BalanceSheet.tsx     # 资产负债表
│           │   │   ├── CashFlow.tsx         # 现金流量表
│           │   │   ├── CompanyProfile.tsx   # 公司概况
│           │   │   ├── FinanceChart.tsx     # 财务趋势图
│           │   │   └── useFinance.ts        # 财务 Hook
│           │   ├── dashboard/
│           │   │   ├── DashboardView.tsx    # 仪表盘视图
│           │   │   ├── MarketOverview.tsx   # 市场概览
│           │   │   ├── Watchlist.tsx        # 自选股监控
│           │   │   ├── RecentAlerts.tsx     # 最近预警
│           │   │   └── useDashboard.ts      # 仪表盘 Hook
│           │   └── stockList/
│           │       ├── StockList.tsx        # 股票列表
│           │       ├── StockSearch.tsx      # 股票搜索
│           │       ├── StockCard.tsx        # 股票卡片
│           │       └── useStocks.ts         # 股票 Hook
│           ├── hooks/            # 全局自定义 Hooks
│           │   ├── useWebSocket.ts          # WebSocket 管理
│           │   ├── useApi.ts                # API 请求封装
│           │   ├── useDebounce.ts           # 防抖 Hook
│           │   ├── useLocalStorage.ts       # 本地存储
│           │   └── useMediaQuery.ts         # 响应式断点
│           ├── services/         # API 服务层
│           │   ├── apiClient.ts             # Axios 实例配置
│           │   ├── klineService.ts          # K 线 API
│           │   ├── indicatorService.ts      # 指标 API
│           │   ├── backtestService.ts       # 回测 API
│           │   ├── alertService.ts          # 预警 API
│           │   ├── statsService.ts          # 统计 API
│           │   ├── riskService.ts           # 风险 API
│           │   ├── factorService.ts         # 因子 API
│           │   ├── tradeService.ts          # 交易 API
│           │   ├── financeService.ts        # 财务 API
│           │   └── wsService.ts             # WebSocket 服务
│           ├── store/            # 全局状态（轻量）
│           │   ├── appStore.ts              # 应用全局状态
│           │   └── themeStore.ts            # 主题状态
│           ├── theme/            # MUI 主题配置
│           │   ├── theme.ts                # 主题定义
│           │   ├── palette.ts              # 调色板
│           │   └── typography.ts           # 排版
│           ├── types/            # TypeScript 类型
│           │   ├── kline.ts
│           │   ├── indicator.ts
│           │   ├── backtest.ts
│           │   ├── alert.ts
│           │   ├── stats.ts
│           │   ├── risk.ts
│           │   ├── factor.ts
│           │   ├── trade.ts
│           │   ├── finance.ts
│           │   └── common.ts
│           └── utils/            # 工具函数
│               ├── format.ts              # 格式化工具
│               ├── chartHelpers.ts        # 图表辅助
│               └── constants.ts           # 常量定义
├── config.py
├── data/
│   ├── quant_cache.db
│   └── stocks.json
└── docs/
    ├── UI布局.md                         # UI 布局设计文档（权威来源）
    └── REACT_MIGRATION_ARCHITECTURE.md   # 本文档
```

---

### 2.3 统一主题设计

#### 2.3.1 MUI 主题配置

```typescript
// theme.ts 核心配置
{
  palette: {
    mode: 'dark',
    primary: { main: '#3b82f6' },      // accent-primary
    secondary: { main: '#a78bfa' },     // accent-purple
    background: {
      default: '#0d1117',               // bg-primary
      paper: '#161b22',                 // bg-secondary
    },
    success: { main: '#3fb950' },       // color-down (绿色)
    error: { main: '#f85149' },         // color-up (红色)
  },
  typography: {
    fontFamily: [
      'Inter',
      '-apple-system',
      'BlinkMacSystemFont',
      'Segoe UI',
      'sans-serif'
    ].join(','),
  },
  components: {
    MuiCard: {
      styleOverrides: {
        root: {
          backgroundColor: '#21262d',    // bg-card
          borderRadius: 8,
        }
      }
    },
    MuiTabs: {
      styleOverrides: {
        root: {
          minHeight: 36,
        }
      }
    }
  }
}
```

---

### 2.4 高频组件封装

#### 2.4.1 布局组件

| 组件 | 职责 |
|------|------|
| `AppLayout` | 三栏布局容器，管理响应式断点 |
| `Header` | 顶部导航栏，品牌、时间、WebSocket 状态 |
| `LeftPanel` | 左侧面板（搜索 + 股票列表 + 9 个功能模块导航） |
| `CenterPanel` | 中心面板（K 线工具栏 + OHLCV 栏 + K 线主图/子图 + 功能内容区） |
| `RightPanel` | 右侧面板（快捷操作 + 用户笔记，横向并排按钮） |
| `StatusBar` | 底部状态栏 |

#### 2.4.2 图表组件

| 组件 | 职责 |
|------|------|
| `KLineChart` | TradingView 图表封装，支持配置注入 |
| `SubChart` | 子图表容器，支持指标切换 |
| `ChartSync` | 图表同步管理，替代 CanvasSyncManager |
| `TradeMarkers` | 交易标记叠加层 |

#### 2.4.3 通用组件

| 组件 | 职责 |
|------|------|
| `DataTable` | 通用数据表格，支持排序、筛选、分页 |
| `ChartCard` | 图表卡片容器，统一头部 + 内容区 |
| `TabPanel` | Tab 切换面板，懒加载内容 |
| `FilterBar` | 筛选工具栏，支持多种筛选类型 |
| `LoadingSpinner` | 加载状态指示器 |
| `ErrorBoundary` | 错误边界，防止组件崩溃 |

---

### 2.5 模块化策略

#### 2.5.1 功能模块结构

每个功能模块遵循统一的目录结构：

```
features/<module>/
├── <Module>Panel.tsx     # 主面板组件
├── <SubComponent1>.tsx   # 子组件 1
├── <SubComponent2>.tsx   # 子组件 2
├── use<Module>.ts        # 自定义 Hook（状态 + 逻辑）
└── index.ts              # 模块导出
```

#### 2.5.2 Hook 模式

```typescript
// useModule.ts 示例模式
export function useModule() {
  // 1. 数据获取（TanStack Query）
  const { data, isLoading, error } = useQuery({
    queryKey: ['module', params],
    queryFn: () => moduleService.getData(params),
  });

  // 2. 变更操作
  const mutation = useMutation({
    mutationFn: moduleService.updateData,
    onSuccess: () => {
      queryClient.invalidateQueries(['module']);
    },
  });

  // 3. 本地状态
  const [localState, setLocalState] = useState(initialState);

  // 4. 副作用
  useEffect(() => { /* ... */ }, [data]);

  // 5. 返回值
  return {
    data,
    isLoading,
    error,
    mutation,
    localState,
    // ... 业务方法
  };
}
```

---

### 2.6 后端集成方案

#### 2.6.1 API 服务层

```typescript
// services/apiClient.ts
import axios from 'axios';

const apiClient = axios.create({
  baseURL: '',  // 同源，使用相对路径
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 请求拦截器
apiClient.interceptors.request.use((config) => {
  // 可添加认证 token 等
  return config;
});

// 响应拦截器
apiClient.interceptors.response.use(
  (response) => response.data,
  (error) => {
    // 统一错误处理
    return Promise.reject(error);
  }
);

export default apiClient;
```

#### 2.6.2 服务模块示例

```typescript
// services/klineService.ts
import apiClient from './apiClient';
import type { KLineData, KLineParams } from '../types/kline';

export const klineService = {
  getKLine: (code: string, params: KLineParams) =>
    apiClient.get<any, KLineData[]>(`/api/kline/${code}`, { params }),

  getKLineWithMA: (code: string, params: KLineParams) =>
    apiClient.get<any, KLineData[]>(`/api/kline/${code}/with_ma`, { params }),
};
```

#### 2.6.3 WebSocket 集成

```typescript
// hooks/useWebSocket.ts
export function useWebSocket(url: string) {
  const [status, setStatus] = useState<'connecting' | 'connected' | 'disconnected'>('disconnected');
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => setStatus('connected');
    ws.onclose = () => {
      setStatus('disconnected');
      // 自动重连逻辑
    };
    ws.onerror = () => setStatus('disconnected');

    return () => ws.close();
  }, [url]);

  const send = useCallback((data: any) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(data));
    }
  }, []);

  return { status, send };
}
```

#### 2.6.4 Flask 静态文件服务

迁移完成后，修改 Flask 的静态文件服务配置：

```python
# app.py 中的修改
from flask import send_from_directory

@app.route('/')
def serve_frontend():
    return send_from_directory('frontend/dist', 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    return send_from_directory('frontend/dist', path)
```

---

## 第三部分：迁移路线图

### 3.1 分阶段迁移计划

```
阶段 1: 基础搭建 (第 1-2 周)
    │
    ├─ 项目初始化 (Vite + React + TypeScript)
    ├─ MUI 主题 + sx 样式系统配置
    ├─ 主题配置
    └─ 布局组件骨架
    
阶段 2: 核心功能 (第 3-4 周)
    │
    ├─ API 服务层
    ├─ WebSocket 封装
    ├─ K 线图表组件
    ├─ 技术指标系统
    └─ 股票列表模块
    
阶段 3: 功能模块迁移 (第 5-8 周)
    │
    ├─ 回测模块
    ├─ 预警模块
    ├─ 统计模块
    ├─ 风险管理
    ├─ 因子分析
    ├─ 交易记录
    └─ 财务数据
    
阶段 4: 集成优化 (第 9-10 周)
    │
    ├─ 仪表盘集成
    ├─ 图表同步
    ├─ 性能优化
    ├─ 测试覆盖
    └─ 旧代码归档
```

---

### 3.2 详细任务清单

#### 阶段 1: 基础搭建

| 任务 | 优先级 | 预计工时 | 交付物 |
|------|--------|----------|--------|
| T1.1 项目初始化 | P0 | 2h | `package.json`, `vite.config.ts`, `tsconfig.json` |
| T1.2 MUI 主题配置 | P0 | 4h | `theme.ts`, `palette.ts`, `typography.ts` |
| T1.3 布局组件 | P0 | 8h | `AppLayout.tsx`, `Header.tsx`, 面板组件 |
| T1.5 路由配置 | P1 | 4h | React Router 配置 |
| T1.6 全局类型定义 | P1 | 4h | `types/*.ts` |
| T1.7 API 客户端 | P0 | 4h | `apiClient.ts`, 拦截器 |

---

#### 阶段 2: 核心功能

| 任务 | 优先级 | 预计工时 | 交付物 |
|------|--------|----------|--------|
| T2.1 K 线图表组件 | P0 | 16h | `KLineChart.tsx`, `useKLine.ts` |
| T2.2 指标系统 | P0 | 12h | `indicatorRegistry.ts`, 指标组件 |
| T2.3 股票列表 | P0 | 8h | `StockList.tsx`, `useStocks.ts` |
| T2.4 WebSocket 集成 | P0 | 8h | `useWebSocket.ts`, `wsService.ts` |
| T2.5 子图表容器 | P1 | 8h | `SubChart.tsx` |
| T2.6 工具栏组件 | P1 | 4h | `KLineToolbar.tsx` |

---

#### 阶段 3: 功能模块迁移

| 任务 | 优先级 | 预计工时 | 交付物 |
|------|--------|----------|--------|
| T3.1 回测模块 | P1 | 12h | 回测面板、配置、结果展示 |
| T3.2 预警模块 | P1 | 8h | 规则管理、历史记录 |
| T3.3 统计模块 | P1 | 10h | 统计面板、图表、注释 |
| T3.4 风险管理 | P1 | 8h | 配置表单、预设方案 |
| T3.5 因子分析 | P1 | 16h | 因子列表、IC 分析、选股 |
| T3.6 交易记录 | P2 | 8h | 交易列表、统计、标记 |
| T3.7 财务数据 | P2 | 8h | 三表展示、趋势图 |

---

#### 阶段 4: 集成优化

| 任务 | 优先级 | 预计工时 | 交付物 |
|------|--------|----------|--------|
| T4.1 仪表盘 | P1 | 8h | 市场概览、自选股、预警 |
| T4.2 图表同步 | P1 | 6h | 跨面板同步逻辑 |
| T4.3 性能优化 | P2 | 8h | 懒加载、虚拟列表、缓存策略 |
| T4.4 测试覆盖 | P2 | 12h | 单元测试、集成测试 |
| T4.5 旧代码归档 | P2 | 2h | 静态文件备份 |

---

### 3.3 风险评估

#### 3.3.1 技术风险

| 风险 | 影响 | 概率 | 缓解措施 |
|------|------|------|----------|
| TradingView 升级兼容性 | 高 | 中 | 锁定版本，编写适配层 |
| MUI 样式覆盖 | 中 | 中 | 统一使用 `sx` prop 和 `styled()` API，避免 CSS 冲突 |
| 图表性能下降 | 高 | 低 | 保持原有配置，逐步优化 |
| WebSocket 重连逻辑 | 中 | 中 | 使用成熟的 Hook 封装，充分测试 |

#### 3.3.2 进度风险

| 风险 | 影响 | 概率 | 缓解措施 |
|------|------|------|----------|
| 功能遗漏 | 高 | 中 | 逐模块对比测试，保持旧版本可访问 |
| 样式还原困难 | 中 | 高 | 保留 CSS 变量定义，对照原样式文件 |
| 后端接口变更 | 低 | 低 | 保持 API 兼容，前端服务层隔离 |

---

### 3.4 关键依赖

```mermaid
graph TD
    A[项目初始化] --> B[MUI 主题配置]
    A --> D[API 客户端]
    B --> E[布局组件]
    D --> F[服务层]
    E --> G[K 线图表]
    F --> G
    G --> H[指标系统]
    G --> I[股票列表]
    H --> J[功能模块]
    I --> J
    J --> K[仪表盘]
    J --> L[图表同步]
    K --> M[集成测试]
    L --> M
```

---

### 3.5 回滚策略

1. **双版本共存**：迁移期间，旧版 (`static/`) 和新版 (`frontend/dist`) 同时可用
2. **开关切换**：通过 Flask 路由配置切换前后端版本
3. **渐进式迁移**：每个模块独立迁移，可单独回滚
4. **数据兼容**：前端仅消费 API，不直接操作数据库

---

## 附录

### A. 技术选型对比

| 需求 | 备选方案 | 最终选择 | 选择理由 |
|------|----------|----------|----------|
| 状态管理 | Redux, Zustand, Jotai | TanStack Query | 以服务端状态为主，无需客户端状态管理库 |
| CSS 方案 | Styled-components, CSS Modules, Tailwind | MUI sx + styled() | 架构简洁、统一主题系统、无额外依赖 |
| 表单管理 | Formik, React Hook Form | React Hook Form | 轻量、性能好、与 MUI 集成良好 |
| 数据表格 | MUI DataGrid, TanStack Table | TanStack Table | 功能强大、无 UI 依赖 |

### B. 性能优化策略

1. **代码分割**：按功能模块懒加载
2. **虚拟列表**：长列表使用虚拟滚动
3. **图表优化**：TradingView 数据点限制、Canvas 渲染优化
4. **缓存策略**：TanStack Query 自动缓存 + staleTime 配置
5. **防抖节流**：搜索、筛选、resize 等操作

### C. 测试策略

| 测试类型 | 工具 | 覆盖范围 |
|----------|------|----------|
| 单元测试 | Vitest + React Testing Library | 组件、Hooks、工具函数 |
| 集成测试 | Vitest + MSW | API 交互、模块集成 |
| E2E 测试 | Playwright | 关键用户流程 |
| 性能测试 | Lighthouse, React Profiler | 渲染性能、包体积