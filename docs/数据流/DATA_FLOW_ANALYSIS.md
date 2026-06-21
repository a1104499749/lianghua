# 数据流分析文档 (Data Flow Analysis)

> 最后更新: 2026-06-12 — 反映 React + TypeScript 前端 + Flask Python 后端的完整数据流。

## 一、系统整体数据流架构

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        前端 React + TypeScript (port 3000)               │
│                                                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌────────────┐  │
│  │ KLineView    │  │DataFetchPanel│  │ useIndicator │  │ useStocks  │  │
│  │ (K线图表)    │  │(数据拉取面板)│  │ Calculation  │  │ (股票列表) │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └─────┬──────┘  │
│         │                 │                 │                 │          │
│  ┌──────┴─────────────────┴─────────────────┴─────────────────┴──────┐  │
│  │                React Query (@tanstack/react-query)                │  │
│  │              queryKey: ['kline', code, period]                    │  │
│  │              staleTime: 60s / refetchOnWindowFocus: false         │  │
│  └─────────────────────────────┬─────────────────────────────────────┘  │
│                                │                                        │
│  ┌─────────────────────────────┴─────────────────────────────────────┐  │
│  │  Services Layer (klineService.ts / apiClient.ts / wsService.ts)   │  │
│  │  HTTP GET/POST + WebSocket (flask_sock)                           │  │
│  └─────────────────────────────┬─────────────────────────────────────┘  │
│                                │                                        │
│  ┌─────────────────────────────┴─────────────────────────────────────┐  │
│  │  Zustand Stores (useStockStore / useAppStore / useNoteStore)      │  │
│  │  currentStock, currentPeriod, progress, crosshairData             │  │
│  └───────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────┼──────────────────────────────────────┘
                                   │ HTTP / WebSocket
                                   ▼
┌──────────────────────────────────────────────────────────────────────────┐
│                     Flask 后端 (port 5023)                                │
│  ┌────────────────────────────────────────────────────────────────────┐  │
│  │  app.py — 核心路由                                                 │  │
│  │    /api/kline/<code>          K线数据（返回全部缓存或指定范围）     │  │
│  │    /api/kline/<code>/with_ma  带均线的K线                          │  │
│  │    /api/stocks                股票列表                             │  │
│  │    /api/backtest/<code>       回测                                 │  │
│  │    /api/anomaly/<code>        异常检测                             │  │
│  │                                                                    │  │
│  │  web/api/data_ops.py — 数据操作蓝图                                │  │
│  │    POST /api/fetch_stock      单股票智能获取（缺口检测+分页）      │  │
│  │    POST /api/fetch_all        一键获取所有股票（后台线程+WS进度）  │  │
│  │    GET  /api/fetch_status     获取进度状态                         │  │
│  │    POST /api/fetch_cancel     取消正在运行的获取任务               │  │
│  │    GET  /api/data_coverage    数据覆盖度查询                       │  │
│  │    GET  /api/search_stocks    搜索股票                             │  │
│  │                                                                    │  │
│  │  web/api/indicators.py — 技术指标蓝图                              │  │
│  │  web/api/alerts.py     — 预警规则蓝图                              │  │
│  │  web/api/stats.py      — 统计分析蓝图                              │  │
│  │  web/api/risk.py       — 风控配置蓝图                              │  │
│  │  web/api/factors.py    — 因子分析蓝图                              │  │
│  │  web/api/trade_records.py — 交易记录蓝图                           │  │
│  │  web/api/finance.py    — 财务报表蓝图                              │  │
│  └───────────────────────┬────────────────────────────────────────────┘  │
│                          │                                               │
│            ┌─────────────┴──────────────┐                                │
│            ▼                            ▼                                │
│  ┌─────────────────┐         ┌──────────────────┐                       │
│  │  DataCache       │         │  FutuClient       │                      │
│  │ (data_cache.py)  │         │ (futu_client.py)  │                      │
│  │ SQLite 缓存层    │         │ 富途 OpenD 封装   │                      │
│  │ 17张表           │         │ 连接管理/限流/分页│                      │
│  └────────┬────────┘         └────────┬─────────┘                       │
│           │                           │                                  │
└───────────┼───────────────────────────┼──────────────────────────────────┘
            │                           │
            ▼                           ▼
   ┌─────────────────┐        ┌──────────────────┐
   │ data/            │        │ 富途 OpenD 网关   │
   │ quant_cache.db   │        │ 127.0.0.1:11111  │
   │ (SQLite 文件)    │        │ (本地常驻进程)    │
   └─────────────────┘        └──────────────────┘
