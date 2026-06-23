"""
数据事件类型定义（Phase 0）

定义数据基础设施层发布的所有事件类型，通过事件总线与其他模块解耦。
事件涵盖数据资产生命周期的各个阶段：就绪、过期、更新、错误、质量问题、加载进度。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict


class DataEventType(str, Enum):
    """数据事件类型枚举

    覆盖数据资产生命周期中的关键状态变化事件：
    - ASSET_READY: 数据资产就绪（首次加载完成）
    - ASSET_STALE: 数据资产过期（上游更新了）
    - ASSET_UPDATED: 数据资产更新（新版本写入完成）
    - ASSET_ERROR: 数据加载错误
    - QUALITY_ISSUE: 数据质量问题
    - LOADING_PROGRESS: 加载进度
    """

    ASSET_READY = "asset_ready"  # 数据资产就绪（首次加载完成）
    ASSET_STALE = "asset_stale"  # 数据资产过期（上游更新了）
    ASSET_UPDATED = "asset_updated"  # 数据资产更新（新版本写入完成）
    ASSET_ERROR = "asset_error"  # 数据加载错误
    QUALITY_ISSUE = "quality_issue"  # 数据质量问题
    LOADING_PROGRESS = "loading_progress"  # 加载进度


@dataclass
class DataEvent:
    """数据事件（通过 event_bus 发布）

    描述数据资产状态变化的事件，携带资产标识、类型、版本和详细信息。

    Attributes:
        event_type: 事件类型
        asset_id: 数据资产唯一标识
        asset_type: 资产类型
        version: 资产版本号
        timestamp: 事件发生时间
        details: 事件详细信息（如进度、错误信息等）
    """

    event_type: DataEventType
    asset_id: str
    asset_type: str
    version: int = 0
    timestamp: datetime = field(default_factory=datetime.now)
    details: Dict[str, Any] = field(default_factory=dict)
