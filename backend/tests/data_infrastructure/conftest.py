"""
data_infrastructure 测试公共 fixtures

提供数据基础设施层测试所需的通用 fixtures：
- tmp_data_dir: 临时数据目录
- sample_asset: 示例 DataAsset
- event_bus_instance: 复用现有 event_bus
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from data_infrastructure.assets.base import (
    AssetPriority,
    AssetStatus,
    AssetType,
    DataAsset,
)
from event_bus import event_bus as global_event_bus


@pytest.fixture
def tmp_data_dir() -> Path:
    """临时数据目录 fixture

    每个测试用例获得独立的临时目录，测试结束后自动清理。

    Returns:
        临时目录的 Path 对象
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_asset() -> DataAsset:
    """示例 DataAsset fixture

    返回一个典型的 K 线数据资产实例，用于测试。

    Returns:
        DataAsset 实例
    """
    return DataAsset(
        asset_id="kline:SH.600519:K_DAY",
        asset_type=AssetType.KLINE,
        symbol="SH.600519",
        period="K_DAY",
        depends_on=[],
        status=AssetStatus.READY,
        version=1,
        priority=AssetPriority.P1,
        progress=1.0,
    )


@pytest.fixture
def event_bus_instance():
    """event_bus 实例 fixture

    复用全局 event_bus 单例，测试结束后重置统计和订阅。

    Returns:
        EventBus 实例
    """
    # 记录初始状态
    initial_stats = global_event_bus.get_stats()

    yield global_event_bus

    # 清理：重置统计，清空所有订阅
    global_event_bus.reset_stats()
    global_event_bus.unsubscribe_all()
