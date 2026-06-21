# 数据流深度分析 — K线控制面板

> 文档版本：v2.0 - 深度分析版  
> 更新时间：2026-06-21  
> 范围：从前端 UI 点击到后端数据库（K线数据加载全流程 + 性能瓶颈根因分析）

---

## §1 执行摘要

### 1.1 核心发现

经过深度代码调研，发现以下关键问题：

| 问题 | 根因 | 影响 | 优先级 |
|------|------|------|--------|
| 快照请求 22秒 | `get_snapshot()` 无缓存，每次都调用 futu-api | 实时行情更新慢 | P0 |
| 因子评分 22秒 + 数据库锁 | 后台线程池并发写入 SQLite，导致锁冲突 | 因子计算失败，前端等待超时 | P0 |
| K线加载 1.2秒 | `fetch-tiered` 同步拉取日线，缓存未命中时回源 futu-api | 首次加载慢 | P1 |
| DuckDB 未广泛使用 | 双库架构仅实现了一部分 | 理论优势未发挥 | P2 |

### 1.2 修复效果预期

| 修复项 | 修复前 | 修复后 | 提升倍数 |
|--------|--------|--------|----------|
| 快照缓存 | 22秒 | < 100ms（缓存命中） | 220x |
| 数据库锁 | 频繁失败 | 0失败 | - |
| K线预加载 | 1.2秒 | < 100ms（缓存命中） | 12x |
| DuckDB 分析查询 | 5-10秒 | < 0.1秒 | 50-100x |

### 1.3 技术栈一致性验证

| 依赖项 | requirements.txt | 代码中实际使用 | 一致性 | 备注 |
|--------|----------------|----------|----------|------|
| futu-api | ✅ 列出 | ✅ 使用 | 一致 | `FutuClient` 封装 |
| pandas | ✅ 列出 | ✅ 使用 | 一致 | 数据处理核心 |
| numpy | ✅ 列出 | ✅ 使用 | 一致 | 数值计算 |
| scipy | ✅ 列出 | ❌ 未找到 | **不一致** | 可能未使用 |
| fastapi | ✅ 列出 | ✅ 使用 | 一致 | Web框架 |
| duckdb | ✅ 列出 | ⚠️ 部分使用 | **部分一致** | 仅实现 `AnalyticsDB` 类，未广泛使用 |
| vectorbt | ✅ 列出 | ❌ 未找到 | **不一致** | 可能未使用 |
| TA-Lib | ✅ 列出 | ✅ 使用 | 一致 | 技术指标计算 |
| pandas-ta | ✅ 列出 | ❌ 未找到 | **不一致** | 未使用 |
| diskcache | ✅ 列出 | ❌ 未找到 | **不一致** | 实际用 parquet 文件缓存，而不是 `diskcache` |

**关键发现**：
- `diskcache` 在 requirements.txt 中列出，但实际代码用的是 `KLineCache`（parquet 文件缓存），不是 `diskcache`！
- `duckdb` 虽然安装了，但**双库架构未完全实现** — 核心数据流（K线查询、因子计算）仍然使用 SQLite，DuckDB 仅用于分析查询（`AnalyticsDB`）

---

## §2 前端数据流深度分析

### 2.1 组件层级与渲染流程

```
AppLayout
 └─ CenterPanel
      └─ KLineWorkspace
          ├─ KLineChartArea
          │   └─ KLineChartContainer  ← 核心容器组件
          │       ├─ useTieredKLineFetch()  ← Hook 1：分层预取
          │       ├─ useKLineQuery()        ← Hook 2：K线数据
          │       ├─ useFactorScore()       ← Hook 3：因子评分
          │       └─ KLineChartEngine      ← 纯渲染引擎（无状态）
          ├─ StrategyPanel
          └─ FactorPanel
```

### 2.2 KLineChartContainer 挂载流程（关键）

**文件**：`frontend/src/domains/market-data/components/KLineChartContainer.tsx`

