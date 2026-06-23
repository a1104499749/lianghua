"""
RealtimeProvider 测试（Phase 3a）

验证实时数据提供者的基本功能：
- asset_id 解析与构造
- 基本加载功能（mock 模式）
- 进度查询
- 取消功能
- 错误处理
"""
from __future__ import annotations

import pytest

from data_infrastructure.dag.providers.realtime_provider import RealtimeProvider


class TestRealtimeProviderParse:
    """asset_id 解析与构造测试"""

    def test_build_asset_id_quote(self) -> None:
        """构造实时报价 asset_id"""
        asset_id = RealtimeProvider.build_asset_id(
            symbol="SH.600519", sub_type="quote"
        )
        assert asset_id == "realtime:SH.600519:quote"

    def test_build_asset_id_kline(self) -> None:
        """构造实时 K 线 asset_id"""
        asset_id = RealtimeProvider.build_asset_id(
            symbol="SH.600519", sub_type="kline"
        )
        assert asset_id == "realtime:SH.600519:kline"

    def test_parse_asset_id_quote(self) -> None:
        """解析实时报价 asset_id"""
        symbol, sub_type = RealtimeProvider.parse_asset_id(
            "realtime:SZ.000001:quote"
        )
        assert symbol == "SZ.000001"
        assert sub_type == "quote"

    def test_parse_asset_id_kline(self) -> None:
        """解析实时 K 线 asset_id"""
        symbol, sub_type = RealtimeProvider.parse_asset_id(
            "realtime:SZ.000001:kline"
        )
        assert symbol == "SZ.000001"
        assert sub_type == "kline"

    def test_parse_empty_raises(self) -> None:
        """空 asset_id 抛 ValueError"""
        with pytest.raises(ValueError):
            RealtimeProvider.parse_asset_id("")

    def test_parse_wrong_prefix_raises(self) -> None:
        """错误前缀抛 ValueError"""
        with pytest.raises(ValueError):
            RealtimeProvider.parse_asset_id("kline:SH.600519:K_DAY")

    def test_parse_too_few_parts_raises(self) -> None:
        """部分不足抛 ValueError"""
        with pytest.raises(ValueError):
            RealtimeProvider.parse_asset_id("realtime:SH.600519")

    def test_parse_empty_symbol_raises(self) -> None:
        """空 symbol 抛 ValueError"""
        with pytest.raises(ValueError):
            RealtimeProvider.parse_asset_id("realtime::quote")

    def test_parse_empty_subtype_raises(self) -> None:
        """空 sub_type 抛 ValueError"""
        with pytest.raises(ValueError):
            RealtimeProvider.parse_asset_id("realtime:SH.600519:")

    def test_parse_invalid_subtype_raises(self) -> None:
        """非法子类型抛 ValueError"""
        with pytest.raises(ValueError):
            RealtimeProvider.parse_asset_id("realtime:SH.600519:invalid")

    def test_build_parse_roundtrip_quote(self) -> None:
        """构造-解析往返一致（quote）"""
        symbol = "SH.600519"
        sub_type = "quote"
        asset_id = RealtimeProvider.build_asset_id(symbol, sub_type)
        parsed = RealtimeProvider.parse_asset_id(asset_id)
        assert parsed == (symbol, sub_type)

    def test_build_parse_roundtrip_kline(self) -> None:
        """构造-解析往返一致（kline）"""
        symbol = "SZ.000001"
        sub_type = "kline"
        asset_id = RealtimeProvider.build_asset_id(symbol, sub_type)
        parsed = RealtimeProvider.parse_asset_id(asset_id)
        assert parsed == (symbol, sub_type)


