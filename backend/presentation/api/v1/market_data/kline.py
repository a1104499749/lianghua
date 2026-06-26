"""
K 线相关路由：查询 / 统一拉线 / 保存 / 摘要 / 因子 / markers

v3.9: 路由从 `async def` 改为 `def`。所有路由均调用同步 IO（SQLite 读取/写入、
DAG 引擎回源拉取），无 `await`，伪 async 只会阻塞事件循环。
FastAPI 自动将 `def` 路由放到线程池执行（P0-3）。
"""
from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, Body, Depends, Query
from typing import Any

from applications.kline.services import KLineMarkerApplicationService
from applications.market_data.services import MarketDataApplicationService, KlineRequest
from applications.market_data.unified_service import UnifiedKLineRequest, UnifiedKLineService
from data_infrastructure.assets.base import AssetType, make_asset_id
from presentation.deps import (
    get_data_infrastructure,
    get_kline_marker_app_service,
    get_market_data_app_service,
    get_market_data_repository,
    get_unified_kline_service,
    to_json_safe,
)

from ..api_utils import ApiErrorCode, api_error, api_success, handle_api_exceptions

router = APIRouter(prefix="/market-data", tags=["market_data_kline"])


@router.get("/kline", summary="获取 K 线（DDD，缓存优先 + futu-api 回源）")
@handle_api_exceptions
def get_kline(
    code: str = Query(..., description="股票代码（如 SZ.000725）"),
    kline_type: str = Query("K_DAY", description="K线类型 K_DAY/K_WEEK/K_MON/K_QUARTER/K_YEAR/K_1M/K_3M/K_5M/K_10M/K_15M/K_30M/K_60M/K_120M"),
    start: str = Query("", description="开始日期 YYYY-MM-DD"),
    end: str = Query("", description="结束日期 YYYY-MM-DD"),
    adjust: str = Query("NONE", description="复权类型 NONE/QFQ/HFQ"),
    count: int = Query(0, description="返回最近 N 条（0 = 全部，>0 时 SQL 层 LIMIT 拦截）"),
    limit: int = Query(1000, ge=0, le=10000, description="v3.4: 兜底截断上限（默认 1000，0=不截断）"),
    unified_svc: UnifiedKLineService = Depends(get_unified_kline_service),
):
    """获取 K 线：优先读 SQLite 缓存，缓存缺失时自动从 futu-api 拉取并缓存

    v3.4 关键变更：
    - **统一拉线**（UnifiedKLineService）：覆盖 13 个周期
    - time_key 标准化（ISO8601 + UTC）
    - 冲突检测（time_key 格式、时序、因子-周期适配）
    - **K线/score 与因子计算解耦**：此接口不调任何 factor 域代码
      （因子计算走 POST /api/v1/factor/calc-async）
    - 兼容 v3.3 `count`/`limit` 参数：count 优先，limit 兜底
    """
    repo_count = count if count > 0 else (limit if limit > 0 else 0)
    req = UnifiedKLineRequest(
        code=code, kline_type=kline_type,
        start=start or None, end=end or None, adjust=adjust,
        count=repo_count,
    )
    try:
        resp = unified_svc.fetch(req)
    except ValueError as e:
        return api_error(ApiErrorCode.INVALID_PARAMS, str(e))

    payload = resp.to_dict()
    if resp.conflict and resp.conflict.errors:
        return api_error(
            ApiErrorCode.DATA_INVALID,
            f"K线数据冲突: {'; '.join(resp.conflict.errors[:3])}",
            data=payload,
        )
    return api_success(payload)


@router.get("/kline/unified", summary="统一拉线（v3.4：13 周期 + 校验 + 冲突检测 + 因子-周期映射）")
@handle_api_exceptions
def get_kline_unified(
    code: str = Query(..., description="股票代码（如 SZ.000725）"),
    kline_type: str = Query("K_DAY", description="K线周期 K_DAY/K_WEEK/K_MON/K_QUARTER/K_YEAR/K_1M/K_3M/K_5M/K_10M/K_15M/K_30M/K_60M/K_120M"),
    count: int = Query(1000, ge=1, le=10000, description="返回最近 N 条"),
    adjust: str = Query("NONE", description="复权类型 NONE/QFQ/HFQ"),
    start: str = Query("", description="开始日期 YYYY-MM-DD"),
    end: str = Query("", description="结束日期 YYYY-MM-DD"),
    factors: str = Query("", description="逗号分隔的因子名（用于冲突检测，K线本身不计算因子）"),
    unified_svc: UnifiedKLineService = Depends(get_unified_kline_service),
):
    """统一拉线 v3.4：股票切换 + 周期切换的统一入口"""
    requested_factors = (
        [f.strip() for f in factors.split(",") if f.strip()]
        if factors else None
    )
    req = UnifiedKLineRequest(
        code=code, kline_type=kline_type, count=count,
        start=start or None, end=end or None, adjust=adjust,
        requested_factors=requested_factors,
    )
    try:
        resp = unified_svc.fetch(req)
    except ValueError as e:
        return api_error(ApiErrorCode.INVALID_PARAMS, str(e))

    payload = resp.to_dict()
    if resp.conflict and resp.conflict.errors:
        return api_error(
            ApiErrorCode.KLINE_DATA_EMPTY,
            f"K线数据冲突: {'; '.join(resp.conflict.errors[:3])}",
            data=payload,
        )
    return api_success(payload)


