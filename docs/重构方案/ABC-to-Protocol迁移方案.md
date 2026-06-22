# ABC → Protocol 统一迁移方案

**日期**：2026-06-22  
**背景**：审计报告 P1-7 建议"统一为 ABC 风格"，方向有误。项目 `.trae/rules` 白纸黑字规定使用 Protocol，且 Python 社区主流方向也是 Protocol。本文档给出正确的迁移方案。

---

## 一、执行摘要

| 维度 | 内容 |
|------|------|
| **方向** | 7 个 ABC 接口 → Protocol，去掉 `I` 前缀 |
| **不改的项** | `BaseStrategy(ABC)` — 基类非接口，ABC 更合适 |
| **影响文件数** | 约 25 个（domain 层 4 个 + infrastructure 层 8 个 + tests 3 个 + `__init__.py` 3 个 + `deps.py` + `.trae/rules` 1 个） |
| **工作量评估** | 下迭代（与 P1-6 Protocol 迁移到领域层同步做） |
| **验收方式** | 静态扫描零 ABC 残留 + pytest 全量通过 + pyright 无 Protocol 报错 |

---

## 二、背景与决策依据

### 2.1 审计报告 P1-7 的问题

审计报告原文：

> `domains/market_data/repositories.py` 使用 ABC + @abstractmethod（**项目约定**，I 前缀）  
> 应统一为 ABC 风格

**结论**：方向搞反了。

- `.trae/rules/00-project-overview.md` 硬约束第 2 条：**依赖注入必须用 FastAPI `Depends()` + Protocol**
- `.trae/rules/01-backend.md` 目录布局：`repositories.py (Protocol)`
- `.trae/rules/01-backend.md` 代码示例：`class MarketDataRepository(Protocol):`
- 项目新建领域（portfolio/risk/report/backtest）已全部使用 Protocol

早期领域（market_data/strategy/alert/factor）用了 ABC，是历史遗留，不是项目约定。

### 2.2 Python 社区主流方向

| 维度 | ABC | Protocol |
|------|-----|----------|
| PEP | PEP 3119（Python 2.7+） | PEP 544（Python 3.8+，3.12 进 `typing` 稳定） |
| 子类型 | 名义（必须继承） | 结构（签名匹配即符合） |
| FastAPI Depends | 可用，但 Fake 必须继承 | 天然契合，Fake 零成本 |
| 社区趋势 | 维护模式 | **活跃推荐**（Guido 参与设计） |

**结论**：统一为 Protocol 符合项目规范、社区方向、且降低测试 Fake 成本。

---

## 三、现状全景统计

### 3.1 待迁移的 7 个 ABC 接口

| # | 接口名（现状） | 目标名 | 所在文件 | 实现类（infrastructure） | 引用文件数 |
|--|-------------------|--------|----------|---------------------------|------------|
| 1 | `IPrefetchTaskRepository(ABC)` | `PrefetchTaskRepository(Protocol)` | `domains/market_data/repositories.py` | `InMemoryPrefetchTaskRepository`、`SQLitePrefetchTaskRepository` | 3 |
| 2 | `IRealtimeMarketDataRepository(ABC)` | `RealtimeMarketDataRepository(Protocol)` | `domains/market_data/repositories.py` | `SQLiteRealtimeMarketDataRepository`、`InMemoryRealtimeMarketDataRepository` | 5 |
| 3 | `IHandlerRegistry(ABC)` | `HandlerRegistry(Protocol)` | `domains/market_data/repositories.py` | `HandlerRegistry` | 2 |
| 4 | `IMarketDataRepository(ABC)` | `MarketDataRepository(Protocol)` | `domains/market_data/repositories.py` | `InMemoryMarketDataRepository`、`SQLiteMarketDataRepository`、`FutuMarketDataRepository` | 8 |
| 5 | `IStrategyRepository(ABC)` | `StrategyRepository(Protocol)` | `domains/strategy/repositories.py` | `InMemoryStrategyRepository`、`SQLiteStrategyRepository` | 3 |
| 6 | `IAlertRepository(ABC)` | `AlertRepository(Protocol)` | `domains/alert/repositories.py` | `InMemoryAlertRepository`、`SQLiteAlertRepository` | 3 |
| 7 | `IFactorRepository(ABC)` | `FactorRepository(Protocol)` | `domains/factor/repositories.py` | `InMemoryFactorRepository`、`SQLiteFactorResultRepository` | 4 |

