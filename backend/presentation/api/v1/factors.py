"""
factors API 路由（v2.7 DDD presentation/api/v1/factors.py）

因子计算 / IC 分析 / 分层回测 / 衰减分析 / 异步任务调度。
调用 applications/factor/ 应用服务。

v3.9: 路由从 `async def` 改为 `def`。所有路由均调用同步 IO（SQLite 读取）+
CPU 密集计算（因子评价/分层回测），无 `await`，伪 async 只会阻塞事件循环。
FastAPI 自动将 `def` 路由放到线程池执行（P0-3）。
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Query
from typing import Any

from data_infrastructure.assets.base import AssetType, make_asset_id
from presentation.deps import (
    get_data_infrastructure,
    get_factor_app_service,
    get_factor_async_service,
    get_market_data_repository,
    to_json_safe,
)
from applications.factor.services import FactorApplicationService
from applications.factor.async_service import FactorAsyncService
from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

router = APIRouter(prefix="/factor", tags=["factors"])


@router.get("/list", summary="列出全部因子（DDD）")
@handle_api_exceptions
def list_factors(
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
def evaluate_factor(
    payload: dict = Body(default_factory=dict),
    svc: FactorApplicationService = Depends(get_factor_app_service),
    repo: Any = Depends(get_market_data_repository),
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
def full_evaluation(
    payload: dict = Body(default_factory=dict),
    svc: FactorApplicationService = Depends(get_factor_app_service),
    repo: Any = Depends(get_market_data_repository),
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
def best_factors(
    payload: dict = Body(default_factory=dict),
    svc: FactorApplicationService = Depends(get_factor_app_service),
    repo: Any = Depends(get_market_data_repository),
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
def name_factor(
    payload: dict = Body(default_factory=dict),
    svc: FactorApplicationService = Depends(get_factor_app_service),
    repo: Any = Depends(get_market_data_repository),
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


# ---------- 异步因子计算（v1.0）----------


@router.post("/calc-async", summary="提交异步因子计算任务（解耦 K 线展示）")
@handle_api_exceptions
def submit_factor_calc(
    payload: dict = Body(default_factory=dict),
    svc: FactorAsyncService = Depends(get_factor_async_service),
):
    """
    触发时机：K线首次展示 / 左侧栏股票 click / 持仓更新。

    Body:
        code: 股票代码
        kline_type: K线周期（默认 K_DAY）
        factor_names: 因子名列表（None=全部注册因子）
        force: True 时强制重算

    Returns:
        task_id 用于查询 /api/v1/factor/progress/{task_id}
    """
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    factor_names = payload.get("factor_names") or None
    force = bool(payload.get("force", False))

    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")

    try:
        task = svc.submit(
            code=code, kline_type=kline_type,
            factor_names=factor_names, force=force,
        )
    except ValueError as e:
        return api_error(ApiErrorCode.INVALID_PARAMS, str(e))

    return api_success(task.to_dict())


@router.get("/progress/{task_id}", summary="查询因子计算任务进度")
@handle_api_exceptions
def get_factor_progress(
    task_id: str,
    svc: FactorAsyncService = Depends(get_factor_async_service),
):
    task = svc.get_task(task_id)
    if task is None:
        return api_error(ApiErrorCode.NOT_FOUND, f"任务不存在: {task_id}")
    return api_success(task.to_dict())


@router.get("/active-tasks", summary="列出当前所有运行中的因子计算任务（供通知栏拉取）")
@handle_api_exceptions
def list_active_factor_tasks(
    svc: FactorAsyncService = Depends(get_factor_async_service),
):
    """返回所有正在跑的任务 + 涉及的 (code, kline_type) 列表 + 各任务的进度"""
    active = svc.list_active_tasks()
    involved = svc.list_involved_codes()
    return api_success({
        "active_tasks": [t.to_dict() for t in active],
        "involved_codes": involved,
        "count": len(active),
    })


@router.get("/results", summary="读取已计算因子的结果表")
@handle_api_exceptions
def get_factor_results(
    code: str = Query(..., description="股票代码"),
    kline_type: str = Query("K_DAY", description="K线周期"),
    factor: str = Query("", description="因子名（空=已计算的因子名列表）"),
    start: str = Query("", description="起始 time_key"),
    end: str = Query("", description="结束 time_key"),
    limit: int = Query(0, description="最多返回条数（0=全部）"),
    svc: FactorAsyncService = Depends(get_factor_async_service),
):
    """
    因子结果读取端点（与 signal/score 解耦的核心）：
    - 当 factor='' 时，返回该 (code, kline_type) 已计算过的因子名列表
    - 否则返回该因子的 time_key/value 序列

    前端 signal/score 计算可优先读本端点，结果不足时才回退到实时计算。
    """
    if not factor:
        # 列出已计算因子
        names = svc.list_computed_factors(code, kline_type)
        return api_success({
            "code": code, "kline_type": kline_type,
            "factors": names, "count": len(names),
        })

    series = svc.load_factor_results(
        code=code, kline_type=kline_type, factor_name=factor,
        start=start or None, end=end or None, limit=limit,
    )
    rows = [
        {"time_key": str(tk), "value": float(v)}
        for tk, v in series.items()
    ]
    return api_success({
        "code": code, "kline_type": kline_type, "factor": factor,
        "rows": to_json_safe(rows), "count": len(rows),
    })


@router.post("/clear", summary="清空因子计算结果（支持按 code / kline_type 过滤或全部清空）")
@handle_api_exceptions
def clear_factor_results(
    payload: dict = Body(default_factory=dict),
    svc: FactorAsyncService = Depends(get_factor_async_service),
    infra=Depends(get_data_infrastructure),
):
    """清空后端 factor_results 表中的因子计算结果，并 invalidate DAG 资产。

    Body:
        code: 股票代码（可选，空字符串视为 None）
        kline_type: K 线周期（可选，空字符串视为 None）

    Returns:
        {deleted_rows: int}
    """
    code = payload.get("code") or None
    kline_type = payload.get("kline_type") or None
    deleted = svc.clear_factor_results(code=code, kline_type=kline_type)

    if code and kline_type:
        factor_asset_id = make_asset_id(AssetType.FACTOR, code, kline_type)
        infra.dag.invalidate(factor_asset_id)

    return api_success({"deleted_rows": deleted})


@router.post("/recalc", summary="清空并重新计算某 (code, kline_type) 的因子（计算完成后自动记录血缘）")
@handle_api_exceptions
def recalc_factors(
    payload: dict = Body(default_factory=dict),
    svc: FactorAsyncService = Depends(get_factor_async_service),
    infra=Depends(get_data_infrastructure),
):
    """清理因子结果后提交异步因子计算任务。

    任务完成后自动记录数据血缘（LineageTracker），可通过
    GET /api/v1/data-health/lineage/{asset_id} 查询血缘链。

    Body:
        code: 股票代码（必填）
        kline_type: K 线周期（默认 K_DAY）
        factor_names: 因子名列表（None=全部）

    Returns:
        task.to_dict()
    """
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    factor_names = payload.get("factor_names") or None

    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")

    svc.clear_factor_results(code=code, kline_type=kline_type)

    factor_asset_id = make_asset_id(AssetType.FACTOR, code, kline_type)
    infra.dag.invalidate(factor_asset_id)

    task = svc.submit(code=code, kline_type=kline_type, factor_names=factor_names, force=True)
    return api_success(task.to_dict())
