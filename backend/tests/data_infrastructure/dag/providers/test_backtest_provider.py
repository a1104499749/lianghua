"""
BacktestProvider 测试（Phase 3a）

验证回测数据提供者的基本功能：
- asset_id 解析与构造
- 基本加载功能（mock 模式）
- 进度查询
- 取消功能
- 错误处理
"""
from __future__ import annotations

import pytest

from data_infrastructure.dag.providers.backtest_provider import BacktestProvider


class TestBacktestProviderParse:
    """asset_id 解析与构造测试"""

    def test_build_asset_id(self) -> None:
        """构造回测 asset_id"""
        asset_id = BacktestProvider.build_asset_id(run_id="run_001")
        assert asset_id == "backtest:run_001"

    def test_parse_asset_id(self) -> None:
        """解析回测 asset_id"""
        run_id = BacktestProvider.parse_asset_id("backtest:ma_crossover")
        assert run_id == "ma_crossover"

    def test_parse_empty_raises(self) -> None:
        """空 asset_id 抛 ValueError"""
        with pytest.raises(ValueError):
            BacktestProvider.parse_asset_id("")

    def test_parse_wrong_prefix_raises(self) -> None:
        """错误前缀抛 ValueError"""
        with pytest.raises(ValueError):
            BacktestProvider.parse_asset_id("kline:SH.600519")

    def test_parse_too_few_parts_raises(self) -> None:
        """部分不足抛 ValueError"""
        with pytest.raises(ValueError):
            BacktestProvider.parse_asset_id("backtest")

    def test_parse_empty_run_id_raises(self) -> None:
        """空 run_id 抛 ValueError"""
        with pytest.raises(ValueError):
            BacktestProvider.parse_asset_id("backtest:")

    def test_build_parse_roundtrip(self) -> None:
        """构造-解析往返一致"""
        run_id = "strategy_test_2024"
        asset_id = BacktestProvider.build_asset_id(run_id)
        parsed = BacktestProvider.parse_asset_id(asset_id)
        assert parsed == run_id


class TestBacktestProviderLoad:
    """加载功能测试"""

    def test_load_returns_dict(self) -> None:
        """mock 模式下加载返回 dict"""
        provider = BacktestProvider()
        result = provider.load_asset("backtest:run_001")
        assert isinstance(result, dict)

    def test_load_has_total_return(self) -> None:
        """回测结果包含总收益率"""
        provider = BacktestProvider()
        result = provider.load_asset("backtest:run_001")
        assert "total_return" in result

    def test_load_has_sharpe_ratio(self) -> None:
        """回测结果包含夏普比率"""
        provider = BacktestProvider()
        result = provider.load_asset("backtest:run_001")
        assert "sharpe_ratio" in result

    def test_load_has_max_drawdown(self) -> None:
        """回测结果包含最大回撤"""
        provider = BacktestProvider()
        result = provider.load_asset("backtest:run_001")
        assert "max_drawdown" in result

    def test_load_has_win_rate(self) -> None:
        """回测结果包含胜率"""
        provider = BacktestProvider()
        result = provider.load_asset("backtest:run_001")
        assert "win_rate" in result

    def test_load_has_trades(self) -> None:
        """回测结果包含交易记录"""
        provider = BacktestProvider()
        result = provider.load_asset("backtest:run_001")
        assert "trades" in result
        assert isinstance(result["trades"], list)

    def test_load_with_progress_callback(self) -> None:
        """加载时进度回调被调用"""
        provider = BacktestProvider()
        progress_values: list[float] = []

        def on_progress(p: float) -> None:
            progress_values.append(p)

        provider.load_asset("backtest:test", on_progress=on_progress)
        assert len(progress_values) > 0
        assert progress_values[-1] == 1.0

    def test_load_with_mock_data(self) -> None:
        """使用预设 mock 数据"""
        mock_backtest = {
            "run_id": "custom",
            "total_return": 0.15,
            "sharpe_ratio": 1.8,
        }
        provider = BacktestProvider(mock_data={"custom": mock_backtest})
        result = provider.load_asset("backtest:custom")
        assert result == mock_backtest

    def test_load_has_initial_capital(self) -> None:
        """回测结果包含初始资金"""
        provider = BacktestProvider()
        result = provider.load_asset("backtest:run_001")
        assert "initial_capital" in result
        assert result["initial_capital"] > 0


class TestBacktestProviderProgress:
    """进度查询测试"""

    def test_initial_progress_zero(self) -> None:
        """初始进度为 0"""
        provider = BacktestProvider()
        assert provider.get_progress("backtest:test") == 0.0

    def test_progress_after_load_is_one(self) -> None:
        """加载完成后进度为 1.0"""
        provider = BacktestProvider()
        provider.load_asset("backtest:test")
        assert provider.get_progress("backtest:test") == 1.0


class TestBacktestProviderCancel:
    """取消功能测试"""

    def test_cancel_not_loading_returns_false(self) -> None:
        """未加载时取消返回 False"""
        provider = BacktestProvider()
        assert provider.cancel("backtest:test") is False


class TestBacktestProviderError:
    """错误处理测试"""

    def test_load_invalid_asset_id_raises(self) -> None:
        """非法 asset_id 抛 ValueError"""
        provider = BacktestProvider()
        with pytest.raises(ValueError):
            provider.load_asset("invalid")

    def test_load_empty_raises(self) -> None:
        """空 asset_id 抛 ValueError"""
        provider = BacktestProvider()
        with pytest.raises(ValueError):
            provider.load_asset("")


class TestBacktestProviderProperties:
    """属性测试"""

    def test_backtest_service_none_default(self) -> None:
        """默认 backtest_service 为 None"""
        provider = BacktestProvider()
        assert provider.backtest_service is None

    def test_inherits_from_data_provider(self) -> None:
        """继承自 DataProvider"""
        from data_infrastructure.dag.providers.base import DataProvider

        provider = BacktestProvider()
        assert isinstance(provider, DataProvider)