> 引用文件数统计包含：implementation 文件、application 层引用、test 文件、deps.py、测试 fixture。

### 3.2 已使用 Protocol 的领域（不需改）

| 领域 | Protocol 类 | 文件 |
|------|-------------|------|
| portfolio | `PositionRepository(Protocol)`、`OrderRepository(Protocol)`、`TradeRepository(Protocol)`、`CashRepository(Protocol)` | `domains/portfolio/repositories.py` |
| risk | `RiskProfileRepository(Protocol)`、`PositionTrackingRepository(Protocol)` | `domains/risk/repositories.py` |
| report | `ReportRepository(Protocol)` | `domains/report/repositories.py` |
| backtest | `BacktestRepository(Protocol)` | `domains/backtest/repositories.py` |
| alert（notifier） | `AlertBroadcaster(Protocol)`、`SignalBroadcaster(Protocol)`、`EventBroadcaster(Protocol)` | `domains/alert/notifier.py` |
| shared | `UnitOfWork(Protocol)` | `shared/application/uow.py` |
| applications | `IPositionReader(Protocol)`、`LLMNAmerProtocol(Protocol)` | `applications/market_data/realtime_subscription.py`、`applications/factor/services.py` |

### 3.3 不改的项：`BaseStrategy(ABC)`

`domains/strategy/strategies/base.py`：

```python
class BaseStrategy(ABC):
    @abstractmethod
    def default_params(self) -> dict: ...
    @abstractmethod
    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame: ...
```

**保留 ABC 的理由**：

1. **基类，不是接口** — `BaseStrategy` 有 `__init__`、有 `_validate_params()` 公共逻辑、有 `describe()` 默认实现，是模板方法模式，不是纯接口
2. **强制定义时检查** — 子类忘记实现 `generate_signals` 时，类定义阶段就报错（Protocol 要到实例化时才发现）
3. **插件式架构** — 策略按 `name` 注册，动态实例化，`isinstance(obj, BaseStrategy)` 运行时检查有意义

**结论**：`BaseStrategy(ABC)` 不动，它不是 P1-7 的管辖范围。

---

## 四、逐接口迁移方案

### 4.1 `IMarketDataRepository` → `MarketDataRepository`

**修改文件清单**：

| 文件 | 修改内容 |
|------|----------|
| `domains/market_data/repositories.py` | 删 `from abc import ABC, abstractmethod`；`class IMarketDataRepository(ABC):` → `class MarketDataRepository(Protocol):`；删所有 `@abstractmethod` |
| `domains/market_data/__init__.py` | `from .repositories import MarketDataRepository`；`__all__` 去 `I` 前缀 |
| `infrastructure/market_data/repositories.py` | `class SQLiteMarketDataRepository(IMarketDataRepository):` → 删继承（Protocol 结构化匹配，不需继承） |
| `infrastructure/market_data/futu_repository.py` | 同上，`FutuMarketDataRepository(IMarketDataRepository)` → 删继承 |
| `presentation/deps.py` | 类型标注 `IMarketDataRepository` → `MarketDataRepository` |
| `applications/market_data/prefetch.py` | docstring 引用 `IMarketDataRepository` → `MarketDataRepository` |
| `applications/factor/async_service.py` | docstring 引用 → 更新 |
| `tests/test_task_dependency_graph.py` | Fake 类删 `IMarketDataRepository` 继承 |

**关键注意**：`IMarketDataRepository` 有默认实现方法（`save_ticks_batch`、`save_order_books_batch`），Protocol 也支持默认实现（PEP 544 `@runtime_checkable` 或直接在 Protocol 类里写方法体）。迁移时把默认实现保留在 Protocol 定义里即可。

---

### 4.2 `IRealtimeMarketDataRepository` → `RealtimeMarketDataRepository`

| 文件 | 修改内容 |
|------|----------|
| `domains/market_data/repositories.py` | 同 4.1，ABC → Protocol，去 `I` 前缀 |
| `infrastructure/market_data/realtime_repositories.py` | 实现类删继承 |
| `domains/market_data/realtime_aggregation.py` | 类型标注更新 |
| `infrastructure/market_data/realtime/subscriber.py` | 类型标注更新 |
| `infrastructure/market_data/realtime/sink.py` | 类型标注更新 |
| `applications/market_data/realtime_subscription.py` | 类型标注更新 |

