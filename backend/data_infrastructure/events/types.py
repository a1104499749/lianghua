"""数据事件定义（复用 event_bus/bus.py）。

数据基础设施层通过 event_bus 发布数据生命周期事件，
领域层/前端订阅这些事件触发业务逻辑或刷新 UI。

不另建事件系统，复用现有 event_bus/bus.py 的 BaseEvent + EventBus。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from event_bus.bus import BaseEvent, EventPriority


class DataEventType:
    """数据事件类型常量。

    用作 event_bus.subscribe / publish 的 event_type 字符串。
    """

    ASSET_READY = "data.asset_ready"            # 数据资产就绪
    ASSET_STALE = "data.asset_stale"            # 数据资产过期
    ASSET_UPDATED = "data.asset_updated"        # 数据资产更新（新版本写入）
    ASSET_ERROR = "data.asset_error"            # 数据加载错误
    QUALITY_ISSUE = "data.quality_issue"        # 数据质量问题
    LOADING_PROGRESS = "data.loading_progress"  # 加载进度


@dataclass
class AssetReadyEvent(BaseEvent):
    """数据资产就绪事件。

    发布时机：Provider 成功加载资产并通过质量校验后。
    订阅者：下游 Provider（触发依赖检查）、前端（触发 RQ refetch）。
    """

    asset_id: str = ""
    asset_type: str = ""
    symbol: Optional[str] = None
    version: int = 0
    event_type: str = DataEventType.ASSET_READY
    priority: EventPriority = EventPriority.NORMAL


@dataclass
class AssetStaleEvent(BaseEvent):
    """数据资产过期事件。

    发布时机：上游资产更新，下游被标记为 STALE。
    订阅者：前端（标记 RQ stale）、可观测中心（统计失效传播）。
    """

    asset_id: str = ""
    upstream_asset_id: str = ""
    event_type: str = DataEventType.ASSET_STALE
    priority: EventPriority = EventPriority.LOW


@dataclass
class AssetErrorEvent(BaseEvent):
    """数据资产加载错误事件。

    发布时机：Provider 加载失败。
    订阅者：可观测中心（告警）、前端（显示错误状态）。
    """

    asset_id: str = ""
    error_message: str = ""
    error_type: str = ""
    event_type: str = DataEventType.ASSET_ERROR
    priority: EventPriority = EventPriority.HIGH


@dataclass
class LoadingProgressEvent(BaseEvent):
    """数据加载进度事件。

    发布时机：Provider 加载过程中定期上报。
    订阅者：前端状态栏、骨架屏。
    """

    asset_id: str = ""
    progress: float = 0.0  # 0.0 ~ 1.0
    message: str = ""
    event_type: str = DataEventType.LOADING_PROGRESS
    priority: EventPriority = EventPriority.LOW


__all__ = [
    "DataEventType",
    "AssetReadyEvent",
    "AssetStaleEvent",
    "AssetErrorEvent",
    "LoadingProgressEvent",
]
