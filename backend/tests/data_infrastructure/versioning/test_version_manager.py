"""
VersionManager 接口契约测试（Phase 0）

验证版本管理器接口定义存在、可以 import、Protocol 方法签名正确。
不测试具体实现（Phase 1+ 实现后补充）。
"""
from __future__ import annotations

import inspect
from typing import Protocol

from data_infrastructure.versioning.manager import VersionManager


class TestVersionManagerProtocol:
    """VersionManager Protocol 契约测试"""

    def test_is_protocol(self) -> None:
        """验证 VersionManager 是 Protocol"""
        assert issubclass(VersionManager, Protocol)

    def test_has_get_version_method(self) -> None:
        """验证 get_version 方法存在"""
        assert hasattr(VersionManager, "get_version")
        sig = inspect.signature(VersionManager.get_version)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params

    def test_has_list_versions_method(self) -> None:
        """验证 list_versions 方法存在"""
        assert hasattr(VersionManager, "list_versions")
        sig = inspect.signature(VersionManager.list_versions)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
        assert "limit" in params

    def test_has_increment_version_method(self) -> None:
        """验证 increment_version 方法存在"""
        assert hasattr(VersionManager, "increment_version")
        sig = inspect.signature(VersionManager.increment_version)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params

    def test_has_get_data_at_version_method(self) -> None:
        """验证 get_data_at_version 方法存在"""
        assert hasattr(VersionManager, "get_data_at_version")
        sig = inspect.signature(VersionManager.get_data_at_version)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
        assert "version" in params

    def test_has_rollback_method(self) -> None:
        """验证 rollback 方法存在"""
        assert hasattr(VersionManager, "rollback")
        sig = inspect.signature(VersionManager.rollback)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
        assert "target_version" in params

    def test_has_compare_versions_method(self) -> None:
        """验证 compare_versions 方法存在"""
        assert hasattr(VersionManager, "compare_versions")
        sig = inspect.signature(VersionManager.compare_versions)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
        assert "version_a" in params
        assert "version_b" in params

    def test_has_cleanup_old_versions_method(self) -> None:
        """验证 cleanup_old_versions 方法存在"""
        assert hasattr(VersionManager, "cleanup_old_versions")
        sig = inspect.signature(VersionManager.cleanup_old_versions)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
        assert "keep" in params

    def test_has_get_version_count_method(self) -> None:
        """验证 get_version_count 方法存在"""
        assert hasattr(VersionManager, "get_version_count")
        sig = inspect.signature(VersionManager.get_version_count)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
