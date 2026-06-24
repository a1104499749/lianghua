"""数据资产定义。"""
from __future__ import annotations

from data_infrastructure.assets.base import (
    AssetStatus,
    AssetType,
    DataAsset,
    Priority,
    make_asset_id,
)

__all__ = [
    "AssetStatus",
    "AssetType",
    "DataAsset",
    "Priority",
    "make_asset_id",
]
