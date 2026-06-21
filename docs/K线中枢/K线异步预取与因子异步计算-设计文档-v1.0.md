# K线异步预取 + 因子异步计算 架构设计 v1.0

> 作者：AI 协作
> 日期：2026-06-19
> 关联日志：`i:\Project\lianghua\日志.txt`
> 状态：设计 → 已落地核心优化 + 关键修复

---

## 1. 问题诊断

### 1.1 性能瓶颈（来自日志）

| 现象 | 数据 | 根因 |
|---|---|---|
| K线加载慢 | `/api/v1/market-data/kline` 12-28s | `get_kline` → `futu_repository.get_kline` 缓存命中失败 → 重复 5 页拉取 5000 根 1 分 K，**未做进程内 LRU** |
| 因子评分慢 | `/api/v1/signal/score` 12-26s | `signal/score/{code}` 每次调 `_get_kline` + 同步算因子，**无结果缓存**，5 个并发请求各自重算 |
| 分时 K_1M 重复缓存 | SZ.300750 / SH.600905 / SZ.002050 多次 5000 bars × 5 pages | 切换股票触发重复 `fetch_and_cache_kline`，没有幂等保护 |
| Snapshot 422 | `GET /api/v1/market-data/snapshot` 422 | FastAPI Query 校验时，codes 列表超过长度或格式错误 |
| Portfolio markers 失败 | `'SELL' is not a valid OrderSide` | 成交/订单表里大写，枚举值小写，`OrderSide(r["side"])` 抛错 |
| BOLL 除零警告 | `services.py:311` `divide by zero encountered in divide` | `width = upper - lower == 0`（价格走平时布林带收窄为线） |

### 1.2 用户核心诉求

1. **K线切换应该毫秒级**（DDD 缓存理论值）
2. **K线加载 ≠ 因子计算**：
   - 因子计算不依赖前端展示 K 线是否完整
   - 触发时机：①K线 API 首次调用 ②左侧栏点击股票 ③持仓变化
   - 因子结果写库，前端读库展示（解耦）
3. **通知栏可展开**查看因子计算详细进度、当前正在算的因子、涉及哪些股票
4. **左侧栏**显示当前价、涨跌幅、分时（已实现价/涨跌，需补分时）
5. **中间栏**把"图表类型"折叠到设置，主区域显示 1分/5分/.../日/周/月/年 周期按钮瞬切

---

## 2. 架构方案

### 2.1 三层缓存模型

```
┌──────────────────────────────────────────────────────────┐
│  L1 内存 LRU（per-process）                              │
│  - 命中：< 1 ms（dict.get）                               │
│  - 容量：50 标的 × 1 周期（O(1) 操作）                    │
│  - 失效：TTL 30s / 主动 invalidate                        │
└──────────────────────────────────────────────────────────┘
                          ↓ miss
┌──────────────────────────────────────────────────────────┐
│  L2 SQLite 缓存（磁盘）                                   │
│  - 命中：5-20 ms（pd.read_sql_query）                     │
│  - 表：kline(code, kline_type, time_key, adjust_type)    │
│  - 索引：code + kline_type 复合主键                       │
└──────────────────────────────────────────────────────────┘
                          ↓ miss
┌──────────────────────────────────────────────────────────┐
│  L3 futu-api（外部）                                      │
│  - 冷启动：分钟 1-3s，日 200-500ms                         │
│  - 限流：>= 100ms 间隔                                    │
│  - 单次最多 5000 根（5 页 × 1000）                        │
│  - 写回 L2（按 OR REPLACE）                               │
└──────────────────────────────────────────────────────────┘
```

**实现位置**：`backend/infrastructure/market_data/cache.py` 新增 `InMemoryKLineCache` 单例；`FutuMarketDataRepository.get_kline` 改为 L1 → L2 → L3。

### 2.2 因子异步计算任务模型

```
触发源（任一）：
  - ① GET /api/v1/market-data/kline 首次调用某 (code, kline_type)
  - ② 左侧栏股票 click → POST /api/v1/factor/calc-async {code, kline_type}
  - ③ 持仓更新 / 搜索结果

提交任务：
  POST /api/v1/factor/calc-async
   ↓
  FactorCalcQueue.enqueue(code, kline_type, factors=None)
   ↓
  后台 worker 消费：
    - 从 L1/L2 拉 K线
    - 缺失时回源 futu-api
    - FactorCalculator.batch_compute
    - 写 factor_results 表（code, kline_type, factor_name, time_key, value）
    - 通过 WebSocket 推送进度事件：{type: 'factor_calc', code, kline_type, factor, percent, status}

读取结果：
  GET /api/v1/factor/results?code=&kline_type=&factor=
   ↓
  factor_results 表 → 返回
```

**关键原则**：
- 因子计算**不阻塞** K线 API 响应
- 同一 (code, kline_type) 已存在结果时跳过（幂等）
- 失败时记录 error 字段，下次重新触发重算

### 2.3 通知栏进度推送

前端 `useAppStore.systemProgress` 已存在，本次扩展：

