# 数据流分析 — K线控制面板

> 文档版本：v1.0  
> 更新时间：2026-06-21  
> 范围：从前端 UI 点击到后端数据库（K线数据加载全流程）

---

## §1 概述

K线控制面板是系统的核心视图，负责展示股票的K线图表、因子评分、交易标记等。本文档详细描述从用户点击股票到K线图表渲染的完整数据流。

### 1.1 核心组件层级

```
AppLayout
 └─ CenterPanel
     └─ KLineWorkspace
         ├─ KLineChartArea
         │   └─ KLineChartContainer
         │       └─ KLineChartEngine (纯渲染引擎)
         ├─ StrategyPanel
         └─ FactorPanel
```

### 1.2 数据流总览图

```
用户点击股票
    │
    ▼
StockSearch.onSelectStock(code)
    │
    ▼
URL 更新 → useLocation() 捕获 → useGlobalStore.currentDomain 更新
    │
    ▼
KLineWorkspace 重渲染 → KLineChartArea 挂载
    │
    ▼
KLineChartContainer 挂载
    │
    ├─ useKLineQuery() → React Query → GET /api/v1/market-data/kline
    │                                       │
    │                                       ▼
    │                             后端 get_kline()
    │                                       │
    │                                       ├─ SQLiteMarketDataRepository.get_kline()
    │                                       │       │
    │                                       │       ├─ 缓存命中 → 直接返回 DataFrame
    │                                       │       └─ 缓存未命中 → 自动回源 futu-api
    │                                       │
    │                                       ▼
    │                             返回 JSON → 前端 React Query 缓存
    │
    ▼
data 就绪 → KLineChartEngine 渲染图表
```

---

## §2 前端数据流详解

### 2.1 股票选择（入口）

**文件**：`frontend/src/domains/market-data/components/StockSearch.tsx`

```typescript
// 用户点击搜索结果中的股票
onSelectStock(code: string) => {
  // 1. 更新全局 store
  useGlobalStore.getState().setCurrentDomain(code);
  
  // 2. 触发 URL 更新（可选，取决于实现）
  // navigate(`/stock/${code}`);
}
```

**数据流**：
1. 用户在地址栏输入股票代码或点击搜索结果
2. `StockSearch` 组件调用 `onSelectStock(code)`
3. 更新 `useGlobalStore.currentDomain = code`
4. URL 通过 `useLocation()` 同步更新

### 2.2 周期切换

**文件**：`frontend/src/domains/market-data/components/KLinePeriodSelector.tsx`

```typescript
// 用户点击周期按钮（如"日线"、"5分钟"）
onPeriodChange(period: KLinePeriod) => {
  // 更新 URL 参数或组件 state
  setCurrentPeriod(period);
}
```

**支持的周期**（来自 `backend/config/kline.py`）：

| 周期键 | futu-api 类型 | 说明 |
|---------|----------------|------|
| `1m` | `K_1M` | 1分钟 |
| `5m` | `K_5M` | 5分钟 |
| `15m` | `K_15M` | 15分钟 |
| `30m` | `K_30M` | 30分钟 |
| `60m` | `K_60M` | 60分钟 |
| `day` | `K_DAY` | 日线（默认） |
| `week` | `K_WEEK` | 周线 |
| `month` | `K_MON` | 月线 |

### 2.3 数据获取（React Query Hook）

**文件**：`frontend/src/domains/market-data/hooks/useKLineQuery.ts`

```typescript
export function useKLineQuery(params: GetKLineParams | null) {
  return useQuery({
    queryKey: ['kline', params?.code, params?.kline_type, ...],
    queryFn: () => klineApi.getKLine(params),
    enabled: !!params && !!params.code,  // 条件启用
    staleTime: 60_000,                 // 1分钟内不重新获取
    gcTime: 5 * 60_000,              // 5分钟后垃圾回收
  });
}
```

**关键行为**：
- `enabled` 为 `false` 时，不会发起网络请求
- `staleTime` 内，数据被认为是"新鲜的"，不会重新获取
- 缓存 key 包含 `code + kline_type + start + end + adjust + count`，参数变化自动重新获取

### 2.4 分层预取（Tiered Prefetch）

**文件**：`frontend/src/domains/market-data/hooks/useTieredKLineFetch.ts`

