# lianghua 后端 DDD 重构迁移计划 v1.0

> **文档版本**: v1.0
> **基于**: [后端物理文件架构调整.md](./后端物理文件架构调整.md)
> **创建日期**: 2026-06-16
> **配套文档**: [V2版本功能规划-v2.md](./V2版本功能规划-v2.md)
>
> **目标**: 将当前「按技术分层」结构（core/strategies/risk/...）重构为「按 DDD 边界上下文」结构（config/shared/domains/applications/infrastructure/presentation/event_bus），同时修复 V2 Part A 中的后端 P0/P1 问题。

---

## 1. 当前结构 vs 目标结构

### 1.1 当前结构（重构前）

```
backend/
├── config.py                      # 单一配置
├── web/                           # FastAPI 入口
│   ├── api/                       # 15 个 router（alerts/data_ops/events/...）
│   ├── main.py
│   └── ws.py
├── core/                          # 14 个核心模块
│   ├── backtest_engine.py
│   ├── data_cache.py
│   ├── duckdb_analytics.py
│   ├── evaluation.py
│   ├── event_engine.py
│   ├── futu_client.py
│   ├── market_rules.py
│   ├── minute_aggregator.py
│   ├── multi_period.py
│   ├── scheduler.py
│   ├── services.py
│   ├── stats_algorithms.py
│   ├── virtual_bar.py
│   ├── cache_monitor.py
│   └── utils/                     # 工具层（cache.py, retry.py, logger.py, env.py）
├── factors/                       # 4 文件（__init__/base/factor_lib/technical）
├── risk/                          # 7 文件（manager + 6 子模块）
├── strategies/                    # 7 文件（base/registry/ma/macd/rsi/optimizer）
├── detectors/                     # 2 文件
├── alerts/                        # 4 文件
└── research/                      # 1 文件
```

### 1.2 目标结构（DDD 边界上下文）

```
backend/
├── config/                        # 配置层（4 文件）
│   ├── settings.py                # Pydantic Settings
│   ├── market.py                  # 市场配置
│   ├── factor.py                  # 因子配置
│   └── backtest.py                # 回测配置
│
├── shared/                        # 共享内核
│   ├── domain/                    # 共享领域对象
│   │   ├── values.py              # StockCode, KLineType, Period
│   │   └── exceptions.py          # 统一异常
│   ├── application/               # 共享应用逻辑
│   │   └── dto.py                 # 基础DTO
│   └── infrastructure/            # 共享基础设施
│       ├── logging.py             # loguru 封装
│       ├── caching.py             # diskcache 抽象
│       ├── retry.py               # tenacity 重试
│       └── database.py            # SQLite + DuckDB 连接
│
├── domains/                       # 领域层（核心！按边界上下文拆分）
│   ├── market_data/               # ✅ 市场数据上下文
│   │   ├── entities.py            # KLine, Stock
│   │   ├── services.py            # K线对齐、复权计算
│   │   └── repositories.py        # 接口定义
│   │
│   ├── factor/                    # ✅ 因子上下文
│   │   ├── entities.py            # Factor, FactorValue
│   │   ├── services.py            # FactorCalculator（factor_lib）
│   │   └── repositories.py        # 接口定义
│   │
│   ├── strategy/                  # ✅ 策略上下文
│   │   ├── entities.py            # Strategy, Signal
│   │   ├── services.py            # 信号生成
│   │   └── repositories.py        # 接口定义
│   │
│   ├── backtest/                  # ✅ 回测上下文
│   │   ├── entities.py            # Backtest, EquityCurve
│   │   ├── services.py            # 两层回测引擎
│   │   └── repositories.py        # 接口定义
│   │
│   └── alert/                     # ✅ 预警上下文
│       ├── entities.py            # AlertRule, AlertEvent
│       ├── services.py            # 信号匹配
│       └── repositories.py        # 接口定义
│
├── applications/                  # 应用层（编排）
│   ├── market_data/
│   ├── factor/
│   ├── backtest/
│   ├── strategy/
│   └── alert/
│
├── infrastructure/                # 基础设施层（具体实现）
│   ├── market_data/
│   │   ├── repositories.py        # SQLiteMarketDataRepository
│   │   ├── futu_client.py         # 富途API实现
│   │   └── cache.py               # K线缓存实现
│   ├── factor/
│   ├── backtest/
│   └── alert/
│
├── presentation/                  # 表现层（FastAPI）
│   ├── api/v1/
│   ├── middleware/
│   └── main.py                    # FastAPI 入口
│
└── event_bus/                     # 进程内事件总线
    ├── bus.py
    └── handlers.py
```

