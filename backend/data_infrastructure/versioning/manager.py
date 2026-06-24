"""版本管理器接口与实现。

让数据像代码一样有版本，可对比、可回滚、可审计。

与现有 SQLite 的兼容策略（v3.0）：
- 不立即改为 parquet 存储
- 在现有表增加 version INT 列（默认 0，兼容旧数据）
- 新写入递增 version，旧版本保留
- 查询默认取 MAX(version)，回滚时切换查询的 version
- 定期清理超过保留数量的旧版本

版本保留策略：
- K 线：最近 3 版
- 因子值：最近 5 版
- 信号：最近 5 版
- 回测结果：全部保留
- 持仓/交易：时间线追加（全部保留）
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from typing import Optional, Protocol

logger = logging.getLogger(__name__)


@dataclass
class VersionInfo:
    """版本信息。"""

    asset_id: str
    version: int
    created_at: str  # ISO 格式
    description: str = ""


class VersionManager(Protocol):
    """版本管理器接口。"""

    def get_latest_version(self, asset_id: str) -> int:
        """获取最新版本号（无版本返回 0）"""
        ...

    def next_version(self, asset_id: str) -> int:
        """分配下一个版本号"""
        ...

    def list_versions(self, asset_id: str) -> list[VersionInfo]:
        """列出所有版本"""
        ...

    def rollback(self, asset_id: str, target_version: int) -> bool:
        """回滚到指定版本"""
        ...

    def compare_versions(
        self, asset_id: str, version_a: int, version_b: int
    ) -> dict:
        """对比两个版本"""
        ...

    def cleanup_old_versions(
        self, asset_id: str, keep: int
    ) -> int:
        """清理旧版本，保留最近 keep 个"""
        ...


class VersionManagerImpl:
    """版本管理器实现（内存元数据，实际数据版本由 Repository 层管理）。

    此实现维护版本号分配和元数据。实际数据的版本化存储由各 Repository
    在 SQLite 表中通过 version 列实现。
    """

    # 各资产类型的默认保留版本数
    DEFAULT_KEEP: dict[str, int] = {
        "kline": 3,
        "factor": 5,
        "signal": 5,
        "backtest": 999999,  # 全部保留
        "position": 999999,  # 时间线追加
    }

    def __init__(self) -> None:
        self._versions: dict[str, list[VersionInfo]] = {}
        self._current: dict[str, int] = {}  # asset_id -> 当前生效版本
        self._lock = threading.Lock()

    def get_latest_version(self, asset_id: str) -> int:
        with self._lock:
            versions = self._versions.get(asset_id, [])
            return max((v.version for v in versions), default=0)

    def next_version(self, asset_id: str) -> int:
        with self._lock:
            latest = self._current.get(asset_id, 0)
            next_ver = latest + 1
            self._current[asset_id] = next_ver
            logger.debug(
                "[version] %s 分配新版本 v%d", asset_id, next_ver
            )
            return next_ver

    def record_version(
        self,
        asset_id: str,
        version: int,
        created_at: str,
        description: str = "",
    ) -> None:
        """记录一个版本（由 Repository 调用）。"""
        with self._lock:
            self._versions.setdefault(asset_id, []).append(
                VersionInfo(
                    asset_id=asset_id,
                    version=version,
                    created_at=created_at,
                    description=description,
                )
            )
            self._current[asset_id] = max(
                self._current.get(asset_id, 0), version
            )

    def list_versions(self, asset_id: str) -> list[VersionInfo]:
        with self._lock:
            return list(self._versions.get(asset_id, []))

    def rollback(self, asset_id: str, target_version: int) -> bool:
        with self._lock:
            versions = self._versions.get(asset_id, [])
            if not any(v.version == target_version for v in versions):
                logger.warning(
                    "[version] %s 版本 v%d 不存在，无法回滚",
                    asset_id,
                    target_version,
                )
                return False
            self._current[asset_id] = target_version
            logger.info(
                "[version] %s 回滚到 v%d", asset_id, target_version
            )
            return True

    def get_current_version(self, asset_id: str) -> int:
        """获取当前生效版本。"""
        with self._lock:
            return self._current.get(asset_id, 0)

    def compare_versions(
        self, asset_id: str, version_a: int, version_b: int
    ) -> dict:
        versions = {v.version: v for v in self.list_versions(asset_id)}
        va = versions.get(version_a)
        vb = versions.get(version_b)
        if va is None or vb is None:
            return {"error": "版本不存在"}
        return {
            "asset_id": asset_id,
            "version_a": version_a,
            "version_b": version_b,
            "created_a": va.created_at,
            "created_b": vb.created_at,
            "desc_a": va.description,
            "desc_b": vb.description,
        }

    def cleanup_old_versions(self, asset_id: str, keep: int) -> int:
        with self._lock:
            versions = self._versions.get(asset_id, [])
            if len(versions) <= keep:
                return 0
            # 保留最近 keep 个版本
            versions.sort(key=lambda v: v.version, reverse=True)
            removed = versions[keep:]
            self._versions[asset_id] = versions[:keep]
            logger.info(
                "[version] %s 清理 %d 个旧版本", asset_id, len(removed)
            )
            return len(removed)
