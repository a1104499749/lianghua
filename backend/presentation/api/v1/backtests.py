"""
backtests API 路由（v2.7 DDD presentation/api/v1/backtests.py）

回测 / 基准对比 / 蒙特卡洛 / 多策略对比。调用 applications/backtest/ 应用服务。
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends

from presentation.deps import get_backtest_app_service, get_market_data_repository, to_json_safe
from applications.backtest.services import BacktestApplicationService
from infrastructure.market_data.futu_repository import FutuMarketDataRepository
from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

router = APIRouter(prefix="/backtest", tags=["backtests"])


@router.post("/run", summary="执行单次回测（DDD）")
@handle_api_exceptions
async def run_backtest(
    payload: dict = Body(default_factory=dict),
    svc: BacktestApplicationService = Depends(get_backtest_app_service),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    code = payload.get("code", "")
    strategy_name = payload.get("strategy", "ma_cross")
    kline_type = payload.get("kline_type", "K_DAY")
    params = payload.get("params", {}) or {}
    initial_capital = float(payload.get("initial_capital", 1_000_000))
    execution = payload.get("execution")  # T+1 / T+0，None 时按 kline_type 自动选择
    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")

    df = repo.get_kline(code=code, kline_type=kline_type)
    if df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"无K线数据: {code}")

    from applications.backtest.services import BacktestRequest
    req = BacktestRequest(
        df=df, code=code, kline_type=kline_type,
        strategy_name=strategy_name, params=params,
        initial_capital=initial_capital,
        execution=execution,
    )
    resp = svc.run_backtest(req)
    return api_success({
        "strategy": resp.strategy,
        "code": resp.code,
        "kline_type": resp.kline_type,
        "execution_mode": resp.execution_mode,
        "total_return": resp.total_return,
        "sharpe": resp.sharpe,
        "max_drawdown": resp.max_drawdown,
        "win_rate": resp.win_rate,
        "total_trades": resp.total_trades,
        "metrics": resp.metrics,
        "pnl_report": to_json_safe(resp.pnl_report),
        "benchmark": resp.benchmark,
    })


@router.post("/multi", summary="多策略对比（DDD）")
@handle_api_exceptions
async def multi_strategy(
    payload: dict = Body(default_factory=dict),
    svc: BacktestApplicationService = Depends(get_backtest_app_service),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    strategy_specs = payload.get("strategies", [])
    initial_capital = float(payload.get("initial_capital", 1_000_000))
    execution = payload.get("execution")
    if not code or not strategy_specs:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code/strategies")

    df = repo.get_kline(code=code, kline_type=kline_type)
    if df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"无K线数据: {code}")

    result = svc.run_multi_strategy(
        df, strategy_specs, code=code,
        kline_type=kline_type, initial_capital=initial_capital,
        execution=execution,
    )
    return api_success(to_json_safe(result))
