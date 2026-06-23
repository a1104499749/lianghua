---
alwaysApply: false
globs:
  - "backend/data_infrastructure/**/*.py"
  - "backend/domains/**/repositories.py"
  - "backend/infrastructure/**/repositories.py"
---

# 数据基础设施层开发规范

## 定位

数据基础设施层（`data_infrastructure/`）是介于 `domains` 和 `infrastructure` 之间的横切层，统一管理所有数据资产的调度、质量、缓存、血缘、版本、可观测性。它不包含任何业务规则，只提供数据层面的通用能力。

领域层通过 Protocol 定义仓储接口，数据基础设施层提供具体实现，通过依赖注入切换。领域层零感知，零改动。

## 分层规范

```
backend/data_infrastructure/
├── assets/                     # 数据资产定义
│   ├── base.py                 # DataAsset 基类
│   ├── types.py                # AssetType 枚举
│   └── status.py               # AssetStatus 枚举
├── dag/                        # DAG 调度引擎
│   ├── engine.py               # DAG 引擎核心
│   ├── priority_queue.py       # 优先级队列
│   └── providers/              # 各资产 Provider 实现
│       ├── kline_provider.py
│       ├── factor_provider.py
│       └── ...
├── quality/                    # 数据质量引擎
│   ├── engine.py               # 质量引擎核心
│   └── validators/             # 各类型 validator
│       ├── completeness.py
│       ├── format.py
│       ├── logic.py
│       ├──时序.py
│       ├── outlier.py
│       └── score.py
├── cache/                      # 缓存管理器
│   ├── manager.py              # CacheManager 统一入口
│   ├── l1.py                   # L1 内存缓存（LRU）
│   ├── l2.py                   # L2 diskcache
│   └── l3.py                   # L3 SQLite 持久化
├── lineage/                    # 血缘追踪器
│   ├── tracker.py              # LineageTracker
│   └── storage.py              # 血缘存储（SQLite）
├── versioning/                 # 版本管理器
│   └── manager.py              # VersionManager
├── observability/              # 可观测中心
│   └── center.py               # ObservabilityCenter
├── realtime/                   # 实时数据处理
│   └── processor.py
├── pipelines/                  # 数据管道
│   └── pipeline.py
├── repositories/               # Repository 实现（实现领域层 Protocol）
│   ├── market_data_repo.py
│   ├── factor_repo.py
│   └── ...
├── events/                     # 数据事件类型（复用 event_bus）
│   └── data_events.py
└── tests/
```

## 数据资产规范

每个数据资产必须继承 `DataAsset` 基类，包含以下核心字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `asset_id` | `str` | 全局唯一标识，格式 `{asset_type}:{symbol}:{period}` |
| `asset_type` | `AssetType` | 资产类型枚举（KLINE / FACTOR / SIGNAL / ...） |
| `status` | `AssetStatus` | 资产状态（PENDING / LOADING / READY / STALE / ERROR） |
| `version` | `int` | 版本号，单调递增 |
| `depends_on` | `list[str]` | 上游资产 ID 列表 |
| `quality_score` | `float` | 质量评分 0-100 |
| `updated_at` | `datetime` | 最后更新时间 |

```python
# ✅ 正确：继承 DataAsset 基类
class KLineAsset(DataAsset):
    asset_type: AssetType = AssetType.KLINE
    period: str
    symbol: str

# ❌ 错误：不继承基类，字段缺失
class KLineData:
    code: str
    data: list
```

## DAG 开发规范

### Provider 接口约定

每个 Provider 必须实现以下三个方法：

```python
class BaseAssetProvider(Protocol):
    async def load_asset(self, asset_id: str) -> DataAsset:
        """加载数据资产，返回完整资产对象"""
        ...

    async def cancel(self, asset_id: str) -> None:
        """取消加载任务"""
        ...

    async def get_progress(self, asset_id: str) -> float:
        """返回 0.0 ~ 1.0 的进度"""
        ...
```

### 依赖注册

依赖关系通过 DAG 引擎注册，不硬编码在 Provider 内部：

```python
# ✅ 正确：通过 DAG 引擎声明依赖
dag_engine.register_dependency(
    asset_id="factor:momentum_5:000001:day",
    depends_on=["kline:000001:day"]
)

# ❌ 错误：Provider 内部硬编码依赖
class FactorProvider:
    async def load_asset(self, asset_id):
        kline = await KlineProvider().load_asset(...)  # 直接调用其他 Provider
```

### 失效传播

上游资产更新后，下游资产状态自动置为 `STALE`，级联传播到所有依赖方。失效传播由 DAG 引擎统一处理，Provider 不自行处理。

### 优先级体系