---

## 2. 文件迁移 Mapping 表

### 2.1 core/ 目录 → 多个目标位置

| 源文件 | 目标位置 | 备注 |
|--------|----------|------|
| `core/futu_client.py` | `infrastructure/market_data/futu_client.py` | 富途 API 客户端 |
| `core/data_cache.py` | `infrastructure/market_data/cache.py` + `shared/infrastructure/database.py` | 拆分：缓存逻辑 vs 数据库连接 |
| `core/duckdb_analytics.py` | `shared/infrastructure/database.py` | DuckDB 连接器 |
| `core/backtest_engine.py` | `domains/backtest/services.py` | 回测引擎核心 |
| `core/evaluation.py` | `domains/backtest/services.py` | 评价体系 |
| `core/event_engine.py` | `event_bus/bus.py` | 事件总线 |
| `core/scheduler.py` | `shared/infrastructure/scheduler.py`（新建） | 调度器 |
| `core/market_rules.py` | `shared/domain/values.py` | 市场规则值对象 |
| `core/minute_aggregator.py` | `domains/market_data/services.py` | K线聚合 |
| `core/multi_period.py` | `domains/market_data/services.py` | 多周期分析 |
| `core/virtual_bar.py` | `domains/market_data/services.py` | 虚拟K线 |
| `core/services.py` | `applications/{context}/services.py` | 业务编排（按需拆分） |
| `core/stats_algorithms.py` | `domains/factor/services.py` | 统计算法 |
| `core/cache_monitor.py` | `infrastructure/market_data/cache_monitor.py` | 缓存监控 |
| `core/utils/cache.py` | `shared/infrastructure/caching.py` | diskcache 抽象 |
| `core/utils/retry.py` | `shared/infrastructure/retry.py` | tenacity 重试 |
| `core/utils/logger.py` | `shared/infrastructure/logging.py` | loguru 封装 |
| `core/utils/env.py` | `config/settings.py` | 环境变量 |

### 2.2 strategies/ 目录 → domains/strategy/

| 源文件 | 目标位置 | 备注 |
|--------|----------|------|
| `strategies/base.py` | `domains/strategy/entities.py` + `domains/strategy/services.py` | 拆分：基类 vs 信号生成 |
| `strategies/ma_strategy.py` | `domains/strategy/services.py` | 保留 |
| `strategies/macd_strategy.py` | `domains/strategy/services.py` | 保留 |
| `strategies/rsi_strategy.py` | `domains/strategy/services.py` | 保留 |
| `strategies/registry.py` | `domains/strategy/registry.py` | 策略注册中心（DDD 模式可加） |
| `strategies/strategy_optimizer.py` | `domains/strategy/services.py` | 优化器 |

### 2.3 factors/ 目录 → domains/factor/

| 源文件 | 目标位置 | 备注 |
|--------|----------|------|
| `factors/base.py` | `domains/factor/entities.py` | 因子基类 |
| `factors/factor_lib.py` | `domains/factor/services.py` | 因子实现 |
| `factors/technical.py` | `domains/factor/services.py` | 旧技术因子（合并） |
| `factors/__init__.py` | `domains/factor/__init__.py` | 清理残留 import |

### 2.4 risk/ 目录 → domains/strategy/ + event_bus/

