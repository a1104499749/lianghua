# 数据流分析文档

## 一、系统整体数据流架构

```
┌──────────────────────────────────────────────────────────────────────┐
│                         前端 (浏览器)                                 │
│  ┌─────────────┐  ┌─────────────┐  ┌──────────────┐                 │
│  │  KLineManager│  │ FactorManager│  │ StatsManager │  ...           │
│  │  (kline.js)  │  │(factor.js)  │  │ (stats.js)   │                 │
│  └──────┬───────┘  └──────┬──────┘  └──────┬───────┘                 │
│         │                 │                │                          │
│         └────────────┬────┴────────────────┘                          │
│                      │ HTTP fetch() / WebSocket                       │
└──────────────────────┼───────────────────────────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────────────────────────┐
│                    Flask 后端 (web/app.py)                            │
│  ┌──────────────────────────────────────────────────────────────┐    │
│  │                    API 路由层 (Blueprint)                     │    │
│  │  /api/kline/<code>          → K线数据                        │    │
│  │  /api/indicator/<code>      → 技术指标                       │    │
│  │  /api/factors/*             → 因子分析                       │    │
│  │  /api/backtest/<code>       → 回测                           │    │
│  │  /api/alerts/*              → 预警                           │    │
│  │  /api/stats/*               → 统计分析                       │    │
│  │  /api/risk/*                → 风控配置                       │    │
│  │  /api/fetch_all             → 一键获取数据                   │    │
│  │  /api/capital_flow/<code>   → 资金流                         │    │
│  └──────────────────────┬───────────────────────────────────────┘    │
│                         │                                            │
│           ┌─────────────┴──────────────┐                             │
│           ▼                            ▼                              │
│  ┌─────────────────┐         ┌──────────────────┐                    │
│  │  DataCache       │         │  FutuClient       │                   │
│  │ (data_cache.py)  │         │ (futu_client.py)  │                   │
│  │ SQLite 缓存层    │         │ 富途 OpenD API    │                   │
│  └────────┬────────┘         └────────┬─────────┘                    │
│           │                           │                               │
└───────────┼───────────────────────────┼──────────────────────────────┘
            │                           │
            ▼                           ▼
   ┌─────────────────┐        ┌──────────────────┐
   │ data/            │        │ 富途 OpenD 服务   │
   │ quant_cache.db   │        │ (本地 127.0.0.1   │
   │ (SQLite 文件)    │        │  端口 11111)       │
   └─────────────────┘        └──────────────────┘
```

---

## 二、前端如何获取数据

### 2.1 数据获取方式

前端通过 **两种方式** 获取数据：

| 方式 | 用途 | 触发场景 |
|------|------|----------|
| **HTTP REST API** (`fetch()`) | 请求式获取 | 用户切换股票、切换周期、点击按钮 |
| **WebSocket** (`ws`) | 推送式获取 | 进度更新、回测结果、预警通知、异常检测 |

### 2.2 核心 API 端点清单

| API 路由 | 方法 | 功能 | 响应格式 |
|----------|------|------|----------|
| `/api/kline/<code>` | GET | 获取K线数据 | `{code, type, data: [...], source}` |
| `/api/kline/<code>/with_ma` | GET | 获取带均线的K线 | `{code, type, ma_type, periods, data}` |
| `/api/indicator/<code>` | GET | 获取技术指标 | `{indicators: {MA: {...}, MACD: {...}}}` |
| `/api/factors/list` | GET | 获取因子列表 | `{factors: [...]}` |
| `/api/factors/calculate` | POST | 计算因子值 | `{factor, data: [...]}` |
| `/api/factors/ic_analysis` | POST | IC分析 | `{ic_series, ic_mean, ic_ir}` |
| `/api/factors/pick_stocks` | POST | 多因子选股 | `{scores, top_stocks}` |
| `/api/backtest/<code>` | GET | 运行回测 | `{strategy, trades, metrics}` |
| `/api/fetch_all` | POST | 一键获取所有数据 | `{code, message, total}` |
| `/api/fetch_status` | GET | 数据获取进度 | `{running, progress, total}` |
| `/api/capital_flow/<code>` | GET | 资金流数据 | `{code, data: [...], source}` |
| `/api/anomaly/<code>` | GET | 异常检测 | `{anomalies: [...]}` |
| `/api/alerts/*` | GET/POST | 预警规则管理 | 规则列表/操作结果 |
| `/api/risk/*` | GET/POST | 风控配置 | 配置/预设方案 |
| `/api/stats/*` | GET | 统计分析 | 统计结果 |

