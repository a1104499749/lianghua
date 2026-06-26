"""SignalProvider 测试。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import pytest

from data_infrastructure.assets.base import (
    AssetStatus,
    AssetType,
    DataAsset,
    Priority,
    make_asset_id,
)
from data_infrastructure.dag.providers.signal_provider import SignalProvider
from data_infrastructure.lineage.tracker import LineageTrackerImpl
from data_infrastructure.quality.engine import QualityEngineImpl
from data_infrastructure.versioning.manager import VersionManagerImpl


class MockSignalService:
    """模拟信号应用服务。"""

    def __init__(self) -> None:
        self.scan_called: List[Dict[str, Any]] = []
        self.score_called: List[Dict[str, Any]] = []

    def scan_signals(
        self,
        code: str,
        kline_type: str = "K_DAY",
        rule_ids: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        self.scan_called.append({"code": code, "kline_type": kline_type, "rule_ids": rule_ids})
        return {
            "code": code,
            "kline_type": kline_type,
            "signals": [
                {
                    "rule_id": "ma_cross_5_20",
                    "rule_name": "均线交叉",
                    "time_key": "2026-06-24",
                    "trigger_price": 10.5,
                    "direction": "buy",
                    "factor_values": {"ma_5": 10.4, "ma_20": 10.3},
                }
            ],
            "signal_count": 1,
        }

    def get_factor_score(
        self,
        code: str,
        kline_type: str = "K_DAY",
        config: Optional[Any] = None,
        last_n: int = 60,
    ) -> Dict[str, Any]:
        self.score_called.append({"code": code, "kline_type": kline_type, "last_n": last_n})
        return {
            "code": code,
            "kline_type": kline_type,
            "source": "fresh",
            "last_n": last_n,
            "latest_score": {
                "time_key": "2026-06-24",
                "score": 75.5,
                "direction": "bullish",
                "factor_count": 10,
                "positive_count": 7,
                "negative_count": 3,
            },
            "score_history": [
                {"time_key": "2026-06-23", "score": 70.0, "direction": "neutral"},
                {"time_key": "2026-06-24", "score": 75.5, "direction": "bullish"},
            ],
        }


class TestSignalProvider:
    """SignalProvider 测试。"""

    @pytest.fixture(autouse=True)
    def setup_provider(self) -> None:
        self.service = MockSignalService()
        self.quality = QualityEngineImpl()
        self.lineage = LineageTrackerImpl(db_path=":memory:")
        self.versioning = VersionManagerImpl()
        self.provider = SignalProvider(
            signal_service=self.service,
            quality_engine=self.quality,
            lineage_tracker=self.lineage,
            version_manager=self.versioning,
        )

    def test_asset_type(self) -> None:
        assert self.provider.asset_type == AssetType.SIGNAL

    def test_parse_asset_id_score(self) -> None:
        code, kt, op, rid = SignalProvider._parse_asset_id(
            "signal:SH.600519:K_DAY:score"
        )
        assert code == "SH.600519"
        assert kt == "K_DAY"
        assert op == "score"
        assert rid is None

    def test_parse_asset_id_scan(self) -> None:
        code, kt, op, rid = SignalProvider._parse_asset_id(
            "signal:SH.600519:K_DAY:scan"
        )
        assert op == "scan"
        assert rid is None

    def test_parse_asset_id_rule(self) -> None:
        code, kt, op, rid = SignalProvider._parse_asset_id(
            "signal:SH.600519:K_DAY:ma_cross_5_20"
        )
        assert op == "rule"
        assert rid == "ma_cross_5_20"

    def test_parse_asset_id_invalid(self) -> None:
        with pytest.raises(ValueError):
            SignalProvider._parse_asset_id("invalid")

    def test_load_score(self) -> None:
        asset = DataAsset(
            asset_id="signal:SH.600519:K_DAY:score",
            asset_type=AssetType.SIGNAL,
            symbol="SH.600519",
            period="K_DAY",
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, dict)
        assert result["code"] == "SH.600519"
        assert "latest_score" in result
        assert len(self.service.score_called) == 1

    def test_load_scan(self) -> None:
        asset = DataAsset(
            asset_id="signal:SH.600519:K_DAY:scan",
            asset_type=AssetType.SIGNAL,
            symbol="SH.600519",
            period="K_DAY",
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, dict)
        assert "signals" in result
        assert result["signal_count"] == 1
        assert len(self.service.scan_called) == 1

    def test_load_single_rule(self) -> None:
        asset = DataAsset(
            asset_id="signal:SH.600519:K_DAY:ma_cross_5_20",
            asset_type=AssetType.SIGNAL,
            symbol="SH.600519",
            period="K_DAY",
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, dict)
        assert "signals" in result
        # 单规则扫描应传入 rule_ids
        assert self.service.scan_called[-1]["rule_ids"] == ["ma_cross_5_20"]

    def test_lineage_recorded(self) -> None:
        asset = DataAsset(
            asset_id="signal:SH.600519:K_DAY:scan",
            asset_type=AssetType.SIGNAL,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)
        records = self.lineage.get_lineage("signal:SH.600519:K_DAY:scan")
        assert len(records) == 1
        record = records[0]
        assert record.source_type.value == "computed"
        # 上游 = 因子 + K 线
        assert len(record.upstream_assets) == 2
        upstream_ids = [uid for uid, _ in record.upstream_assets]
        assert "factor:SH.600519:K_DAY" in upstream_ids
        assert "kline:SH.600519:K_DAY" in upstream_ids

    def test_version_assigned(self) -> None:
        asset = DataAsset(
            asset_id="signal:SH.600519:K_DAY:score",
            asset_type=AssetType.SIGNAL,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)
        versions = self.versioning.list_versions("signal:SH.600519:K_DAY:score")
        assert len(versions) == 1
        assert versions[0].version == 1

    def test_progress_tracking(self) -> None:
        asset_id = "signal:SH.600519:K_DAY:scan"
        asset = DataAsset(
            asset_id=asset_id,
            asset_type=AssetType.SIGNAL,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)
        # 加载完成后进度应清空
        assert self.provider.get_progress(asset_id) == 0.0