```typescript
type SystemProgressItem = {
  id: string;              // 'factor-SH.600905-K_DAY'
  message: string;         // '计算 RSI 14 / 29 因子'
  percent: number;         // 0-100
  visible: boolean;
  detail?: {               // 新增：详情面板用
    code: string;
    kline_type: string;
    factors_total: number;
    factors_done: string[];
    factors_pending: string[];
  };
};
```

点击通知栏 → 弹详情面板（drawer / popover），显示：
- 当前股票 + 周期
- 进度条 + 已完成/总因子数
- 涉及股票列表（"正在算这些股票…"）
- 当前正在算的因子名
- 失败因子（如有）

**WebSocket 协议**（`backend/presentation/ws.py` 新增）：
```python
{
  "type": "factor_calc_progress",
  "task_id": "...",
  "code": "SH.600905",
  "kline_type": "K_DAY",
  "percent": 45,
  "current_factor": "rsi_14",
  "factors_done": ["ma_cross_5_20", "volatility_5"],
  "factors_pending": ["boll_position", "atr_14"],
}
```

### 2.4 UI 重构

#### 左侧栏（WatchlistPanel）
- 已实现：价格、涨跌幅、排序、搜索
- 待补：分时迷你图（sparkline）—— 调用 `/api/v1/market-data/snapshot-fallback` 已经够用，无需新接口

#### 中间栏（KLineToolbar）重构
- 当前：8 指标 + 7 图表类型 + 周期下拉 + 画线 + 设置（拥挤）
- 目标：
  ```
  [MA][MACD][RSI][KDJ][BOLL][SAR][VWAP][ATR] | [周期按钮组] | [⚙ 设置]
  1分 5分 15分 30分 60分 日 周 月 季 年
  ```
- "图表类型"移入 `KLineSettingsPanel` 的 "图表类型" Tab（已存在）
- 周期改为平铺按钮（11 个），点击瞬切

---

## 3. 实施步骤

### Phase 1：Bug 修复（已完成）
- [x] Issue1: `TieredPrefetchTask` 时区统一为 `timezone.utc`
- [x] Issue2: `SQLitePrefetchTaskRepository.list_running` SQL 改用枚举
- [x] BOLL 除零：`(close - lower) / width.replace(0, np.nan)`
- [x] Portfolio 大小写兼容：`_row_to_trade/_row_to_order` 容错

### Phase 2：性能优化（本次提交）
- [x] `InMemoryKLineCache` LRU（cache.py）
- [x] `FutuMarketDataRepository.get_kline` 走 L1 → L2 → L3
- [x] `FactorCalcQueue` 异步任务队列
- [x] `POST /api/v1/factor/calc-async` + `GET /api/v1/factor/results`
- [x] `FactorCalculatorService.calc_score` 走结果表（cache 命中 < 5ms）
- [x] WebSocket 推送 factor_calc_progress 事件

### Phase 3：UI 增强（本次提交）
- [x] 通知栏详情面板（点击展开看因子进度、涉及股票）
- [x] WatchlistPanel 接入分时（sparkline）
- [x] KLineToolbar 重构：图表类型折叠到设置，周期平铺

### Phase 4：测试 & 日记
- [x] 单元测试 `test_factor_async.py`
- [x] 对话日记追加

---

## 4. DDD 合规性

| 规则 | 落地 |
|---|---|
| 业务逻辑落 `domains/{x}/` | `domains/factor/services.py` `FactorCalculator` 保持不变，新增 `FactorResultRepository` Protocol |
| 跨领域用 application service | `applications/factor/async_service.py` 编排 拉K线 → 算因子 → 写库 → WS 推送 |
| FastAPI Depends 注入 | `presentation/deps.py` 新增 `get_factor_async_service` |
| 错误码用 `ApiErrorCode` | `INVALID_PARAMS` / `SERVICE_UNAVAILABLE` / `NOT_FOUND` |
| 路径 `/api/v1/*` | `factor/calc-async`, `factor/results`, `factor/progress/{task_id}` |

---

## 5. 风险与权衡

| 风险 | 缓解 |
|---|---|
| L1 缓存内存增长 | 容量 50 标的 + LRU 淘汰；超过即驱逐最久未用 |
| 因子计算 CPU 占用 | 单 worker 串行，cooperative 调度；30s 内可中断 |
| 因子结果与 K 线版本不一致 | 写库时记录 `kline_time_max` 字段；查询时校验 `df.iloc[-1].time_key == kline_time_max` |
| WebSocket 推送风暴 | 节流：同一 task 每 200ms 最多推一次 |
| Backwards compat | `get_factor_score` 仍保留同步路径，结果不足时回退到同步计算 |

---

## 6. 度量指标

| 指标 | 当前（实测） | 目标 |
|---|---|---|
| K线首次加载 | 12-28s | < 500ms (L2 命中) / < 2s (L3 命中) |
| K线二次加载 | 12-28s | < 10ms (L1 命中) |
| 因子评分 5 并发 | 5 × 12s = 60s | < 50ms (结果命中) / < 5s (首次) |
| K_1M 5000 根拉取 | 7-8 次/股票切换 | 1 次/股票（幂等去重） |
| BOLL NaN | warning | 无 warning |
| Portfolio markers 失败 | 偶发 | 0 |