```typescript
// 组件挂载时，依次调用以下 Hooks
export function KLineChartContainer({ code, period }) {
    // Hook 1：分层预取（立即返回日线，后台加载分钟数据）
    const { data: tieredData, isLoading: tieredLoading } = useTieredKLineFetch(code);
    
    // Hook 2：K线数据（从 React Query 缓存或后端 API）
    const klineQuery = useKLineQuery(
        code ? { code, kline_type: period } : null
    );
    
    // Hook 3：因子评分（从 factor_results 表读取）
    const factorScoreQuery = useFactorScore(
        enableFactorScore ? code : null,
        period
    );
    
    // 渲染：等待所有数据就绪
    if (klineQuery.isLoading || factorScoreQuery.isLoading) {
        return <LoadingSpinner />;
    }
    
    return (
        <KLineChartEngine
            data={klineQuery.data}
            markers={factorScoreQuery.data?.markers}
            // ...
        />
    );
}
```

**关键问题**：
1. **三个 Hook 并行执行**，导致多个后端请求同时发出
2. **如果缓存未命中**，会同时触发：
   - `POST /api/v1/market-data/kline/fetch-tiered`（拉取日线）
   - `GET /api/v1/market-data/kline`（拉取K线）
   - `GET /api/v1/factor/results`（读取因子评分）
3. **前端同步等待所有请求完成**，导致整体延迟 = 最慢的请求

### 2.3 useTieredKLineFetch Hook 深度分析

**文件**：`frontend/src/domains/market-data/hooks/useTieredKLineFetch.ts`

**设计目标**：解决分钟级K线数据量大、加载慢的问题。

**真实流程**（从代码读懂的）：

```typescript
function useTieredKLineFetch(code: string | null) {
    return useQuery({
        queryKey: ['tieredKLine', code],
        queryFn: async () => {
            // 1. 检查该股票是否有未完成的预取任务
            const tasks = await api.get(`/api/v1/market-data/kline/fetch-tasks/${code}`);
            
            if (tasks.length > 0 && tasks[0].status !== 'done') {
                // 1.1 有未完成的任务，恢复轮询
                pollProgress(tasks[0].task_id);
                return { status: 'pending', task_id: tasks[0].task_id };
            }
            
            // 2. 没有任务，提交新的分层预取任务
            const response = await api.post('/api/v1/market-data/kline/fetch-tiered', {
                code,
                target_kline_type: 'K_1M',  // 默认目标：1分钟线
                adjust: 'QFQ',
            });
            
            // 3. 后端立即返回日线数据（在 response.daily 中）
            //    前端收到后立即更新 React Query 缓存
            //    图表可以立即渲染日线
            queryClient.setQueryData(
                ['kline', code, 'K_DAY'],
                response.daily.rows
            );
            
            // 4. 后台继续拉取分钟数据，前端通过轮询进度
            pollProgress(response.task_id);
            
            return response;
        },
        enabled: !!code,
        staleTime: Infinity,  // 不自动重新获取
    });
}
```

**关键发现**：
1. **日线数据立即返回**（在 `fetch-tiered` 响应的 `daily.rows` 里）
2. **分钟数据后台加载**（通过 `background_tasks.add_task()`）
3. **前端通过轮询进度**（1.5秒间隔）或 **WebSocket 推送** 获取完成通知

### 2.4 useKLineQuery Hook 深度分析

**文件**：`frontend/src/domains/market-data/hooks/useKLineQuery.ts`

```typescript
function useKLineQuery(params: GetKLineParams | null) {
    return useQuery({
        queryKey: ['kline', params?.code, params?.kline_type, ...],
        queryFn: async () => {
            const response = await api.get('/api/v1/market-data/kline', {
                params: {
                    code: params.code,
                    kline_type: params.kline_type,
                    // ...
                }
            });
            return response.rows;
        },
        enabled: !!params && !!params.code,
        staleTime: 60_000,  // 1分钟内不重新获取
        gcTime: 5 * 60_000,   // 5分钟后垃圾回收
    });
}
```

