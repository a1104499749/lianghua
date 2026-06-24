---
alwaysApply: false
globs: backend/data_infrastructure/**/*.py
---

# 数据基础设施层开发规范

> 本规则适用于 `backend/data_infrastructure/` 目录下的所有 Python 文件。
> 配套文档：[数据基础设施层总体设计方案-v4.0](../../docs/重构方案/数据基础设施层总体设计方案-v3.0.md)

## 分层定位

数据基础设施层位于 Domain Layer 与 Infrastructure Layer 之间，实现领域层定义的 Repository Protocol。

```
Domain Layer（业务逻辑）
  └─ 通过 Repository Protocol 要数据
Data Infrastructure Layer（本层）
  └─ DAG引擎 · 质量引擎 · 缓存管理器 · 血缘追踪器 · 版本管理器 · 可观测中心
Infrastructure Layer（纯技术）
  └─ SQLite · DuckDB · WebSocket · 富途API
```

## 三条硬约束

1. **领域层不依赖本层**：领域层只定义 Repository Protocol，本层实现这些接口
2. **本层不含业务规则**：K线校验/缓存/血缘属于本层；因子计算逻辑/信号规则/风控策略属于领域层
3. **通过事件解耦**：发布数据就绪/过期/错误事件，复用 `event_bus/bus.py`，不另建事件系统

## 目录结构

```
backend/data_infrastructure/
├── assets/                 # 数据资产定义（DataAsset + AssetType + AssetStatus）
├── dag/                    # DAG 调度引擎
│   ├── engine.py           # DAGEngine Protocol + Impl
│   ├── priority_queue.py   # 优先级队列
│   └── providers/          # DataProvider 实现（KLineProvider/FactorProvider/...）
├── quality/                # 数据质量引擎
│   ├── engine.py           # QualityEngine Protocol + Impl
│   └── validators/         # 校验器（kline_validator/factor_validator/...）
├── cache/                  # 缓存管理器（L1/L2/L3 三级）
├── lineage/                # 血缘追踪器
├── versioning/             # 版本管理器
├── observability/          # 可观测中心
├── container.py            # 容器 facade（统一初始化入口）
└── events/types.py         # 数据事件类型定义
```

## Protocol 接口规范

所有接口使用 `Protocol`（无 `I` 前缀），类型注解完整，有 docstring。

```python
# ✅ 正确
class DAGEngine(Protocol):
    def submit(self, asset_id: str, priority: Priority) -> None: ...
    def get_asset(self, asset_id: str, timeout: Optional[float] = None) -> Any: ...

# ❌ 错误：ABC + I 前缀
class IDAGEngine(ABC):
    @abstractmethod
    def submit(self, asset_id: str, priority: Priority) -> None: ...
```

## Provider 开发规范

新增数据类型 Provider 需遵循：

1. **实现 DataProvider Protocol**：`load_asset()` / `cancel()` / `get_progress()`
2. **注册依赖关系**：在 `_DEPENDENCY_RULES` 中声明 `depends_on`
3. **集成质量校验**：注册对应类型的校验器
4. **记录血缘**：`load_asset()` 完成后调用 `lineage_tracker.record_lineage()`
5. **版本管理**：`load_asset()` 完成后调用 `version_manager.record_version()`
6. **asset_id 格式**：`{type}:{symbol}:{period}[:{extra}]`

```python
class FactorProvider:
    @property
    def asset_type(self) -> AssetType:
        return AssetType.FACTOR

    def load_asset(self, asset: DataAsset) -> Any:
        # 1. 解析 asset_id
        # 2. 获取上游数据（DAG 已加载，命中缓存）
        # 3. 计算因子（调用领域层 FactorCalculator）
        # 4. 质量校验
        # 5. 持久化
        # 6. 版本管理
        # 7. 记录血缘
```

## 声明式因子定义规范（Phase 3a，借鉴 Qlib）

借鉴 Qlib 表达式引擎思想，因子定义从硬编码转为声明式配置：

```python
# ✅ 声明式定义（Phase 3a 目标）
@factor(name="rsi_14", category="技术指标", depends_on=["close"])
def rsi_14(close: pd.Series, period: int = 14) -> pd.Series:
    ...

# ❌ 硬编码（逐步迁移）
class FactorCalculator:
    def _compute_rsi_14(self, df: pd.DataFrame) -> pd.Series: ...
```

**约束**：
- 不引入 Qlib 依赖，用 Python 装饰器 + DAG 引擎自研
- 因子逻辑保留在领域层（`domains/factor/`），声明式注册在数据基础设施层
- 公共子表达式（如 EMA12）自动复用，借鉴 QuantFlow 编译器优化思想

## 流批一体计算规范（Phase 3a，借鉴 QuantFlow）

借鉴 QuantFlow 流批一体思想，离线全量与实时增量复用同一套因子逻辑：

```python
# 同一套因子逻辑，双运行时
@factor(name="rsi_14", mode=ComputeMode.BOTH)
def rsi_14(close: pd.Series, period: int = 14) -> pd.Series:
    ...

# BatchRuntime：离线全量计算（历史数据）
# StreamRuntime：实时增量计算（WebSocket 推送）
```

**约束**：
- 不引入 DolphinDB/Polars，用 SQLite + Python 实现
- 离线/实时数值一致性：相对误差 ≤ 1e-6
- 降级机制：计算引擎异常时降级为前端本地计算

## 版本管理规范

SQLite 加列方案，零侵入兼容现有表结构：

```sql
-- 现有表只加列，不改结构
ALTER TABLE kline_cache ADD COLUMN version INT DEFAULT 0;
ALTER TABLE factor_results ADD COLUMN version INT DEFAULT 0;
```

- 旧代码写入不带 version，自动使用默认值 0
- 新代码写入带 version，支持按版本查询/回滚
- 查询默认取 `MAX(version)`

## 严禁清单

- ❌ 业务代码 `import sqlite3`（通过 Repository Protocol 访问）
- ❌ 业务代码 `import futu`（通过 FutuMarketDataRepository）
- ❌ 领域层 import data_infrastructure（反向依赖）
- ❌ 本层包含业务规则（因子计算逻辑/信号规则/风控策略）
- ❌ 引入 Qlib/QuantFlow/DolphinDB/Polars 依赖
- ❌ ABC + `I` 前缀（必须 `Protocol`，无 `I` 前缀）
- ❌ f-string 构造 SQL（必须参数化占位符）
- ❌ 另建事件系统（复用 `event_bus/bus.py`）

## 速查命令

```bash
# 检查 Protocol 合规
grep -rn "from abc import" backend/data_infrastructure/ --include="*.py"
grep -rn "class I[A-Z]" backend/data_infrastructure/ --include="*.py"

# 检查业务代码不 import data_infrastructure
grep -rn "from data_infrastructure" backend/domains/ --include="*.py"

# 检查不引入重型依赖
grep -rn "import qlib\|import quantflow\|import dolphindb\|import polars" backend/ --include="*.py"
```
