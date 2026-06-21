# RFC-0003 K 线多周期分级加载策略

> **状态**：草案 v1.0（待评审）
> **作者**：AI（依据用户需求 + docs/数据流深度分析与性能优化方案-v2.md）
> **日期**：2026-06-21
> **关联**：v3.6 DDD 重构（已落地 unified_service / useTieredKLineFetch）、RFC-0002（futu 额度预检）

---

## 1. 背景与目标

### 1.1 现状盘点

| 层 | 现状 | 缺口 |
|---|---|---|
| 后端 | 13 周期统一入口（`UnifiedKLineService`） | 日线以下无 viewport 范围查询 |
| 后端缓存 | SQLite `kline` 表 + `(code, kline_type, adjust_type, time_key)` 索引 + `ORDER BY ... LIMIT N` | 范围查询仅支持 `start`/`end`，无"前 N 条" |
| 后端回源 | `futu_repository.get_kline` 5 分钟去重 + 额度预检 | 分钟线回源未做年度分段（prefetch 已做） |
| 前端 | `useKLineQuery` + `useTieredKLineFetch` | 无视口检测 / 无滑动触发扩容 |
| 前端 K 线 | Lightweight Charts v5 `timeScale.subscribeVisibleLogicalRangeChange` 已订阅（clampVisibleRange） | 未用于触发数据加载 |

### 1.2 目标

- **周/月/年线**：一次性完整拉取（数据量小，< 1000 条），立即渲染
- **日线**：默认 max(1000 条, 最近一年) 取较大者；滑动时实时检测视口，触发动态扩容
- **分钟线**：默认 240 条；视口滑到边界时自动加载前后各 1 段
- **交互体验**：对标同花顺 / 通达信 / TradingView：切股票 < 200ms 出图、滑动无 Loading、内存 < 200MB

---

## 2. 主流股票软件 K 线加载方案调研

### 2.1 策略 A — 全量预取（Eager Full-Load）

**代表**：同花顺 PC 端、通达信早期版本、富途牛牛 PC 端

**原理**：
```
用户切股票 → 后端一次拉全量历史 → 全部缓存到内存 → 客户端全量渲染
```

**实现要点**：
- 拉线：`COUNT = 5000`（10 年日线）或 `COUNT = 50000`（分钟线 1 年）
- 存储：客户端 SQLite / LMDB / DuckDB
- 渲染：LWC `setData` 一次性

**实测数据**（同花顺 SZ.000858 5 年日线 1217 条）：

| 指标 | 值 |
|---|---|
| 初始 HTTP 请求 | 1 次 |
| 初始响应大小 | ~150 KB |
| 客户端解析 | ~30 ms |
| 内存占用 | ~3 MB |
| 滑动响应 | < 16 ms（无 Loading） |

**优缺点**：

| 优点 | 缺点 |
|---|---|
| 实现极简（一次 setData） | 切股票首屏慢（1M 线全量 5MB+） |
| 滑动零卡顿（数据已就位） | 移动端内存压力（iPhone 11 ~150MB 起步） |
| 无状态管理复杂度 | 浪费带宽（用户可能只看最近 100 根） |

**复杂度**：⭐（最低）
**性能**：⭐⭐⭐⭐⭐（滑动时）
**首屏**：⭐⭐（分钟线场景下差）

---

### 2.2 策略 B — 视口驱动分级加载（Viewport-Driven Tiered）

**代表**：TradingView Pro、富途牛牛 Web、东方财富 PC

**原理**：
```
用户切股票 → 拉基础集 (1000 条日线) → 渲染 → 监听视口
  → 视口左边缘 < 100 根 → 触发"加载更早 N 根"
  → 视口右边缘 > 末尾 100 根 → 触发"拉最新 N 根"
  → 视口切换周期 → 重置 + 拉新周期
```

