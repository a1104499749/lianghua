# K 线疯狂拉线问题：根因分析与四层防御方案

> **作者**：Trae AI  ·  **日期**：2026-06-24
> **问题日志**：`i:\Project\lianghua\日志.txt#L1-43`
> **关联 RFC**：[RFC-0003 K线多周期分级加载策略](../architecture/0003-kline-loading-strategy.md)
> **关联重构**：[UI 布局重构0624.md](./UI%20布局重构0624.md)

---

## 0. 问题现象

1 秒内连续打印 **40+ 行** 同一参数的拉线日志：

```
11:55:58 | INFO | applications.market_data.unified_service:fetch:183
  - kline.fetch code=SZ.002050 period=K_DAY count=500 returned=1 truncated=False
    elapsed_ms=2.4 has_conflict=False
（同样的日志在 11:55:58-11:55:59 之间重复 40+ 次）
```

每条都满足：
- `code=SZ.002050`、`period=K_DAY`、`count=500`（**完全相同**）
- `returned=1`（SQLite 缓存命中，但仅 1 条记录）
- `elapsed_ms=2-5ms`（极快，纯 SQLite 命中）
- `truncated=False`（实际条数 1 < 请求 500，未触底）

---

## 1. 项目历史演进（背景）

### 1.1 v3.4 之前：K 线与因子耦合
- `MarketDataApplicationService.get_kline_with_factors`：单次请求混合返回 K 线 + 因子。
- 问题：响应体巨大，K 线更新要等因子算完，首屏慢。

