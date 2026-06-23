"""
VersionManagerImpl 测试（Phase 2 — 20+ 用例）

测试内容：
1. 版本递增
2. 获取指定版本数据
3. 版本回滚
4. 清理旧版本
5. 版本对比
6. 版本数量统计
7. 并发安全
8. 边界情况（不存在的版本、空资产等）
"""
from __future__ import annotations

import threading
from typing import List

import numpy as np
import pandas as pd
import pytest

from data_infrastructure.versioning.impl import VersionManagerImpl


@pytest.fixture
def vm() -> VersionManagerImpl:
    """VersionManagerImpl fixture"""
    return VersionManagerImpl()


# ────────── 版本递增测试 ──────────


class TestIncrementVersion:
    """版本递增测试"""

    def test_first_increment(self, vm):
        """第一次递增返回 1"""
        v = vm.increment_version("asset1")
        assert v == 1

    def test_second_increment(self, vm):
        """第二次递增返回 2"""
        vm.increment_version("asset1")
        v = vm.increment_version("asset1")
        assert v == 2

    def test_increment_independent_assets(self, vm):
        """不同资产版本独立递增"""
        v1 = vm.increment_version("asset1")
        v2 = vm.increment_version("asset2")
        v1_2 = vm.increment_version("asset1")
        assert v1 == 1
        assert v2 == 1
        assert v1_2 == 2

    def test_increment_returns_int(self, vm):
        """递增返回整数"""
        v = vm.increment_version("asset1")
        assert isinstance(v, int)


# ────────── get_version 测试 ──────────


class TestGetVersion:
    """get_version 测试"""

    def test_new_asset_version_0(self, vm):
        """新资产版本号为 0"""
        assert vm.get_version("nonexistent") == 0

    def test_after_increment(self, vm):
        """递增后版本号更新"""
        vm.increment_version("asset1")
        assert vm.get_version("asset1") == 1
        vm.increment_version("asset1")
        assert vm.get_version("asset1") == 2

    def test_after_save_version_data(self, vm):
        """save_version_data 后版本号可能更新"""
        vm.save_version_data("asset1", 3, "data_v3")
        assert vm.get_version("asset1") == 3


# ────────── list_versions 测试 ──────────


class TestListVersions:
    """list_versions 测试"""

    def test_empty_asset(self, vm):
        """空资产返回空列表"""
        assert vm.list_versions("nonexistent") == []

    def test_single_version(self, vm):
        """单个版本"""
        vm.save_version_data("asset1", 1, "data")
        versions = vm.list_versions("asset1")
        assert versions == [1]

    def test_multiple_versions_descending(self, vm):
        """多个版本按降序排列"""
        for i in range(1, 6):
            vm.save_version_data("asset1", i, f"data_{i}")
        versions = vm.list_versions("asset1")
        assert versions == [5, 4, 3, 2, 1]

    def test_limit(self, vm):
        """限制返回数量"""
        for i in range(1, 11):
            vm.save_version_data("asset1", i, f"data_{i}")
        versions = vm.list_versions("asset1", limit=3)
        assert len(versions) == 3
        assert versions == [10, 9, 8]

    def test_limit_greater_than_count(self, vm):
        """limit 大于实际版本数"""
        vm.save_version_data("asset1", 1, "data")
        versions = vm.list_versions("asset1", limit=10)
        assert len(versions) == 1


# ────────── 版本数据存取测试 ──────────


class TestVersionData:
    """版本数据存取测试"""

    def test_save_and_get(self, vm):
        """保存并获取版本数据"""
        vm.save_version_data("asset1", 1, "hello")
        data = vm.get_data_at_version("asset1", 1)
        assert data == "hello"

    def test_get_nonexistent_version(self, vm):
        """获取不存在的版本返回 None"""
        vm.save_version_data("asset1", 1, "hello")
        data = vm.get_data_at_version("asset1", 99)
        assert data is None

    def test_get_nonexistent_asset(self, vm):
        """获取不存在资产的版本返回 None"""
        data = vm.get_data_at_version("nonexistent", 1)
        assert data is None

    def test_multiple_versions(self, vm):
        """多个版本数据独立存储"""
        vm.save_version_data("asset1", 1, "v1_data")
        vm.save_version_data("asset1", 2, "v2_data")
        vm.save_version_data("asset1", 3, "v3_data")

        assert vm.get_data_at_version("asset1", 1) == "v1_data"
        assert vm.get_data_at_version("asset1", 2) == "v2_data"
        assert vm.get_data_at_version("asset1", 3) == "v3_data"

    def test_overwrite_version(self, vm):
        """覆盖已有版本数据"""
        vm.save_version_data("asset1", 1, "original")
        vm.save_version_data("asset1", 1, "overwritten")
        assert vm.get_data_at_version("asset1", 1) == "overwritten"

    def test_dict_data(self, vm):
        """dict 类型数据"""
        data = {"a": 1, "b": [1, 2, 3]}
        vm.save_version_data("asset1", 1, data)
        result = vm.get_data_at_version("asset1", 1)
        assert result == data

    def test_list_data(self, vm):
        """list 类型数据"""
        data = [1, 2, 3, 4, 5]
        vm.save_version_data("asset1", 1, data)
        result = vm.get_data_at_version("asset1", 1)
        assert result == data

    def test_dataframe_data(self, vm):
        """DataFrame 类型数据"""
        df = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
        vm.save_version_data("asset1", 1, df)
        result = vm.get_data_at_version("asset1", 1)
        pd.testing.assert_frame_equal(result, df)

    def test_series_data(self, vm):
        """Series 类型数据"""
        s = pd.Series([1, 2, 3, 4, 5])
        vm.save_version_data("asset1", 1, s)
        result = vm.get_data_at_version("asset1", 1)
        pd.testing.assert_series_equal(result, s)