```

---

## 二、前端数据获取流程

### 2.1 技术栈

| 层 | 技术 | 职责 |
|---|---|---|
| **状态管理** | Zustand (`useStockStore`, `useAppStore`) | 全局状态：当前股票、周期、WS进度 |
| **数据请求** | React Query (`@tanstack/react-query`) | 缓存、自动重试、staleTime管理 |
| **HTTP 客户端** | axios (`apiClient.ts`) | 统一的请求发送、拦截器 |
| **WebSocket** | `wsService.ts` + `useWebSocket.ts` | 实时进度、预警、回测结果推送 |
| **类型定义** | TypeScript (`types/kline.ts`, `types/common.ts`) | KLinePeriod, KLineDataPoint 等 |

### 2.2 K线数据获取 — 核心流程

```
用户选择股票/周期 → useStockStore 更新 currentStock + currentPeriod
    │
    ▼
KLineView.tsx useQuery 触发
    queryKey: ['kline', currentStock, currentPeriod]
    queryFn:  klineService.getKLine(code, { type: period })
    │
    ▼
klineService.getKLine()
    → apiClient.get(`/api/kline/${code}`, { params: { type: 'day' } })
    → axios 序列化参数为 URL query: /api/kline/SH.601138?type=day
    │
    ▼
后端 /api/kline/<code> (app.py)
    1. kline_type = request.args.get('type', 'day')     → 'day'
    2. start = request.args.get('start')                → None (无日期参数)
    3. end   = request.args.get('end')                  → None
    4. ktype = kl_map.get(kline_type, 'K_DAY')          → 'K_DAY'
    5. cache.get_cached_kline(code, ktype, None, None)  → 全部缓存数据
    6. _normalize_kline_records(data, ktype)            → 标准化时间格式
    7. return { code, type, data: [...], source: 'cache' }
    │
    ▼
前端接收 JSON
    → klineService 解包: apiRes.data (KLineDataPoint[])
    → React Query 缓存结果 (staleTime: 60s)
    │
    ▼
KLineView 渲染
    → klineData 传入 KLineChart 组件
    → useIndicatorCalculation(klineData) 计算叠加指标/独立指标
    → KLineChart 内部通过 adapter 转换为 TradingView Lightweight Charts 格式
    → chart.timeScale().fitContent() 自适应视口
```

### 2.3 一键拉取数据 — 完整流程

```
用户在 DataFetchPanel 选择周期 + 日期范围 → 点击"一键拉取数据"
    │
    ▼
DataFetchPanel.handleFetch()
    → klineService.fetchStockWithOptions({
        code, klineTypes: ['K_DAY', 'K_1M', ...],
        start: '2023-06-12', end: '2026-06-12', force: false
      })
    → POST /api/fetch_stock
    │
    ▼