| 优先级 | 名称 | 调度策略 | 典型场景 |
|---|---|---|---|
| P0 | 即时 | 抢占式，立即执行 | 实时行情、用户当前查看的 K 线 |
| P1 | 快速 | 高优先级队列，延迟 < 100ms | 因子计算、信号生成 |
| P2 | 后台 | 普通队列，批量执行 | 历史数据补全、批量计算 |
| P3 | 空闲 | 仅系统空闲时执行 | 数据归档、血缘聚合 |

## 质量校验规范

采用 6 层校验体系，每个数据类型必须有对应的 validator：

| 层级 | 校验内容 | 失败处理 |
|---|---|---|
| L1 完整性 | 数据行数、时间范围是否完整 | 标记 STALE，触发回源 |
| L2 格式 | 字段类型、取值范围、null 值比例 | 标记 ERROR，记录异常 |
| L3 逻辑 | 业务逻辑校验（开高低收关系、成交量非负） | 质量扣分，记录异常 |
| L4 时序 | 时间序列连续性、单调性、重复值 | 质量扣分，自动修复（去重/插值） |
| L5 异常值 | 统计异常检测（3σ / IQR） | 质量扣分，标记可疑 |
| L6 质量评分 | 综合得分 0-100 | 低于阈值触发告警 |

```python
# ✅ 正确：每个数据类型注册 validator
quality_engine.register_validator(
    asset_type=AssetType.KLINE,
    validators=[CompletenessValidator(), FormatValidator(), LogicValidator(),
                TemporalValidator(), OutlierValidator(), QualityScoreValidator()]
)
```

## 缓存开发规范

### 统一入口

所有缓存操作必须通过 `CacheManager`，禁止各模块自建缓存：

```python
# ✅ 正确：走 CacheManager
cache = CacheManager()
data = await cache.get(asset_id)
await cache.set(asset_id, data, ttl=3600)

# ❌ 错误：自建缓存
_local_cache = {}  # 模块级字典
class SomeClass:
    _cache = {}     # 类级缓存
```

### 三级缓存架构

| 层级 | 介质 | 容量 | 典型耗时 | 淘汰策略 |
|---|---|---|---|---|
| L1 | 内存 | 1000 条 | < 1ms | LRU |
| L2 | diskcache | 1GB | < 10ms | LRU + TTL |
| L3 | SQLite | 无限制 | < 50ms | 按版本清理 |

### 缓存键格式

```
{asset_type}:{symbol}:{period}:{version}
```

示例：`kline:000001:day:3`、`factor:momentum_5:000001:day:2`

版本号用于失效控制，上游更新时版本号递增，缓存自然失效。

## 血缘规范

所有计算类数据（因子、信号、回测结果等）必须记录血缘，包含：

| 字段 | 说明 |
|---|---|
| `upstream_assets` | 上游资产 ID 列表 |
| `processing_steps` | 处理步骤描述（算法名、参数） |
| `compute_engine` | 计算引擎（pandas / numpy / talib / duckdb） |
| `duration_ms` | 计算耗时（毫秒） |
| `quality_score` | 质量评分 |
| `computed_at` | 计算时间 |

```python
# ✅ 正确：计算完成后记录血缘
async def compute_factor(self, asset_id: str):
    start = time.perf_counter()
    result = await self._do_compute(asset_id)
    duration = (time.perf_counter() - start) * 1000

    lineage_tracker.record(
        asset_id=asset_id,
        upstream_assets=["kline:000001:day"],
        processing_steps=[{"algo": "talib.RSI", "params": {"timeperiod": 14}}],
        compute_engine="talib",
        duration_ms=duration,
        quality_score=result.quality_score,
    )
    return result
```

## 版本管理规范

### SQLite 加列方案

现有数据表通过加列兼容，不破坏现有结构：

```sql
ALTER TABLE kline ADD COLUMN version INT DEFAULT 0;
```

### 查询约定

查询默认取 `MAX(version)` 的数据，历史版本保留用于回溯：

```python
# ✅ 正确：默认取最新版本
def get_kline(self, code: str, period: str) -> list[KLine]:
    cursor.execute("""
        SELECT * FROM kline
        WHERE code = ? AND period = ?
        AND version = (SELECT MAX(version) FROM kline WHERE code = ? AND period = ?)
    """, (code, period, code, period))
```

### 版本递增规则

- 上游数据更新 → 版本号 +1
- 计算逻辑变更 → 版本号 +1
- 数据修复 → 版本号 +1
- 任何导致数据内容变化的操作都必须递增版本

## Repository 迁移规范

### 迁移原则

1. **领域层零改动**：Protocol 定义不变，仅切换实现类
2. **依赖注入切换**：通过 `deps.py` 工厂函数切换实现
3. **性能对比测试**：迁移前后必须有基准测试，性能不下降方可上线

### 迁移步骤

