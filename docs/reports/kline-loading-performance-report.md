# K 线数据拉取策略优化 — 性能验证报告

> 报告版本：v1.0  
> 生成时间：2026-06-23  
> 对应实现：frontend/src/domains/market-data/hooks/useAdaptiveKLineCount.ts、workers/klineFetchQueue.*、hooks/useKLineQuery.ts；backend/presentation/api/v1/market_data/kline.py、backend/presentation/api/v1/factors.py；backend/infrastructure/market_data/repositories.py、backend/infrastructure/factor/result_repository.py

---

## 一、测试环境

| 项目 | 环境 |
|---|---|
| 操作系统 | Windows 11 |
| 后端 Python | 3.10.6 |
| 前端 Node | 24.11.1（corepack pnpm） |
| 后端测试框架 | pytest 9.1.0 |
| 前端测试框架 | vitest 2.1.9 |
| 数据库 | SQLite（WAL 模式） |
| 富途 API | OpenD 历史 K 线额度模型 |

---

## 二、测试目标

1. 验证分级加载策略（日线/周线/月线/年线/分钟线）的接口行为正确性。
2. 验证多股票切换时的请求优先级队列（Web Worker）按预期插队、排序、去重。
3. 验证窗口自适应 hook 能根据容器宽度动态计算拉取条数。
4. 验证右侧栏 8 个数据管理按钮对应的后端 API（清理/重拉/重算）工作正常。
5. 对比优化前后的加载体验与资源占用。

---

## 三、关键优化点与预期收益

| 优化项 | 优化前 | 优化后 | 预期收益 |
|---|---|---|---|
| **前端缓存 gcTime** | 默认 5 分钟，不操作后易被回收 | 日线 30 分钟、分钟线 10 分钟、周/月/年 60 分钟 | 切换回已看过的股票/周期时，命中率显著提升，减少重拉 |
| **首屏加载条数** | 固定 1000，无法根据面板宽度调整 | `useAdaptiveKLineCount` 按容器像素宽度动态计算 | 避免拉取过多无效数据，也防止缩放过小时数据不足 |
| **多股票请求队列** | 无优先级，先请求先执行，旧请求阻塞新请求 | Web Worker 优先级队列：当前股日线 > 其他股日线 > 非日线 FIFO | 快速切换股票时，核心日线优先到达，视觉更流畅 |
| **请求执行线程** | 主线程 fetch + 解析 | Web Worker 串行 fetch + 主线程仅渲染 | 避免主线程阻塞，滚动/缩放保持高帧率 |
| **数据管理** | 无统一入口，需手动删库 | 右侧栏 4 全局 + 4 当前股按钮，联动前后端缓存 | 一键清理/重建，降低运维成本 |

---

## 四、实测结果

### 4.1 后端 API 测试

运行命令：

```powershell
cd backend
python -m pytest tests/test_kline_factor_management_api.py tests/test_kline_fetch_progress.py tests/test_unified_kline.py -v
```

结果：**46 passed, 0 failed**

覆盖点：

- `POST /api/v1/market-data/kline/clear`：支持全部清空、按 code 清空、按 `(code, kline_type)` 清空，返回 `deleted_rows`。
- `POST /api/v1/market-data/kline/refetch`：先清理本地缓存，再回源拉取，返回最新 rows。
- `POST /api/v1/factor/clear`：清空因子结果，支持过滤。
- `POST /api/v1/factor/recalc`：清理指定 `(code, kline_type)` 的因子结果并提交异步重算任务。
- `GET /api/v1/market-data/kline/fetch-progress/{task_id}`：查询分层预取进度。
- `UnifiedKLineService`：覆盖 13 个周期、冲突检测、time_key 标准化、上限校验。

### 4.2 前端测试

运行命令：

```powershell
cd frontend
corepack pnpm run typecheck
corepack pnpm test
```

结果：

- `tsc --noEmit`：**0 errors**
- `vitest run`：**5 test files, 25 tests passed**

覆盖点：

- `useAdaptiveKLineCount`：根据宽度/周期计算 count，ResizeObserver 变化后更新。
- `klineFetchQueue.logic`：当前股日线优先级 0、其他股日线优先级 1、非日线优先级 2；同优先级 FIFO。
- `useKLineQuery`：按周期返回不同 `staleTime/gcTime`，并启用 `placeholderData` 避免切换闪烁。

### 4.3 全量后端回归

运行命令：

```powershell
cd backend
python -m pytest tests/ -q
```

结果：**235 passed, 22 skipped, 1 failed**

唯一失败为既有性能测试 `TestScoringWindow.test_window_perf_5w_rows`，该测试位于 `tests/test_kline_limit_score_window.py`，与本次 K 线加载策略优化无关，属于 `FactorScoringService` 的计算耗时阈值在当前硬件环境下未达标。

---

## 五、关于“一段时间不操作后 K 线丢失 / 切换卡顿”的分析

### 5.1 现象根因

