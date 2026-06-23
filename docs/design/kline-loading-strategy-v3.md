# lianghua V3 K 线加载策略优化设计文档

## 一、当前问题诊断

### 1.1 缓存 gcTime 短

当前前端 K 线数据缓存（基于 TanStack Query 或同类方案）的 `gcTime`/`cacheTime` 设置偏短，用户切换股票或周期后，前一次请求的数据很快会被垃圾回收。当用户在高频查看的多只股票之间来回切换时，每次都触发后端请求，造成：

- 重复拉取相同数据，浪费带宽与后端资源；
- 切换股票/周期时白屏或占位符闪烁明显；
- 在富途 API  quota 受限的情况下，容易触发限流。

### 1.2 分级加载策略缺失

目前各周期（日线、周线、月线、年线、分钟线）大多采用统一的“首屏加载 N 根”策略，没有根据周期特性做差异化处理：

- 日线数据量小但使用频率最高，应优先全量或大量缓存；
- 周线/月线/年线数据量极小，可一次性全量加载并长期缓存；
- 分钟线数据量大、频率高，应限制为最近 1000 根，并按需滚动扩容。

缺乏分级策略导致低频周期被过度请求，高频周期又容易缺失历史上下文。

### 1.3 切换卡顿

多股票、多周期切换时存在明显卡顿，主要原因包括：

- 请求未做优先级排序，后台未完成的旧请求阻塞了新股票的必要请求；
- 主线程同时承担 UI 渲染、数据解析、缓存索引维护，滚动/切换时帧率下降；
- 周期切换时未复用已缓存的细粒度数据，全部重新请求。

### 1.4 数据丢失与不一致

在弱网或异常中断场景下，当前实现容易出现：

- 请求失败后未重试，导致某段历史数据空白；
- 断网恢复后仅刷新最新一根 K 线，中间缺失段未回补；
- 多周期之间未建立版本/序列号关联，同一时间点不同周期数据可能不一致。

---

## 二、目标加载策略

### 2.1 分级加载量定义

| 周期 | 加载策略 | 说明 |
|---|---|---|
| 日线（DAY） | 最近 1000 根 | 覆盖约 4 年交易日，满足中长期回测与趋势分析；本地缓存全量时直接读取 |
| 周线（WEEK） | 全量 | 数据量极小，上市至今通常 < 2000 根，一次性加载并长期缓存 |
| 月线（MONTH） | 全量 | 同上 |
| 年线（YEAR） | 全量 | 同上 |
| 分钟线（MINUTE） | 最近 1000 根 | 覆盖最近 2~3 个交易日；向左滚动时按需追加，步长 500 根 |
| 分钟族（5/15/30/60 分钟） | 本地合成 | 由 1 分钟线聚合而成，不向服务端单独请求 |

### 2.2 多股票切换队列优先级

- 维护一个**请求优先级队列**（Priority Queue），每个请求带有 `priority` 与 `timestamp`；
- 当用户切换至新股票时，该股票的**日线请求**被赋予最高优先级并插队至队首；
- 同股票内部按周期优先级排序：日线 > 当前活跃周期 > 其他周期；
- 其他股票的后台请求保持原顺序，避免饥饿；
- 用户快速切换股票时，对未发出的旧股票请求执行**取消（cancel）或降级**。

### 2.3 窗口自适应拉取范围

- 根据 K 线面板容器的实际像素宽度、每根 K 线宽度（由缩放级别决定）计算可视区所需 K 线数量：

```
visibleBars = ceil(panelWidth / barWidth)
fetchBars   = max(visibleBars * 2, 500)   # 前后各预留 0.5 屏，最少 500 根
```

- 向左滚动到历史方向时，按 `fetchBars` 步长追加；
- 向右滚动到最新区域时，仅通过 WebSocket 实时更新，不再重复拉取；
- 缩放级别改变后，若可视区数据已覆盖，则不发请求；若覆盖不足，则补全至 `fetchBars`。

### 2.4 Web Worker 请求队列

