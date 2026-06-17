"""
预警通知器（v2.7 DDD domains/alert/notifier.py）

v2 plan §2.3: alert 边界上下文的通知发送器。
通过 Protocol 注入广播回调，避免 domain 依赖 presentation 层。
"""
import logging
from datetime import datetime
from typing import Any, Callable, Optional, Protocol

logger = logging.getLogger(__name__)


class AlertBroadcaster(Protocol):
    """预警广播协议（由 presentation/infrastructure 层实现并注入）"""

    def __call__(self, code: str, rule_name: str, rule_id: str,
                 trigger_data: dict, trigger_time: str) -> None: ...


# 默认空广播（未注入时使用）
def _noop_broadcast(**kwargs: Any) -> None:
    """空广播（未注入 broadcaster 时使用）"""
    pass


class AlertNotifier:
    """预警通知器

    v2.7: 通过依赖注入接收 broadcaster，不直接 import presentation.ws。
    由 application 层在编排时注入具体的 WebSocket 广播函数。
    """

    def __init__(self, broadcaster: Optional[AlertBroadcaster] = None) -> None:
        self._broadcaster: AlertBroadcaster = broadcaster or _noop_broadcast

    def set_broadcaster(self, broadcaster: AlertBroadcaster) -> None:
        """设置广播器（运行时注入）"""
        self._broadcaster = broadcaster

    def notify_alert(self, code: str, rule_name: str, rule_id: str, trigger_data: dict) -> None:
        """推送预警触发通知

        Args:
            code: 股票代码
            rule_name: 规则名称
            rule_id: 规则ID
            trigger_data: 触发详情
        """
        self._broadcaster(
            code=code,
            rule_name=rule_name,
            rule_id=rule_id,
            trigger_data=trigger_data,
            trigger_time=datetime.now().isoformat(),
        )
        logger.info(f"Alert notification sent: {rule_name} ({code})")
