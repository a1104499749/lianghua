---
alwaysApply: false
globs: backend/**/*.py,frontend/src/**/*.{ts,tsx}
---

# 性能预算规则

> 本规则适用于所有性能敏感代码。
> 配套文档：[数据基础设施层执行与验收文档-v3.0](../../docs/重构方案/数据基础设施层执行与验收文档-v2.0.md) §7.2

## 性能预算总表

| 操作 | 预算 | 度量方法 | 超预算处理 |
|------|------|---------|-----------|
| K 线缓存命中加载 | ≤ 50ms | `time.perf_counter()` 包裹 `get_kline()` | 检查缓存键/序列化 |
| K 线回源加载（日线） | ≤ 500ms | `time.perf_counter()` 包裹完整回源 | 检查富途 API/网络 |
| 因子计算（单因子） | ≤ 100ms | `time.perf_counter()` 包裹 `calculate_factor()` | 检查算法/向量化 |
| 单标的 49 因子全量计算 | ≤ 20ms | 10 年日频，循环 10 次取均值 | 检查公共节点复用 |
| DAG 调度延迟 | ≤ 10ms | 从提交到开始执行 | 检查队列/锁竞争 |
| 骨架屏显示 | ≤ 50ms | `performance.now()` | 检查组件渲染 |
| 前端指标渲染 | ≤ 100ms | Performance API P95 | 检查重渲染 |
| 实时行情增量计算延迟 | ≤ 5ms | 入库到因子生成 P95 | 检查增量逻辑 |
| 流式因子计算延迟 | ≤ 50ms | WS 接收到 UI 更新 | 检查 WS/渲染 |
| 历史结果复现 | ≤ 1min | 单标的复现操作 | 检查版本查询 |

## 缓存命中率预算

| 层级 | 目标 | 度量方法 | 低于目标处理 |
|------|------|---------|-------------|
| L1 内存缓存 | ≥ 90% | `cache.get_hit_rate('l1')` | 调整 LRU 容量 |
| L2 diskcache | ≥ 80% | `cache.get_hit_rate('l2')` | 调整 TTL |
| L3 SQLite | ≥ 60% | `cache.get_hit_rate('l3')` | 检查索引 |
| 整体缓存 | ≥ 95% | L1+L2+L3 加权 | 综合分析 |
| DAG 公共节点复用 | ≥ 60% | 命中次数/总请求 | 检查依赖图 |
| 预取命中率 | ≥ 70% | 预取命中/点击下一只 | 调整预取策略 |

## 内存预算

| 指标 | 预算 | 度量方法 | 超预算处理 |
|------|------|---------|-----------|
| 8 小时内存增长 | < 10% | `psutil.Process().memory_info()` 采样 | 检查内存泄漏 |
| L1 缓存容量 | ≤ 256MB | `cachetools.LRUCache` maxsize | 调整 maxsize |
| 单标的因子内存 | ≤ 50MB | 全量 49 因子 DataFrame | 检查数据类型 |
| 前端 Bundle | ≤ 2MB | vite build 输出 | 代码分割 |

## 性能测试规范

### 后端性能测试

```python
import time
import pytest

@pytest.mark.benchmark
def test_kline_cache_hit_performance(benchmark):
    """K 线缓存命中 ≤ 50ms"""
    result = benchmark(infra.get_kline, code="SH.600519", kline_type="K_DAY")
    assert benchmark.stats['mean'] < 0.050  # 50ms
```

### 前端性能测试

```typescript
// 使用 Performance API
performance.mark('kline-load-start');
// ... 加载 K 线
performance.mark('kline-load-end');
const duration = performance.measure('kline-load', 'kline-load-start', 'kline-load-end');
expect(duration.duration).toBeLessThan(50); // 50ms
```

## 性能回归检测

每次 PR 必须通过性能门禁：

```bash
# 后端性能测试
pytest tests/data_infrastructure/benchmarks/ --benchmark-only

# 前端构建体积检查
npx vite build && du -sh dist/

# arch-audit（含性能约束检查）
python .trae/skills/arch-audit/scripts/scan.py
```

## 性能优化原则

1. **先测量再优化**：用 `perf_counter` / Performance API 定位瓶颈，不盲目优化
2. **缓存优先**：热数据走 L1，冷数据走 L2/L3，避免回源
3. **公共节点复用**：DAG 引擎自动识别公共子表达式（借鉴 QuantFlow）
4. **增量计算**：实时数据走增量路径，不全量重算（借鉴 QuantFlow 流批一体）
5. **懒加载**：按需计算，DAG 引擎自动检查依赖

## 性能告警

| 级别 | 条件 | 处理 |
|------|------|------|
| P0 严重 | 数据源不可用、加载 > 5s | 系统通知 + 前端弹窗 |
| P1 警告 | 延迟 > 1s、命中率 < 70% | 通知栏提示 |
| P2 提示 | 单次超预算 | 日志记录 |

## 严禁清单

- ❌ 全量重算（必须支持增量计算）
- ❌ 同步回源（必须异步 + 骨架屏）
- ❌ 无限缓存（必须有 TTL/LRU 淘汰）
- ❌ 前端白屏（必须骨架屏 ≤ 50ms）
- ❌ 内存泄漏（8 小时增长 < 10%）

## 速查命令

```bash
# 后端性能测试
cd backend && pytest tests/data_infrastructure/ -v -m "benchmark"

# 前端构建体积
cd frontend && npx vite build && du -sh dist/

# 缓存命中率
curl http://localhost:8000/api/v1/data-health/cache/stats
```