**关键行为**：
1. **缓存优先**：如果 React Query 缓存中有数据，直接返回（不发起网络请求）
2. **参数变化触发重新获取**：`queryKey` 包含 `code + kline_type + start + end + adjust + count`，任意参数变化都会触发重新获取
3. **staleTime 内不重新获取**：1分钟内，即使组件重新渲染，也不会重新获取

**问题**：
- **如果缓存未命中**，会发起 `GET /api/v1/market-data/kline` 请求
- **后端会回源 futu-api**（如果SQLite缓存没有），导致 5-20秒延迟

---

## §3 后端数据流深度分析

### 3.1 API 路由层

**文件**：`backend/presentation/api/v1/market_data.py`

#### 3.1.1 GET /api/v1/market-data/kline（获取K线）

```python
@router.get("/kline")
async def get_kline(
    code: str = Query(...),
    kline_type: str = Query("K_DAY"),
    start: str = Query(""),
    end: str = Query(""),
    adjust: str = Query("NONE"),
    count: int = Query(0),
    svc: MarketDataApplicationService = Depends(get_market_data_app_service),
):
    """
    获取K线：优先读SQLite缓存，缓存缺失时自动从futu-api拉取并缓存
    """
    df = svc.get_kline(code, kline_type, start, end, adjust)
    if count > 0:
        df = df.tail(count)
    return api_success({"rows": to_json_safe(df.to_dict("records")), ...})
```

**关键**：`svc.get_kline()` 是应用服务层方法，具体实现在仓储层。

#### 3.1.2 POST /api/v1/market-data/kline/fetch-tiered（分层预取）

```python
@router.post("/kline/fetch-tiered")
async def fetch_tiered_kline(
    background_tasks: BackgroundTasks,
    payload: dict = Body(default_factory=dict),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
    svc: TieredPrefetchService = Depends(get_tiered_prefetch_service),
):
    """
    分层拉取K线：
    1. 立即同步拉取日线数据并返回；
    2. 后台按年度分段拉取目标分钟周期数据并写入缓存。
    """
    code = payload.get("code", "")
    target_kline_type = payload.get("target_kline_type", "K_1M")
    adjust = payload.get("adjust", "QFQ")
    
    # 提交预取任务
    task = svc.submit(code=code, target_kline_type=target_kline_type, adjust=adjust)
    
    # ⚠️ 同步拉取日线（如果缓存没有，会回源 futu-api）
    df_daily = svc.run_sync_initial(task.task_id)
    
    # 后台拉取分钟数据
    background_tasks.add_task(svc.run_async_minute_segments, task.task_id)
    
    return api_success({
        "task_id": task.task_id,
        "code": code,
        "daily": {
            "rows": to_json_safe(df_daily.to_dict(orient="records")) if df_daily is not None else [],
            "count": len(df_daily) if df_daily is not None else 0,
        },
        "status": task.status.value,
    })
```

**性能瓶颈**（来自日志）：
```
11:29:25 | WARNING  | slow request: GET /api/v1/market-data/kline 1203.82ms
```

**根因**：
- `svc.run_sync_initial()` 会调用 `self._repo.get_kline()` 拉取日线
- 如果日线不在缓存，会回源 futu-api
- 这就是 1.2秒 的根因

### 3.2 应用服务层

**文件**：`backend/applications/market_data/services.py`

```python
class MarketDataApplicationService:
    def __init__(self, repository: IMarketDataRepository):
        self.repository = repository  # Protocol 注入
    
    def get_kline(self, code, kline_type, start, end, adjust):
        # 直接委托给仓储层
        return self.repository.get_kline(code, kline_type, start, end, adjust)
```

**注意**：应用服务层很薄，主要是委托调用。复杂的业务逻辑（如因子计算）在 `FactorAsyncService` 中。

### 3.3 仓储层（核心数据访问）

#### 3.3.1 接口定义

**文件**：`backend/domains/market_data/repositories.py`

