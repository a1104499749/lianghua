"""实时推送基础设施（infrastructure/realtime）

RFC-0001: WebSocket 广播层解耦

模块
=====
- ``ws_hub``: WebSocket 连接池 + 广播原语（与 FastAPI 解耦）
- ``protocols``: 6 个广播器 Protocol 接口
"""
from .ws_hub import (
    broadcast,
    get_client_count,
    register,
    unregister,
)
from .protocols import (
    AlertBroadcaster,
    AnomalyBroadcaster,
    BacktestResultBroadcaster,
    EventDetectedBroadcaster,
    ProgressBroadcaster,
    SignalAlertBroadcaster,
)

__all__ = [
    # Hub
    "register",
    "unregister",
    "broadcast",
    "get_client_count",
    # Protocols
    "ProgressBroadcaster",
    "AnomalyBroadcaster",
    "BacktestResultBroadcaster",
    "AlertBroadcaster",
    "SignalAlertBroadcaster",
    "EventDetectedBroadcaster",
]