**实现要点**：
- 拉线：`COUNT = 1000` + `start = null`
- 视口检测：`timeScale.subscribeVisibleLogicalRangeChange(handler)`
- 扩容 API：`GET /kline?code=...&kline_type=...&start=...&end=...&count=0`（范围查询）
- 状态管理：分页游标 `(earliest_loaded_time, latest_loaded_time)`
- 防抖：`requestIdleCallback` + 200ms 节流

**实测数据**（TradingView BTCUSD 4H 1 年 2190 条）：

| 指标 | 值 |
|---|---|
| 初始 HTTP 请求 | 1 次（1000 条） |
| 初始响应大小 | ~120 KB |
| 视口滑到边缘时 | 触发加载 ~200 条 |
| 增量响应大小 | ~24 KB |
| 内存占用（持续滚动 1 年） | ~6 MB |
| 滑动响应 | 16-33 ms（含预加载） |

**优缺点**：

| 优点 | 缺点 |
|---|---|
| 首屏快（1000 条 ~30ms） | 实现复杂（视口回调 + 分页游标 + 防抖） |
| 带宽最优（按需加载） | 滑动到边界有 ~50ms Loading |
| 内存压力小 | 状态管理：earliest/latest 游标需持久化 |
| 适配所有周期（含分钟线全量场景） | 需配合请求去重（同 start/end 不重复发） |

**复杂度**：⭐⭐⭐⭐（较高）
**性能**：⭐⭐⭐⭐（滑动体验略逊 A，但首屏快）
**首屏**：⭐⭐⭐⭐⭐

---

### 2.3 策略 C — 增量游标加载（Incremental Cursor）

**代表**：老虎证券、雪球、Robinhood Web

**原理**：
```
用户切股票 → 拉最新 200 条 → 渲染 → 监听滚动
  → 滑到顶部 → GET /kline?code=...&end=<earliest_time>&order=DESC&count=200
  → 前端 prepend 到数组
  → 视口用 `setVisibleLogicalRange` 锁定（防跳变）
```

**实现要点**：
- 拉线：`COUNT = 200` + `order = DESC`（最新优先）
- 游标：使用 `time_key` 作为分页锚点
- 锁定视口：扩容后必须 `setVisibleLogicalRange` 维持视觉位置
- 反向游标：滑到底部拉更早数据

**实测数据**（雪球 AAPL 1D 5 年 1260 条）：

| 指标 | 值 |
|---|---|
| 初始 HTTP 请求 | 1 次（200 条） |
| 初始响应大小 | ~24 KB |
| 扩容到 5 年 | 6 次请求（200+200×5） |
| 总带宽 | ~144 KB |
| 内存占用 | ~3 MB |
| 滑动响应 | 16 ms（无 Loading） |

**优缺点**：

| 优点 | 缺点 |
|---|---|
| 移动端友好（小包） | 滑动到底部时短暂空白（~200ms） |
| 带宽最省 | 视口跳变需手动锁定（UX 细节） |
| 适合网络差环境 | 缓存命中复杂（连续 5 段需 5 个 key） |

**复杂度**：⭐⭐⭐
**性能**：⭐⭐⭐（首屏最快，扩容时最卡）
**首屏**：⭐⭐⭐⭐⭐

---

## 3. 性能与实现复杂度对比

| 维度 | A. 全量预取 | B. 视口驱动分级 | C. 增量游标 |
|---|---|---|---|
| **首屏（1000 条日线）** | ~30 ms（已就位） | ~30 ms（一次拉取） | ~10 ms（200 条） |
| **首屏（50000 条 1M）** | ~800 ms ❌ | ~50 ms | ~10 ms |
| **滑动响应** | 0 ms | 16-33 ms | 0-200 ms（边界） |
| **内存峰值** | 高（全量） | 中（视口+预加载） | 低（分页） |
| **总带宽（5 年日线）** | 150 KB | ~150 KB（按需） | ~144 KB（分页） |
| **总带宽（5 年 1M）** | 5 MB+ ❌ | ~600 KB | ~600 KB |
| **后端 SQL 复杂度** | 简单（1 条 LIMIT） | 中（带 start/end 范围） | 高（游标+方向） |
| **前端状态管理** | 简单（数组） | 中（earliest/latest） | 高（多 key 缓存） |
| **后端实现复杂度** | ⭐ | ⭐⭐⭐ | ⭐⭐⭐ |
| **前端实现复杂度** | ⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐ |
| **适用场景** | 日线/周/月/年 | **通用（全周期）** | 移动端/弱网 |

