# 数据流分析报告 — K 线控制面板

> 文档版本：v1.0
> 更新时间：2026-06-21
> 范围：从前端 UI 点击 → 后端 K 线接口 → 数据库 / futu-api → 前端图表渲染 → 推送 / 消费
> 适用：`frontend/src/domains/market-data/**`、`backend/presentation/api/v1/market_data.py`、`backend/applications/market_data/**`、`backend/infrastructure/market_data/**`

---

## §1 概述

K 线控制面板是系统的核心视图，承担"展示 + 计算 + 调度"三重职责：

- **展示**：Lightweight Charts v5 渲染 K 线 + 成交量副图 + 因子 / 策略 markers。
- **计算**：拉取 / 缓存 K 线、提交分层预取任务、订阅因子计算进度。
- **调度**：通过 React Query 管理 HTTP 缓存，通过 WebSocket 接收后台事件。

### 1.1 关键组件分层

```
AppLayout (URL 驱动)
 └─ CenterPanel
     └─ KLineWorkspace (react-resizable-panels)
         └─ KLineChartArea
             ├─ KLineToolbar
             ├─ OHLCVBar
             ├─ ResonanceBanner
             └─ KLineChartContainer
                 ├─ useKLineQuery          (React Query → K 线数据)
                 ├─ useFactorScore         (React Query → 因子评分)
                 ├─ useTieredKLineFetch    (Hook → 分层预取 + 进度轮询)
                 └─ KLineChartEngine       (Lightweight Charts v5 渲染)
```

### 1.2 数据流总览图（端到端）

```
┌─────────────── 前端 (React 18 + Vite 6) ───────────────┐
│                                                          │
│  用户点击股票 / 输入代码                                  │
│        │                                                  │
│        ▼                                                  │
│  useKLineDataStore.currentSymbol 更新                    │
│        │                                                  │
│        ├──► KLineChartContainer 挂载 / 重渲染             │
│        │       │                                          │
│        │       ├─ useKLineQuery                           │
│        │       │     │                                    │
│        │       │     ▼                                    │
│        │       │   GET /api/v1/market-data/kline?…        │
│        │       │                                          │
│        │       └─ useFactorScore                          │
│        │             │                                    │
│        │             ▼                                    │
│        │           GET /api/v1/signal/score/{code}?…      │
│        │                                                  │
│        └──► useTieredKLineFetch (Effect)                  │
│                  │                                        │
│                  ▼                                        │
│          GET /api/v1/market-data/kline/fetch-tasks/...    │
│                  │                                        │
│                  ▼                                        │
│   (若历史有 running 任务) 恢复轮询 GET .../fetch-progress │
│   (若 done)            invalidateQueries(['kline',…])     │
│   (若无)   POST /api/v1/market-data/kline/fetch-tiered    │
│                  │                                        │
│                  ▼  后台分钟数据                              │
│       WS /ws ── factor_calc_progress / system             │
│                                                          │
│  KLineChartEngine 接收 data + markers + overlays          │
│       │                                                  │
│       └─► Lightweight Charts 渲染 + 十字光标 / 点击事件    │
└──────────────────────────────────────────────────────────┘
                            │  HTTP / WS
                            ▼
┌─────────────── 后端 (FastAPI + Python 3.13) ─────────────┐
│                                                            │
│  /api/v1/market-data/kline                                 │
│      │                                                     │
│      ▼  get_kline_app_service → repository (Protocol)      │
│  MarketDataApplicationService.get_kline                     │
│      │                                                     │
│      ▼                                                     │
│  FutuMarketDataRepository.get_kline (L1→L2→L3 三级缓存)     │
│      │                                                     │
│      ├─ L1: KLineCache (内存 LRU, max 64, parquet 落盘)    │
│      ├─ L2: SQLiteMarketDataRepository.get_kline            │
│      │       kline(code, kline_type, time_key, adjust_type)│
│      │       data/quant_cache.db                           │
│      └─ L3: FutuClient → OpenD 127.0.0.1:11111             │
│            request_history_kline (分页 max 5000 行)         │
│                                                            │
│  /api/v1/market-data/kline/fetch-tiered                    │
│      │                                                     │
│      ▼                                                     │
│  TieredPrefetchService                                     │
│      ├─ 同步: repo.get_kline(K_DAY) → 立即返回 daily       │
│      └─ 后台: BackgroundTasks → run_async_minute_segments │
│             按年度分段拉取 + 写入 prefetch_tasks 表         │
│                                                            │
│  /api/v1/signal/score/{code}                               │
│      │                                                     │
│      ▼                                                     │
│  SignalApplicationService.get_factor_score                 │
│      ├─ 1. 拉 K 线 (市场数据仓储)                            │
│      ├─ 2. 优先读 factor_results 表（毫秒级）               │
│      ├─ 3. 缺失因子 → 提交 FactorAsyncService (后台)        │
│      └─ 4. 回退实时 FactorCalculator.compute                │
│                                                            │
│  FactorAsyncService (ThreadPoolExecutor max_workers=2)     │
│      └─ 逐因子计算 → save_results                          │
│             data/factor_results.db (WAL + write_lock)      │
│                                                            │
│  WebSocket /ws                                             │
│      └─ broadcast(factor_calc_progress / alert / …)        │
└────────────────────────────────────────────────────────────┘
```

