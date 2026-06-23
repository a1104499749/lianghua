"""
AlertProvider 测试（Phase 3a）

验证预警数据提供者的基本功能：
- asset_id 解析与构造
- 基本加载功能（mock 模式）
- 进度查询
- 取消功能
- 错误处理
"""
from __future__ import annotations

import pytest

from data_infrastructure.dag.providers.alert_provider import AlertProvider


class TestAlertProviderParse:
    """asset_id 解析与构造测试"""

    def test_build_asset_id(self) -> None:
        """构造预警 asset_id"""
        asset_id = AlertProvider.build_asset_id(rule_id="price_breakout")
        assert asset_id == "alert:price_breakout"

    def test_parse_asset_id(self) -> None:
        """解析预警 asset_id"""
        rule_id = AlertProvider.parse_asset_id("alert:volume_spike")
        assert rule_id == "volume_spike"

    def test_parse_empty_raises(self) -> None:
        """空 asset_id 抛 ValueError"""
        with pytest.raises(ValueError):
            AlertProvider.parse_asset_id("")

    def test_parse_wrong_prefix_raises(self) -> None:
        """错误前缀抛 ValueError"""
        with pytest.raises(ValueError):
            AlertProvider.parse_asset_id("kline:SH.600519")

    def test_parse_too_few_parts_raises(self) -> None:
        """部分不足抛 ValueError"""
        with pytest.raises(ValueError):
            AlertProvider.parse_asset_id("alert")

    def test_parse_empty_rule_id_raises(self) -> None:
        """空 rule_id 抛 ValueError"""
        with pytest.raises(ValueError):
            AlertProvider.parse_asset_id("alert:")

    def test_build_parse_roundtrip(self) -> None:
        """构造-解析往返一致"""
        rule_id = "rsi_overbought"
        asset_id = AlertProvider.build_asset_id(rule_id)
        parsed = AlertProvider.parse_asset_id(asset_id)
        assert parsed == rule_id


class TestAlertProviderLoad:
    """加载功能测试"""

    def test_load_returns_list(self) -> None:
        """mock 模式下加载返回预警列表"""
        provider = AlertProvider()
        result = provider.load_asset("alert:price_breakout")
        assert isinstance(result, list)
        assert len(result) > 0

    def test_alert_has_fields(self) -> None:
        """预警包含必要字段"""
        provider = AlertProvider()
        result = provider.load_asset("alert:price_breakout")
        alert = result[0]
        assert "alert_id" in alert
        assert "rule_id" in alert
        assert "type" in alert
        assert "severity" in alert
        assert "message" in alert
        assert "trigger_time" in alert

    def test_load_with_progress_callback(self) -> None:
        """加载时进度回调被调用"""
        provider = AlertProvider()
        progress_values: list[float] = []

        def on_progress(p: float) -> None:
            progress_values.append(p)

        provider.load_asset("alert:test", on_progress=on_progress)
        assert len(progress_values) > 0
        assert progress_values[-1] == 1.0

    def test_load_with_mock_data(self) -> None:
        """使用预设 mock 数据"""
        mock_alerts = [
            {"alert_id": "1", "severity": "critical", "message": "test"},
        ]
        provider = AlertProvider(mock_data={"custom_rule": mock_alerts})
        result = provider.load_asset("alert:custom_rule")
        assert result == mock_alerts

    def test_load_deterministic(self) -> None:
        """相同 rule_id 返回相同数量的预警"""
        provider = AlertProvider()
        result1 = provider.load_asset("alert:price_breakout")
        result2 = provider.load_asset("alert:price_breakout")
        assert len(result1) == len(result2)


class TestAlertProviderProgress:
    """进度查询测试"""

    def test_initial_progress_zero(self) -> None:
        """初始进度为 0"""
        provider = AlertProvider()
        assert provider.get_progress("alert:test") == 0.0

    def test_progress_after_load_is_one(self) -> None:
        """加载完成后进度为 1.0"""
        provider = AlertProvider()
        provider.load_asset("alert:test")
        assert provider.get_progress("alert:test") == 1.0


class TestAlertProviderCancel:
    """取消功能测试"""

    def test_cancel_not_loading_returns_false(self) -> None:
        """未加载时取消返回 False"""
        provider = AlertProvider()
        assert provider.cancel("alert:test") is False


class TestAlertProviderError:
    """错误处理测试"""

    def test_load_invalid_asset_id_raises(self) -> None:
        """非法 asset_id 抛 ValueError"""
        provider = AlertProvider()
        with pytest.raises(ValueError):
            provider.load_asset("invalid")

    def test_load_empty_raises(self) -> None:
        """空 asset_id 抛 ValueError"""
        provider = AlertProvider()
        with pytest.raises(ValueError):
            provider.load_asset("")


class TestAlertProviderProperties:
    """属性测试"""

    def test_alert_service_none_default(self) -> None:
        """默认 alert_service 为 None"""
        provider = AlertProvider()
        assert provider.alert_service is None

    def test_inherits_from_data_provider(self) -> None:
        """继承自 DataProvider"""
        from data_infrastructure.dag.providers.base import DataProvider

        provider = AlertProvider()
        assert isinstance(provider, DataProvider)
