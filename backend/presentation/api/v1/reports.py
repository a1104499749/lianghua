"""
reports API 路由（v2.7 DDD presentation/api/v1/reports.py）

PnL / 持仓 / 交易 / HTML 报告。调用 applications/report/ 应用服务。
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Query

from presentation.deps import get_report_app_service, to_json_safe
from applications.report.services import ReportApplicationService
from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

router = APIRouter(prefix="/report", tags=["reports"])


@router.post("/pnl", summary="生成 PnL 报告（DDD）")
@handle_api_exceptions
async def generate_pnl(
    payload: dict = Body(default_factory=dict),
    svc: ReportApplicationService = Depends(get_report_app_service),
):
    backtest_result = payload.get("backtest_result", {})
    risk_metrics = payload.get("risk_metrics")
    benchmark_result = payload.get("benchmark_result")
    title = payload.get("title", "PnL 损益归因报告")
    if not backtest_result:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: backtest_result")

    report = svc.generate_pnl_report(
        backtest_result=backtest_result,
        risk_metrics=risk_metrics,
        benchmark_result=benchmark_result,
        title=title,
    )
    return api_success(svc.export_to_dict(report))


@router.post("/positions", summary="生成持仓报告（DDD）")
@handle_api_exceptions
async def generate_positions(
    payload: dict = Body(default_factory=dict),
    svc: ReportApplicationService = Depends(get_report_app_service),
):
    positions = payload.get("positions", [])
    title = payload.get("title", "持仓分析报告")
    if not positions:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: positions")

    report = svc.generate_position_report(positions=positions, title=title)
    return api_success(svc.export_to_dict(report))


@router.post("/trades", summary="生成交易报告（DDD）")
@handle_api_exceptions
async def generate_trades(
    payload: dict = Body(default_factory=dict),
    svc: ReportApplicationService = Depends(get_report_app_service),
):
    trades = payload.get("trades", [])
    title = payload.get("title", "交易记录报告")
    if not trades:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: trades")

    report = svc.generate_trade_report(trades=trades, title=title)
    return api_success(svc.export_to_dict(report))


@router.get("/list", summary="列出报告（DDD）")
@handle_api_exceptions
async def list_reports(
    report_type: str = Query("", description="PnL/POSITION/TRADE"),
    limit: int = Query(100),
    svc: ReportApplicationService = Depends(get_report_app_service),
):
    reports = svc.list_reports(report_type=report_type or None, limit=limit)
    return api_success({
        "reports": [svc.export_to_dict(r) for r in reports],
        "count": len(reports),
    })


@router.get("/{report_id}/html", summary="下载报告 HTML（DDD）")
@handle_api_exceptions
async def get_html(
    report_id: str,
    svc: ReportApplicationService = Depends(get_report_app_service),
):
    report = svc.get_report(report_id)
    if report is None:
        return api_error(ApiErrorCode.NOT_FOUND, f"报告不存在: {report_id}")
    return api_success({"report_id": report_id, "html": svc.export_to_html(report)})
