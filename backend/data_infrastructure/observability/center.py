"""可观测中心接口与实现。

让数据状态透明化，问题主动发现、主动告警。

监控指标体系：
- 数据健康：质量校验覆盖率/通过率、数据时效性
- 系统性能：各层缓存命中率、回源率
- 任务状态：任务成功率、队列等待时间

告警机制：
- P0 严重：数据源不可用、校验通过率 < 95% → 系统通知+弹窗
- P1 警告：延迟 > 5s、命中率 < 70% → 通知栏
- P2 提示：单任务失败 → 日志
"""
from __future__ import annotations

import logging
import threading
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Callable, Optional, Protocol

logger = logging.getLogger(__name__)


class AlertLevel(str, Enum):
    """告警级别。"""

    P0_CRITICAL = "p0"
    P1_WARNING = "p1"
    P2_INFO = "p2"


@dataclass
class HealthMetric:
    """健康度指标。"""

    name: str
    value: float
    threshold: float
    unit: str = ""
    timestamp: datetime = field(default_factory=datetime.now)

    @property
    def healthy(self) -> bool:
        return self.value >= self.threshold


class ObservabilityCenter(Protocol):
    """可观测中心接口。"""

    def record_metric(self, name: str, value: float, unit: str = "") -> None:
        """记录指标"""
        ...

    def get_metric(self, name: str) -> Optional[HealthMetric]:
        """获取最新指标"""
        ...

    def get_all_metrics(self) -> dict[str, HealthMetric]:
        """获取所有指标"""
        ...

    def get_health_score(self) -> float:
        """获取综合健康评分（0-100）"""
        ...

    def raise_alert(
        self, level: AlertLevel, message: str, source: str = ""
    ) -> None:
        """触发告警"""
        ...

    def subscribe_alerts(
        self, handler: Callable[[AlertLevel, str], None]
    ) -> Callable[[], None]:
        """订阅告警"""
        ...

    def get_recent_alerts(self, limit: int = 50) -> list[dict]:
        """获取最近告警"""
        ...


class ObservabilityCenterImpl:
    """可观测中心实现。"""

    # 指标健康阈值
    THRESHOLDS: dict[str, float] = {
        "quality_pass_rate": 99.0,
        "quality_coverage": 100.0,
        "l1_hit_rate": 90.0,
        "l2_hit_rate": 80.0,
        "overall_hit_rate": 95.0,
        "task_success_rate": 99.0,
        "realtime_latency_ms": 1000.0,
    }

    def __init__(self, alert_history_size: int = 200) -> None:
        self._metrics: dict[str, HealthMetric] = {}
        self._metric_history: dict[str, deque] = defaultdict(
            lambda: deque(maxlen=100)
        )
        self._alerts: deque = deque(maxlen=alert_history_size)
        self._alert_handlers: list[Callable[[AlertLevel, str], None]] = []
        self._lock = threading.Lock()
        self._last_alert_logged: dict[str, datetime] = {}
        self._ALERT_COOLDOWN_SECONDS = 300

    def record_metric(self, name: str, value: float, unit: str = "") -> None:
        threshold = self.THRESHOLDS.get(name, 0.0)
        metric = HealthMetric(
            name=name,
            value=value,
            threshold=threshold,
            unit=unit,
        )
        with self._lock:
            self._metrics[name] = metric
            self._metric_history[name].append(
                (datetime.now(), value)
            )

        # 自动告警
        if threshold > 0:
            if name in ("quality_pass_rate", "task_success_rate") and value < threshold:
                self.raise_alert(
                    AlertLevel.P0_CRITICAL,
                    f"{name} 低于阈值: {value:.1f} < {threshold:.1f}",
                )
            elif name in ("l1_hit_rate", "l2_hit_rate", "overall_hit_rate") and value < threshold * 0.7:
                self.raise_alert(
                    AlertLevel.P1_WARNING,
                    f"{name} 命中率过低: {value:.1f}%",
                )

    def get_metric(self, name: str) -> Optional[HealthMetric]:
        with self._lock:
            return self._metrics.get(name)

    def get_all_metrics(self) -> dict[str, HealthMetric]:
        with self._lock:
            return dict(self._metrics)

    def get_health_score(self) -> float:
        """综合健康评分：各关键指标加权平均。"""
        with self._lock:
            metrics = dict(self._metrics)

        if not metrics:
            return 100.0

        weights = {
            "quality_pass_rate": 0.3,
            "overall_hit_rate": 0.2,
            "task_success_rate": 0.2,
            "l1_hit_rate": 0.1,
            "l2_hit_rate": 0.1,
            "quality_coverage": 0.1,
        }

        score = 0.0
        total_weight = 0.0
        for name, weight in weights.items():
            if name in metrics:
                m = metrics[name]
                if m.threshold > 0:
                    ratio = min(m.value / m.threshold, 1.0)
                else:
                    ratio = 1.0 if m.value > 0 else 0.0
                score += ratio * weight * 100
                total_weight += weight

        return score / total_weight if total_weight > 0 else 100.0

    def raise_alert(
        self, level: AlertLevel, message: str, source: str = ""
    ) -> None:
        alert = {
            "level": level.value,
            "message": message,
            "source": source,
            "timestamp": datetime.now().isoformat(),
        }
        now = datetime.now()
        should_log = True
        with self._lock:
            self._alerts.append(alert)
            handlers = list(self._alert_handlers)
            dedup_key = f"{level.value}:{message}"
            last = self._last_alert_logged.get(dedup_key)
            if last is not None and (now - last).total_seconds() < self._ALERT_COOLDOWN_SECONDS:
                should_log = False
            else:
                self._last_alert_logged[dedup_key] = now

        for handler in handlers:
            try:
                handler(level, message)
            except Exception as e:  # noqa: BLE001
                logger.warning("[observability] 告警 handler 失败: %s", e)

        if not should_log:
            return

        log_level = {
            AlertLevel.P0_CRITICAL: logging.ERROR,
            AlertLevel.P1_WARNING: logging.WARNING,
            AlertLevel.P2_INFO: logging.INFO,
        }[level]
        logger.log(log_level, "[alert:%s] %s (source=%s)", level.value, message, source)

    def subscribe_alerts(
        self, handler: Callable[[AlertLevel, str], None]
    ) -> Callable[[], None]:
        with self._lock:
            self._alert_handlers.append(handler)

        def unsubscribe() -> None:
            with self._lock:
                if handler in self._alert_handlers:
                    self._alert_handlers.remove(handler)

        return unsubscribe

    def get_recent_alerts(self, limit: int = 50) -> list[dict]:
        with self._lock:
            return list(self._alerts)[-limit:]