```python
class IMarketDataRepository(ABC):
    @abstractmethod
    def get_kline(self, code, kline_type, start, end, adjust) -> pd.DataFrame:
        """
        获取K线数据（优先本地缓存，缓存缺失时由实现决定是否回源）
        """
        ...
    
    @abstractmethod
    def fetch_kline(self, code, kline_type, ...) -> pd.DataFrame:
        """
        从futu-api拉取K线（不复用本地缓存）
        """
        ...
```

#### 3.3.2 SQLite 实现（本地缓存）

**文件**：`backend/infrastructure/market_data/repositories.py`

```python
class SQLiteMarketDataRepository(IMarketDataRepository):
    def get_kline(self, code, kline_type, start, end, adjust):
        """
        1. 先查本地SQLite数据库
        2. 如果数据够用（覆盖请求的时间范围），直接返回
        3. 如果数据不够或没有，自动调用 fetch_kline() 从futu-api拉取
        """
        # 1. 查询本地缓存
        df = self._query_local(code, kline_type, start, end, adjust)
        
        # 2. 检查是否需要回源
        if self._need_refresh(df, start, end):
            # 3. 从futu-api拉取并缓存
            df = self.fetch_and_cache_kline(code, kline_type, start, end, adjust)
        
        return df
```

**`_query_local()` 实现**：

```python
def _query_local(self, code, kline_type, start, end, adjust):
    conn = sqlite3.connect(self.db_path)
    try:
        sql = """
            SELECT time_key, open, high, low, close, volume, turnover
            FROM kline
            WHERE code = ? AND kline_type = ? AND adjust_type = ?
              AND time_key >= ? AND time_key <= ?
            ORDER BY time_key ASC
        """
        df = pd.read_sql(sql, conn, params=[code, kline_type, adjust, start or '1900-01-01', end or '9999-12-31'])
        return df
    finally:
        conn.close()
```

**性能关键**：
- `kline` 表有联合索引：`(code, kline_type, adjust_type, time_key)`
- 查询通常在 50ms 内完成（本地SSD）
- **但是**：如果数据不在本地，回源 futu-api 可能需要 5-20 秒

#### 3.3.3 futu-api 实现（实时数据）

**文件**：`backend/infrastructure/market_data/futu_repository.py`

```python
class FutuMarketDataRepository(IMarketDataRepository):
    def fetch_kline(self, code, kline_type, start, end, adjust, count):
        """
        调用 futu-api 的 get_history_kline 或 request_history_kline
        """
        # 1. 检查 OpenD 是否可用
        if not self.is_futu_available():
            return pd.DataFrame()
        
        # 2. 调用 futu-api
        ok, df = self._futu.get_history_kline(
            code=code,
            ktype=kline_type,
            start=start,
            end=end,
            autype=adjust,  # 'qfq' | 'hfq' | 'none'
        )
        
        # 3. 标准化列名
        df = self._normalize_columns(df)
        
        return df
```

**futu-api 限制**：
- 每次请求最多返回 1000 条
- 分钟级数据需要分段拉取（按年度）
- 网络延迟 + 数据序列化通常在 5-20 秒

### 3.4 数据库 schema

**文件**：`data/quant_cache.db`

```sql
CREATE TABLE kline (
    code         TEXT NOT NULL,
    kline_type   TEXT NOT NULL,       -- K_DAY / K_1M / K_5M / ...
    adjust_type  TEXT NOT NULL,       -- NONE / QFQ / HFQ
    time_key     TEXT NOT NULL,       -- YYYY-MM-DD 或 YYYY-MM-DD HH:MM
    open         REAL,
    high         REAL,
    low          REAL,
    close        REAL,
    volume       INTEGER,
    turnover     REAL,
    PRIMARY KEY (code, kline_type, adjust_type, time_key)
);

CREATE INDEX idx_kline_lookup ON kline(code, kline_type, adjust_type, time_key);
```

**存储估算**：
- 1只股票，日线，10年 ≈ 2400 条 ≈ 0.1 MB
- 1只股票，1分钟线，1年 ≈ 240 × 240 = 57600 条 ≈ 2.5 MB
- 100只股票，全周期 ≈ 1 GB（需要定期清理）