**设计目标**：解决分钟级K线数据量大、加载慢的问题。

**流程**：
1. 组件挂载时，检查该股票是否有未完成的预取任务
2. 如果有，恢复轮询进度
3. 如果没有，提交新的分层预取任务：
   - **立即返回**：日线数据（K_DAY）直接返回，图表可立即渲染
   - **后台加载**：分钟数据（K_1M/K_5M等）分段拉取，通过 WebSocket 推送进度

**API 调用序列**：
```
1. GET  /api/v1/market-data/kline/fetch-tasks/{code}  → 检查历史任务
2. POST /api/v1/market-data/kline/fetch-tiered          → 提交预取任务
3. GET  /api/v1/market-data/kline/fetch-progress/{id} → 轮询进度（1.5秒间隔）
4. WS   /ws                                          → 接收完成通知
```

### 2.5 数据渲染（KLineChartEngine）

**文件**：`frontend/src/domains/market-data/engine/KLineChartEngine.tsx`

```typescript
// 接收 useKLineQuery 返回的 data
<KLineChartEngine
  data={data}           // KLineDataPoint[]
  chartType={chartType}  // 'candle' | 'line' | 'bar'
  marketId={marketId}   // 'ashare' | 'hkstock' | 'usstock'
  height={height}
  markers={tradeMarkers}
  markerProviders={[factorProvider, strategyProvider]}
  showVolume={true}
  showGrid={true}
  crosshairMagnet={true}
/>
```

**渲染流程**：
1. Lightweight Charts 初始化（v5 Primitive API）
2. 数据格式转换（`KLineDataPoint` → Lightweight Charts 格式）
3. 创建主图表 + 成交量副图
4. 注册 `CrosshairMove` 事件 → 更新顶部信息栏
5. 注册 `MarkerProvider` → 绘制因子评分标记、策略信号标记

---

## §3 后端数据流详解

### 3.1 API 路由层

**文件**：`backend/presentation/api/v1/market_data.py`

#### 3.1.1 获取K线端点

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
    df = svc.repository.get_kline(code, kline_type, start, end, adjust)
    if count > 0:
        df = df.tail(count)
    return api_success({"rows": to_json_safe(df.to_dict("records")), ...})
```

**关键**：`svc.repository.get_kline()` 是仓储接口方法，具体实现在基础设施层。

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

## §4 K线周期加载策略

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

**场景**：用户从日线切换到5分钟线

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

## §5 性能分析与优化建议

### 5.1 当前性能瓶颈

根据日志分析（`日志.txt`），发现以下性能问题：

#### 5.1.1 慢请求（> 1秒）

| 端点 | 响应时间 | 原因 |
|------|----------|------|
| `GET /api/v1/market-data/snapshot` | **22秒** | 直接调用 futu-api，无本地缓存 |
| `GET /api/v1/signal/score/{code}` | **22秒** | 触发因子计算，后台写入数据库导致锁冲突 |
| `GET /api/v1/market-data/kline` | 1.2秒 | 首次加载，回源 futu-api |

#### 5.1.2 数据库锁冲突

**错误日志**：
```
sqlite3.OperationalError: database is locked
```

**原因分析**：
1. 因子计算在后台线程池运行（`FactorAsyncService`）
2. 每个因子计算完成后，写入 `factor_results` 表
3. 同时，K线查询、快照查询等也需要访问数据库
4. SQLite 不支持并发写入，导致锁冲突

**解决方案**：
1. **使用 WAL 模式**（Write-Ahead Logging）
   ```python
   # 在 SQLite 连接时设置
   conn.execute("PRAGMA journal_mode=WAL")
   conn.execute("PRAGMA busy_timeout=5000")  # 5秒超时
   ```
2. **读写分离**：查询用只读连接，写入用独立连接
3. **批量写入**：因子计算结果缓存到内存，定期批量写入

### 5.2 优化建议

#### 5.2.1 快照缓存（解决 22秒问题）

**问题**：`/api/v1/market-data/snapshot` 每次都调用 futu-api，无本地缓存。

**解决方案**：
1. 在后端实现快照缓存（Redis 或 SQLite）
2. 缓存 TTL 设为 1 秒（实时行情允许1秒延迟）
3. 前端轮询间隔改为 5 秒

**实现示例**：
```python
# 在 FutuMarketDataRepository 中添加缓存
class FutuMarketDataRepository:
    def __init__(self):
        self._snapshot_cache = {}  # {code: (timestamp, data)}
        self._cache_ttl = 1  # 1秒 TTL
    
    def get_snapshot(self, codes):
        # 1. 检查缓存
        now = time.time()
        cached_data = []
        missing_codes = []
        for code in codes:
            if code in self._snapshot_cache:
                ts, data = self._snapshot_cache[code]
                if now - ts < self._cache_ttl:
                    cached_data.append(data)
                    continue
            missing_codes.append(code)
        
        # 2. 只拉取缺失的
        if missing_codes:
            new_data = self._futu.get_market_snapshot(missing_codes)
            for d in new_data:
                self._snapshot_cache[d.code] = (now, d)
                cached_data.append(d)
        
        return cached_data
