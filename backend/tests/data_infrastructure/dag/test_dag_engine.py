"""DAG 引擎测试。"""
from __future__ import annotations

import time
from typing import Any

import pandas as pd
import pytest

from data_infrastructure.assets.base import (
    AssetStatus,
    AssetType,
    DataAsset,
    Priority,
    make_asset_id,
)
from data_infrastructure.dag.engine import DAGEngineImpl, DataProvider
from data_infrastructure.events.types import DataEventType
from event_bus.bus import event_bus


class MockKLineProvider:
    """模拟 K 线 Provider。"""

    @property
    def asset_type(self) -> AssetType:
        return AssetType.KLINE

    def __init__(self, delay: float = 0.0) -> None:
        self._delay = delay
        self._cancelled: set[str] = set()
        self._load_count = 0

    def load_asset(self, asset: DataAsset) -> pd.DataFrame:
        time.sleep(self._delay)
        if asset.asset_id in self._cancelled:
            raise RuntimeError("已取消")
        self._load_count += 1
        return pd.DataFrame(
            {
                "time_key": ["2026-01-01", "2026-01-02"],
                "open": [10.0, 11.0],
                "high": [12.0, 13.0],
                "low": [9.0, 10.0],
                "close": [11.0, 12.0],
                "volume": [1000, 2000],
            }
        )

    def get_progress(self, asset_id: str) -> float:
        return 0.0

    def cancel(self, asset_id: str) -> None:
        self._cancelled.add(asset_id)


class TestDAGEngine:
    """DAG 引擎测试。"""

    @pytest.fixture(autouse=True)
    def setup_engine(self) -> None:
        """每个测试用独立的引擎。"""
        self.provider = MockKLineProvider(delay=0.05)
        self.engine = DAGEngineImpl(num_workers=2)
        self.engine.register_provider(AssetType.KLINE, self.provider)
        self.engine.start()
        yield
        self.engine.shutdown()

    def test_register_and_submit(self) -> None:
        """注册资产并提交加载。"""
        asset_id = make_asset_id(AssetType.KLINE, "SH.600519", "K_DAY")
        asset = DataAsset(
            asset_id=asset_id,
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.engine.register_asset(asset)
        self.engine.submit(asset_id, Priority.P1)

        data = self.engine.get_asset(asset_id, timeout=5.0)
        assert data is not None
        assert len(data) == 2
        assert self.engine.get_asset_status(asset_id) == AssetStatus.READY

    def test_get_asset_triggers_load(self) -> None:
        """get_asset 自动触发加载。"""
        asset_id = make_asset_id(AssetType.KLINE, "SZ.000001", "K_DAY")
        asset = DataAsset(
            asset_id=asset_id,
            asset_type=AssetType.KLINE,
            symbol="SZ.000001",
            period="K_DAY",
        )
        self.engine.register_asset(asset)

        data = self.engine.get_asset(asset_id, timeout=5.0)
        assert data is not None
        assert self.provider._load_count == 1

    def test_invalidate(self) -> None:
        """失效传播。"""
        asset_id = make_asset_id(AssetType.KLINE, "SH.600519", "K_DAY")
        asset = DataAsset(
            asset_id=asset_id,
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.engine.register_asset(asset)
        self.engine.submit(asset_id, Priority.P1)
        self.engine.get_asset(asset_id, timeout=5.0)

        assert self.engine.get_asset_status(asset_id) == AssetStatus.READY

        # 失效
        count = self.engine.invalidate(asset_id)
        assert count == 1
        assert self.engine.get_asset_status(asset_id) == AssetStatus.STALE

    def test_boost_priority(self) -> None:
        """提升优先级。"""
        asset_id = make_asset_id(AssetType.KLINE, "SH.600519", "K_DAY")
        asset = DataAsset(
            asset_id=asset_id,
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.engine.register_asset(asset)
        self.engine.submit(asset_id, Priority.P3)
        assert self.engine.boost_priority(asset_id, Priority.P0) is True

    def test_cancel(self) -> None:
        """取消加载。"""
        asset_id = make_asset_id(AssetType.KLINE, "SH.600519", "K_DAY")
        asset = DataAsset(
            asset_id=asset_id,
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.engine.register_asset(asset)
        self.engine.submit(asset_id, Priority.P2)
        assert self.engine.cancel(asset_id) is True

    def test_asset_ready_event(self) -> None:
        """资产就绪事件发布。"""
        received: list = []
        event_bus.subscribe(
            DataEventType.ASSET_READY,
            lambda e: received.append(e.asset_id),
        )

        asset_id = make_asset_id(AssetType.KLINE, "SH.600519", "K_DAY")
        asset = DataAsset(
            asset_id=asset_id,
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.engine.register_asset(asset)
        self.engine.submit(asset_id, Priority.P1)
        self.engine.get_asset(asset_id, timeout=5.0)

        time.sleep(0.1)
        assert asset_id in received

        event_bus.unsubscribe_all(DataEventType.ASSET_READY)

    def test_error_handling(self) -> None:
        """加载错误处理。"""
        error_provider = MockKLineProvider()
        error_provider.cancel = lambda aid: None  # type: ignore

        class FailingProvider(MockKLineProvider):
            def load_asset(self, asset: DataAsset) -> pd.DataFrame:
                raise RuntimeError("模拟加载失败")

        self.engine.register_provider(AssetType.FACTOR, FailingProvider())
        asset_id = make_asset_id(AssetType.FACTOR, "SH.600519", "K_DAY")
        asset = DataAsset(
            asset_id=asset_id,
            asset_type=AssetType.FACTOR,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.engine.register_asset(asset)
        self.engine.submit(asset_id, Priority.P1)

        # 等待处理完成
        time.sleep(0.3)
        assert self.engine.get_asset_status(asset_id) == AssetStatus.ERROR
