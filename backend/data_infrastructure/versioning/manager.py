"""
版本管理器接口（Phase 0）

定义数据资产版本管理的核心接口，采用 SQLite 加列方案。
负责：
- 版本号递增与查询
- 历史版本列表
- 指定版本数据获取
- 版本回滚（软回滚，指向指定版本）
- 版本差异对比
- 旧版本清理
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Protocol


class VersionManager(Protocol):
    """版本管理器接口（SQLite 加列方案）

    管理数据资产的多版本，支持版本回溯和对比。
    具体实现（SQLite 存储 / 版本压缩等）由 Phase 1+ 提供。
    """

    def get_version(self, asset_id: str) -> int:
        """获取资产的最新版本号

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            最新版本号，不存在则返回 0
        """
        ...

    def list_versions(self, asset_id: str, limit: int = 10) -> List[int]:
        """列出资产的历史版本号（降序）

        Args:
            asset_id: 数据资产唯一标识
            limit: 返回数量限制

        Returns:
            版本号列表（降序）
        """
        ...

    def increment_version(self, asset_id: str) -> int:
        """递增版本号，返回新版本号

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            新版本号
        """
        ...

    def get_data_at_version(self, asset_id: str, version: int) -> Optional[object]:
        """获取指定版本的数据

        Args:
            asset_id: 数据资产唯一标识
            version: 版本号

        Returns:
            指定版本的数据，不存在则返回 None
        """
        ...

    def rollback(self, asset_id: str, target_version: int) -> bool:
        """回滚到指定版本

        注意：不是删除新版本，而是将"当前版本"指向 target_version。
        新版本数据仍然保留，可通过指定版本号访问。

        Args:
            asset_id: 数据资产唯一标识
            target_version: 目标版本号

        Returns:
            是否回滚成功（目标版本存在）
        """
        ...

    def compare_versions(self, asset_id: str, version_a: int, version_b: int) -> Dict[str, Any]:
        """比较两个版本的数据差异

        Args:
            asset_id: 数据资产唯一标识
            version_a: 版本 A
            version_b: 版本 B

        Returns:
            差异信息字典
        """
        ...

    def cleanup_old_versions(self, asset_id: str, keep: int = 5) -> int:
        """清理旧版本，保留最近 keep 个版本，返回清理数量

        Args:
            asset_id: 数据资产唯一标识
            keep: 保留的版本数量

        Returns:
            清理的版本数量
        """
        ...

    def get_version_count(self, asset_id: str) -> int:
        """获取版本总数

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            版本总数
        """
        ...