后端 data_ops.py fetch_single_stock()
    │
    ├── 检查 Futu API 额度 (get_history_kl_quota)
    │
    ├── 遍历 kline_types:
    │   │
    │   ├── 智能模式 (force=false):
    │   │   ├── cache.find_data_gaps() — 检测数据库缺口
    │   │   ├── 仅拉取缺失时间段
    │   │   └── 对每个 gap: client.get_history_kline(gap_start, gap_end, ktype)
    │   │
    │   └── 强制模式 (force=true):
    │       └── client.get_history_kline(start, end, ktype) — 全量拉取
    │
    ├── FutuClient.get_history_kline() 内部:
    │   ├── 构建安全的 kl_map (getattr 兼容不同 SDK 版本)
    │   ├── 分页循环 (max_pages=50 安全限制):
    │   │   └── ctx.request_history_kline(code, page_req_key=...)
    │   └── pd.concat(all_data) 合并所有页
    │
    ├── cache.save_kline(code, ktype, df) — INSERT OR REPLACE 写入 SQLite
    ├── cache.log_fetch(code, ktype, count) — 记录获取日志
    │
    ├── 每个 ktype 完成后 WebSocket 推送进度:
    │   { type: "progress", task_id: "fetch_single",
    │     progress: 50, current: 1, total: 2,
    │     detail: "正在获取 XX 的 日线 数据（分钟数据量大，请耐心等待）..." }
    │
    └── 返回 { code: 0, data: { "K_DAY": { count: 582, status: "success" }, ... } }
    │
    ▼
DataFetchPanel 收到响应
    ├── setResults(result.data) — 显示每个周期的数据条数
    ├── setStatus('success') — 显示绿色成功提示
    └── queryClient.invalidateQueries({ queryKey: ['kline', currentStock] })
        → 使 React Query 缓存失效
        → KLineView 的 useQuery 自动重新请求 /api/kline/<code>
        → 图表刷新显示最新数据
```

### 2.4 WebSocket 进度推送

```
后端 → flask_sock → WebSocket → wsService.ts → useWebSocket.ts → useAppStore
    │
    ├── progress 类型 → setProgress() → progressPercent / progressMessage
    │   ├── DataFetchPanel 内联进度条 (LinearProgress)
    │   └── WebSocketProgress 全局底部进度条
    │
    ├── anomaly 类型 → 异常事件通知
    ├── backtest_result 类型 → 回测结果推送
    └── alert 类型 → 预警触发通知
```

### 2.5 K线周期类型 (KLinePeriod)

前端支持 13 种 K 线周期，与后端 `kl_map` 完全对齐:

| KLinePeriod | 后端 ktype | 显示标签 | PeriodSelector | DataFetchPanel |
|---|---|---|---|---|
| `'1m'` | `K_1M` | 1分 | Yes | Yes |
| `'3m'` | `K_3M` | 3分 | Yes | Yes |
| `'5m'` | `K_5M` | 5分 | Yes | Yes |
| `'10m'` | `K_10M` | 10分 | Yes | Yes |
| `'15m'` | `K_15M` | 15分 | Yes | Yes |
| `'30m'` | `K_30M` | 30分 | Yes | Yes |
| `'60m'` | `K_60M` | 60分 | Yes | Yes |
| `'120m'` | `K_120M` | 120分 | Yes | Yes |
| `'day'` | `K_DAY` | 日线 | Yes | Yes |
| `'week'` | `K_WEEK` | 周线 | Yes | Yes |
| `'month'` | `K_MON` | 月线 | Yes | Yes |
| `'quarter'` | `K_QUARTER` | 季线 | Yes | Yes |
| `'year'` | `K_YEAR` | 年线 | Yes | Yes |

---

## 三、后端数据流详解

### 3.1 `/api/kline/<code>` — K线数据读取

```python
# web/app.py
@app.route('/api/kline/<code>')
def api_kline(code):
    kline_type = request.args.get('type', 'day')
    start = request.args.get('start') or request.args.get('start_date')  # 兼容两种参数名
    end   = request.args.get('end')   or request.args.get('end_date')

    ktype = kl_map.get(kline_type, "K_DAY")  # 13种完整映射

    # 1. 查缓存 — 无日期参数时返回全部数据
    cached = cache.get_cached_kline(code, ktype, start, end)  # None = 不过滤

    if not cached.empty:
        data = _normalize_kline_records(cached.to_dict('records'), ktype)
        return { code, type, data, source: "cache" }

    # 2. 缓存未命中 → 调 Futu API
    ok, df = client.get_history_kline(code, start=start, end=end, ktype=ktype)
    if ok:
        cache.save_kline(code, ktype, df)
        return { code, type, data, source: "api" }

    # 3. 都没有 → 返回空
    return { code, type, data: [], error: "No data available" }
