"""
ObservabilityCenterImpl 测试（Phase 3b）

验证可观测中心实现的完整功能：
- 健康度评分
- 指标收集与统计
- 告警规则触发（P0/P1/P2）
- 告警去重
- 资产健康度查询
- 订阅/取消订阅
- 线程安全
"""
from __future__ import annotations

import threading
import time
from typing import Any, Dict

import pytest

from data_infrastructure.observability.center import AlertLevel
from data_infrastructure.observability.impl import ObservabilityCenterImpl


@pytest.fixture
def center() -> ObservabilityCenterImpl:
    """可观测中心 fixture"""
    return ObservabilityCenterImpl(window_size=50, alert_dedup_window=1)


class TestHealthScore:
    """健康度评分测试"""

    def test_initial_health_score_is_100(self, center: ObservabilityCenterImpl) -> None:
        """初始健康度为 100"""
        assert center.get_health_score() == 100.0

    def test_health_score_range(self, center: ObservabilityCenterImpl) -> None:
        """健康度在 0-100 范围内"""
        score = center.get_health_score()
        assert 0.0 <= score <= 100.0

    def test_health_score_decreases_with_bad_metrics(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """指标变差时健康度下降"""
        initial = center.get_health_score()
        # 记录很差的任务成功率
        for _ in range(10):
            center.record_metric("task_success_rate", 0.5)
        # 再记录一些校验通过率低的指标
        for _ in range(10):
            center.record_metric("validation_pass_rate", 0.8)
        new_score = center.get_health_score()
        assert new_score < initial

    def test_health_score_roundtrip(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """记录好的指标后健康度仍然较高"""
        for _ in range(20):
            center.record_metric("task_success_rate", 0.99)
            center.record_metric("validation_pass_rate", 0.99)
            center.record_metric("cache_hit_rate_overall", 0.90)
        score = center.get_health_score()
        assert score > 80.0


class TestMetrics:
    """指标收集测试"""

    def test_record_and_get_metric(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """记录指标并获取最新值"""
        center.record_metric("test_metric", 42.0)
        assert center.get_metric("test_metric") == 42.0

    def test_get_metric_nonexistent_returns_none(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """不存在的指标返回 None"""
        assert center.get_metric("nonexistent") is None

    def test_get_metrics_returns_dict(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """get_metrics 返回字典"""
        center.record_metric("custom", 10.0)
        metrics = center.get_metrics()
        assert isinstance(metrics, dict)
        assert "custom" in metrics
        assert metrics["custom"]["latest"] == 10.0

    def test_metric_average(self, center: ObservabilityCenterImpl) -> None:
        """指标平均值正确"""
        for i in range(1, 11):
            center.record_metric("avg_test", float(i))
        metrics = center.get_metrics()
        assert "avg_test" in metrics
        # 1+2+...+10 = 55, 平均值 = 5.5
        assert abs(metrics["avg_test"]["average"] - 5.5) < 0.01

    def test_metric_with_tags(self, center: ObservabilityCenterImpl) -> None:
        """带标签的指标记录"""
        center.record_metric("load_time", 100.0, tags={"asset_type": "kline"})
        center.record_metric("load_time", 200.0, tags={"asset_type": "factor"})
        # 主指标应该有两个数据点
        metrics = center.get_metrics()
        assert metrics["load_time"]["count"] == 2
        assert abs(metrics["load_time"]["average"] - 150.0) < 0.01

    def test_metric_min_max(self, center: ObservabilityCenterImpl) -> None:
        """指标 min/max 正确"""
        values = [10.0, 50.0, 30.0, 90.0, 20.0]
        for v in values:
            center.record_metric("minmax_test", v)
        metrics = center.get_metrics()
        assert metrics["minmax_test"]["min"] == 10.0
        assert metrics["minmax_test"]["max"] == 90.0

    def test_metric_window_size(self, center: ObservabilityCenterImpl) -> None:
        """滑动窗口大小限制"""
        # 记录 100 个数据点，窗口大小为 50
        for i in range(100):
            center.record_metric("window_test", float(i))
        metrics = center.get_metrics()
        # 应该只有最近 50 个点
        assert metrics["window_test"]["count"] == 50
        # 最新值应该是 99
        assert metrics["window_test"]["latest"] == 99.0
        # 平均值应该是 50+51+...+99 / 50 = 74.5
        assert abs(metrics["window_test"]["average"] - 74.5) < 0.1


class TestAlertRules:
    """告警规则测试"""

    def test_p1_low_cache_hit_rate(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """缓存命中率低触发 P1 告警"""
        # 先记录一些正常数据建立基线
        for _ in range(5):
            center.record_metric("cache_hit_rate_overall", 0.80)

        # 记录低命中率
        center.record_metric("cache_hit_rate_overall", 0.50)

        alerts = center.get_recent_alerts(limit=10)
        # 应该有 cache_hit_rate_low 告警
        hit_rate_alerts = [
            a for a in alerts if a["type"] == "cache_hit_rate_low"
        ]
        assert len(hit_rate_alerts) > 0
        assert hit_rate_alerts[0]["level"] == AlertLevel.P1

    def test_p1_high_task_failure_rate(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """任务失败率高触发 P1 告警"""
        center.record_metric("task_failure_rate", 0.05)  # 5% > 2% 阈值

        alerts = center.get_recent_alerts(limit=10)
        failure_alerts = [
            a for a in alerts if a["type"] == "task_failure_rate_high"
        ]
        assert len(failure_alerts) > 0
        assert failure_alerts[0]["level"] == AlertLevel.P1

    def test_p0_low_validation_rate(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """校验通过率低触发 P0 告警"""
        center.record_metric("validation_pass_rate", 0.90)  # 90% < 95% 阈值

        alerts = center.get_recent_alerts(limit=10)
        validation_alerts = [
            a for a in alerts if a["type"] == "validation_pass_rate_low"
        ]
        assert len(validation_alerts) > 0
        assert validation_alerts[0]["level"] == AlertLevel.P0

    def test_p1_high_schedule_delay(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """调度延迟高触发 P1 告警"""
        center.record_metric("dag_schedule_delay_ms", 6000.0)  # 6s > 5s 阈值

        alerts = center.get_recent_alerts(limit=10)
        delay_alerts = [
            a for a in alerts if a["type"] == "schedule_delay_high"
        ]
        assert len(delay_alerts) > 0
        assert delay_alerts[0]["level"] == AlertLevel.P1

    def test_p2_task_failure(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """有任务失败触发 P2 告警"""
        center.record_metric("task_failure_rate", 0.005)  # 0.5% > 0

        alerts = center.get_recent_alerts(limit=10)
        p2_alerts = [a for a in alerts if a["level"] == AlertLevel.P2]
        assert len(p2_alerts) > 0


class TestAlertDedup:
    """告警去重测试"""

    def test_same_alert_not_duplicated(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """相同告警在去重窗口内不重复触发"""
        # 触发一次
        center.record_metric("task_failure_rate", 0.05)
        alerts_before = len(center.get_recent_alerts(limit=100))

        # 立即再触发一次
        center.record_metric("task_failure_rate", 0.06)
        alerts_after = len(center.get_recent_alerts(limit=100))

        # 由于去重，应该不会增加相同类型的告警
        # 注意：可能有不同类型的告警，所以只检查 task_failure_rate_high 类型
        failure_alerts = [
            a for a in center.get_recent_alerts(limit=100)
            if a["type"] == "task_failure_rate_high"
        ]
        assert len(failure_alerts) == 1

    def test_alert_triggers_after_dedup_window(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """去重窗口过后可以再次触发"""
        # 使用非常短的去重窗口
        short_center = ObservabilityCenterImpl(alert_dedup_window=0.01)

        # 第一次触发
        short_center.record_metric("task_failure_rate", 0.05)
        alerts_before = len([
            a for a in short_center.get_recent_alerts(limit=100)
            if a["type"] == "task_failure_rate_high"
        ])

        # 等待去重窗口过去
        time.sleep(0.02)

        # 第二次触发
        short_center.record_metric("task_failure_rate", 0.06)
        alerts_after = len([
            a for a in short_center.get_recent_alerts(limit=100)
            if a["type"] == "task_failure_rate_high"
        ])

        assert alerts_after > alerts_before


class TestAssetHealth:
    """资产健康度测试"""

    def test_get_unknown_asset_health(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """未知资产返回 unknown 状态"""
        health = center.get_asset_health("nonexistent")
        assert health["status"] == "unknown"
        assert health["quality_score"] == 0.0

    def test_update_asset_health_ready(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """更新资产健康度为 ready"""
        center.update_asset_health(
            "kline:SH.600519:K_DAY",
            status="ready",
            quality_score=95.0,
            version=1,
            load_time_ms=100.0,
        )
        health = center.get_asset_health("kline:SH.600519:K_DAY")
        assert health["status"] == "ready"
        assert health["quality_score"] == 95.0
        assert health["version"] == 1
        assert health["load_count"] == 1
        assert health["avg_load_time_ms"] == 100.0

    def test_update_asset_health_error(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """更新资产健康度为 error"""
        center.update_asset_health(
            "kline:SH.600519:K_DAY",
            status="error",
            error_message="网络超时",
        )
        health = center.get_asset_health("kline:SH.600519:K_DAY")
        assert health["status"] == "error"
        assert health["error_message"] == "网络超时"
        assert health["error_count"] == 1

    def test_update_asset_health_stale(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """更新资产健康度为 stale"""
        center.update_asset_health(
            "kline:SH.600519:K_DAY",
            status="stale",
        )
        health = center.get_asset_health("kline:SH.600519:K_DAY")
        assert health["status"] == "stale"

    def test_low_quality_triggers_p2_alert(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """低质量评分触发 P2 告警"""
        center.update_asset_health(
            "factor:rsi:SH.600519:K_DAY",
            status="ready",
            quality_score=70.0,  # < 80 阈值
        )
        alerts = center.get_recent_alerts(limit=10)
        quality_alerts = [
            a for a in alerts if a["type"] == "low_quality_score"
        ]
        assert len(quality_alerts) > 0
        assert quality_alerts[0]["level"] == AlertLevel.P2

    def test_avg_load_time_updates(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """平均加载时间正确更新"""
        center.update_asset_health("asset1", "ready", load_time_ms=100.0)
        center.update_asset_health("asset1", "ready", load_time_ms=200.0)
        center.update_asset_health("asset1", "ready", load_time_ms=300.0)

        health = center.get_asset_health("asset1")
        assert health["load_count"] == 3
        # 平均值应为 (100 + 200 + 300) / 3 = 200
        assert abs(health["avg_load_time_ms"] - 200.0) < 0.01


class TestAlertSubscription:
    """告警订阅测试"""

    def test_subscribe_receives_alert(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """订阅后能收到告警"""
        received: list[tuple[str, str, Dict[str, Any]]] = []

        def callback(level: str, alert_type: str, details: Dict[str, Any]) -> None:
            received.append((level, alert_type, details))

        center.subscribe_alerts(callback)
        center.record_metric("validation_pass_rate", 0.90)

        assert len(received) > 0
        assert received[0][0] == AlertLevel.P0

    def test_unsubscribe_stops_receiving(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """取消订阅后不再收到告警"""
        received_center: list[str] = []
        received_short: list[str] = []

        def callback_center(level: str, alert_type: str, details: Dict[str, Any]) -> None:
            received_center.append(alert_type)

        def callback_short(level: str, alert_type: str, details: Dict[str, Any]) -> None:
            received_short.append(alert_type)

        # 订阅 center 并触发告警
        center.subscribe_alerts(callback_center)
        center.record_metric("validation_pass_rate", 0.90)
        count_after_sub = len(received_center)
        assert count_after_sub > 0

        # 取消订阅
        center.unsubscribe_alerts(callback_center)

        # 等待去重窗口过去
        time.sleep(0.02)

        # 用一个新的短去重窗口 center 验证 callback 本身能工作
        short_center = ObservabilityCenterImpl(alert_dedup_window=0.01)
        short_center.subscribe_alerts(callback_short)
        short_center.record_metric("task_failure_rate", 0.05)
        assert len(received_short) > 0  # callback 本身正常

        # 取消订阅后，center 再触发相同告警，received_center 不应增加
        # （因为已取消订阅，即使去重窗口过了也不会收到）
        before_count = len(received_center)
        center.record_metric("cache_hit_rate_overall", 0.5)  # 触发新类型告警
        # 由于已经 unsubscribe，不应该再收到
        assert len(received_center) == before_count

    def test_multiple_subscribers(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """多个订阅者都能收到告警"""
        received1: list[str] = []
        received2: list[str] = []

        def cb1(level: str, alert_type: str, details: Dict[str, Any]) -> None:
            received1.append(alert_type)

        def cb2(level: str, alert_type: str, details: Dict[str, Any]) -> None:
            received2.append(alert_type)

        center.subscribe_alerts(cb1)
        center.subscribe_alerts(cb2)
        center.record_metric("validation_pass_rate", 0.90)

        assert len(received1) > 0
        assert len(received2) > 0

    def test_unsubscribe_nonexistent_returns_false(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """取消不存在的订阅返回 False"""
        def dummy(level, alert_type, details):
            pass

        assert center.unsubscribe_alerts(dummy) is False


class TestRecentAlerts:
    """最近告警查询测试"""

    def test_get_recent_alerts_empty(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """初始时没有告警"""
        alerts = center.get_recent_alerts()
        assert len(alerts) == 0

    def test_get_recent_alerts_limit(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """limit 参数限制返回数量"""
        # 触发多个不同类型的告警
        center.record_metric("validation_pass_rate", 0.90)
        center.record_metric("task_failure_rate", 0.05)
        center.record_metric("cache_hit_rate_overall", 0.50)

        alerts = center.get_recent_alerts(limit=2)
        assert len(alerts) <= 2

    def test_alert_has_all_fields(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """告警包含所有必要字段"""
        center.record_metric("validation_pass_rate", 0.90)
        alerts = center.get_recent_alerts(limit=1)
        assert len(alerts) > 0
        alert = alerts[0]
        assert "level" in alert
        assert "type" in alert
        assert "message" in alert
        assert "details" in alert
        assert "timestamp" in alert


class TestStatistics:
    """统计信息测试"""

    def test_get_statistics(self, center: ObservabilityCenterImpl) -> None:
        """获取统计信息"""
        stats = center.get_statistics()
        assert "health_score" in stats
        assert "total_metrics" in stats
        assert "total_assets" in stats
        assert "total_alerts" in stats
        assert "active_subscribers" in stats

    def test_statistics_update_with_assets(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """资产统计更新"""
        center.update_asset_health("a", "ready")
        center.update_asset_health("b", "ready")
        center.update_asset_health("c", "error")

        stats = center.get_statistics()
        assert stats["total_assets"] == 3
        assert stats["ready_assets"] == 2
        assert stats["error_assets"] == 1


class TestConcurrency:
    """并发安全测试"""

    def test_concurrent_metric_recording(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """并发记录指标不崩溃"""
        errors: list[Exception] = []

        def worker(tid: int) -> None:
            try:
                for i in range(100):
                    center.record_metric(f"metric_{tid}", float(i))
                    center.get_health_score()
                    center.get_metrics()
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=worker, args=(t,)) for t in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"并发错误: {errors}"

    def test_concurrent_asset_health_update(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """并发更新资产健康度不崩溃"""
        errors: list[Exception] = []

        def worker(tid: int) -> None:
            try:
                for i in range(50):
                    asset_id = f"asset_{tid}_{i}"
                    center.update_asset_health(
                        asset_id, "ready", quality_score=90.0
                    )
                    center.get_asset_health(asset_id)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=worker, args=(t,)) for t in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"并发错误: {errors}"


class TestClear:
    """清空重置测试"""

    def test_clear_resets_state(
        self, center: ObservabilityCenterImpl
    ) -> None:
        """clear 清空所有状态"""
        center.record_metric("test", 42.0)
        center.update_asset_health("asset1", "ready")
        center.record_metric("validation_pass_rate", 0.90)

        assert center.get_metric("test") is not None
        assert len(center.get_recent_alerts()) > 0

        center.clear()

        assert center.get_metric("test") is None
        assert len(center.get_recent_alerts()) == 0
        # 健康度应该重置为 100
        assert center.get_health_score() == 100.0
