---
alwaysApply: false
globs: backend/**/*.py
---

# 日志规范

## 日志框架

- 标准 `logging` 模块（不引入 structlog 等第三方库）
- logger 命名: `logger = logging.getLogger(__name__)`
- 每个模块独立 logger，不共享

## 日志级别使用规范

| 级别 | 场景 | 示例 |
|---|---|---|
| DEBUG | 因子计算中间值、K线数据量、缓存命中 | `logger.debug("factor %s computed %d rows", name, len(df))` |
| INFO | API 请求/响应、回测完成、订单执行、任务启动 | `logger.info("backtest completed: %s, sharpe=%.2f", strategy, sharpe)` |
| WARNING | 降级处理（futu 不可用、TA-Lib fallback）、数据缺失 | `logger.warning("TA-Lib unavailable, using fallback for %s", factor)` |
| ERROR | 异常捕获（含异常类型和上下文） | `logger.error("futu connection failed: %s", e, exc_info=True)` |

## 结构化字段

关键操作必须包含的字段:

- API 请求: `code`, `kline_type`, `period`, `adjust`
- 因子计算: `factor_name`, `code`, `row_count`
- 回测: `strategy_name`, `kline_type`, `date_range`, `sharpe_ratio`
- 订单: `order_id`, `code`, `side`, `quantity`, `price`
- 告警: `alert_type`, `code`, `threshold`, `actual_value`

## 敏感信息过滤

禁止日志中出现:

- futu host/port 具体值
- 数据库完整路径
- 完整 K线 DataFrame（只记 `shape` + `head(3)`）
- API 密钥/密码

## 性能日志

- 因子计算耗时 > 1s: WARNING
- 回测执行耗时 > 5s: INFO（含耗时值）
- API 响应耗时 > 2s: WARNING
- 使用 `time.perf_counter()` 计时

```python
import time
start = time.perf_counter()
result = compute_factor(...)
elapsed = time.perf_counter() - start
if elapsed > 1.0:
    logger.warning("factor %s slow: %.2fs", factor_name, elapsed)
else:
    logger.debug("factor %s computed in %.2fs", factor_name, elapsed)
```

## 日志严禁清单

- 引用 [00-project-overview.md](./00-project-overview.md) 全局严禁清单
- `print()` 替代 `logger`
- 日志中记录完整 DataFrame（只记 `shape` + `head`）
- f-string 格式化 — 用 `%` 或 `{}` 占位符，便于 lazy 求值
- logger 中记录密码/密钥/token
- 在循环内记录 DEBUG 日志（性能敏感路径用条件判断）