### 2.3 典型数据获取流程

**流程1：用户点击股票 → 加载K线数据**

```
用户点击 "SH.601138 工业富联"
    │
    ▼
AppState.currentStock = "SH.601138"
    │
    ▼
KLineManager.loadKlineData("SH.601138", "day")
    │
    ▼
fetch("/api/kline/SH.601138?type=day&start=2025-06-09&end=2026-06-09")
    │
    ▼
后端处理（详见第三节）
    │
    ▼
返回 JSON: {code: "SH.601138", type: "day", data: [{time_key, open, high, low, close, volume, ...}, ...]}
    │
    ▼
KLineManager.klineData = data
    │
    ▼
KLineManager.updateChart()  → 渲染 TradingView K线图
    │
    ▼
IndicatorManager.loadIndicators()  → 叠加技术指标
    │
    ▼
fetch("/api/indicator/SH.601138?type=day&indicators=MA,MACD,RSI&params=MA:5,10,20,60;MACD:12,26,9")
    │
    ▼
返回指标数据 → 在K线图上叠加渲染
```

**流程2：一键获取所有数据**

```
用户点击 "一键获取数据" 按钮
    │
    ▼
OneClickOps.fetchAllData()
    │
    ▼
fetch("/api/fetch_all", {method: "POST", body: {kline_types: ["K_DAY"]}})
    │
    ▼
后端启动后台线程，遍历 STOCK_CODES 列表
    │
    ▼
每只股票 → FutuClient.get_history_kline() → DataCache.save_kline()
    │
    ▼
WebSocket 推送进度: {type: "progress", task_id: "data_fetch", progress: 50, ...}
    │
    ▼
前端 handleProgress() 更新进度条 UI
```

### 2.4 前端工具函数 `Utils.apiRequest`

所有 HTTP 请求通过统一的工具函数发送：

```javascript
// web/static/js/app.js
async apiRequest(url, options = {}) {
    const response = await fetch(url, {
        headers: { 'Content-Type': 'application/json' },
        ...options
    });
    return await response.json();
}
```

---

## 三、前端获取到的数据保存在哪里

### 3.1 前端数据存储方式

**前端没有使用 `localStorage`、`sessionStorage` 或 `IndexedDB`。**

所有数据保存在 **JavaScript 内存变量** 中，具体位置：

| 模块 | 变量名 | 存储内容 | 生命周期 |
|------|--------|----------|----------|
| `KLineManager` | `this.klineData` | 当前股票的K线数据数组 | 切换股票时更新 |
| `KLineManager` | `this.overlayStocks` | 叠加股票的数据 | 手动添加/移除 |
| `AppState` | `indicators` | 当前激活的指标列表 | 全局持久 |
| `AppState` | `indicatorParams` | 指标参数配置 | 全局持久 |
| `AppState` | `currentStock` | 当前选中股票代码 | 切换时更新 |
| `AppState` | `currentPeriod` | 当前K线周期 | 切换时更新 |
| `FactorManager` (factor.js) | 内部状态 | 因子分析结果 | 页面切换时清空 |
| `StatsManager` (stats.js) | 内部状态 | 统计分析结果 | 页面切换时清空 |

### 3.2 数据生命周期

```
┌─────────────────────────────────────────────────┐
│              前端 JavaScript 内存                │
│                                                 │
│  AppState.currentStock ──持久──→ 全局状态        │
│  AppState.indicators   ──持久──→ 全局状态        │
│                                                 │
│  KLineManager.klineData ──临时──→ 切换股票时覆盖  │
│  因子分析结果            ──临时──→ 切换Tab时清空   │
│  统计分析结果            ──临时──→ 切换Tab时清空   │
│  回测结果                ──临时──→ 刷新时丢失      │
│                                                 │
└─────────────────────────────────────────────────┘

刷新页面 → 所有临时数据丢失 → 重新从API获取
```

### 3.3 后端数据存储（持久化）

所有数据的 **持久化存储** 在后端 SQLite 数据库中：