| 源文件 | 目标位置 | 备注 |
|--------|----------|------|
| `risk/risk_manager.py` | `domains/strategy/services.py` | 风险门面 |
| `risk/stop_loss.py` | `domains/strategy/services.py` | 4 种止损 |
| `risk/take_profit.py` | `domains/strategy/services.py` | 3 种止盈 |
| `risk/position_sizer.py` | `domains/strategy/services.py` | 仓位计算 |
| `risk/drawdown_control.py` | `domains/strategy/services.py` | 回撤控制 |
| `risk/concentration.py` | `domains/strategy/services.py` | 集中度 |
| `risk/metrics.py` | `domains/strategy/services.py` | 风险指标 |

### 2.5 alerts/ + detectors/ + research/ 目录

| 源文件 | 目标位置 | 备注 |
|--------|----------|------|
| `alerts/alert_engine.py` | `domains/alert/services.py` | 告警引擎 |
| `alerts/alert_evaluator.py` | `domains/alert/services.py` | 告警评估 |
| `alerts/alert_notifier.py` | `domains/alert/services.py` | 告警通知 |
| `detectors/anomaly_detector.py` | `domains/factor/services.py` | 异常检测 |
| `detectors/industry_analyzer.py` | `domains/factor/services.py` | 行业分析 |
| `research/vectorbt_screener.py` | `domains/factor/services.py` | vectorbt 筛选 |

### 2.6 web/ 目录 → presentation/

| 源文件 | 目标位置 | 备注 |
|--------|----------|------|
| `web/main.py` | `presentation/main.py` | FastAPI 入口 |
| `web/ws.py` | `presentation/ws.py` | WebSocket |
| `web/api/alerts.py` | `presentation/api/v1/alerts.py` | /api/v1/alerts |
| `web/api/analysis.py` | `presentation/api/v1/analysis.py` | /api/v1/analysis |
| `web/api/data_ops.py` | `presentation/api/v1/data_ops.py` | /api/v1/data_ops |
| `web/api/events.py` | `presentation/api/v1/events.py` | /api/v1/events |
| `web/api/factor_v2.py` | `presentation/api/v1/factor_v2.py` | /api/v1/factor_v2 |
| `web/api/factors.py` | `presentation/api/v1/factors.py` | /api/v1/factors |
| `web/api/finance.py` | `presentation/api/v1/finance.py` | /api/v1/finance |
| `web/api/indicators.py` | `presentation/api/v1/indicators.py` | /api/v1/indicators |
| `web/api/market.py` | `presentation/api/v1/market.py` | /api/v1/market |
| `web/api/risk.py` | `presentation/api/v1/risk.py` | /api/v1/risk |
| `web/api/scheduler.py` | `presentation/api/v1/scheduler.py` | /api/v1/scheduler |
| `web/api/stats.py` | `presentation/api/v1/stats.py` | /api/v1/stats |
| `web/api/trace.py` | `presentation/api/v1/trace.py` | /api/v1/trace |
| `web/api/trade_records.py` | `presentation/api/v1/trade_records.py` | /api/v1/trade_records |
| `web/api/api_utils.py` | `shared/infrastructure/api_utils.py` | API 工具函数（被全局使用） |
| `config.py` | `config/settings.py` | 配置 |

---

## 3. 迁移策略（分阶段执行）

### 3.1 Phase 1: shared/ 层（基础设施先行）

**目标**：建立 DDD 共享内核，所有领域层都依赖。

**步骤**：
1. 创建 `config/` 目录
2. 迁移 `config.py` → `config/settings.py`（基于 Pydantic Settings）
3. 创建 `shared/domain/values.py`（提取 KLineType、StockCode 等）
4. 创建 `shared/domain/exceptions.py`（统一异常）
5. 迁移 `core/utils/cache.py` → `shared/infrastructure/caching.py`
6. 迁移 `core/utils/retry.py` → `shared/infrastructure/retry.py`
7. 迁移 `core/utils/logger.py` → `shared/infrastructure/logging.py`
8. 迁移 `core/utils/env.py` → `config/settings.py`
9. 迁移 `core/duckdb_analytics.py` → `shared/infrastructure/database.py`
10. 迁移 `core/event_engine.py` → `event_bus/bus.py`
11. 保留 `core/utils/` 作为旧路径的 re-export shim

