# P1-6 迁移方案：Protocol 定义从 infrastructure 迁到共享层

**文档版本**：v1.0
**日期**：2026-06-22
**关联审计条目**：P1-6（Protocol 定义位置不当）
**关联方案**：`ABC-to-Protocol迁移方案.md`（P1-7，本次迁移的前置或并行任务）

---

## 1. 问题描述

`infrastructure/realtime/protocols.py` 定义了 7 个广播器 Protocol，但这些 Protocol 被 `applications/` 层直接 import。这违反了 DDD 依赖方向（上层不应直接依赖下层的具体模块）。

**受影响的导入关系**：

| 导入文件 | 导入的 Protocol | 当前来源 |
|-----------|----------------|----------|
| `applications/factor/async_service.py` | `ProgressBroadcaster` | `infrastructure.realtime.protocols` |
| `applications/market_data/subscription_reload.py` | `RealtimeQuoteBroadcaster` | `infrastructure.realtime.protocols` |
| `applications/realtime/broadcasters.py` | 全部 7 个 | `infrastructure.realtime.protocols` |

`infrastructure/market_data/realtime/sink.py` 和 `subscriber.py` 也导入同一个 Protocol，但它们在同一层（infrastructure），不属于架构违规。

---

## 2. 现状分析

### 2.1 7 个 Protocol 的分类

| # | Protocol 名称 | 当前位置 | 是否重复 | 正确归属 |
|---|--------------|----------|---------|----------|
| 1 | `ProgressBroadcaster` | `infrastructure/realtime/protocols.py` | 否 | `shared/domain/protocols.py` |
| 2 | `AnomalyBroadcaster` | `infrastructure/realtime/protocols.py` | 否 | `shared/domain/protocols.py` |
| 3 | `BacktestResultBroadcaster` | `infrastructure/realtime/protocols.py` | 否 | `shared/domain/protocols.py` |
| 4 | `RealtimeQuoteBroadcaster` | `infrastructure/realtime/protocols.py` | 否 | `shared/domain/protocols.py` |
| 5 | `AlertBroadcaster` | **两处都有** | ✅ 是 | `domains/alert/notifier.py`（已有，删 infrastructure 版） |
| 6 | `SignalAlertBroadcaster` | `infrastructure/realtime/protocols.py` | 近似* | `shared/domain/protocols.py` |
| 7 | `EventDetectedBroadcaster` | `infrastructure/realtime/protocols.py` | 近似* | `shared/domain/protocols.py` |

> *注：`SignalAlertBroadcaster` 和 `domains/alert/notifier.py` 里的 `SignalBroadcaster` 签名不同（前者多 `feature_id`/`sub_type`/`direction` 等字段），不是严格重复，但语义重叠。本次先各自保留，后续可合并。

### 2.2 `domains/alert/notifier.py` 已有正确定义

该文件已正确在 domain 层定义了 3 个 Protocol：

```python
# domains/alert/notifier.py（正确位置）
class AlertBroadcaster(Protocol): ...
class SignalBroadcaster(Protocol): ...
class EventBroadcaster(Protocol): ...
```

`infrastructure/realtime/protocols.py` 里的 `AlertBroadcaster` 是严格重复（签名完全一致），应直接删除，`broadcasters.py` 改为 import `domains/alert/notifier.py` 的版本。

---

## 3. 迁移方案

### 3.1 目标目录结构

```
backend/
├── shared/
│   └── domain/
│       ├── protocols.py      ← 新增：跨域广播 Protocol（4 个）
│       ├── events.py         （已有）
│       └── ...
├── domains/
│   └── alert/
│       └── notifier.py      ← 已有：AlertBroadcaster / SignalBroadcaster / EventBroadcaster
├── applications/
│   ├── realtime/
│   │   └── broadcasters.py ← 修改：导入来源更新
│   ├── factor/
│   │   └── async_service.py
│   └── market_data/
│       └── subscription_reload.py
└── infrastructure/
    └── realtime/
        └── protocols.py      ← 删除（内容已迁空）
```

### 3.2 新增 `shared/domain/protocols.py`

