"""BacktestProvider 测试。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import pytest

from data_infrastructure.assets.base import AssetType, DataAsset
from data_infrastructure.dag.providers.backtest_provider import BacktestProvider
from data_infrastructure.lineage.tracker import LineageTrackerImpl
from data_infrastructure.quality.engine import QualityEngineImpl
from data_infrastructure.versioning.manager import VersionManagerImpl


class MockBacktestService:
    """模拟回测应用服务。"""

    def run_backtest(self, req: Any) -> Dict[str, Any]:
        return {
            "strategy": req.strategy_name,
            "code": req.code,
            "kline_type": req.kline_type,
            "execution_mode": "T+1",
            "total_return": 0.15,
            "sharpe": 1.2,
            "max_drawdown": -0.08,
            "win_rate": 0.6,
            "total_trades": 20,
            "metrics": {"sharpe_ratio": 1.2, "max_drawdown": -0.08},
            "pnl_report": {"total_pnl": 150000.0},
            "benchmark": None,
        }

    def run_multi_strategy(
        self,
        df: pd.DataFrame,
        strategy_specs: List[Dict[str, Any]],
        code: str = "",
        kline_type: str = "K_DAY",
        initial_capital: float = 1_000_000,
        execution: Optional[str] = None,
    ) -> Dict[str, Any]:
        return {
            "code": code,
            "kline_type": kline_type,
            "results": [
                {
                    "strategy": spec["name"],
                    "total_return": 0.1 + i * 0.05,
                    "max_drawdown": -0.05 - i * 0.02,
                    "sharpe_ratio": 1.0 + i * 0.3,
                }
                for i, spec in enumerate(strategy_specs)
            ],
            "comparison": pd.DataFrame(),
            "best_strategy": strategy_specs[-1]["name"] if strategy_specs else None,
            "errors": [],
        }


class MockMarketDataRepo:
    """模拟市场数据仓储。"""

    def __init__(self) -> None:
        np.random.seed(42)
        n = 100
        close = 10.0 + np.cumsum(np.random.normal(0, 0.2, n))
        self._df = pd.DataFrame({
            "time_key": pd.date_range("2026-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
            "open": close - 0.1,
            "high": close + 0.3,
            "low": close - 0.3,
            "close": close,
            "volume": np.random.randint(1000, 5000, n).astype(float),
        })

    def get_kline(self, code: str, kline_type: str, adjust: str = "qfq") -> pd.DataFrame:
        return self._df.copy()


class MockBacktestRequest:
    """模拟 BacktestRequest（避免 import 实际类）。"""

    def __init__(self, df: pd.DataFrame, code: str, kline_type: str,
                 strategy_name: str, params: Optional[Dict] = None) -> None:
        self.df = df
        self.code = code
        self.kline_type = kline_type
        self.strategy_name = strategy_name
        self.params = params or {}


class TestBacktestProvider:
    """BacktestProvider 测试。"""

    @pytest.fixture(autouse=True)
    def setup_provider(self, monkeypatch) -> None:
        self.service = MockBacktestService()
        self.market = MockMarketDataRepo()
        self.quality = QualityEngineImpl()
        self.lineage = LineageTrackerImpl(db_path=":memory:")
        self.versioning = VersionManagerImpl()

        # Mock BacktestRequest to avoid importing the real one
        import applications.backtest.services as bt_module
        monkeypatch.setattr(bt_module, "BacktestRequest", MockBacktestRequest)

        self.provider = BacktestProvider(
            backtest_service=self.service,
            market_data_repo=self.market,
            quality_engine=self.quality,
            lineage_tracker=self.lineage,
            version_manager=self.versioning,
        )

    def test_asset_type(self) -> None:
        assert self.provider.asset_type == AssetType.BACKTEST

    def test_parse_asset_id(self) -> None:
        code, kt, strat = BacktestProvider._parse_asset_id(
            "backtest:SH.600519:K_DAY:ma_cross"
        )
        assert code == "SH.600519"
        assert kt == "K_DAY"
        assert strat == "ma_cross"

    def test_parse_asset_id_multi(self) -> None:
        code, kt, strat = BacktestProvider._parse_asset_id(
            "backtest:SH.600519:K_DAY:multi"
        )
        assert strat == "multi"

    def test_parse_asset_id_invalid(self) -> None:
        with pytest.raises(ValueError):
            BacktestProvider._parse_asset_id("invalid")

    def test_load_single_backtest(self) -> None:
        asset = DataAsset(
            asset_id="backtest:SH.600519:K_DAY:ma_cross",
            asset_type=AssetType.BACKTEST,
            symbol="SH.600519",
            period="K_DAY",
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, dict)
        assert result["strategy"] == "ma_cross"
        assert result["code"] == "SH.600519"
        assert "total_return" in result

    def test_load_multi_backtest(self) -> None:
        asset = DataAsset(
            asset_id="backtest:SH.600519:K_DAY:multi",
            asset_type=AssetType.BACKTEST,
            symbol="SH.600519",
            period="K_DAY",
            metadata={
                "strategy_specs": [
                    {"name": "ma_cross", "params": {}},
                    {"name": "rsi_reversal", "params": {}},
                ]
            },
        )
        result = self.provider.load_asset(asset)
        assert isinstance(result, dict)
        assert "results" in result
        assert len(result["results"]) == 2
        assert result["best_strategy"] == "rsi_reversal"

    def test_lineage_recorded(self) -> None:
        asset = DataAsset(
            asset_id="backtest:SH.600519:K_DAY:ma_cross",
            asset_type=AssetType.BACKTEST,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)
        records = self.lineage.get_lineage("backtest:SH.600519:K_DAY:ma_cross")
        assert len(records) == 1
        record = records[0]
        assert record.source_type.value == "computed"
        # 上游 = K 线 + 因子
        assert len(record.upstream_assets) == 2
        upstream_ids = [uid for uid, _ in record.upstream_assets]
        assert "kline:SH.600519:K_DAY" in upstream_ids
        assert "factor:SH.600519:K_DAY" in upstream_ids

    def test_version_assigned(self) -> None:
        asset = DataAsset(
            asset_id="backtest:SH.600519:K_DAY:ma_cross",
            asset_type=AssetType.BACKTEST,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)
        versions = self.versioning.list_versions("backtest:SH.600519:K_DAY:ma_cross")
        assert len(versions) == 1
        assert versions[0].version == 1

    def test_empty_kline_raises(self) -> None:
        """K 线为空时抛错。"""
        empty_market = MockMarketDataRepo()
        empty_market._df = pd.DataFrame()
        provider = BacktestProvider(
            backtest_service=self.service,
            market_data_repo=empty_market,
        )
        asset = DataAsset(
            asset_id="backtest:SH.600519:K_DAY:ma_cross",
            asset_type=AssetType.BACKTEST,
        )
        with pytest.raises(RuntimeError, match="K 线数据为空"):
            provider.load_asset(asset)

    def test_no_market_repo_raises(self) -> None:
        """未注入 market_data_repo 时抛错。"""
        provider = BacktestProvider(
            backtest_service=self.service,
            market_data_repo=None,
        )
        asset = DataAsset(
            asset_id="backtest:SH.600519:K_DAY:ma_cross",
            asset_type=AssetType.BACKTEST,
        )
        with pytest.raises(RuntimeError, match="未注入 market_data_repo"):
            provider.load_asset(asset)

    def test_progress_tracking(self) -> None:
        asset_id = "backtest:SH.600519:K_DAY:ma_cross"
        asset = DataAsset(
            asset_id=asset_id,
            asset_type=AssetType.BACKTEST,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)
        assert self.provider.get_progress(asset_id) == 0.0