```
data/quant_cache.db
├── kline_cache          ← K线数据缓存（核心表）
├── capital_flow_cache   ← 资金流数据缓存
├── plate_cache          ← 板块信息缓存
├── plate_stock_list     ← 板块成分股列表
├── industry_analysis_cache ← 行业分析缓存
├── anomaly_events       ← 异常事件记录
├── backtest_results     ← 回测结果
├── alert_rules          ← 预警规则
├── alert_logs           ← 预警触发日志
├── stat_results         ← 统计分析结果
├── stat_annotations     ← 统计标注
└── fetch_log            ← 数据获取记录
```

---

## 四、SQL没有数据时，前端请求数据的处理流程

这是系统设计中最关键的 **"缓存穿透"处理机制**。

### 4.1 核心策略：Cache-Aside（旁路缓存）模式

```
前端请求数据
    │
    ▼
┌──────────────────────────────────────────┐
│ 后端 API 处理                             │
│                                          │
│  1. 查 SQLite 缓存                       │
│     ├── 有数据 → 直接返回 (source: "cache")│
│     └── 无数据 ↓                          │
│                                          │
│  2. 调用 Futu OpenD API 获取实时数据      │
│     ├── 成功 → 写入缓存 → 返回 (source: "api") │
│     └── 失败 ↓                            │
│                                          │
│  3. 返回空数据 + 错误信息                 │
│     {data: [], error: "No data available"}│
└──────────────────────────────────────────┘
```

### 4.2 具体代码实现

**K线数据获取** (`/api/kline/<code>`)：

```python
# web/app.py 第136-168行
@app.route('/api/kline/<code>')
def api_kline(code):
    # 1. 先查缓存
    cache = get_cache()
    cached = cache.get_cached_kline(code, ktype, start, end)

    if not cached.empty:
        # 缓存命中 → 直接返回
        data = cached.to_dict('records')
        return jsonify({"code": code, "data": data, "source": "cache"})

    # 2. 缓存未命中 → 从 Futu API 获取
    try:
        client = get_client()
        ok, df = client.get_history_kline(code, start=start, end=end, ktype=ktype)
        if ok and not df.empty:
            cache.save_kline(code, ktype, df)  # 写入缓存
            data = df.to_dict('records')
            return jsonify({"code": code, "data": data, "source": "api"})
    except Exception as e:
        logger.error(f"Fetch kline error: {e}")

    # 3. 都失败 → 返回空数据
    return jsonify({"code": code, "data": [], "error": "No data available"})
```

**资金流数据获取** (`/api/capital_flow/<code>`)：

```python
# web/app.py 第479-500行
@app.route('/api/capital_flow/<code>')
def api_capital_flow(code):
    cache = get_cache()
    cached = cache.get_cached_capital_flow(code, period, start, end)

    if not cached.empty:
        return jsonify({"code": code, "data": cached.to_dict('records'), "source": "cache"})

    try:
        client = get_client()
        ok, df = client.get_capital_flow(code, period_type=period, start=start, end=end)
        if ok and not df.empty:
            cache.save_capital_flow(code, period, df)
            return jsonify({"code": code, "data": df.to_dict('records'), "source": "api"})
    except Exception as e:
        return jsonify({"error": str(e)})
```

### 4.3 不同场景的处理方式

| 场景 | 后端行为 | 前端表现 |
|------|----------|----------|
| **缓存有数据** | 直接从SQLite返回，`source: "cache"` | 正常渲染图表 |
| **缓存无数据，Futu API成功** | 从API获取 → 写入缓存 → 返回，`source: "api"` | 正常渲染（首次加载稍慢） |
| **缓存无数据，Futu API失败** | 返回 `{data: [], error: "No data available"}` | 显示空图表 + Toast错误提示 |
| **Futu OpenD 未启动** | 抛出连接异常 | 显示错误信息 |

### 4.4 技术指标和因子的处理

技术指标和因子计算 **不直接请求外部数据**，而是基于已缓存的K线数据进行计算：

```python
# web/api/indicators.py
@indicator_bp.route('/api/indicator/<code>')
def get_indicators(code):
    cache = get_cache()
    df = cache.get_cached_kline(code, ktype, start, end)

    if df.empty:
        return jsonify({"error": "No kline data available. Please fetch data first."})

    # 基于缓存数据计算指标
    indicators = calculate_indicators(df, indicators_str, params_str)
    return jsonify({"indicators": indicators})
```

