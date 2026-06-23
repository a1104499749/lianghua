"""
可观测中心实现（Phase 3b — ObservabilityCenterImpl）

实现 ObservabilityCenter Protocol，提供完整的可观测性功能：
- 指标收集与统计（滑动窗口）
- 告警规则引擎（P0/P1/P2 三级告警）
- 资产健康度管理
- 告警订阅与通知
- 告警去重（5 分钟内不重复）

内存存储，线程安全。
"""
from __future__ import annotations

import logging
import threading
import time
from collections import deque
from datetime import datetime
from typing import Any, Callable, Deque, Dict, List, Optional

logger = logging.getLogger(__name__)

from data_infrastructure.observability.center import AlertLevel, ObservabilityCenter

# 滑动窗口大小：最近 100 个数据点
DEFAULT_WINDOW_SIZE = 100

# 告警去重时间窗口（秒）：5 分钟
ALERT_DEDUP_WINDOW = 300


# ────────── 告警规则阈值 ──────────

# P0（严重）阈值
P0_THRESHOLDS = {
    "data_source_unavailable": True,  # 数据源不可用
    "validation_pass_rate_min": 0.95,  # 校验通过率 < 95%
    "dag_deadlock": True,  # DAG 死锁
}

# P1（警告）阈值
P1_THRESHOLDS = {
    "latency_seconds_max": 5.0,  # 延迟 > 5s
    "hit_rate_min": 0.70,  # 命中率 < 70%
    "task_failure_rate_max": 0.02,  # 任务失败率 > 2%
}

# P2（提示）阈值
P2_THRESHOLDS = {
    "single_task_failure": True,  # 单任务失败
    "quality_score_min": 80.0,  # 质量评分 < 80
}


class _MetricWindow:
    """指标滑动窗口

    维护最近 N 个数据点，支持平均值、最新值等统计。
    """

    def __init__(self, window_size: int = DEFAULT_WINDOW_SIZE) -> None:
        self._window_size = window_size
        self._values: Deque[float] = deque(maxlen=window_size)
        self._timestamps: Deque[float] = deque(maxlen=window_size)
        self._sum: float = 0.0
        self._count: int = 0

    def record(self, value: float) -> None:
        """记录一个数据点"""
        # 如果队列已满，减去被弹出的值
        if len(self._values) >= self._window_size:
            self._sum -= self._values[0]
        else:
            self._count += 1

        self._values.append(value)
        self._timestamps.append(time.time())
        self._sum += value

    @property
    def latest(self) -> Optional[float]:
        """最新值"""
        if not self._values:
            return None
        return self._values[-1]

    @property
    def average(self) -> float:
        """平均值"""
        if self._count == 0:
            return 0.0
        return self._sum / self._count

    @property
    def count(self) -> int:
        """数据点数量"""
        return self._count

    @property
    def min(self) -> Optional[float]:
        """最小值"""
        if not self._values:
            return None
        return min(self._values)

    @property
    def max(self) -> Optional[float]:
        """最大值"""
        if not self._values:
            return None
        return max(self._values)

    def clear(self) -> None:
        """清空窗口"""
        self._values.clear()
        self._timestamps.clear()
        self._sum = 0.0
        self._count = 0


class _AssetHealth:
    """资产健康状态"""

    def __init__(self, asset_id: str) -> None:
        self.asset_id = asset_id
        self.status: str = "unknown"  # ready / stale / error / unknown
        self.quality_score: float = 0.0
        self.last_updated: Optional[datetime] = None
        self.version: int = 0
        self.error_message: str = ""
        self.load_count: int = 0
        self.error_count: int = 0
        self.avg_load_time_ms: float = 0.0


class _AlertRecord:
    """告警记录"""

    def __init__(
        self,
        level: str,
        alert_type: str,
        message: str,
        details: Dict[str, Any],
        timestamp: float,
    ) -> None:
        self.level = level
        self.alert_type = alert_type
        self.message = message
        self.details = details
        self.timestamp = timestamp

    def to_dict(self) -> Dict[str, Any]:
        return {
            "level": self.level,
            "type": self.alert_type,
            "message": self.message,
            "details": self.details,
            "timestamp": datetime.fromtimestamp(self.timestamp).isoformat(),
            "timestamp_epoch": self.timestamp,
        }