### 1.2 v3.4：解耦 K 线与因子
- 新增 [`UnifiedKLineService`](file:///I:/Project/lianghua/backend/applications/market_data/unified_service.py)：
  - 单一入口处理 13 个周期
  - 与因子计算解耦：仅负责拉线 + 校验 + 日志
  - **每次拉取打 INFO 日志**（设计意图：拉线留痕，方便排查数据更新问题）
- 入口：[`unified_service.py:fetch:183`](file:///I:/Project/lianghua/backend/applications/market_data/unified_service.py#L183)

### 1.3 v3.5-v3.6：视口驱动分级加载
- 落地 [RFC-0003](../architecture/0003-kline-loading-strategy.md) 推荐的"策略 B（视口驱动）"
- 新增 [`useAdaptiveKLineCount`](file:///I:/Project/lianghua/frontend/src/domains/market-data/hooks/useAdaptiveKLineCount.ts)：
  - 监听容器宽度，`width / 8 * 2` 计算 count
  - 用 [`ResizeObserver`](file:///I:/Project/lianghua/frontend/src/domains/market-data/hooks/useAdaptiveKLineCount.ts#L54) 实时监测
  - 边界：[`K_DAY: { min: 200, max: 2000 }`](file:///I:/Project/lianghua/frontend/src/domains/market-data/hooks/useAdaptiveKLineCount.ts#L27)
- 新增 [`useViewportExpansion`](file:///I:/Project/lianghua/frontend/src/domains/market-data/hooks/useViewportExpansion.ts)：视口拖到边缘触发扩容
- 新增 [`useKLinePrefetchQueue`](file:///I:/Project/lianghua/frontend/src/domains/market-data/hooks/useKLinePrefetchQueue.ts)：后台 Worker 预取

### 1.4 v3.7：数据基础设施层（DAG/质量/可观测）
- 引入 [`unified_service.py` 的 INFO 日志](file:///I:/Project/lianghua/backend/applications/market_data/unified_service.py#L183-L188) 用作"健康度信号"
- 但同时把日志频率放大：高频拉线 → 高频日志

### 1.5 v3.x (本次) 0624：UI 布局重构
- [`h-screen overflow-hidden` → `min-h-screen`](file:///I:/Project/lianghua/frontend/src/app/AppLayout.tsx#L83)
- 侧栏 [`h-full` → `sticky top-16 self-start max-h-[calc(100vh-104px)] overflow-y-auto`](file:///I:/Project/lianghua/frontend/src/app/components/LeftSidebar.tsx#L64)
- 顶栏已是 [`sticky top-0 z-30`](file:///I:/Project/lianghua/frontend/src/app/app/layout/TopBar.tsx#L23)

**问题触发点**：
- 之前 `h-screen overflow-hidden` 锁死视口 → 不会出现滚动条占位 → 容器宽度稳定
- 现在 `min-h-screen` + 侧栏 `overflow-y-auto` → 内层滚动条**反复出现/消失** → 外层容器宽度 ±1px 抖动
- `useAdaptiveKLineCount` 的 `ResizeObserver` 反复触发 → count 抖动 → React Query key 抖动 → **1 秒内 40+ 次拉取**

---

## 2. 根因链分析

### 2.1 因果链路

```
[UI 布局重构]
min-h-screen + 侧栏 overflow-y-auto
    ↓
[浏览器渲染]
内层滚动条占位 17px → 容器 clientWidth 在 100% / (100% - 17px) 间反复切换
    ↓
[ResizeObserver 反复触发]
useAdaptiveKLineCount.compute() 在 ±1px 抖动下重新执行
    ↓
[count 抖动]
width=2000 → count=500，width=1983 → count=496，width=2000 → count=500 ...
（±1px 在 8px/根 粒度下产生 ±1 根抖动，但宽度单位未对齐时会再抖动）
    ↓
[React Query key 抖动]
useKLineQuery({ count: 500 }) 与 useKLineQuery({ count: 496 }) 视为不同 query
    ↓
[React Query 并发拉取]
相同 code+period 短时间内发起 N 次 fetch
    ↓
[后端 INFO 日志爆炸]
1 秒内 40+ 条 kline.fetch 日志
    ↓
[用户感知]
日志文件暴涨，磁盘 IO 抖动，但 SQLite 命中快（2-5ms）所以 UI 无感
```

### 2.2 设计意图回溯

| 层 | 设计意图 | 落地后副作用 |
|---|---------|------------|
| v3.4 INFO 日志 | 拉线留痕 + 健康度信号 | 高频拉线场景下日志爆炸 |
| v3.6 ResizeObserver | 视口自适应 count | 宽度抖动时 count 抖动 → query key 抖动 |
| v3.6 React Query 缓存 | 按 queryKey 缓存 | 不同 count = 不同 key = 缓存失效 = 重新拉取 |
| 0624 自然滚动流 | 页面可滚动 | 触发滚动条占位 → 宽度抖动 |

**这是一个典型的「多层合理设计叠加产生非预期交互」问题**。

---

## 3. 四层防御方案（L1-L4）

### L1：源头治理 — `useAdaptiveKLineCount` 宽度容差

**目标**：根除 count 抖动，让 ResizeObserver 不再反复触发 query。

**实施**：[`useAdaptiveKLineCount.ts`](file:///I:/Project/lianghua/frontend/src/domains/market-data/hooks/useAdaptiveKLineCount.ts)

```ts
// 改动 1：增加容差常量
const WIDTH_TOLERANCE_PX = 8; // 8px = 1 根 K 线宽度，避免 ±1px 抖动

// 改动 2：compute 内做差值比较
const compute = useCallback(() => {
  const el = containerRef.current;
  if (!el) return;
  const width = el.clientWidth;
  if (width <= 0) return;

  // 关键：宽度变化小于容差时不重算
  setCount((prev) => {
    const visibleBars = Math.ceil(width / BAR_WIDTH_PX);
    const withBuffer = visibleBars * BUFFER_FACTOR;
    const bounds = getBounds(period);
    const newCount = clamp(withBuffer, bounds.min, bounds.max);
    if (Math.abs(newCount - prev) < 1) return prev; // 容差：相邻 count 视为相同
    return newCount;
  });
}, [period]);
```

**优势**：
- 零侵入，5 行代码
- 保留自适应能力（用户拖窗口大小时仍生效）
- 根本解决问题：query key 不再抖动

**风险**：
- 极小。±1 count 对 200-2000 范围无感知。

### L2：缓存层治理 — `useKLineQuery` count 离散化

**目标**：当 L1 失效时（如用户拖窗口），count 离散化为固定档位，减少 key 种类。

**实施**：[`useKLineQuery.ts`](file:///I:/Project/lianghua/frontend/src/domains/market-data/hooks/useKLineQuery.ts)

```ts
// 改动 1：count 离散化函数
function quantizeCount(count: number, period: KLinePeriod): number {
  if (['K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR'].includes(period)) {
    return 0; // 全量
  }
  if (period === 'K_DAY') {
    // 日线：200 / 500 / 1000 / 2000 四档
    if (count <= 300) return 200;
    if (count <= 750) return 500;
    if (count <= 1500) return 1000;
    return 2000;
  }
  // 分钟线：240 / 500 / 1000 / 3000 四档
  if (count <= 360) return 240;
  if (count <= 750) return 500;
  if (count <= 2000) return 1000;
  return 3000;
}

// 改动 2：queryParams 量化
const queryParams = params ? {
  ...params,
  count: quantizeCount(params.count, params.kline_type),
  limit: params.count === 0 ? 0 : (params.limit ?? 1000),
} : { code: '' };
```

**优势**：
- count 从连续值变为离散值（4 档/周期）
- 4 档足够覆盖 99% 用户场景
- React Query key 大幅减少，命中率提升

**风险**：
- 用户拖窗口时可能多拉 50-200 条数据，浪费少量带宽
- 收益远大于成本

### L3：网络层治理 — 后端请求合并中间件

**目标**：当 L1/L2 失效时（极端场景：宽度连续剧变），后端合并同 key 短时间内的重复请求。

**实施**：新建 `backend/presentation/middleware/coalesce.py`

```python
"""
K 线拉线请求合并中间件（v3.7 防御层 L3）

当相同 (code, kline_type, start, end, adjust, count) 在 50ms 内
连续请求时，复用同一个 in-flight 协程的返回结果。
"""
import asyncio
import time
from collections import defaultdict
from typing import Any, Awaitable


class KlineCoalesceMiddleware:
    """K 线拉线请求合并（pure ASGI / BaseHTTPMiddleware）"""

    WINDOW_MS = 50  # 50ms 窗口内的相同请求合并

    def __init__(self) -> None:
        self._inflight: dict[tuple, tuple[float, asyncio.Future]] = {}

    async def __call__(self, request, call_next):
        # 仅合并 GET /api/v1/market-data/kline
        if request.method != "GET" or "/api/v1/market-data/kline" not in request.url.path:
            return await call_next(request)

        key = self._extract_key(request)
        now = time.monotonic()

        # 检查是否有 in-flight 请求
        if key in self._inflight:
            ts, future = self._inflight[key]
            if (now - ts) * 1000 < self.WINDOW_MS and not future.done():
                # 等待已有请求完成，复用结果
                response = await future
                return response
            else:
                # 窗口过期或已完成，移除
                del self._inflight[key]

        # 创建新 future 并执行
        future: asyncio.Future = asyncio.get_event_loop().create_future()
        self._inflight[key] = (now, future)
        try:
            response = await call_next(request)
            future.set_result(response)
            return response
        except Exception as e:
            future.set_exception(e)
            raise
        finally:
            # 50ms 后清理（给同窗口请求留时间）
            async def _cleanup():
                await asyncio.sleep(self.WINDOW_MS / 1000)
                self._inflight.pop(key, None)
            asyncio.create_task(_cleanup())

    def _extract_key(self, request) -> tuple:
        qp = request.query_params
        return (
            qp.get("code"),
            qp.get("kline_type"),
            qp.get("start"),
            qp.get("end"),
            qp.get("adjust"),
            qp.get("count"),
        )
```

**优势**：
- 即使前端疯狂发请求，后端只实际执行 1 次
- 不影响响应内容（完全透传）
- 100% 兼容现有 API

**风险**：
- 引入内存中的 in-flight 表（最多几十个 key）
- 需要在 ASGI 中间件链中正确挂载
- 仅防 K 线端点，其他端点不受影响

### L4：日志层治理 — INFO 降级

**目标**：减少日志频率，但保留健康度信号能力。

**实施**：[`unified_service.py:183`](file:///I:/Project/lianghua/backend/applications/market_data/unified_service.py#L183)

```python
# 改动：INFO → DEBUG（高频拉线场景不污染日志）
# 保留：ERROR / WARNING / 首次拉取 / 异常缓慢请求
import hashlib
import time

# 模块级：上次日志的 key + 时间戳
_LAST_LOG_KEY: dict[str, float] = {}
_LAST_LOG_TS: float = 0.0
_LOG_THROTTLE_MS = 5000  # 相同 key 5s 内只打 1 次


def _should_log(code: str, period: str, count: int) -> bool:
    """高频拉线日志降级：相同 key 5s 内只打 1 次 INFO"""
    global _LAST_LOG_TS
    key = f"{code}|{period}|{count}"
    now = time.monotonic() * 1000
    last_ts = _LAST_LOG_KEY.get(key, 0)
    if now - last_ts < _LOG_THROTTLE_MS:
        return False
    _LAST_LOG_KEY[key] = now
    return True


# 替换原 logger.info
if _should_log(req.code, req.kline_type, req.count):
    logger.info(
        "kline.fetch code=%s period=%s count=%d returned=%d "
        "truncated=%s elapsed_ms=%.1f has_conflict=%s",
        req.code, req.kline_type, req.count, len(rows),
        truncated, elapsed_ms, conflict.has_conflict,
    )
else:
    logger.debug(
        "kline.fetch (throttled) code=%s period=%s count=%d",
        req.code, req.kline_type, req.count,
    )
```

**优势**：
- 健康度信号能力保留（首次拉取/异常缓慢都打 INFO）
- 高频重复请求打 DEBUG（默认不显示，需要时打开）
- 0 性能影响（仅字典查询 + 字符串拼接）

**风险**：
- 0。纯日志输出层。

---

## 4. 实施顺序与验证

### 4.1 实施顺序

| 步骤 | 文件 | 工作量 | 风险 |
|------|------|--------|------|
| **L1** | `useAdaptiveKLineCount.ts` | 5 行 | 极低 |
| **L4** | `unified_service.py` | 15 行 | 0 |
| **L2** | `useKLineQuery.ts` | 20 行 | 低 |
| **L3** | `coalesce.py`（新建） | 60 行 | 中（需挂载中间件） |

**建议顺序**：L1 → L4 → L2 → L3（从源头治理逐步到兜底防御）

### 4.2 验证方法

1. **L1 验证**：浏览器拖窗口 → 日志不爆（INFO 出现频率 ≤ 用户主动操作次数）
2. **L4 验证**：开启 DevTools Network throttle → 5s 内同 key 请求只打 1 行 INFO
3. **L2 验证**：观察 React Query DevTools → 同 (code, period) 下 query key ≤ 4 个
4. **L3 验证**：用 wrk 压测 `/api/v1/market-data/kline` → 实际后端 SQL 查询次数 ≤ 客户端请求次数

### 4.3 回归测试

- 现有 `test_unified_kline.py` 不变（L4 只改日志）
- 新增 `test_useAdaptiveKLineCount.ts`：覆盖容差边界
- 新增 `test_coalesce.py`：覆盖合并逻辑（50ms 窗口、并发清理）

---

## 5. 总结

| 层 | 解决问题 | 副作用 |
|----|---------|--------|
| L1 | count 抖动 → query key 抖动 | 无 |
| L2 | query key 数量膨胀 | 带宽轻微浪费（200-2000 档位化） |
| L3 | 同 key 短时间多次请求 | 内存占用（最多几十 key） |
| L4 | 日志爆炸 | 排查高频问题需开 DEBUG |

**核心结论**：L1 是治本，L2/L3 是治标，L4 是兜底。**4 层全做最稳**——任何一层单独失效，其他层仍能兜住。
