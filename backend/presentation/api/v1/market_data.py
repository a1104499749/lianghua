"""
market_data API 路由（v3.4 DDD presentation/api/v1/market_data.py）

K线 / 实时行情 / 复权 / 多周期 / 搜索 / 快照。调用 applications/market_data/ 应用服务。
v2.7：接入 futu-api，新增 fetch / snapshot / search 端点。
v3.4：统一拉线（UnifiedKLineService）覆盖 13 个周期；K线/score 路径完全解耦因子计算。
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Query

from presentation.deps import (
    get_market_data_app_service,
    get_market_data_repository,
    get_kline_marker_app_service,
    get_tiered_prefetch_service,
    get_unified_kline_service,
    get_realtime_subscription_service,
    to_json_safe,
)

logger = logging.getLogger(__name__)
from applications.market_data.services import MarketDataApplicationService
from applications.market_data.unified_service import (
    UnifiedKLineService,
    UnifiedKLineRequest,
)
from applications.market_data.prefetch import (
    TieredPrefetchService,
)
from applications.kline.services import KLineMarkerApplicationService
from infrastructure.market_data.futu_repository import FutuMarketDataRepository
from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

router = APIRouter(prefix="/market-data", tags=["market_data"])


# ---------- K 线查询（v3.4 统一拉线）----------

@router.get("/kline", summary="获取 K 线（DDD，缓存优先 + futu-api 回源）")
@handle_api_exceptions
async def get_kline(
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
    - **统一拉线**（UnifiedKLineService）：覆盖 13 个周期（K_DAY/K_WEEK/.../K_1M...K_120M）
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
        # time_key 格式错等严重冲突：返回错误 + 详细报告
        return api_error(
            ApiErrorCode.DATA_INVALID,
            f"K线数据冲突: {'; '.join(resp.conflict.errors[:3])}",
            data=payload,
        )
    return api_success(payload)


@router.get("/kline/unified", summary="统一拉线（v3.4：13 周期 + 校验 + 冲突检测 + 因子-周期映射）")
@handle_api_exceptions
async def get_kline_unified(
    code: str = Query(..., description="股票代码（如 SZ.000725）"),
    kline_type: str = Query("K_DAY", description="K线周期 K_DAY/K_WEEK/K_MON/K_QUARTER/K_YEAR/K_1M/K_3M/K_5M/K_10M/K_15M/K_30M/K_60M/K_120M"),
    count: int = Query(1000, ge=1, le=10000, description="返回最近 N 条"),
    adjust: str = Query("NONE", description="复权类型 NONE/QFQ/HFQ"),
    start: str = Query("", description="开始日期 YYYY-MM-DD"),
    end: str = Query("", description="结束日期 YYYY-MM-DD"),
    factors: str = Query("", description="逗号分隔的因子名（用于冲突检测，K线本身不计算因子）"),
    unified_svc: UnifiedKLineService = Depends(get_unified_kline_service),
):
    """统一拉线 v3.4：股票切换 + 周期切换的统一入口

    设计目标：
    - 任意 code × 任意 13 周期 = 同一接口
    - 返回标准化 time_key（ISO8601 + UTC）
    - 返回该周期支持的因子列表（supported_factors）
    - 返回冲突报告（conflict）
    - 与因子计算解耦：factors 参数只用于冲突检测，不在此计算
    """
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
async def save_kline(
    payload: dict = Body(default_factory=dict),
    svc: MarketDataApplicationService = Depends(get_market_data_app_service),
):
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    rows = payload.get("rows", [])
    if not code or not rows:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code/rows")
    import pandas as pd
    df = pd.DataFrame(rows)
    if svc.repository is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "market_data repository not configured")
    n = svc.repository.save_kline(code, kline_type, df)
    return api_success({"saved_rows": n})


@router.get("/summary", summary="K 线摘要（DDD）")
@handle_api_exceptions
async def kline_summary(
    code: str = Query(...),
    kline_type: str = Query("K_DAY"),
    svc: MarketDataApplicationService = Depends(get_market_data_app_service),
):
    summary = svc.get_kline_summary(code=code, kline_type=kline_type)
    return api_success(summary)


@router.get("/kline/with_factors", summary="K 线 + 同步计算因子（DDD）")
@handle_api_exceptions
async def kline_with_factors(
    code: str = Query(...),
    kline_type: str = Query("K_DAY"),
    factors: str = Query("", description="逗号分隔的因子名列表"),
    start: str = Query(""),
    end: str = Query(""),
    adjust: str = Query("NONE", description="复权类型 NONE/QFQ/HFQ"),
    svc: MarketDataApplicationService = Depends(get_market_data_app_service),
):
    from applications.market_data.services import KlineRequest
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


# ---------- futu-api 实时拉取（v2.7 新增）----------

@router.post("/kline/fetch", summary="从 futu-api 拉取 K 线并缓存")
@handle_api_exceptions
async def fetch_kline(
    payload: dict = Body(default_factory=dict),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """
    主动从 futu-api 拉取 K 线并写入本地缓存。

    Body:
        code: 股票代码（如 SZ.000725）
        kline_type: K_DAY / K_WEEK / K_MON / K_QUARTER / K_YEAR / K_1M / K_3M / K_5M / K_10M / K_15M / K_30M / K_60M / K_120M
        start: 开始日期 YYYY-MM-DD（可选）
        end: 结束日期 YYYY-MM-DD（可选）
        adjust: 复权类型 NONE/QFQ/HFQ（默认 QFQ）
        count: 最大返回数量（默认 1000）
    """
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    start = payload.get("start") or None
    end = payload.get("end") or None
    adjust = payload.get("adjust", "QFQ")
    count = int(payload.get("count", 1000))

    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")

    if not repo.is_futu_available():
        return api_error(
            ApiErrorCode.FUTU_API_ERROR,
            "富途 OpenD 未运行或无法连接，请先启动 OpenD",
        )

    df = repo.fetch_and_cache_kline(
        code=code, kline_type=kline_type,
        start=start, end=end, adjust=adjust, count=count,
    )
    return api_success({
        "code": code,
        "kline_type": kline_type,
        "rows": to_json_safe(df.to_dict(orient="records")),
        "count": len(df),
        "cached": True,
    })


@router.get("/snapshot", summary="实时行情快照（futu-api）")
@handle_api_exceptions
async def get_snapshot(
    codes: str = Query(..., description="股票代码列表，逗号分隔（如 SZ.000725,SH.600000）"),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """获取实时行情快照（futu-api get_market_snapshot）"""
    code_list = [c.strip() for c in codes.split(",") if c.strip()]
    if not code_list:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少股票代码")

    if not repo.is_futu_available():
        return api_error(
            ApiErrorCode.FUTU_API_ERROR,
            "富途 OpenD 未运行或无法连接，请先启动 OpenD",
        )

    df = repo.get_snapshot(code_list)
    return api_success({
        "rows": to_json_safe(df.to_dict(orient="records")),
        "count": len(df),
    })


@router.get("/snapshot-fallback", summary="行情快照（futu 不可用时回退到 K 线缓存最新收盘价）")
@handle_api_exceptions
async def get_snapshot_fallback(
    codes: str = Query(..., description="股票代码列表，逗号分隔（如 SZ.000725,SH.600000）"),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """优先 futu-api 快照；OpenD 不可用时取 K 线缓存最近一条 close 兜底"""
    code_list = [c.strip() for c in codes.split(",") if c.strip()]
    if not code_list:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少股票代码")

    rows: list[dict] = []
    # 1. 尝试 futu
    try:
        if repo.is_futu_available():
            df = repo.get_snapshot(code_list)
            if not df.empty:
                rows = to_json_safe(df.to_dict(orient="records"))
    except Exception:
        pass

    # 2. 补齐缺失代码
    fetched_codes = {str(r.get("code", "")) for r in rows}
    missing_codes = [c for c in code_list if c not in fetched_codes]
    for code in missing_codes:
        try:
            df = repo.get_kline(code=code, kline_type="K_DAY", count=1)
            if not df.empty:
                row = df.iloc[-1]
                rows.append({
                    "code": code,
                    "name": "",
                    "last_price": float(row.get("close", 0)),
                    "open": float(row.get("open", 0)),
                    "high": float(row.get("high", 0)),
                    "low": float(row.get("low", 0)),
                    "prev_close": float(row.get("close", 0)),
                    "update_time": str(row.get("time_key", "")),
                    "fallback": True,
                })
        except Exception:
            continue

    return api_success({"rows": rows, "count": len(rows), "futu": len(rows) - len(missing_codes)})


@router.get("/search", summary="搜索股票（futu-api）")
@handle_api_exceptions
async def search_stock(
    keyword: str = Query(..., description="股票代码或名称片段"),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """搜索股票（futu-api，通过快照验证）"""
    if not repo.is_futu_available():
        return api_error(
            ApiErrorCode.FUTU_API_ERROR,
            "富途 OpenD 未运行或无法连接，请先启动 OpenD",
        )

    df = repo.search_stock(keyword)
    return api_success({
        "keyword": keyword,
        "rows": to_json_safe(df.to_dict(orient="records")),
        "count": len(df),
    })


@router.get("/futu/status", summary="futu OpenD 连接状态")
@handle_api_exceptions
async def futu_status(
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """检测 futu OpenD 是否可用"""
    return api_success({
        "available": repo.is_futu_available(),
    })


@router.get("/futu/quota", summary="futu 历史 K 线额度（v3.7 RFC-0002）")
@handle_api_exceptions
async def futu_quota(
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """查询 futu 历史 K 线额度

    RFC-0002: 此端点用于调试 + 监控 — 让前端能可视化额度，避免"误判不足"。

    Returns:
        {
            "remain": 89,      # 剩余额度
            "used": 11,         # 已使用
            "checked_at": 1234.5,  # 内部单调时钟
            "is_fresh": true    # 60s 内是否新鲜
        }
    """
    return api_success(repo.get_quota_info())


# ---------- 实时订阅(v2.1 方式 C) ----------

@router.post("/realtime/subscribe", summary="订阅实时行情")
@handle_api_exceptions
async def realtime_subscribe(
    payload: dict = Body(default_factory=dict),
    svc = Depends(get_realtime_subscription_service),
):
    """前端调用,订阅某只股票的实时行情"""
    code = payload.get("code", "")
    subtypes = payload.get("subtypes") or None
    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")
    if svc is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "实时订阅未启用")
    result = svc.subscribe(code, subtypes)
    return api_success({"code": code, "subtypes": subtypes or ["QUOTE"], "opend_result": result})


@router.post("/realtime/unsubscribe", summary="取消实时行情订阅")
@handle_api_exceptions
async def realtime_unsubscribe(
    payload: dict = Body(default_factory=dict),
    svc = Depends(get_realtime_subscription_service),
):
    code = payload.get("code", "")
    subtypes = payload.get("subtypes") or None
    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")
    if svc is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "实时订阅未启用")
    result = svc.unsubscribe(code, subtypes)
    return api_success({"code": code, "opend_result": result})


@router.get("/realtime/subscription", summary="查询实时订阅状态（额度 + 列表）")
@handle_api_exceptions
async def realtime_subscription_status(
    svc = Depends(get_realtime_subscription_service),
):
    """查询富途实时订阅状态

    返回：
    - connected: 是否已连接 OpenD
    - total_used: 已用订阅额度（所有连接）
    - remain: 剩余额度
    - own_used: 当前连接已用额度
    - subscriptions: {subtype: [code, ...]}
    """
    if svc is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "实时订阅未启用")
    try:
        status = svc.query_subscription()
    except Exception as e:
        logger.warning("Failed to query OpenD subscription: %s", e)
        # OpenD 不可用时回退到本地状态
        status = svc.get_local_subscription_status()
        status["opend_query_error"] = str(e)
    return api_success(status)


@router.get("/realtime/ticks", summary="查询最近实时 tick")
@handle_api_exceptions
async def realtime_ticks(
    code: str = Query(...),
    limit: int = Query(100, ge=1, le=1000),
    svc = Depends(get_realtime_subscription_service),
):
    if svc is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "实时订阅未启用")
    rows = svc.get_recent_ticks(code, limit)
    return api_success({"code": code, "rows": rows, "count": len(rows)})


@router.get("/realtime/kline/{code}/{ktype}", summary="查询实时合成 K 线")
@handle_api_exceptions
async def realtime_kline(
    code: str,
    ktype: str,
    svc = Depends(get_realtime_subscription_service),
):
    """查询由实时 tick 聚合合成的最新一根 K 线（支持 K_1M / K_DAY）"""
    if svc is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "实时订阅未启用")
    data = svc.get_realtime_kline(code, ktype)
    if data is None:
        return api_error(ApiErrorCode.BUSINESS_ERROR, f"暂无 {code} 的 {ktype} 实时 K 线")
    return api_success(data)


@router.get("/realtime/orderbook/{code}", summary="查询最新五档盘口")
@handle_api_exceptions
async def realtime_orderbook(
    code: str,
    svc = Depends(get_realtime_subscription_service),
):
    """查询由 ORDER_BOOK 推送合成的最新五档盘口数据"""
    if svc is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "实时订阅未启用")
    data = svc.get_latest_order_book(code)
    if data is None:
        return api_error(ApiErrorCode.BUSINESS_ERROR, f"暂无 {code} 的五档盘口数据")
    return api_success(data)


@router.post("/realtime/auto-subscribe-portfolio", summary="自动订阅持仓股的 QUOTE + ORDER_BOOK")
@handle_api_exceptions
async def realtime_auto_subscribe_portfolio(
    svc = Depends(get_realtime_subscription_service),
):
    """从 portfolio 仓储读取当前持仓，为每只持仓股订阅 3 秒快照和五档盘口"""
    if svc is None:
        return api_error(ApiErrorCode.SERVICE_UNAVAILABLE, "实时订阅未启用")
    result = svc.auto_subscribe_portfolio_stocks()
    return api_success(result)


# ---------- K 线 markers BFF 聚合（v2.7 新增）----------

@router.get("/kline/{code}/markers", summary="K 线 markers BFF 聚合查询")
@handle_api_exceptions
async def get_kline_markers(
    code: str,
    sources: str = Query("", description="来源列表，逗号分隔（factor,strategy,portfolio,risk,backtest,monitor）"),
    time_range: str = Query("1Y", description="时间范围 1M/3M/6M/1Y/3Y/ALL"),
    kline_type: str = Query("K_DAY", description="K线类型"),
    svc: KLineMarkerApplicationService = Depends(get_kline_marker_app_service),
):
    """BFF 聚合 6 个领域的 K 线 markers

    依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §6.2 + §8.1
    依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.4 方案 A

    前端通过单一 HTTP 请求获取所有 markers，不跨领域 import。
    """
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


# ---------- 分层异步预取（v3.0 新增）----------

@router.post("/kline/fetch-tiered", summary="分层异步预取 K 线（日线立即返回 + 分钟后台拉取）")
@handle_api_exceptions
async def fetch_tiered_kline(
    background_tasks: BackgroundTasks,
    payload: dict = Body(default_factory=dict),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
    svc: TieredPrefetchService = Depends(get_tiered_prefetch_service),
):
    """
    分层拉取 K 线：
    1. 立即同步拉取日线数据并返回；
    2. 后台按年度分段拉取目标分钟周期数据并写入缓存。

    Body:
        code: 股票代码
        target_kline_type: 目标分钟周期（默认 K_1M）
        adjust: 复权类型（默认 QFQ）
    """
    code = payload.get("code", "")
    target_kline_type = payload.get("target_kline_type", "K_1M")
    adjust = payload.get("adjust", "QFQ")

    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")

    if not svc.is_minute_period(target_kline_type):
        return api_error(ApiErrorCode.INVALID_PARAMS, "target_kline_type 必须是分钟周期")

    if not repo.is_futu_available():
        return api_error(
            ApiErrorCode.FUTU_API_ERROR,
            "富途 OpenD 未运行或无法连接，请先启动 OpenD",
        )

    task = svc.submit(code=code, target_kline_type=target_kline_type, adjust=adjust)
    df_daily = svc.run_sync_initial(task.task_id)

    background_tasks.add_task(svc.run_async_minute_segments, task.task_id)

    return api_success({
        "task_id": task.task_id,
        "code": code,
        "target_kline_type": target_kline_type,
        "daily": {
            "kline_type": "K_DAY",
            "rows": to_json_safe(df_daily.to_dict(orient="records")) if df_daily is not None else [],
            "count": len(df_daily) if df_daily is not None else 0,
        },
        "status": task.status.value,
    })


@router.get("/kline/fetch-progress/{task_id}", summary="查询分层预取任务进度")
@handle_api_exceptions
async def get_fetch_progress(
    task_id: str,
    svc: TieredPrefetchService = Depends(get_tiered_prefetch_service),
):
    """查询分层异步预取任务进度。"""
    task = svc.get_task(task_id)
    if task is None:
        return api_error(ApiErrorCode.NOT_FOUND, "任务不存在")
    return api_success(task.to_dict())


@router.get("/kline/fetch-tasks/{code}", summary="按股票代码列出分层预取任务")
@handle_api_exceptions
async def list_fetch_tasks_by_code(
    code: str,
    status: str = Query("", description="按状态过滤 pending/running/done/failed"),
    svc: TieredPrefetchService = Depends(get_tiered_prefetch_service),
):
    """按股票代码列出分层预取任务，用于前端页面刷新或切换股票时恢复进度。"""
    tasks = svc.list_tasks_by_code(code, status=status or None)
    return api_success({
        "code": code,
        "tasks": [t.to_dict() for t in tasks],
        "count": len(tasks),
    })