```python
# Step 1: 领域层 Protocol 不变（已存在）
# backend/domains/market_data/repositories.py
class MarketDataRepository(Protocol):
    async def get_kline(self, code: str, period: str) -> list[KLine]: ...

# Step 2: 数据基础设施层新实现
# backend/data_infrastructure/repositories/market_data_repo.py
class CachedMarketDataRepository:
    """带缓存 + 质量校验 + 血缘追踪的仓储实现"""
    def __init__(self, cache_manager, quality_engine, lineage_tracker):
        ...
    async def get_kline(self, code: str, period: str) -> list[KLine]:
        ...

# Step 3: deps.py 切换（灰度发布）
# backend/presentation/api/v1/deps.py
def get_market_data_repo() -> MarketDataRepository:
    if USE_DATA_INFRA:  # 配置开关
        return CachedMarketDataRepository(
            cache_manager=CacheManager(),
            quality_engine=QualityEngine(),
            lineage_tracker=LineageTracker(),
        )
    else:
        return DuckdbMarketDataRepository()  # 旧实现
```

### 性能对比要求

迁移前后必须跑 `backend/tests/test_perf_bench.py`，满足：
- P95 延迟不上升
- 缓存命中率 ≥ 95%
- 内存占用不超过旧实现的 120%

## 验证方式（机器可执行 · 2026-06-23 新增）

### 静态扫描（arch-audit 自动执行）
```bash
# 退出码 0 = 通过，非 0 = 失败
# 1. 领域层不能直接 import data_infrastructure
grep -rn "from data_infrastructure" backend/domains/ --include="*.py"    # 期望 0 行
grep -rn "import data_infrastructure" backend/domains/ --include="*.py"  # 期望 0 行

# 2. 数据基础设施层不能包含业务规则（因子计算、信号生成等）
grep -rn "def compute_factor" backend/data_infrastructure/ --include="*.py"  # 期望 0 行
grep -rn "def generate_signal" backend/data_infrastructure/ --include="*.py" # 期望 0 行

# 3. 禁止各模块自建缓存（必须走 CacheManager）
grep -rn "_cache\s*=\s*{" backend/data_infrastructure/ --include="*.py"      # 期望 0 行
grep -rn "LRUCache\|functools.lru_cache" backend/data_infrastructure/ --include="*.py" | grep -v "l1.py"  # 期望 0 行

# 4. Provider 不能直接调用其他 Provider（必须通过 DAG 依赖）
grep -rn "Provider()" backend/data_infrastructure/dag/providers/ --include="*.py" | grep -v "class.*Provider"  # 期望 0 行

# 5. 数据事件必须通过 EventBus 发布
grep -rn "event_bus.publish\|EventBus.*publish" backend/data_infrastructure/ --include="*.py"  # 期望 >0 行（验证存在调用）
```

### 自动化测试
```bash
python -m pytest backend/tests/test_data_infra/ -x --timeout=60
python -m pytest backend/tests/test_data_infra/test_dag_engine.py -v
python -m pytest backend/tests/test_data_infra/test_cache_manager.py -v
python -m pytest backend/tests/test_data_infra/test_quality_engine.py -v
python -m pytest backend/tests/test_data_infra/test_lineage_tracker.py -v
python -m pytest backend/tests/test_data_infra/test_repo_migration.py -v
```

### KPI 阈值
| 指标 | 阈值 | 监控 |
|---|---|---|
| 缓存命中率 | ≥ 95% | 每次 release |
| L1 缓存命中率 | ≥ 90% | 每次 release |
| DAG 调度延迟 | < 10ms | 每次 release |
| 质量校验覆盖率 | 100%（每种 AssetType 都有 validator） | 每次 PR |
| 血缘记录覆盖率 | ≥ 95%（计算类资产） | 每周 |
| Repository 迁移性能下降率 | ≤ 0%（不得下降） | 每次 release |

### 失败后果
- 退出码 1 → 阻塞 CI
- 触发 `arch-audit` skill 自动扫描
- 领域层引用违规 → 升级人工 review
- 缓存命中率不达标 → 禁止上线

### 对应 skill
- 强制执行：[`arch-audit`](../skills/arch-audit/SKILL.md)
- 性能基准：[`ci-trigger`](../skills/ci-trigger/SKILL.md)
- 数据质量：[`data-quality-check`](../skills/data-quality-check/SKILL.md)

## 数据基础设施严禁清单

引用 00 全局严禁清单，额外约束：
- ❌ 领域层直接 `import data_infrastructure`（必须通过 Protocol + 依赖注入）
- ❌ 数据基础设施层包含业务规则（因子计算、信号生成、策略逻辑等）
- ❌ 各模块自建缓存（必须统一走 CacheManager）
- ❌ 数据事件不通过 EventBus 发布（直接调用 handler）
- ❌ Provider 直接调用其他 Provider（必须通过 DAG 依赖注册）
- ❌ 缓存键不遵循 `{asset_type}:{symbol}:{period}:{version}` 格式
- ❌ 计算类数据不记录血缘（跳过 lineage_tracker.record）
- ❌ 数据更新不递增版本号（version 字段不变）
