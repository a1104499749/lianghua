"""
信号组合 API 路由（v3.3 DDD presentation/api/v1/signals.py）

因子评分 / 信号扫描 / 信号规则 CRUD / 因子相关性分析。

v3.2：score 接口用 asyncio.to_thread 包装同步计算，释放 async 事件循环。
v3.3：彻底切断与因子计算的耦合：
  - 移除 background_tasks.add_task(factor_async.submit)：K线/score 路径不再触发后台因子计算
  - 因子计算由前端显式调用 POST /api/v1/factor/calc-async 触发
  - K线加载不再被后台因子计算（5W × 49 因子、SQLite 写锁竞争）阻塞
"""
from __future__ import annotations

import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, Body, Depends, Query

from presentation.deps import get_signal_app_service, to_json_safe
from applications.signal.services import SignalApplicationService
from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/signal", tags=["signals"])


# ────────── 因子评分 ──────────


@router.get("/score/{code}", summary="获取因子评分")
@handle_api_exceptions
async def get_factor_score(
    code: str,
    period: str = Query(default="K_DAY", description="K线周期"),
    last_n: int = Query(default=60, ge=1, le=1000, description="最近 N 根 K 线的评分（默认 60）"),
    svc: SignalApplicationService = Depends(get_signal_app_service),
):
    """获取指定股票的因子评分（最新评分 + 最近 last_n 根历史）

    v3.3 关键变更：
    - **彻底解耦**：不再通过 background_tasks 触发后台因子计算。
      K线/score 路径纯查询，毫秒级响应；因子计算由前端显式调用
      POST /api/v1/factor/calc-async，前端订阅 factor_calc_progress WebSocket
      事件做后续处理（评分 markers 刷新、信号扫描等）。
    - **窗口模式**：scoring 仅算最近 last_n 根（不再全量 5W 行 × 20 因子 5-10s）
    - **to_thread 包装**：CPU-bound 计算移到默认 ThreadPoolExecutor，释放 async 事件循环
    """
    # v3.3: CPU-bound 计算（scoring.batch_compute）通过 to_thread 移到工作线程
    # 避免阻塞 async 事件循环，让其他请求（如 snapshot / kline）不被卡住
    try:
        result = await asyncio.to_thread(
            svc.get_factor_score, code, period, None, last_n,
        )
    except Exception as e:
        logger.exception("get_factor_score failed: %s", e)
        return api_error(ApiErrorCode.INTERNAL_ERROR, f"因子评分失败: {e}")

    if "error" in result:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, result["error"])
    return api_success(to_json_safe(result))


@router.post("/score/batch", summary="批量获取因子评分")
@handle_api_exceptions
async def batch_factor_score(
    payload: dict = Body(default_factory=dict),
    svc: SignalApplicationService = Depends(get_signal_app_service),
):
    """批量获取多只股票的因子评分"""
    codes = payload.get("codes", [])
    period = payload.get("period", "K_DAY")
    if not codes:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: codes")

    results = svc.batch_factor_score(codes, kline_type=period)
    return api_success({"results": to_json_safe(results), "count": len(results)})


# ────────── 信号扫描 ──────────


@router.post("/scan", summary="扫描信号")
@handle_api_exceptions
async def scan_signals(
    payload: dict = Body(default_factory=dict),
    svc: SignalApplicationService = Depends(get_signal_app_service),
):
    """
    扫描指定股票的信号（使用规则引擎）

    输入: {code, kline_type, rule_ids?}
    """
    code = payload.get("code", "")
    kline_type = payload.get("kline_type", "K_DAY")
    rule_ids = payload.get("rule_ids")

    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")

    result = svc.scan_signals(code, kline_type, rule_ids)
    if "error" in result:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, result["error"])
    return api_success(to_json_safe(result))


# ────────── 信号规则管理 ──────────


@router.get("/rules", summary="列出所有信号规则")
@handle_api_exceptions
async def list_rules(svc: SignalApplicationService = Depends(get_signal_app_service)):
    rules = svc.list_rules()
    return api_success({"rules": to_json_safe(rules), "count": len(rules)})


@router.get("/rules/{rule_id}", summary="获取单条信号规则")
@handle_api_exceptions
async def get_rule(
    rule_id: str,
    svc: SignalApplicationService = Depends(get_signal_app_service),
):
    rule = svc.get_rule(rule_id)
    if rule is None:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"规则不存在: {rule_id}")
    return api_success(to_json_safe(rule))


@router.post("/rules", summary="创建自定义信号规则")
@handle_api_exceptions
async def create_rule(
    payload: dict = Body(default_factory=dict),
    svc: SignalApplicationService = Depends(get_signal_app_service),
):
    required = ["id", "name", "direction", "conditions"]
    for key in required:
        if key not in payload:
            return api_error(ApiErrorCode.INVALID_PARAMS, f"缺少必要参数: {key}")

    result = svc.save_rule(payload)
    return api_success(to_json_safe(result))


@router.put("/rules/{rule_id}", summary="更新信号规则")
@handle_api_exceptions
async def update_rule(
    rule_id: str,
    payload: dict = Body(default_factory=dict),
    svc: SignalApplicationService = Depends(get_signal_app_service),
):
    existing = svc.get_rule(rule_id)
    if existing is None:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"规则不存在: {rule_id}")

    payload["id"] = rule_id
    result = svc.save_rule(payload)
    return api_success(to_json_safe(result))


@router.delete("/rules/{rule_id}", summary="删除信号规则")
@handle_api_exceptions
async def delete_rule(
    rule_id: str,
    svc: SignalApplicationService = Depends(get_signal_app_service),
):
    success = svc.delete_rule(rule_id)
    if not success:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"规则不存在或无法删除: {rule_id}")
    return api_success({"deleted": rule_id})


@router.get("/templates", summary="列出内置信号模板")
@handle_api_exceptions
async def list_templates(svc: SignalApplicationService = Depends(get_signal_app_service)):
    templates = svc.list_templates()
    return api_success({"templates": to_json_safe(templates), "count": len(templates)})


# ────────── 信号历史 ──────────


@router.get("/history", summary="查询历史信号")
@handle_api_exceptions
async def signal_history(
    code: str = Query(default=None, description="股票代码"),
    rule_id: str = Query(default=None, description="规则ID"),
    limit: int = Query(default=50, description="返回数量"),
    svc: SignalApplicationService = Depends(get_signal_app_service),
):
    signals = svc.get_signal_history(code=code, rule_id=rule_id, limit=limit)
    return api_success({"signals": to_json_safe(signals), "count": len(signals)})


@router.get("/stats", summary="信号统计")
@handle_api_exceptions
async def signal_stats(svc: SignalApplicationService = Depends(get_signal_app_service)):
    stats = svc.get_signal_stats()
    return api_success(to_json_safe(stats))


# ────────── 因子相关性 ──────────


@router.post("/correlation", summary="因子相关性分析")
@handle_api_exceptions
async def correlation_analysis(
    payload: dict = Body(default_factory=dict),
    svc: SignalApplicationService = Depends(get_signal_app_service),
):
    """
    输入: {code, kline_type?, factor_names?, threshold?}
    输出: 高相关因子对 + 弱相关分组
    """
    code = payload.get("code", "")
    if not code:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code")

    kline_type = payload.get("kline_type", "K_DAY")
    factor_names = payload.get("factor_names")
    threshold = float(payload.get("threshold", 0.5))

    result = svc.analyze_correlation(code, kline_type, factor_names, threshold)
    if "error" in result:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, result["error"])
    return api_success(to_json_safe(result))