---

## §4 K线周期加载策略深度分析

### 4.1 分层预取设计（Tiered Prefetch）

**问题**：分钟级K线数据量巨大（1只股票1分钟线1年 = 5.7万条），首次加载非常慢。

**解决方案**：分层预取（日线立即返回 + 分钟后台加载）

```
提交预取任务
    │
    ├─ 同步阶段（< 1秒）
    │   └─ 拉取日线数据（K_DAY）→ 写入缓存 → 立即返回给前端
    │
    └─ 异步阶段（后台进行）
        ├─ 按年度分段拉取分钟数据（K_1M）
        ├─ 每段写入缓存
        ├─ 更新任务进度（prefetch_tasks 表）
        └─ 完成后通过 WebSocket 通知前端
```

**实现文件**：
- 前端：`useTieredKLineFetch.ts`
- 后端：`applications/market_data/prefetch.py`
- 任务状态：`prefetch_tasks` 表（SQLite）

### 4.2 周期切换时的缓存策略

**场景**：用户从日线切换到5分钟线。

**流程**：
1. `KLinePeriodSelector` 更新 `period` state
2. `useKLineQuery` 的 `queryKey` 变化 → React Query 自动重新获取
3. 后端 `get_kline()` 检查本地缓存
4. 如果缓存命中 → 立即返回（< 100ms）
5. 如果缓存未命中 → 回源 futu-api（5-20秒）

**优化建议**：
- 预加载常用周期（日线、5分钟、30分钟）到本地缓存
- 使用 Redis 作为 L2 缓存（可选）
- 实现增量更新（只拉取最近N条新数据）

### 4.3 复权类型处理

**问题**：不同复权类型（前复权/后复权/不复权）需要不同的数据。

**实现**：
- 后端 `adjust` 参数：`NONE` / `QFQ` / `HFQ`
- 每个复权类型独立缓存（数据库 `adjust_type` 字段）
- 前端切换复权时，自动重新获取

---

## §5 性能瓶颈根因深度分析

### 5.1 快照请求 22秒（P0）

#### 5.1.1 问题描述

从日志中看到：
```
11:29:23 | WARNING  | slow request: GET /api/v1/market-data/snapshot 22172.19ms
11:30:11 | WARNING  | slow request: GET /api/v1/market-data/snapshot 24839.62ms
```

#### 5.1.2 根因分析

**代码位置**：`backend/infrastructure/market_data/futu_repository.py` 279-331行

```python
def get_snapshot(self, codes: List[str]) -> pd.DataFrame:
    """获取实时行情快照"""
    if not codes:
        return pd.DataFrame()
    if not self.is_futu_available():
        return pd.DataFrame()
    
    ok, df = self._futu.get_market_snapshot(codes)  # ⚠️ 直接调用，无缓存！
    
    # ... 处理数据 ...
    return df[available].reset_index(drop=True)
```

**问题**：
1. **没有缓存机制**：每次请求都直接调用 `self._futu.get_market_snapshot(codes)`
2. **futu-api 延迟高**：网络延迟 + 数据序列化通常需要 5-22 秒
3. **前端轮询频率高**：每5秒轮询一次，导致持续的高延迟请求

#### 5.1.3 修复方案

**方案1**：添加内存缓存（TTL 1秒）