```python
"""跨域广播器 Protocol 定义（从 infrastructure/realtime/protocols.py 迁入）

这些 Protocol 被多个 domain/application 使用，属于共享接口，
按 DDD 依赖倒置原则放在 shared/domain 层。
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Protocol, runtime_checkable


@runtime_checkable
class ProgressBroadcaster(Protocol):
    """因子计算进度广播器"""
    def __call__(self, data: Dict[str, Any]) -> None: ...


@runtime_checkable
class AnomalyBroadcaster(Protocol):
    """异常事件广播器"""
    def __call__(self, code: str, anomaly: Dict[str, Any]) -> None: ...


@runtime_checkable
class BacktestResultBroadcaster(Protocol):
    """回测结果广播器"""
    def __call__(self, code: str, result: Dict[str, Any]) -> None: ...


@runtime_checkable
class RealtimeQuoteBroadcaster(Protocol):
    """实时行情广播器"""
    def __call__(
        self,
        code: str,
        price: float,
        volume: int,
        turnover: float,
        timestamp_ms: int,
        open_price: float = 0.0,
        high_price: float = 0.0,
        low_price: float = 0.0,
        prev_close: float = 0.0,
    ) -> None: ...


@runtime_checkable
class SignalAlertBroadcaster(Protocol):
    """因子系统信号广播器（对齐实操手册 §7.5）"""
    def __call__(
        self,
        code: str,
        name: str,
        kline_type: str,
        feature_id: str,
        sub_type: str,
        direction: int,
        params: Dict[str, Any],
        time_key: str,
        price: float,
        factor_value: Dict[str, Any],
        evaluations: Dict[str, Any],
    ) -> None: ...


@runtime_checkable
class EventDetectedBroadcaster(Protocol):
    """事件检测广播器"""
    def __call__(
        self,
        code: str,
        name: str,
        kline_type: str,
        event_row: Dict[str, Any],
        evaluations: Optional[Dict[str, Any]] = None,
    ) -> None: ...
```

> **设计决策**：`AlertBroadcaster` 不放在 `shared/domain/protocols.py`，因为它已经在 `domains/alert/notifier.py` 里正确定义了，且只被 alert domain 使用。跨域调用通过 application service 编排，不直接引用 alert 的 Protocol。

### 3.3 修改 `applications/realtime/broadcasters.py`

**导入变更**：

```python
# 旧（删除）
from infrastructure.realtime.protocols import (
    AlertBroadcaster,
    AnomalyBroadcaster,
    BacktestResultBroadcaster,
    EventDetectedBroadcaster,
    ProgressBroadcaster,
    RealtimeQuoteBroadcaster,
    SignalAlertBroadcaster,
)

# 新（分两处导入）
from domains.alert.notifier import AlertBroadcaster
from shared.domain.protocols import (
    AnomalyBroadcaster,
    BacktestResultBroadcaster,
    EventDetectedBroadcaster,
    ProgressBroadcaster,
    RealtimeQuoteBroadcaster,
    SignalAlertBroadcaster,
)
```

**实现类无需修改** —— Protocol 是结构子类型，只要方法签名匹配，实现类不需要修改继承关系。

### 3.4 修改其余引用文件

| 文件 | 导入变更 |
|------|-----------|
| `applications/factor/async_service.py` | `from shared.domain.protocols import ProgressBroadcaster` |
| `applications/market_data/subscription_reload.py` | `from shared.domain.protocols import RealtimeQuoteBroadcaster` |
| `infrastructure/realtime/__init__.py` | 删除 `AlertBroadcaster`/`SignalAlertBroadcaster`/`EventDetectedBroadcaster` 的导入；其余从 `shared.domain.protocols` 导入 |
| `infrastructure/market_data/realtime/sink.py` | `from shared.domain.protocols import RealtimeQuoteBroadcaster` |
| `infrastructure/market_data/realtime/subscriber.py` | `from shared.domain.protocols import RealtimeQuoteBroadcaster` |

### 3.5 删除 `infrastructure/realtime/protocols.py`

迁移完成后，该文件内容已完全迁空，直接删除。

---

## 4. 逐文件修改清单

