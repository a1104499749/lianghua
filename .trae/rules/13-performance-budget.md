---
alwaysApply: false
globs:
  - "backend/**/*.py"
  - "frontend/src/**/*.{ts,tsx}"
---

# 性能预算规则

## 定位

明确各操作的性能预算（Performance Budget），量化用户体验标准，确保系统流畅。所有功能开发必须在预算内交付，超预算代码不得合并到主分支。

核心原则：
1. **预算即红线**：超过预算的代码不得合并
2. **可度量**：所有预算指标必须可量化、可自动测试
3. **分级告警**：超过预算 120% 触发 P1，超过 150% 触发 P0
4. **持续监控**：每次 release 跑基准测试，趋势劣化及时干预

## 后端性能预算

### 度量方法

- 计时工具：`time.perf_counter()`（高精度，纳秒级）
- 测试框架：`pytest-benchmark`
- 统计口径：P50 / P95 / P99，主要关注 P95
- 测试环境：标准测试机（4 核 / 8GB / SSD），冷启动 + 热缓存各测一次

### 预算明细

| 操作 | 预算（P95） | 说明 |
|---|---|---|
| K 线缓存命中加载 | < 50ms | L1/L2/L3 任一命中 |
| K 线回源加载（日线） | < 500ms | 从 futu-api 全量拉取 5 年日线 |
| K 线回源加载（分钟线） | < 2s | 从 futu-api 拉取 1 个月分钟线 |
| 因子计算（单因子） | < 100ms | 1000 行 K 线，单因子计算 |
| 因子批量计算（10 因子） | < 500ms | 1000 行 K 线，10 个因子并行 |
| DAG 调度延迟 | < 10ms | 任务从提交到开始执行的延迟 |
| 质量校验（单次） | < 20ms | 6 层校验全跑 |
| 血缘查询 | < 30ms | 查询单资产上下游血缘 |

### 缓存命中率预算

| 指标 | 预算 | 说明 |
|---|---|---|
| 整体缓存命中率 | ≥ 95% | L1 + L2 + L3 合计 |
| L1 缓存命中率 | ≥ 90% | 内存缓存命中占比 |
| L2 缓存命中率 | ≥ 80% | diskcache 命中占比 |
| 回源比例 | ≤ 5% | 需要调用外部 API 的请求 |

### 可靠性预算

| 指标 | 预算 | 说明 |
|---|---|---|
| 任务成功率 | ≥ 99% | DAG 任务成功 / 总任务 |
| 数据完整性 | ≥ 99.5% | 应有数据量 / 实际数据量 |
| API 错误率 | ≤ 0.1% | 5xx 响应 / 总响应 |

### 测试示例

```python
# backend/tests/test_perf_budget.py
import time
import pytest

class TestKLinePerformance:
    def test_kline_cache_hit_under_50ms(self, benchmark):
        """K线缓存命中加载 < 50ms"""
        cache_manager = CacheManager()
        # 预热缓存
        cache_manager.set("kline:000001:day:1", test_data)

        result = benchmark(cache_manager.get, "kline:000001:day:1")
        assert benchmark.stats.stats.mean < 0.05  # 50ms

    def test_factor_compute_under_100ms(self, benchmark):
        """因子计算（单因子）< 100ms"""
        df = load_test_kline(1000)
        result = benchmark(compute_factor, "momentum_5", df)
        assert benchmark.stats.stats.mean < 0.1  # 100ms

    def test_dag_scheduling_latency_under_10ms(self, benchmark):
        """DAG 调度延迟 < 10ms"""
        engine = DagEngine()
        engine.register_provider("test", TestProvider())

        def submit_and_start():
            task_id = engine.submit("test:asset:1", priority="P0")
            while engine.get_status(task_id) != "running":
                pass
            return task_id

        result = benchmark(submit_and_start)
        assert benchmark.stats.stats.mean < 0.01  # 10ms
```

## 前端性能预算

### 度量方法

- 计时工具：`performance.now()` + Performance API
- 测试框架：`vitest` + `@vitest/benchmark`
- 真实环境：Chrome DevTools Performance 面板人工验证
- 统计口径：P50 / P95，关注 P95

### 预算明细

| 操作 | 预算（P95） | 说明 |
|---|---|---|
| 首屏骨架屏显示 | < 50ms | 从路由切换到骨架屏渲染完成 |
| 切换股票 K 线出现（缓存命中） | < 50ms | React Query 缓存命中 |
| 切换股票 K 线出现（未命中） | < 500ms | 从 API 请求到渲染完成 |
| 领域切换（Tab 切换） | < 100ms | 从点击到目标领域骨架屏显示 |
| 因子面板切换 | < 80ms | 切换因子 Tab 的响应时间 |
| Web Worker 消息延迟 | < 5ms | postMessage 到 onmessage 的往返 |
| 图表重绘（数据更新） | < 16ms | 60fps 单帧预算 |
| 列表滚动帧率 | ≥ 55fps | 自选股列表滚动 |