class TestRealtimeProviderLoad:
    """加载功能测试"""

    def test_load_quote_returns_dict(self) -> None:
        """mock 模式下加载报价返回 dict"""
        provider = RealtimeProvider()
        result = provider.load_asset("realtime:SH.600519:quote")
        assert isinstance(result, dict)

    def test_load_quote_has_last_price(self) -> None:
        """报价包含最新价"""
        provider = RealtimeProvider()
        result = provider.load_asset("realtime:SH.600519:quote")
        assert "last_price" in result
        assert result["last_price"] > 0

    def test_load_quote_has_bid_ask(self) -> None:
        """报价包含五档买卖盘"""
        provider = RealtimeProvider()
        result = provider.load_asset("realtime:SH.600519:quote")
        assert "bid_price" in result
        assert "ask_price" in result
        assert len(result["bid_price"]) == 5
        assert len(result["ask_price"]) == 5

    def test_load_kline_returns_dict(self) -> None:
        """mock 模式下加载实时 K 线返回 dict"""
        provider = RealtimeProvider()
        result = provider.load_asset("realtime:SH.600519:kline")
        assert isinstance(result, dict)

    def test_load_kline_has_bars(self) -> None:
        """实时 K 线包含 bars"""
        provider = RealtimeProvider()
        result = provider.load_asset("realtime:SH.600519:kline")
        assert "bars" in result
        assert isinstance(result["bars"], list)
        assert len(result["bars"]) > 0

    def test_load_kline_bar_has_ohlcv(self) -> None:
        """实时 K 线 bar 包含 OHLCV"""
        provider = RealtimeProvider()
        result = provider.load_asset("realtime:SH.600519:kline")
        bar = result["bars"][0]
        assert "time_key" in bar
        assert "open" in bar
        assert "high" in bar
        assert "low" in bar
        assert "close" in bar
        assert "volume" in bar

    def test_load_with_progress_callback(self) -> None:
        """加载时进度回调被调用"""
        provider = RealtimeProvider()
        progress_values: list[float] = []

        def on_progress(p: float) -> None:
            progress_values.append(p)

        provider.load_asset("realtime:SH.600519:quote", on_progress=on_progress)
        assert len(progress_values) > 0
        assert progress_values[-1] == 1.0

    def test_load_with_mock_data(self) -> None:
        """使用预设 mock 数据"""
        mock_quote = {"last_price": 100.0, "volume": 10000}
        provider = RealtimeProvider(
            mock_data={"realtime:SH.600519:quote": mock_quote}
        )
        result = provider.load_asset("realtime:SH.600519:quote")
        assert result == mock_quote

    def test_is_streaming_property(self) -> None:
        """is_streaming 属性为 True"""
        provider = RealtimeProvider()
        assert provider.is_streaming is True


class TestRealtimeProviderProgress:
    """进度查询测试"""

    def test_initial_progress_zero(self) -> None:
        """初始进度为 0"""
        provider = RealtimeProvider()
        assert provider.get_progress("realtime:SH.600519:quote") == 0.0

    def test_progress_after_load_is_one(self) -> None:
        """加载完成后进度为 1.0"""
        provider = RealtimeProvider()
        provider.load_asset("realtime:SH.600519:quote")
        assert provider.get_progress("realtime:SH.600519:quote") == 1.0


class TestRealtimeProviderCancel:
    """取消功能测试"""

    def test_cancel_not_loading_returns_false(self) -> None:
        """未加载时取消返回 False"""
        provider = RealtimeProvider()
        assert provider.cancel("realtime:SH.600519:quote") is False


class TestRealtimeProviderError:
    """错误处理测试"""

    def test_load_invalid_asset_id_raises(self) -> None:
        """非法 asset_id 抛 ValueError"""
        provider = RealtimeProvider()
        with pytest.raises(ValueError):
            provider.load_asset("invalid")

    def test_load_empty_raises(self) -> None:
        """空 asset_id 抛 ValueError"""
        provider = RealtimeProvider()
        with pytest.raises(ValueError):
            provider.load_asset("")

    def test_load_invalid_subtype_raises(self) -> None:
        """非法子类型抛 ValueError"""
        provider = RealtimeProvider()
        with pytest.raises(ValueError):
            provider.load_asset("realtime:SH.600519:order_book")


class TestRealtimeProviderProperties:
    """属性测试"""

    def test_realtime_service_none_default(self) -> None:
        """默认 realtime_service 为 None"""
        provider = RealtimeProvider()
        assert provider.realtime_service is None

    def test_inherits_from_data_provider(self) -> None:
        """继承自 DataProvider"""
        from data_infrastructure.dag.providers.base import DataProvider

        provider = RealtimeProvider()
        assert isinstance(provider, DataProvider)