```

#### 5.2.2 因子计算优化（解决数据库锁冲突）

**方案1**：使用 WAL 模式
```python
# 在 infrastructure/market_data/repositories.py 中添加
class SQLiteFactorResultRepository:
    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA journal_mode=WAL")  # 启用 WAL
        conn.execute("PRAGMA busy_timeout=5000")  # 5秒忙等待
        return conn
```

**方案2**：批量写入
```python
# 在 applications/factor/async_service.py 中修改
class FactorAsyncService:
    def __init__(self):
        self._pending_results = []  # 内存缓存
        self._batch_size = 100      # 每100条批量写入
    
    def _run_task(self, task):
        # ... 计算因子 ...
        
        # 不直接写入，先缓存到内存
        self._pending_results.append(result)
        
        # 达到批量大小，一次性写入
        if len(self._pending_results) >= self._batch_size:
            self._flush_results()
    
    def _flush_results(self):
        with self._results._connect() as conn:
            # 批量插入
            conn.executemany(
                "INSERT OR REPLACE INTO factor_results ...",
                self._pending_results
            )
            conn.commit()
        self._pending_results.clear()
```

#### 5.2.3 K线数据预加载

**问题**：首次加载某只股票的分钟线数据很慢（需要去 futu-api 拉取）。

**解决方案**：
1. **用户常用股票列表**：预加载到本地缓存
2. **增量更新**：只拉取最近N条新数据（而不是全量）
3. **压缩传输**：K线数据用 msgpack 或 protobuf 替代 JSON

---

## §6 常见问题排查

### 6.1 K线图表不显示

**排查步骤**：
1. 检查前端控制台：`useKLineQuery` 是否返回数据
2. 检查网络请求：`GET /api/v1/market-data/kline` 是否成功
3. 检查后端日志：是否有异常
4. 检查数据库：`SELECT COUNT(*) FROM kline WHERE code='SZ.000725' AND kline_type='K_DAY'`

### 6.2 周期切换后数据不更新

**可能原因**：
1. React Query 缓存未失效
2. `queryKey` 没有包含周期参数
3. 后端返回了错误的数据

**解决方法**：
```typescript
// 确保 queryKey 包含周期
useQuery({
  queryKey: ['kline', code, period],  // period 变化会触发重新获取
  // ...
})
```

### 6.3 因子评分显示不正确

**排查步骤**：
1. 检查 `useFactorScore` 是否返回数据
2. 检查后端因子计算任务是否完成
3. 检查 `FactorMarkerProvider` 是否正确注册到 `KLineChartEngine`

---

## §7 总结

### 7.1 数据流关键点

1. **前端**：React Query 管理缓存，条件启用避免无效请求
2. **后端**：优先读 SQLite 缓存，缓存缺失时回源 futu-api
3. **分层预取**：日线立即返回，分钟数据后台加载
4. **WebSocket**：推送因子计算进度、K线更新通知

### 7.2 性能优化优先级

1. **P0**：快照缓存（解决 22秒问题）
2. **P0**：数据库锁冲突（WAL 模式 + 批量写入）
3. **P1**：K线数据预加载（常用股票）
4. **P2**：压缩传输（msgpack / protobuf）

### 7.3 下一步行动

- [ ] 实现快照缓存（TTL 1秒）
- [ ] 启用 SQLite WAL 模式
- [ ] 因子计算结果批量写入
- [ ] 优化 K线数据增量更新逻辑

---

**文档维护**：本文档随代码同步更新，重大变更请在 changelog 中记录。