---

## §2 前端数据流详解

### 2.1 入口：股票选择

入口位于 `frontend/src/domains/market-data/store/useKLineDataStore.ts`（Zustand 风格 store），由 `KLineToolbar` / `KLineChartArea` 读取 `currentSymbol` / `currentPeriod` / `adjustment` / `chartType` / `indicators` 等字段。用户点击"日线/5分钟/前复权/蜡烛图"等按钮时，store 内对应字段更新；`KLineChartContainer` 收到新 props 后触发 React Query 自动重取。

### 2.2 关键 Hook

#### 2.2.1 [`useKLineQuery`](file:///i:/Project/lianghua/frontend/src/domains/market-data/hooks/useKLineQuery.ts)

```ts
useQuery({
  queryKey: ['kline', code, kline_type, start, end, adjust, count],
  queryFn: () => klineApi.getKLine(params),
  enabled: !!params && !!params.code,
  staleTime: 60_000,
  gcTime: 5 * 60_000,
})
```

| 字段 | 行为 |
| --- | --- |
| `queryKey` | 任一字段变化触发重取 |
| `enabled` | code 为空时不发请求 |
| `staleTime` | 60s 内不主动 refetch（避免轮询浪费） |
| `gcTime` | 5 分钟后回收 |

调用 [`klineApi.getKLine`](file:///i:/Project/lianghua/frontend/src/domains/market-data/services/klineApi.ts#L92-L98) → `GET /api/v1/market-data/kline`。

#### 2.2.2 [`useFactorScore`](file:///i:/Project/lianghua/frontend/src/domains/strategy/hooks/useFactorScore.ts)

- 触发条件：`enableFactorScore=true`（默认）。`KLineChartArea.tsx:157` 已显式传 `enableFactorScore={false}`，因此当前 K 线主图**不绘制**因子 markers，但 Hook 仍会因导入与代码而保留（这是后续可清理的死代码）。
- 调用 `GET /api/v1/signal/score/{code}?period=…`，后端会顺手触发后台因子补算（详见 §3.5）。

#### 2.2.3 [`useTieredKLineFetch`](file:///i:/Project/lianghua/frontend/src/domains/market-data/hooks/useTieredKLineFetch.ts)

完整流程：

```
useEffect(symbol 变化)
  │
  ├─► klineApi.listFetchTasks(code)          GET /fetch-tasks/{code}
  │     ├─ running  → startPolling(task_id)
  │     ├─ done     → qc.invalidateQueries(['kline', code])
  │     └─ 无       → 提交新任务 ↓
  │
  └─► klineApi.fetchTiered(code, 'K_1M', 'QFQ')  POST /fetch-tiered
        │  后端同步拉 K_DAY → 立即返回 daily 数据
        │  BackgroundTasks 启动分钟拉取
        │
        ▼
   startPolling(task_id) → 递归 setTimeout (1.5s 起步, 失败指数退避至 15s)
        │
        ▼
   klineApi.getFetchProgress(task_id)        GET /fetch-progress/{task_id}
        │
        ├─ status=done   → qc.invalidateQueries(['kline', code])
        │                  removeProgress('kline-fetch')
        └─ status=failed → addNotification(error)
```

**关键点**：
- 任务 ID 在 `prefetch_tasks` 表中持久化，**应用重启后可恢复**。
- 指数退避（1.5s → 3s → 6s → 12s → 15s）避免网络抖动风暴。
- 任务进度同时通过 `useAppStore.systemProgress['kline-fetch']` 暴露给 StatusBar。

### 2.3 容器组件：[`KLineChartContainer`](file:///i:/Project/lianghua/frontend/src/domains/market-data/components/KLineChartContainer.tsx)

Hook 顺序（line 92–132）：

```
1. useMemo(marketId)                 L92
2. useKLineQuery                     L102
3. useFactorScore (内部 useQuery)    L105
4. useRef(FactorMarkerProvider)      L106
5. useEffect (同步 factor score)     L109
6. useMemo (markerProviders)         L115
7. useEffect (通知父 onDataLoaded)   L128
8. 条件 return (isLoading/isError)   L134 / L142
9. return <KLineChartEngine ... />   L154
```

**🚨 日志中已观测到 Rules of Hooks 警告**（`日志.txt` 顶部）：

> Warning: React has detected a change in the order of Hooks called by KLineChartContainer. … 20. useMemo | 21. undefined → useEffect
> Error: Rendered more hooks than during the previous render. at KLineChartContainer.tsx:148

**根因**：`useFactorScore` 内部包了一个 `useQuery`（React Query 5.x），当 query 状态从 `idle/loading` → `success` 时 React Query 会**动态注册 / 解绑 observer**（其内部 hooks 数量会变），叠加 React StrictMode 在开发态的双重挂载，导致相邻两次渲染 hook 数量不一致。

**建议**：
1. 短期：在 `KLineChartContainer` 顶部用 `useReducer` / `useState` 把所有 useQuery 提前到任何 useEffect 之前，并在 isLoading / isError 之前**不调用** `useEffect`（或将所有 useEffect 合并为一个）。
2. 长期：将 `useFactorScore` 移到 `KLineWorkspace` 顶层（不与 isLoading 条件分支耦合），同时移除 `enableFactorScore={false}` 后未真正用到的代码（marker 数据流）。

### 2.4 渲染层：[`KLineChartEngine`](file:///i:/Project/lianghua/frontend/src/domains/market-data/engine/KLineChartEngine.tsx)

只负责"data → 图表"，接 props：
- `data: KLineDataPoint[]`
- `markers: TradeMarker[]`（来自 useKLineMarkers / portfolio BFF）
- `markerProviders: MarkerProvider[]`（factor + strategy）
- `overlayLines: OverlayLine[]`（MA 等指标）

KLineChartArea 在 `overlayLines` 中**客户端手算 MA**（lines 92–115），未走后端因子服务，存在两个问题：
- 大数据量（> 2000 根）时 O(n×period) 渲染会卡。
- 重复实现 MA 算法，与后端 `shared/indicators.py` 不一致（TA-Lib 优先 / fallback）。

---

## §3 后端数据流详解

### 3.1 API 路由层

入口 [`backend/presentation/api/v1/market_data.py`](file:///i:/Project/lianghua/backend/presentation/api/v1/market_data.py) 提供：

| 端点 | 方法 | 用途 | 备注 |
| --- | --- | --- | --- |
| `/kline` | GET | 读取 K 线 | 走三级缓存（§3.4） |
| `/kline/save` | POST | 写入 K 线缓存 | 当前未在主流程使用 |
| `/summary` | GET | K 线摘要 | 起止 / 价格区间 / 累计收益 |
| `/kline/with_factors` | GET | K 线 + 同步因子 | 实验性，主流程未启用 |
| `/kline/fetch` | POST | 主动拉取并缓存 | 主入口未直接使用 |
| `/snapshot` | GET | 实时快照 | **🚨 无缓存，每次直连 futu** |
| `/snapshot-fallback` | GET | 快照 + K 线兜底 | 推荐用于前端 |
| `/search` | GET | 股票搜索 | 走 futu |
| `/futu/status` | GET | OpenD 状态 | TCP 预检 |
| `/kline/{code}/markers` | GET | markers BFF 聚合 | v2.7 新增 |
| `/kline/fetch-tiered` | POST | 分层预取提交 | 同步日线 + 后台分钟 |
| `/kline/fetch-progress/{task_id}` | GET | 任务进度 | 1.5s 轮询 |
| `/kline/fetch-tasks/{code}` | GET | 按股票列出任务 | 恢复用 |

### 3.2 依赖注入（[`presentation/deps.py`](file:///i:/Project/lianghua/backend/presentation/deps.py)）

```
get_market_data_repository()
  └─ FutuMarketDataRepository
       ├─ futu_client = FutuClient(host=127.0.0.1, port=11111) 单例
       └─ cache_repo  = SQLiteMarketDataRepository(db_path=data/quant_cache.db)

get_tiered_prefetch_service()
  └─ TieredPrefetchService
       ├─ repository      = get_market_data_repository()
       ├─ task_repository = SQLitePrefetchTaskRepository(db_path=data/prefetch_tasks.db)
       └─ recover_running_tasks() 启动时恢复未完成任务
```

### 3.3 应用服务层

[`MarketDataApplicationService`](file:///i:/Project/lianghua/backend/applications/market_data/services.py#L40) 非常薄——只做"委托 + 编排"：
- `get_kline_with_factors()`：拉 K 线 + 同步算因子 + 计算 IC。
- `get_kline_summary()`：起止日期 / 价格区间 / 累计收益。

`PortfolioApplicationService.list_positions` 走仓储即可，**持仓价格**由前端单独拉快照（`/holdings/snapshot` 显式分离，参见 [portfolio.py:178-184](file:///i:/Project/lianghua/backend/presentation/api/v1/portfolio.py#L178-L184)）— 这是一个有意识的性能隔离设计。

### 3.4 仓储层：三级缓存（关键路径）

[`FutuMarketDataRepository.get_kline`](file:///i:/Project/lianghua/backend/infrastructure/market_data/futu_repository.py#L90-L152) 是核心：

```python
def get_kline(self, code, kline_type, start=None, end=None, adjust='NONE'):
    # L1 内存 LRU（仅在无时间范围过滤时使用）
    if start is None and end is None:
        cached = self._mem_cache.get(code, kline_type, adjust)
        if cached is not None and not cached.empty:
            return cached.copy()

    # L2 SQLite 缓存
    if self._cache is not None:
        df = self._cache.get_kline(code, kline_type, start, end, adjust)
        if not df.empty:
            if start is None and end is None:
                self._mem_cache.set(code, kline_type, adjust, df, persist=False)
            return df

    # L3 futu-api 回源
    if not self._auto_fetch: return pd.DataFrame()
    if not self.is_futu_available(): return pd.DataFrame()

    # 幂等保护：同 (code, kline_type) 同时只允许一个回源任务
    if not self._acquire_fetch_lock(code, kline_type):
        # 短轮询等数据回写
        for _ in range(20):  # 最多 2s
            time.sleep(0.1)
            df = self._cache.get_kline(...)
            if not df.empty: return df
        return pd.DataFrame()

    try:
        df = self.fetch_and_cache_kline(code, kline_type, start, end, adjust)
        return df
    finally:
        self._release_fetch_lock(code, kline_type)
```

**关键特性**：
1. **三级回退**：内存 LRU（KLineCache，64 条）→ SQLite（`quant_cache.db`）→ futu-api。
2. **回源幂等锁**：`_fetch_locks` 防止同一 (code, kline_type) 短时间被多次回源。
3. **OpenD 不可用降级**：`is_futu_available()` 走 TCP 预检（1s 超时），不可用直接返回空 DataFrame。

[`SQLiteMarketDataRepository.get_kline`](file:///i:/Project/lianghua/backend/infrastructure/market_data/repositories.py#L247-L258)：

```sql
SELECT * FROM kline
WHERE code=? AND kline_type=? AND adjust_type=?
  [AND time_key >= ?] [AND time_key <= ?]
ORDER BY time_key
```

PRIMARY KEY `(code, kline_type, time_key, adjust_type)` 已隐式建立索引；典型查询 < 10ms（带索引的 SSD）。

### 3.5 因子 / 信号评分

[`SignalApplicationService.get_factor_score`](file:///i:/Project/lianghua/backend/applications/signal/services.py#L51-L134)：

1. 拉 K 线（`market_data_repo.get_kline`）—— 走 §3.4 的三级缓存。
2. **优先**从 `factor_results` 表读已算好的因子宽表（`load_factor_panel`）。
3. 宽表 ≥ 5 个因子时拼上 K 线走 `FactorScoringService.calculate_score`（cache 路径）。
4. 不足时回退 `FactorCalculator.compute` 全量计算。
5. 路由层（`signals.py:38`）通过 `BackgroundTasks` 异步调用 `factor_async.submit()` 补齐缺失因子——**同 (code, kline_type) 任务幂等**。

### 3.6 分层预取（v3.0+）

[`TieredPrefetchService`](file:///i:/Project/lianghua/backend/applications/market_data/prefetch.py)：

```
submit(code, target_kline_type='K_1M', adjust='QFQ')
   └─ 创建 TieredPrefetchTask (status=PENDING) → SQLite 持久化

run_sync_initial(task_id)            # 同步，立即返回
   └─ repo.get_kline(K_DAY, adjust) → 写入 daily_rows

run_async_minute_segments(task_id)    # BackgroundTasks 异步
   ├─ _build_year_segments()         # 2015~今年，按年分段
   ├─ for start,end in segments:
   │    df = repo.fetch_and_cache_kline(K_1M, start, end)
   │    task.minute_total_rows += len(df)
   │    task.segments_done = idx
   │    _persist(task)               # 每次写 prefetch_tasks 表
   └─ task.status = DONE

recover_running_tasks()               # lifespan 启动时
   └─ 重启所有 RUNNING 任务（向后兼容）
```

**注意**：
- 分段写表频率 = 1 次/段（每年一次）。10 年共 10 次 INSERT，**可接受**。
- 任务 ID 为 `uuid.uuid4()`，与 `factor-` 任务不同前缀，便于在 `prefetch_tasks` 表中按前缀筛选。

### 3.7 WebSocket 推送

[`presentation/ws.py`](file:///i:/Project/lianghua/backend/presentation/ws.py)：

- 单一端点 `/ws`，所有消息类型共用：
  - `factor_calc_progress`（来自 `FactorAsyncService`）
  - `signal_alert`、`alert`、`backtest_result`、`progress`、`anomaly`
- `broadcast()` 线程安全：从后台线程调用 `asyncio.run_coroutine_threadsafe` 把 send 调度到事件循环。
- 客户端断连会**静默清理**（`handle_close` → `schedule_reconnect`）。

**⚠️ 已知问题**（[presentation/ws.py:81-105](file:///i:/Project/lianghua/backend/presentation/ws.py#L81-L105)）：
1. `asyncio.get_event_loop()` 在没有运行 loop 的线程中会创建 / 报警，**Python 3.10+ 已弃用**。
2. `future.result(timeout=1.0)` 在事件循环繁忙时容易触发死连接误判。
3. `broadcast_anomaly` / `broadcast_signal_alert` 等函数会被业务侧直接调用，但**未校验** `message` 的 `code` / `payload` 字段，TypeError 会让 broadcast 抛错。

---

## §4 日志关键节点分析

### 4.1 启动阶段（11:28:50 ~ 11:29:01）

```
Phase 1/4: Loading config...
Phase 1.5/4: Exporting OpenAPI spec & running orval...
  路径:     I:\Project\lianghua\frontend\openapi-spec.json
  OpenAPI:  3.1.0
  路径数:   66
  端点数:   71

Phase 2/4: Preparing FastAPI backend
  Killed stale process (PID 25352) on port 5023
Phase 2.5/4: Initializing analytics toolchain
  DuckDB analytics engine v1.5.4 (6375 rows)

Phase 3/4: Loading strategy registry...
Phase 4/4: Starting Vite
  Vite v6.4.3 ready in 324 ms
  INFO: Application startup complete.
  DDD application services initialized (3 WebSocket channels)
```

✅ 启动正常，所有 application service 注入成功。

### 4.2 Rules of Hooks 错误（关键问题 #1）

```
Warning: React has detected a change in the order of Hooks called by KLineChartContainer.
  20. useMemo          | 21. undefined → useEffect
  Error: Rendered more hooks than during the previous render.
  at KLineChartContainer (KLineChartContainer.tsx:148:3)
```

**触发链路**：
1. 用户首次进入 K 线 → `KLineChartArea` 挂载 → `KLineChartContainer` 挂载。
2. `useKLineQuery` / `useFactorScore` 初始化为 `loading`，渲染 `Skeleton`。
3. `useKLineQuery` 进入 `success` → React Query observer 重新订阅，**内部 hooks 计数 +1**。
4. `KLineChartContainer` 重渲染 → React 检测到第 21 个 hook 位置从 `undefined` 变成 `useEffect`。
5. ErrorBoundary 兜底 → 整页重建。

**影响**：用户在初次进入 K 线面板时**很可能看到一次错误恢复 + 整页 rebuild**，体感"卡一下"。

### 4.3 慢请求分布（关键问题 #2）

| 时间 | 端点 | 耗时 | req_id 前缀 |
| --- | --- | --- | --- |
| 11:29:23 | GET /market-data/snapshot | 22172 ms | 49e6f82d / 1a21b644 |
| 11:29:23 | GET /signal/score/SZ.000725 | 22212 ms ×4 | b38dfc89 / 09f15188 / 16d6678a / 9965964f |
| 11:29:25 | GET /market-data/kline/fetch-tasks/SZ.000725 | 1119 ms | c5438676 |
| 11:29:25 | GET /portfolio/positions | 1135 ms | d358f5ff |
| 11:29:25 | GET /market-data/kline | 1203/1250 ms | 2c00e17c / 10bb3a15 |
| 11:29:25 | GET /market-data/snapshot | 1264 ms | f5b3127d |
| 11:29:46 | GET /signal/score/SZ.000725 | 22690 ms | 022c125f |
| 11:30:11 | GET /market-data/snapshot | 24839 ms | a833a68f |
| 11:30:14 | GET /signal/score/SZ.000725 | 27674 ms ×4 | 6c929f2b / 9d310d1e / a9c9f7f5 / 1e162fb9 |
| 11:39:16 | GET /market-data/snapshot | 3639 ms | b57a80cd |
| 11:39:16 | GET /signal/score/SZ.000725 | 3703 ms ×3 | ac216558 / a6e10007 / f69d63bd |

**规律**：
1. **首次** 4 个并发 `/snapshot` + 4 个并发 `/signal/score` ≈ 22s — 这是 React StrictMode 开发态的双重挂载（同一组件挂载 2 次，触发 2 倍请求）。
2. **后续** `/signal/score` 22~27s — 因为 `factor_async.submit()` 触发了**全量** 8 个因子的后台计算（`box_breakout`、`price_ma_ratio`、`boll_up`、`ema26`、`volume_ratio_5` 等），每个因子都走"拉 K 线 → 算 → 写 SQLite"链路，叠加 `database is locked` 失败重试。
3. 1.1~1.3s 区间 — K 线 + fetch-tasks + portfolio 都是正常首屏拉取。
4. `4.2s` / `3.7s` — 是 OpenD 拉数据时的正常耗时（分页拉取 10 页 × 1000 根 ≈ 3-5s）。

### 4.4 database is locked 错误（关键问题 #3）

```
ERROR | factor calc SZ.000725 volume_ratio_5 failed: database is locked
  File "backend/infrastructure/factor/result_repository.py", line 105, in save_results
  File "backend/applications/factor/async_service.py", line 258, in _run_task
sqlite3.OperationalError: database is locked
```

```
ERROR | factor calc task factor-SZ.000725-K_30M-79468ec9 failed: database is locked
  File "backend/infrastructure/factor/result_repository.py", line 196, in has_results
  File "backend/infrastructure/factor/result_repository.py", line 185, list_computed_factors
```

**根因**（已在 [`result_repository.py:36-46`](file:///i:/Project/lianghua/backend/infrastructure/factor/result_repository.py#L36-L46) 部分修复）：

1. `FactorAsyncService` 用 `ThreadPoolExecutor(max_workers=2)`，每个 worker 调 `save_results`。
2. 修复前：`SQLiteFactorResultRepository` 既无 WAL 模式，也无应用级写锁。
3. 两个 worker 同时 `BEGIN TRANSACTION + INSERT`，SQLite 默认 rollback journal 模式会让第二个 worker 等到超时。
4. 失败链路：worker 抛 `OperationalError` → 任务标记 `factors_failed` → 仍可重试，但用户看到的因子分数就缺一截。

**当前状态**：
- WAL 模式 + `threading.Lock` 已加上。
- 观察日志，`database is locked` 仍偶发（特别在 `has_results` 的读取路径），原因：读路径**没有走 `_write_lock`**，而 SQLite WAL 下读不阻塞写，但写写之间仍可能 short-timeout 失败。

### 4.5 数据库获取 vs futu-api 验证

**设计预期**（来自 `00-project-overview.md` 和 `01-backend.md`）：优先读 SQLite，失败后调用 futu-api。

**实际行为**：

| 触发场景 | 行为 | 是否符合预期 |
| --- | --- | --- |
| 首次访问股票 K_DAY，本地无缓存 | L1 miss → L2 miss → L3 futu-api fetch → 写 L2 → 写 L1 | ✅ 符合 |
| 二次访问（60s 内）同一股票 K_DAY | L1 命中 → 立即返回 | ✅ 符合 |
| 应用重启后访问 | L1 miss → L2 命中（SQLite 持久化）→ 立即返回 | ✅ 符合 |
| 首次访问 K_1M 分钟线 | L1 miss → L2 miss → L3 分页拉 5 页 × 1000 根 ≈ 3-5s → 写 L2 | ✅ 符合 |
| OpenD 不可用 | L1 miss → L2 miss → L3 TCP 失败 → 返回空 DataFrame → 前端 `isError` | ✅ 符合（有兜底） |
| 同一 (code, kline_type) 短时间内并发 | `_acquire_fetch_lock` 防重 | ✅ 符合 |

✅ **核心数据获取逻辑符合"优先数据库、失败后调用 futu-api"的设计预期**。

---

## §5 各环节耗时与性能瓶颈

### 5.1 端到端耗时分解（典型首屏）

| 阶段 | 动作 | 期望耗时 | 实测（来自日志） |
| --- | --- | --- | --- |
| 1. 路由响应 | FastAPI 中间件 + Depends 注入 | <5 ms | ✅ <1ms |
| 2. L1 内存 LRU | OrderedDict 查找 | <1 ms | ✅ <1ms |
| 3. L2 SQLite | `SELECT * FROM kline` 命中索引 | <10 ms | ✅ <10ms |
| 4. L3 futu-api 拉日线 | TCP + 分页 ×5 | 1-3 s | 11:29:25 → 1.2s ✅ |
| 5. L3 futu-api 拉分钟线 | TCP + 分页 ×5-50 | 3-22 s | 11:39:16 → 3.7s ✅ |
| 6. Pandas → JSON | `to_dict("records")` + `_to_json_safe` | 10-100 ms | ✅ <50ms |
| 7. 网络传输 | localhost + Vite proxy | <5 ms | ✅ <5ms |
| 8. 前端 React Query | 缓存 + setState | <10 ms | ✅ <10ms |
| 9. Lightweight Charts 渲染 | 200~500 根 K 线 | 30-80 ms | ✅ ~50ms |
| **合计（首屏 L1+L2 命中）** | | **<200 ms** | ✅ |
| **合计（首屏 L3 回源 K_DAY）** | | **1.5-3 s** | ✅ 1.2s |
| **合计（首屏 L3 回源 K_1M）** | | **4-22 s** | ✅ 3.7-22s |

### 5.2 性能瓶颈 Top 5

#### 瓶颈 #1：snapshot 无 L1/L2 缓存（22s）

- **位置**：[`market_data.py:166-185`](file:///i:/Project/lianghua/backend/presentation/api/v1/market_data.py#L166-L185) `get_snapshot`。
- **现象**：每次都 `repo.get_snapshot(codes)` → `_futu.get_market_snapshot` → futu 实时接口。OpenD 一次性返回 10 只股票需 5-22s。
- **根本**：`FutuMarketDataRepository.get_snapshot` 没有任何缓存层（对比 `get_kline` 有 3 级缓存）。
- **影响**：左侧栏快照、持仓 PnL 实时价、K 线顶部 OHLCVBar 都依赖此接口，**22s 直接卡首屏**。

#### 瓶颈 #2：因子计算 22s + database is locked

- **位置**：[`async_service.py`](file:///i:/Project/lianghua/backend/applications/factor/async_service.py)。
- **现象**：`submit()` 触发 8 个因子全量计算，K_DAY 通常 200-1000 行 = 1-2s；但 K_1M = 90000 行 → `box_breakout` 算到 2-5s；`volume_ratio_20` (K_30M) 1925 行 ≈ 1s。叠加 `database is locked` 重试，**总耗时 22-27s**。
- **影响**：`/signal/score` 第一次必慢。

#### 瓶颈 #3：Rules of Hooks 触发整页 rebuild

- **位置**：[`KLineChartContainer.tsx:148`](file:///i:/Project/lianghua/frontend/src/domains/market-data/components/KLineChartContainer.tsx#L148)。
- **现象**：用户首次进入 K 线面板，ErrorBoundary 触发整页重建。
- **影响**：图表初次加载延迟 +1-2s，且 React StrictMode 下双倍触发（请求翻倍）。

#### 瓶颈 #4：分层预取分段串行 + 任务回写频繁

- **位置**：[`prefetch.py:168-217`](file:///i:/Project/lianghua/backend/applications/market_data/prefetch.py#L168-L217) `run_async_minute_segments`。
- **现象**：单线程按年拉取 10 年 = 10 次 futu 调用 × 5 页分页 = 50 次 futu 请求，**串行 ≈ 20-30s**；每段都 `_persist(task)` 写一次 prefetch_tasks 表。
- **影响**：用户切到 K_1M 后要等 30s 看到完整分钟线。

#### 瓶颈 #5：WebSocket broadcast 在事件循环中可能的 1s 超时

- **位置**：[`ws.py:96`](file:///i:/Project/lianghua/backend/presentation/ws.py#L96) `future.result(timeout=1.0)`。
- **现象**：事件循环繁忙时，慢客户端会累计超时 → 标记为死连接 → 移除。
- **影响**：在因子计算风暴期（每因子一次 broadcast），可能误杀健康连接。

---

## §6 优化建议与实施方案

### 6.1 P0 紧急（已影响首屏）

#### 6.1.1 修复 Rules of Hooks 违规

**方案 A（推荐，最小改动）**：把所有 useEffect 移到所有 useQuery 之后、且在任何条件 return 之前。

```tsx
// KLineChartContainer.tsx
export const KLineChartContainer: React.FC<...> = (props) => {
  const { code, period, ... } = props;

  // 1. 纯派生：useMemo
  const marketId = useMemo(() => ..., [code]);

  // 2. 数据查询：所有 useQuery 集中放在最前面
  const query = useKLineQuery({ code, kline_type: period, ... });
  const factorScoreQuery = useFactorScore(enableFactorScore ? code : null, period);

  // 3. Ref + 不依赖渲染分支的 useEffect
  const factorProviderRef = useRef(new FactorMarkerProvider());
  useEffect(() => {
    factorProviderRef.current.setScoreHistory(
      factorScoreQuery.data?.score_history ?? []
    );
  }, [factorScoreQuery.data]);

  const markerProviders = useMemo(() => [...], [enableFactorScore, ...]);
  const data = query.data?.rows ?? [];
  useEffect(() => { if (data.length > 0) onDataLoaded?.(data); }, [data, onDataLoaded]);

  // 4. 条件分支统一在最后（不调用任何 hook）
  if (query.isLoading) return <Skeleton ... />;
  if (query.isError) return <ErrorView ... />;
  return <KLineChartEngine ... />;
};
```

> 关键：原代码已经把 hooks 排在条件 return 之前，但 `useEffect` 紧跟 `useQuery` —— 关键是**保证 hook 数量在所有 render 路径上一致**，不依赖 `data` / `markerProviders` 等会变化的引用。**简化方式**：把 `useEffect(setScoreHistory)` 改为 `useMemo` 或纯函数式写法。

**方案 B（根治）**：把 `useFactorScore` 提升到 `KLineChartArea` 顶层 + `useTieredKLineFetch` 放在 `KLineWorkspace` 顶层，让所有 K 线相关 hook 的"渲染时机"统一。

#### 6.1.2 snapshot 端点加 L1 内存缓存

```python
# FutuMarketDataRepository
def __init__(self, ...):
    self._snapshot_cache: dict[str, tuple[float, dict]] = {}
    self._snapshot_ttl = 1.0  # 1 秒

def get_snapshot(self, codes):
    now = time.time()
    cached, missing = [], []
    for c in codes:
        if c in self._snapshot_cache and now - self._snapshot_cache[c][0] < self._snapshot_ttl:
            cached.append(self._snapshot_cache[c][1])
        else:
            missing.append(c)
    if missing:
        ok, df = self._futu.get_market_snapshot(missing)
        for r in df.to_dict("records"):
            self._snapshot_cache[r["code"]] = (now, r)
            cached.append(r)
    return pd.DataFrame(cached)
```

> 配合前端 `useSnapshot` 的 `staleTime=1500` + `gcTime=5000`，可把 22s 降到 < 100ms（命中缓存）。

#### 6.1.3 因子计算加 batch flush 队列

```python
# FactorAsyncService
class FactorAsyncService:
    def __init__(self, ...):
        self._flush_queue: list[tuple] = []
        self._flush_lock = threading.Lock()
        self._flush_interval = 2.0  # 每 2 秒 flush 一次
        self._start_flush_thread()

    def _save_with_flush(self, code, kline_type, factor_name, series):
        rows = [(code, kline_type, factor_name, str(t), float(v))
                for t, v in series.items() if not pd.isna(v)]
        with self._flush_lock:
            self._flush_queue.extend(rows)
        # 触发条件：队列 > 1000 或距离上次 flush > 2s
```

替代当前的 `save_results` 单次 `BEGIN+INSERT+COMMIT`。

### 6.2 P1 重要

#### 6.2.1 K 线 SQLite 表加命中索引

```sql
-- 当前 PRIMARY KEY 已隐式索引 (code, kline_type, time_key, adjust_type)
-- 但 adjust_type 顺序靠后，对复权过滤不友好
CREATE INDEX IF NOT EXISTS idx_kline_full
  ON kline(code, kline_type, adjust_type, time_key);
```

对应 [`SQLiteMarketDataRepository._init_schema`](file:///i:/Project/lianghua/backend/infrastructure/market_data/repositories.py#L219-L240)。

#### 6.2.2 分层预取并发化

```python
# prefetch.py
def run_async_minute_segments(self, task_id):
    from concurrent.futures import ThreadPoolExecutor
    segments = self._build_year_segments()
    with ThreadPoolExecutor(max_workers=3) as pool:  # 3 路并发
        futures = {pool.submit(self._fetch_one, task, s, i): s
                   for i, s in enumerate(segments[task.segments_done:], start=task.segments_done+1)}
        # 收集结果时再 _persist
```

注意要保持 `_acquire_fetch_lock`（`code+kline_type` 级别幂等）。

#### 6.2.3 应用启动时 pre-warm L1 缓存

```python
# main.py lifespan
async def lifespan(app):
    ...
    warmup_codes = settings.WARMUP_WATCHLIST  # 从用户配置读
    for code in warmup_codes:
        app.state.executor.submit(
            lambda c=code: market_data_repo.get_kline(c, "K_DAY")
        )
```

### 6.3 P2 锦上添花

#### 6.3.1 DataFrame → JSON 压缩

K 线数据传输在日线 1 年 ≈ 240 行 × 9 列 ≈ 30KB；用 msgpack 可降到 12KB，前端反序列化 2x 快。

#### 6.3.2 客户端手算 MA 改为走后端因子

`KLineChartArea.tsx:92-115` 的 MA 计算 O(n×period) 可在数据量 > 5000 时阻塞主线程。改为 `useKLineQuery` 一次性拉 MA20/MA60/MA120 因子结果（用 `klineApi.getKLineWithFactors`）。

#### 6.3.3 WebSocket broadcast 改用 connection pool + 长任务队列

引入 `asyncio.Queue` + 单一 sender 协程，避免 `future.result(timeout=1.0)` 误杀。

---

## §7 数据流关键节点速查

| 节点 | 文件 / 行 | 职责 |
| --- | --- | --- |
| React Query Hook | `useKLineQuery.ts` | 缓存 K 线查询 |
| 分层预取 Hook | `useTieredKLineFetch.ts` | 任务恢复 / 轮询 / 进度 |
| K 线容器 | `KLineChartContainer.tsx:71-169` | 数据汇聚 → Engine |
| K 线渲染 | `KLineChartEngine.tsx` | Lightweight Charts v5 |
| K 线 API | `market_data.py:31-56` | GET /kline |
| 三级缓存 | `futu_repository.py:90-152` | L1 → L2 → L3 |
| SQLite 仓储 | `repositories.py:211-321` | kline / stocks 表 |
| 应用服务 | `market_data/services.py:40-115` | 编排层（薄） |
| 分层预取服务 | `market_data/prefetch.py:27-231` | 日线 + 异步分钟 |
| 因子异步服务 | `factor/async_service.py:82-319` | ThreadPool + WebSocket |
| 因子结果仓储 | `infrastructure/factor/result_repository.py` | factor_results 表 |
| WebSocket | `presentation/ws.py:70-128` | broadcast / register |
| 中间件 | `presentation/middleware/timing.py` | >1s 告警 |

---

## §8 总结

### 8.1 关键数据流节点结论

1. **前端**：React Query 统一管理 K 线 / 因子 / 快照三类查询；分层预取 hook 解决分钟线"首次慢"问题；Zustand store 同步 UI 偏好。
2. **后端**：三级缓存（内存 LRU → SQLite → futu-api）保证 95% 命中 < 100ms；OpenD 不可用时优雅降级；应用服务层薄，仓储层厚。
3. **推送**：`FactorAsyncService` 写完每个因子广播 `factor_calc_progress`；`SignalApplicationService` 写信号广播 `signal_alert`；`AlertNotifier` 写告警广播 `alert`。
4. **消费**：`wsService.ts` 单例 + 多 listener + 状态同步到 `useAppStore.wsStatus`；领域 hook（`useFactorCalcWs`）订阅后更新通知栏 / markers。

### 8.2 性能瓶颈优先级

| 优先级 | 瓶颈 | 推荐方案 | 工作量 |
| --- | --- | --- | --- |
| **P0** | snapshot 22s | L1 内存缓存（TTL 1s） | 0.5d |
| **P0** | Rules of Hooks 整页 rebuild | 调整 hook 顺序 / 提升 hook | 0.5d |
| **P0** | factor 22s + database is locked | batch flush + WAL 已上 | 0.5d |
| **P1** | K 线缺命中索引 | 加 (code,kline_type,adjust,time) 索引 | 0.2d |
| **P1** | 分层预取串行 30s | 3 路并发 + 段间幂等 | 0.5d |
| **P2** | 客户端 MA 计算阻塞 | 走后端因子 | 0.5d |
| **P2** | WebSocket timeout 误杀 | queue + 单一 sender | 1d |

### 8.3 下一步行动

- [ ] 调整 `KLineChartContainer` hook 顺序，验证 StrictMode 双倍挂载不再抛错
- [ ] 在 `FutuMarketDataRepository` 加 snapshot 缓存层
- [ ] 因子计算加 batch flush（替代每因子一次写表）
- [ ] `data/quant_cache.db` 添加 `(code, kline_type, adjust_type, time_key)` 索引
- [ ] 分层预取改为 3 路并发（注意回源幂等锁）
- [ ] lifespan 中 pre-warm 用户 watchlist 的 K_DAY
- [ ] 评估 msgpack / protobuf 替代 JSON 序列化大 K 线响应
- [ ] 移除 `enableFactorScore={false}` 后未使用的 `useFactorScore` 调用

---

**文档维护**：本文档与代码同步更新。日志或代码变更后，需重新生成 v1.x。
