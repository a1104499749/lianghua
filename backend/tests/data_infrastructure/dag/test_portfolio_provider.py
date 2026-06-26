"""PortfolioProvider 测试。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import pytest

from data_infrastructure.assets.base import AssetType, DataAsset
from data_infrastructure.dag.providers.portfolio_provider import PortfolioProvider
from data_infrastructure.lineage.tracker import LineageTrackerImpl
from data_infrastructure.quality.engine import QualityEngineImpl
from data_infrastructure.versioning.manager import VersionManagerImpl


class MockPortfolioService:
    """模拟持仓应用服务。"""

    def __init__(self) -> None:
        self._positions = [
            {
                "code": "SH.600519",
                "name": "贵州茅台",
                "shares": 100,
                "available_shares": 100,
                "entry_price": 1800.0,
                "current_price": 1850.0,
                "market_value": 185000.0,
                "unrealized_pnl": 5000.0,
                "unrealized_pnl_pct": 2.78,
                "realized_pnl": 0.0,
                "side": "long",
            },
            {
                "code": "SZ.000001",
                "name": "平安银行",
                "shares": 1000,
                "available_shares": 1000,
                "entry_price": 12.0,
                "current_price": 11.5,
                "market_value": 11500.0,
                "unrealized_pnl": -500.0,
                "unrealized_pnl_pct": -4.17,
                "realized_pnl": 0.0,
                "side": "long",
            },
        ]

    def get_portfolio_status(self, current_prices: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
        return {
            "cash": 800000.0,
            "total_value": 996500.0,
            "position_value": 196500.0,
            "position_count": 2,
        }

    def list_positions(self, current_prices: Optional[Dict[str, float]] = None) -> List[Dict[str, Any]]:
        return list(self._positions)

    def list_orders(
        self,
        code: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        return [
            {
                "order_id": "ORD001",
                "code": "SH.600519",
                "side": "buy",
                "order_type": "limit",
                "shares": 100,
                "filled_shares": 100,
                "price": 1800.0,
                "avg_filled_price": 1800.0,
                "status": "filled",
                "created_at": "2026-06-24",
            }
        ]

    def list_trades(
        self,
        code: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        return [
            {
                "trade_id": "TRD001",
                "order_id": "ORD001",
                "code": "SH.600519",
                "side": "buy",
                "price": 1800.0,
                "shares": 100,
                "timestamp": "2026-06-24",
                "commission": 5.0,
                "stamp_tax": 0.0,
                "transfer_fee": 0.1,
                "cash_flow": -180005.1,
            }
        ]


class TestPortfolioProvider:
    """PortfolioProvider 测试。"""

    @pytest.fixture(autouse=True)
    def setup_provider(self) -> None:
        self.service = MockPortfolioService()
        self.quality = QualityEngineImpl()
        self.lineage = LineageTrackerImpl(db_path=":memory:")
        self.versioning = VersionManagerImpl()
        self.provider = PortfolioProvider(
            portfolio_service=self.service,
            quality_engine=self.quality,
            lineage_tracker=self.lineage,
            version_manager=self.versioning,
        )

    def test_asset_type(self) -> None:
        assert self.provider.asset_type == AssetType.POSITION

    def test_parse_asset_id_positions(self) -> None:
        pid, op, code = PortfolioProvider._parse_asset_id("position:default")
        assert pid == "default"
        assert op == "positions"
        assert code is None

    def test_parse_asset_id_status(self) -> None:
        pid, op, code = PortfolioProvider._parse_asset_id("position:default:status")
        assert op == "status"
        assert code is None

    def test_parse_asset_id_single(self) -> None:
        pid, op, code = PortfolioProvider._parse_asset_id("position:default:SH.600519")
        assert op == "single"
        assert code == "SH.600519"

    def test_parse_asset_id_orders(self) -> None:
        pid, op, code = PortfolioProvider._parse_asset_id("position:default:orders")
        assert op == "orders"

    def test_parse_asset_id_trades(self) -> None:
        pid, op, code = PortfolioProvider._parse_asset_id("position:default:trades")
        assert op == "trades"

    def test_parse_asset_id_invalid(self) -> None:
        with pytest.raises(ValueError):
            PortfolioProvider._parse_asset_id("invalid")

    def test_load_positions(self) -> None:
        asset = DataAsset(
            asset_id="position:default",
            asset_type=AssetType.POSITION,
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, list)
        assert len(result) == 2
        assert result[0]["code"] == "SH.600519"

    def test_load_status(self) -> None:
        asset = DataAsset(
            asset_id="position:default:status",
            asset_type=AssetType.POSITION,
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, dict)
        assert "cash" in result
        assert "total_value" in result

    def test_load_single_position(self) -> None:
        asset = DataAsset(
            asset_id="position:default:SH.600519",
            asset_type=AssetType.POSITION,
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, dict)
        assert result["code"] == "SH.600519"

    def test_load_single_position_not_found(self) -> None:
        asset = DataAsset(
            asset_id="position:default:SH.999999",
            asset_type=AssetType.POSITION,
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, dict)
        assert "error" in result

    def test_load_orders(self) -> None:
        asset = DataAsset(
            asset_id="position:default:orders",
            asset_type=AssetType.POSITION,
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["order_id"] == "ORD001"

    def test_load_trades(self) -> None:
        asset = DataAsset(
            asset_id="position:default:trades",
            asset_type=AssetType.POSITION,
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["trade_id"] == "TRD001"

    def test_lineage_recorded(self) -> None:
        asset = DataAsset(
            asset_id="position:default",
            asset_type=AssetType.POSITION,
        )
        self.provider.load_asset(asset)
        records = self.lineage.get_lineage("position:default")
        assert len(records) == 1
        record = records[0]
        # 持仓为 append-only 原始数据
        assert record.source_type.value == "raw_data"
        assert len(record.upstream_assets) == 0

    def test_version_assigned(self) -> None:
        asset = DataAsset(
            asset_id="position:default:status",
            asset_type=AssetType.POSITION,
        )
        self.provider.load_asset(asset)
        versions = self.versioning.list_versions("position:default:status")
        assert len(versions) == 1
        assert versions[0].version == 1

    def test_progress_tracking(self) -> None:
        asset_id = "position:default"
        asset = DataAsset(asset_id=asset_id, asset_type=AssetType.POSITION)
        self.provider.load_asset(asset)
        assert self.provider.get_progress(asset_id) == 0.0
