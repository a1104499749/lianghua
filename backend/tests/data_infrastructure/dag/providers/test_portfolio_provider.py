"""
PortfolioProvider 测试（Phase 3a）

验证持仓数据提供者的基本功能：
- asset_id 解析与构造
- 基本加载功能（mock 模式）
- 进度查询
- 取消功能
- 错误处理
"""
from __future__ import annotations

import pytest

from data_infrastructure.dag.providers.portfolio_provider import PortfolioProvider


class TestPortfolioProviderParse:
    """asset_id 解析与构造测试"""

    def test_build_asset_id(self) -> None:
        """构造持仓 asset_id"""
        asset_id = PortfolioProvider.build_asset_id(group_id="default")
        assert asset_id == "portfolio:default"

    def test_parse_asset_id(self) -> None:
        """解析持仓 asset_id"""
        group_id = PortfolioProvider.parse_asset_id("portfolio:my_group")
        assert group_id == "my_group"

    def test_parse_empty_raises(self) -> None:
        """空 asset_id 抛 ValueError"""
        with pytest.raises(ValueError):
            PortfolioProvider.parse_asset_id("")

    def test_parse_wrong_prefix_raises(self) -> None:
        """错误前缀抛 ValueError"""
        with pytest.raises(ValueError):
            PortfolioProvider.parse_asset_id("kline:SH.600519")

    def test_parse_too_few_parts_raises(self) -> None:
        """部分不足抛 ValueError"""
        with pytest.raises(ValueError):
            PortfolioProvider.parse_asset_id("portfolio")

    def test_parse_empty_group_id_raises(self) -> None:
        """空 group_id 抛 ValueError"""
        with pytest.raises(ValueError):
            PortfolioProvider.parse_asset_id("portfolio:")

    def test_build_parse_roundtrip(self) -> None:
        """构造-解析往返一致"""
        group_id = "simulation_1"
        asset_id = PortfolioProvider.build_asset_id(group_id)
        parsed = PortfolioProvider.parse_asset_id(asset_id)
        assert parsed == group_id


class TestPortfolioProviderLoad:
    """加载功能测试"""

    def test_load_returns_dict(self) -> None:
        """mock 模式下加载返回 dict"""
        provider = PortfolioProvider()
        result = provider.load_asset("portfolio:default")
        assert isinstance(result, dict)

    def test_load_has_positions(self) -> None:
        """持仓数据包含 positions 字段"""
        provider = PortfolioProvider()
        result = provider.load_asset("portfolio:default")
        assert "positions" in result
        assert isinstance(result["positions"], list)
        assert len(result["positions"]) > 0

    def test_load_has_cash(self) -> None:
        """持仓数据包含 cash 字段"""
        provider = PortfolioProvider()
        result = provider.load_asset("portfolio:default")
        assert "cash" in result
        assert result["cash"] > 0

    def test_load_has_total_value(self) -> None:
        """持仓数据包含 total_value 字段"""
        provider = PortfolioProvider()
        result = provider.load_asset("portfolio:default")
        assert "total_value" in result
        assert result["total_value"] > 0

    def test_load_position_has_fields(self) -> None:
        """单个持仓包含必要字段"""
        provider = PortfolioProvider()
        result = provider.load_asset("portfolio:default")
        pos = result["positions"][0]
        assert "symbol" in pos
        assert "quantity" in pos
        assert "avg_cost" in pos
        assert "market_value" in pos
        assert "profit_loss" in pos

    def test_load_with_progress_callback(self) -> None:
        """加载时进度回调被调用"""
        provider = PortfolioProvider()
        progress_values: list[float] = []

        def on_progress(p: float) -> None:
            progress_values.append(p)

        provider.load_asset("portfolio:test", on_progress=on_progress)
        assert len(progress_values) > 0
        assert progress_values[-1] == 1.0

    def test_load_with_mock_data(self) -> None:
        """使用预设 mock 数据"""
        mock_portfolio = {
            "group_id": "custom",
            "positions": [],
            "cash": 100000,
            "total_value": 100000,
        }
        provider = PortfolioProvider(mock_data={"custom": mock_portfolio})
        result = provider.load_asset("portfolio:custom")
        assert result == mock_portfolio

    def test_load_deterministic(self) -> None:
        """相同 group_id 返回相同结果"""
        provider = PortfolioProvider()
        result1 = provider.load_asset("portfolio:default")
        result2 = provider.load_asset("portfolio:default")
        assert result1["total_value"] == result2["total_value"]
        assert len(result1["positions"]) == len(result2["positions"])


class TestPortfolioProviderProgress:
    """进度查询测试"""

    def test_initial_progress_zero(self) -> None:
        """初始进度为 0"""
        provider = PortfolioProvider()
        assert provider.get_progress("portfolio:test") == 0.0

    def test_progress_after_load_is_one(self) -> None:
        """加载完成后进度为 1.0"""
        provider = PortfolioProvider()
        provider.load_asset("portfolio:test")
        assert provider.get_progress("portfolio:test") == 1.0


class TestPortfolioProviderCancel:
    """取消功能测试"""

    def test_cancel_not_loading_returns_false(self) -> None:
        """未加载时取消返回 False"""
        provider = PortfolioProvider()
        assert provider.cancel("portfolio:test") is False


class TestPortfolioProviderError:
    """错误处理测试"""

    def test_load_invalid_asset_id_raises(self) -> None:
        """非法 asset_id 抛 ValueError"""
        provider = PortfolioProvider()
        with pytest.raises(ValueError):
            provider.load_asset("invalid")

    def test_load_empty_raises(self) -> None:
        """空 asset_id 抛 ValueError"""
        provider = PortfolioProvider()
        with pytest.raises(ValueError):
            provider.load_asset("")


class TestPortfolioProviderProperties:
    """属性测试"""

    def test_portfolio_service_none_default(self) -> None:
        """默认 portfolio_service 为 None"""
        provider = PortfolioProvider()
        assert provider.portfolio_service is None

    def test_inherits_from_data_provider(self) -> None:
        """继承自 DataProvider"""
        from data_infrastructure.dag.providers.base import DataProvider

        provider = PortfolioProvider()
        assert isinstance(provider, DataProvider)