# ────────── 版本回滚测试 ──────────


class TestRollback:
    """版本回滚测试"""

    def test_rollback_success(self, vm):
        """回滚成功"""
        vm.save_version_data("asset1", 1, "v1")
        vm.save_version_data("asset1", 2, "v2")
        vm.save_version_data("asset1", 3, "v3")

        result = vm.rollback("asset1", 1)
        assert result is True
        assert vm.get_version("asset1") == 1

    def test_rollback_to_middle_version(self, vm):
        """回滚到中间版本"""
        for i in range(1, 6):
            vm.save_version_data("asset1", i, f"v{i}")

        vm.rollback("asset1", 3)
        assert vm.get_version("asset1") == 3

    def test_rollback_nonexistent_version(self, vm):
        """回滚到不存在的版本返回 False"""
        vm.save_version_data("asset1", 1, "v1")
        result = vm.rollback("asset1", 99)
        assert result is False
        # 当前版本不变
        assert vm.get_version("asset1") == 1

    def test_rollback_nonexistent_asset(self, vm):
        """回滚不存在的资产返回 False"""
        result = vm.rollback("nonexistent", 1)
        assert result is False

    def test_rollback_data_preserved(self, vm):
        """回滚后新版本数据仍然保留"""
        vm.save_version_data("asset1", 1, "v1")
        vm.save_version_data("asset1", 2, "v2")

        vm.rollback("asset1", 1)
        # 版本 2 的数据仍然存在
        assert vm.get_data_at_version("asset1", 2) == "v2"
        assert vm.get_data_at_version("asset1", 1) == "v1"

    def test_rollback_then_increment(self, vm):
        """回滚后递增版本号从当前版本继续"""
        vm.save_version_data("asset1", 1, "v1")
        vm.save_version_data("asset1", 2, "v2")
        vm.save_version_data("asset1", 3, "v3")

        vm.rollback("asset1", 1)
        new_v = vm.increment_version("asset1")
        assert new_v == 2  # 从 1 递增到 2


# ────────── 版本对比测试 ──────────


class TestCompareVersions:
    """版本对比测试"""

    def test_compare_identical_data(self, vm):
        """相同数据对比"""
        vm.save_version_data("asset1", 1, "same_data")
        vm.save_version_data("asset1", 2, "same_data")

        result = vm.compare_versions("asset1", 1, 2)
        assert result["identical"] is True

    def test_compare_different_data(self, vm):
        """不同数据对比"""
        vm.save_version_data("asset1", 1, "data_v1")
        vm.save_version_data("asset1", 2, "data_v2")

        result = vm.compare_versions("asset1", 1, 2)
        assert result["identical"] is False

    def test_compare_dataframes(self, vm):
        """DataFrame 对比"""
        df1 = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
        df2 = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 7]})  # 最后一个值不同
        vm.save_version_data("asset1", 1, df1)
        vm.save_version_data("asset1", 2, df2)

        result = vm.compare_versions("asset1", 1, 2)
        assert result["identical"] is False
        assert result["type"] == "dataframe"

    def test_compare_series(self, vm):
        """Series 对比"""
        s1 = pd.Series([1, 2, 3])
        s2 = pd.Series([1, 2, 4])
        vm.save_version_data("asset1", 1, s1)
        vm.save_version_data("asset1", 2, s2)

        result = vm.compare_versions("asset1", 1, 2)
        assert result["identical"] is False
        assert result["type"] == "series"
        assert result["value_changes"] == 1

    def test_compare_both_missing(self, vm):
        """两个版本都不存在"""
        result = vm.compare_versions("nonexistent", 1, 2)
        assert result["both_missing"] is True

    def test_compare_version_a_missing(self, vm):
        """版本 A 不存在"""
        vm.save_version_data("asset1", 2, "v2")
        result = vm.compare_versions("asset1", 1, 2)
        assert result["version_a_missing"] is True

    def test_compare_version_b_missing(self, vm):
        """版本 B 不存在"""
        vm.save_version_data("asset1", 1, "v1")
        result = vm.compare_versions("asset1", 1, 2)
        assert result["version_b_missing"] is True


# ────────── 清理旧版本测试 ──────────