class ObservabilityCenterImpl:
    """可观测中心实现（Phase 3b）

    功能：
    1. 指标收集：滑动窗口统计各类指标
    2. 告警规则引擎：P0/P1/P2 三级告警
    3. 资产健康度：每个资产的健康状况
    4. 告警订阅：支持回调订阅
    5. 告警去重：相同告警 5 分钟内不重复触发

    线程安全：所有公共方法均加锁保护。
    """

    def __init__(
        self,
        window_size: int = DEFAULT_WINDOW_SIZE,
        alert_dedup_window: int = ALERT_DEDUP_WINDOW,
    ) -> None:
        """初始化可观测中心

        Args:
            window_size: 滑动窗口大小（数据点数量）
            alert_dedup_window: 告警去重时间窗口（秒）
        """
        self._window_size = window_size
        self._alert_dedup_window = alert_dedup_window

        # 指标存储：{metric_name: _MetricWindow}
        self._metrics: Dict[str, _MetricWindow] = {}

        # 按标签分组的指标：{(metric_name, tag_key): _MetricWindow}
        self._tagged_metrics: Dict[str, _MetricWindow] = {}

        # 资产健康度：{asset_id: _AssetHealth}
        self._asset_health: Dict[str, _AssetHealth] = {}

        # 告警历史：最近的告警列表（保留最近 1000 条）
        self._alert_history: Deque[_AlertRecord] = deque(maxlen=1000)

        # 告警去重记录：{alert_key: last_timestamp}
        self._alert_dedup: Dict[str, float] = {}

        # 告警订阅回调列表
        self._subscribers: List[Callable[[str, str, Dict[str, Any]], None]] = []

        # 锁
        self._lock = threading.RLock()

        # 初始化核心指标
        self._init_core_metrics()

        logger.debug("[ObservabilityCenter] 可观测中心已初始化")

    def _init_core_metrics(self) -> None:
        """初始化核心指标窗口"""
        core_metrics = [
            "health_score",
            "cache_hit_rate_l1",
            "cache_hit_rate_l2",
            "cache_hit_rate_l3",
            "cache_hit_rate_overall",
            "task_success_rate",
            "task_failure_rate",
            "avg_load_time_ms",
            "validation_pass_rate",
            "dag_schedule_delay_ms",
        ]
        for metric in core_metrics:
            self._metrics[metric] = _MetricWindow(self._window_size)

        # 设置初始健康度为 100
        self._metrics["health_score"].record(100.0)

    # ────────── 健康度评分 ──────────

    def get_health_score(self) -> float:
        """获取整体健康度评分（0-100）

        综合各子系统的健康状况计算整体得分。

        Returns:
            健康度评分（0-100）
        """
        with self._lock:
            metric = self._metrics.get("health_score")
            if metric is None or metric.latest is None:
                return 100.0
            return round(metric.latest, 2)

    def _compute_health_score(self) -> float:
        """计算整体健康度评分（内部方法，调用方需持锁）

        基于各子指标加权计算：
        - 任务成功率（30%）
        - 缓存命中率（20%）
        - 校验通过率（25%）
        - 调度延迟（15%）
        - 资产健康率（10%）

        Returns:
            健康度评分（0-100）
        """
        score = 0.0
        weights = {
            "task_success": 0.30,
            "cache_hit": 0.20,
            "validation": 0.25,
            "schedule_delay": 0.15,
            "asset_health": 0.10,
        }

        # 任务成功率
        success_rate = self._get_metric_avg("task_success_rate")
        score += min(1.0, success_rate) * 100 * weights["task_success"]

        # 缓存命中率
        hit_rate = self._get_metric_avg("cache_hit_rate_overall")
        score += min(1.0, hit_rate) * 100 * weights["cache_hit"]

        # 校验通过率
        pass_rate = self._get_metric_avg("validation_pass_rate")
        score += min(1.0, pass_rate) * 100 * weights["validation"]

        # 调度延迟（越低越好，500ms 以内满分）
        delay_ms = self._get_metric_avg("dag_schedule_delay_ms")
        delay_score = max(0.0, 1.0 - delay_ms / 500.0) if delay_ms > 0 else 1.0
        score += delay_score * 100 * weights["schedule_delay"]

        # 资产健康率
        asset_health_rate = self._compute_asset_health_rate()
        score += asset_health_rate * 100 * weights["asset_health"]

        return round(max(0.0, min(100.0, score)), 2)

    def _get_metric_avg(self, metric_name: str) -> float:
        """获取指标平均值（内部方法，调用方需持锁）"""
        metric = self._metrics.get(metric_name)
        if metric is None:
            return 0.0
        return metric.average

    def _compute_asset_health_rate(self) -> float:
        """计算资产健康率（内部方法，调用方需持锁）"""
        if not self._asset_health:
            return 1.0  # 没有资产时视为健康

        total = len(self._asset_health)
        healthy = sum(
            1 for h in self._asset_health.values()
            if h.status == "ready"
        )
        return healthy / total if total > 0 else 1.0

    # ────────── 指标管理 ──────────

    def get_metrics(self) -> Dict[str, Any]:
        """获取所有监控指标

        Returns:
            所有指标的字典 {metric_name: {latest, avg, min, max, count}}
        """
        with self._lock:
            result: Dict[str, Any] = {}
            for name, window in self._metrics.items():
                result[name] = {
                    "latest": window.latest,
                    "average": round(window.average, 4) if window.count > 0 else 0.0,
                    "min": window.min,
                    "max": window.max,
                    "count": window.count,
                }
            return result

    def get_metric(self, metric_name: str) -> Optional[float]:
        """获取指定指标的最新值

        Args:
            metric_name: 指标名称

        Returns:
            指标值，不存在则返回 None
        """
        with self._lock:
            metric = self._metrics.get(metric_name)
            if metric is None:
                return None
            return metric.latest

    def record_metric(
        self,
        metric_name: str,
        value: float,
        tags: Optional[Dict[str, str]] = None,
    ) -> None:
        """记录指标值

        Args:
            metric_name: 指标名称
            value: 指标值
            tags: 指标标签（用于维度过滤）
        """
        with self._lock:
            # 主指标
            if metric_name not in self._metrics:
                self._metrics[metric_name] = _MetricWindow(self._window_size)
            self._metrics[metric_name].record(value)

            # 按标签分组的指标
            if tags:
                for tag_key, tag_value in tags.items():
                    tagged_name = f"{metric_name}#{tag_key}={tag_value}"
                    if tagged_name not in self._tagged_metrics:
                        self._tagged_metrics[tagged_name] = _MetricWindow(self._window_size)
                    self._tagged_metrics[tagged_name].record(value)

            # 重新计算健康度
            health_score = self._compute_health_score()
            self._metrics["health_score"].record(health_score)

            # 检查告警规则
            self._check_alert_rules(metric_name, value)

    # ────────── 告警管理 ──────────

    def subscribe_alerts(
        self,
        callback: Callable[[str, str, Dict[str, Any]], None],
    ) -> None:
        """订阅告警

        Args:
            callback: 告警回调函数，签名为 callback(level, alert_type, details)
        """
        with self._lock:
            self._subscribers.append(callback)

    def unsubscribe_alerts(
        self,
        callback: Callable[[str, str, Dict[str, Any]], None],
    ) -> bool:
        """取消订阅告警

        Args:
            callback: 要取消的回调函数

        Returns:
            是否成功取消
        """
        with self._lock:
            try:
                self._subscribers.remove(callback)
                return True
            except ValueError:
                return False

    def get_recent_alerts(self, limit: int = 20) -> List[Dict[str, Any]]:
        """获取最近的告警列表

        Args:
            limit: 返回数量限制

        Returns:
            告警列表，每条为字典格式，按时间倒序排列
        """
        with self._lock:
            alerts = list(self._alert_history)
            # 按时间倒序
            alerts.sort(key=lambda a: a.timestamp, reverse=True)
            return [a.to_dict() for a in alerts[:limit]]

    def _trigger_alert(
        self,
        level: str,
        alert_type: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """触发告警（内部方法，调用方需持锁）

        包含去重逻辑：相同类型的告警在去重窗口内不重复触发。

        Args:
            level: 告警级别（p0/p1/p2）
            alert_type: 告警类型
            message: 告警消息
            details: 告警详情
        """
        details = details or {}

        # 去重 key
        dedup_key = f"{level}:{alert_type}"
        now = time.time()

        # 检查去重
        last_triggered = self._alert_dedup.get(dedup_key, 0)
        if now - last_triggered < self._alert_dedup_window:
            logger.debug(
                f"[ObservabilityCenter] 告警去重: {dedup_key} "
                f"(上次触发: {now - last_triggered:.1f}s 前)"
            )
            return

        # 更新去重时间
        self._alert_dedup[dedup_key] = now

        # 记录告警
        record = _AlertRecord(
            level=level,
            alert_type=alert_type,
            message=message,
            details=details,
            timestamp=now,
        )
        self._alert_history.append(record)

        logger.warning(
            f"[ObservabilityCenter] 告警触发 [{level.upper()}] "
            f"{alert_type}: {message}"
        )

        # 通知订阅者（在锁外调用，避免阻塞）
        subscribers = list(self._subscribers)

        # 由于调用方持锁，这里直接调用（回调应该是轻量级的）
        # 注意：仍然在锁内，假设回调是轻量级的
        for cb in subscribers:
            try:
                cb(level, alert_type, {
                    "message": message,
                    "details": details,
                    "timestamp": now,
                })
            except Exception as e:
                logger.warning(
                    f"[ObservabilityCenter] 告警回调异常: {e}"
                )

    def _check_alert_rules(self, metric_name: str, value: float) -> None:
        """检查告警规则（内部方法，调用方需持锁）

        Args:
            metric_name: 指标名称
            value: 指标最新值
        """
        # P0 级告警
        if metric_name == "validation_pass_rate" and value < P0_THRESHOLDS["validation_pass_rate_min"]:
            self._trigger_alert(
                level=AlertLevel.P0,
                alert_type="validation_pass_rate_low",
                message=f"校验通过率过低: {value*100:.1f}% (阈值: {P0_THRESHOLDS['validation_pass_rate_min']*100:.0f}%)",
                details={"current": value, "threshold": P0_THRESHOLDS["validation_pass_rate_min"]},
            )

        # P1 级告警
        if metric_name == "dag_schedule_delay_ms" and value / 1000.0 > P1_THRESHOLDS["latency_seconds_max"]:
            self._trigger_alert(
                level=AlertLevel.P1,
                alert_type="schedule_delay_high",
                message=f"DAG 调度延迟过高: {value:.0f}ms (阈值: {P1_THRESHOLDS['latency_seconds_max']*1000:.0f}ms)",
                details={"current_ms": value, "threshold_ms": P1_THRESHOLDS["latency_seconds_max"] * 1000},
            )

        if metric_name == "cache_hit_rate_overall" and value < P1_THRESHOLDS["hit_rate_min"]:
            self._trigger_alert(
                level=AlertLevel.P1,
                alert_type="cache_hit_rate_low",
                message=f"缓存命中率过低: {value*100:.1f}% (阈值: {P1_THRESHOLDS['hit_rate_min']*100:.0f}%)",
                details={"current": value, "threshold": P1_THRESHOLDS["hit_rate_min"]},
            )

        if metric_name == "task_failure_rate" and value > P1_THRESHOLDS["task_failure_rate_max"]:
            self._trigger_alert(
                level=AlertLevel.P1,
                alert_type="task_failure_rate_high",
                message=f"任务失败率过高: {value*100:.1f}% (阈值: {P1_THRESHOLDS['task_failure_rate_max']*100:.1f}%)",
                details={"current": value, "threshold": P1_THRESHOLDS["task_failure_rate_max"]},
            )

        # P2 级告警
        if metric_name == "task_failure_rate" and value > 0:
            # 有失败任务时触发 P2
            self._trigger_alert(
                level=AlertLevel.P2,
                alert_type="task_failure",
                message=f"检测到任务失败，失败率: {value*100:.2f}%",
                details={"current": value},
            )

    # ────────── 资产健康度 ──────────

    def get_asset_health(self, asset_id: str) -> Dict[str, Any]:
        """获取指定数据资产的健康状况

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            资产健康状况字典
        """
        with self._lock:
            health = self._asset_health.get(asset_id)
            if health is None:
                # 未记录的资产返回默认状态
                return {
                    "asset_id": asset_id,
                    "status": "unknown",
                    "quality_score": 0.0,
                    "last_updated": None,
                    "version": 0,
                    "error_message": "",
                    "load_count": 0,
                    "error_count": 0,
                    "avg_load_time_ms": 0.0,
                }
            return {
                "asset_id": health.asset_id,
                "status": health.status,
                "quality_score": health.quality_score,
                "last_updated": health.last_updated.isoformat() if health.last_updated else None,
                "version": health.version,
                "error_message": health.error_message,
                "load_count": health.load_count,
                "error_count": health.error_count,
                "avg_load_time_ms": round(health.avg_load_time_ms, 2),
            }

    def update_asset_health(
        self,
        asset_id: str,
        status: str,
        quality_score: Optional[float] = None,
        version: Optional[int] = None,
        error_message: Optional[str] = None,
        load_time_ms: Optional[float] = None,
    ) -> None:
        """更新资产健康状况

        Args:
            asset_id: 数据资产唯一标识
            status: 健康状态（ready / stale / error / unknown）
            quality_score: 质量评分（0-100）
            version: 版本号
            error_message: 错误信息
            load_time_ms: 加载耗时（毫秒）
        """
        with self._lock:
            if asset_id not in self._asset_health:
                self._asset_health[asset_id] = _AssetHealth(asset_id)

            health = self._asset_health[asset_id]
            health.status = status

            if quality_score is not None:
                health.quality_score = quality_score
                # 记录质量评分指标
                self._record_tagged_metric("quality_score", quality_score, {"asset": asset_id})

            if version is not None:
                health.version = version

            if error_message is not None:
                health.error_message = error_message

            if status == "ready":
                health.last_updated = datetime.now()
                health.load_count += 1
                if load_time_ms is not None:
                    # 更新平均加载时间
                    n = health.load_count
                    health.avg_load_time_ms = (
                        (health.avg_load_time_ms * (n - 1) + load_time_ms) / n
                    )
            elif status == "error":
                health.error_count += 1
                if error_message:
                    health.error_message = error_message

            # 重新计算健康度
            health_score = self._compute_health_score()
            self._metrics["health_score"].record(health_score)

            # P2 告警：质量评分 < 80
            if quality_score is not None and quality_score < P2_THRESHOLDS["quality_score_min"]:
                self._trigger_alert(
                    level=AlertLevel.P2,
                    alert_type="low_quality_score",
                    message=f"资产 {asset_id} 质量评分过低: {quality_score:.1f}",
                    details={
                        "asset_id": asset_id,
                        "quality_score": quality_score,
                        "threshold": P2_THRESHOLDS["quality_score_min"],
                    },
                )

    def _record_tagged_metric(
        self, metric_name: str, value: float, tags: Dict[str, str]
    ) -> None:
        """记录带标签的指标（内部方法，调用方需持锁）"""
        for tag_key, tag_value in tags.items():
            tagged_name = f"{metric_name}#{tag_key}={tag_value}"
            if tagged_name not in self._tagged_metrics:
                self._tagged_metrics[tagged_name] = _MetricWindow(self._window_size)
            self._tagged_metrics[tagged_name].record(value)

    # ────────── 统计与诊断 ──────────

    def get_statistics(self) -> Dict[str, Any]:
        """获取可观测中心的统计信息

        Returns:
            统计信息字典
        """
        with self._lock:
            total_assets = len(self._asset_health)
            ready_assets = sum(
                1 for h in self._asset_health.values() if h.status == "ready"
            )
            error_assets = sum(
                1 for h in self._asset_health.values() if h.status == "error"
            )
            stale_assets = sum(
                1 for h in self._asset_health.values() if h.status == "stale"
            )

            return {
                "health_score": self.get_health_score(),
                "total_metrics": len(self._metrics),
                "total_assets": total_assets,
                "ready_assets": ready_assets,
                "error_assets": error_assets,
                "stale_assets": stale_assets,
                "total_alerts": len(self._alert_history),
                "active_subscribers": len(self._subscribers),
                "window_size": self._window_size,
                "alert_dedup_window": self._alert_dedup_window,
            }

    def clear(self) -> None:
        """清空所有数据（用于测试或重置）"""
        with self._lock:
            self._metrics.clear()
            self._tagged_metrics.clear()
            self._asset_health.clear()
            self._alert_history.clear()
            self._alert_dedup.clear()
            self._init_core_metrics()
