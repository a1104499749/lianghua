"""
策略注册表（v2.7 DDD domains/strategy/registry.py）

v2 plan §2.3 ADR-004: 策略自注册中心。
策略实现位于 `domains/strategy/strategies/` 包内（与领域上下文共址），
DDD 注册表通过 auto_discover 自动发现并注册。
"""
from __future__ import annotations

import importlib
import inspect
import pkgutil
from typing import Any, Callable, Dict, List, Optional, Type


class StrategyRegistry:
    """策略注册中心（单例）"""

    def __init__(self):
        self._strategies: Dict[str, Type] = {}
        self._discovered = False

    def register(self, name: str):
        """装饰器：注册策略类（推荐用法）"""
        def decorator(cls: Type) -> Type:
            self._strategies[name] = cls
            return cls
        return decorator

    def register_class(self, cls: Type, name: Optional[str] = None) -> Type:
        """直接注册策略类

        Args:
            cls: 策略类
            name: 注册名（None 时使用 cls.name）

        Returns:
            注册的类
        """
        key = name or getattr(cls, "name", cls.__name__)
        self._strategies[key] = cls
        return cls

    def create(self, name: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """创建策略实例

        兼容两种签名：
        1. ``__init__(self, params: dict = None)`` — BaseStrategy 约定
        2. ``__init__(self, **kwargs)`` — 显式 kwargs 形式
        """
        if not self._discovered:
            self.auto_discover()
        cls = self._strategies.get(name)
        if cls is None:
            raise KeyError(f"unknown strategy: {name}")
        try:
            return cls(**(params or {}))
        except TypeError:
            return cls(params or {})

    def list_strategies(self) -> List[str]:
        if not self._discovered:
            self.auto_discover()
        return sorted(self._strategies.keys())

    def has(self, name: str) -> bool:
        if not self._discovered:
            self.auto_discover()
        return name in self._strategies

    def __len__(self) -> int:
        if not self._discovered:
            self.auto_discover()
        return len(self._strategies)

    def __contains__(self, name: str) -> bool:
        return self.has(name)

    def auto_discover(self, package: str = "backend.domains.strategy.strategies") -> int:
        """从 ``backend.domains.strategy.strategies`` 包自动发现并注册策略类

        优先使用 ``cls.name`` 属性作为注册 key（与 BaseStrategy 子类约定一致），
        回退到类名转换（去除 Strategy 后缀转 snake_case）。
        """
        if self._discovered:
            return len(self._strategies)
        before = len(self._strategies)
        try:
            pkg = importlib.import_module(package)
            for _, mod_name, _ in pkgutil.walk_packages(pkg.__path__, prefix=f"{package}."):
                # 跳过 base 类所在的模块
                if mod_name.endswith(".base") or mod_name.endswith(".__init__"):
                    continue
                try:
                    mod = importlib.import_module(mod_name)
                except Exception:
                    continue
                for attr_name in dir(mod):
                    cls = getattr(mod, attr_name, None)
                    if not inspect.isclass(cls):
                        continue
                    if cls.__name__ in ("BaseStrategy", "Strategy"):
                        continue
                    # BaseStrategy 只强制要求 generate_signals；backtest 由回测引擎提供
                    if not hasattr(cls, "generate_signals"):
                        continue
                    # 优先用 cls.name
                    if hasattr(cls, "name") and isinstance(getattr(cls, "name", None), str):
                        key = cls.name
                    else:
                        raw = cls.__name__.replace("Strategy", "")
                        import re
                        key = re.sub(r"(?<!^)(?=[A-Z])", "_", raw).lower()
                        if not key:
                            key = cls.__name__.lower()
                    if key not in self._strategies:
                        self._strategies[key] = cls
            self._discovered = True
        except ImportError:
            pass
        return len(self._strategies) - before

    def reset(self) -> None:
        """重置注册表（仅测试用）"""
        self._strategies.clear()
        self._discovered = False


# 全局单例
registry = StrategyRegistry()
