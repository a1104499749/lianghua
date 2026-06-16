"""告警仓储接口（v2.5 DDD domains/alert/repositories.py）"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Optional

from .entities import AlertRule, AlertEvent


class IAlertRepository(ABC):
    """告警仓储接口"""

    @abstractmethod
    def save_rule(self, rule: AlertRule) -> int:
        ...

    @abstractmethod
    def get_rules(self, code: Optional[str] = None) -> List[AlertRule]:
        ...

    @abstractmethod
    def save_event(self, event: AlertEvent) -> int:
        ...

    @abstractmethod
    def list_events(
        self, code: Optional[str] = None, limit: int = 100,
    ) -> List[AlertEvent]:
        ...
