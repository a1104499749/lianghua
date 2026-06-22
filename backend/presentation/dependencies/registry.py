"""依赖注册表，统一管理依赖的创建和生命周期。"""
from __future__ import annotations

import threading
from typing import Any, Callable, Dict, Optional, TypeVar

T = TypeVar("T")


class DependencyRegistry:
    """统一依赖注册表。

    集中管理所有依赖提供者的注册与单例获取，避免在多处维护分散的全局变量。
    通过显式注册 + 延迟创建的方式实现依赖注入，支持测试环境下的 reset。
    """

    def __init__(self) -> None:
        self._providers: Dict[str, Callable[[], Any]] = {}
        self._singletons: Dict[str, Any] = {}
        self._lock = threading.Lock()

    def register(self, name: str, provider: Callable[[], T]) -> None:
        """注册依赖提供者。

        Args:
            name: 依赖名称，需全局唯一。
            provider: 无参工厂函数，用于创建依赖实例。
        """
        self._providers[name] = provider

    def get_singleton(self, name: str) -> T:
        """获取单例依赖（线程安全）。

        Args:
            name: 已注册的依赖名称。

        Raises:
            ValueError: 依赖未注册时抛出。
        """
        if name not in self._singletons:
            if name not in self._providers:
                raise ValueError(f"Dependency provider not registered: {name}")
            with self._lock:
                # 双重检查，避免并发场景重复创建
                if name not in self._singletons:
                    self._singletons[name] = self._providers[name]()
        return self._singletons[name]

    def reset(self) -> None:
        """重置所有单例实例（主要用于测试）。"""
        self._singletons.clear()


_registry: Optional[DependencyRegistry] = None


def get_registry() -> DependencyRegistry:
    """获取全局依赖注册表单例。"""
    global _registry
    if _registry is None:
        _registry = DependencyRegistry()
    return _registry