### 3.2 Phase 2: domains/ 层（按上下文拆分）

**目标**：建立 5 个 DDD 边界上下文。

**步骤**：
1. **market_data** 上下文：
   - `infrastructure/market_data/futu_client.py`（迁移）
   - `infrastructure/market_data/cache.py`（迁移 data_cache.py 拆解）
   - `domains/market_data/repositories.py`（新建接口）
   - `domains/market_data/services.py`（迁移 minute_aggregator/multi_period/virtual_bar/market_rules）
2. **factor** 上下文：
   - `domains/factor/entities.py`（迁移 base.py）
   - `domains/factor/services.py`（迁移 factor_lib.py/technical.py/stats_algorithms.py + detectors）
   - `domains/factor/repositories.py`（新建接口）
3. **backtest** 上下文：
   - `domains/backtest/entities.py`（新建 Backtest/EquityCurve/Trade 数据类）
   - `domains/backtest/services.py`（迁移 backtest_engine.py + evaluation.py）
   - `domains/backtest/repositories.py`（新建接口）
4. **strategy** 上下文：
   - `domains/strategy/entities.py`（新建 Strategy/Signal）
   - `domains/strategy/services.py`（迁移 strategies/ + risk/）
   - `domains/strategy/repositories.py`（新建接口）
5. **alert** 上下文：
   - `domains/alert/entities.py`（新建 AlertRule/AlertEvent）
   - `domains/alert/services.py`（迁移 alerts/）
   - `domains/alert/repositories.py`（新建接口）

### 3.3 Phase 3: applications/ 层（编排）

**目标**：实现业务用例编排（DTO 转换 + 跨上下文调用）。

**步骤**：
1. `applications/market_data/services.py`（编排：拉取 → 缓存 → 返回）
2. `applications/factor/services.py`（编排：因子计算 → 评价 → 报告）
3. `applications/backtest/services.py`（编排：回测 → 风险评估 → 报告）
4. `applications/strategy/services.py`（编排：策略信号 → 风控 → 执行）
5. `applications/alert/services.py`（编排：信号检测 → 通知）

### 3.4 Phase 4: infrastructure/ 层（具体实现）

**目标**：完成所有 SQLite/futu/外部依赖的具体实现。

### 3.5 Phase 5: presentation/ 层（FastAPI）

**目标**：迁移所有 router 到 `presentation/api/v1/`，加入版本前缀。

**步骤**：
1. 迁移 `web/main.py` → `presentation/main.py`
2. 迁移 `web/ws.py` → `presentation/ws.py`
3. 迁移所有 `web/api/*.py` → `presentation/api/v1/*.py`
4. 添加 `/api/v1/` 前缀（向后兼容可保留 `/api/`）
5. 保留 `web/api/` 作为 re-export shim

---

## 4. Part A 后端 P0/P1 修复计划

### 4.1 P0 后端问题（按修复顺序）

| 顺序 | 编号 | 问题 | 涉及文件 | 状态 |
|------|------|------|---------|------|
| 1 | **D-007** | futu-api 调用未使用 tenacity 重试 | `infrastructure/market_data/futu_client.py` + `shared/infrastructure/retry.py` | 待开始 |
| 2 | **D-006** | diskcache 缓存未接入生产 | `shared/infrastructure/caching.py` + `infrastructure/market_data/cache.py` | 待开始 |
| 3 | **B-001** | BacktestEngine 路径缺交易成本 | `domains/backtest/services.py`（重构 BacktestEngine 走 BaseStrategy 路径） | 待开始 |
| 4 | **B-002** | 基准对比缺失 | 新建 `domains/backtest/benchmark.py`（在 services.py 中） | 待开始 |
| 5 | **B-003** | quantstats 未集成 | 新建 `domains/backtest/pnl_report.py`（在 services.py 中） | 待开始 |
| 6 | **F-002** | IC/IR 评价体系缺失 | `domains/factor/services.py` + 新建 `domains/factor/evaluation.py` | 待开始 |
| 7 | **D-001** | 复权处理管道未独立验证 | `tests/test_adjustment_pipeline.py`（新建） | 待开始 |

