"""
v1 API 入口（v2.7 DDD presentation/api/v1/__init__.py）

注册所有 v1 router。
"""
from fastapi import APIRouter

from .market_data import router as market_data_router
from .factors import router as factors_router
from .strategies import router as strategies_router
from .backtests import router as backtests_router
from .portfolio import router as portfolio_router
from .alerts import router as alerts_router
from .risks import router as risks_router
from .reports import router as reports_router
from .meta import router as meta_router
from .signals import router as signals_router
from .admin import router as admin_router
from .data_health import router as data_health_router


def register_v1_routes(app):
    """注册所有 v1 API 路由到 FastAPI app"""
    api_v1 = APIRouter(prefix="/api/v1")

    api_v1.include_router(market_data_router)
    api_v1.include_router(factors_router)
    api_v1.include_router(strategies_router)
    api_v1.include_router(backtests_router)
    api_v1.include_router(portfolio_router)
    api_v1.include_router(alerts_router)
    api_v1.include_router(risks_router)
    api_v1.include_router(reports_router)
    api_v1.include_router(meta_router)
    api_v1.include_router(signals_router)
    api_v1.include_router(admin_router)
    api_v1.include_router(data_health_router)

    app.include_router(api_v1)
    return api_v1