```

**关键行为**: 当前端不传 `start`/`end` 参数时（默认行为），后端返回 SQLite 中该股票的**全部**缓存数据，不做任何日期截断。

### 3.2 `POST /api/fetch_stock` — 单股票智能获取

```python
# web/api/data_ops.py
def fetch_single_stock():
    code = data['code']                     # "SH.601138"
    kline_types = data['kline_types']       # ["K_DAY", "K_1M", ...]
    start = data.get('start', '1年前')      # "2023-06-12"
    end = data.get('end', '今天')           # "2026-06-12"
    force = data.get('force', False)

    for ktype in kline_types:
        if not force:
            # 智能模式: 检测数据库缺口，只拉取缺失部分
            gaps = cache.find_data_gaps(code, ktype, start, end)
            for gap_start, gap_end in gaps:
                ok, df = client.get_history_kline(code, start=gap_start, end=gap_end, ktype=ktype)
                cache.save_kline(code, ktype, df)
        else:
            # 强制模式: 全量拉取（INSERT OR REPLACE 覆盖旧数据）
            ok, df = client.get_history_kline(code, start=start, end=end, ktype=ktype)
            cache.save_kline(code, ktype, df)
```

### 3.3 FutuClient 分页机制

```python
# core/futu_client.py
def get_history_kline(self, code, start, end, ktype, max_count=1000):
    # 安全构建 kl_map — 兼容不同 Futu SDK 版本
    _kl_candidates = ["K_1M", "K_3M", "K_5M", ..., "K_YEAR"]
    kl_map = {k: getattr(KLType, k) for k in _kl_candidates if hasattr(KLType, k)}

    all_data = []
    page_req_key = None
    max_pages = 50  # 安全限制，防止无限分页

    while page_count < max_pages:
        ret, data, page_req_key = ctx.request_history_kline(
            code, start, end, ktype, max_count, page_req_key
        )
        all_data.append(data)
        if not page_req_key:
            break

    return pd.concat(all_data)  # 合并所有页
```

**数据量估算**:
- 1分钟 K线，3年 ≈ 175,000 条 → 约175次分页请求 → 可能需要3-5分钟
- 日线，3年 ≈ 750 条 → 1次请求 → 约1秒
- 后端在拉取分钟数据时会推送提示 "分钟数据量大，请耐心等待"

### 3.4 时间格式标准化

```python
# web/app.py
def _normalize_kline_records(records, kline_type):
    """
    日线/周线/月线: time_key = "YYYY-MM-DD" (截断时间部分)
    分钟线:         time_key = "YYYY-MM-DDTHH:MM:SS" (ISO格式，TradingView v5要求)
    """
```

---

## 四、SQLite 缓存层

### 4.1 数据库结构

```
data/quant_cache.db (17张表)

核心数据表:
├── kline_cache          — K线数据缓存（UNIQUE: code+kline_type+time_key）
├── capital_flow_cache   — 资金流数据
├── plate_cache          — 板块信息
├── plate_stock_list     — 板块成分股

分析结果表:
├── backtest_results     — 回测结果
├── anomaly_events       — 异常事件
├── stat_results         — 统计分析结果
├── stat_annotations     — 统计标注
├── factor_results       — 因子计算结果（支持过期时间）
├── industry_analysis_cache — 行业分析缓存

预警系统表:
├── alert_rules          — 预警规则
├── alert_logs           — 预警触发日志

交易与财务表:
├── trade_records        — 交易记录（从PDF导入）
├── holding_records      — 持仓记录
├── financial_income     — 利润表
├── financial_balance    — 资产负债表
├── financial_cashflow   — 现金流量表
├── company_profile      — 公司概况

