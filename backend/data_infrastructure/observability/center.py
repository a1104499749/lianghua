"""
可观测中心接口（Phase 0）

定义数据基础设施可观测性的核心接口，负责：
- 整体健康度评分
- 监控指标记录与查询
- 告警订阅与管理
- 资产健康状况查询
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Protocol


class AlertLevel(str, Enum):
    """告警级别

    - P0: 严重（需要立即处理）
    - P1: 警告（需要关注）
    - P2: 提示（信息性通知）
    """

    P0 = "p0"  # 严重
    P1 = "p1"  # 警告
    P2 = "p2"  # 提示


class ObservabilityCenter(Protocol):
    """可观测中心接口

    统一管理数据基础设施的监控、告警和健康度。
    具体实现（指标存储、告警渠道等）由 Phase 1+ 提供。
    """

    def get_health_score(self) -> float:
        """获取整体健康度评分（0-100）

        综合各子系统的健康状况计算整体得分。

        Returns:
            健康度评分（0-100）
        """
        ...

    def get_metrics(self) -> Dict[str, Any]:
        """获取所有监控指标

        Returns:
            所有指标的字典 {metric_name: value}
        """
        ...

    def get_metric(self, metric_name: str) -> Optional[float]:
        """获取指定指标的值

        Args:
            metric_name: 指标名称

        Returns:
            指标值，不存在则返回 None
        """
        ...

    def record_metric(self, metric_name: str, value: float, tags: Optional[Dict[str, str]] = None) -> None:
        """记录指标值

        Args:
            metric_name: 指标名称
            value: 指标值
            tags: 指标标签（用于维度过滤）
        """
        ...

    def subscribe_alerts(self, callback: Callable[[str, str, Dict[str, Any]], None]) -> None:
        """订阅告警

        Args:
            callback: 告警回调函数，签名为 callback(level, alert_type, details)
        """
        ...

    def get_recent_alerts(self, limit: int = 20) -> List[Dict[str, Any]]:
        """获取最近的告警列表

        Args:
            limit: 返回数量限制

        Returns:
            告警列表，每条为字典格式
        """
        ...

    def get_asset_health(self, asset_id: str) -> Dict[str, Any]:
        """获取指定数据资产的健康状况

        综合质量评分、加载状态、新鲜度等指标。

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            资产健康状况字典
        """
        ...