@router.post("/kline/save", summary="保存 K 线（DDD）")
@handle_api_exceptions
def save_kline(
    payload: dict = Body(default_factory=dict),
    svc: MarketDataApplicationService = Depends(get_market_data_app_service),
):
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    rows = payload.get("rows", [])
    if not code or not rows:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code/rows")
    df = pd.DataFrame(rows)
    try:
        n = svc.save_kline(code, kline_type, df)
    except RuntimeError as e:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, str(e))
    return api_success({"saved_rows": n})


@router.get("/summary", summary="K 线摘要（DDD）")
@handle_api_exceptions
def kline_summary(
    code: str = Query(...),
    kline_type: str = Query("K_DAY"),
    svc: MarketDataApplicationService = Depends(get_market_data_app_service),
):
    summary = svc.get_kline_summary(code=code, kline_type=kline_type)
    return api_success(summary)


@router.get("/kline/with_factors", summary="K 线 + 同步计算因子（DDD）")
@handle_api_exceptions
def kline_with_factors(
    code: str = Query(...),
    kline_type: str = Query("K_DAY"),
    factors: str = Query("", description="逗号分隔的因子名列表"),
    start: str = Query(""),
    end: str = Query(""),
    adjust: str = Query("NONE", description="复权类型 NONE/QFQ/HFQ"),
    svc: MarketDataApplicationService = Depends(get_market_data_app_service),
):
    factor_names = [f.strip() for f in factors.split(",") if f.strip()] or None
    req = KlineRequest(
        code=code, kline_type=kline_type,
        start=start or None, end=end or None, adjust=adjust,
    )
    resp = svc.get_kline_with_factors(req, factor_names=factor_names)
    return api_success({
        "code": resp.code,
        "kline_type": resp.kline_type,
        "kline_rows": to_json_safe(resp.kline.to_dict(orient="records")),
        "factors": to_json_safe(resp.factors.to_dict(orient="records")) if not resp.factors.empty else [],
        "ic": resp.ic,
    })


@router.get("/kline/{code}/markers", summary="K 线 markers BFF 聚合查询")
@handle_api_exceptions
def get_kline_markers(
    code: str,
    sources: str = Query("", description="来源列表，逗号分隔（factor,strategy,portfolio,risk,backtest,monitor）"),
    time_range: str = Query("1Y", description="时间范围 1M/3M/6M/1Y/3Y/ALL"),
    kline_type: str = Query("K_DAY", description="K线类型"),
    svc: KLineMarkerApplicationService = Depends(get_kline_marker_app_service),
):
    """BFF 聚合 6 个领域的 K 线 markers"""
    from applications.kline.services import KLineMarkerRequest

    source_list = [s.strip() for s in sources.split(",") if s.strip()]
    if not source_list:
        return api_success([])

    req = KLineMarkerRequest(
        code=code, sources=source_list,
        time_range=time_range, kline_type=kline_type,
    )
    markers = svc.aggregate(req)
    return api_success(to_json_safe(markers))


@router.post("/kline/clear", summary="清理本地 K 线缓存（支持按 code / kline_type 过滤或全部清空）")
@handle_api_exceptions
def clear_kline_cache(
    payload: dict = Body(default_factory=dict),
    repo: Any = Depends(get_market_data_repository),
    infra=Depends(get_data_infrastructure),
):
    """清空后端 SQLite K 线缓存，并 invalidate DAG 资产使其重新加载时记录血缘。

    Body:
        code: 股票代码（可选，空字符串视为 None）
        kline_type: K 线周期（可选，空字符串视为 None）

    Returns:
        {deleted_rows: int}
    """
    code = payload.get("code") or None
    kline_type = payload.get("kline_type") or None
    deleted = repo.clear_kline(code=code, kline_type=kline_type)

    if code and kline_type:
        asset_id = make_asset_id(AssetType.KLINE, code, kline_type)
        infra.dag.invalidate(asset_id)

    return api_success({"deleted_rows": deleted})


@router.post("/kline/refetch", summary="清空并重新从 futu-api 拉取 K 线（走 DAG 层，自动记录血缘）")
@handle_api_exceptions
def refetch_kline(
    payload: dict = Body(default_factory=dict),
    repo: Any = Depends(get_market_data_repository),
    infra=Depends(get_data_infrastructure),
):
    """清理本地缓存后，通过 DAG 引擎强制回源拉取 K 线。

    DAG 层 KLineProvider 会自动执行质量校验 + 血缘记录 + 版本管理。

    Body:
        code: 股票代码（必填）
        kline_type: K 线周期（默认 K_DAY）
        adjust: 复权类型（默认 qfq）
        count: 返回条数（默认 0 表示不截断）

    Returns:
        {code, kline_type, rows, adjust, count, lineage_id}
    """
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    adjust = payload.get("adjust", "qfq")

    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")

    repo.clear_kline(code=code, kline_type=kline_type)

    df = infra.get_kline(
        code=code,
        kline_type=kline_type,
        adjust=adjust,
        force_refresh=True,
    )
    if df.empty:
        return api_error(
            ApiErrorCode.DATA_NOT_FOUND,
            f"回源失败，未获取到 {code} {kline_type} 数据",
        )
    if df.index.name == "time_key":
        df = df.reset_index()
    return api_success({
        "code": code,
        "kline_type": kline_type,
        "adjust": adjust,
        "rows": to_json_safe(df.to_dict(orient="records")),
        "count": len(df),
    })