---

### 4.3 `IPrefetchTaskRepository` → `PrefetchTaskRepository`

| 文件 | 修改内容 |
|------|----------|
| `domains/market_data/repositories.py` | ABC → Protocol，去 `I` 前缀 |
| `infrastructure/market_data/repositories.py` | 实现类删继承 |
| `applications/market_data/prefetch.py` | import + 类型标注更新 |
| `presentation/deps.py` | docstring 引用更新 |

---

### 4.4 `IHandlerRegistry` → `HandlerRegistry`

| 文件 | 修改内容 |
|------|----------|
| `domains/market_data/repositories.py` | ABC → Protocol，去 `I` 前缀（注意：`IHandlerRegistry` 的 `Any` 返回值类型标注也顺手改成具体类型） |
| `infrastructure/market_data/realtime/handler_registry.py` | 实现类删继承 |
| `applications/market_data/subscription_reload.py` | 类型标注更新 |

---

### 4.5 `IStrategyRepository` → `StrategyRepository`

| 文件 | 修改内容 |
|------|----------|
| `domains/strategy/repositories.py` | ABC → Protocol，去 `I` 前缀 |
| `infrastructure/strategy/repositories.py` | 实现类删继承 |
| `domains/strategy/__init__.py` | 如导出则更新（当前未导出，不需改） |

---

### 4.6 `IAlertRepository` → `AlertRepository`

| 文件 | 修改内容 |
|------|----------|
| `domains/alert/repositories.py` | ABC → Protocol，去 `I` 前缀 |
| `domains/alert/__init__.py` | `__all__` 去 `I` 前缀 |
| `infrastructure/alert/repositories.py` | 实现类删继承 |

---

### 4.7 `IFactorRepository` → `FactorRepository`

| 文件 | 修改内容 |
|------|----------|
| `domains/factor/repositories.py` | ABC → Protocol，去 `I` 前缀 |
| `domains/factor/__init__.py` | `__all__` 去 `I` 前缀 |
| `infrastructure/factor/repositories.py` | 实现类 `InMemoryFactorRepository` 删继承 |
| `infrastructure/factor/result_repository.py` | `SQLiteFactorResultRepository(IFactorRepository)` 删继承；import 路径更新 |
| `tests/test_b001_b004_fixes.py` | `hasattr(factor, "IFactorRepository")` → `hasattr(factor, "FactorRepository")` |

---

## 五、分阶段实施计划

### 阶段一：domain 层接口定义（1 个文件，4 个接口）

> 文件：`domains/market_data/repositories.py`（改 4 个接口）+ `domains/strategy/repositories.py` + `domains/alert/repositories.py` + `domains/factor/repositories.py`

**每文件修改模板**：

```python
# 改前
from abc import ABC, abstractmethod
from typing import Any, List, Optional

class IMarketDataRepository(ABC):
    @abstractmethod
    def get_kline(self, ...) -> pd.DataFrame: ...

# 改后
from typing import Protocol, List, Optional  # List/Optional 改用 PEP 585 可同步做
import pandas as pd

class MarketDataRepository(Protocol):
    def get_kline(self, ...) -> pd.DataFrame: ...  # 删 @abstractmethod
```

**注意**：`@abstractmethod` 装饰器要全部删掉，Protocol 不需要。`@property` + `@abstractmethod` 组合要改成 `@property` 声明在 Protocol 里（Protocol 支持 property）。

---

### 阶段二：infrastructure 层实现类（8 个文件）

实现类改法：**删掉 ABC 父类继承**。Protocol 是结构化子类型，实现类不需要（也不应该）继承 Protocol。

```python
# 改前
class SQLiteMarketDataRepository(IMarketDataRepository):
    ...

# 改后
class SQLiteMarketDataRepository:
    """Implements MarketDataRepository protocol."""
    ...
```

**可选**：加 `# Implements: MarketDataRepository` 注释，帮助读代码的人。

---

### 阶段三：`__init__.py` 导出 + application 层引用（6 个文件）