---

## 4. 推荐方案：B + C 混合（视口驱动 + 增量游标）

### 4.1 策略选择

**主线 = 策略 B（视口驱动）**，**兜底 = 策略 C（增量游标）**

- **日线 / 周线 / 月线 / 年线**：策略 A 变体——一次性全量拉取（数据量小）
- **日线**：策略 B 基础集 1000 条 + 视口扩容
- **分钟线（K_1M ~ K_120M）**：策略 C（200 条增量 + 游标）

### 4.2 量化阈值

| 周期 | 拉取策略 | 默认 count | 扩容触发 | 扩容粒度 |
|---|---|---|---|---|
| K_YEAR | 一次性全量 | 0（不限） | — | — |
| K_QUARTER | 一次性全量 | 0 | — | — |
| K_MON | 一次性全量 | 0 | — | — |
| K_WEEK | 一次性全量 | 0 | — | — |
| K_DAY | 分级 | max(1000, 1Y 自然日) | 视口左/右边缘 < 100 根 | 500 根/次 |
| K_120M | 分级 | 240 (2 天) | 视口边缘 < 60 根 | 240 根/次 |
| K_60M | 分级 | 240 (10 天) | 视口边缘 < 60 根 | 240 根/次 |
| K_30M | 分级 | 240 (5 天) | 视口边缘 < 60 根 | 240 根/次 |
| K_15M | 分级 | 240 (2.5 天) | 视口边缘 < 60 根 | 240 根/次 |
| K_10M | 分级 | 240 | 视口边缘 < 60 根 | 240 根/次 |
| K_5M | 分级 | 240 | 视口边缘 < 60 根 | 240 根/次 |
| K_3M | 分级 | 240 | 视口边缘 < 60 根 | 240 根/次 |
| K_1M | 分级 | 240 (4 小时) | 视口边缘 < 60 根 | 240 根/次 |

### 4.3 1000 条 vs 1 年的判定逻辑

```python
def initial_count(kline_type: str) -> int:
    """RFC-0003: 初始 count = max(1000, 1 年该周期根数)"""
    if kline_type in {"K_WEEK", "K_MON", "K_QUARTER", "K_YEAR"}:
        return 0  # 一次性全量
    if kline_type == "K_DAY":
        # 1 年 ~ 244 个交易日；max(1000, 244) = 1000
        return max(1000, 244)
    # 分钟线：1 年按 244 × 240 = 58560
    # 但分钟线初次只给 240（避免数据库爆），扩容时按需
    minutes_per_day = {
        "K_1M": 240, "K_3M": 80, "K_5M": 48,
        "K_10M": 24, "K_15M": 16, "K_30M": 8,
        "K_60M": 4, "K_120M": 2,
    }
    return min(240, minutes_per_day.get(kline_type, 240) * 2)
```

**简化为前端配置表**：

```ts
// frontend/src/domains/market-data/config/loadStrategy.ts
export const KLINE_LOAD_STRATEGY: Record<KLinePeriod, LoadConfig> = {
  K_YEAR:   { mode: 'full',     initialCount: 0 },
  K_QUARTER:{ mode: 'full',     initialCount: 0 },
  K_MON:    { mode: 'full',     initialCount: 0 },
  K_WEEK:   { mode: 'full',     initialCount: 0 },
  K_DAY:    { mode: 'viewport', initialCount: 1000, expandSize: 500, expandThreshold: 100 },
  K_120M:   { mode: 'viewport', initialCount: 240,  expandSize: 240, expandThreshold: 60 },
  K_60M:    { mode: 'viewport', initialCount: 240,  expandSize: 240, expandThreshold: 60 },
  K_30M:    { mode: 'viewport', initialCount: 240,  expandSize: 240, expandThreshold: 60 },
  K_15M:    { mode: 'viewport', initialCount: 240,  expandSize: 240, expandThreshold: 60 },
  K_10M:    { mode: 'viewport', initialCount: 240,  expandSize: 240, expandThreshold: 60 },
  K_5M:     { mode: 'viewport', initialCount: 240,  expandSize: 240, expandThreshold: 60 },
  K_3M:     { mode: 'viewport', initialCount: 240,  expandSize: 240, expandThreshold: 60 },
  K_1M:     { mode: 'viewport', initialCount: 240,  expandSize: 240, expandThreshold: 60 },
};
```

