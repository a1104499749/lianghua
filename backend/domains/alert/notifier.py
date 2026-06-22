"""
预警通知器（v2.7 DDD domains/alert/notifier.py）

v2 plan §2.3: alert 边界上下文的通知发送器。
通过 Protocol 注入广播回调，避免 domain 依赖 presentation 层。

v2.7 B-003 修复: 新增 SignalNotifier / EventNotifier，
确保 broadcast_alert / broadcast_signal_alert / broadcast_event_detected
三个 WebSocket 通道均通过依赖注入生效。

v2.9（2026-06-22）：P1-6 修复 — 广播器 Protocol 移至 shared.domain.broadcasting，
本文件不再重复定义 AlertBroadcaster / SignalBroadcaster / EventBroadcaster，
改为从 shared 层导入（使用更描述性的名字 SignalAlertBroadcaster / EventDetectedBroadcaster）。
"""
import logging
from datetime import datetime
from typing import Any, Optional

from shared.domain.broadcasting import (
    AlertBroadcaster,
    EventDetectedBroadcaster,
    SignalAlertBroadcaster,
)

logger = logging.getLogger(__name__)


# 兼容别名：保留旧名字供外部引用（domains/alert/__init__.py 仍导出 SignalBroadcaster / EventBroadcaster）
SignalBroadcaster = SignalAlertBroadcaster
EventBroadcaster = EventDetectedBroadcaster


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


class SignalNotifier:
    """因子信号通知器

    v2.7 B-003: 通过依赖注入接收 signal_broadcaster / event_broadcaster，
    不直接 import presentation.ws。
    """

    def __init__(
        self,
        signal_broadcaster: Optional[SignalBroadcaster] = None,
        event_broadcaster: Optional[EventBroadcaster] = None,
    ) -> None:
        self._signal_broadcaster: SignalBroadcaster = signal_broadcaster or _noop_broadcast
        self._event_broadcaster: EventBroadcaster = event_broadcaster or _noop_broadcast

    def set_signal_broadcaster(self, broadcaster: SignalBroadcaster) -> None:
        """设置信号广播器（运行时注入）"""
        self._signal_broadcaster = broadcaster

    def set_event_broadcaster(self, broadcaster: EventBroadcaster) -> None:
        """设置事件广播器（运行时注入）"""
        self._event_broadcaster = broadcaster

    def notify_signal(
        self,
        code: str,
        name: str,
        kline_type: str,
        feature_id: str,
        sub_type: str,
        direction: int,
        params: dict,
        time_key: str,
        price: float,
        factor_value: dict,
        evaluations: dict,
    ) -> None:
        """推送因子系统信号通知

        Args:
            code: 股票代码
            name: 股票名称
            kline_type: K 线类型
            feature_id: 因子ID
            sub_type: 子类型
            direction: 方向（1=多，-1=空，0=中性）
            params: 因子参数
            time_key: 时间键
            price: 触发价格
            factor_value: 因子值
            evaluations: 评价信息
        """
        self._signal_broadcaster(
            code=code,
            name=name,
            kline_type=kline_type,
            feature_id=feature_id,
            sub_type=sub_type,
            direction=direction,
            params=params or {},
            time_key=time_key,
            price=price,
            factor_value=factor_value or {},
            evaluations=evaluations or {},
        )
        logger.info(f"Signal notification sent: {feature_id} ({code}) direction={direction}")

    def notify_event(
        self,
        code: str,
        name: str,
        kline_type: str,
        event_row: dict,
        evaluations: Optional[dict] = None,
    ) -> None:
        """推送事件检测通知

        Args:
            code: 股票代码
            name: 股票名称
            kline_type: K 线类型
            event_row: 事件行数据
            evaluations: 评价信息
        """
        self._event_broadcaster(
            code=code,
            name=name,
            kline_type=kline_type,
            event_row=event_row,
            evaluations=evaluations or {},
        )
        logger.info(f"Event notification sent: {code} ({kline_type})")


__all__ = [
    "AlertBroadcaster",
    "SignalBroadcaster",
    "EventBroadcaster",
    "AlertNotifier",
    "SignalNotifier",
]
