"""
factors API 路由（v2.7 DDD presentation/api/v1/factors.py）

因子计算 / IC 分析 / 分层回测 / 衰减分析。调用 applications/factor/ 应用服务。
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Query

from presentation.deps import get_factor_app_service, get_market_data_repository, to_json_safe
from applications.factor.services import FactorApplicationService
from infrastructure.market_data.futu_repository import FutuMarketDataRepository
from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

router = APIRouter(prefix="/factor", tags=["factors"])


@router.get("/list", summary="列出全部因子（DDD）")
@handle_api_exceptions
async def list_factors(
    svc: FactorApplicationService = Depends(get_factor_app_service),
):
    factors = svc.calculator.list_factors()
    specs = [
        {"name": n, "category": svc.calculator.get_category(n) if hasattr(svc.calculator, "get_category") else ""}
        for n in factors
    ]
    return api_success({"factors": specs, "count": len(specs)})


@router.post("/evaluate", summary="因子综合评价：IC/IR/分层/衰减（DDD）")
@handle_api_exceptions
async def evaluate_factor(
    payload: dict = Body(default_factory=dict),
    svc: FactorApplicationService = Depends(get_factor_app_service),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """
    输入: {code, kline_type, factor, forward_days, include_decay}
    流程: market_data repository 拉 K 线 → calculator 算因子 → evaluator 评价
    """
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    factor = payload.get("factor", "")
    forward_days = int(payload.get("forward_days", 5))
    include_decay = bool(payload.get("include_decay", True))

    if not code or not factor:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code/factor")

    # 拉 K 线
    df = repo.get_kline(code=code, kline_type=kline_type)
    if df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"无K线数据: {code}")

    # 算因子
    factor_values = svc.calculator.compute(factor, df)
    if factor_values is None or factor_values.empty:
        return api_error(ApiErrorCode.CALCULATION_FAILED, f"因子计算失败: {factor}")

    # 评价
    fwd_returns = df["close"].pct_change(forward_days).shift(-forward_days)
    result = {
        "code": code,
        "factor": factor,
        "forward_days": forward_days,
        "ic": svc.evaluator.calc_ic(factor_values, fwd_returns),
        "ir": svc.evaluator.calc_ir(factor_values, fwd_returns),
    }
    if include_decay:
        result["decay"] = to_json_safe(
            svc.evaluator.calc_decay(factor_values, fwd_returns).to_dict(orient="records")
        )
    result["layered"] = to_json_safe(
        svc.evaluator.layered_backtest(factor_values, fwd_returns).to_dict(orient="records")
    )
    return api_success(result)


@router.post("/full_evaluation", summary="批量因子全量评价（DDD）")
@handle_api_exceptions
async def full_evaluation(
    payload: dict = Body(default_factory=dict),
    svc: FactorApplicationService = Depends(get_factor_app_service),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """对 K 线批量评价多个因子"""
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    factors = payload.get("factors", [])
    if not code or not factors:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code/factors")

    df = repo.get_kline(code=code, kline_type=kline_type)
    if df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"无K线数据: {code}")

    results = svc.full_evaluation(df, factor_names=factors)
    out = []
    for r in results:
        out.append({
            "factor": r.factor_name,
            "ic": r.ic,
            "ir": r.ir,
        })
    return api_success({"results": out, "count": len(out)})


@router.post("/best", summary="选出 IR 最高的 top_n 因子（DDD）")
@handle_api_exceptions
async def best_factors(
    payload: dict = Body(default_factory=dict),
    svc: FactorApplicationService = Depends(get_factor_app_service),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    top_n = int(payload.get("top_n", 5))
    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")

    df = repo.get_kline(code=code, kline_type=kline_type)
    if df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"无K线数据: {code}")

    results = svc.best_factors(df, top_n=top_n)
    return api_success({
        "best": [{"factor": r.factor_name, "ic": r.ic, "ir": r.ir} for r in results],
    })


@router.post("/name", summary="LLM 因子命名（Phase 7：因子公式 → 可读名称）")
@handle_api_exceptions
async def name_factor(
    payload: dict = Body(default_factory=dict),
    svc: FactorApplicationService = Depends(get_factor_app_service),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """
    输入: {factor, code?, kline_type?}
    流程: 校验因子 → （可选）拉 K 线取近期值 → LLM 生成中文名称
    LLM 不可用时回退到原因子名（source=fallback）。
    """
    factor_name = payload.get("factor", "")
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")

    if not factor_name:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: factor")

    # 校验因子存在（KeyError → 400）
    if factor_name not in svc.calculator.list_factors():
        return api_error(ApiErrorCode.INVALID_PARAMS, f"未知因子: {factor_name}")

    # 可选拉 K 线取近期值
    df = None
    if code:
        df = repo.get_kline(code=code, kline_type=kline_type)

    result = svc.name_factor(factor_name, df=df)
    return api_success(result)
