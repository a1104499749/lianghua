"""
告警上下文实体（v2.5 DDD domains/alert/entities.py）
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any


class AlertSeverity(str, Enum):
    """告警严重程度"""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class AlertRule:
    """告警规则"""
    name: str
    code: str
    conditions: List[Dict[str, Any]] = field(default_factory=list)
    logic: str = "AND"  # AND / OR
    severity: AlertSeverity = AlertSeverity.WARNING
    enabled: bool = True
    period: str = "day"
    description: str = ""
    rule_id: Optional[int] = None
    created_at: Optional[str] = None


@dataclass
class AlertEvent:
    """告警事件"""
    rule_id: int
    rule_name: str
    code: str
    trigger_data: Dict[str, Any] = field(default_factory=dict)
    severity: AlertSeverity = AlertSeverity.WARNING
    triggered_at: str = ""
    message: str = ""

    def __post_init__(self):
        if not self.triggered_at:
            self.triggered_at = datetime.now().isoformat()