| # | 文件 | 修改类型 | 修改内容 |
|---|------|---------|----------|
| 1 | `shared/domain/protocols.py` | **新增** | 6 个 Protocol 定义（不含 AlertBroadcaster） |
| 2 | `applications/realtime/broadcasters.py` | 修改 | 更新 import 来源（两处） |
| 3 | `applications/realtime/broadcasters.py` 的 `_verify_protocols()` | 修改 | import 来源同步更新 |
| 4 | `applications/factor/async_service.py` | 修改 | import 来源更新 |
| 5 | `applications/market_data/subscription_reload.py` | 修改 | import 来源更新 |
| 6 | `infrastructure/realtime/__init__.py` | 修改 | 删除 `protocols` 子模块导入；其余从 `shared.domain.protocols` 导入 |
| 7 | `infrastructure/market_data/realtime/sink.py` | 修改 | import 来源更新 |
| 8 | `infrastructure/market_data/realtime/subscriber.py` | 修改 | import 来源更新 |
| 9 | `infrastructure/realtime/protocols.py` | **删除** | 内容已迁出 |
| 10 | `tests/test_realtime_broadcasters.py`（如有） | 修改 | import 来源更新 |

---

## 5. 与 P1-7（ABC → Protocol）的协同

P1-6 和 P1-7 可以**独立实施**，但建议**同一迭代完成**，原因：

1. P1-6 迁出 Protocol 定义 → P1-7 把 ABC 改成 Protocol 时，目标位置已经就位
2. 如果先做 P1-7（把 `IAlertRepository` 改成 `AlertRepository(Protocol)`），再做 P1-6，不会有冲突
3. 如果先做 P1-6，再做 P1-7，需要注意 `shared/domain/protocols.py` 里不要混入 repository Protocol（repository Protocol 应放在各自 `domains/{x}/repositories.py`）

**结论**：两个任务并行无冲突，但 P1-6 工作量更小，建议先完成 P1-6，再实施 P1-7。

---

## 6. 验收标准

### 6.1 静态检查

```bash
# 确认 infrastructure/realtime/protocols.py 已删除
ls backend/infrastructure/realtime/protocols.py  # 应报错

# 确认无文件从 infrastructure.realtime.protocols 导入
grep -r "from infrastructure.realtime.protocols import" backend/  # 应无结果

# 确认 arch-audit 约束 #12 仍然正确（ABC 检测不受影响）
python .trae/skills/arch-audit/scripts/scan.py
# 期望：FAIL 12 仍然 FAIL（7 个 ABC 接口尚未改完）
```

### 6.2 运行时检查

```bash
# 启动应用，确认 WebSocket 广播功能正常
py -3.13 start.py --dev

# 前端订阅实时行情，确认 Quote 推送正常
# 触发因子计算，确认 Progress 广播正常
# 触发预警，确认 Alert 广播正常
```

### 6.3 测试

```bash
# 运行全量测试
pytest backend/tests/ -v

# 重点关注的测试文件
pytest backend/tests/test_realtime_broadcasters.py -v  # 如有
pytest backend/tests/test_b001_b004_fixes.py -v
```

---

## 7. 风险评估

| 风险 | 等级 | 缓解措施 |
|------|------|---------|
| import 路径修改遗漏 | 中 | 用 `grep -r "infrastructure.realtime.protocols" backend/` 全量检查 |
| `broadcasters.py` 的 `_verify_protocols()` 运行时断言失败 | 低 | Protocol 是结构子类型，只要方法签名匹配就不会失败 |
| `shared/domain/protocols.py` 与 `domains/alert/notifier.py` 的 Protocol 命名冲突 | 低 | 两者命名不同（`SignalAlertBroadcaster` vs `SignalBroadcaster`），不会冲突 |
| 删除 `infrastructure/realtime/protocols.py` 后，某个未发现的引用导致 ImportError | 中 | 在删除前先 `mv protocols.py protocols.py.bak`，跑全量测试 |

---

## 8. 后续优化建议

1. **合并 `SignalAlertBroadcaster` 和 `SignalBroadcaster`**：两者语义重叠，可以统一为一个 Protocol，减少认知负担
2. **合并 `EventDetectedBroadcaster` 和 `EventBroadcaster`**：同上
3. **考虑把 `shared/domain/protocols.py` 按功能拆分**：如果跨域 Protocol 增多，可以按功能拆成 `shared/domain/realtime_protocols.py`、`shared/domain/task_protocols.py` 等
