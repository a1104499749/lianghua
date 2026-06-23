"""
DataAsset 基础契约测试（Phase 0）

验证数据资产相关的类型定义、枚举和数据类可以正确导入和使用。
不测试具体业务逻辑（Phase 1+ 实现后补充）。
"""
from __future__ import annotations

from datetime import datetime

from data_infrastructure.assets.base import (
    AssetPriority,
    AssetStatus,
    AssetType,
    DataAsset,
)


class TestAssetType:
    """AssetType 枚举契约测试"""

    def test_enum_values_exist(self) -> None:
        """验证所有预期的资产类型枚举值存在"""
        expected_types = [
            "kline",
            "factor",
            "signal",
            "position",
            "risk",
            "alert",
            "backtest",
            "realtime_quote",
            "realtime_kline",
            "order_book",
        ]
        actual_values = [t.value for t in AssetType]
        for t in expected_types:
            assert t in actual_values, f"AssetType 缺少枚举值: {t}"

    def test_is_str_enum(self) -> None:
        """验证 AssetType 是 str 枚举，可直接当字符串使用"""
        assert isinstance(AssetType.KLINE, str)
        assert AssetType.KLINE == "kline"


class TestAssetStatus:
    """AssetStatus 枚举契约测试"""

    def test_enum_values_exist(self) -> None:
        """验证所有预期的状态枚举值存在"""
        expected_statuses = ["pending", "loading", "ready", "stale", "error"]
        actual_values = [s.value for s in AssetStatus]
        for s in expected_statuses:
            assert s in actual_values, f"AssetStatus 缺少枚举值: {s}"

    def test_is_str_enum(self) -> None:
        """验证 AssetStatus 是 str 枚举"""
        assert isinstance(AssetStatus.READY, str)
        assert AssetStatus.READY == "ready"


class TestAssetPriority:
    """AssetPriority 枚举契约测试"""

    def test_enum_values_exist(self) -> None:
        """验证所有预期的优先级枚举值存在"""
        expected_priorities = [0, 1, 2, 3]
        actual_values = [p.value for p in AssetPriority]
        for p in expected_priorities:
            assert p in actual_values, f"AssetPriority 缺少枚举值: {p}"

    def test_is_int_enum(self) -> None:
        """验证 AssetPriority 是 int 枚举，可直接当整数比较"""
        assert isinstance(AssetPriority.P0, int)
        assert AssetPriority.P0 == 0
        assert AssetPriority.P0 < AssetPriority.P1
        assert AssetPriority.P1 < AssetPriority.P2
        assert AssetPriority.P2 < AssetPriority.P3

    def test_priority_order(self) -> None:
        """验证优先级顺序：P0 最高，P3 最低"""
        assert AssetPriority.P0.value == 0
        assert AssetPriority.P1.value == 1
        assert AssetPriority.P2.value == 2
        assert AssetPriority.P3.value == 3


class TestDataAsset:
    """DataAsset 数据类契约测试"""

    def test_create_minimal(self) -> None:
        """验证可以用最少参数创建 DataAsset"""
        asset = DataAsset(asset_id="test:001", asset_type=AssetType.KLINE)
        assert asset.asset_id == "test:001"
        assert asset.asset_type == AssetType.KLINE
        assert asset.status == AssetStatus.PENDING
        assert asset.version == 0
        assert asset.priority == AssetPriority.P2
        assert asset.progress == 0.0
        assert asset.depends_on == []
        assert asset.symbol is None
        assert asset.period is None
        assert asset.last_updated is None
        assert asset.error_message is None

    def test_create_full(self) -> None:
        """验证可以用完整参数创建 DataAsset"""
        now = datetime.now()
        asset = DataAsset(
            asset_id="factor:SH.600519:MACD",
            asset_type=AssetType.FACTOR,
            symbol="SH.600519",
            period="K_DAY",
            depends_on=["kline:SH.600519:K_DAY"],
            status=AssetStatus.READY,
            version=3,
            last_updated=now,
            priority=AssetPriority.P1,
            progress=1.0,
            error_message=None,
        )
        assert asset.asset_id == "factor:SH.600519:MACD"
        assert asset.asset_type == AssetType.FACTOR
        assert asset.symbol == "SH.600519"
        assert asset.period == "K_DAY"
        assert asset.depends_on == ["kline:SH.600519:K_DAY"]
        assert asset.status == AssetStatus.READY
        assert asset.version == 3
        assert asset.last_updated == now
        assert asset.priority == AssetPriority.P1
        assert asset.progress == 1.0

    def test_is_dataclass(self) -> None:
        """验证 DataAsset 是 dataclass"""
        from dataclasses import is_dataclass

        assert is_dataclass(DataAsset)

    def test_fixture_sample_asset(self, sample_asset: DataAsset) -> None:
        """验证 conftest 中的 sample_asset fixture 可用"""
        assert sample_asset.asset_id == "kline:SH.600519:K_DAY"
        assert sample_asset.asset_type == AssetType.KLINE
        assert sample_asset.status == AssetStatus.READY
