"""
版本管理器实现（Phase 2 — VersionManagerImpl）

内存实现要点：
- 用 dict 存储各版本数据：{asset_id: {version: data}}
- 用另一个 dict 存储当前版本指针：{asset_id: current_version}
- version 从 0 开始递增
- rollback 只是改变 current_version，不删除数据
- Phase 2 先用内存实现，Phase 3 再对接真实表
"""
from __future__ import annotations

import threading
from typing import Any, Dict, List, Optional

import pandas as pd

from data_infrastructure.versioning.manager import VersionManager


class VersionManagerImpl:
    """版本管理器实现（内存方案）

    实现 VersionManager Protocol，使用内存字典存储版本数据。
    Phase 2 验证设计，Phase 3 可无缝切换到 SQLite 持久化。

    存储结构：
        _version_data: {asset_id: {version: data}
        _current_version: {asset_id: current_version_int}

    版本规则：
        - 版本号从 0 开始
        - increment_version 后版本号 +1
        - current_version 指向"当前有效版本
        - rollback 改变 current_version，不删除数据

    线程安全：所有公共方法均线程安全。
    """

    def __init__(self) -> None:
        """初始化版本管理器"""
        # 版本数据：asset_id -> {version: data}
        self._version_data: Dict[str, Dict[int, object]] = {}
        # 当前版本指针：asset_id -> current_version
        self._current_version: Dict[str, int] = {}
        # 锁
        self._lock = threading.RLock()

    # ────────── 核心方法 ──────────

    def get_version(self, asset_id: str) -> int:
        """获取资产的最新版本号

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            最新版本号，不存在则返回 0
        """
        with self._lock:
            return self._current_version.get(asset_id, 0)

    def list_versions(self, asset_id: str, limit: int = 10) -> List[int]:
        """列出资产的历史版本号（降序）

        Args:
            asset_id: 数据资产唯一标识
            limit: 返回数量限制

        Returns:
            版本号列表（降序）
        """
        with self._lock:
            versions = self._version_data.get(asset_id, {})
            sorted_versions = sorted(versions.keys(), reverse=True)
            if limit and limit > 0:
                sorted_versions = sorted_versions[:limit]
            return sorted_versions

    def increment_version(self, asset_id: str) -> int:
        """递增版本号，返回新版本号

        注意：只递增版本号，不保存数据。
        调用方需要通过 save_data 保存新版本数据。

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            新版本号
        """
        with self._lock:
            current = self._current_version.get(asset_id, 0)
            new_version = current + 1
            self._current_version[asset_id] = new_version
            # 确保版本数据字典存在
            if asset_id not in self._version_data:
                self._version_data[asset_id] = {}
            return new_version

    def get_data_at_version(self, asset_id: str, version: int) -> Optional[object]:
        """获取指定版本的数据

        Args:
            asset_id: 数据资产唯一标识
            version: 版本号

        Returns:
            指定版本的数据，不存在则返回 None
        """
        with self._lock:
            versions = self._version_data.get(asset_id, {})
            return versions.get(version)

    def save_version_data(self, asset_id: str, version: int, data: object) -> None:
        """保存指定版本的数据

        Args:
            asset_id: 数据资产唯一标识
            version: 版本号
            data: 数据内容
        """
        with self._lock:
            if asset_id not in self._version_data:
                self._version_data[asset_id] = {}
            self._version_data[asset_id][version] = data
            # 如果当前版本小于该版本，更新当前版本
            current = self._current_version.get(asset_id, 0)
            if version > current:
                self._current_version[asset_id] = version

    def rollback(self, asset_id: str, target_version: int) -> bool:
        """回滚到指定版本

        注意：不是删除新版本，而是将"当前版本"指向 target_version。
        新版本数据仍然保留。

        Args:
            asset_id: 数据资产唯一标识
            target_version: 目标版本号

        Returns:
            是否回滚成功（目标版本存在）
        """
        with self._lock:
            versions = self._version_data.get(asset_id, {})
            if target_version not in versions:
                return False
            self._current_version[asset_id] = target_version
            return True

    def compare_versions(
        self, asset_id: str, version_a: int, version_b: int
    ) -> Dict[str, Any]:
        """比较两个版本的数据差异

        Args:
            asset_id: 数据资产唯一标识
            version_a: 版本 A
            version_b: 版本 B

        Returns:
            差异信息字典
        """
        with self._lock:
            data_a = self.get_data_at_version(asset_id, version_a)
            data_b = self.get_data_at_version(asset_id, version_b)

            if data_a is None and data_b is None:
                return {
                    "asset_id": asset_id,
                    "version_a": version_a,
                    "version_b": version_b,
                    "both_missing": True,
                    "identical": False,
                }

            if data_a is None:
                return {
                    "asset_id": asset_id,
                    "version_a": version_a,
                    "version_b": version_b,
                    "version_a_missing": True,
                    "identical": False,
                }

            if data_b is None:
                return {
                    "asset_id": asset_id,
                    "version_a": version_a,
                    "version_b": version_b,
                    "version_b_missing": True,
                    "identical": False,
                }

            # 对 pandas DataFrame/Series 的特殊比较
            if isinstance(data_a, pd.DataFrame) and isinstance(data_b, pd.DataFrame):
                return self._compare_dataframes(data_a, data_b, asset_id, version_a, version_b)

            if isinstance(data_a, pd.Series) and isinstance(data_b, pd.Series):
                return self._compare_series(data_a, data_b, asset_id, version_a, version_b)

            # 通用比较
            identical = data_a == data_b
            return {
                "asset_id": asset_id,
                "version_a": version_a,
                "version_b": version_b,
                "identical": identical,
                "type_a": type(data_a).__name__,
                "type_b": type(data_b).__name__,
            }

    def cleanup_old_versions(self, asset_id: str, keep: int = 5) -> int:
        """清理旧版本，保留最近 keep 个版本，返回清理数量

        Args:
            asset_id: 数据资产唯一标识
            keep: 保留的版本数量

        Returns:
            清理的版本数量
        """
        with self._lock:
            versions = self._version_data.get(asset_id, {})
            if len(versions) <= keep:
                return 0

            # 按版本号降序排列，保留前 keep 个
            sorted_versions = sorted(versions.keys(), reverse=True)
            to_keep = set(sorted_versions[:keep])
            to_remove = [v for v in versions if v not in to_keep]

            for v in to_remove:
                del versions[v]

            return len(to_remove)

    def get_version_count(self, asset_id: str) -> int:
        """获取版本总数

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            版本总数
        """
        with self._lock:
            versions = self._version_data.get(asset_id, {})
            return len(versions)

    # ────────── 辅助比较方法 ──────────

    @staticmethod
    def _compare_dataframes(
        df_a: pd.DataFrame, df_b: pd.DataFrame,
        asset_id: str, version_a: int, version_b: int,
    ) -> Dict[str, Any]:
        """比较两个 DataFrame 的差异

        Args:
            df_a: 版本 A 的 DataFrame
            df_b: 版本 B 的 DataFrame
            asset_id: 资产 ID
            version_a: 版本 A
            version_b: 版本 B

        Returns:
            差异信息字典
        """
        try:
            identical = df_a.equals(df_b)
            shape_a = df_a.shape
            shape_b = df_b.shape
            rows_added = 0
            rows_removed = 0
            cols_added = list(set(df_b.columns) - set(df_a.columns))
            cols_removed = list(set(df_a.columns) - set(df_b.columns))
            # 行差异（基于索引）
            idx_a = set(df_a.index)
            idx_b = set(df_b.index)
            rows_added = len(idx_b - idx_a)
            rows_removed = len(idx_a - idx_b)

            return {
                "asset_id": asset_id,
                "version_a": version_a,
                "version_b": version_b,
                "identical": identical,
                "type": "dataframe",
                "shape_a": shape_a,
                "shape_b": shape_b,
                "rows_added": rows_added,
                "rows_removed": rows_removed,
                "cols_added": cols_added,
                "cols_removed": cols_removed,
            }
        except Exception:
            return {
                "asset_id": asset_id,
                "version_a": version_a,
                "version_b": version_b,
                "identical": False,
                "type": "dataframe",
                "compare_error": True,
            }

    @staticmethod
    def _compare_series(
        s_a: pd.Series, s_b: pd.Series,
        asset_id: str, version_a: int, version_b: int,
    ) -> Dict[str, Any]:
        """比较两个 Series 的差异

        Args:
            s_a: 版本 A 的 Series
            s_b: 版本 B 的 Series
            asset_id: 资产 ID
            version_a: 版本 A
            version_b: 版本 B

        Returns:
            差异信息字典
        """
        try:
            identical = s_a.equals(s_b)
            len_a = len(s_a)
            len_b = len(s_b)
            idx_a = set(s_a.index)
            idx_b = set(s_b.index)
            idx_added = len(idx_b - idx_a)
            idx_removed = len(idx_a - idx_b)

            # 值变化数（共同索引中值不同的数量）
            common_idx = idx_a & idx_b
            value_changes = 0
            if common_idx:
                common_a = s_a.loc[list(common_idx)]
                common_b = s_b.loc[list(common_idx)]
                value_changes = int((common_a != common_b).sum())

            return {
                "asset_id": asset_id,
                "version_a": version_a,
                "version_b": version_b,
                "identical": identical,
                "type": "series",
                "len_a": len_a,
                "len_b": len_b,
                "index_added": idx_added,
                "index_removed": idx_removed,
                "value_changes": value_changes,
            }
        except Exception:
            return {
                "asset_id": asset_id,
                "version_a": version_a,
                "version_b": version_b,
                "identical": False,
                "type": "series",
                "compare_error": True,
            }

    # ────────── 诊断方法 ──────────

    def get_current_data(self, asset_id: str) -> Optional[object]:
        """获取当前版本的数据

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            当前版本的数据，不存在则返回 None
        """
        with self._lock:
            current = self._current_version.get(asset_id, 0)
            versions = self._version_data.get(asset_id, {})
            return versions.get(current)

    def clear(self) -> None:
        """清空所有版本数据（测试用）"""
        with self._lock:
            self._version_data.clear()
            self._current_version.clear()

    def has_asset(self, asset_id: str) -> bool:
        """检查资产是否有版本数据

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            是否存在该资产的版本数据
        """
        with self._lock:
            return asset_id in self._version_data and len(self._version_data[asset_id]) > 0
