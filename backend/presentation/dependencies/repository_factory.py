"""仓储工厂，统一管理 SQLite 仓储的创建与生命周期。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Type


@dataclass
class RepositoryConfig:
    """仓储配置：通过类路径 + 数据库文件名描述一个 SQLite 仓储。"""

    import_path: str
    """模块导入路径，例如 'infrastructure.strategy.repositories.SQLiteStrategyRepository'。"""

    db_name: str
    """数据库文件名，例如 'strategy.db'。"""

    repository_class: Optional[Type[Any]] = field(default=None, repr=False)
    """延迟导入后缓存的仓储类。"""


class RepositoryFactory:
    """仓储工厂。

    使用配置驱动的方式创建 SQLite 仓储实例，避免在代码中维护大量 if-elif 分支。
    新增仓储时只需注册新的 RepositoryConfig，无需修改工厂核心逻辑。
    """

    DEFAULT_CONFIGS: Dict[str, RepositoryConfig] = {
        "strategy": RepositoryConfig(
            import_path="infrastructure.strategy.repositories.SQLiteStrategyRepository",
            db_name="strategy.db",
        ),
        "backtest": RepositoryConfig(
            import_path="infrastructure.backtest.repositories.SQLiteBacktestRepository",
            db_name="backtests.db",
        ),
        "portfolio_order": RepositoryConfig(
            import_path="infrastructure.portfolio.repositories.SQLiteOrderRepository",
            db_name="portfolio.db",
        ),
        "portfolio_position": RepositoryConfig(
            import_path="infrastructure.portfolio.repositories.SQLitePositionRepository",
            db_name="portfolio.db",
        ),
        "portfolio_trade": RepositoryConfig(
            import_path="infrastructure.portfolio.repositories.SQLiteTradeRepository",
            db_name="portfolio.db",
        ),
        "portfolio_cash": RepositoryConfig(
            import_path="infrastructure.portfolio.repositories.SQLiteCashRepository",
            db_name="portfolio.db",
        ),
        "alert": RepositoryConfig(
            import_path="infrastructure.alert.repositories.SQLiteAlertRepository",
            db_name="alerts.db",
        ),
        "risk": RepositoryConfig(
            import_path="infrastructure.risk.repositories.SQLiteRiskProfileRepository",
            db_name="risk.db",
        ),
        "report": RepositoryConfig(
            import_path="infrastructure.report.repositories.SQLiteReportRepository",
            db_name="reports.db",
        ),
    }

    def __init__(self, data_dir: str) -> None:
        self.data_dir = data_dir
        self._configs: Dict[str, RepositoryConfig] = self.DEFAULT_CONFIGS.copy()
        self._instances: Dict[str, Any] = {}

    def register(self, name: str, config: RepositoryConfig) -> None:
        """动态注册新的仓储配置。"""
        self._configs[name] = config

    def _import_class(self, import_path: str) -> Type[Any]:
        """根据完整类路径动态导入类。"""
        module_path, class_name = import_path.rsplit(".", 1)
        module = __import__(module_path, fromlist=[class_name])
        return getattr(module, class_name)

    def create(self, name: str) -> Any:
        """创建或复用指定名称的 SQLite 仓储单例。"""
        if name not in self._configs:
            raise ValueError(f"Unknown repository: {name}")

        if name not in self._instances:
            config = self._configs[name]
            if config.repository_class is None:
                config.repository_class = self._import_class(config.import_path)

            db_path = os.path.join(self.data_dir, config.db_name)
            self._instances[name] = config.repository_class(db_path=db_path)

        return self._instances[name]

    def reset(self) -> None:
        """重置所有仓储实例（主要用于测试）。"""
        self._instances.clear()


_factory: Optional[RepositoryFactory] = None


def get_repository_factory() -> RepositoryFactory:
    """获取全局仓储工厂单例。"""
    global _factory
    if _factory is None:
        from .config import get_data_dir

        _factory = RepositoryFactory(data_dir=get_data_dir())
    return _factory


def get_sqlite_repository(name: str) -> Any:
    """获取指定领域的 SQLite 仓储单例。"""
    return get_repository_factory().create(name)
