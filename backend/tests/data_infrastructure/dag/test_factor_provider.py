"""FactorProvider 测试。"""
from __future__ import annotations

import time
from typing import Any, List, Optional

import numpy as np
import pandas as pd
import pytest

from data_infrastructure.assets.base import (
    AssetStatus,
    AssetType,
    DataAsset,
    Priority,
    make_asset_id,
)
from data_infrastructure.dag.engine import DAGEngineImpl
from data_infrastructure.dag.providers.factor_provider import FactorProvider
from data_infrastructure.events.types import DataEventType
from data_infrastructure.lineage.tracker import LineageTrackerImpl
from data_infrastructure.quality.engine import QualityEngineImpl
from data_infrastructure.versioning.manager import VersionManagerImpl
from event_bus.bus import event_bus


class MockMarketDataRepo:
    """模拟市场数据仓储。"""

    def __init__(self, df: Optional[pd.DataFrame] = None) -> None:
        self._df = df if df is not None else self._make_default_df()

    @staticmethod
    def _make_default_df() -> pd.DataFrame:
        """生成 30 根 K 线的测试数据。"""
        np.random.seed(42)
        n = 30
        close = 10.0 + np.cumsum(np.random.normal(0, 0.2, n))
        return pd.DataFrame({
            "time_key": pd.date_range("2026-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
            "open": close - np.random.uniform(0, 0.1, n),
            "high": close + np.random.uniform(0.1, 0.3, n),
            "low": close - np.random.uniform(0.1, 0.3, n),
            "close": close,
            "volume": np.random.randint(1000, 5000, n).astype(float),
        })

    def get_kline(self, code: str, kline_type: str, adjust: str = "qfq") -> pd.DataFrame:
        return self._df.copy()


class MockFactorCalculator:
    """模拟因子计算器。"""

    def __init__(self) -> None:
        self._factors = ["momentum_5", "rsi_14", "volatility_5"]

    def list_factors(self) -> List[str]:
        return list(self._factors)

    def compute(self, factor_name: str, df: pd.DataFrame) -> pd.Series:
        if factor_name == "momentum_5":
            return df["close"].pct_change(5)
        if factor_name == "rsi_14":
            # 简化 RSI
            delta = df["close"].diff()
            gain = delta.where(delta > 0, 0).rolling(14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
            rs = gain / loss.replace(0, np.nan)
            return 100 - (100 / (1 + rs))
        if factor_name == "volatility_5":
            return df["close"].pct_change().rolling(5).std()
        raise KeyError(f"unknown factor: {factor_name}")

    def batch_compute(self, factor_names: List[str], df: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame(index=df.index)
        for name in factor_names:
            out[name] = self.compute(name, df)
        return out


class MockResultRepo:
    """模拟因子结果仓储。"""

    def __init__(self) -> None:
        self.saved: dict[str, pd.Series] = {}

    def save_results(self, code: str, kline_type: str, factor_name: str, series: pd.Series) -> int:
        key = f"{code}:{kline_type}:{factor_name}"
        self.saved[key] = series
        return len(series)


class TestFactorProvider:
    """FactorProvider 测试。"""

    @pytest.fixture(autouse=True)
    def setup_provider(self) -> None:
        """每个测试用独立的 Provider。"""
        self.market_repo = MockMarketDataRepo()
        self.calculator = MockFactorCalculator()
        self.result_repo = MockResultRepo()
        self.quality = QualityEngineImpl()
        self.lineage = LineageTrackerImpl(db_path=":memory:")
        self.versioning = VersionManagerImpl()

        self.provider = FactorProvider(
            market_data_repo=self.market_repo,
            factor_calculator=self.calculator,
            result_repo=self.result_repo,
            quality_engine=self.quality,
            lineage_tracker=self.lineage,
            version_manager=self.versioning,
        )

    def test_asset_type(self) -> None:
        """asset_type 正确。"""
        assert self.provider.asset_type == AssetType.FACTOR

    def test_parse_asset_id_single(self) -> None:
        """解析单因子 asset_id。"""
        code, kline_type, factor_name = FactorProvider._parse_asset_id(
            "factor:SH.600519:K_DAY:rsi_14"
        )
        assert code == "SH.600519"
        assert kline_type == "K_DAY"
        assert factor_name == "rsi_14"

    def test_parse_asset_id_all(self) -> None:
        """解析全部因子 asset_id。"""
        code, kline_type, factor_name = FactorProvider._parse_asset_id(
            "factor:SH.600519:K_DAY"
        )
        assert code == "SH.600519"
        assert kline_type == "K_DAY"
        assert factor_name is None

    def test_parse_asset_id_invalid(self) -> None:
        """无效 asset_id 抛错。"""
        with pytest.raises(ValueError):
            FactorProvider._parse_asset_id("invalid")

    def test_load_single_factor(self) -> None:
        """加载单因子。"""
        asset = DataAsset(
            asset_id="factor:SH.600519:K_DAY:momentum_5",
            asset_type=AssetType.FACTOR,
            symbol="SH.600519",
            period="K_DAY",
        )
        result = self.provider.load_asset(asset)

        assert isinstance(result, pd.Series)
        assert len(result) == 30
        # 持久化
        assert "SH.600519:K_DAY:momentum_5" in self.result_repo.saved

    def test_load_all_factors(self) -> None:
        """加载全部因子。"""
        asset = DataAsset(
            asset_id="factor:SH.600519:K_DAY",
            asset_type=AssetType.FACTOR,
            symbol="SH.600519",
            period="K_DAY",
        )
        result = self.provider.load_asset(asset)

        assert isinstance(result, pd.DataFrame)
        assert len(result) == 30
        assert "momentum_5" in result.columns
        assert "rsi_14" in result.columns

    def test_lineage_recorded(self) -> None:
        """血缘记录正确。"""
        asset = DataAsset(
            asset_id="factor:SH.600519:K_DAY:rsi_14",
            asset_type=AssetType.FACTOR,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)

        records = self.lineage.get_lineage("factor:SH.600519:K_DAY:rsi_14")
        assert len(records) == 1
        record = records[0]
        assert record.source_type.value == "computed"
        # 上游 = K 线资产
        assert len(record.upstream_assets) == 1
        upstream_id, _ = record.upstream_assets[0]
        assert upstream_id == "kline:SH.600519:K_DAY"
        # 处理步骤
        assert len(record.processing_steps) == 4
        step_names = [s.name for s in record.processing_steps]
        assert "fetch_kline" in step_names
        assert "compute_factor" in step_names
        assert "validate" in step_names
        assert "persist" in step_names

    def test_version_assigned(self) -> None:
        """版本号分配。"""
        asset = DataAsset(
            asset_id="factor:SH.600519:K_DAY:rsi_14",
            asset_type=AssetType.FACTOR,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)

        versions = self.versioning.list_versions("factor:SH.600519:K_DAY:rsi_14")
        assert len(versions) == 1
        assert versions[0].version == 1
        assert self.versioning.get_current_version("factor:SH.600519:K_DAY:rsi_14") == 1

    def test_quality_validated(self) -> None:
        """质量校验执行。"""
        asset = DataAsset(
            asset_id="factor:SH.600519:K_DAY:momentum_5",
            asset_type=AssetType.FACTOR,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)

        score = self.quality.get_quality_score("factor:SH.600519:K_DAY:momentum_5")
        assert score is not None
        assert score >= 0.0

    def test_compute_engine_detection(self) -> None:
        """计算引擎检测。"""
        assert FactorProvider._detect_compute_engine("rsi_14") == "talib"
        assert FactorProvider._detect_compute_engine("macd_signal") == "talib"
        assert FactorProvider._detect_compute_engine("ema5") == "talib"
        assert FactorProvider._detect_compute_engine("momentum_5") == "pandas"
        assert FactorProvider._detect_compute_engine("volatility_5") == "pandas"

    def test_empty_kline_raises(self) -> None:
        """K 线为空时抛错。"""
        empty_repo = MockMarketDataRepo(df=pd.DataFrame())
        provider = FactorProvider(
            market_data_repo=empty_repo,
            factor_calculator=self.calculator,
            result_repo=self.result_repo,
        )
        asset = DataAsset(
            asset_id="factor:SH.600519:K_DAY:rsi_14",
            asset_type=AssetType.FACTOR,
            symbol="SH.600519",
            period="K_DAY",
        )
        with pytest.raises(RuntimeError, match="K 线数据为空"):
            provider.load_asset(asset)

    def test_progress_tracking(self) -> None:
        """进度跟踪。"""
        asset_id = "factor:SH.600519:K_DAY:rsi_14"
        asset = DataAsset(
            asset_id=asset_id,
            asset_type=AssetType.FACTOR,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)
        # 加载完成后进度应清空
        assert self.provider.get_progress(asset_id) == 0.0
