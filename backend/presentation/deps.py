"""
FastAPI 依赖注入工厂（v2.7 DDD presentation/deps.py）

集中实例化 application services / domain services，供各 router 用 Depends 注入。
避免在每个 router 内重复 set_xxx_deps() 样板。
"""
from __future__ import annotations

import os
import sys
from functools import lru_cache
from typing import Any, Optional

# 把 backend/ 加入 sys.path，使 `from applications.xxx import yyy` 可用
_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

# ---------- 导入基础设施 ----------
from infrastructure.market_data.repositories import (
    SQLiteMarketDataRepository,
    InMemoryMarketDataRepository,
)
from infrastructure.market_data.futu_client import FutuClient
from infrastructure.market_data.futu_repository import FutuMarketDataRepository


# ---------- FutuClient 单例（生命周期与进程同）----------

_futu_client_singleton: Optional[FutuClient] = None


def get_futu_client() -> FutuClient:
    """获取 FutuClient 单例（从 config 读取 host/port）"""
    global _futu_client_singleton
    if _futu_client_singleton is None:
        # 从 config 读取（兼容 settings.py 与 kline.py）
        try:
            from config.settings import settings
            host = getattr(settings, "FUTU_HOST", "127.0.0.1")
            port = getattr(settings, "FUTU_PORT", 11111)
        except Exception:
            host = "127.0.0.1"
            port = 11111
        _futu_client_singleton = FutuClient(host=host, port=port)
    return _futu_client_singleton


# ---------- 仓储单例（生命周期与进程同）----------

_repo_singleton: Optional[FutuMarketDataRepository] = None


def get_market_data_repository() -> FutuMarketDataRepository:
    """获取市场数据仓储（FutuMarketDataRepository 单例，含 SQLite 缓存 + futu-api 回源）"""
    global _repo_singleton
    if _repo_singleton is None:
        # 默认数据库路径
        db_path = os.path.join(_PROJECT_ROOT, "data", "quant_cache.db")
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        cache_repo = SQLiteMarketDataRepository(db_path=db_path)
        _repo_singleton = FutuMarketDataRepository(
            futu_client=get_futu_client(),
            cache_repo=cache_repo,
            auto_fetch_on_cache_miss=True,
        )
    return _repo_singleton


# ---------- Application Service 单例（懒加载）----------

_app_services: dict[str, Any] = {}


def get_factor_app_service():
    """因子应用服务"""
    if "factor" not in _app_services:
        from applications.factor.services import FactorApplicationService
        _app_services["factor"] = FactorApplicationService()
    return _app_services["factor"]


def get_market_data_app_service():
    """市场数据应用服务（带仓储注入）"""
    if "market_data" not in _app_services:
        from applications.market_data.services import MarketDataApplicationService
        _app_services["market_data"] = MarketDataApplicationService(
            repository=get_market_data_repository(),
        )
    return _app_services["market_data"]


def get_strategy_app_service():
    """策略应用服务"""
    if "strategy" not in _app_services:
        from applications.strategy.services import StrategyApplicationService
        _app_services["strategy"] = StrategyApplicationService()
    return _app_services["strategy"]


def get_backtest_app_service():
    """回测应用服务"""
    if "backtest" not in _app_services:
        from applications.backtest.services import BacktestApplicationService
        _app_services["backtest"] = BacktestApplicationService()
    return _app_services["backtest"]


def get_portfolio_app_service():
    """组合（模拟交易）应用服务"""
    if "portfolio" not in _app_services:
        from applications.portfolio.services import PortfolioApplicationService
        _app_services["portfolio"] = PortfolioApplicationService()
    return _app_services["portfolio"]


def get_alert_app_service():
    """告警应用服务"""
    if "alert" not in _app_services:
        from applications.alert.services import AlertApplicationService
        _app_services["alert"] = AlertApplicationService(
            repository=get_market_data_repository(),
        )
    return _app_services["alert"]


def get_report_app_service():
    """报告应用服务"""
    if "report" not in _app_services:
        from applications.report.services import ReportApplicationService
        _app_services["report"] = ReportApplicationService()
    return _app_services["report"]


def get_risk_app_service():
    """风控应用服务"""
    if "risk" not in _app_services:
        from applications.risk.services import RiskApplicationService
        _app_services["risk"] = RiskApplicationService()
    return _app_services["risk"]


# ---------- 工具：JSON 转换 ----------

def to_json_safe(obj: Any) -> Any:
    """递归转换 numpy/pandas 类型为 JSON 可序列化类型"""
    try:
        import numpy as np
    except ImportError:
        np = None
    try:
        import pandas as pd
    except ImportError:
        pd = None
    from datetime import datetime

    if np is not None and isinstance(obj, np.ndarray):
        return obj.tolist()
    if np is not None and isinstance(obj, np.bool_):
        return bool(obj)
    if np is not None and isinstance(obj, np.integer):
        return int(obj)
    if np is not None and isinstance(obj, np.floating):
        return float(obj)
    if pd is not None and isinstance(obj, pd.Timestamp):
        return str(obj)
    if pd is not None and isinstance(obj, pd.Series):
        return to_json_safe(obj.to_dict())
    if pd is not None and isinstance(obj, pd.DataFrame):
        return to_json_safe(obj.to_dict(orient="records"))
    if isinstance(obj, dict):
        return {k: to_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_json_safe(i) for i in obj]
    if isinstance(obj, datetime):
        return obj.isoformat()
    if pd is not None:
        try:
            if pd.isna(obj):
                return None
        except (TypeError, ValueError):
            pass
    return obj


# ---------- 健康探针 ----------

def health_snapshot() -> dict:
    """健康检查快照（供 /health 端点）"""
    repo = get_market_data_repository()
    # FutuMarketDataRepository 包装了 cache_repo，db_path 在 cache_repo 上
    db_path = getattr(repo, "db_path", None) or getattr(getattr(repo, "cache_repo", None), "db_path", "unknown")
    return {
        "framework": "FastAPI + DDD",
        "repo_db_path": db_path,
        "repo_ready": True,
        "futu_available": repo.is_futu_available() if hasattr(repo, "is_futu_available") else False,
    }


def reset_singletons() -> None:
    """重置所有单例（用于测试）"""
    global _repo_singleton, _futu_client_singleton
    if _futu_client_singleton is not None:
        try:
            _futu_client_singleton.close()
        except Exception:
            pass
    _futu_client_singleton = None
    _repo_singleton = None
    _app_services.clear()
