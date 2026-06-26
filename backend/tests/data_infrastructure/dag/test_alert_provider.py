"""AlertProvider 测试。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import pytest

from data_infrastructure.assets.base import AssetType, DataAsset
from data_infrastructure.dag.providers.alert_provider import AlertProvider
from data_infrastructure.lineage.tracker import LineageTrackerImpl
from data_infrastructure.quality.engine import QualityEngineImpl
from data_infrastructure.versioning.manager import VersionManagerImpl


class MockAlertService:
    """模拟预警应用服务。"""

    def __init__(self) -> None:
        self._rules = [
            {
                "id": "alert_001",
                "code": "SH.600519",
                "name": "价格突破",
                "condition": "price > 1900",
                "enabled": True,
            },
            {
                "id": "alert_002",
                "code": "SH.600519",
                "name": "跌幅预警",
                "condition": "change_pct < -5%",
                "enabled": True,
            },
        ]
        self._logs = [
            {
                "alert_id": "alert_001",
                "code": "SH.600519",
                "trigger_time": "2026-06-24 10:30:00",
                "trigger_data": {"price": 1905.0},
            }
        ]

    def list_rules(self, code: Optional[str] = None) -> List[Dict[str, Any]]:
        if code is None:
            return list(self._rules)
        return [r for r in self._rules if r["code"] == code]

    def list_logs(self, code: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        if code is None:
            return list(self._logs[:limit])
        return [l for l in self._logs if l["code"] == code][:limit]

    def stats(self) -> Dict[str, int]:
        return {"total_rules": len(self._rules), "total_logs": len(self._logs)}


class TestAlertProvider:
    """AlertProvider 测试。"""

    @pytest.fixture(autouse=True)
    def setup_provider(self) -> None:
        self.service = MockAlertService()
        self.quality = QualityEngineImpl()
        self.lineage = LineageTrackerImpl(db_path=":memory:")
        self.versioning = VersionManagerImpl()
        self.provider = AlertProvider(
            alert_service=self.service,
            quality_engine=self.quality,
            lineage_tracker=self.lineage,
            version_manager=self.versioning,
        )

    def test_asset_type(self) -> None:
        assert self.provider.asset_type == AssetType.ALERT

    def test_parse_asset_id(self) -> None:
        code, op = AlertProvider._parse_asset_id("alert:SH.600519:rules")
        assert code == "SH.600519"
        assert op == "rules"

    def test_parse_asset_id_all(self) -> None:
        code, op = AlertProvider._parse_asset_id("alert:all:rules")
        assert code == "all"
        assert op == "rules"

    def test_parse_asset_id_invalid(self) -> None:
        with pytest.raises(ValueError):
            AlertProvider._parse_asset_id("invalid")

    def test_load_rules(self) -> None:
        asset = DataAsset(
            asset_id="alert:SH.600519:rules",
            asset_type=AssetType.ALERT,
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, list)
        assert len(result) == 2
        assert result[0]["id"] == "alert_001"

    def test_load_all_rules(self) -> None:
        asset = DataAsset(
            asset_id="alert:all:rules",
            asset_type=AssetType.ALERT,
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, list)
        assert len(result) == 2

    def test_load_logs(self) -> None:
        asset = DataAsset(
            asset_id="alert:SH.600519:logs",
            asset_type=AssetType.ALERT,
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["alert_id"] == "alert_001"

    def test_load_stats(self) -> None:
        asset = DataAsset(
            asset_id="alert:SH.600519:stats",
            asset_type=AssetType.ALERT,
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, dict)
        assert result["total_rules"] == 2
        assert result["total_logs"] == 1

    def test_lineage_recorded(self) -> None:
        asset = DataAsset(
            asset_id="alert:SH.600519:rules",
            asset_type=AssetType.ALERT,
        )
        self.provider.load_asset(asset)
        records = self.lineage.get_lineage("alert:SH.600519:rules")
        assert len(records) == 1
        record = records[0]
        assert record.source_type.value == "computed"
        # 上游 = 信号（code 非 all 时）
        assert len(record.upstream_assets) == 1
        upstream_id = record.upstream_assets[0][0]
        assert "signal:SH.600519" in upstream_id

    def test_lineage_all_no_upstream(self) -> None:
        """alert:all:rules 无上游（code=all 时不追踪信号依赖）。"""
        asset = DataAsset(
            asset_id="alert:all:rules",
            asset_type=AssetType.ALERT,
        )
        self.provider.load_asset(asset)
        records = self.lineage.get_lineage("alert:all:rules")
        assert len(records) == 1
        assert len(records[0].upstream_assets) == 0

    def test_version_assigned(self) -> None:
        asset = DataAsset(
            asset_id="alert:SH.600519:logs",
            asset_type=AssetType.ALERT,
        )
        self.provider.load_asset(asset)
        versions = self.versioning.list_versions("alert:SH.600519:logs")
        assert len(versions) == 1
        assert versions[0].version == 1

    def test_progress_tracking(self) -> None:
        asset_id = "alert:SH.600519:rules"
        asset = DataAsset(asset_id=asset_id, asset_type=AssetType.ALERT)
        self.provider.load_asset(asset)
        assert self.provider.get_progress(asset_id) == 0.0