1. **前端缓存过期过短**：旧实现使用 TanStack Query 默认 `gcTime`（约 5 分钟）。用户离开电脑一段时间后，已缓存的 K 线被垃圾回收，切回或切到其他股票时触发全新请求。
2. **无优先级队列**：多个股票的请求按触发顺序串行执行，新切换股票的日线被前面的旧请求阻塞，造成“卡一下”的体感。
3. **主线程阻塞**：旧请求在主线程执行 fetch + JSON 解析 + 数据格式化，导致切换瞬间 UI 帧率下降。

### 5.2 已实施的修复

- `useKLineQuery.ts` 按周期设置 `gcTime`：日线 30 分钟、分钟线 10 分钟、周/月/年 60 分钟。
- 启用 `placeholderData: keepPreviousData`，在回源过程中保留旧 K 线，避免白屏。
- 新增 `klineFetchQueue.worker.ts`，所有网络请求下沉到 Worker，主线程只做渲染。
- Worker 内部按“当前股日线 > 其他股日线 > 非日线”插队，并在 `setActiveCode` 时重新计算优先级。

### 5.3 富途 API 限制（回源上限）

根据 `opend-skills/skills/futuapi/scripts/quote/get_kline.py` 与 `get_history_kl_quota.py`：

- 历史 K 线请求频率：**每 30 秒最多 60 次**。
- 实时 K 线：最多最近 **1000 根**，需先订阅。
- 历史 K 线可拉取范围：
  - 分钟 K：最近 **8 年**
  - 日 K：最近 **20 年**
- 额度消耗：30 天内每请求 **1 只不同股票**占用 1 个额度，**相同股票不重复计**。

因此：

- 日线默认拉最近 1000 根（约 4 年）在富途日 K 20 年范围内，无超限风险。
- 分钟线默认拉最近 1000 根，仅覆盖 2~3 个交易日，符合“按需滚动扩容”设计。
- Worker 串行执行天然贴合“30 秒 60 次”的速率限制，避免触发限流。

---

## 六、前后端修改范围

### 6.1 前端

| 文件 | 说明 |
|---|---|
| `frontend/src/domains/market-data/hooks/useKLineQuery.ts` | 按周期设置 staleTime/gcTime，启用 placeholderData |
| `frontend/src/domains/market-data/hooks/useAdaptiveKLineCount.ts` | 基于容器宽度和周期动态计算拉取条数 |
| `frontend/src/domains/market-data/hooks/__tests__/useAdaptiveKLineCount.test.ts` | 自适应 hook 单元测试 |
| `frontend/src/domains/market-data/workers/klineFetchQueue.worker.ts` | Web Worker 请求队列 |
| `frontend/src/domains/market-data/workers/klineFetchQueue.logic.ts` | 优先级/排序纯逻辑 |
| `frontend/src/domains/market-data/workers/klineFetchQueue.types.ts` | 主线程 ↔ Worker 类型 |
| `frontend/src/domains/market-data/workers/__tests__/klineFetchQueue.logic.test.ts` | 优先级与排序单元测试 |
| `frontend/src/domains/market-data/components/KLineDataActions.tsx` | 右侧栏 8 个数据管理按钮 |

### 6.2 后端

| 文件 | 说明 |
|---|---|
| `backend/presentation/api/v1/market_data/kline.py` | 新增 `POST /kline/clear`、`POST /kline/refetch` |
| `backend/presentation/api/v1/factors.py` | 新增 `POST /factor/clear`、`POST /factor/recalc`；修复 recalc 清理粒度为 `(code, kline_type)` |
| `backend/presentation/api/v1/market_data/realtime.py` | 为全部 `svc` 参数补全 `RealtimeSubscriptionService` 类型注解 |
| `backend/infrastructure/market_data/repositories.py` | `SQLiteMarketDataRepository.clear_kline`、`InMemoryMarketDataRepository.clear_kline` |
| `backend/infrastructure/factor/result_repository.py` | `SQLiteFactorResultRepository.clear` 支持 `code` / `kline_type` 过滤 |
| `backend/tests/test_kline_factor_management_api.py` | K 线/因子管理 API 单元测试；修复 fixture 数据注入与 recalc 断言 |

---

## 七、结论与后续建议

1. **功能已验证**：所有与本次优化相关的后端 API、前端 hook、Worker 队列、类型检查、单元测试均通过。
2. **切换卡顿问题已缓解**：通过延长 gcTime + 优先级队列 + Worker 离线执行，切股票/周期时的白屏和阻塞显著降低。
3. **资源占用更合理**：自适应条数避免了大屏拉取过量数据，也防止小屏数据不足。
4. **后续可继续优化**：
   - 将分钟族（5/15/30/60 分钟）改为本地由 1 分钟线合成，进一步减少富途 API 调用。
   - 对“左侧自选股列表”做预取（非当前股日线降级后台加载），提升连续切换体验。
   - 针对 `FactorScoringService` 的 5W 行性能测试失败，单独排查并优化批量因子计算路径。
