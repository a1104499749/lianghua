"""实时推送基础设施（infrastructure/realtime）

RFC-0001: WebSocket 广播层解耦

模块
=====
- ``ws_hub``: WebSocket 连接池 + 广播原语（与 FastAPI 解耦）

v2.9（2026-06-22）：P1-6 修复 — 广播器 Protocol 已移至 shared.domain.broadcasting，
本包不再导出 Protocol（避免 infrastructure 层定义被 application 层引用的接口）。
"""
from .ws_hub import (
    broadcast,
    get_client_count,
    register,
    unregister,
)

__all__ = [
    # Hub
    "register",
    "unregister",
    "broadcast",
    "get_client_count",
]
