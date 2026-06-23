"""
RiskProvider 测试（Phase 3a）

验证风控数据提供者的基本功能：
- asset_id 解析与构造
- 基本加载功能（mock 模式）
- 进度查询
- 取消功能
- 错误处理
"""
from __future__ import annotations

import pytest

from data_infrastructure.dag.providers.risk_provider import RiskProvider


class TestRiskProviderParse:
    """asset_id 解析与构造测试"""

    def test_build_asset_id(self) -> None:
        """构造风控 asset_id"""
        asset_id = RiskProvider.build_asset_id(
            profile_id="default",
            symbol="SH.600519",
        )
        assert asset_id == "risk:default:SH.600519"

    def test_parse_asset_id(self) -> None:
        """解析风控 asset_id"""
        profile_id, symbol = RiskProvider.parse_asset_id(
            "risk:conservative:SZ.000001"
        )
        assert profile_id == "conservative"
        assert symbol == "SZ.000001"

    def test_parse_empty_raises(self) -> None:
        """空 asset_id 抛 ValueError"""
        with pytest.raises(ValueError):
            RiskProvider.parse_asset_id("")

    def test_parse_wrong_prefix_raises(self) -> None:
        """错误前缀抛 ValueError"""
        with pytest.raises(ValueError):
            RiskProvider.parse_asset_id("kline:SH.600519:K_DAY")

    def test_parse_too_few_parts_raises(self) -> None:
        """部分不足抛 ValueError"""
        with pytest.raises(ValueError):
            RiskProvider.parse_asset_id("risk:profile")

    def test_parse_empty_profile_id_raises(self) -> None:
        """空 profile_id 抛 ValueError"""
        with pytest.raises(ValueError):
            RiskProvider.parse_asset_id("risk::SH.600519")

    def test_parse_empty_symbol_raises(self) -> None:
        """空 symbol 抛 ValueError"""
        with pytest.raises(ValueError):
            RiskProvider.parse_asset_id("risk:profile:")

    def test_build_parse_roundtrip(self) -> None:
        """构造-解析往返一致"""
        profile_id = "aggressive"
        symbol = "SH.600036"
        asset_id = RiskProvider.build_asset_id(profile_id, symbol)
        parsed = RiskProvider.parse_asset_id(asset_id)
        assert parsed == (profile_id, symbol)


class TestRiskProviderLoad:
    """加载功能测试"""

    def test_load_returns_dict(self) -> None:
        """mock 模式下加载返回 dict"""
        provider = RiskProvider()
        result = provider.load_asset("risk:default:SH.600519")
        assert isinstance(result, dict)

    def test_load_has_volatility(self) -> None:
        """风控数据包含波动率"""
        provider = RiskProvider()
        result = provider.load_asset("risk:default:SH.600519")
        assert "volatility" in result
        assert result["volatility"] > 0

    def test_load_has_var(self) -> None:
        """风控数据包含 VaR"""
        provider = RiskProvider()
        result = provider.load_asset("risk:default:SH.600519")
        assert "var_95" in result
        assert "var_99" in result

    def test_load_has_max_drawdown(self) -> None:
        """风控数据包含最大回撤"""
        provider = RiskProvider()
        result = provider.load_asset("risk:default:SH.600519")
        assert "max_drawdown" in result

    def test_load_has_sharpe_ratio(self) -> None:
        """风控数据包含夏普比率"""
        provider = RiskProvider()
        result = provider.load_asset("risk:default:SH.600519")
        assert "sharpe_ratio" in result

    def test_load_has_beta(self) -> None:
        """风控数据包含 beta"""
        provider = RiskProvider()
        result = provider.load_asset("risk:default:SH.600519")
        assert "beta" in result

    def test_load_with_progress_callback(self) -> None:
        """加载时进度回调被调用"""
        provider = RiskProvider()
        progress_values: list[float] = []

        def on_progress(p: float) -> None:
            progress_values.append(p)

        provider.load_asset("risk:test:SH.600519", on_progress=on_progress)
        assert len(progress_values) > 0
        assert progress_values[-1] == 1.0

    def test_load_with_mock_data(self) -> None:
        """使用预设 mock 数据"""
        mock_risk = {"volatility": 0.25, "var_95": 0.05, "sharpe_ratio": 1.5}
        provider = RiskProvider(
            mock_data={"risk:custom:SH.600519": mock_risk}
        )
        result = provider.load_asset("risk:custom:SH.600519")
        assert result == mock_risk

    def test_conservative_lower_volatility(self) -> None:
        """保守型风控的波动率较低"""
        provider = RiskProvider()
        result_cons = provider.load_asset("risk:conservative:SH.600519")
        result_aggr = provider.load_asset("risk:aggressive:SH.600519")
        # 保守型风险乘数更低
        assert result_cons["volatility"] < result_aggr["volatility"]


class TestRiskProviderProgress:
    """进度查询测试"""

    def test_initial_progress_zero(self) -> None:
        """初始进度为 0"""
        provider = RiskProvider()
        assert provider.get_progress("risk:test:SH.600519") == 0.0

    def test_progress_after_load_is_one(self) -> None:
        """加载完成后进度为 1.0"""
        provider = RiskProvider()
        provider.load_asset("risk:test:SH.600519")
        assert provider.get_progress("risk:test:SH.600519") == 1.0


class TestRiskProviderCancel:
    """取消功能测试"""

    def test_cancel_not_loading_returns_false(self) -> None:
        """未加载时取消返回 False"""
        provider = RiskProvider()
        assert provider.cancel("risk:test:SH.600519") is False


class TestRiskProviderError:
    """错误处理测试"""

    def test_load_invalid_asset_id_raises(self) -> None:
        """非法 asset_id 抛 ValueError"""
        provider = RiskProvider()
        with pytest.raises(ValueError):
            provider.load_asset("invalid")

    def test_load_empty_raises(self) -> None:
        """空 asset_id 抛 ValueError"""
        provider = RiskProvider()
        with pytest.raises(ValueError):
            provider.load_asset("")


class TestRiskProviderProperties:
    """属性测试"""

    def test_risk_service_none_default(self) -> None:
        """默认 risk_service 为 None"""
        provider = RiskProvider()
        assert provider.risk_service is None

    def test_inherits_from_data_provider(self) -> None:
        """继承自 DataProvider"""
        from data_infrastructure.dag.providers.base import DataProvider

        provider = RiskProvider()
        assert isinstance(provider, DataProvider)
