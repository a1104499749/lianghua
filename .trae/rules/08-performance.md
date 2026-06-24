---
alwaysApply: false
globs:
  - "backend/domains/**/*.py"
  - "backend/applications/**/*.py"
  - "frontend/src/**/*.{ts,tsx}"
---

# 性能优化规范

## 因子计算

- TA-Lib 优先: 能直接接入的因子必须用 TA-Lib 主实现
- `_HAS_TALIB` 标志判断，不硬编码 TA-Lib 调用
- `batch_compute` 批量计算优于逐个 `compute`
- `calculate_latest_score` 只算最新行（避免全量重算）
- 手写 fallback 必须与 TA-Lib 算法一致（Wilder 平滑用前 N 期 SMA 作初值）

## 数据库

| 场景 | 数据库 | 原因 |
|---|---|---|
| K线/因子矩阵查询（OLAP） | DuckDB | 列式存储，聚合快 |
| 配置/订单/持仓（OLTP） | SQLite | 行式存储，事务安全 |

- 连接管理: 必须使用 `try/finally` 或 `with` 确保 close
- 禁止连接泄漏
- 批量写入用 `executemany` 而非循环 `execute`
- 大查询使用 DuckDB 的 parquet 直接查询

## 回测引擎

- NumPy 向量化优于 Python for 循环
- 预分配数组: `np.zeros()` 而非 `list.append()`
- 避免在回测循环中创建 DataFrame
- 信号生成与成交执行分离（BacktestEngine 编排）

## 缓存策略

- K线缓存: SQLite 优先 -> futu-api 回源（`FutuMarketDataRepository` 自动处理）
- 因子矩阵缓存: DuckDB parquet
- 应用服务单例: `deps.py` 中 `_app_services` 字典懒加载（不重复实例化）

## 前端性能

- Web Worker 隔离: 粒子计算/实时计算放 `*.worker.ts`
- 代码分割: 8 领域 FeatureContent + SmartContextPanel 必须 `React.lazy` 懒加载
- 渲染优化: `React.memo` + `useMemo` 稳定引用
- 可见性暂停: `document.hidden` 时停 `requestAnimationFrame` / WS 订阅

## 验证方式（机器可执行 · 2026-06-21 优化版）

### 静态扫描（arch-audit + ci-trigger）
```bash
# 退出码 0 = 通过
grep -rn "talib\." backend/ --include="*.py" | grep -v "_HAS_TALIB"   # 期望 0 行
grep -rn "df\.append" backend/ --include="*.py"                       # 期望 0 行
grep -rn "for .* in .*:" backend/domains/backtest/ --include="*.py"  # 期望：仅信号生成循环
grep -rn "sqlite3.connect" backend/ --include="*.py" | grep -v "with"  # 期望 0 行
```

### 性能基准（pytest-benchmark）
```python
# backend/tests/test_perf_bench.py
def test_factor_compute_p95_under_100ms(benchmark):
    result = benchmark(compute_factor, "momentum_5", df_1000_rows)
    assert benchmark.stats.stats.mean < 0.1
```

### KPI 阈值
| 指标 | 阈值 | 监控 |
|---|---|---|
| TA-Lib 直调次数 | 0（必须 _HAS_TALIB 包裹） | 每次 PR |
| BacktestEngine p95 | < 5s（K_DAY / 252 行） | 每周 |
| 因子计算 p95 | < 1s | 每次 release |
| SQLite 连接泄漏 | 0 | 每次 PR |

### 失败后果
- 退出码 1 → 阻塞 CI
- 触发 `ci-trigger` skill（包含 perf benchmark）

### 对应 skill
- 强制执行：[`ci-trigger`](../skills/ci-trigger/SKILL.md)
- 量化采集：[`skill-metrics`](../skills/skill-metrics/SKILL.md)（K4 执行时长）

## 性能严禁清单

- 引用 [00-project-overview.md](./00-project-overview.md) 全局严禁清单
- 因子函数中硬编码 TA-Lib（必须 `_HAS_TALIB` 判断）
- TA-Lib 已有的指标手写实现
- SQLite 连接不使用 `with`/`finally`
- 在回测循环内创建 DataFrame
- 全量重算因子（应只算增量/最新行）
