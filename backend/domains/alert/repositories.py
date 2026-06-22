"""告警仓储接口（v2.5 DDD domains/alert/repositories.py）

v2.9（2026-06-22）：ABC → Protocol 迁移（P1-7），去掉 I 前缀。
"""
from __future__ import annotations

from typing import List, Optional, Protocol

from .entities import AlertRule, AlertEvent


class AlertRepository(Protocol):
    """告警仓储接口"""

    def save_rule(self, rule: AlertRule) -> int: ...

    def get_rules(self, code: Optional[str] = None) -> List[AlertRule]: ...

    def save_event(self, event: AlertEvent) -> int: ...

    def list_events(
        self, code: Optional[str] = None, limit: int = 100,
    ) -> List[AlertEvent]: ...