### 4.2 P1 后端问题（节选）

| 顺序 | 编号 | 问题 | 涉及文件 |
|------|------|------|---------|
| 8 | **D-002** | K线缓存一致性 | `tests/test_v2_4path.py`（新建故障演练） |
| 9 | **D-003** | 虚拟K线边界条件 | `tests/test_virtual_bar.py`（扩边界） |
| 10 | **F-003** | TA-Lib 回退校准测试 | `tests/test_factors_talib_calibration.py`（已有，需核验） |
| 11 | **I-001** | 调度器持久化 | `infrastructure/market_data/scheduler_persist.py`（新建） |
| 12 | **I-002** | 事件引擎错误处理 | `event_bus/bus.py` 加 `@handle_errors` 装饰器 |

---

## 5. 兼容性策略

### 5.1 向后兼容（最小化）

- **不保留兼容层**：根据项目规则 5.2（`禁止写向后兼容代码`），本次重构**不写兼容 shim**
- **直接更新 import**：所有 `from core.xxx import yyy` 改为 `from domains.xxx.services import yyy`
- **使用 grep 自动化批量重命名**：
  ```bash
  grep -rln "from core\." backend/ --include="*.py" | xargs sed -i 's|from core\.|from |g'
  ```

### 5.2 测试同步迁移

- 所有 `tests/` 中引用旧路径的 import 同步更新
- 每次 Phase 后必须运行 `python -m pytest tests/ -x`

### 5.3 路由前缀策略

- 新路径：`/api/v1/*`（DDD 标准）
- 旧路径：`/api/*`（保留为重定向到 `/api/v1/*`，**仅此一项保留兼容**）
- WebSocket：保持 `/ws` 不变

---

## 6. 风险与回退

### 6.1 风险

| 风险 | 等级 | 缓解 |
|------|------|------|
| 大规模 import 错误 | 高 | 分阶段迁移 + 每阶段跑 pytest |
| 测试覆盖率不足 | 中 | 优先修复 P0 涉及的核心路径测试 |
| 数据迁移遗漏 | 中 | `data/` 目录保持不变，只动代码 |
| 第三方脚本依赖旧路径 | 低 | `scripts/*.py` 同步更新 |

### 6.2 回退

- 每次 Phase 提交一个 git commit
- 出现不可修复问题时 `git revert` 该 commit
- 关键数据（`data/quant_cache.db`）**不修改**

---

## 7. 执行计划（按本会话范围）

**本会话可完成**：
1. ✅ Phase 1: shared/ 完整迁移（config/ + shared/ + event_bus/）
2. ✅ Phase 2: market_data + factor + backtest 三个领域层迁移
3. ✅ D-007 + D-006 + B-001 + B-002 + B-003 五个 P0 修复
4. ✅ 更新 V2 规划文档
5. ✅ pytest tests/ 验证

**后续会话完成**：
- Phase 2 剩余：strategy + alert 上下文
- Phase 3: applications/ 层
- Phase 4: infrastructure/ 剩余
- Phase 5: presentation/ 迁移 + /api/v1/ 前缀
- 剩余 P1/P2 修复

---

## 8. 完成标准

- [ ] 5 个领域上下文（market_data/factor/backtest/strategy/alert）全部建立
- [ ] 6 个 P0 后端问题全部修复
- [ ] `pytest tests/` 全部通过
- [ ] `python scripts/smoke_test.py` 28/28 通过
- [ ] `python scripts/list_routes.py` 端点数量保持 123
- [ ] `python -m mypy backend/` 无新增错误
- [ ] V2版本功能规划-v2.md 中相应编号状态更新

---

> **下一步**: 按本计划开始 Phase 1（shared/ 迁移），所有变更在 [V2版本功能规划-v2.md](./V2版本功能规划-v2.md) 中跟踪。