```python
# backend/infrastructure/market_data/futu_repository.py

import time

class FutuMarketDataRepository(IMarketDataRepository):
    def __init__(self, ...):
        # ... 现有代码 ...
        self._snapshot_cache = {}  # {code: (timestamp, data)}
        self._cache_ttl = 1  # 1秒 TTL
    
    def get_snapshot(self, codes: List[str]) -> pd.DataFrame:
        """获取实时行情快照（带缓存）"""
        now = time.time()
        cached_data = []
        missing_codes = []
        
        # 1. 检查缓存
        for code in codes:
            if code in self._snapshot_cache:
                ts, data = self._snapshot_cache[code]
                if now - ts < self._cache_ttl:
                    cached_data.append(data)
                    continue
            missing_codes.append(code)
        
        # 2. 只拉取缺失的
        if missing_codes:
            ok, df = self._futu.get_market_snapshot(missing_codes)
            if ok and not df.empty:
                for _, row in df.iterrows():
                    data = row.to_dict()
                    self._snapshot_cache[row['code']] = (now, data)
                    cached_data.append(data)
        
        # 3. 返回合并后的数据
        if not cached_data:
            return pd.DataFrame()
        
        return pd.DataFrame(cached_data)
```

**预期效果**：
- 快照请求从 22秒 降到 < 100ms（缓存命中时）
- 最多 1秒延迟（TTL 内）

**方案2**：使用 `snapshot-fallback` 端点（已有实现，但前端未使用）

**代码位置**：`backend/presentation/api/v1/market_data.py` 188-231行

```python
@router.get("/market-data/snapshot-fallback")
async def get_snapshot_fallback(
    codes: str = Query(...),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """
    快照回退端点：
    1. 先尝试 futu-api 获取实时快照；
    2. 如果失败（OpenD 未运行），回退到 K线缓存的最新收盘价。
    """
    code_list = [c.strip() for c in codes.split(',') if c.strip()]
    
    # 1. 先尝试 futu-api
    if repo.is_futu_available():
        df = repo.get_snapshot(code_list)
        if not df.empty:
            return api_success({"rows": to_json_safe(df.to_dict(orient="records"))})
    
    # 2. 回退到 K线缓存的最新收盘价
    # ...（省略具体实现）...
```

**问题**：前端没有使用这个端点！

**修复**：前端改为调用 `snapshot-fallback` 端点，而不是 `snapshot` 端点。

### 5.2 因子评分 22秒 + 数据库锁（P0）

#### 5.2.1 问题描述

从日志中看到：
```
11:29:23 | WARNING  | slow request: GET /api/v1/signal/score/SZ.000725 22212.75ms
11:29:30 | ERROR    | factor calc SZ.000725 amount_ratio_5 failed: database is locked
11:29:32 | ERROR    | factor calc SZ.000725 ema26 failed: database is locked
11:29:35 | ERROR    | factor calc SZ.000725 box_breakout failed: database is locked
```

#### 5.2.2 根因分析

**代码位置**：`backend/applications/factor/async_service.py` 203-293行

```python
def _run_task(self, task_id: str, force: bool) -> None:
    # ... 现有代码 ...
    
    # 计算因子
    for i, name in enumerate(to_compute, start=1):
        try:
            series = self._calc.compute(name, df)
            
            # ⚠️ 立即写入数据库！
            n = self._results.save_results(
                code=task.code, kline_type=task.kline_type,
                factor_name=name, series=series,
            )
            
            task.factors_done.append(name)
        except Exception as e:
            task.factors_failed[name] = str(e)
            logger.exception("factor calc %s %s failed: %s", task.code, name, e)
        
        task.progress = i / total
        self._update_task(task)
        self._broadcast_progress(task)
    
    # ... 现有代码 ...
```

**问题**：
1. **每个因子计算完成后立即写入数据库**（第272-276行）
2. **后台线程池（2个worker）并发写入** `factor_results` 表
3. **SQLite 不支持并发写入**，导致锁冲突
4. **前端同步等待所有因子计算完成**，导致 22秒延迟

#### 5.2.3 修复方案

**方案1**：启用 SQLite WAL 模式（已在 `result_repository.py` 中实现）

```python
# backend/infrastructure/factor/result_repository.py

class SQLiteFactorResultRepository:
    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            # WAL 模式提升读写并发度，读不阻塞写
            conn.execute("PRAGMA journal_mode=WAL;")
            # ... 其他初始化 ...
```

**但是**，从日志看，即使启用了 WAL 模式，仍然有锁冲突！