### 4.5 回测的处理

回测同样依赖缓存数据，**不会自动触发数据获取**：

```python
# web/app.py 第264-273行
df = cache.get_cached_kline(code, ktype, start, end)

if df.empty:
    broadcast_progress({
        "task_id": "backtest",
        "progress": 0,
        "detail": "无数据，请先获取K线数据",
        "status": "error"
    })
    return jsonify({"error": "No data. Please fetch kline data first."})
```

---

## 五、数据流向总结图

```
┌─────────────────────────────────────────────────────────────────────┐
│                        完整数据流向                                  │
│                                                                     │
│  富途 OpenD ──→ FutuClient ──→ DataCache (SQLite) ──→ Flask API    │
│  (外部数据源)    (数据获取层)    (持久化缓存层)         (服务层)      │
│                                                                     │
│                        ┌─────────────────────────────┐              │
│                        │         Flask API           │              │
│                        │  ┌───────────────────────┐  │              │
│                        │  │ 1. 查缓存             │  │              │
│                        │  │ 2. 缓存无 → 调外部API │  │              │
│                        │  │ 3. 写缓存             │  │              │
│                        │  │ 4. 返回JSON           │  │              │
│                        │  └───────────────────────┘  │              │
│                        └──────────────┬──────────────┘              │
│                                       │                             │
│                    ┌──────────────────┼──────────────────┐          │
│                    │ HTTP JSON       │ WebSocket         │          │
│                    ▼                 ▼                   │          │
│            ┌──────────────┐  ┌──────────────┐           │          │
│            │ K线/指标/因子 │  │ 进度/预警/   │           │          │
│            │ (请求-响应)   │  │ 异常/回测结果│           │          │
│            └──────┬───────┘  │ (服务端推送) │           │          │
│                   │          └──────┬───────┘           │          │
│                   ▼                 ▼                   │          │
│            ┌──────────────────────────────┐             │          │
│            │     前端 JavaScript 内存      │             │          │
│            │  KLineManager.klineData      │             │          │
│            │  AppState.indicators         │             │          │
│            │  各模块内部状态               │             │          │
│            └──────────────────────────────┘             │          │
│                         │                               │          │
│                         ▼                               │          │
│            ┌──────────────────────────────┐             │          │
│            │     TradingView / Chart.js   │             │          │
│            │     (图表渲染层)              │             │          │
│            └──────────────────────────────┘             │          │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 六、关键设计特点

### 6.1 三层缓存架构

```
L1: 前端内存 (JavaScript变量)     ← 最快，但页面刷新丢失
L2: 后端SQLite (quant_cache.db)   ← 持久化，跨会话保留
L3: 富途 OpenD API                ← 外部数据源，需要网络
```

### 6.2 数据一致性

- **写入策略**：`INSERT OR REPLACE`（SQLite upsert），确保幂等性
- **增量更新**：`get_last_cached_time()` 支持只获取新数据
- **缓存失效**：无自动TTL，数据长期有效，手动触发刷新

### 6.3 错误处理

- **Futu OpenD 未启动**：`FutuClient._get_ctx()` 抛出连接异常，API返回错误JSON
- **网络超时**：异常被捕获，返回空数据 + 错误信息
- **数据为空**：返回 `{data: []}`，前端渲染空图表

### 6.4 并发安全

- **SQLite**：单连接 + 文件锁（SQLite自身机制）
- **WebSocket**：`_ws_lock` 保护客户端集合
- **后台任务**：`threading.Thread` + `_task_status` 状态管理

---

## 七、已知问题与改进建议

| 问题 | 影响 | 建议改进 |
|------|------|----------|
| 前端无本地缓存 | 每次刷新页面都重新请求 | 可加 `localStorage` 缓存K线数据 |
| 回测不自动获取数据 | 新股票需先手动获取数据 | 可在回测API中增加自动获取逻辑 |
| 无缓存TTL | 过期数据可能被使用 | 可在 `fetch_log` 中记录时间，超过阈值自动刷新 |
| FutuClient 单例 | 并发请求可能阻塞 | 可引入连接池或异步请求 |
| 指标/因子不缓存计算结果 | 重复计算浪费资源 | 可将计算结果存入 `stat_results` 表 |
