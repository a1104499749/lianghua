"""
strategies API 路由（v2.7 DDD presentation/api/v1/strategies.py）

策略列表 / 信号生成 / 单策略回测。调用 applications/strategy/ 应用服务。
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Query

from presentation.deps import get_strategy_app_service, get_market_data_repository, to_json_safe
from applications.strategy.services import StrategyApplicationService
from infrastructure.market_data.futu_repository import FutuMarketDataRepository
from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

router = APIRouter(prefix="/strategy", tags=["strategies"])


@router.get("/list", summary="列出已注册策略（DDD）")
@handle_api_exceptions
async def list_strategies(
    svc: StrategyApplicationService = Depends(get_strategy_app_service),
):
    return api_success({"strategies": svc.list_strategy_specs(), "count": len(svc.list_strategies())})


@router.post("/signals", summary="生成信号（不含风控，DDD）")
@handle_api_exceptions
async def generate_signals(
    payload: dict = Body(default_factory=dict),
    svc: StrategyApplicationService = Depends(get_strategy_app_service),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    code = payload.get("code", "")
    strategy_name = payload.get("strategy", "ma_cross")
    kline_type = payload.get("kline_type", "K_DAY")
    params = payload.get("params", {}) or {}
    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")

    df = repo.get_kline(code=code, kline_type=kline_type)
    if df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"无K线数据: {code}")

    signals = svc.generate_signals(strategy_name, df, params)
    return api_success({
        "code": code,
        "strategy": strategy_name,
        "signals": to_json_safe(signals.fillna(0).astype(int).to_dict()),
    })


@router.post("/backtest", summary="单策略回测（不含风控，DDD）")
@handle_api_exceptions
async def backtest(
    payload: dict = Body(default_factory=dict),
    svc: StrategyApplicationService = Depends(get_strategy_app_service),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    code = payload.get("code", "")
    strategy_name = payload.get("strategy", "ma_cross")
    kline_type = payload.get("kline_type", "K_DAY")
    params = payload.get("params", {}) or {}
    initial_capital = float(payload.get("initial_capital", 1_000_000))
    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")

    df = repo.get_kline(code=code, kline_type=kline_type)
    if df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"无K线数据: {code}")

    result = svc.run_backtest(strategy_name, df, params, initial_capital=initial_capital)
    return api_success(to_json_safe(result))
