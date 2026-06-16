"""
risk 边界上下文 - 仓储协议（v2.7 DDD domains/risk/repositories.py）

v2 plan §2.3: 领域层定义 Protocol 接口，infrastructure 层实现。
risk 上下文通常无需持久化（运行时状态），仅暴露可选持久化接口。
"""
from __future__ import annotations

from typing import Protocol, List, Optional
from .entities import RiskProfile, PositionInfo


class RiskProfileRepository(Protocol):
    """风控配置仓储"""

    def save(self, profile: RiskProfile) -> None: ...
    def load(self) -> Optional[RiskProfile]: ...


class PositionTrackingRepository(Protocol):
    """风控持仓追踪仓储（可选）"""

    def save_positions(self, positions: dict) -> None: ...
    def load_positions(self) -> dict: ...
