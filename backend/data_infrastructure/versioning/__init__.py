"""
版本管理模块

负责数据资产的版本管理、回滚和历史对比。
"""
from __future__ import annotations

from data_infrastructure.versioning.manager import VersionManager

__all__ = [
    "VersionManager",
]
