"""
策略注册中心
- 自动发现并注册所有策略
- 按名称创建策略实例
- 支持参数化实例化
"""
import importlib
import logging
import os
import pkgutil
from typing import Dict, List, Optional, Type

from strategies.base import BaseStrategy

logger = logging.getLogger(__name__)


class StrategyRegistry:
    """策略注册中心 - 单例模式"""

    _instance = None
    _strategies: Dict[str, Type[BaseStrategy]] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._strategies = {}
        return cls._instance

    def register(self, strategy_cls: Type[BaseStrategy], force=False):
        """
        注册策略类

        用法:
            registry = StrategyRegistry()
            registry.register(MACrossStrategy)

        Args:
            strategy_cls: 策略类
            force: 是否强制覆盖已存在的策略
        """
        if not issubclass(strategy_cls, BaseStrategy):
            raise TypeError(f"{strategy_cls} 必须继承 BaseStrategy")

        name = strategy_cls.name
        if name in self._strategies:
            existing_cls = self._strategies[name]
            if existing_cls.__name__ == strategy_cls.__name__ and existing_cls.version == strategy_cls.version:
                return strategy_cls
            if not force:
                logger.warning(f"策略 '{name}' 已存在({existing_cls.__name__} v{existing_cls.version})，将被覆盖为 v{strategy_cls.version}")

        self._strategies[name] = strategy_cls
        logger.info(f"注册策略: {name} v{strategy_cls.version}")
        return strategy_cls

    def create(self, name: str, params: dict = None) -> BaseStrategy:
        """
        按名称创建策略实例

        Args:
            name: 策略名称
            params: 策略参数

        Returns:
            策略实例
        """
        cls = self._strategies.get(name)
        if cls is None:
            available = ", ".join(self._strategies.keys())
            raise ValueError(f"未知策略 '{name}'，可用策略: {available}")
        return cls(params)

    def list_all(self) -> List[dict]:
        """列出所有已注册策略"""
        result = []
        for name, cls in self._strategies.items():
            instance = cls()
            result.append(instance.describe())
        return result

    def get_class(self, name: str) -> Optional[Type[BaseStrategy]]:
        """获取策略类（不实例化）"""
        return self._strategies.get(name)

    def auto_discover(self):
        """
        自动发现 strategies 包下所有继承 BaseStrategy 的类并注册

        扫描规则：
        1. strategies/ 目录下所有 .py 文件
        2. 找到所有 BaseStrategy 子类
        3. 自动注册
        """
        package_dir = os.path.dirname(__file__)
        discovered = 0

        for _, module_name, _ in pkgutil.iter_modules([package_dir]):
            # 跳过基类、注册中心本身、优化器
            if module_name in ("base", "registry", "strategy_optimizer", "__init__"):
                continue

            try:
                module = importlib.import_module(f"strategies.{module_name}")
                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if (
                        isinstance(attr, type)
                        and issubclass(attr, BaseStrategy)
                        and attr is not BaseStrategy
                        and hasattr(attr, "name")
                        and attr.name != "base"
                    ):
                        self.register(attr)
                        discovered += 1
            except Exception as e:
                logger.warning(f"加载模块 strategies.{module_name} 失败: {e}")

        logger.info(f"自动发现完成，共注册 {discovered} 个策略")

    def __contains__(self, name: str) -> bool:
        return name in self._strategies

    def __len__(self) -> int:
        return len(self._strategies)

    def __repr__(self) -> str:
        names = list(self._strategies.keys())
        return f"StrategyRegistry({len(names)} strategies: {names})"


# 全局实例
registry = StrategyRegistry()