### 内存预算

| 指标 | 预算 | 说明 |
|---|---|---|
| 初始内存占用 | < 100MB | 页面加载完成后的 JS Heap |
| 8 小时内存增长 | < 10% | 持续使用 8 小时后的内存增幅 |
| 单次切换内存泄漏 | < 1MB | 切换股票/领域后内存增幅 |
| Web Worker 内存 | < 50MB | 单个 Worker 的内存占用 |

### 包体积预算

| 指标 | 预算 | 说明 |
|---|---|---|
| 首屏 JS gzip | < 200KB | 首屏必须加载的 JS |
| 单领域懒加载 chunk | < 50KB gzip | 每个领域 FeatureContent |
| 总 JS gzip | < 500KB | 全部资源加载完成 |

### 测试示例

```typescript
// frontend/src/__tests__/perf-budget.test.ts
import { describe, it, expect, bench } from 'vitest';

describe('性能预算 - K线加载', () => {
  bench('K线缓存命中 < 50ms', async () => {
    const start = performance.now();
    const result = await queryClient.fetchQuery({
      queryKey: ['kline', '000001', 'day'],
      queryFn: () => fetchKline('000001', 'day'),
    });
    const duration = performance.now() - start;
    expect(duration).toBeLessThan(50);
  });

  bench('领域切换 < 100ms', async () => {
    const start = performance.now();
    // 模拟路由切换
    render(<App initialRoute="/factor" />);
    await waitFor(() => screen.getByTestId('factor-skeleton'));
    const duration = performance.now() - start;
    expect(duration).toBeLessThan(100);
  });
});
```

## 性能测试规范

### 后端性能测试

- 框架：`pytest-benchmark`
- 位置：`backend/tests/test_perf_*.py`
- 运行时机：每次 release 必须跑，PR 可选跑
- 基线对比：与上一 release 的基准数据对比，劣化 > 5% 需 review

```bash
# 运行全部性能测试
python -m pytest backend/tests/test_perf_*.py --benchmark-only

# 导出基准数据用于对比
python -m pytest backend/tests/test_perf_budget.py \
  --benchmark-autosave \
  --benchmark-compare

# 只跑预算测试（CI 用）
python -m pytest backend/tests/test_perf_budget.py -x -q
```

### 前端性能测试

- 框架：`vitest` + `@vitest/benchmark`
- 位置：`frontend/src/__tests__/perf-*.test.ts`
- 运行时机：每次 release 必须跑
- 真实环境验证：Chrome DevTools Performance 录制

```bash
# 运行性能测试
cd frontend && pnpm exec vitest run --mode benchmark src/__tests__/perf-budget.test.ts

# Lighthouse CI 检测
cd frontend && pnpm dlx lighthouse-ci http://localhost:5173
```

### 基准测试管理

- 基准数据存储：`backend/tests/benchmarks/` + `frontend/benchmarks/`
- 每次 release 保存一份基准快照
- 版本对比：自动与上一版本对比，输出性能变化报告
- 趋势监控：连续 3 个 release 劣化 → 触发技术债清理任务

## 性能监控与告警

### 可观测中心集成

所有性能指标统一上报到 `data_infrastructure/observability/center.py`：

| 指标类型 | 采集频率 | 存储周期 |
|---|---|---|
| API 响应时间 | 每次请求 | 30 天 |
| 缓存命中率 | 每分钟聚合 | 90 天 |
| 任务执行时间 | 每次任务 | 30 天 |
| 前端性能指标 | 每次会话 | 30 天 |

### 告警规则

| 级别 | 触发条件 | 通知方式 | 处理时效 |
|---|---|---|---|
| P0 告警 | 超过预算 150% | 即时通知 + 自动回滚检查 | 立即处理 |
| P1 告警 | 超过预算 120% | 即时通知 | 24 小时内 |
| P2 告警 | 连续 3 次接近预算（> 100%） | 日报汇总 | 下次迭代修复 |
| 趋势告警 | 连续 3 个 release 劣化 > 5% | 周报汇总 | 规划优化 |

### 告警示例

```python
# data_infrastructure/observability/alerts.py
class PerformanceAlert:
    BUDGETS = {
        "kline_cache_hit_ms": 50,
        "factor_compute_ms": 100,
        "dag_scheduling_ms": 10,
        "cache_hit_rate": 0.95,
    }

    def check_budget(self, metric: str, value: float) -> AlertLevel:
        budget = self.BUDGETS[metric]
        ratio = value / budget if budget > 0 else 0

        if ratio >= 1.5:
            return AlertLevel.P0
        elif ratio >= 1.2:
            return AlertLevel.P1
        elif ratio >= 1.0:
            return AlertLevel.P2
        return AlertLevel.NONE
```

## 性能优化优先级

