"""可观测中心指标收集器。

从各引擎（QualityEngine / CacheManager / DAGEngine）收集指标，
统一上报到 ObservabilityCenter，让数据状态透明化。

收集的指标：
- quality_pass_rate: 质量校验通过率（%）
- quality_coverage: 质量校验覆盖率（已注册校验器的类型数 / 总类型数）
- l1_hit_rate / l2_hit_rate / overall_hit_rate: 缓存命中率（%）
- task_success_rate: 任务成功率（%）
- realtime_latency_ms: 实时行情延迟（ms）

设计原则：
- 拉取式收集（pull-based），不侵入各引擎内部
- 容错：任一引擎不可用不影响其他指标收集
- 轻量：纯内存计算，无 IO
"""
from __future__ import annotations

import logging
from typing import Any, Optional, Protocol

from data_infrastructure.assets.base import AssetType
from data_infrastructure.cache.manager import CacheLevel
from data_infrastructure.observability.center import (
    AlertLevel,
    ObservabilityCenter,
    ObservabilityCenterImpl,
)

logger = logging.getLogger(__name__)

# 数据资产类型总数（用于计算覆盖率）
_TOTAL_ASSET_TYPES = len(AssetType)


def _normalize_hit_rate(value: float) -> float:
    """将命中率归一化到 0-100 范围。

    - 0.0-1.0 视为小数比例，乘以 100
    - 0-100 直接使用
    - 异常值（>100 或 <0）截断到 0-100
    """
    v = float(value)
    if 0 <= v <= 1:
        return v * 100
    if v < 0:
        return 0.0
    if v > 100:
        return 100.0
    return v


class MetricsSource(Protocol):
    """指标源协议（鸭子类型，各引擎实现所需方法即可）。"""

    def get_quality_events(self, limit: int = ...) -> list[dict]:
        """获取最近质量事件。"""
        ...

    def get_quality_coverage(self) -> dict[str, int]:
        """获取质量校验覆盖情况。"""
        ...


