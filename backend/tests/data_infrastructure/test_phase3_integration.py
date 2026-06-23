"""
Phase 3 集成测试（Phase 3a + Phase 3b）

验证完整的数据基础设施链：
- 完整依赖链：KLINE → FACTOR → SIGNAL → ALERT
- 多依赖：RISK 依赖 KLINE + FACTOR + POSITION
- 可观测中心指标自动更新
- 默认 DAG 引擎注册所有 Provider
"""
from __future__ import annotations

import time

import pytest

from data_infrastructure.assets.base import AssetPriority, AssetStatus, AssetType
from data_infrastructure.dag import create_default_dag_engine
from data_infrastructure.dag.engine import DAGEngineImpl
from data_infrastructure.observability.impl import ObservabilityCenterImpl


def _wait_until(condition, timeout: float = 5.0, interval: float = 0.01) -> bool:
    """等待条件满足"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if condition():
            return True
        time.sleep(interval)
    return False


class MockMarketDataRepo:
    """Mock 市场数据仓储，返回简单的 K 线数据"""

    def get_kline(self, code: str, kline_type: str, adjust: str = "NONE") -> object:
        """返回 mock K 线数据"""
        import pandas as pd

        data = []
        for i in range(50):
            data.append({
                "time_key": f"2024-01-{i+1:02d}",
                "open": 100 + i * 0.5,
                "high": 102 + i * 0.5,
                "low": 98 + i * 0.5,
                "close": 101 + i * 0.5,
                "volume": 10000 + i * 100,
                "turnover": 1000000 + i * 1000,
            })
        return pd.DataFrame(data)


class TestDefaultDagEngine:
    """默认 DAG 引擎测试"""

    def test_create_default_engine_no_params(self) -> None:
        """不传入参数创建默认引擎（不自动启动）"""
        engine = create_default_dag_engine(auto_start=False)
        assert isinstance(engine, DAGEngineImpl)
        engine.stop()

    def test_all_providers_registered(self) -> None:
        """所有 8 类 Provider 都已注册"""
        engine = create_default_dag_engine(auto_start=False)

        # 检查主要资产类型的 provider
        expected_types = [
            AssetType.KLINE.value,
            AssetType.FACTOR.value,
            AssetType.SIGNAL.value,
            AssetType.POSITION.value,
            AssetType.RISK.value,
            AssetType.ALERT.value,
            AssetType.BACKTEST.value,
            AssetType.REALTIME_QUOTE.value,
            AssetType.REALTIME_KLINE.value,
        ]

        for asset_type in expected_types:
            assert engine._providers.has(asset_type), f"Provider {asset_type} 未注册"

        engine.stop()

    def test_type_dependencies_registered(self) -> None:
        """类型依赖关系已注册"""
        engine = create_default_dag_engine(auto_start=False)

        # FACTOR depends on KLINE
        assert AssetType.KLINE.value in engine._type_deps.get(AssetType.FACTOR.value, set())

        # SIGNAL depends on FACTOR
        assert AssetType.FACTOR.value in engine._type_deps.get(AssetType.SIGNAL.value, set())

        # RISK depends on KLINE + FACTOR + POSITION
        risk_deps = engine._type_deps.get(AssetType.RISK.value, set())
        assert AssetType.KLINE.value in risk_deps
        assert AssetType.FACTOR.value in risk_deps
        assert AssetType.POSITION.value in risk_deps

        # ALERT depends on SIGNAL + REALTIME_QUOTE
        alert_deps = engine._type_deps.get(AssetType.ALERT.value, set())
        assert AssetType.SIGNAL.value in alert_deps
        assert AssetType.REALTIME_QUOTE.value in alert_deps

        # BACKTEST depends on KLINE + FACTOR
        backtest_deps = engine._type_deps.get(AssetType.BACKTEST.value, set())
        assert AssetType.KLINE.value in backtest_deps
        assert AssetType.FACTOR.value in backtest_deps

        engine.stop()

    def test_engine_starts_and_stops(self) -> None:
        """引擎可以启动和停止"""
        engine = create_default_dag_engine(auto_start=True)
        assert engine._running is True
        engine.stop()
        assert engine._running is False


class TestDependencyChain:
    """依赖链测试"""

    def test_kline_factor_signal_alert_chain(self) -> None:
        """完整依赖链：KLINE → FACTOR → SIGNAL → ALERT"""
        engine = create_default_dag_engine(auto_start=False)

        # 注册资产依赖
        kline_id = "kline:SH.600519:K_DAY"
        factor_id = "factor:rsi_14:SH.600519:K_DAY"
        signal_id = "signal:rsi_buy:SH.600519:K_DAY"
        alert_id = "alert:rsi_alert"
        realtime_id = "realtime_quote:SH.600519:quote"

        # 注册依赖关系
        engine.register_asset(kline_id)
        engine.register_asset(factor_id, depends_on=[kline_id])
        engine.register_asset(signal_id, depends_on=[factor_id])
        engine.register_asset(alert_id, depends_on=[signal_id, realtime_id])
        engine.register_asset(realtime_id)

        # 启动引擎
        engine.start()

        try:
            # 提交所有资产（从上游到下游）
            engine.submit(kline_id, AssetPriority.P0)
            engine.submit(realtime_id, AssetPriority.P0)
            engine.submit(factor_id, AssetPriority.P0)
            engine.submit(signal_id, AssetPriority.P1)
            engine.submit(alert_id, AssetPriority.P1)

            # 等待最下游就绪
            assert _wait_until(
                lambda: engine.get_asset(alert_id) is not None
                and engine.get_asset(alert_id).status == AssetStatus.READY,
                timeout=5.0,
            ), f"Alert 未就绪，状态: {engine.get_asset(alert_id)}"

            # 验证所有资产都就绪
            for asset_id in [kline_id, factor_id, signal_id, alert_id, realtime_id]:
                asset = engine.get_asset(asset_id)
                assert asset is not None
                assert asset.status == AssetStatus.READY, \
                    f"{asset_id} 状态: {asset.status}"

            # 验证数据存在
            assert engine.get_asset_data(kline_id) is not None
            assert engine.get_asset_data(factor_id) is not None
            assert engine.get_asset_data(signal_id) is not None
            assert engine.get_asset_data(alert_id) is not None
        finally:
            engine.stop()

    def test_risk_multi_dependency(self) -> None:
        """多依赖：RISK 依赖 KLINE + FACTOR + POSITION"""
        engine = create_default_dag_engine(auto_start=False)

        kline_id = "kline:SH.600519:K_DAY"
        factor_id = "factor:rsi_14:SH.600519:K_DAY"
        position_id = "position:default"
        risk_id = "risk:default:SH.600519"

        # 注册依赖
        engine.register_asset(kline_id)
        engine.register_asset(factor_id, depends_on=[kline_id])
        engine.register_asset(position_id)
        engine.register_asset(
            risk_id, depends_on=[kline_id, factor_id, position_id]
        )

        engine.start()

        try:
            # 提交所有资产
            engine.submit(kline_id, AssetPriority.P0)
            engine.submit(position_id, AssetPriority.P0)
            engine.submit(factor_id, AssetPriority.P0)
            engine.submit(risk_id, AssetPriority.P1)

            # 等待风控就绪
            assert _wait_until(
                lambda: engine.get_asset(risk_id) is not None
                and engine.get_asset(risk_id).status == AssetStatus.READY,
                timeout=5.0,
            ), f"Risk 未就绪，状态: {engine.get_asset(risk_id)}"

            # 验证所有依赖都就绪
            for asset_id in [kline_id, factor_id, position_id, risk_id]:
                asset = engine.get_asset(asset_id)
                assert asset is not None
                assert asset.status == AssetStatus.READY, \
                    f"{asset_id} 状态: {asset.status}"

            # 验证风控数据
            risk_data = engine.get_asset_data(risk_id)
            assert risk_data is not None
            assert isinstance(risk_data, dict)
            assert "volatility" in risk_data
        finally:
            engine.stop()

    def test_cascade_invalidation_chain(self) -> None:
        """级联失效传播：上游失效导致下游全部失效"""
        engine = create_default_dag_engine(auto_start=False)

        kline_id = "kline:SH.600519:K_DAY"
        factor_id = "factor:rsi_14:SH.600519:K_DAY"
        signal_id = "signal:rsi_buy:SH.600519:K_DAY"

        engine.register_asset(kline_id)
        engine.register_asset(factor_id, depends_on=[kline_id])
        engine.register_asset(signal_id, depends_on=[factor_id])

        engine.start()

        try:
            # 让所有资产就绪
            engine.submit(kline_id, AssetPriority.P0)
            engine.submit(factor_id, AssetPriority.P0)
            engine.submit(signal_id, AssetPriority.P0)

            assert _wait_until(
                lambda: engine.get_asset(signal_id) is not None
                and engine.get_asset(signal_id).status == AssetStatus.READY,
                timeout=5.0,
            )

            # 失效最上游
            count = engine.invalidate(kline_id, cascade=True)
            assert count >= 3  # 至少 3 个资产被失效

            # 验证所有都变为 STALE
            assert engine.get_asset(kline_id).status == AssetStatus.STALE
            assert engine.get_asset(factor_id).status == AssetStatus.STALE
            assert engine.get_asset(signal_id).status == AssetStatus.STALE
        finally:
            engine.stop()


class TestObservabilityIntegration:
    """可观测中心集成测试"""

    def test_observability_center_with_engine(self) -> None:
        """可观测中心可以与 DAG 引擎配合使用"""
        observability = ObservabilityCenterImpl()
        engine = create_default_dag_engine(
            observability_center=observability,
            auto_start=False,
        )

        # 验证引擎持有可观测中心引用
        assert hasattr(engine, "observability_center")
        assert engine.observability_center is observability  # type: ignore[attr-defined]

        # 记录一些指标
        observability.record_metric("task_success_rate", 0.95)
        observability.record_metric("cache_hit_rate_overall", 0.80)

        # 验证健康度可计算
        score = observability.get_health_score()
        assert 0.0 <= score <= 100.0

        engine.stop()

    def test_asset_health_tracking(self) -> None:
        """资产健康度追踪"""
        observability = ObservabilityCenterImpl()

        # 模拟资产加载
        observability.update_asset_health(
            "kline:SH.600519:K_DAY",
            status="ready",
            quality_score=95.0,
            version=1,
            load_time_ms=150.0,
        )

        observability.update_asset_health(
            "factor:rsi:SH.600519:K_DAY",
            status="ready",
            quality_score=85.0,
            version=1,
            load_time_ms=200.0,
        )

        # 验证资产健康度
        health = observability.get_asset_health("kline:SH.600519:K_DAY")
        assert health["status"] == "ready"
        assert health["quality_score"] == 95.0

        # 验证统计
        stats = observability.get_statistics()
        assert stats["total_assets"] == 2
        assert stats["ready_assets"] == 2

    def test_observability_statistics_complete(self) -> None:
        """可观测中心统计信息完整"""
        observability = ObservabilityCenterImpl()

        # 记录各种指标
        for i in range(10):
            observability.record_metric("task_success_rate", 0.90 + i * 0.01)
            observability.record_metric("cache_hit_rate_l1", 0.80 + i * 0.01)
            observability.record_metric("avg_load_time_ms", 100.0 + i * 10)

        # 更新资产健康度
        observability.update_asset_health("asset1", "ready", quality_score=90.0)
        observability.update_asset_health("asset2", "error", error_message="test")

        # 订阅告警
        def dummy_cb(level, alert_type, details):
            pass

        observability.subscribe_alerts(dummy_cb)

        stats = observability.get_statistics()
        assert "health_score" in stats
        assert "total_metrics" in stats
        assert "total_assets" in stats
        assert "ready_assets" in stats
        assert "error_assets" in stats
        assert "active_subscribers" in stats
        assert stats["active_subscribers"] == 1


class TestQualityEngineIntegration:
    """质量引擎集成测试"""

    def test_quality_engine_has_both_validators(self) -> None:
        """质量引擎注册了 K 线和因子校验器"""
        from data_infrastructure.quality.engine import QualityEngineImpl

        engine = QualityEngineImpl()
        stats = engine.get_statistics()

        assert "kline" in stats["registered_validators"]
        assert "factor" in stats["registered_validators"]

    def test_validate_kline_and_factor(self) -> None:
        """可以同时校验 K 线和因子数据"""
        from data_infrastructure.quality.engine import QualityEngineImpl

        engine = QualityEngineImpl()

        # 校验 K 线
        kline_data = [
            {
                "time_key": f"2024-01-{i+1:02d}",
                "open": 100 + i,
                "high": 105 + i,
                "low": 95 + i,
                "close": 102 + i,
                "volume": 10000 + i * 100,
            }
            for i in range(20)
        ]
        kline_result = engine.validate("kline", kline_data)
        assert kline_result is not None
        assert hasattr(kline_result, "score")

        # 校验因子
        factor_data = [float(i) * 0.1 for i in range(50)]
        factor_result = engine.validate("factor", factor_data)
        assert factor_result is not None
        assert hasattr(factor_result, "score")

    def test_quality_statistics_updated(self) -> None:
        """质量统计信息被更新"""
        from data_infrastructure.quality.engine import QualityEngineImpl

        engine = QualityEngineImpl()
        engine.reset_stats()

        factor_data = [float(i) for i in range(30)]
        engine.validate("factor", factor_data)
        engine.validate("factor", factor_data)

        stats = engine.get_statistics()
        assert stats["total_validations"] == 2
        assert "factor" in stats["by_type"]
        assert stats["by_type"]["factor"]["total"] == 2
