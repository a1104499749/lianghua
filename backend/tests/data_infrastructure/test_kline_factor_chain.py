"""K 线→因子依赖链集成测试。

验证 Phase 2 核心目标：
1. DAG 引擎自动管理 K 线→因子依赖
2. 请求因子时自动触发 K 线加载
3. K 线失效后因子自动标记 STALE
4. 血缘追踪完整记录上下游关系
5. 版本管理正确分配版本号
"""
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
from data_infrastructure.container import (
    DataInfrastructureContainer,
    reset_data_infrastructure,
)
from data_infrastructure.dag.providers.factor_provider import FactorProvider
from data_infrastructure.dag.providers.kline_provider import KLineProvider
from data_infrastructure.events.types import DataEventType
from event_bus.bus import event_bus


class MockMarketDataRepo:
    """模拟市场数据仓储（带缓存计数）。"""

    def __init__(self) -> None:
        self._df = self._make_df()
        self.fetch_count = 0

    @staticmethod
    def _make_df() -> pd.DataFrame:
        np.random.seed(42)
        n = 30
        close = 10.0 + np.cumsum(np.random.normal(0, 0.2, n))
        return pd.DataFrame({
            "time_key": pd.date_range("2026-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
            "open": close - 0.1,
            "high": close + 0.2,
            "low": close - 0.2,
            "close": close,
            "volume": np.random.randint(1000, 5000, n).astype(float),
        })

    def get_kline(self, code: str, kline_type: str, adjust: str = "qfq") -> pd.DataFrame:
        self.fetch_count += 1
        return self._df.copy()


class MockFactorCalculator:
    """模拟因子计算器。"""

    def list_factors(self) -> List[str]:
        return ["momentum_5", "rsi_14", "volatility_5"]

    def compute(self, factor_name: str, df: pd.DataFrame) -> pd.Series:
        if factor_name == "momentum_5":
            return df["close"].pct_change(5)
        if factor_name == "rsi_14":
            delta = df["close"].diff()
            gain = delta.where(delta > 0, 0).rolling(14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
            rs = gain / loss.replace(0, np.nan)
            return 100 - (100 / (1 + rs))
        if factor_name == "volatility_5":
            return df["close"].pct_change().rolling(5).std()
        raise KeyError(f"unknown: {factor_name}")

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


class TestKLineFactorChain:
    """K 线→因子依赖链集成测试。"""

    @pytest.fixture(autouse=True)
    def setup_container(self) -> None:
        """每个测试用独立的容器。"""
        reset_data_infrastructure()
        self.market_repo = MockMarketDataRepo()
        self.calculator = MockFactorCalculator()
        self.result_repo = MockResultRepo()

        self.container = DataInfrastructureContainer()
        self.container.initialize(
            market_data_repo=self.market_repo,
            factor_calculator=self.calculator,
            factor_result_repo=self.result_repo,
            num_workers=2,
        )
        yield
        self.container.shutdown()
        reset_data_infrastructure()

    def test_factor_triggers_kline_load(self) -> None:
        """请求因子时自动触发 K 线加载。"""
        result = self.container.get_factor(
            code="SH.600519",
            kline_type="K_DAY",
            factor_name="momentum_5",
            timeout=10.0,
        )

        assert result is not None
        assert isinstance(result, pd.Series)
        assert len(result) == 30
        # K 线被加载过
        assert self.market_repo.fetch_count >= 1

    def test_kline_ready_before_factor(self) -> None:
        """K 线在因子计算前已就绪。"""
        kline_id = make_asset_id(AssetType.KLINE, "SH.600519", "K_DAY")
        factor_id = make_asset_id(AssetType.FACTOR, "SH.600519", "K_DAY", "rsi_14")

        # 同时提交 K 线和因子
        kline_asset = DataAsset(
            asset_id=kline_id,
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        factor_asset = DataAsset(
            asset_id=factor_id,
            asset_type=AssetType.FACTOR,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.container.dag.register_asset(kline_asset)
        self.container.dag.register_asset(factor_asset)

        # 提交因子（DAG 自动先加载 K 线）
        self.container.dag.submit(factor_id, Priority.P1)
        result = self.container.dag.get_asset(factor_id, timeout=10.0)

        assert result is not None
        # K 线也应就绪
        assert self.container.dag.get_asset_status(kline_id) == AssetStatus.READY

    def test_invalidate_kline_stales_factor(self) -> None:
        """K 线失效后因子自动标记 STALE。"""
        kline_id = make_asset_id(AssetType.KLINE, "SH.600519", "K_DAY")
        factor_id = make_asset_id(AssetType.FACTOR, "SH.600519", "K_DAY", "rsi_14")

        # 先加载因子（含 K 线）
        self.container.get_factor(
            code="SH.600519",
            kline_type="K_DAY",
            factor_name="rsi_14",
            timeout=10.0,
        )

        assert self.container.dag.get_asset_status(factor_id) == AssetStatus.READY

        # 失效 K 线
        stale_count = self.container.dag.invalidate(kline_id)
        # K 线 + 因子都被标记 STALE
        assert stale_count >= 2
        assert self.container.dag.get_asset_status(kline_id) == AssetStatus.STALE
        assert self.container.dag.get_asset_status(factor_id) == AssetStatus.STALE

    def test_lineage_chain_complete(self) -> None:
        """血缘链路完整：因子 → K 线。"""
        factor_id = make_asset_id(AssetType.FACTOR, "SH.600519", "K_DAY", "momentum_5")

        self.container.get_factor(
            code="SH.600519",
            kline_type="K_DAY",
            factor_name="momentum_5",
            timeout=10.0,
        )

        # 查询因子血缘
        factor_lineage = self.container.lineage.get_lineage(factor_id)
        assert len(factor_lineage) >= 1

        record = factor_lineage[0]
        assert record.source_type.value == "computed"
        assert len(record.upstream_assets) == 1
        upstream_id, _ = record.upstream_assets[0]
        assert upstream_id == make_asset_id(AssetType.KLINE, "SH.600519", "K_DAY")

    def test_lineage_impact_analysis(self) -> None:
        """影响分析：K 线变化影响哪些因子。"""
        kline_id = make_asset_id(AssetType.KLINE, "SH.600519", "K_DAY")
        factor_id = make_asset_id(AssetType.FACTOR, "SH.600519", "K_DAY", "rsi_14")

        self.container.get_factor(
            code="SH.600519",
            kline_type="K_DAY",
            factor_name="rsi_14",
            timeout=10.0,
        )

        # 影响分析
        impacted = self.container.lineage.get_downstream_impact(kline_id)
        assert factor_id in impacted

    def test_version_management(self) -> None:
        """版本管理：因子计算分配版本号。"""
        factor_id = make_asset_id(AssetType.FACTOR, "SH.600519", "K_DAY", "rsi_14")

        self.container.get_factor(
            code="SH.600519",
            kline_type="K_DAY",
            factor_name="rsi_14",
            timeout=10.0,
        )

        versions = self.container.versioning.list_versions(factor_id)
        assert len(versions) >= 1
        assert versions[0].version >= 1

    def test_factor_persisted(self) -> None:
        """因子结果持久化。"""
        self.container.get_factor(
            code="SH.600519",
            kline_type="K_DAY",
            factor_name="momentum_5",
            timeout=10.0,
        )

        key = "SH.600519:K_DAY:momentum_5"
        assert key in self.result_repo.saved
        assert len(self.result_repo.saved[key]) == 30

    def test_all_factors_mode(self) -> None:
        """全部因子模式。"""
        result = self.container.get_factor(
            code="SH.600519",
            kline_type="K_DAY",
            factor_name=None,  # 全部因子
            timeout=15.0,
        )

        assert result is not None
        assert isinstance(result, pd.DataFrame)
        assert "momentum_5" in result.columns
        assert "rsi_14" in result.columns
        assert "volatility_5" in result.columns

    def test_asset_ready_event(self) -> None:
        """资产就绪事件发布。"""
        received: list[str] = []
        event_bus.subscribe(
            DataEventType.ASSET_READY,
            lambda e: received.append(e.asset_id),
        )

        factor_id = make_asset_id(AssetType.FACTOR, "SH.600519", "K_DAY", "rsi_14")
        self.container.get_factor(
            code="SH.600519",
            kline_type="K_DAY",
            factor_name="rsi_14",
            timeout=10.0,
        )

        time.sleep(0.2)
        # K 线和因子都应发布就绪事件
        kline_id = make_asset_id(AssetType.KLINE, "SH.600519", "K_DAY")
        assert kline_id in received
        assert factor_id in received

        event_bus.unsubscribe_all(DataEventType.ASSET_READY)