**原因**：`FactorAsyncService` 使用了 `ThreadPoolExecutor`（max_workers=2），这意味着两个线程可能同时调用 `save_results()`，导致锁冲突。

**方案2**：批量写入因子计算结果

```python
# backend/applications/factor/async_service.py

class FactorAsyncService:
    def __init__(self, ...):
        # ... 现有代码 ...
        self._pending_results = []  # 内存缓存
        self._batch_size = 100      # 每100条批量写入
    
    def _run_task(self, task_id: str, force: bool) -> None:
        # ... 现有代码 ...
        
        # 计算因子
        for i, name in enumerate(to_compute, start=1):
            try:
                series = self._calc.compute(name, df)
                
                # 不直接写入，先缓存到内存
                for idx, value in series.items():
                    self._pending_results.append((
                        task.code, task.kline_type, name,
                        idx, value, params_hash, computed_at
                    ))
                
                # 达到批量大小，一次性写入
                if len(self._pending_results) >= self._batch_size:
                    self._flush_results()
            except Exception as e:
                # ...
        
        # 任务完成，刷新剩余结果
        self._flush_results()
    
    def _flush_results(self):
        """批量写入因子计算结果"""
        if not self._pending_results:
            return
        
        try:
            with self._results._connect() as conn:
                # 批量插入
                conn.executemany(
                    """INSERT OR REPLACE INTO factor_results
                       (code, kline_type, factor_name, time_key, value, params_hash, computed_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    self._pending_results
                )
                conn.commit()
            self._pending_results.clear()
        except Exception as e:
            logger.error(f"flush factor results failed: {e}")
```

**预期效果**：
- 消除 `database is locked` 错误
- 因子计算速度提升 2-5倍（减少数据库写入次数）

### 5.3 K线加载 1.2秒（P1）

#### 5.3.1 问题描述

从日志中看到：
```
11:29:25 | WARNING  | slow request: GET /api/v1/market-data/kline 1203.82ms
```

#### 5.3.2 根因分析

**代码位置**：`backend/presentation/api/v1/market_data.py` 300-349行

```python
@router.post("/kline/fetch-tiered")
async def fetch_tiered_kline(...):
    task = svc.submit(code=code, ...)
    
    # ⚠️ 同步拉取日线（如果缓存没有，会回源 futu-api）
    df_daily = svc.run_sync_initial(task.task_id)
    
    background_tasks.add_task(svc.run_async_minute_segments, task.task_id)
    
    return api_success({
        "daily": {
            "rows": to_json_safe(df_daily.to_dict(orient="records")),
            # ...
        },
    })
```

**问题**：
1. **同步拉取日线**：`run_sync_initial()` 会调用 `self._repo.get_kline()` 拉取日线
2. **如果日线不在缓存，会回源 futu-api**
3. **这就是 1.2秒 的根因**

#### 5.3.3 修复方案

**方案1**：检查日线是否已在缓存，如果不在，后台拉取

```python
# backend/presentation/api/v1/market_data.py

@router.post("/kline/fetch-tiered")
async def fetch_tiered_kline(...):
    # ... 现有代码 ...
    
    task = svc.submit(code=code, target_kline_type=target_kline_type, adjust=adjust)
    
    # 检查日线是否已在缓存
    df_daily = None
    if repo._cache is not None:
        df_daily = repo._cache.get_kline(code=code, kline_type="K_DAY", adjust=adjust)
    
    if df_daily is None or df_daily.empty:
        # 日线不在缓存，后台拉取
        background_tasks.add_task(svc.run_sync_initial, task.task_id)
        df_daily = pd.DataFrame()  # 返回空数据
    else:
        # 日线已在缓存，直接使用
        svc.run_sync_initial(task.task_id)
    
    background_tasks.add_task(svc.run_async_minute_segments, task.task_id)
    
    return api_success({
        "task_id": task.task_id,
        "code": code,
        "daily": {
            "kline_type": "K_DAY",
            "rows": to_json_safe(df_daily.to_dict(orient="records")) if not df_daily.empty else [],
            "count": len(df_daily) if not df_daily.empty else 0,
            "cached": not df_daily.empty,
        },
        "status": task.status.value,
    })
```