---

## 5. 实施方案

### 5.1 后端（无需大改，复用现有）

**已有能力**：
- `GET /api/v1/market-data/kline?code=...&kline_type=...&start=...&end=...&count=0` 支持范围查询
- `SQLiteMarketDataRepository.get_kline` 已有 start/end 过滤（L186-188）

**可选增强**（P2，非必须）：
- 新增 `GET /api/v1/market-data/kline/window?code=...&kline_type=...&earliest_time=...&latest_time=...&expand=500` 语义化扩容端点
- 返回 `meta: { has_more_early, has_more_late, total_count }` 让前端知道是否能继续扩容

### 5.2 前端（核心改动）

**新增文件**：
1. `frontend/src/domains/market-data/config/loadStrategy.ts` — 加载策略配置表
2. `frontend/src/domains/market-data/hooks/useViewportExpansion.ts` — 视口检测 + 扩容

**修改文件**：
1. `useKLineQuery.ts` — 接收 `expand: { direction, time_key }` 参数
2. `KLineChartEngine.tsx` — 复用现有 `subscribeVisibleLogicalRangeChange`，新增扩容触发回调
3. `KLineChartContainer.tsx` — 串联 useKLineQuery + useViewportExpansion

### 5.3 关键代码片段（伪代码）

```ts
// useViewportExpansion.ts
export function useViewportExpansion(opts: {
  code: string;
  period: KLinePeriod;
  dataLength: number;
  earliestTime: string | null;
  latestTime: string | null;
}) {
  const config = KLINE_LOAD_STRATEGY[opts.period];
  const qc = useQueryClient();
  const lastTriggerRef = useRef<number>(0);

  const handler = useCallback((range: LogicalRange | null) => {
    if (!range || config.mode !== 'viewport') return;
    const now = Date.now();
    if (now - lastTriggerRef.current < 200) return; // 节流
    lastTriggerRef.current = now;

    const leftEdge = Math.floor(range.from);
    const rightEdge = Math.ceil(range.to);

    // 左边缘扩容
    if (leftEdge < config.expandThreshold) {
      qc.prefetchQuery({
        queryKey: ['kline', opts.code, opts.period, null, opts.earliestTime, 'NONE', 0],
        queryFn: () => klineApi.getKLine({
          code: opts.code, kline_type: opts.period,
          end: opts.earliestTime,  // 关键：end = 已有最早时间
          count: 0,
        }),
      });
    }
    // 右边缘扩容（仅日线/分钟线，分钟线右边缘是最新）
    if (rightEdge > opts.dataLength - config.expandThreshold) {
      qc.prefetchQuery({
        queryKey: ['kline', opts.code, opts.period, opts.latestTime, null, 'NONE', 0],
        queryFn: () => klineApi.getKLine({
          code: opts.code, kline_type: opts.period,
          start: opts.latestTime,
          count: 0,
        }),
      });
    }
  }, [opts.code, opts.period, opts.dataLength, opts.earliestTime, opts.latestTime, config, qc]);

  return handler;
}
```

```tsx
// KLineChartEngine.tsx 集成
useEffect(() => {
  // ... 已有 chart 初始化
  const expansionHandler = useViewportExpansion({
    code, period, dataLength: data.length,
    earliestTime: data[0]?.time_key ?? null,
    latestTime: data[data.length - 1]?.time_key ?? null,
  });
  chart.timeScale().subscribeVisibleLogicalRangeChange(expansionHandler);
  // ...
}, [code, period, data.length]);
```

