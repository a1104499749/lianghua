"""策略仓储接口（v2.5 DDD domains/strategy/repositories.py）

v2.9（2026-06-22）：ABC → Protocol 迁移（P1-7），去掉 I 前缀。
"""
from __future__ import annotations

from typing import List, Optional, Protocol

from .entities import Signal, Position


class StrategyRepository(Protocol):
    """策略仓储接口（信号、持仓持久化）"""

    def save_signal(self, signal: Signal) -> int: ...

    def list_signals(
        self, code: str = None, limit: int = 100,
    ) -> List[Signal]: ...

    def save_position(self, position: Position) -> int: ...

    def list_positions(self) -> List[Position]: ...
