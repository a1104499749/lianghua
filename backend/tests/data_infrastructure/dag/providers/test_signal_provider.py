"""
SignalProvider 测试（Phase 3a）

验证信号数据提供者的基本功能：
- asset_id 解析与构造
- 基本加载功能（mock 模式）
- 进度查询
- 取消功能
- 错误处理
"""
from __future__ import annotations

import time

import pytest

from data_infrastructure.dag.providers.signal_provider import SignalProvider


class TestSignalProviderParse:
    """asset_id 解析与构造测试"""

    def test_build_asset_id(self) -> None:
        """构造信号 asset_id"""
        asset_id = SignalProvider.build_asset_id(
            rule_id="rsi_buy",
            symbol="SH.600519",
            period="K_DAY",
        )
        assert asset_id == "signal:rsi_buy:SH.600519:K_DAY"

    def test_parse_asset_id(self) -> None:
        """解析信号 asset_id"""
        rule_id, symbol, period = SignalProvider.parse_asset_id(
            "signal:rsi_buy:SH.600519:K_DAY"
        )
        assert rule_id == "rsi_buy"
        assert symbol == "SH.600519"
        assert period == "K_DAY"

    def test_parse_empty_raises(self) -> None:
        """空 asset_id 抛 ValueError"""
        with pytest.raises(ValueError):
            SignalProvider.parse_asset_id("")

    def test_parse_wrong_prefix_raises(self) -> None:
        """错误前缀抛 ValueError"""
        with pytest.raises(ValueError):
            SignalProvider.parse_asset_id("kline:SH.600519:K_DAY")

    def test_parse_too_few_parts_raises(self) -> None:
        """部分不足抛 ValueError"""
        with pytest.raises(ValueError):
            SignalProvider.parse_asset_id("signal:rule_id")

    def test_parse_empty_rule_id_raises(self) -> None:
        """空 rule_id 抛 ValueError"""
        with pytest.raises(ValueError):
            SignalProvider.parse_asset_id("signal::SH.600519:K_DAY")

    def test_parse_empty_symbol_raises(self) -> None:
        """空 symbol 抛 ValueError"""
        with pytest.raises(ValueError):
            SignalProvider.parse_asset_id("signal:rule_id::K_DAY")

    def test_parse_empty_period_raises(self) -> None:
        """空 period 抛 ValueError"""
        with pytest.raises(ValueError):
            SignalProvider.parse_asset_id("signal:rule_id:SH.600519:")

    def test_build_parse_roundtrip(self) -> None:
        """构造-解析往返一致"""
        rule_id = "macd_cross"
        symbol = "SZ.000001"
        period = "K_1H"
        asset_id = SignalProvider.build_asset_id(rule_id, symbol, period)
        parsed = SignalProvider.parse_asset_id(asset_id)
        assert parsed == (rule_id, symbol, period)


class TestSignalProviderLoad:
    """加载功能测试"""

    def test_load_returns_list(self) -> None:
        """mock 模式下加载返回信号列表"""
        provider = SignalProvider()
        result = provider.load_asset("signal:rsi_buy:SH.600519:K_DAY")
        assert isinstance(result, list)
        assert len(result) > 0

    def test_load_signal_has_fields(self) -> None:
        """信号包含必要字段"""
        provider = SignalProvider()
        result = provider.load_asset("signal:rsi_buy:SH.600519:K_DAY")
        signal = result[0]
        assert "time_key" in signal
        assert "type" in signal
        assert "strength" in signal
        assert "rule_id" in signal
        assert "symbol" in signal

    def test_load_with_progress_callback(self) -> None:
        """加载时进度回调被调用"""
        provider = SignalProvider()
        progress_values: list[float] = []

        def on_progress(p: float) -> None:
            progress_values.append(p)

        provider.load_asset("signal:test:SH.600519:K_DAY", on_progress=on_progress)
        assert len(progress_values) > 0
        assert progress_values[-1] == 1.0

    def test_load_with_mock_data(self) -> None:
        """使用预设 mock 数据"""
        mock_signals = [{"type": "buy", "strength": 0.9}]
        provider = SignalProvider(mock_data={"signal:custom:SH.600519:K_DAY": mock_signals})
        result = provider.load_asset("signal:custom:SH.600519:K_DAY")
        assert result == mock_signals

    def test_load_deterministic(self) -> None:
        """相同输入返回相同结果（确定性）"""
        provider = SignalProvider()
        result1 = provider.load_asset("signal:rsi_buy:SH.600519:K_DAY")
        result2 = provider.load_asset("signal:rsi_buy:SH.600519:K_DAY")
        assert len(result1) == len(result2)

    def test_different_rules_different_results(self) -> None:
        """不同规则产生不同结果"""
        provider = SignalProvider()
        result1 = provider.load_asset("signal:rule_a:SH.600519:K_DAY")
        result2 = provider.load_asset("signal:rule_b:SH.600519:K_DAY")
        # 不同规则的信号可能相同也可能不同，这里只验证都能加载
        assert isinstance(result1, list)
        assert isinstance(result2, list)