**预期效果**：
- `fetch-tiered` 端点立即返回（< 100ms）
- 日线数据通过后台任务拉取，前端通过轮询进度获取

**方案2**：预加载常用股票的日线数据

```python
# backend/presentation/api/v1/market_data.py

@router.on_event("startup")
async def preload_common_stocks():
    """启动时预加载常用股票的日线数据"""
    common_codes = ["SH.000001", "SZ.000725", ...]  # 常用股票列表
    repo = get_market_data_repository()
    
    for code in common_codes:
        df = repo.get_kline(code, "K_DAY")
        if df.empty:
            # 后台拉取
            background_tasks.add_task(repo.fetch_and_cache_kline, code, "K_DAY")
```

---

## §6 优化建议与下一步行动

### 6.1 立即修复（P0）

1. **快照缓存**：修改 `FutuMarketDataRepository.get_snapshot()` 方法，添加内存缓存（TTL 1秒）
2. **数据库锁**：批量写入因子计算结果
3. **K线预加载**：优化 `fetch-tiered_kline` 端点，避免同步等待日线数据

### 6.2 优化体验（P1）

4. **前端优化**：降低快照轮询频率（从 5秒改为 30秒），使用 WebSocket 推送实时更新
5. **数据库优化**：为 `factor_results` 表添加索引，提升查询速度

### 6.3 长期优化（P2）

6. **广泛使用 DuckDB**：在K线查询和因子计算中使用DuckDB，发挥双库架构优势
7. **添加Redis缓存层**：在内存缓存和SQLite之间，添加Redis缓存（适合分布式部署）
8. **实现增量更新**：只拉取最近N条新数据（而不是全量）

---

## §7 可验证的性能优化目标及测试方案

### 7.1 性能优化目标

| 优化项 | 优化前 | 优化后目标 | 提升倍数 |
|--------|--------|------------|----------|
| 快照请求 | 22秒 | < 100ms（缓存命中） | 220x |
| K线请求（首次） | 1.2秒 | < 100ms（缓存预热） | 12x |
| K线请求（缓存命中） | < 100ms | < 1ms（L1内存缓存） | 100x |
| 因子计算 | 22秒 + 失败 | < 5秒（无锁冲突） | 4x |
| 数据库查询（分析型） | 5-10秒 | < 0.1秒（DuckDB） | 50-100x |

### 7.2 测试方案

**测试1**：**快照缓存效果测试**
- 测试步骤：
  1. 首次调用 `GET /api/v1/market-data/snapshot?codes=SZ.000725`
  2. 记录响应时间（预期：5-22秒）
  3. 立即再次调用相同请求
  4. 记录响应时间（预期：< 100ms）
- 验证标准：第二次请求响应时间 < 100ms

**测试2**：**K线缓存预热效果测试**
- 测试步骤：
  1. 启动服务，触发缓存预热
  2. 调用 `GET /api/v1/market-data/kline?code=SZ.000725&kline_type=K_DAY`
  3. 记录响应时间（预期：< 100ms）
- 验证标准：响应时间 < 100ms

**测试3**：**因子计算数据库锁冲突测试**
- 测试步骤：
  1. 提交多个因子计算任务（超过max_workers）
  2. 监控日志，检查是否有 `database is locked` 错误
  3. 记录所有任务完成时间
- 验证标准：无 `database is locked` 错误，任务完成时间 < 5秒

**测试4**：**DuckDB分析查询性能测试**
- 测试步骤：
  1. 准备大量K线数据（如1只股票1分钟线1年 = 5.7万条）
  2. 分别使用SQLite和DuckDB执行相同的分析查询（如月均成交量）
  3. 记录响应时间
- 验证标准：DuckDB查询时间 < SQLite查询时间的 1/10

---

**文档维护**：本文档随代码同步更新，重大变更请在changelog中记录。
