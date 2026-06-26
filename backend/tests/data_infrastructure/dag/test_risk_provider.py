"""RiskProvider 测试。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
import pytest

from data_infrastructure.assets.base import AssetType, DataAsset
from data_infrastructure.dag.providers.risk_provider import RiskProvider
from data_infrastructure.lineage.tracker import LineageTrackerImpl
from data_infrastructure.quality.engine import QualityEngineImpl
from data_infrastructure.versioning.manager import VersionManagerImpl


class MockRiskService:
    """模拟风控应用服务。"""

    def evaluate_metrics(
        self,
        equity_curve: pd.Series,
        returns: Optional[pd.Series] = None,
    ) -> Dict[str, float]:
        return {
            "sharpe_ratio": 1.5,
            "sortino_ratio": 2.0,
            "calmar_ratio": 1.2,
            "max_drawdown": -0.15,
            "volatility": 0.12,
            "annual_return": 0.25,
        }

    def check_concentration(
        self,
        positions: Dict[str, float],
        sector_map: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        total = sum(positions.values()) or 1.0
        max_single = max(positions.values()) / total if positions else 0.0
        breach = max_single > 0.4
        return {
            "breach": breach,
            "reason": "单股集中度过高" if breach else "正常",
            "exposures": {"max_single": max_single},
        }

    def check_drawdown(self, equity_curve: pd.Series) -> Dict[str, Any]:
        return {
            "breach": False,
            "reason": "回撤正常",
            "max_drawdown": -0.08,
        }


class MockPortfolioService:
    """模拟持仓服务（用于 RiskProvider 获取持仓）。"""

    def get_portfolio_status(self) -> Dict[str, Any]:
        return {"total_value": 1_000_000.0, "cash": 800_000.0}

    def list_positions(self) -> List[Dict[str, Any]]:
        return [
            {"code": "SH.600519", "market_value": 150_000.0},
            {"code": "SZ.000001", "market_value": 50_000.0},
        ]


class TestRiskProvider:
    """RiskProvider 测试。"""

    @pytest.fixture(autouse=True)
    def setup_provider(self) -> None:
        self.risk_service = MockRiskService()
        self.portfolio_service = MockPortfolioService()
        self.quality = QualityEngineImpl()
        self.lineage = LineageTrackerImpl(db_path=":memory:")
        self.versioning = VersionManagerImpl()
        self.provider = RiskProvider(
            risk_service=self.risk_service,
            portfolio_service=self.portfolio_service,
            quality_engine=self.quality,
            lineage_tracker=self.lineage,
            version_manager=self.versioning,
        )

    def test_asset_type(self) -> None:
        assert self.provider.asset_type == AssetType.RISK

    def test_parse_asset_id(self) -> None:
        pid, op = RiskProvider._parse_asset_id("risk:default:metrics")
        assert pid == "default"
        assert op == "metrics"

    def test_parse_asset_id_concentration(self) -> None:
        pid, op = RiskProvider._parse_asset_id("risk:default:concentration")
        assert op == "concentration"

    def test_parse_asset_id_drawdown(self) -> None:
        pid, op = RiskProvider._parse_asset_id("risk:default:drawdown")
        assert op == "drawdown"

    def test_parse_asset_id_invalid(self) -> None:
        with pytest.raises(ValueError):
            RiskProvider._parse_asset_id("invalid")

    def test_load_metrics(self) -> None:
        asset = DataAsset(
            asset_id="risk:default:metrics",
            asset_type=AssetType.RISK,
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, dict)
        assert "sharpe_ratio" in result
        assert result["sharpe_ratio"] == 1.5

    def test_load_concentration(self) -> None:
        asset = DataAsset(
            asset_id="risk:default:concentration",
            asset_type=AssetType.RISK,
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, dict)
        assert "breach" in result
        assert "exposures" in result

    def test_load_drawdown(self) -> None:
        asset = DataAsset(
            asset_id="risk:default:drawdown",
            asset_type=AssetType.RISK,
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, dict)
        assert "breach" in result
        assert "max_drawdown" in result

    def test_lineage_recorded(self) -> None:
        asset = DataAsset(
            asset_id="risk:default:metrics",
            asset_type=AssetType.RISK,
        )
        self.provider.load_asset(asset)
        records = self.lineage.get_lineage("risk:default:metrics")
        assert len(records) == 1
        record = records[0]
        assert record.source_type.value == "computed"
        # 上游 = 持仓
        assert len(record.upstream_assets) >= 1
        upstream_ids = [uid for uid, _ in record.upstream_assets]
        assert any("position:default" in uid for uid in upstream_ids)

    def test_version_assigned(self) -> None:
        asset = DataAsset(
            asset_id="risk:default:concentration",
            asset_type=AssetType.RISK,
        )
        self.provider.load_asset(asset)
        versions = self.versioning.list_versions("risk:default:concentration")
        assert len(versions) == 1
        assert versions[0].version == 1

    def test_progress_tracking(self) -> None:
        asset_id = "risk:default:metrics"
        asset = DataAsset(asset_id=asset_id, asset_type=AssetType.RISK)
        self.provider.load_asset(asset)
        assert self.provider.get_progress(asset_id) == 0.0

    def test_no_portfolio_service(self) -> None:
        """无持仓服务时仍能评估 metrics（使用默认 equity_curve）。"""
        provider = RiskProvider(
            risk_service=self.risk_service,
            portfolio_service=None,
            lineage_tracker=self.lineage,
        )
        asset = DataAsset(
            asset_id="risk:test:metrics",
            asset_type=AssetType.RISK,
        )
        result = provider.load_asset(asset)
        assert isinstance(result, dict)
        assert "sharpe_ratio" in result