class TestCleanupOldVersions:
    """清理旧版本测试"""

    def test_cleanup_keep_latest(self, vm):
        """清理后保留最新的 N 个版本"""
        for i in range(1, 11):
            vm.save_version_data("asset1", i, f"data_{i}")

        removed = vm.cleanup_old_versions("asset1", keep=3)
        assert removed == 7  # 10 - 3 = 7

        versions = vm.list_versions("asset1")
        assert len(versions) == 3
        assert versions == [10, 9, 8]  # 保留最新的 3 个

    def test_cleanup_none_needed(self, vm):
        """版本数少于 keep 时不清理"""
        for i in range(1, 4):
            vm.save_version_data("asset1", i, f"data_{i}")

        removed = vm.cleanup_old_versions("asset1", keep=5)
        assert removed == 0
        assert vm.get_version_count("asset1") == 3

    def test_cleanup_empty_asset(self, vm):
        """空资产清理返回 0"""
        removed = vm.cleanup_old_versions("nonexistent", keep=5)
        assert removed == 0

    def test_cleanup_keep_0(self, vm):
        """keep=0 时清理所有（边界情况）"""
        for i in range(1, 6):
            vm.save_version_data("asset1", i, f"data_{i}")

        removed = vm.cleanup_old_versions("asset1", keep=0)
        assert removed == 5
        assert vm.get_version_count("asset1") == 0


# ────────── 版本数量统计测试 ──────────


class TestVersionCount:
    """版本数量统计测试"""

    def test_empty_asset(self, vm):
        """空资产版本数为 0"""
        assert vm.get_version_count("nonexistent") == 0

    def test_single_version(self, vm):
        """单个版本"""
        vm.save_version_data("asset1", 1, "data")
        assert vm.get_version_count("asset1") == 1

    def test_multiple_versions(self, vm):
        """多个版本"""
        for i in range(1, 6):
            vm.save_version_data("asset1", i, f"data_{i}")
        assert vm.get_version_count("asset1") == 5


# ────────── 当前版本数据测试 ──────────


class TestGetCurrentData:
    """当前版本数据测试"""

    def test_get_current_data(self, vm):
        """获取当前版本数据"""
        vm.save_version_data("asset1", 1, "v1")
        vm.save_version_data("asset1", 2, "v2")
        assert vm.get_current_data("asset1") == "v2"

    def test_get_current_data_after_rollback(self, vm):
        """回滚后获取当前版本数据"""
        vm.save_version_data("asset1", 1, "v1")
        vm.save_version_data("asset1", 2, "v2")
        vm.rollback("asset1", 1)
        assert vm.get_current_data("asset1") == "v1"

    def test_get_current_data_empty(self, vm):
        """空资产返回 None"""
        assert vm.get_current_data("nonexistent") is None


# ────────── has_asset 测试 ──────────


class TestHasAsset:
    """has_asset 测试"""

    def test_has_asset_true(self, vm):
        """有版本数据的资产返回 True"""
        vm.save_version_data("asset1", 1, "data")
        assert vm.has_asset("asset1") is True

    def test_has_asset_false(self, vm):
        """没有版本数据的资产返回 False"""
        assert vm.has_asset("nonexistent") is False

    def test_has_asset_after_cleanup_all(self, vm):
        """清理所有版本后返回 False"""
        vm.save_version_data("asset1", 1, "data")
        vm.cleanup_old_versions("asset1", keep=0)
        assert vm.has_asset("asset1") is False


# ────────── 并发安全测试 ──────────


class TestConcurrency:
    """并发安全测试"""

    def test_concurrent_increment(self, vm):
        """并发递增版本"""
        errors = []

        def worker(asset_id: str, count: int):
            try:
                for _ in range(count):
                    vm.increment_version(asset_id)
            except Exception as e:
                errors.append(e)

        threads = []
        for i in range(5):
            t = threading.Thread(target=worker, args=(f"asset_{i}", 20))
            threads.append(t)
            t.start()

        for t in threads:
            t.join()

        assert len(errors) == 0
        for i in range(5):
            assert vm.get_version(f"asset_{i}") == 20

    def test_concurrent_save_and_read(self, vm):
        """并发读写"""
        errors = []

        def writer():
            for i in range(50):
                vm.save_version_data("asset1", i + 1, f"data_{i}")

        def reader():
            for i in range(50):
                try:
                    vm.get_data_at_version("asset1", i % 50 + 1)
                    vm.get_version("asset1")
                    vm.list_versions("asset1")
                except Exception as e:
                    errors.append(e)

        threads = []
        for _ in range(3):
            t1 = threading.Thread(target=writer)
            t2 = threading.Thread(target=reader)
            threads.extend([t1, t2])
            t1.start()
            t2.start()

        for t in threads:
            t.join()

        assert len(errors) == 0


# ────────── clear 测试 ──────────


class TestClear:
    """clear 测试"""

    def test_clear_all(self, vm):
        """清空所有版本数据"""
        vm.save_version_data("asset1", 1, "data1")
        vm.save_version_data("asset2", 1, "data2")

        vm.clear()

        assert vm.get_version_count("asset1") == 0
        assert vm.get_version_count("asset2") == 0
        assert vm.get_version("asset1") == 0
