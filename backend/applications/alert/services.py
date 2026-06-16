"""
alert 应用服务（v2.7 DDD applications/alert/services.py）

v2 plan §3 / ADR-005: 告警 + 事件总线 编排。
- 规则 CRUD：domains/alert/services/AlertEngine
- 风控事件桥接：event_bus（订阅 RiskStopLoss/TakeProfit/Drawdown 等）
- risk 域管理：不直接依赖 risk domain，由 event_bus 解耦
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from domains.alert.services import AlertEngine
from event_bus.bus import event_bus
from event_bus.handlers import RiskAlertHandler

logger = logging.getLogger(__name__)


class AlertApplicationService:
    """alert 应用服务（编排层）"""

    def __init__(
        self,
        engine: Optional[AlertEngine] = None,
        repository: Optional[Any] = None,
        notifier: Optional[Any] = None,
    ):
        # AlertEngine 是纯 DDD 内存版：可选 repository / notifier 注入
        if engine is not None:
            self.engine = engine
        else:
            self.engine = AlertEngine(repository=repository, notifier=notifier)
        self._event_handler: Optional[RiskAlertHandler] = None
        self._setup_bridge()

    def _setup_bridge(self) -> None:
        """建立 event_bus → AlertEngine 的桥接"""
        if self._event_handler is not None:
            return
        self._event_handler = RiskAlertHandler(self.engine)
        self._event_handler.attach()

    def create_rule(self, data: Dict[str, Any]) -> Dict[str, Any]:
        return self.engine.create_rule(data)

    def list_rules(self, code: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.engine.get_rules(code)

    def list_logs(self, code: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        return self.engine.list_alert_logs(code, limit)

    def stats(self) -> Dict[str, int]:
        return self.engine.stats()

    def attach_event_bridge(self) -> None:
        """重新附加事件桥接（用于 reload）"""
        self._setup_bridge()
