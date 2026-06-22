"""WebSocket 广播器 Protocol 定义（RFC-0001）

v2.9（2026-06-22）：从 infrastructure/realtime/protocols.py 迁移至 shared/domain/，
修复 P1-6（Protocol 定义位置不当 — 被应用层引用但定义在基础设施层）。

定义 7 个广播器接口（与 v2.7 alert 域的 AlertBroadcaster / SignalBroadcaster / EventBroadcaster
保持命名风格一致），供 application / domain 层通过 Protocol 注入使用。

约束
=====
- 所有 Protocol 的 `__call__` 签名与旧 ``presentation.ws.broadcast_*`` 函数**完全一致**
- 业务层（applications/）实现这些 Protocol
- presentation 层在 deps.py 中实例化并注入

设计目的
=========
- 切断 application → presentation 的反向依赖
- 保留 ``domains/alert/notifier.py`` 的最佳实践（Protocol 注入）
- 维持前端 payload 格式不变
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Optional, Protocol, runtime_checkable


# ========== 因子计算进度 ==========

@runtime_checkable
class ProgressBroadcaster(Protocol):
    """因子计算进度广播器

    对应旧 ``presentation.ws.broadcast_progress`` 的语义。
    实现负责把 ``data`` dict 组装成 ``{"type": "progress", ...}`` payload。
    """

    def __call__(self, data: Dict[str, Any]) -> None: ...


# ========== 异常事件 ==========

@runtime_checkable
class AnomalyBroadcaster(Protocol):
    """异常事件广播器

    对应旧 ``presentation.ws.broadcast_anomaly`` 的语义。
    """

    def __call__(self, code: str, anomaly: Dict[str, Any]) -> None: ...


# ========== 回测结果 ==========

@runtime_checkable
class BacktestResultBroadcaster(Protocol):
    """回测结果广播器

    对应旧 ``presentation.ws.broadcast_backtest_result`` 的语义。
    """

    def __call__(self, code: str, result: Dict[str, Any]) -> None: ...


# ========== 预警触发 ==========

@runtime_checkable
class AlertBroadcaster(Protocol):
    """预警触发广播器

    对应旧 ``presentation.ws.broadcast_alert`` 的语义。
    与 ``domains.alert.notifier.AlertBroadcaster`` 签名一致。
    """

    def __call__(
        self,
        code: str,
        rule_name: str,
        rule_id: str,
        trigger_data: Dict[str, Any],
        trigger_time: str = "",
    ) -> None: ...


# ========== 因子系统信号 ==========

@runtime_checkable
class SignalAlertBroadcaster(Protocol):
    """因子系统信号广播器

    对应旧 ``presentation.ws.broadcast_signal_alert`` 的语义。
    对齐实操手册 §7.5 的 signal_alert 格式。
    """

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


# ========== 实时行情 ==========

@runtime_checkable
class RealtimeQuoteBroadcaster(Protocol):
    """实时行情广播器(v2.1 方式 C)

    v2.2.1 扩展：广播完整 OHLC + prev_close，用于前端直接更新最后一根 K 线。
    """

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


# ========== 事件检测 ==========

@runtime_checkable
class EventDetectedBroadcaster(Protocol):
    """事件检测广播器

    对应旧 ``presentation.ws.broadcast_event_detected`` 的语义。
    内部调用 SignalAlertBroadcaster。
    """

    def __call__(
        self,
        code: str,
        name: str,
        kline_type: str,
        event_row: Dict[str, Any],
        evaluations: Optional[Dict[str, Any]] = None,
    ) -> None: ...


# ========== 类型别名（供 type hints 使用） ==========

# 任意一个 broadcaster 的可调用形式
AnyBroadcaster = Callable[..., None]