运维表:
└── fetch_log            — 数据获取日志
```

### 4.2 缓存策略

| 特性 | 实现 |
|---|---|
| **写入策略** | `INSERT OR REPLACE` (SQLite upsert)，幂等 |
| **缺口检测** | `find_data_gaps()` 检测边缘缺口（不含内部缺口） |
| **缓存失效** | 无自动 TTL，通过"强制刷新"手动触发 |
| **并发安全** | 每次操作独立 `sqlite3.connect()`，SQLite 文件锁 |

---

## 五、前端状态管理

### 5.1 Zustand Stores

| Store | 关键字段 | 用途 |
|---|---|---|
| `useStockStore` | `currentStock`, `currentPeriod`, `chartType`, `overlayStocks` | 当前选中股票/周期/图表类型 |
| `useAppStore` | `progressPercent`, `progressMessage`, `progressVisible` | WS进度状态 |
| `useNoteStore` | `notes[]` | 用户笔记 |

### 5.2 React Query 缓存键

| queryKey | queryFn | staleTime | 触发时机 |
|---|---|---|---|
| `['kline', code, period]` | `getKLine(code, {type})` | 60s | 切换股票/周期 |
| `['stocks']` | `getStocks()` | 5min | 页面加载 |
| `['trades', code]` | `getTrades(code)` | 30s | 交易面板展开 |

### 5.3 缓存刷新机制

当 `DataFetchPanel` 拉取数据成功后:

```typescript
// DataFetchPanel.tsx
queryClient.invalidateQueries({ queryKey: ['kline', currentStock] });
```

这会使所有以 `['kline', currentStock]` 开头的 queryKey 失效，触发 KLineView 的 `useQuery` 自动重新请求后端，获取最新的缓存数据。

---

## 六、数据格式对照

### 6.1 K线数据 — 后端 → 前端

```
后端 SQLite kline_cache 表:
┌─────────┬──────────┬─────────────────────┬───────┬───────┬───────┬────────┬─────────┐
│ code    │ kline_type│ time_key            │ open  │ high  │ low   │ close  │ volume  │
├─────────┼──────────┼─────────────────────┼───────┼───────┼───────┼────────┼─────────┤
│SH.601138│ K_DAY    │ 2023-06-12 00:00:00 │ 12.50 │ 12.80 │ 12.30 │ 12.70  │ 5000000 │
└─────────┴──────────┴─────────────────────┴───────┴───────┴───────┴────────┴─────────┘

↓ _normalize_kline_records (日线截断为YYYY-MM-DD)

前端 KLineDataPoint:
{ time_key: "2023-06-12", open: 12.5, high: 12.8, low: 12.3, close: 12.7, volume: 5000000 }

↓ KLineChart adapter 转换

TradingView Lightweight Charts 格式:
{ time: "2023-06-12", open: 12.5, high: 12.8, low: 12.3, close: 12.7 }
```

### 6.2 分钟线时间格式

```
后端原始:  "2025-12-15 09:31:00"
标准化后:  "2025-12-15T09:31:00"  (ISO 格式，T分隔)
前端适配:  toLwcTime() 转为 Lightweight Charts 的 Time 类型
```

---

## 七、已知限制与注意事项

| 限制 | 说明 | 影响 |
|---|---|---|
| Futu 分钟数据上限 | `request_history_kline` 最多返回约2年的分钟数据 | 3年前开始的分钟数据拉取，实际只能获取到约2年前 |
| 分页无实时进度 | `get_history_kline()` 内部分页循环不推送中间进度 | 分钟数据拉取时进度条可能暂停数分钟 |
| `find_data_gaps` 仅检测边缘缺口 | 不检测数据内部的空洞 | 部分日期缺失不会被自动补全 |
| React Query staleTime | K线查询 60s 内不会自动重新请求 | 拉取数据后需手动 `invalidateQueries` |
| SQLite 并发限制 | 每次操作独立连接 | 高并发写入可能遇到锁定 |
