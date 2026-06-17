"""
risks API 路由（v2.7 DDD presentation/api/v1/risks.py）

风控配置 / 开仓校验 / 出场监控 / 风险指标。调用 applications/risk/ 应用服务。
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends

from presentation.deps import get_risk_app_service
from applications.risk.services import RiskApplicationService
from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

router = APIRouter(prefix="/risk", tags=["risks"])


@router.get("/profile", summary="获取风控配置（DDD）")
@handle_api_exceptions
async def get_profile(
    svc: RiskApplicationService = Depends(get_risk_app_service),
):
    return api_success(svc.get_profile())


@router.post("/profile", summary="更新风控配置（DDD）")
@handle_api_exceptions
async def update_profile(
    payload: dict = Body(default_factory=dict),
    svc: RiskApplicationService = Depends(get_risk_app_service),
):
    """从 dict 构造 RiskProfile 并更新（v2.7 仅支持基础字段）"""
    from domains.risk import RiskProfile
    profile = RiskProfile()
    if "stop_loss_pct" in payload:
        profile.stop_loss.pct = float(payload["stop_loss_pct"])
    if "take_profit_pct" in payload:
        profile.take_profit.pct = float(payload["take_profit_pct"])
    if "max_drawdown_pct" in payload:
        profile.drawdown.max_drawdown_pct = float(payload["max_drawdown_pct"])
    if "max_single_position" in payload:
        profile.concentration.max_single_position = float(payload["max_single_position"])
    if "max_sector_exposure" in payload:
        profile.concentration.max_sector_exposure = float(payload["max_sector_exposure"])
    svc.update_profile(profile)
    return api_success(svc.get_profile())


@router.post("/check/entry", summary="开仓风控检查（DDD）")
@handle_api_exceptions
async def check_entry(
    payload: dict = Body(default_factory=dict),
    svc: RiskApplicationService = Depends(get_risk_app_service),
):
    code = payload.get("code", "")
    name = payload.get("name", "")
    price = float(payload.get("price", 0))
    shares = int(payload.get("shares", 0))
    if not code or price <= 0 or shares <= 0:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code/price/shares")

    return api_success(svc.check_entry(code=code, name=name, price=price, shares=shares))


@router.post("/check/exit", summary="出场风控检查（DDD）")
@handle_api_exceptions
async def check_exit(
    payload: dict = Body(default_factory=dict),
    svc: RiskApplicationService = Depends(get_risk_app_service),
):
    code = payload.get("code", "")
    current_price = float(payload.get("current_price", 0))
    if not code or current_price <= 0:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code/current_price")

    return api_success(svc.check_exit(code=code, current_price=current_price))


@router.post("/check/concentration", summary="集中度检查（DDD）")
@handle_api_exceptions
async def check_concentration(
    payload: dict = Body(default_factory=dict),
    svc: RiskApplicationService = Depends(get_risk_app_service),
):
    positions = payload.get("positions", {})
    sector_map = payload.get("sector_map", {})
    return api_success(svc.check_concentration(positions, sector_map))


@router.post("/check/drawdown", summary="回撤检查（DDD）")
@handle_api_exceptions
async def check_drawdown(
    payload: dict = Body(default_factory=dict),
    svc: RiskApplicationService = Depends(get_risk_app_service),
):
    """输入: {equity_curve: [v1, v2, ...]}"""
    equity = payload.get("equity_curve", [])
    if not equity:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: equity_curve")
    import pandas as pd
    eq = pd.Series(equity, dtype="float64")
    return api_success(svc.check_drawdown(eq))


@router.post("/metrics", summary="风险指标评估（DDD）")
@handle_api_exceptions
async def evaluate_metrics(
    payload: dict = Body(default_factory=dict),
    svc: RiskApplicationService = Depends(get_risk_app_service),
):
    equity = payload.get("equity_curve", [])
    if not equity:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: equity_curve")
    import pandas as pd
    eq = pd.Series(equity, dtype="float64")
    return api_success(svc.evaluate_metrics(eq))