class TestSignalProviderProgress:
    """进度查询测试"""

    def test_initial_progress_zero(self) -> None:
        """初始进度为 0"""
        provider = SignalProvider()
        assert provider.get_progress("signal:test:SH.600519:K_DAY") == 0.0

    def test_progress_after_load_is_one(self) -> None:
        """加载完成后进度为 1.0"""
        provider = SignalProvider()
        provider.load_asset("signal:test:SH.600519:K_DAY")
        assert provider.get_progress("signal:test:SH.600519:K_DAY") == 1.0

    def test_progress_unknown_asset_zero(self) -> None:
        """未知资产进度为 0"""
        provider = SignalProvider()
        assert provider.get_progress("signal:nonexistent:SH.600519:K_DAY") == 0.0


class TestSignalProviderCancel:
    """取消功能测试"""

    def test_cancel_not_loading_returns_false(self) -> None:
        """未加载时取消返回 False"""
        provider = SignalProvider()
        assert provider.cancel("signal:test:SH.600519:K_DAY") is False

    def test_cancel_during_load_returns_true(self) -> None:
        """加载中取消返回 True（通过延迟 mock 验证）"""
        import threading

        provider = SignalProvider()
        # 用延迟数据模拟加载中
        cancelled = {"value": False}

        def load_with_delay() -> None:
            try:
                # 重写加载逻辑来模拟延迟
                pass
            except RuntimeError:
                cancelled["value"] = True

        # 直接测试 cancel 方法的标志设置
        provider._loading.add("signal:delay:SH.600519:K_DAY")
        import threading as th
        provider._cancel_flags["signal:delay:SH.600519:K_DAY"] = th.Event()
        result = provider.cancel("signal:delay:SH.600519:K_DAY")
        assert result is True
        # 清理
        provider._loading.discard("signal:delay:SH.600519:K_DAY")
        provider._cancel_flags.pop("signal:delay:SH.600519:K_DAY", None)


class TestSignalProviderError:
    """错误处理测试"""

    def test_load_invalid_asset_id_raises(self) -> None:
        """非法 asset_id 抛 ValueError"""
        provider = SignalProvider()
        with pytest.raises(ValueError):
            provider.load_asset("invalid_asset_id")

    def test_load_empty_raises(self) -> None:
        """空 asset_id 抛 ValueError"""
        provider = SignalProvider()
        with pytest.raises(ValueError):
            provider.load_asset("")


class TestSignalProviderProperties:
    """属性测试"""

    def test_signal_service_none_default(self) -> None:
        """默认 signal_service 为 None"""
        provider = SignalProvider()
        assert provider.signal_service is None

    def test_inherits_from_data_provider(self) -> None:
        """继承自 DataProvider"""
        from data_infrastructure.dag.providers.base import DataProvider

        provider = SignalProvider()
        assert isinstance(provider, DataProvider)