- 将 K 线数据的请求编排、缓存索引、重试逻辑、周期合成全部下沉至 Web Worker；
- 主线程仅负责：
  1. 接收 Worker 返回的已排序 K 线数组；
  2. 调用 Lightweight Charts v5 的 `setData` / `update` / `applyNewData`；
  3. 向 Worker 发送用户交互事件（切换股票、切换周期、滚动、缩放）。
- Worker 内部维护：
  - `KlineRequestQueue`：按优先级排序的请求队列；
  - `KlineCacheIndex`：以 `symbol:period:interval` 为键的缓存索引；
  - `ResampleEngine`：1 分钟 → N 分钟合成器；
  - `RetryPolicy`：指数退避重试策略。

### 2.5 异常处理与重试

| 异常场景 | 处理策略 |
|---|---|
| 网络超时 | 指数退避重试（1s → 2s → 4s → 8s，最多 4 次），超过后标记为失败并提示用户 |
| 服务端限流（quota） | 立即进入冷却队列，间隔 5s 后重试，并降低并发数 |
| 部分数据缺失 | 记录缺失区间 `gapRanges`，下次请求时优先回补；补全前以虚线或占位提示 |
| 断网恢复 | 通过 `lastSuccessfulTimestamp` 计算断线区间，发送 `RESYNC` 请求回补；实时订阅恢复后按序列号对齐 |
| 跨周期不一致 | 对同一 symbol 引入 `dataVersion`（基于最新数据更新时间），多周期共享版本号 |

---

## 三、前后端修改范围清单

### 3.1 前端修改范围

| 模块 | 修改内容 | 路径参考 |
|---|---|---|
| K 线 Worker | 新建 `kline.worker.ts`，负责请求队列、缓存索引、重试、周期合成 | `frontend/src/domains/market-data/workers/kline.worker.ts` |
| Worker Bridge | 新建 `useKlineWorker.ts` Hook，封装主线程与 Worker 的通信 | `frontend/src/domains/market-data/hooks/useKlineWorker.ts` |
| 缓存策略 | 调整 TanStack Query `gcTime`：日线/周线/月线/年线 7 天，分钟线 1 天 | `frontend/src/domains/market-data/queries/useKlineQuery.ts` |
| 图表适配 | 优化 `setData` / `update` 调用时机，避免重复渲染；接入窗口自适应逻辑 | `frontend/src/domains/market-data/components/KlineChart.tsx` |
| 请求优先级 | 在 `KlineRequest` 类型中新增 `priority` 字段，切换股票时动态调整 | `frontend/src/domains/market-data/types/kline.ts` |
| 周期合成 | 在 Worker 中实现 1 分钟线 → 5/15/30/60 分钟线聚合 | `frontend/src/domains/market-data/utils/resample.ts` |

### 3.2 后端修改范围

| 模块 | 修改内容 | 路径参考 |
|---|---|---|
| K 线 API | 支持按 `symbol` + `period` + `start`/`end` + `limit` 分页返回，默认压缩 | `backend/domains/market_data/routers/kline.py` |
| 缓存层 | 后端 SQLite/DuckDB 增加 K 线数据本地缓存表，按 symbol + period 索引 | `backend/domains/market_data/repositories/kline_repository.py` |
| 版本号 | API 返回增加 `data_version` 字段，便于前后端对齐 | `backend/domains/market_data/schemas/kline.py` |
| 错误码 | 新增 `FUTU_API_ERROR` / `RATE_LIMIT` / `PARTIAL_DATA` 等错误码 | `backend/shared/api_utils.py` |
| 回补接口 | 提供 `POST /api/v1/market-data/kline/resync` 用于断线后按时间戳区间回补 | `backend/applications/market_data/kline_resync_app_service.py` |
| 并发控制 | 限制对富途 API 的并发请求数，避免触发 quota 限制 | `backend/infrastructure/market_data/futu_repository.py` |

### 3.3 数据流变化

