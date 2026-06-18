---
alwaysApply: false
globs:
  - "backend/domains/**/*.py"
  - "backend/applications/**/*.py"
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

## 性能严禁清单

- 引用 [00-project-overview.md](./00-project-overview.md) 全局严禁清单
- 因子函数中硬编码 TA-Lib（必须 `_HAS_TALIB` 判断）
- TA-Lib 已有的指标手写实现
- SQLite 连接不使用 `with`/`finally`
- 在回测循环内创建 DataFrame
- 全量重算因子（应只算增量/最新行）
