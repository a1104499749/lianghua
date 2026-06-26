"""
数据基础设施层健康度端点

路径: /api/v1/data-health
功能: 暴露数据基础设施层的可观测指标、血缘查询、版本管理能力

v3.9: 路由从 `async def` 改为 `def`。所有路由均调用同步 IO（SQLite 血缘查询、
缓存统计、DAG 引擎状态、因子计算），无 `await`，伪 async 只会阻塞事件循环。
FastAPI 自动将 `def` 路由放到线程池执行（P0-3）。
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query

from .api_utils import api_success, api_error, ApiErrorCode

router = APIRouter(prefix="/data-health", tags=["data-infrastructure"])


def get_data_infra():
    """数据基础设施层依赖注入工厂"""
    from presentation.deps import get_data_infrastructure
    return get_data_infrastructure()


@router.get("/metrics")
def get_metrics(
    infra=Depends(get_data_infra),
):
    """获取所有数据健康度指标"""
    metrics = infra.observability.get_all_metrics()
    return api_success({
        "metrics": {
            name: {
                "value": m.value,
                "threshold": m.threshold,
                "unit": m.unit,
                "healthy": m.healthy,
                "timestamp": m.timestamp.isoformat(),
            }
            for name, m in metrics.items()
        },
        "health_score": infra.observability.get_health_score(),
    })


@router.get("/alerts")
def get_alerts(
    limit: int = Query(50, ge=1, le=200),
    infra=Depends(get_data_infra),
):
    """获取最近告警"""
    alerts = infra.observability.get_recent_alerts(limit=limit)
    return api_success({"alerts": alerts, "count": len(alerts)})


@router.get("/lineage/{asset_id:path}")
def get_lineage(
    asset_id: str,
    infra=Depends(get_data_infra),
):
    """查询数据血缘（溯源）"""
    records = infra.lineage.get_lineage(asset_id)
    if not records:
        return api_error(
            ApiErrorCode.NOT_FOUND,
            f"无 {asset_id} 的血缘记录",
        )
    return api_success({
        "asset_id": asset_id,
        "records": [
            {
                "lineage_id": r.lineage_id,
                "version": r.version,
                "source_type": r.source_type.value,
                "upstream_assets": [
                    {"asset_id": uid, "version": uv}
                    for uid, uv in r.upstream_assets
                ],
                "processing_steps": [
                    {
                        "name": s.name,
                        "engine": s.engine,
                        "duration_ms": s.duration_ms,
                        "detail": s.detail,
                    }
                    for s in r.processing_steps
                ],
                "compute_engine": r.compute_engine,
                "computed_at": r.computed_at.isoformat(),
                "compute_duration_ms": r.compute_duration_ms,
                "quality_score": r.quality_score,
                "quality_issues": r.quality_issues,
            }
            for r in records
        ],
    })


@router.get("/lineage/{asset_id:path}/impact")
def get_impact(
    asset_id: str,
    infra=Depends(get_data_infra),
):
    """影响分析：获取受此资产影响的下游"""
    impacted = infra.lineage.get_downstream_impact(asset_id)
    return api_success({
        "asset_id": asset_id,
        "impacted_assets": impacted,
        "count": len(impacted),
    })


@router.get("/versions/{asset_id:path}")
def list_versions(
    asset_id: str,
    infra=Depends(get_data_infra),
):
    """列出资产的所有版本"""
    versions = infra.versioning.list_versions(asset_id)
    return api_success({
        "asset_id": asset_id,
        "versions": [
            {
                "version": v.version,
                "created_at": v.created_at,
                "description": v.description,
            }
            for v in versions
        ],
        "current": infra.versioning.get_current_version(asset_id),
    })


@router.post("/versions/{asset_id:path}/rollback")
def rollback_version(
    asset_id: str,
    target_version: int = Query(..., ge=0),
    infra=Depends(get_data_infra),
):
    """回滚到指定版本"""
    success = infra.versioning.rollback(asset_id, target_version)
    if not success:
        return api_error(
            ApiErrorCode.BUSINESS_ERROR,
            f"版本 v{target_version} 不存在，无法回滚",
        )
    return api_success({
        "asset_id": asset_id,
        "rolled_back_to": target_version,
    })


@router.get("/cache/stats")
def get_cache_stats(
    infra=Depends(get_data_infra),
):
    """获取缓存命中率统计"""
    from data_infrastructure.cache.manager import CacheLevel
    return api_success({
        "l1_hit_rate": infra.cache.get_hit_rate(CacheLevel.L1_MEMORY),
        "l2_hit_rate": infra.cache.get_hit_rate(CacheLevel.L2_DISK),
        "overall_hit_rate": infra.cache.get_hit_rate(),
    })


@router.get("/health")
def get_health_snapshot(
    infra=Depends(get_data_infra),
):
    """获取综合健康度快照（Phase 3b.2）。

    包含：健康评分、所有指标、质量覆盖率、质量事件、最近告警。
    """
    snapshot = infra.metrics_collector.get_snapshot()
    return api_success(snapshot)


@router.get("/quality/coverage")
def get_quality_coverage(
    infra=Depends(get_data_infra),
):
    """获取质量校验覆盖率详情（Phase 3b.2）。"""
    coverage = infra.quality.get_quality_coverage()
    total_types = 8  # 8 类数据资产
    covered = len(coverage)
    return api_success({
        "coverage": coverage,
        "covered_types": covered,
        "total_types": total_types,
        "coverage_rate": covered / total_types * 100.0 if total_types > 0 else 0.0,
    })


@router.get("/quality/events")
def get_quality_events(
    limit: int = Query(50, ge=1, le=200),
    infra=Depends(get_data_infra),
):
    """获取最近质量事件（Phase 3b.2）。"""
    events = infra.quality.get_quality_events(limit=limit)
    return api_success({"events": events, "count": len(events)})


@router.get("/alert-rules")
def list_alert_rules(
    infra=Depends(get_data_infra),
):
    """列出所有告警规则（Phase 3b.2）。"""
    rules = infra.alert_rules.get_rules()
    return api_success({
        "rules": [
            {
                "name": r.name,
                "level": r.level.value,
                "metric_name": r.metric_name,
                "condition": r.condition,
                "threshold": r.threshold,
                "message_template": r.message_template,
                "enabled": r.enabled,
                "cooldown_seconds": r.cooldown_seconds,
            }
            for r in rules
        ],
        "count": len(rules),
    })


@router.post("/alert-rules/{rule_name}/enable")
def enable_alert_rule(
    rule_name: str,
    infra=Depends(get_data_infra),
):
    """启用告警规则（Phase 3b.2）。"""
    success = infra.alert_rules.enable_rule(rule_name)
    if not success:
        return api_error(
            ApiErrorCode.NOT_FOUND,
            f"告警规则 {rule_name} 不存在",
        )
    return api_success({"rule_name": rule_name, "enabled": True})


@router.post("/alert-rules/{rule_name}/disable")
def disable_alert_rule(
    rule_name: str,
    infra=Depends(get_data_infra),
):
    """禁用告警规则（Phase 3b.2）。"""
    success = infra.alert_rules.disable_rule(rule_name)
    if not success:
        return api_error(
            ApiErrorCode.NOT_FOUND,
            f"告警规则 {rule_name} 不存在",
        )
    return api_success({"rule_name": rule_name, "enabled": False})


@router.post("/metrics/collect")
def collect_metrics(
    infra=Depends(get_data_infra),
):
    """手动触发指标收集（Phase 3b.2）。

    收集各引擎指标并评估告警规则。
    """
    metrics = infra.metrics_collector.collect_all()
    # 评估告警规则
    triggered = infra.alert_rules.evaluate(metrics)
    return api_success({
        "metrics": metrics,
        "triggered_rules": [r.name for r in triggered],
        "triggered_count": len(triggered),
    })


@router.get("/dag/status")
def get_dag_status(
    infra=Depends(get_data_infra),
):
    """获取 DAG 引擎状态"""
    queue_items = infra.dag._queue.peek_all()  # noqa: SLF001
    return api_success({
        "queue_size": len(infra.dag._queue),  # noqa: SLF001
        "queue_items": [
            {"asset_id": aid, "priority": p.name}
            for aid, p in queue_items
        ],
        "registered_assets": len(infra.dag._assets),  # noqa: SLF001
    })


@router.post("/factor/compute")
def compute_factor(
    code: str = Query(..., description="股票代码，如 SH.600519"),
    kline_type: str = Query("K_DAY", description="K 线周期"),
    factor_name: Optional[str] = Query(None, description="因子名（None=全部因子）"),
    timeout: float = Query(60.0, ge=1.0, le=300.0, description="超时秒数"),
    infra=Depends(get_data_infra),
):
    """通过数据基础设施层计算因子（Phase 2）。

    自动走 DAG 依赖链：K 线就绪 → 因子计算 → 质量校验 → 血缘记录 → 持久化。
    """
    try:
        result = infra.get_factor(
            code=code,
            kline_type=kline_type,
            factor_name=factor_name,
            timeout=timeout,
        )
        if result is None:
            return api_error(
                ApiErrorCode.BUSINESS_ERROR,
                f"因子计算超时（{timeout}s）",
            )

        # 统计结果
        if hasattr(result, "shape"):
            count = result.shape[0] if len(result.shape) > 0 else 0
        else:
            count = len(result) if result is not None else 0

        return api_success({
            "code": code,
            "kline_type": kline_type,
            "factor_name": factor_name,
            "row_count": count,
            "asset_id": f"factor:{code}:{kline_type}:{factor_name}" if factor_name else f"factor:{code}:{kline_type}",
        })
    except Exception as e:
        return api_error(
            ApiErrorCode.BUSINESS_ERROR,
            f"因子计算失败: {e}",
        )
