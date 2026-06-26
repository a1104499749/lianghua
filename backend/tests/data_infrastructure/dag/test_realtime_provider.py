"""RealtimeProvider 测试."""
from __future__ import annotations

import time
from typing import Any, Dict, Optional

import pytest

from data_infrastructure.assets.base import AssetType, DataAsset
from data_infrastructure.dag.providers.realtime_provider import RealtimeProvider
from data_infrastructure.lineage.tracker import LineageTrackerImpl
from data_infrastructure.quality.engine import QualityEngineImpl
from data_infrastructure.versioning.manager import VersionManagerImpl


class MockRealtimeQuoteRepo:
    """模拟实时行情仓储。"""

    def __init__(self) -> None:
        # 使用当前时间戳，避免时效性校验误报
        now_ms = int(time.time() * 1000)
        self._quotes: Dict[str, Dict[str, Any]] = {
            "SH.600519": {
                "code": "SH.600519",
                "price": 1850.0,
                "volume": 10000,
                "turnover": 18_500_000.0,
                "timestamp_ms": now_ms,
                "open_price": 1820.0,
                "high_price": 1860.0,
                "low_price": 1815.0,
                "prev_close": 1830.0,
            },
            "SZ.000001": {
                "code": "SZ.000001",
                "price": 12.5,
                "volume": 500000,
                "turnover": 6_250_000.0,
                "timestamp_ms": now_ms,
                "open_price": 12.3,
                "high_price": 12.6,
                "low_price": 12.2,
                "prev_close": 12.4,
            },
        }

    def get_latest_quote(self, code: str) -> Optional[Dict[str, Any]]:
        return self._quotes.get(code)


class TestRealtimeProvider:
    """RealtimeProvider 测试。"""

    @pytest.fixture(autouse=True)
    def setup_provider(self) -> None:
        self.repo = MockRealtimeQuoteRepo()
        self.quality = QualityEngineImpl()
        self.lineage = LineageTrackerImpl(db_path=":memory:")
        self.versioning = VersionManagerImpl()
        self.provider = RealtimeProvider(
            realtime_quote_repo=self.repo,
            quality_engine=self.quality,
            lineage_tracker=self.lineage,
            version_manager=self.versioning,
        )

    def test_asset_type(self) -> None:
        assert self.provider.asset_type == AssetType.REALTIME_QUOTE

    def test_parse_asset_id(self) -> None:
        code = RealtimeProvider._parse_asset_id("realtime_quote:SH.600519")
        assert code == "SH.600519"

    def test_parse_asset_id_invalid(self) -> None:
        with pytest.raises(ValueError):
            RealtimeProvider._parse_asset_id("invalid")

    def test_load_quote(self) -> None:
        asset = DataAsset(
            asset_id="realtime_quote:SH.600519",
            asset_type=AssetType.REALTIME_QUOTE,
            symbol="SH.600519",
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, dict)
        assert result["code"] == "SH.600519"
        assert result["price"] == 1850.0
        assert "timestamp_ms" in result

    def test_load_quote_not_found(self) -> None:
        asset = DataAsset(
            asset_id="realtime_quote:SH.999999",
            asset_type=AssetType.REALTIME_QUOTE,
            symbol="SH.999999",
        )
        result = self.provider.load_asset(asset)
        # 无数据时返回 None，质量评分 0
        assert result is None

    def test_lineage_recorded(self) -> None:
        asset = DataAsset(
            asset_id="realtime_quote:SH.600519",
            asset_type=AssetType.REALTIME_QUOTE,
            symbol="SH.600519",
        )
        self.provider.load_asset(asset)
        records = self.lineage.get_lineage("realtime_quote:SH.600519")
        assert len(records) == 1
        record = records[0]
        # 实时行情为原始数据
        assert record.source_type.value == "raw_data"
        assert len(record.upstream_assets) == 0

    def test_quality_score_in_lineage_for_valid_quote(self) -> None:
        """有效行情的血缘记录中质量评分应为 100。"""
        asset = DataAsset(
            asset_id="realtime_quote:SH.600519",
            asset_type=AssetType.REALTIME_QUOTE,
            symbol="SH.600519",
        )
        self.provider.load_asset(asset)
        records = self.lineage.get_lineage("realtime_quote:SH.600519")
        assert len(records) == 1
        # 有效行情质量评分 100（内联校验，非 quality engine）
        assert records[0].quality_score == 100.0

    def test_quality_score_in_lineage_for_missing_quote(self) -> None:
        """缺失行情的血缘记录中质量评分应为 0。"""
        asset = DataAsset(
            asset_id="realtime_quote:SH.999999",
            asset_type=AssetType.REALTIME_QUOTE,
            symbol="SH.999999",
        )
        self.provider.load_asset(asset)
        records = self.lineage.get_lineage("realtime_quote:SH.999999")
        assert len(records) == 1
        # 无数据时质量评分 0
        assert records[0].quality_score == 0.0

    def test_progress_tracking(self) -> None:
        asset_id = "realtime_quote:SH.600519"
        asset = DataAsset(asset_id=asset_id, asset_type=AssetType.REALTIME_QUOTE)
        self.provider.load_asset(asset)
        assert self.provider.get_progress(asset_id) == 0.0

    def test_no_version_management(self) -> None:
        """实时行情通常不版本化（version 保持 0）。"""
        asset = DataAsset(
            asset_id="realtime_quote:SH.600519",
            asset_type=AssetType.REALTIME_QUOTE,
            symbol="SH.600519",
        )
        self.provider.load_asset(asset)
        # 实时行情不递增版本
        versions = self.versioning.list_versions("realtime_quote:SH.600519")
        assert len(versions) == 0
