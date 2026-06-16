"""
预警通知器（v2.7 DDD domains/alert/notifier.py）

v2 plan §2.3: alert 边界上下文的通知发送器。
WebSocket 实时推送预警触发事件。
"""
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

# 延迟导入避免循环依赖
_ws_broadcast = None


def _get_broadcast():
    """延迟获取 broadcast 函数（DDD 路径：presentation.ws）"""
    global _ws_broadcast
    if _ws_broadcast is None:
        try:
            from presentation.ws import broadcast_alert
            _ws_broadcast = broadcast_alert
        except ImportError:
            logger.warning("WebSocket module not available")
            _ws_broadcast = lambda *a, **kw: None
    return _ws_broadcast


class AlertNotifier:
    """预警通知器"""

    def notify_alert(self, code: str, rule_name: str, rule_id: str, trigger_data: dict):
        """
        推送预警触发通知

        Args:
            code: 股票代码
            rule_name: 规则名称
            rule_id: 规则ID
            trigger_data: 触发详情
        """
        broadcast = _get_broadcast()
        broadcast(
            code=code,
            rule_name=rule_name,
            rule_id=rule_id,
            trigger_data=trigger_data,
            trigger_time=datetime.now().isoformat()
        )
        logger.info(f"Alert notification sent: {rule_name} ({code})")
