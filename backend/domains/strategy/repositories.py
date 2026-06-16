"""策略仓储接口（v2.5 DDD domains/strategy/repositories.py）"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Optional

from .entities import Signal, Position


class IStrategyRepository(ABC):
    """策略仓储接口（信号、持仓持久化）"""

    @abstractmethod
    def save_signal(self, signal: Signal) -> int:
        ...

    @abstractmethod
    def list_signals(
        self, code: str = None, limit: int = 100,
    ) -> List[Signal]:
        ...

    @abstractmethod
    def save_position(self, position: Position) -> int:
        ...

    @abstractmethod
    def list_positions(self) -> List[Position]:
        ...