1. 用户切换股票/周期 → 主线程发送事件给 Worker；
2. Worker 查询本地缓存索引：命中则直接返回，未命中则进入请求队列；
3. Worker 按优先级发起 HTTP 请求，接收后端返回的 K 线数据；
4. Worker 更新缓存索引，必要时进行周期合成；
5. Worker 将排序后的数据 postMessage 给主线程；
6. 主线程更新 Lightweight Charts 数据；
7. WebSocket 推送实时 Tick，Worker 更新最新一根 K 线并推送给主线程。

---

## 四、性能目标与验证指标

### 4.1 性能目标

| 指标 | 目标值 | 说明 |
|---|---|---|
| 日线首屏渲染（有缓存） | ≤ 100 ms | 从用户点击股票到 K 线可见 |
| 日线首屏渲染（无缓存） | ≤ 800 ms | 本地网络环境下 |
| 分钟线首屏渲染 | ≤ 600 ms | 最近 1000 根 |
| 多周期切换白屏时间 | ≤ 150 ms | 有缓存时 |
| 多股票切换响应时间 | ≤ 300 ms | 日线请求插队后 |
| 向左滚动加载延迟 | ≤ 200 ms | 命中缓存或 Worker 预取时 |
| 主线程帧率 | ≥ 50 fps | 滚动/缩放/切换过程中 |
| 断网恢复数据回补时间 | ≤ 2 s | 缺失 1 小时内数据 |

### 4.2 验证指标

- **缓存命中率**：日线 ≥ 90%，分钟线 ≥ 70%；
- **请求去重率**：相同 symbol + period + range 的重复请求 ≤ 5%；
- **请求失败率**：< 1%（排除断网等不可抗力）；
- **重试成功率**：首次失败后通过重试补全的比例 ≥ 95%；
- **内存占用**：K 线相关内存增长 ≤ 100 MB（覆盖 50 只活跃股票日线 + 10 只分钟线）；
- **Worker CPU 占用**：滚动/合成时 < 10% 单核。

### 4.3 验证方法

1. **单元测试**：
   - 周期合成函数输入 1 分钟线，验证 5/15/30/60 分钟输出；
   - 优先级队列排序逻辑；
   - 重试策略指数退避计算。
2. **集成测试**：
   - 模拟切换 10 只股票，验证日线请求是否均插队至队首；
   - 模拟断网 30 秒后恢复，验证缺失区间是否自动回补。
3. **性能测试**：
   - 使用 Chrome DevTools Performance 面板录制切换、滚动、缩放过程；
   - 统计 `requestIdleCallback` / `postMessage` 耗时；
   - 对比优化前后 Lighthouse 性能分数。
4. **用户走查**：
   - 邀请 3~5 名用户进行典型操作路径测试，收集主观流畅度评分。

---

## 五、实施计划（建议）

| 阶段 | 任务 | 预期产出 |
|---|---|---|
| Phase 1 | 搭建 Web Worker 框架与主线程通信 | `kline.worker.ts` + `useKlineWorker.ts` |
| Phase 2 | 实现分级加载量与窗口自适应 | 各周期加载逻辑 + 自适应计算 |
| Phase 3 | 实现请求优先级队列与取消机制 | 多股票切换流畅 |
| Phase 4 | 实现周期合成与缓存索引 | 分钟族本地合成 |
| Phase 5 | 异常处理、重试、断网回补 | 鲁棒性验证通过 |
| Phase 6 | 性能测试与调优 | 达到 4.1 目标 |

---

## 六、风险与回退方案

| 风险 | 影响 | 回退方案 |
|---|---|---|
| Web Worker 在旧浏览器不兼容 | 低（Vite + 现代浏览器） | 主线程降级执行 |
| 本地缓存体积过大 | 中 | 限制缓存条目数，引入 LRU 淘汰 |
| 周期合成规则与富途不一致 | 高 | 保留服务端合成接口作为兜底 |
| 富途 API quota 进一步收紧 | 高 | 增加更严格的并发控制与冷却策略 |

---

*本文档基于《主流金融软件 K 线加载策略调研报告》的结论制定，后续实现应以本设计为基准，并在每个 Phase 结束后更新验证结果。*