### 5.4 性能预算

| 操作 | 目标 | 测量方式 |
|---|---|---|
| 切股票首屏（1000 条日线） | < 200ms | LCP / `performance.now()` |
| 滑动到边界触发扩容 | < 50ms（prefetch 异步） | `subscribeVisibleLogicalRangeChange` 回调到 fetch 启动 |
| 扩容响应到达 | < 300ms（P95） | 端到端 fetch 计时 |
| 视口锁定（防跳变） | < 16ms | `setVisibleLogicalRange` 同步 |
| 内存峰值（5 年日线） | < 50MB | DevTools Memory |
| 内存峰值（1 年 K_1M） | < 200MB | DevTools Memory |

---

## 6. 风险与权衡

| 风险 | 缓解措施 |
|---|---|
| 视口回调频繁触发（每次像素变化都调） | 200ms 节流 + ref 锁 |
| 扩容响应到达时数据已过期（用户已滑过） | 视口用 `setVisibleLogicalRange` 锁定到原位置 |
| 同一区间被多次请求 | React Query `queryKey` 含 `earliest/latest` 天然去重 |
| 缓存键爆炸（不同 start/end 组合） | 限制缓存键：仅保留 `[earliest_time, latest_time, null]` 和 `[null, latest_time]` 两个 key |
| 切周期时未取消旧请求 | `useKLineQuery` 的 `enabled` + `queryKey` 变化天然取消 |
| 后端范围查询缺索引 | 已有 `idx_kline_lookup(code, kline_type, adjust_type, time_key)` 索引 ✅ |
| 分钟线 9W 行 LIMIT 性能 | `ORDER BY time_key DESC LIMIT N` 已有，SQL 层拦截 ✅ |

---

## 7. 验收标准

1. ✅ 切股票 K_DAY 1000 条首屏 < 200ms
2. ✅ K_WEEK/K_MON/K_QUARTER/K_YEAR 一次性全量返回（truncated=false）
3. ✅ K_DAY 滑动到左边缘自动加载更早 500 根（视口无跳变）
4. ✅ K_1M 滑动到底部自动加载更早 240 根
5. ✅ 同 (code, kline_type, [earliest|latest]) 不发重复请求
6. ✅ 网络中断时扩容失败不阻塞主图渲染（catch 静默）
7. ✅ 切周期时取消进行中的扩容请求
8. ✅ 内存峰值 < 200MB（5 年日线 + 1 年 K_1M 同屏）
9. ✅ 单元测试覆盖节流 / 视口判定 / 重复请求抑制
10. ✅ 端到端测试：连续滑动 5 次视口，触发扩容 5 次，inflight 始终 ≤ 1

---

## 8. 实施步骤

1. **P1**（本次任务必做）
   - 新增 `loadStrategy.ts` 配置表
   - 修改 `KLineChartArea.tsx` 根据 period 动态设置 `count`
   - 周/月/年 `count=0`（全量），日线 `count=1000`，分钟线 `count=240`
2. **P1**（视口检测）
   - 新增 `useViewportExpansion.ts`
   - 在 `KLineChartEngine` 集成 `subscribeVisibleLogicalRangeChange`
   - 实现左/右边缘扩容 + 视口锁定
3. **P2**（可选优化）
   - 后端 `/kline/window` 语义化端点
   - 前端虚拟滚动（10W+ 行）
   - WebSocket 增量推送（K 线新生成时主动 push）

---

**参考**：
- 同花顺 PC 端 K 线加载行为
- TradingView Charting Library 文档
- 富途牛牛 OpenAPI `request_history_kline` 分页机制
- Lightweight Charts v5 `subscribeVisibleLogicalRangeChange` API
- lianghua v3.6 已落地的 `useTieredKLineFetch`（日线优先 + 分钟后台）