class MetricsCollector:
    """指标收集器。

    从注入的各引擎拉取指标，上报到 ObservabilityCenter。
    各引擎为可选注入，缺失时跳过对应指标。
    """

    def __init__(
        self,
        observability: ObservabilityCenter,
        quality_engine: Optional[Any] = None,
        cache_manager: Optional[Any] = None,
        dag_engine: Optional[Any] = None,
    ) -> None:
        """
        Args:
            observability: 可观测中心（必填）
            quality_engine: 质量引擎（可选，需实现 get_quality_events/get_quality_coverage）
            cache_manager: 缓存管理器（可选，需实现 get_hit_rate）
            dag_engine: DAG 引擎（可选，需实现 get_task_stats）
        """
        self._obs = observability
        self._quality = quality_engine
        self._cache = cache_manager
        self._dag = dag_engine

    def collect_all(self) -> dict[str, float]:
        """收集所有指标并上报到 ObservabilityCenter。

        Returns:
            指标名 -> 值 的字典
        """
        metrics: dict[str, float] = {}

        # 1. 质量指标
        quality_metrics = self._collect_quality_metrics()
        metrics.update(quality_metrics)

        # 2. 缓存指标
        cache_metrics = self._collect_cache_metrics()
        metrics.update(cache_metrics)

        # 3. 任务指标
        task_metrics = self._collect_task_metrics()
        metrics.update(task_metrics)

        # 上报到可观测中心
        for name, value in metrics.items():
            unit = "%" if "rate" in name or "coverage" in name else ""
            if "latency" in name:
                unit = "ms"
            try:
                self._obs.record_metric(name, value, unit)
            except Exception as e:  # noqa: BLE001
                logger.warning("[metrics] 上报指标 %s 失败: %s", name, e)

        return metrics

    def _collect_quality_metrics(self) -> dict[str, float]:
        """收集质量指标。"""
        metrics: dict[str, float] = {}
        if self._quality is None:
            return metrics

        # 质量校验通过率
        try:
            events = self._quality.get_quality_events(limit=200)
            if events:
                passed_count = sum(1 for e in events if e.get("passed"))
                pass_rate = passed_count / len(events) * 100.0
                metrics["quality_pass_rate"] = pass_rate
        except Exception as e:  # noqa: BLE001
            logger.debug("[metrics] 质量通过率收集失败: %s", e)

        # 质量校验覆盖率
        try:
            coverage = self._quality.get_quality_coverage()
            covered_types = len(coverage)
            metrics["quality_coverage"] = covered_types / _TOTAL_ASSET_TYPES * 100.0
        except Exception as e:  # noqa: BLE001
            logger.debug("[metrics] 质量覆盖率收集失败: %s", e)

        return metrics

    def _collect_cache_metrics(self) -> dict[str, float]:
        """收集缓存指标。"""
        metrics: dict[str, float] = {}
        if self._cache is None:
            return metrics

        try:
            # CacheManager 应实现 get_hit_rate(level) 方法
            if hasattr(self._cache, "get_hit_rate"):
                l1 = self._cache.get_hit_rate(CacheLevel.L1_MEMORY)
                l2 = self._cache.get_hit_rate(CacheLevel.L2_DISK)
                overall = self._cache.get_hit_rate(None)
                if l1 is not None:
                    metrics["l1_hit_rate"] = _normalize_hit_rate(float(l1))
                if l2 is not None:
                    metrics["l2_hit_rate"] = _normalize_hit_rate(float(l2))
                if overall is not None:
                    metrics["overall_hit_rate"] = _normalize_hit_rate(float(overall))
        except Exception as e:  # noqa: BLE001
            logger.debug("[metrics] 缓存指标收集失败: %s", e)

        return metrics

    def _collect_task_metrics(self) -> dict[str, float]:
        """收集任务指标。"""
        metrics: dict[str, float] = {}
        if self._dag is None:
            return metrics

        try:
            # DAGEngine 应实现 get_task_stats() 方法
            if hasattr(self._dag, "get_task_stats"):
                stats = self._dag.get_task_stats()
                if isinstance(stats, dict):
                    total = stats.get("total", 0)
                    success = stats.get("success", 0)
                    if total > 0:
                        metrics["task_success_rate"] = success / total * 100.0
        except Exception as e:  # noqa: BLE001
            logger.debug("[metrics] 任务指标收集失败: %s", e)

        return metrics

    def get_snapshot(self) -> dict[str, Any]:
        """获取当前指标快照（含健康评分）。

        Returns:
            {
                "health_score": float,
                "metrics": {name: {value, threshold, unit, healthy}},
                "quality_coverage": {asset_type: validator_count},
                "quality_events": [...],
                "alerts": [...],
            }
        """
        # 先收集最新指标
        self.collect_all()

        all_metrics = self._obs.get_all_metrics()
        metrics_snapshot: dict[str, Any] = {}
        for name, m in all_metrics.items():
            metrics_snapshot[name] = {
                "value": m.value,
                "threshold": m.threshold,
                "unit": m.unit,
                "healthy": m.healthy,
            }

        # 质量覆盖率详情
        quality_coverage: dict[str, int] = {}
        if self._quality is not None:
            try:
                quality_coverage = self._quality.get_quality_coverage()
            except Exception as e:  # noqa: BLE001
                logger.debug("[snapshot] 质量覆盖率收集失败: %s", e)

        # 质量事件
        quality_events: list[dict] = []
        if self._quality is not None:
            try:
                quality_events = self._quality.get_quality_events(limit=20)
            except Exception as e:  # noqa: BLE001
                logger.debug("[snapshot] 质量事件收集失败: %s", e)

        # 最近告警
        alerts: list[dict] = []
        try:
            alerts = self._obs.get_recent_alerts(limit=20)
        except Exception as e:  # noqa: BLE001
            logger.debug("[snapshot] 最近告警收集失败: %s", e)

        return {
            "health_score": self._obs.get_health_score(),
            "metrics": metrics_snapshot,
            "quality_coverage": quality_coverage,
            "quality_events": quality_events,
            "alerts": alerts,
        }
