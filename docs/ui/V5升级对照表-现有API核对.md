# V5 UI 升级对照表 — 现有API vs V5需求（v5.1）

> **文档目的**：核对现有项目的全部API与V5 UI redesign需要的数据，生成升级方案
>
> **V5路径**：`I:\Project\lianghua\ui-redesign-v5\index.html`
>
> **现有后端路径**：`I:\Project\lianghua\backend\presentation\api\v1\`
>
> **版本**：v5.1（基于v6.0修正：移除不存在的batch端点，修正引用）
>
> **最后更新**：2026-06-25

---

## 一、V5 UI 架构概览

### 1.1 布局结构

V5设计HTML采用5列CSS Grid布局：

```
.app-shell (CSS Grid, 5列)
grid-template-columns: 220px 48px 300px 1fr 280px
grid-template-rows: 44px 1fr
```

```
.app-shell
├── header.topbar              → 顶部导航栏（通知滚动条 + K线额度显示 + 健康下拉）
├── aside.sidebar             → 左侧栏（四段式：大盘指数+持仓/自选+市场资讯）
├── nav.domain-nav-strip      → 领域导航条（图标条，48px宽）
├── section.domain-panel-area → 领域面板区（可切换，300px宽）
├── main.kline-main           → K线主图区（自适应宽度）
└── aside.right-panel         → 右侧栏（设置+笔记+血缘，280px宽）
```

**7大UI区域**：TopBar、Left Sidebar、Domain Nav Strip、Domain Panel Area、K-Line Main Panel、Right Panel（左侧导航条计入Domain Nav Strip）

### 1.2 关键UI组件与数据源映射（v6.0修正）

| UI组件 | 数据需求 | 数据源 | 状态 |
|--------|---------|--------|------|
| 顶部通知滚动条 | 系统通知列表 | WebSocket广播器 + `GET /api/v1/alert/logs` + `GET /api/v1/signal/history` | ✅ 已有 |
| 顶部K线额度 | futu历史K线额度 | `GET /api/v1/market-data/futu/quota` | ✅ 已有 |
| 左侧栏-大盘指数 | 指数实时行情 | `GET /api/v1/market-data/snapshot` + futu订阅 | ⚠️ 需新增指数配置 |
| 左侧栏-持仓/自选 | 持仓列表+自选股 | `GET /api/v1/portfolio/positions` | ✅ 已有 |
| 左侧栏-市场资讯 | 新闻列表 | 无 | ❌ 待实现 |
| 领域面板区(8面板) | 各领域业务数据 | 对应领域API | ✅ 已有 |
| K线图+指标 | K线数据+19指标 | `GET /api/v1/market-data/kline` | ✅ 已有 |
| 盘口(五档+大单+分价) | 五档盘口+分时成交 | `GET /api/v1/market-data/realtime/orderbook/{code}` + `GET /api/v1/market-data/realtime/ticks` | ✅ 已有 |
| 右侧栏-设置 | 前端localStorage | 不需要API | ✅ 已有 |
| 右侧栏-笔记 | 前端localStorage | 不需要API | ✅ 已有 |
| 右侧栏-血缘 | 数据血缘 | `GET /api/v1/data-health/lineage/{asset_id}` | ✅ 已有 |

---

## 二、现有API完整清单（103端点，12模块）

> **v5.1说明**：以下数据均经过实际代码逐文件核对，每个端点标注了代码文件和行号。v5.0版本存在多处路径错误和模块遗漏，本版已全面修正。v5.1进一步移除了不存在的 `POST /realtime/batch` 端点。

### 2.1 Market Data — Kline (`/api/v1/market-data/*`) — 8个端点

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/market-data/kline` | K线查询(cache-first+futu fallback) | ✅ 需要 | kline.py:27 |
| GET | `/market-data/kline/unified` | 统一拉线v3.4(13周期+校验) | ✅ 需要 | kline.py:70 |
| POST | `/market-data/kline/save` | 保存K线到SQLite缓存 | ⚠️ 可选 | kline.py:107 |
| GET | `/market-data/summary` | K线摘要统计 | ✅ 需要 | kline.py:126 |
| GET | `/market-data/kline/with_factors` | K线+同步计算因子 | ⚠️ 可选 | kline.py:137 |
| GET | `/market-data/kline/{code}/markers` | K线标记(BFF 6域聚合) | ✅ 需要 | kline.py:163 |
| POST | `/market-data/kline/clear` | 清理K线缓存 | ✅ 需要 | kline.py:187 |
| POST | `/market-data/kline/refetch` | 清缓存+重拉K线 | ✅ 需要 | kline.py:208 |

### 2.2 Market Data — Futu (`/api/v1/market-data/*`) — 6个端点

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| POST | `/market-data/kline/fetch` | 主动从futu拉取K线 | ⚠️ 可选 | futu.py:21 |
| GET | `/market-data/snapshot` | 实时快照(futu get_market_snapshot) | ✅ 需要 | futu.py:57 |
| GET | `/market-data/snapshot-fallback` | 快照+K线兜底 | ✅ 需要 | futu.py:81 |
| GET | `/market-data/search` | 股票搜索 | ✅ 需要 | futu.py:128 |
| GET | `/market-data/futu/status` | 富途连接状态 | ✅ 需要 | futu.py:149 |
| GET | `/market-data/futu/quota` | futu K线额度 | ✅ 需要 | futu.py:160 |

### 2.3 Market Data — Realtime (`/api/v1/market-data/realtime/*`) — 7个端点

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| POST | `/market-data/realtime/subscribe` | 订阅实时行情 | ✅ 需要 | realtime.py:22 |
| POST | `/market-data/realtime/unsubscribe` | 取消订阅 | ✅ 需要 | realtime.py:37 |
| GET | `/market-data/realtime/subscription` | 订阅状态+额度 | ✅ 需要 | realtime.py:51 |
| GET | `/market-data/realtime/ticks` | 最近逐笔成交 | ✅ 需要 | realtime.py:68 |
| GET | `/market-data/realtime/kline/{code}/{ktype}` | 实时合成K线 | ⚠️ 可选 | realtime.py:81 |
| GET | `/market-data/realtime/orderbook/{code}` | 五档盘口 | ✅ 需要 | realtime.py:97 |
| POST | `/market-data/realtime/auto-subscribe-portfolio` | 自动订阅持仓股 | ✅ 需要 | realtime.py:112 |

### 2.4 Market Data — Prefetch (`/api/v1/market-data/kline/*`) — 3个端点

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| POST | `/market-data/kline/fetch-tiered` | 分级异步预拉取 | ✅ 需要 | prefetch.py:19 |
| GET | `/market-data/kline/fetch-progress/{task_id}` | 预拉取进度 | ✅ 需要 | prefetch.py:66 |
| GET | `/market-data/kline/fetch-tasks/{code}` | 按股票查预拉取任务 | ⚠️ 可选 | prefetch.py:79 |

> **v6.0新增**：Prefetch模块3个端点在v5.0中完全遗漏。

### 2.5 Factor API (`/api/v1/factor/*`) — 11个端点

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/factor/list` | 列出全部因子 | ✅ 需要 | factors.py:27 |
| POST | `/factor/evaluate` | 因子综合评价(IC/IR/分层/衰减) | ✅ 需要 | factors.py:40 |
| POST | `/factor/full_evaluation` | 批量因子全量评价 | ✅ 需要 | factors.py:89 |
| POST | `/factor/best` | Top-N因子(IR排序) | ✅ 需要 | factors.py:118 |
| POST | `/factor/name` | LLM因子命名 | ⚠️ 可选 | factors.py:141 |
| POST | `/factor/calc-async` | 异步计算因子 | ✅ 需要 | factors.py:176 |
| GET | `/factor/progress/{task_id}` | 查询计算进度 | ✅ 需要 | factors.py:213 |
| GET | `/factor/active-tasks` | 活跃任务列表 | ✅ 需要 | factors.py:225 |
| GET | `/factor/results` | 读取因子计算结果 | ✅ 需要 | factors.py:240 |
| POST | `/factor/clear` | 清空因子结果 | ✅ 需要 | factors.py:280 |
| POST | `/factor/recalc` | 清空+重算因子 | ✅ 需要 | factors.py:301 |

> **v6.0勘误**：v5.0中列出的 `GET /ic_analysis/{factor}`、`GET /layered_backtest/{factor}`、`GET /decay_analysis/{factor}` 三个独立端点**不存在**。IC分析、分层回测、衰减分析已折叠到 `POST /factor/evaluate` 中统一处理。同时v5.0遗漏了 `/factor/best`、`/factor/name`、`/factor/active-tasks`、`/factor/results`、`/factor/recalc` 五个端点。

### 2.6 Strategy API (`/api/v1/strategy/*`) — 3个端点

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/strategy/list` | 列出策略 | ✅ 需要 | strategies.py:20 |
| POST | `/strategy/signals` | 生成交易信号 | ✅ 需要 | strategies.py:28 |
| POST | `/strategy/backtest` | 单策略回测 | ✅ 需要 | strategies.py:54 |

> **v6.0勘误**：v5.0中列出的 `POST /run` 和 `GET /{strategy_id}/results` 两个端点**不存在**。实际端点为 `POST /strategy/signals`（生成交易信号）和 `POST /strategy/backtest`（单策略回测）。

### 2.7 Backtest API (`/api/v1/backtest/*`) — 2个端点

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| POST | `/backtest/run` | 运行回测 | ✅ 需要 | backtests.py:20 |
| POST | `/backtest/multi` | 多策略对比回测 | ✅ 需要 | backtests.py:64 |

> **v6.0勘误**：v5.0中列出的 `GET /{backtest_id}/results` 端点**不存在**。实际端点为 `POST /backtest/multi`（多策略对比回测）。

### 2.8 Portfolio API (`/api/v1/portfolio/*`) — 11个端点

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| POST | `/portfolio/orders/submit` | 提交订单(含风控) | ✅ 需要 | portfolio.py:26 |
| POST | `/portfolio/orders/execute` | 撮合执行 | ✅ 需要 | portfolio.py:48 |
| POST | `/portfolio/orders/cancel` | 撤单 | ✅ 需要 | portfolio.py:70 |
| GET | `/portfolio/orders` | 订单列表 | ✅ 需要 | portfolio.py:84 |
| GET | `/portfolio/trades` | 成交记录 | ✅ 需要 | portfolio.py:96 |
| GET | `/portfolio/trades/kline_markers/{code}` | 成交K线标记 | ✅ 需要 | portfolio.py:114 |
| GET | `/portfolio/trades/summary` | 成交摘要 | ✅ 需要 | portfolio.py:126 |
| GET | `/portfolio/status` | 组合状态 | ✅ 需要 | portfolio.py:166 |
| GET | `/portfolio/positions` | 持仓列表 | ✅ 需要 | portfolio.py:175 |
| GET | `/portfolio/holdings/snapshot` | 持仓快照(含实时价) | ✅ 需要 | portfolio.py:189 |
| POST | `/portfolio/statements/sync` | 对账单同步 | ✅ 需要 | portfolio.py:215 |

### 2.9 Alert API (`/api/v1/alert/*`) — 5个端点

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| POST | `/alert/rules` | 创建预警规则 | ✅ 需要 | alerts.py:20 |
| GET | `/alert/rules` | 列出预警规则 | ✅ 需要 | alerts.py:30 |
| GET | `/alert/logs` | 预警日志 | ✅ 需要 | alerts.py:40 |
| GET | `/alert/stats` | 预警统计 | ✅ 需要 | alerts.py:51 |
| POST | `/alert/anomaly/detect` | 异常检测 | ✅ 需要 | alerts.py:59 |

> **v6.0勘误**：v5.0中列出的 `GET /list`、`POST /create`、`POST /{alert_id}/toggle`、`DELETE /{alert_id}`、`GET /history` 五个端点**全部不存在**。实际端点为 `POST /alert/rules`（创建）、`GET /alert/rules`（列表）、`GET /alert/logs`（日志）、`GET /alert/stats`（统计）、`POST /alert/anomaly/detect`（异常检测）。

### 2.10 Risk API (`/api/v1/risk/*`) — 7个端点

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/risk/profile` | 风险画像 | ✅ 需要 | risks.py:19 |
| POST | `/risk/profile` | 更新风险配置 | ✅ 需要 | risks.py:27 |
| POST | `/risk/check/entry` | 入场前风控 | ✅ 需要 | risks.py:50 |
| POST | `/risk/check/exit` | 出场风控 | ✅ 需要 | risks.py:66 |
| POST | `/risk/check/concentration` | 集中度检查 | ✅ 需要 | risks.py:80 |
| POST | `/risk/check/drawdown` | 回撤检查 | ✅ 需要 | risks.py:91 |
| POST | `/risk/metrics` | 风险指标评估 | ✅ 需要 | risks.py:106 |

> **v6.0勘误**：v5.0中列出的 `GET /exposure`、`GET /limits`、`POST /limits`、`GET /alerts`、`GET /dashboard` 五个端点**全部不存在**。实际端点为 `GET/POST /risk/profile`（画像/配置）、`POST /risk/check/entry`（入场）、`POST /risk/check/exit`（出场）、`POST /risk/check/concentration`（集中度）、`POST /risk/check/drawdown`（回撤）、`POST /risk/metrics`（指标）。

### 2.11 Report API (`/api/v1/report/*`) — 5个端点

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| POST | `/report/pnl` | 生成盈亏报告 | ✅ 需要 | reports.py:19 |
| POST | `/report/positions` | 生成持仓报告 | ✅ 需要 | reports.py:41 |
| POST | `/report/trades` | 生成交易报告 | ✅ 需要 | reports.py:56 |
| GET | `/report/list` | 报告列表 | ✅ 需要 | reports.py:71 |
| GET | `/report/{report_id}/html` | 下载HTML报告 | ✅ 需要 | reports.py:85 |

> **v6.0勘误**：v5.0中列出的 `POST /generate`、`GET /{report_id}`、`DELETE /{report_id}`、`GET /templates` 四个端点**全部不存在**。实际端点为 `POST /report/pnl`（盈亏）、`POST /report/positions`（持仓）、`POST /report/trades`（交易）、`GET /report/list`（列表）、`GET /report/{report_id}/html`（HTML下载）。

### 2.12 Signal API (`/api/v1/signal/*`) — 12个端点

> **v6.0新增**：Signal模块在v5.0中**完全遗漏**，实际存在12个端点。

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/signal/score/{code}` | 因子评分 | ✅ 需要 | signals.py:33 |
| POST | `/signal/score/batch` | 批量因子评分 | ✅ 需要 | signals.py:66 |
| POST | `/signal/scan` | 信号扫描 | ✅ 需要 | signals.py:85 |
| GET | `/signal/rules` | 信号规则列表 | ✅ 需要 | signals.py:112 |
| GET | `/signal/rules/{rule_id}` | 单条信号规则 | ⚠️ 可选 | signals.py:119 |
| POST | `/signal/rules` | 创建信号规则 | ✅ 需要 | signals.py:131 |
| PUT | `/signal/rules/{rule_id}` | 更新信号规则 | ✅ 需要 | signals.py:146 |
| DELETE | `/signal/rules/{rule_id}` | 删除信号规则 | ✅ 需要 | signals.py:162 |
| GET | `/signal/templates` | 内置信号模板 | ✅ 需要 | signals.py:174 |
| GET | `/signal/history` | 信号历史 | ✅ 需要 | signals.py:184 |
| GET | `/signal/stats` | 信号统计 | ✅ 需要 | signals.py:196 |
| POST | `/signal/correlation` | 因子相关性分析 | ✅ 需要 | signals.py:206 |

### 2.13 Admin API (`/api/v1/admin/*`) — 3个端点

> **v6.0新增**：Admin模块在v5.0中**完全遗漏**，实际存在3个端点。

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| POST | `/admin/reload-handlers` | 热更新全部Handler | ⚠️ 可选 | admin.py:23 |
| POST | `/admin/reload-handler/{subtype}` | 热更新单个Handler | ⚠️ 可选 | admin.py:53 |
| GET | `/admin/reload-status` | Handler重载状态 | ⚠️ 可选 | admin.py:79 |

### 2.14 Data Health API (`/api/v1/data-health/*`) — 16个端点

> **v6.0补充**：v5.0仅列出7个端点，实际存在16个端点（Phase 3b.2扩展了9个）。

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/data-health/metrics` | 数据健康指标 | ✅ 需要 | data_health.py:25 |
| GET | `/data-health/alerts` | 数据健康告警 | ✅ 需要 | data_health.py:46 |
| GET | `/data-health/lineage/{asset_id}` | 数据血缘 | ✅ 需要 | data_health.py:56 |
| GET | `/data-health/lineage/{asset_id}/impact` | 影响分析 | ✅ 需要 | data_health.py:87 |
| GET | `/data-health/versions/{asset_id}` | 资产版本列表 | ⚠️ 可选 | data_health.py:101 |
| POST | `/data-health/versions/{asset_id}/rollback` | 版本回滚 | ⚠️ 可选 | data_health.py:122 |
| GET | `/data-health/cache/stats` | 缓存命中率 | ✅ 需要 | data_health.py:141 |
| GET | `/data-health/health` | 综合健康快照 | ✅ 需要 | data_health.py:154 |
| GET | `/data-health/quality/coverage` | 质量校验覆盖率 | ⚠️ 可选 | data_health.py:166 |
| GET | `/data-health/quality/events` | 质量事件 | ⚠️ 可选 | data_health.py:182 |
| GET | `/data-health/alert-rules` | 告警规则列表 | ✅ 需要 | data_health.py:192 |
| POST | `/data-health/alert-rules/{rule_name}/enable` | 启用告警规则 | ⚠️ 可选 | data_health.py:216 |
| POST | `/data-health/alert-rules/{rule_name}/disable` | 禁用告警规则 | ⚠️ 可选 | data_health.py:231 |
| POST | `/data-health/metrics/collect` | 手动采集指标 | ⚠️ 可选 | data_health.py:246 |
| GET | `/data-health/dag/status` | DAG引擎状态 | ⚠️ 可选 | data_health.py:264 |
| POST | `/data-health/factor/compute` | DAG管道因子计算 | ⚠️ 可选 | data_health.py:280 |

**v5.0遗漏的9个端点**：`/data-health/health`、`/data-health/quality/coverage`、`/data-health/quality/events`、`/data-health/alert-rules`、`/data-health/alert-rules/{rule_name}/enable`、`/data-health/alert-rules/{rule_name}/disable`、`/data-health/metrics/collect`、`/data-health/dag/status`、`/data-health/factor/compute`。

### 2.15 Meta API (`/api/v1/meta/*`) — 4个端点

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/meta/health` | 健康检查 | ✅ 需要 | meta.py:19 |
| GET | `/meta/event_bus/stats` | 事件总线统计 | ✅ 需要 | meta.py:25 |
| POST | `/meta/event_bus/reset` | 重置事件总线 | ✅ 需要 | meta.py:31 |
| GET | `/meta/info` | 系统信息 | ✅ 需要 | meta.py:38 |

### 2.16 WebSocket事件类型

| 事件类型 | 功能 | V5需要? |
|---------|------|---------|
| `factor_calc_progress` | 因子计算进度 | ✅ 需要 |
| `anomaly_detected` | 异常检测事件 | ✅ 需要 |
| `backtest_result` | 回测结果 | ✅ 需要 |
| `alert_triggered` | 预警触发 | ✅ 需要 |
| `price_update` | 实时价格更新 | ✅ 需要 |
| `realtime_quote` | 实时行情推送 | ✅ 需要 |
| `backtest_progress` | 回测进度 | ✅ 需要 |

### 2.17 API清单汇总

| 模块 | 端点数 | 文件 |
|------|--------|------|
| Market Data -- Kline | 8 | kline.py |
| Market Data -- Futu | 6 | futu.py |
| Market Data -- Realtime | 7 | realtime.py |
| Market Data -- Prefetch | 3 | prefetch.py |
| Factor | 11 | factors.py |
| Strategy | 3 | strategies.py |
| Backtest | 2 | backtests.py |
| Portfolio | 11 | portfolio.py |
| Alert | 5 | alerts.py |
| Risk | 7 | risks.py |
| Report | 5 | reports.py |
| Signal | 12 | signals.py |
| Admin | 3 | admin.py |
| Data Health | 16 | data_health.py |
| Meta | 4 | meta.py |
| WebSocket事件 | 7 | broadcasting.py |
| **合计** | **103端点 + 7事件** | -- |

---

## 三、V5 UI 数据需求 vs 现有API 对照表（v5.1修正版）

### 3.1 TopBar（通知滚动条 + K线额度 + 健康下拉）

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 系统通知列表（滚动条） | WebSocket广播器 + `GET /alert/logs` + `GET /signal/history` | ✅ 已有 | 后端已有7种WebSocket事件类型，加上alert日志和signal历史 | 前端新增NotificationBar组件，同时监听WebSocket + REST拉取历史 |
| K线额度显示 | `GET /market-data/futu/quota` | ✅ 已有 | 返回futu历史K线额度 | 前端新增QuotaIndicator组件，定时刷新（每5分钟） |
| 健康下拉菜单 | `GET /meta/health` + `GET /data-health/health` + `GET /data-health/alerts` | ✅ 已有 | 综合健康快照+告警 | 前端新增HealthDropdown组件，调用聚合API |
| 富途连接状态 | `GET /market-data/futu/status` | ✅ 已有 | 返回futu连接状态 | 顶部状态指示灯 |

**实现步骤**：

1. **NotificationBar**（`frontend/src/domains/shared/components/`）：
   - 监听WebSocket事件（`factor_calc_progress`/`anomaly_detected`/`backtest_result`/`alert_triggered`/`price_update`/`realtime_quote`/`backtest_progress`）
   - REST补充：`GET /alert/logs` + `GET /signal/history`
   - 不同通知类型有不同颜色标签（蓝色=进度/绿色=成功/红色=异常/橙色=预警）
   - hover自动暂停滚动

2. **QuotaIndicator**（`frontend/src/domains/market-data/components/`）：
   - 调用 `GET /api/v1/market-data/futu/quota`
   - 显示：已用额度/总额度 + 进度条
   - 定时刷新（每5分钟）

3. **HealthDropdown**：
   - 调用 `GET /data-health/health`（综合快照）+ `GET /data-health/alerts`（告警）
   - 显示：健康分数 + 最近告警列表

### 3.2 左侧栏（大盘指数 + 持仓/自选 + 市场资讯）

#### 3.2.1 大盘指数

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 指数实时行情 | `GET /market-data/snapshot`（快照接口可复用） | ⚠️ 需新增指数配置 | 快照API已有，但缺少指数代码配置和自动订阅逻辑 | 后端新增指数配置API + futu订阅指数代码 |

**Futu-API接入方案**：

```python
from futu import subscribe, get_stock_quote

# 订阅大盘指数实时行情
subscribe(code_list=['SH.000001', 'SZ.399001', 'SZ.399006'], subtype=['QUOTE'])

# 获取实时报价
ret, data = get_stock_quote(['SH.000001', 'SZ.399001', 'SZ.399006'])
```

- 上证指数：`SH.000001`
- 深证成指：`SZ.399001`
- 创业板指：`SZ.399006`
- 科创50：`SH.000688`

**后端实现**：新增 `GET /api/v1/market-data/indexes`（指数列表+实时行情），后端自动订阅并定时拉取。

#### 3.2.2 持仓/自选

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 持仓列表 | `GET /portfolio/positions` | ✅ 已有 | 返回持仓明细列表 | 直接使用 |
| 持仓快照（含实时价） | `GET /portfolio/holdings/snapshot` | ✅ 已有 | 返回持仓+实时价 | 直接使用 |
| 组合状态 | `GET /portfolio/status` | ✅ 已有 | 返回组合状态 | 直接使用 |
| 同步持仓 | `POST /portfolio/statements/sync` | ✅ 已有 | 从对账单同步 | 组合面板新增按钮 |

**注意**：不连接富途交易，不需要自选股功能。持仓从对账单同步。

#### 3.2.3 市场资讯

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 新闻列表 | 无 | ❌ 待实现 | 需要新闻数据源接入 | 后续可选接入新闻API或RSS |

### 3.3 领域面板区（8个面板）

#### 3.3.1 market-data 面板

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| K线数据查询 | `GET /market-data/kline` | ✅ 已有 | cache-first+futu fallback | 直接使用 |
| 统一拉线 | `GET /market-data/kline/unified` | ✅ 已有 | 13周期+校验 | 直接使用 |
| 实时快照 | `GET /market-data/snapshot` | ✅ 已有 | futu get_market_snapshot | 直接使用 |
| 股票搜索 | `GET /market-data/search` | ✅ 已有 | 股票搜索 | 直接使用 |
| K线摘要 | `GET /market-data/summary` | ✅ 已有 | 摘要统计 | 直接使用 |
| 预拉取 | `POST /market-data/kline/fetch-tiered` | ✅ 已有 | 分级异步预拉取 | 直接使用 |
| 预拉取进度 | `GET /market-data/kline/fetch-progress/{task_id}` | ✅ 已有 | 进度查询 | 直接使用 |

#### 3.3.2 factor 面板

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 因子列表 | `GET /factor/list` | ✅ 已有 | 列出全部因子 | 直接使用 |
| 因子评价(IC/IR/分层/衰减) | `POST /factor/evaluate` | ✅ 已有 | 综合评价（折叠了IC/分层/衰减） | 直接使用 |
| 批量全量评价 | `POST /factor/full_evaluation` | ✅ 已有 | 批量因子全量评价 | 直接使用 |
| Top-N因子 | `POST /factor/best` | ✅ 已有 | IR排序 | 直接使用 |
| 异步计算 | `POST /factor/calc-async` | ✅ 已有 | 异步计算因子 | 直接使用+WebSocket进度 |
| 计算进度 | `GET /factor/progress/{task_id}` | ✅ 已有 | 查询进度 | 直接使用 |
| 活跃任务 | `GET /factor/active-tasks` | ✅ 已有 | 活跃任务列表 | 直接使用 |
| 计算结果 | `GET /factor/results` | ✅ 已有 | 读取结果 | 直接使用 |
| 清空结果 | `POST /factor/clear` | ✅ 已有 | 清空因子结果 | 设置面板按钮 |
| 重算因子 | `POST /factor/recalc` | ✅ 已有 | 清空+重算 | 因子面板按钮 |

> **v6.0勘误**：v5.0中因子面板列出了 `ic_analysis`/`layered_backtest`/`decay_analysis` 三个独立端点，实际不存在。这些功能已折叠到 `POST /factor/evaluate` 中。

#### 3.3.3 strategy 面板

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 策略列表 | `GET /strategy/list` | ✅ 已有 | 列出策略 | 直接使用 |
| 生成交易信号 | `POST /strategy/signals` | ✅ 已有 | 生成信号 | 直接使用 |
| 单策略回测 | `POST /strategy/backtest` | ✅ 已有 | 回测 | 直接使用 |

> **v6.0勘误**：v5.0列出的 `POST /run` 和 `GET /{strategy_id}/results` 不存在。

#### 3.3.4 backtest 面板

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 运行回测 | `POST /backtest/run` | ✅ 已有 | 单策略回测 | 直接使用 |
| 多策略对比 | `POST /backtest/multi` | ✅ 已有 | 多策略对比回测 | 直接使用 |
| 回测进度 | WebSocket `backtest_progress` | ✅ 已有 | WebSocket推送 | 前端监听 |

> **v6.0勘误**：v5.0列出的 `GET /{backtest_id}/results` 不存在。

#### 3.3.5 portfolio 面板

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 提交订单 | `POST /portfolio/orders/submit` | ✅ 已有 | 含风控 | 直接使用 |
| 撮合执行 | `POST /portfolio/orders/execute` | ✅ 已有 | 撮合执行 | 直接使用 |
| 撤单 | `POST /portfolio/orders/cancel` | ✅ 已有 | 撤单 | 直接使用 |
| 订单列表 | `GET /portfolio/orders` | ✅ 已有 | 订单列表 | 直接使用 |
| 成交记录 | `GET /portfolio/trades` | ✅ 已有 | 成交记录 | 直接使用 |
| 成交K线标记 | `GET /portfolio/trades/kline_markers/{code}` | ✅ 已有 | K线标记 | 直接使用 |
| 成交摘要 | `GET /portfolio/trades/summary` | ✅ 已有 | 成交摘要 | 直接使用 |
| 组合状态 | `GET /portfolio/status` | ✅ 已有 | 组合状态 | 直接使用 |
| 持仓列表 | `GET /portfolio/positions` | ✅ 已有 | 持仓列表 | 直接使用 |
| 持仓快照 | `GET /portfolio/holdings/snapshot` | ✅ 已有 | 含实时价 | 直接使用 |
| 对账单同步 | `POST /portfolio/statements/sync` | ✅ 已有 | 对账单同步 | 直接使用 |

#### 3.3.6 monitor 面板（监控/预警）

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 创建预警规则 | `POST /alert/rules` | ✅ 已有 | 创建规则 | 直接使用 |
| 预警规则列表 | `GET /alert/rules` | ✅ 已有 | 列出规则 | 直接使用 |
| 预警日志 | `GET /alert/logs` | ✅ 已有 | 预警日志 | 直接使用 |
| 预警统计 | `GET /alert/stats` | ✅ 已有 | 预警统计 | 直接使用 |
| 异常检测 | `POST /alert/anomaly/detect` | ✅ 已有 | 异常检测 | 直接使用 |
| 信号扫描 | `POST /signal/scan` | ✅ 已有 | 信号扫描 | 直接使用 |
| 信号规则CRUD | `POST/GET/PUT/DELETE /signal/rules` | ✅ 已有 | 信号规则完整CRUD | 直接使用 |
| 信号历史 | `GET /signal/history` | ✅ 已有 | 信号历史 | 直接使用 |
| 信号统计 | `GET /signal/stats` | ✅ 已有 | 信号统计 | 直接使用 |
| 信号模板 | `GET /signal/templates` | ✅ 已有 | 内置模板 | 直接使用 |

> **v6.0勘误**：v5.0中Alert模块路径全部错误（`POST /create`等不存在）；Signal模块完全遗漏。

#### 3.3.7 report 面板

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 盈亏报告 | `POST /report/pnl` | ✅ 已有 | 生成盈亏报告 | 直接使用 |
| 持仓报告 | `POST /report/positions` | ✅ 已有 | 生成持仓报告 | 直接使用 |
| 交易报告 | `POST /report/trades` | ✅ 已有 | 生成交易报告 | 直接使用 |
| 报告列表 | `GET /report/list` | ✅ 已有 | 报告列表 | 直接使用 |
| 下载HTML报告 | `GET /report/{report_id}/html` | ✅ 已有 | HTML下载 | 直接使用 |

> **v6.0勘误**：v5.0列出的 `POST /generate`、`GET /{report_id}`、`DELETE /{report_id}`、`GET /templates` 不存在。

#### 3.3.8 risk 面板（风控）

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 风险画像 | `GET /risk/profile` | ✅ 已有 | 风险画像 | 直接使用 |
| 更新风险配置 | `POST /risk/profile` | ✅ 已有 | 更新配置 | 直接使用 |
| 入场风控 | `POST /risk/check/entry` | ✅ 已有 | 入场前检查 | 直接使用 |
| 出场风控 | `POST /risk/check/exit` | ✅ 已有 | 出场检查 | 直接使用 |
| 集中度检查 | `POST /risk/check/concentration` | ✅ 已有 | 集中度检查 | 直接使用 |
| 回撤检查 | `POST /risk/check/drawdown` | ✅ 已有 | 回撤检查 | 直接使用 |
| 风险指标评估 | `POST /risk/metrics` | ✅ 已有 | 指标评估 | 直接使用 |

> **v6.0勘误**：v5.0列出的 `GET /exposure`、`GET/POST /limits`、`GET /alerts`、`GET /dashboard` 不存在。

### 3.4 K线主图区（工具栏 + 图表 + 盘口 + 分时 + 标记）

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| K线数据 | `GET /market-data/kline` | ✅ 已有 | cache-first+futu fallback | 直接使用 |
| K线+因子 | `GET /market-data/kline/with_factors` | ✅ 已有 | K线+同步计算因子 | 直接使用 |
| K线标记(BFF 6域聚合) | `GET /market-data/kline/{code}/markers` | ✅ 已有 | 6域聚合标记 | 直接使用 |
| 五档盘口 | `GET /market-data/realtime/orderbook/{code}` | ✅ 已有 | 五档盘口数据 | 直接使用+WebSocket推送 |
| 分时成交（逐笔） | `GET /market-data/realtime/ticks` | ✅ 已有 | 最近逐笔成交 | 直接使用 |
| 实时合成K线 | `GET /market-data/realtime/kline/{code}/{ktype}` | ✅ 已有 | 实时合成 | 直接使用 |
| 技术指标（19个） | 前端本地计算 | ✅ 已有 | MA/EMA/BOLL等19个 | 直接使用 |

> **v6.0勘误**：v5.0中声称"分时成交需要新增API"--**错误**。`GET /market-data/realtime/ticks` 已存在于 realtime.py:68，提供最近逐笔成交数据。

### 3.5 右侧栏（设置 + 笔记 + 血缘）

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 设置面板 | 前端localStorage | ✅ 已有 | 不需要API | 直接使用 |
| 笔记面板 | 前端localStorage | ✅ 已有 | 不需要API | 直接使用 |
| 数据血缘面板 | `GET /data-health/lineage/{asset_id}` | ✅ 已有 | 数据血缘 | 直接使用 |
| 影响分析 | `GET /data-health/lineage/{asset_id}/impact` | ✅ 已有 | 影响分析 | 直接使用 |

**血缘asset_id格式**：
- K线：`kline:SZ.000725:K_DAY`
- 因子：`factor:SZ.000725:K_DAY:rsi_14`
- 策略：`strategy:ma_cross`
- 回测：`backtest:SZ.000725:K_DAY:ma_cross`

### 3.6 通知下拉面板（进度 + 健康 + 通知 三Tab）

#### 3.6.1 进度Tab

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 因子计算进度 | WebSocket `factor_calc_progress` | ✅ 已有 | 实时推送 | 前端监听WebSocket |
| 因子活跃任务 | `GET /factor/active-tasks` | ✅ 已有 | 活跃任务列表 | 直接使用 |
| 预拉取进度 | `GET /market-data/kline/fetch-progress/{task_id}` | ✅ 已有 | 进度查询 | 直接使用 |
| 回测进度 | WebSocket `backtest_progress` | ✅ 已有 | 实时推送 | 前端监听WebSocket |

#### 3.6.2 健康Tab

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 综合健康快照 | `GET /data-health/health` | ✅ 已有 | 综合快照 | 直接使用 |
| 数据健康指标 | `GET /data-health/metrics` | ✅ 已有 | 健康指标 | 直接使用 |
| 缓存命中率 | `GET /data-health/cache/stats` | ✅ 已有 | 缓存统计 | 直接使用 |
| 告警规则 | `GET /data-health/alert-rules` | ✅ 已有 | 规则列表 | 直接使用 |
| 事件总线统计 | `GET /meta/event_bus/stats` | ✅ 已有 | 事件统计 | 直接使用 |

#### 3.6.3 通知Tab

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 预警通知 | WebSocket `alert_triggered` | ✅ 已有 | 实时推送 | 前端监听WebSocket |
| 异常检测 | WebSocket `anomaly_detected` | ✅ 已有 | 实时推送 | 前端监听WebSocket |
| 预警日志 | `GET /alert/logs` | ✅ 已有 | 历史日志 | 直接使用 |
| 信号历史 | `GET /signal/history` | ✅ 已有 | 信号历史 | 直接使用 |

---

## 四、升级实施清单（v6.0修正版）

### 4.1 ✅ 已有且可直接使用 -- 103个端点

**Market Data 模块（24个端点）**：
- Kline子模块（8个）：`kline`、`kline/unified`、`kline/save`、`summary`、`kline/with_factors`、`kline/{code}/markers`、`kline/clear`、`kline/refetch`
- Futu子模块（6个）：`kline/fetch`、`snapshot`、`snapshot-fallback`、`search`、`futu/status`、`futu/quota`
- Realtime子模块（7个）：`realtime/subscribe`、`realtime/unsubscribe`、`realtime/subscription`、`realtime/ticks`、`realtime/kline/{code}/{ktype}`、`realtime/orderbook/{code}`、`realtime/auto-subscribe-portfolio`
- Prefetch子模块（3个）：`kline/fetch-tiered`、`kline/fetch-progress/{task_id}`、`kline/fetch-tasks/{code}`

**Factor 模块（11个端点）**：`list`、`evaluate`、`full_evaluation`、`best`、`name`、`calc-async`、`progress/{task_id}`、`active-tasks`、`results`、`clear`、`recalc`

**Strategy 模块（3个端点）**：`list`、`signals`、`backtest`

**Backtest 模块（2个端点）**：`run`、`multi`

**Portfolio 模块（11个端点）**：`orders/submit`、`orders/execute`、`orders/cancel`、`orders`、`trades`、`trades/kline_markers/{code}`、`trades/summary`、`status`、`positions`、`holdings/snapshot`、`statements/sync`

**Alert 模块（5个端点）**：`rules`(POST)、`rules`(GET)、`logs`、`stats`、`anomaly/detect`

**Risk 模块（7个端点）**：`profile`(GET)、`profile`(POST)、`check/entry`、`check/exit`、`check/concentration`、`check/drawdown`、`metrics`

**Report 模块（5个端点）**：`pnl`、`positions`、`trades`、`list`、`{report_id}/html`

**Signal 模块（12个端点）**：`score/{code}`、`score/batch`、`scan`、`rules`(GET)、`rules/{rule_id}`(GET)、`rules`(POST)、`rules/{rule_id}`(PUT)、`rules/{rule_id}`(DELETE)、`templates`、`history`、`stats`、`correlation`

**Admin 模块（3个端点）**：`reload-handlers`、`reload-handler/{subtype}`、`reload-status`

**Data Health 模块（16个端点）**：`metrics`、`alerts`、`lineage/{asset_id}`、`lineage/{asset_id}/impact`、`versions/{asset_id}`、`versions/{asset_id}/rollback`、`cache/stats`、`health`、`quality/coverage`、`quality/events`、`alert-rules`、`alert-rules/{rule_name}/enable`、`alert-rules/{rule_name}/disable`、`metrics/collect`、`dag/status`、`factor/compute`

**Meta 模块（4个端点）**：`health`、`event_bus/stats`、`event_bus/reset`、`info`

**WebSocket事件（7种）**：`factor_calc_progress`、`anomaly_detected`、`backtest_result`、`alert_triggered`、`price_update`、`realtime_quote`、`backtest_progress`

### 4.2 ⚠️ 需要新增创建（约5%）

**后端新增API**：

1. **大盘指数配置API**：
   - `GET /api/v1/market-data/indexes`（指数列表+实时行情）
   - 后端调用futu-api订阅大盘指数（`SH.000001`/`SZ.399001`/`SZ.399006`/`SH.000688`）
   - 定时拉取（每3秒）或WebSocket推送

**前端新增组件**：

1. **NotificationBar**（顶部通知滚动条）：WebSocket监听 + REST拉取历史
2. **QuotaIndicator**（K线额度显示）：调用 `GET /futu/quota`，定时刷新
3. **IndexesPanel**（大盘指数面板）：调用指数API，显示指数名+当前价+涨跌幅
4. **HealthDropdown**（健康下拉菜单）：聚合健康快照+告警
5. **LineagePanel**（数据血缘面板）：调用 `GET /data-health/lineage/{asset_id}`

### 4.3 🔧 需要修改（约0%）

**无需修改**：所有103个API端点已具备V5所需字段，不需要修改现有接口。

### 4.4 ❌ 待实现（可选，约5%）

1. **NewsPanel**（市场资讯面板）：需要新闻数据源接入（RSS或新闻API）
2. **Admin热更新UI**：Admin模块3个端点已有，但前端管理界面可选实现

---

## 五、前端升级关键点

### 5.1 K线面板统一架构

**设计理念**：分时和K线周期使用同一套组件，区别仅在于数据显示方式。

```
KLinePanel（统一组件）
├── TimeShareMode（分时模式）
│   ├── 数据源：GET /market-data/realtime/ticks
│   ├── 图表类型：线段图（AreaSeries）
│   └── 副图指标：MACD/KDJ（可选）
└── KLinePeriodMode（K线周期模式）
    ├── 数据源：GET /market-data/kline
    ├── 图表类型：蜡烛图（CandlestickSeries）
    └── 副图指标：MACD/KDJ/Volume等（19个指标）
```

**前端已有组件**：
- `KLineChartEngine.tsx`：K线面板引擎
- `KLineChartContainer.tsx`：K线面板容器
- `ChartTypeAdapter.ts`：图表类型适配器（支持6种图表类型）
- `IndicatorRegistry.ts`：技术指标注册表（19个指标）

**前端技术指标清单**（`frontend/src/domains/market-data/engine/indicators/`）：

| 指标 | 文件 | 类型 |
|------|------|------|
| MA | `ma.ts` | 趋势 |
| EMA | `ema.ts` | 趋势 |
| BOLL | `boll.ts` | 波动率 |
| VWAP | `vwap.ts` | 成交量 |
| ENE | `ene.ts` | 趋势 |
| EXPMA | `expma.ts` | 趋势 |
| SAR | `sar.ts` | 趋势 |
| MACD | `macd.ts` | 动量 |
| RSI | `rsi.ts` | 动量 |
| KDJ | `kdj.ts` | 动量 |
| ATR | `atr.ts` | 波动率 |
| OBV | `obv.ts` | 成交量 |
| WR | `wr.ts` | 动量 |
| CCI | `cci.ts` | 动量 |
| DMI | `dmi.ts` | 趋势 |
| BIAS | `bias.ts` | 动量 |
| TRIX | `trix.ts` | 趋势 |
| DMA | `dma.ts` | 趋势 |
| ROC | `roc.ts` | 动量 |

### 5.2 React Query 缓存策略

前端已有React Query缓存机制：

- `useKLineQuery.ts`：K线数据React Query hook
- 缓存策略：
  - 高级周期（周/月/季/年）：staleTime=5分钟，gcTime=60分钟
  - 日线：staleTime=2分钟，gcTime=30分钟
  - 分钟线：staleTime=30秒，gcTime=10分钟
- `keepPreviousData`：切股票时图表保留旧数据，避免闪烁

**注意**：`POST /kline/save` 是保存K线到SQLite缓存（后端），前端使用的是React Query缓存（内存）。

### 5.3 事件总线（Event Bus）

**事件总线（Event Bus）**：
- **定义**：进程内事件总线（v2.5 DDD event_bus）
- **用途**：解耦领域事件（如订单成交->触发风控检查）
- **实现**：`event_bus/bus.py`（单例模式 + 优先级 + 异步支持）
- **统计API**：`GET /api/v1/meta/event_bus/stats`（事件发布/处理次数、handler数量）
- **重置API**：`POST /api/v1/meta/event_bus/reset`（重置统计）

### 5.4 领域注册模式（Domain Registry Pattern）

V5前端采用领域注册模式组织8个领域面板：

- **注册表**：`frontend/src/domains/registry.ts`
- **模式**：每个领域面板通过注册表声明，统一生命周期管理
- **好处**：面板切换时懒加载，减少首屏渲染开销
- **8个领域**：market-data、factor、strategy、backtest、portfolio、monitor、report、risk

---

## 六、后端升级关键点

### 6.1 Futu-API 接入模式

**大盘指数订阅**：
```python
from futu import subscribe, get_stock_quote
subscribe(code_list=['SH.000001', 'SZ.399001', 'SZ.399006'], subtype=['QUOTE'])
ret, data = get_stock_quote(['SH.000001', 'SZ.399001', 'SZ.399006'])
```

**五档盘口订阅**：
```python
from futu import subscribe, get_order_book
subscribe(code_list=['SZ.000725'], subtype=['ORDER_BOOK'])
ret, data = get_order_book('SZ.000725')
```

**逐笔成交订阅**：
```python
from futu import subscribe, get_ticker
subscribe(code_list=['SZ.000725'], subtype=['TICKER'])
ret, data = get_ticker('SZ.000725')
```

**注意事项**：
- Futu订阅数量有上限，需管理订阅池
- K线额度有日限制，通过 `GET /futu/quota` 监控
- 实时行情额度同样有限制，通过 `GET /realtime/subscription` 查看

### 6.2 数据血缘系统

**数据血缘（Data Lineage）**：
- **定义**：数据依赖链追踪（K线 -> 因子 -> 策略 -> 回测）
- **用途**：溯源（这个因子用了哪些K线？）+ 影响分析（修改K线会影响哪些因子？）
- **实现**：`data_infrastructure/lineage/tracker.py`

**血缘API**：
- `GET /api/v1/data-health/lineage/{asset_id}`：查询血缘（溯源）
- `GET /api/v1/data-health/lineage/{asset_id}/impact`：影响分析

**asset_id格式**：
- K线：`kline:SZ.000725:K_DAY`
- 因子：`factor:SZ.000725:K_DAY:rsi_14`
- 策略：`strategy:ma_cross`
- 回测：`backtest:SZ.000725:K_DAY:ma_cross`

### 6.3 实时订阅架构

**实时行情订阅流程**：
1. 前端调用 `POST /market-data/realtime/subscribe` 订阅股票
2. 后端通过futu-api建立实时连接
3. 后端通过WebSocket推送 `realtime_quote` 和 `price_update` 事件
4. 前端监听WebSocket，实时更新盘口和行情
5. `POST /market-data/realtime/auto-subscribe-portfolio` 自动订阅持仓股

**订阅管理API**：
- `POST /realtime/subscribe`：订阅
- `POST /realtime/unsubscribe`：取消订阅
- `GET /realtime/subscription`：订阅状态+额度

---

## 七、前端技术栈API清单

### 7.1 Lightweight Charts 5.0 API

**核心API**：

| API | 功能 | 文档 |
|-----|------|------|
| `createChart(container, options)` | 创建图表实例 | [链接](https://tradingview.github.io/lightweight-charts/docs/api/interfaces/IChartApi.html) |
| `chart.addSeries(type, options)` | 添加数据系列 | [链接](https://tradingview.github.io/lightweight-charts/docs/api/interfaces/IChartApi.html#addseries) |
| `chart.remove()` | 销毁图表 | [链接](https://tradingview.github.io/lightweight-charts/docs/api/interfaces/IChartApi.html#remove) |
| `series.setData(data)` | 设置数据 | [链接](https://tradingview.github.io/lightweight-charts/docs/api/interfaces/ISeriesApi.html#setdata) |
| `series.update(data)` | 更新数据（实时） | [链接](https://tradingview.github.io/lightweight-charts/docs/api/interfaces/ISeriesApi.html#update) |

**图表类型**：

| 类型 | 接口 | 数据格式 |
|------|------|---------|
| 蜡烛图 | `CandlestickSeries` | `CandlestickData` |
| 线段图 | `LineSeries` | `LineData` |
| 面积图 | `AreaSeries` | `AreaData` |
| 条形图 | `BarSeries` | `BarData` |
| 直方图 | `HistogramSeries` | `HistogramData` |

**前端已有组件**：
- `ChartCore.ts`：封装 `createChart`
- `CandlestickAdapter.ts`：蜡烛图适配器
- `TimeShareAdapter.ts`：线段图适配器（分时）
- `ChartTypeAdapter.ts`：图表类型适配器（支持6种类型）

### 7.2 Chart.js 4 API

**核心API**：

| API | 功能 | 文档 |
|-----|------|------|
| `new Chart(ctx, config)` | 创建图表实例 | [链接](https://www.chartjs.org/docs/latest/api/classes/Chart.html) |
| `chart.update()` | 更新图表 | [链接](https://www.chartjs.org/docs/latest/api/classes/Chart.html#update) |
| `chart.destroy()` | 销毁图表 | [链接](https://www.chartjs.org/docs/latest/api/classes/Chart.html#destroy) |

**图表类型**：

| 类型 | 注册方式 |
|------|---------|
| 折线图 | `chart.line()` |
| 柱状图 | `chart.bar()` |
| 饼图 | `chart.pie()` |
| 散点图 | `chart.scatter()` |

**前端用途**：指标副图（MACD/KDJ/RSI等）使用Chart.js 4渲染，或使用Lightweight Charts的 `HistogramSeries`。

---

## 八、升级优先级总结（v6.0修正版）

### 🔴 高优先级（必须先完成）

1. **前端对接现有103个API**（绝大部分已存在，工作量主要在UI组件）：
   - 顶部通知滚动条（WebSocket 7种事件 + REST历史）
   - K线额度显示（`GET /futu/quota`）
   - 左侧栏-持仓（`GET /portfolio/positions`）
   - 盘口-五档盘口（`GET /realtime/orderbook/{code}`）✅ 已有
   - 盘口-分时成交（`GET /realtime/ticks`）✅ 已有（v5.0误判为需新增）
   - 右侧栏-血缘（`GET /data-health/lineage/{asset_id}`）
   - 8个领域面板对接全部API

2. **后端新增API**：
   - 大盘指数配置API（`GET /market-data/indexes`）

3. **Futu-API接入**：
   - 订阅大盘指数（`subscribe()` + `QUOTE`类型）
   - 订阅五档盘口（`SubType.ORDER_BOOK`）-- API已有，确保futu连接正常
   - 订阅逐笔成交（`SubType.TICKER`）-- API已有，确保futu连接正常

4. **前端新增组件**：
   - `NotificationBar`（顶部通知滚动条）
   - `QuotaIndicator`（K线额度显示）
   - `IndexesPanel`（大盘指数面板）
   - `HealthDropdown`（健康下拉菜单）
   - `LineagePanel`（数据血缘面板）

### 🟡 中优先级

1. **设置面板新增按钮**：
   - 清理K线缓存（`POST /market-data/kline/clear`）
   - 清空因子结果（`POST /factor/clear`）
   - 重算因子（`POST /factor/recalc`）
   - 清缓存+重拉K线（`POST /market-data/kline/refetch`）
   - 事件总线统计（`GET /meta/event_bus/stats`）
   - 重置事件总线（`POST /meta/event_bus/reset`）

2. **数据管理操作**：
   - 持仓同步（`POST /portfolio/statements/sync`）
   - 版本回滚（`POST /data-health/versions/{asset_id}/rollback`）

3. **Signal模块集成**：
   - 信号规则CRUD（`POST/GET/PUT/DELETE /signal/rules`）
   - 信号扫描（`POST /signal/scan`）
   - 因子相关性（`POST /signal/correlation`）
   - 信号模板（`GET /signal/templates`）

### 🟢 低优先级

1. **数据健康可视化**：
   - 数据血缘DAG图（`GET /data-health/lineage/{asset_id}`）
   - 影响分析（`GET /data-health/lineage/{asset_id}/impact`）
   - 缓存命中率（`GET /data-health/cache/stats`）
   - 质量覆盖率（`GET /data-health/quality/coverage`）
   - DAG引擎状态（`GET /data-health/dag/status`）

2. **市场资讯面板**：
   - NewsPanel（待实现，需要新闻数据源）

3. **Admin热更新UI**：
   - 热更新Handler按钮（`POST /admin/reload-handlers`）
   - Handler重载状态（`GET /admin/reload-status`）

---

## 九、升级对照快速参考表（8个领域面板全覆盖）

### 9.1 TopBar + 左侧栏 + 右侧栏

| V5 UI组件 | 现有API | 状态 | 前端组件 |
|-----------|---------|------|---------|
| 顶部通知滚动条 | WebSocket 7事件 + `GET /alert/logs` + `GET /signal/history` | ✅ 已有 | `NotificationBar`（新增） |
| 顶部K线额度 | `GET /market-data/futu/quota` | ✅ 已有 | `QuotaIndicator`（新增） |
| 健康下拉菜单 | `GET /data-health/health` + `GET /data-health/alerts` | ✅ 已有 | `HealthDropdown`（新增） |
| 左侧栏-大盘指数 | `GET /market-data/snapshot`（需指数配置） | ⚠️ 需新增指数API | `IndexesPanel`（新增） |
| 左侧栏-持仓 | `GET /portfolio/positions` | ✅ 已有 | `Sidebar`（已有） |
| 左侧栏-市场资讯 | 无 | ❌ 待实现 | `NewsPanel`（待定） |
| 右侧栏-设置 | localStorage | ✅ 已有 | `SettingsPanel`（已有） |
| 右侧栏-笔记 | localStorage | ✅ 已有 | `NotesPanel`（已有） |
| 右侧栏-血缘 | `GET /data-health/lineage/{asset_id}` | ✅ 已有 | `LineagePanel`（新增） |

### 9.2 K线主图区

| V5 UI组件 | 现有API | 状态 | 前端组件 |
|-----------|---------|------|---------|
| K线图表 | `GET /market-data/kline` | ✅ 已有 | `KLineChartEngine`（已有） |
| K线+因子 | `GET /market-data/kline/with_factors` | ✅ 已有 | `KLineChartEngine`（已有） |
| K线标记 | `GET /market-data/kline/{code}/markers` | ✅ 已有 | 标记图层（新增） |
| 技术指标 | 前端19个指标 | ✅ 已有 | `IndicatorRegistry`（已有） |

### 9.3 盘口区

| V5 UI组件 | 现有API | 状态 | 前端组件 |
|-----------|---------|------|---------|
| 五档盘口 | `GET /market-data/realtime/orderbook/{code}` | ✅ 已有 | `OrderBookPanel`（已有） |
| 分时成交 | `GET /market-data/realtime/ticks` | ✅ 已有 | `TradeListPanel`（新增） |
| 实时合成K线 | `GET /market-data/realtime/kline/{code}/{ktype}` | ✅ 已有 | 分时K线切换（已有） |

### 9.4 market-data 面板

| V5 UI组件 | 现有API | 状态 | 前端组件 |
|-----------|---------|------|---------|
| K线查询 | `GET /market-data/kline` | ✅ 已有 | 直接使用 |
| 统一拉线 | `GET /market-data/kline/unified` | ✅ 已有 | 直接使用 |
| 实时快照 | `GET /market-data/snapshot` | ✅ 已有 | 直接使用 |
| 股票搜索 | `GET /market-data/search` | ✅ 已有 | 直接使用 |
| 预拉取 | `POST /market-data/kline/fetch-tiered` | ✅ 已有 | 直接使用 |

### 9.5 factor 面板

| V5 UI组件 | 现有API | 状态 | 前端组件 |
|-----------|---------|------|---------|
| 因子列表 | `GET /factor/list` | ✅ 已有 | 直接使用 |
| 因子评价 | `POST /factor/evaluate` | ✅ 已有 | 直接使用 |
| Top-N因子 | `POST /factor/best` | ✅ 已有 | 直接使用 |
| 异步计算 | `POST /factor/calc-async` | ✅ 已有 | 直接使用+进度条 |
| 计算结果 | `GET /factor/results` | ✅ 已有 | 直接使用 |
| 清空/重算 | `POST /factor/clear` + `POST /factor/recalc` | ✅ 已有 | 设置面板按钮 |

### 9.6 strategy + backtest 面板

| V5 UI组件 | 现有API | 状态 | 前端组件 |
|-----------|---------|------|---------|
| 策略列表 | `GET /strategy/list` | ✅ 已有 | 直接使用 |
| 交易信号 | `POST /strategy/signals` | ✅ 已有 | 直接使用 |
| 策略回测 | `POST /strategy/backtest` | ✅ 已有 | 直接使用 |
| 运行回测 | `POST /backtest/run` | ✅ 已有 | 直接使用 |
| 多策略对比 | `POST /backtest/multi` | ✅ 已有 | 直接使用 |

### 9.7 portfolio 面板

| V5 UI组件 | 现有API | 状态 | 前端组件 |
|-----------|---------|------|---------|
| 提交订单 | `POST /portfolio/orders/submit` | ✅ 已有 | 直接使用 |
| 撮合执行 | `POST /portfolio/orders/execute` | ✅ 已有 | 直接使用 |
| 撤单 | `POST /portfolio/orders/cancel` | ✅ 已有 | 直接使用 |
| 订单列表 | `GET /portfolio/orders` | ✅ 已有 | 直接使用 |
| 成交记录 | `GET /portfolio/trades` | ✅ 已有 | 直接使用 |
| 持仓列表 | `GET /portfolio/positions` | ✅ 已有 | 直接使用 |
| 持仓快照 | `GET /portfolio/holdings/snapshot` | ✅ 已有 | 直接使用 |
| 对账单同步 | `POST /portfolio/statements/sync` | ✅ 已有 | 组合面板按钮 |

### 9.8 monitor + report + risk 面板

| V5 UI组件 | 现有API | 状态 | 前端组件 |
|-----------|---------|------|---------|
| 预警规则CRUD | `POST/GET /alert/rules` | ✅ 已有 | 直接使用 |
| 预警日志/统计 | `GET /alert/logs` + `GET /alert/stats` | ✅ 已有 | 直接使用 |
| 异常检测 | `POST /alert/anomaly/detect` | ✅ 已有 | 直接使用 |
| 信号规则CRUD | `POST/GET/PUT/DELETE /signal/rules` | ✅ 已有 | 直接使用 |
| 信号扫描 | `POST /signal/scan` | ✅ 已有 | 直接使用 |
| 盈亏报告 | `POST /report/pnl` | ✅ 已有 | 直接使用 |
| 持仓报告 | `POST /report/positions` | ✅ 已有 | 直接使用 |
| 交易报告 | `POST /report/trades` | ✅ 已有 | 直接使用 |
| 报告列表 | `GET /report/list` | ✅ 已有 | 直接使用 |
| HTML报告下载 | `GET /report/{report_id}/html` | ✅ 已有 | 直接使用 |
| 风险画像 | `GET /risk/profile` | ✅ 已有 | 直接使用 |
| 风控检查 | `POST /risk/check/*` (4个) | ✅ 已有 | 直接使用 |
| 风险指标 | `POST /risk/metrics` | ✅ 已有 | 直接使用 |

---

## 十、总结（v6.0修正统计）

### 10.1 现有API覆盖率

| 类型 | 端点数 | 覆盖率 | 说明 |
|------|--------|--------|------|
| ✅ 已有API | 103 | **~90%** | 全部103个端点均已存在 |
| ⚠️ 需要新增 | ~5 | **~5%** | 大盘指数配置API |
| 🔧 需要修改 | 0 | **~0%** | 所有API已有所需字段 |
| ❌ 待实现 | ~1 | **~5%** | 市场资讯面板（可选） |

### 10.2 关键风险

1. **Futu-API订阅限制**：
   - 订阅数量上限（需确认futu账户等级）
   - K线额度日限制（通过 `GET /futu/quota` 监控）
   - 实时行情额度限制（通过 `GET /realtime/subscription` 查看）

2. **WebSocket推送性能**：
   - 高频数据（逐笔成交、实时行情）推送可能阻塞
   - 需要限流或批量推送策略

3. **前端缓存策略**：
   - React Query缓存时间需要根据不同数据频率调优
   - 避免高频数据频繁请求后端

### 10.3 升级工作量估算

| 模块 | 工作量 | 优先级 |
|------|--------|--------|
| 前端对接103个现有API | 5-7天 | 🔴 高 |
| 前端新增5个组件 | 3-5天 | 🔴 高 |
| 后端新增指数API | 1-2天 | 🔴 高 |
| Futu-API接入验证 | 1-2天 | 🔴 高 |
| Signal模块前端集成 | 2-3天 | 🟡 中 |
| 设置/管理按钮 | 1-2天 | 🟡 中 |
| 数据健康可视化 | 2-3天 | 🟢 低 |
| 市场资讯面板 | 待定 | 🟢 低 |
| **总计** | **15-24天** | -- |

---

## 附录A：v5.0 -> v6.0 勘误表

> 以下为v5.0版本中的全部错误，v6.0已逐条修正。

| # | v5.0错误描述 | v6.0修正 |
|---|------------|---------|
| 1 | Factor模块：列出了独立的 `GET /ic_analysis/{factor}`、`GET /layered_backtest/{factor}`、`GET /decay_analysis/{factor}` 三个端点 | **这三个端点不存在**。IC分析、分层回测、衰减分析已折叠到 `POST /factor/evaluate` 中统一处理 |
| 2 | Strategy模块：列出了 `POST /run` 和 `GET /{strategy_id}/results` | **这两个端点不存在**。实际为 `POST /strategy/signals`（生成信号）+ `POST /strategy/backtest`（单策略回测） |
| 3 | Backtest模块：列出了 `GET /{backtest_id}/results` | **该端点不存在**。实际为 `POST /backtest/multi`（多策略对比回测） |
| 4 | Alert模块：列出了 `POST /create`、`POST /{alert_id}/toggle`、`DELETE /{alert_id}`、`GET /history` | **这四个端点全部不存在**。实际为 `POST /alert/rules`（创建）、`GET /alert/rules`（列表）、`GET /alert/logs`（日志）、`GET /alert/stats`（统计）、`POST /alert/anomaly/detect`（异常检测） |
| 5 | Risk模块：列出了 `GET /exposure`、`GET /limits`、`POST /limits`、`GET /alerts`、`GET /dashboard` | **这五个端点全部不存在**。实际为 `GET/POST /risk/profile`、`POST /risk/check/entry`、`POST /risk/check/exit`、`POST /risk/check/concentration`、`POST /risk/check/drawdown`、`POST /risk/metrics` |
| 6 | Report模块：列出了 `POST /generate`、`GET /{report_id}`、`DELETE /{report_id}`、`GET /templates` | **这四个端点全部不存在**。实际为 `POST /report/pnl`、`POST /report/positions`、`POST /report/trades`、`GET /report/list`、`GET /report/{report_id}/html` |
| 7 | Signal模块（12个端点）完全遗漏 | v6.0补充了完整的12个Signal端点（signals.py） |
| 8 | Admin模块（3个端点）完全遗漏 | v6.0补充了完整的3个Admin端点（admin.py） |
| 9 | Prefetch模块（3个端点）完全遗漏 | v6.0补充了完整的3个Prefetch端点（prefetch.py） |
| 10 | Data Health仅列出7个端点，遗漏9个Phase 3b.2扩展端点 | v6.0补充了完整的16个Data Health端点 |
| 11 | Market Data遗漏11个端点（snapshot、snapshot-fallback、search、subscribe、unsubscribe、subscription、ticks、realtime-kline、auto-subscribe、refetch、fetch） | v6.0补充了完整的24个Market Data端点（分4个子模块） |
| 12 | 盘口-分时成交：v5.0声称"需要新增API" | **错误**。`GET /market-data/realtime/ticks` 已存在于 realtime.py:68 |
| 13 | 顶部通知：v5.0仅提到WebSocket广播器 | 修正：数据源为WebSocket广播器 + `GET /alert/logs` + `GET /signal/history`（REST补充历史） |
| 14 | v5.0声称覆盖率约85% | 修正：实际覆盖率约**90%**（103个端点已全部存在，仅需新增指数配置API） |
| 15 | v5.0统计端点总数不明确 | 修正：共**103个REST端点** + **7种WebSocket事件**，分布在15个代码文件中 |

---

**文档版本**：v6.0（根据实际代码逐文件核对，全面修正v5.0错误并补充遗漏模块）
**最后更新**：2026-06-25
**作者**：AI Assistant（根据实际代码核对）