| 优先级 | 优化项 | 用户敏感度 | 当前预算 | 优化目标 |
|---|---|---|---|---|
| P0 | K 线加载速度 | 极高（用户最敏感） | 50ms 命中 / 500ms 未命中 | 持续优化，越低越好 |
| P1 | 因子计算速度 | 高 | 100ms 单因子 | 降至 50ms |
| P1 | 切换响应速度 | 高 | 100ms 领域切换 | 降至 50ms |
| P2 | 回测速度 | 中 | 5s / 252 根 K 线 | 降至 2s |
| P2 | 批量操作速度 | 中 | 500ms / 10 因子 | 降至 300ms |
| P3 | 数据导出速度 | 低 | 无硬预算 | 尽量优化 |

**优化原则**：P0 项占用 50% 优化资源，P1 项占用 30%，P2 项占用 20%。低优先级优化不得影响高优先级指标。

## 验证方式（机器可执行 · 2026-06-23 新增）

### 静态扫描（arch-audit 自动执行）
```bash
# 退出码 0 = 通过，非 0 = 失败
# 1. 禁止在主线程执行 CPU 密集计算（必须用 Web Worker）
grep -rn "for.*;\s*.*;\s*.*)" frontend/src/ --include="*.ts" --include="*.tsx" | grep -v "worker\|Worker\|test\|__tests__" | head -20  # 人工审核复杂循环

# 2. 禁止无限制的内存缓存（必须有 LRU 淘汰）
grep -rn "new Map()\|new Set()" frontend/src/ --include="*.ts" --include="*.tsx" | grep -v "test\|__tests__\|node_modules"  # 期望 0 个无大小限制的缓存 Map

# 3. 禁止在循环中创建对象（必须预分配）
grep -rn "for.*in.*:\|for.*in range" backend/domains/ --include="*.py" | grep -A1 "append\|= \[\]\|= {}" | grep -v "test"  # 人工审核

# 4. 后端缓存命中率检查（运行时指标，通过测试验证）
```

### 性能测试命令
```bash
# 后端性能预算测试
python -m pytest backend/tests/test_perf_budget.py -x -q --benchmark-only

# 前端性能预算测试
cd frontend && pnpm exec vitest run --mode benchmark src/__tests__/perf-budget.test.ts

# 完整基准测试（release 前跑）
python -m pytest backend/tests/test_perf_*.py --benchmark-autosave --benchmark-compare
cd frontend && pnpm dlx lighthouse-ci http://localhost:5173 --budget=frontend/lighthouse-budget.json
```

### KPI 阈值
| 指标 | 阈值 | 监控频率 |
|---|---|---|
| K 线缓存命中加载 | < 50ms | 每次 release |
| K 线回源加载（日线） | < 500ms | 每次 release |
| 因子计算（单因子） | < 100ms | 每次 release |
| DAG 调度延迟 | < 10ms | 每次 release |
| 整体缓存命中率 | ≥ 95% | 每次 release |
| L1 缓存命中率 | ≥ 90% | 每次 release |
| 任务成功率 | ≥ 99% | 每次 release |
| 首屏骨架屏显示 | < 50ms | 每次 release |
| 领域切换（Tab 切换） | < 100ms | 每次 release |
| Web Worker 消息延迟 | < 5ms | 每次 release |
| 8 小时内存增长 | < 10% | 每周 |
| 首屏 JS gzip | < 200KB | 每次 PR |

### 失败后果
- 退出码 1 → 阻塞 CI，不得合并
- P0 预算超标 → 自动触发回滚检查 + 紧急修复
- P1 预算超标 → 24 小时内必须修复
- 连续 3 次 release 劣化 → 暂停功能开发，专向优化

### 对应 skill
- 强制执行：[`ci-trigger`](../skills/ci-trigger/SKILL.md)（含性能基准测试）
- 性能监控：[`frontend-perf`](../skills/frontend-perf/SKILL.md)
- 数据采集：[`skill-metrics`](../skills/skill-metrics/SKILL.md)
- 可观测中心：[`observability`](../skills/observability/SKILL.md)

## 性能严禁清单

引用 00 全局严禁清单，额外约束：
- ❌ 性能预算超标的代码合并到主分支（必须在预算内）
- ❌ 在主线程执行 CPU 密集计算（必须用 Web Worker 卸载）
- ❌ 无限制的内存缓存（必须有 LRU 淘汰 + 最大容量限制）
- ❌ 频繁的重渲染（必须用 `React.memo` / `useMemo` / `useCallback` 优化）
- ❌ 在循环中创建对象（必须预分配数组容量，避免反复 `append` / `push`）
- ❌ 全量重算（应只算增量/最新行，禁止每次都从头计算）
- ❌ 无意义的 `useEffect` 依赖数组（导致频繁重新执行）
- ❌ 在 `render` 阶段创建新对象/数组（每次渲染都产生新引用）
- ❌ 阻塞主线程的同步 I/O（前端必须异步）
