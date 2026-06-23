"""
Provider 注册表（Phase 1）

维护资产类型到 DataProvider 实例的映射，DAG 引擎通过注册表
查找对应资产类型的加载器。
"""
from __future__ import annotations

import threading
from typing import Dict, Optional

from data_infrastructure.dag.providers.base import DataProvider


class ProviderRegistry:
    """Provider 注册表：资产类型 → Provider 实例

    线程安全的注册表，支持注册、查询、删除 Provider。

    用法示例::

        registry = ProviderRegistry()
        registry.register("kline", KLineProvider())
        registry.register("factor", FactorProvider())

        provider = registry.get("kline")
        if provider:
            data = provider.load_asset(asset_id)
    """

    def __init__(self) -> None:
        """初始化注册表"""
        self._providers: Dict[str, DataProvider] = {}
        self._lock = threading.Lock()

    def register(self, asset_type: str, provider: DataProvider) -> None:
        """注册资产类型对应的 Provider

        若该资产类型已注册，则覆盖旧的 Provider。

        Args:
            asset_type: 资产类型字符串（如 "kline", "factor"）
            provider: DataProvider 实例
        """
        with self._lock:
            self._providers[asset_type] = provider

    def get(self, asset_type: str) -> Optional[DataProvider]:
        """获取资产类型对应的 Provider

        Args:
            asset_type: 资产类型字符串

        Returns:
            DataProvider 实例，未注册则返回 None
        """
        with self._lock:
            return self._providers.get(asset_type)

    def has(self, asset_type: str) -> bool:
        """检查资产类型是否已注册 Provider

        Args:
            asset_type: 资产类型字符串

        Returns:
            是否已注册
        """
        with self._lock:
            return asset_type in self._providers

    def unregister(self, asset_type: str) -> bool:
        """取消注册某资产类型的 Provider

        Args:
            asset_type: 资产类型字符串

        Returns:
            是否成功取消（即该类型之前已注册）
        """
        with self._lock:
            return self._providers.pop(asset_type, None) is not None

    def clear(self) -> None:
        """清空所有注册的 Provider"""
        with self._lock:
            self._providers.clear()

    def __len__(self) -> int:
        """返回已注册的 Provider 数量"""
        with self._lock:
            return len(self._providers)
