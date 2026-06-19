"""
portfolio API 路由（v2.7 DDD presentation/api/v1/portfolio.py）

模拟下单 / 撮合 / 订单 / 持仓 / 资金。调用 applications/portfolio/ 应用服务。
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends

from presentation.deps import (
    get_portfolio_app_service,
    get_market_data_repository,
    get_statement_import_service,
    to_json_safe,
)
from applications.portfolio.services import PortfolioApplicationService
from applications.portfolio.statement_import import StatementImportService
from infrastructure.market_data.futu_repository import FutuMarketDataRepository
from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.post("/orders/submit", summary="提交订单（含风控校验，DDD）")
@handle_api_exceptions
async def submit_order(
    payload: dict = Body(default_factory=dict),
    svc: PortfolioApplicationService = Depends(get_portfolio_app_service),
):
    code = payload.get("code", "")
    side = payload.get("side", "buy")
    shares = int(payload.get("shares", 0))
    price = float(payload.get("price", 0.0))
    order_type = payload.get("order_type", "market")
    time_key = payload.get("time_key", "")
    if not code or shares <= 0 or price <= 0:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code/shares/price")

    result = svc.submit_order_with_risk_check(
        code=code, side=side, shares=shares, price=price,
        order_type=order_type, time_key=time_key,
    )
    return api_success(result)


@router.post("/orders/execute", summary="撮合执行订单（DDD）")
@handle_api_exceptions
async def execute_order(
    payload: dict = Body(default_factory=dict),
    svc: PortfolioApplicationService = Depends(get_portfolio_app_service),
):
    order_id = payload.get("order_id", "")
    current_price = float(payload.get("current_price", 0.0))
    current_date = payload.get("current_date", "")
    is_shanghai = bool(payload.get("is_shanghai", True))
    if not order_id or current_price <= 0:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: order_id/current_price")

    result = svc.execute_order(
        order_id=order_id,
        current_price=current_price,
        current_date=current_date,
        is_shanghai=is_shanghai,
    )
    return api_success(result)


@router.post("/orders/cancel", summary="撤销订单（DDD）")
@handle_api_exceptions
async def cancel_order(
    payload: dict = Body(default_factory=dict),
    svc: PortfolioApplicationService = Depends(get_portfolio_app_service),
):
    order_id = payload.get("order_id", "")
    if not order_id:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: order_id")

    result = svc.cancel_order(order_id=order_id)
    return api_success(result)


@router.get("/orders", summary="查询订单列表（DDD）")
@handle_api_exceptions
async def list_orders(
    code: str = "",
    status: str = "",
    limit: int = 100,
    svc: PortfolioApplicationService = Depends(get_portfolio_app_service),
):
    orders = svc.list_orders(code=code or None, status=status or None, limit=limit)
    return api_success({"orders": orders, "count": len(orders)})


@router.get("/trades", summary="查询成交记录（DDD）")
@handle_api_exceptions
async def list_trades(
    code: str = "",
    start_date: str = "",
    end_date: str = "",
    limit: int = 100,
    svc: PortfolioApplicationService = Depends(get_portfolio_app_service),
):
    trades = svc.list_trades(
        code=code or None,
        start_date=start_date or None,
        end_date=end_date or None,
        limit=limit,
    )
    return api_success({"trades": trades, "count": len(trades)})


@router.get("/trades/kline_markers/{code}", summary="真实成交 K 线 markers")
@handle_api_exceptions
async def get_trade_kline_markers(
    code: str,
    start_date: str = "",
    svc: PortfolioApplicationService = Depends(get_portfolio_app_service),
):
    """供 K 线面板叠加真实买卖点"""
    markers = svc.get_trade_markers(code=code, start_date=start_date or None)
    return api_success({"code": code, "markers": markers, "count": len(markers)})


@router.get("/trades/summary", summary="成交记录摘要")
@handle_api_exceptions
async def trades_summary(
    svc: PortfolioApplicationService = Depends(get_portfolio_app_service),
):
    """按股票/业务类型汇总真实成交"""
    trades = svc.list_trades(limit=10000)
    by_stock: dict[str, dict[str, Any]] = {}
    by_type: dict[str, int] = {}
    dates = [t.get("settle_date") or t.get("timestamp", "") for t in trades]
    for t in trades:
        bt = t.get("business_type", "")
        by_type[bt] = by_type.get(bt, 0) + 1
        code = t["code"]
        name = t.get("name", "")
        if code not in by_stock:
            by_stock[code] = {
                "code": code,
                "name": name,
                "count": 0,
                "buy_amount": 0.0,
                "sell_amount": 0.0,
            }
        by_stock[code]["count"] += 1
        amount = float(t.get("amount", 0) or 0)
        if t.get("side") == "buy":
            by_stock[code]["buy_amount"] += amount
        else:
            by_stock[code]["sell_amount"] += amount
    return api_success({
        "total_count": len(trades),
        "by_type": [{"type": k, "count": v} for k, v in by_type.items()],
        "by_stock": list(by_stock.values()),
        "date_range": {
            "start": min(dates) if dates else "",
            "end": max(dates) if dates else "",
        },
    })


@router.get("/status", summary="组合状态（DDD）")
@handle_api_exceptions
async def portfolio_status(
    svc: PortfolioApplicationService = Depends(get_portfolio_app_service),
):
    status = svc.get_portfolio_status()
    return api_success(status)


@router.get("/positions", summary="持仓明细列表（DDD）")
@handle_api_exceptions
async def list_positions(
    svc: PortfolioApplicationService = Depends(get_portfolio_app_service),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """列出所有持仓明细（含实时市值，需 futu-api 快照）"""
    # 尝试从 futu-api 拉取持仓股票的实时价格
    current_prices: dict[str, float] = {}
    try:
        if repo.is_futu_available():
            # 先获取持仓列表（不带价格），再批量拉快照
            positions = svc.list_positions()
            if positions:
                codes = [p["code"] for p in positions]
                snapshot_df = repo.get_snapshot(codes)
                if not snapshot_df.empty:
                    for _, row in snapshot_df.iterrows():
                        code = str(row.get("code", ""))
                        price = float(row.get("last_price", 0))
                        if code and price > 0:
                            current_prices[code] = price
    except Exception:
        pass  # futu 不可用时用 entry_price 兜底

    positions = svc.list_positions(current_prices=current_prices or None)
    return api_success({"positions": positions, "count": len(positions)})


@router.get("/holdings/snapshot", summary="持仓快照（含实时行情 fallback）")
@handle_api_exceptions
async def holdings_snapshot(
    svc: PortfolioApplicationService = Depends(get_portfolio_app_service),
    repo: FutuMarketDataRepository = Depends(get_market_data_repository),
):
    """持仓列表 + 实时价（futu 不可用时使用 statement 中的最新价兜底）"""
    current_prices: dict[str, float] = {}
    try:
        if repo.is_futu_available():
            positions = svc.list_positions()
            if positions:
                codes = [p["code"] for p in positions]
                snapshot_df = repo.get_snapshot(codes)
                if not snapshot_df.empty:
                    for _, row in snapshot_df.iterrows():
                        code = str(row.get("code", ""))
                        price = float(row.get("last_price", 0))
                        if code and price > 0:
                            current_prices[code] = price
    except Exception:
        pass
    positions = svc.list_positions(current_prices=current_prices or None)
    return api_success({"positions": positions, "count": len(positions)})


@router.post("/statements/sync", summary="从对账单同步真实成交与持仓")
@handle_api_exceptions
async def sync_statements(
    svc: StatementImportService = Depends(get_statement_import_service),
):
    """读取 data/BalanceStatement/ 下的 SecuritiesBalanceStatement.json 与 ProofOfStake.json 写入 portfolio.db"""
    result = svc.sync_all(svc._default_paths)
    return api_success(result)