| 文件 | 改法 |
|------|------|
| `domains/market_data/__init__.py` | `from .repositories import MarketDataRepository` + `__all__` 更新 |
| `domains/factor/__init__.py` | `from .repositories import FactorRepository` + `__all__` 更新 |
| `domains/alert/__init__.py` | `from .repositories import AlertRepository` + `__all__` 更新 |
| `applications/market_data/prefetch.py` | import + 类型标注 |
| `applications/market_data/realtime_subscription.py` | import + 类型标注 |
| `applications/factor/async_service.py` | docstring 引用更新 |

---

### 阶段四：测试 + deps.py（4 个文件）

| 文件 | 改法 |
|------|------|
| `tests/test_task_dependency_graph.py` | Fake 类删 `IMarketDataRepository` 继承（已经是结构化匹配，不需要继承） |
| `tests/test_b001_b004_fixes.py` | `hasattr(factor, "IFactorRepository")` → `hasattr(factor, "FactorRepository")` |
| `presentation/deps.py` | 类型标注更新（如有） |
| `infrastructure/market_data/realtime/handler_registry.py` | 类型标注更新 |

---

## 六、验收标准

### 6.1 静态扫描（自动）

```bash
# 1. 零 ABC 残留（market_data/strategy/alert/factor 四个领域）
grep -rn "from abc import" backend/domains/ --include="*.py"
# 期望：只返回 strategy/strategies/base.py（BaseStrategy 保留 ABC）

# 2. 零 I 前缀接口名
grep -rn "class I[A-Z]" backend/domains/ --include="*.py"
# 期望：0 行

# 3. 零 hasattr(x, "I...") 测试残留
grep -rn 'hasattr.*"I[A-Z]' backend/tests/ --include="*.py"
# 期望：0 行
```

### 6.2 类型检查（pyright / mypy）

```bash
# pyright 检查 domain + infrastructure 层
pyright backend/domains/ backend/infrastructure/
# 期望：零 Protocol 相关报错
```

> **注意**：项目当前可能没有配置 pyright。这是迁移的附加收益——迁移完后可以用 pyright 验证 Protocol 结构化匹配是否正确。

### 6.3 测试

```bash
# 全量测试通过
python -m pytest backend/tests/ -x --timeout=60

# 重点回归：涉及仓储接口的测试
python -m pytest backend/tests/test_task_dependency_graph.py -v
python -m pytest backend/tests/test_ddd_v27.py -v
python -m pytest backend/tests/test_b001_b004_fixes.py -v
```

### 6.4 运行时冒烟

```bash
# 启动后检查 API 文档（OpenAPI）是否正常生成
curl http://localhost:5023/api/v1/docs

# 检查因子计算、行情获取等核心功能
curl http://localhost:5023/api/v1/factor/list
```

---

## 七、`.trae/rules` 检查与更新建议

### 7.1 已正确的规则（不需改）

- `00-project-overview.md`：硬约束第 2 条已写 `Depends() + Protocol` ✅
- `01-backend.md`：目录布局已写 `repositories.py (Protocol)` ✅；代码示例已用 `MarketDataRepository(Protocol)` ✅
- `05-testing.md`：已写"实现 FakeXxxRepository **实现 Protocol**" ✅

### 7.2 需要更新的规则

**`01-backend.md` 目录布局注释**：

当前写的是：
```
│   └── {name}/                     # entities.py + services.py + repositories.py (Protocol)
```

建议加一句：
```
# 接口命名不使用 I 前缀，例：class MarketDataRepository(Protocol):
```

**`00-project-overview.md` 全局严禁清单**：

建议加一条：
```
- ❌ 领域接口使用 ABC + I 前缀（必须 Protocol，无前缀）
```

### 7.3 技能检查

| 技能 | 是否需要更新 | 说明 |
|------|---------------|------|
| `arch-audit` | **需要** | 如果审计脚本检查 `I` 前缀或 ABC 用法，需要更新规则（审计报告 P1-7 本身就是 arch-audit 的输出，说明当前审计逻辑有误） |
| `openapi-sync` | 不需要 | 只涉及 API schema 同步 |
| `ci-trigger` | 不需要 | 只涉及 CI 触发 |

**`arch-audit` 技能更新建议**：

在审计规则里加一条：
```bash
# 检查领域层是否错误使用了 ABC + I 前缀（应为 Protocol，无前缀）
grep -rn "from abc import ABC" backend/domains/ --include="*.py" | grep -v "base.py"  # 期望 0 行
grep -rn "class I[A-Z].*(ABC)" backend/domains/ --include="*.py"                   # 期望 0 行
```

