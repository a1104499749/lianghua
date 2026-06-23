"""
FastAPI 依赖注入统一入口（v3.0 重构版）

集中实例化 application services / domain services，供各 router 用 Depends 注入。
内部实现已从单一文件拆分为 presentation/dependencies/ 下的多个模块，
本文件仅作为对外暴露的统一入口，保持向后兼容。
"""
from __future__ import annotations

import os
import sys

# 把 backend/ 加入 sys.path，使 `from applications.xxx import yyy` 可用
_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

# ---------- 初始化依赖注册表 ----------
from presentation.dependencies.config import (
    ensure_initialized,
    initialize_dependencies,
    reset_dependencies,
)

ensure_initialized()

# ---------- 重新导出基础设施依赖 ----------
from presentation.dependencies.service_providers import (
    get_futu_client,
    get_market_data_repository,
    get_prefetch_task_repository,
    get_dag_engine,
    get_dag_kline_repo,
)

# ---------- 重新导出应用服务依赖 ----------
from presentation.dependencies.service_providers import (
    get_factor_app_service,
    get_factor_async_service,
    get_market_data_app_service,
    get_unified_kline_service,
    get_strategy_app_service,
    get_backtest_app_service,
    get_portfolio_app_service,
    get_alert_app_service,
    get_signal_notifier,
    get_report_app_service,
    get_risk_app_service,
    get_signal_app_service,
    get_statement_import_service,
    get_kline_marker_app_service,
    get_tiered_prefetch_service,
    get_realtime_subscriber,
    get_realtime_subscription_service,
    get_subscription_reload_service,
)

# ---------- 重新导出仓储工厂 ----------
from presentation.dependencies.repository_factory import get_sqlite_repository

# ---------- 重新导出工具函数 ----------
from presentation.dependencies.utils import to_json_safe, health_snapshot


def reset_singletons() -> None:
    """重置所有单例（用于测试）。

    重构后由 reset_dependencies() 统一处理注册表与仓储工厂的状态清理。
    为保持向后兼容，保留此函数名。
    """
    reset_dependencies()


__all__ = [
    # 初始化与重置
    "initialize_dependencies",
    "reset_dependencies",
    "reset_singletons",
    # 基础设施
    "get_futu_client",
    "get_market_data_repository",
    "get_prefetch_task_repository",
    "get_sqlite_repository",
    "get_dag_engine",
    "get_dag_kline_repo",
    # 应用服务
    "get_factor_app_service",
    "get_factor_async_service",
    "get_market_data_app_service",
    "get_unified_kline_service",
    "get_strategy_app_service",
    "get_backtest_app_service",
    "get_portfolio_app_service",
    "get_alert_app_service",
    "get_signal_notifier",
    "get_report_app_service",
    "get_risk_app_service",
    "get_signal_app_service",
    "get_statement_import_service",
    "get_kline_marker_app_service",
    "get_tiered_prefetch_service",
    "get_realtime_subscriber",
    "get_realtime_subscription_service",
    "get_subscription_reload_service",
    # 工具函数
    "to_json_safe",
    "health_snapshot",
]
