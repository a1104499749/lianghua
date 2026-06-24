"""版本管理器测试。"""
from __future__ import annotations

import pytest

from data_infrastructure.versioning.manager import VersionManagerImpl


class TestVersionManager:
    """版本管理器测试。"""

    @pytest.fixture
    def manager(self) -> VersionManagerImpl:
        return VersionManagerImpl()

    def test_next_version(self, manager: VersionManagerImpl) -> None:
        """版本号递增。"""
        assert manager.next_version("asset1") == 1
        assert manager.next_version("asset1") == 2
        assert manager.next_version("asset2") == 1

    def test_get_latest_version(self, manager: VersionManagerImpl) -> None:
        """获取最新版本。"""
        assert manager.get_latest_version("asset1") == 0
        manager.next_version("asset1")
        manager.record_version("asset1", 1, "2026-01-01")
        assert manager.get_latest_version("asset1") == 1

    def test_rollback(self, manager: VersionManagerImpl) -> None:
        """回滚版本。"""
        manager.next_version("asset1")
        manager.record_version("asset1", 1, "2026-01-01")
        manager.next_version("asset1")
        manager.record_version("asset1", 2, "2026-01-02")

        assert manager.rollback("asset1", 1) is True
        assert manager.get_current_version("asset1") == 1

    def test_rollback_nonexistent(self, manager: VersionManagerImpl) -> None:
        """回滚不存在的版本。"""
        assert manager.rollback("asset1", 99) is False

    def test_cleanup_old_versions(self, manager: VersionManagerImpl) -> None:
        """清理旧版本。"""
        for v in range(1, 6):
            manager.record_version("asset1", v, f"2026-01-0{v}")

        removed = manager.cleanup_old_versions("asset1", keep=3)
        assert removed == 2
        assert len(manager.list_versions("asset1")) == 3