---

## 八、风险评估

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|----------|
| 实现类方法签名与 Protocol 不匹配（结构化检查失败） | 中 | 运行时类型检查器报错 | 阶段四用 pyright 全量扫描 |
| `deps.py` 类型标注漏改导致 Depends 注入失败 | 低 | FastAPI 启动失败 | 启动冒烟测试覆盖 |
| 测试 Fake 类漏改 | 中 | 测试失败 | 全量 pytest 必过 |
| `hasattr` 检查漏改 | 低 | 测试误报 | grep 扫描 `+` 阶段四覆盖 |
| 审计报告 P1-7 方向误导后人 | 高 | 有人按审计报告逆向改 | **本文档入库 + 审计报告追加勘误注释** |

---

## 九、与 P1-6 的协同

P1-6（Protocol 定义位置不当）要求把 `infrastructure/realtime/protocols.py` 里的 7 个广播器 Protocol 迁移到 domain 或 shared 层。

**建议**：本次迁移与 P1-6 **合并做一次**，原因：

1. 都涉及 Protocol 定义的位置和命名
2. `infrastructure/realtime/protocols.py` 迁移时，也可以顺便统一命名风格（当前无 `I` 前缀，已符合 Protocol 惯例，主要改位置）
3. 一次改完，避免两次大规模重构

**合并后的工作量**：约 30 个文件，建议放在下迭代专门做。

---

## 十、附录：完整文件修改清单（总表）

| # | 文件路径 | 修改类型 |
|---|----------|----------|
| 1 | `backend/domains/market_data/repositories.py` | 改 4 个接口定义 |
| 2 | `backend/domains/strategy/repositories.py` | 改 1 个接口定义 |
| 3 | `backend/domains/alert/repositories.py` | 改 1 个接口定义 |
| 4 | `backend/domains/factor/repositories.py` | 改 1 个接口定义 |
| 5 | `backend/domains/market_data/__init__.py` | 更新导出 |
| 6 | `backend/domains/factor/__init__.py` | 更新导出 |
| 7 | `backend/domains/alert/__init__.py` | 更新导出 |
| 8 | `backend/infrastructure/market_data/repositories.py` | 实现类删继承 |
| 9 | `backend/infrastructure/market_data/futu_repository.py` | 实现类删继承 |
| 10 | `backend/infrastructure/market_data/realtime_repositories.py` | 实现类删继承 |
| 11 | `backend/infrastructure/market_data/realtime/handler_registry.py` | 实现类删继承 + 类型标注 |
| 12 | `backend/infrastructure/strategy/repositories.py` | 实现类删继承 |
| 13 | `backend/infrastructure/alert/repositories.py` | 实现类删继承 |
| 14 | `backend/infrastructure/factor/repositories.py` | 实现类删继承 |
| 15 | `backend/infrastructure/factor/result_repository.py` | 实现类删继承 + import 更新 |
| 16 | `backend/domains/market_data/realtime_aggregation.py` | 类型标注更新 |
| 17 | `backend/infrastructure/market_data/realtime/subscriber.py` | 类型标注更新 |
| 18 | `backend/infrastructure/market_data/realtime/sink.py` | 类型标注更新 |
| 19 | `backend/applications/market_data/realtime_subscription.py` | 类型标注更新 |
| 20 | `backend/applications/market_data/prefetch.py` | import + 类型标注更新 |
| 21 | `backend/applications/market_data/subscription_reload.py` | 类型标注更新 |
| 22 | `backend/applications/factor/async_service.py` | docstring 更新 |
| 23 | `backend/presentation/deps.py` | 类型标注更新（如有） |
| 24 | `backend/tests/test_task_dependency_graph.py` | Fake 类更新 |
| 25 | `backend/tests/test_b001_b004_fixes.py` | `hasattr` 字符串更新 |
| 26 | `.trae/rules/00-project-overview.md` | 加严禁清单条目 |
| 27 | `.trae/rules/01-backend.md` | 加命名约定说明 |
| 28 | `docs/bug报告/审计报告-2026-06-22-代码审计.md` | **追加勘误注释**，标明 P1-7 方向有误 |

---

> **文档状态**：待评审  
> **下一步**：评审通过后，与 P1-6 合并排入下迭代实施计划。
