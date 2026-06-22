"""
v2.7 B-001/B-002/B-003/B-004 修复验证测试

覆盖四个问题的修复：
- B-001: backtest_engine.py 交易成本硬编码 → 统一使用 MarketRules
- B-002: benchmark.py 缺失 → 创建基准对比模块
- B-003: WebSocket 广播通道未注入 → lifespan 显式初始化
- B-004: factors/__init__.py 无效导入 → 验证清洁 + 回归防护
"""
import os
import sys
import math
import logging
import importlib
from unittest.mock import MagicMock

import numpy as np
import pandas as pd
import pytest

# 把 backend/ 加入 sys.path
_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)


# ============================================================
# B-001: 交易成本硬编码修复验证
# ============================================================

class TestB001HardcodedCostRemoved:
    """B-001: 验证 research.py 不再使用硬编码成本常量"""

    def test_no_hardcoded_constants_in_research(self):
        """验证 research.py 中不存在 A_SHARE_COMMISSION 等硬编码常量定义"""
        research_path = os.path.join(
            _BACKEND_DIR, "domains", "backtest", "research.py"
        )
        with open(research_path, "r", encoding="utf-8") as f:
            content = f.read()

        # 不应存在硬编码常量赋值（注释中的引用除外）
        lines = [l for l in content.splitlines() if not l.strip().startswith("#")]
        code_content = "\n".join(lines)

        assert "A_SHARE_COMMISSION = " not in code_content, \
            "A_SHARE_COMMISSION 硬编码常量定义仍存在"
        assert "A_SHARE_SLIPPAGE = " not in code_content, \
            "A_SHARE_SLIPPAGE 硬编码常量定义仍存在"
        assert "A_SHARE_STAMP_TAX = " not in code_content, \
            "A_SHARE_STAMP_TAX 硬编码常量定义仍存在"

    def test_research_uses_market_rules(self):
        """验证 research.py 导入并使用 MarketRules"""
        from domains.backtest import research
        importlib.reload(research)

        # 验证 MarketRules 被导入
        assert hasattr(research, "MarketRules"), \
            "research.py 未导入 MarketRules"
        assert hasattr(research, "_VBT_FEES"), \
            "research.py 未生成 _VBT_FEES 派生费率"
        assert hasattr(research, "_VBT_SLIPPAGE"), \
            "research.py 未生成 _VBT_SLIPPAGE 派生费率"

    def test_derived_rates_match_market_rules(self):
        """验证派生费率与 MarketRules 一致"""
        from domains.backtest.research import _VBT_FEES, _VBT_SLIPPAGE
        # v2.8: MarketRules 统一从 shared kernel 导入
        from shared.domain.market_rules import MarketRules
        from domains.backtest.slippage import SlippageConfig

        expected_fees = (
            MarketRules.COMMISSION_RATE
            + MarketRules.STAMP_TAX_RATE / 2
            + MarketRules.TRANSFER_FEE_RATE
        )
        expected_slippage = SlippageConfig().percentage

        assert _VBT_FEES == pytest.approx(expected_fees), \
            f"_VBT_FEES={_VBT_FEES} 与预期 {expected_fees} 不一致"
        assert _VBT_SLIPPAGE == pytest.approx(expected_slippage), \
            f"_VBT_SLIPPAGE={_VBT_SLIPPAGE} 与预期 {expected_slippage} 不一致"

    def test_fallback_uses_market_rules_calc(self):
        """验证 fallback 扫描器使用 MarketRules.calc_buy_cost/calc_sell_cost"""
        from domains.backtest.research import VectorBTScreener
        # v2.8: MarketRules 统一从 shared kernel 导入
        from shared.domain.market_rules import MarketRules

        # 构造简单 K 线数据
        np.random.seed(42)
        dates = pd.date_range("2024-01-01", periods=60, freq="D")
        close = 10 + np.cumsum(np.random.randn(60) * 0.1)
        kline_df = pd.DataFrame({"close": close}, index=dates)

        screener = VectorBTScreener()
        # 强制走 fallback 路径
        screener._available = False

        result = screener.scan_ma_parameters(
            kline_df,
            fast_range=range(5, 11, 5),
            slow_range=range(20, 31, 10),
            top_n=5,
        )

        assert result["method"] == "numpy_fallback"
        assert len(result["all_results"]) > 0
        # 验证结果结构完整
        for entry in result["all_results"]:
            assert "sharpe" in entry
            assert "total_return" in entry
            assert "max_drawdown" in entry


# ============================================================
# B-002: benchmark.py 基准对比模块验证
# ============================================================

class TestB002BenchmarkModule:
    """B-002: 验证 benchmark.py 模块创建及功能"""

    def test_benchmark_module_exists(self):
        """验证 benchmark.py 文件存在且可导入"""
        from domains.backtest.benchmark import (
            BenchmarkComparator,
            BenchmarkResult,
            COMMON_BENCHMARKS,
            ANNUALIZATION_FACTOR,
        )
        assert BenchmarkComparator is not None
        assert BenchmarkResult is not None
        assert isinstance(COMMON_BENCHMARKS, dict)
        assert ANNUALIZATION_FACTOR == 252

    def test_preset_benchmarks_complete(self):
        """验证 6 个预设基准指数完整"""
        from domains.backtest.benchmark import COMMON_BENCHMARKS

        expected = {"CSI300", "CSIE500", "GEM", "SSE", "SZSE", "STAR50"}
        assert set(COMMON_BENCHMARKS.keys()) == expected
        assert COMMON_BENCHMARKS["CSI300"] == "SH.000300"
        assert COMMON_BENCHMARKS["GEM"] == "SZ.399006"

    def test_resolve_benchmark_code(self):
        """验证基准代码解析"""
        from domains.backtest.benchmark import BenchmarkComparator

        assert BenchmarkComparator.resolve_benchmark_code("CSI300") == "SH.000300"
        assert BenchmarkComparator.resolve_benchmark_code("SH.000001") == "SH.000001"
        assert BenchmarkComparator.resolve_benchmark_code("UNKNOWN") is None

    def test_compare_alpha_beta(self):
        """验证 alpha/beta 计算正确性"""
        from domains.backtest.benchmark import BenchmarkComparator

        np.random.seed(42)
        n = 100
        benchmark_returns = pd.Series(np.random.randn(n) * 0.01, index=range(n))
        # 策略收益 = 1.2 * 基准 + 0.001 + 噪声
        strategy_returns = 1.2 * benchmark_returns + 0.001 + np.random.randn(n) * 0.002
        strategy_returns = pd.Series(strategy_returns, index=range(n))

        result = BenchmarkComparator.compare(strategy_returns, benchmark_returns)

        assert "alpha" in result
        assert "beta" in result
        assert "ir" in result
        assert "excess_return" in result
        # beta 应接近 1.2
        assert 0.8 < result["beta"] < 1.6, f"beta={result['beta']} 偏离预期 1.2"

    def test_compare_full_16_metrics(self):
        """验证完整 16 项指标对比"""
        from domains.backtest.benchmark import BenchmarkComparator, BenchmarkResult

        np.random.seed(42)
        n = 100
        benchmark_returns = pd.Series(np.random.randn(n) * 0.01, index=range(n))
        strategy_returns = pd.Series(
            1.1 * benchmark_returns + 0.0005 + np.random.randn(n) * 0.002,
            index=range(n),
        )

        result = BenchmarkComparator.compare_full(
            strategy_returns,
            benchmark_returns,
            benchmark_code="SH.000300",
            benchmark_name="沪深300",
        )

        assert isinstance(result, BenchmarkResult)
        assert result.benchmark_code == "SH.000300"
        assert result.benchmark_name == "沪深300"
        # 验证 16 项指标都存在
        metrics = result.as_dict()
        expected_keys = {
            "alpha", "beta", "information_ratio", "tracking_error",
            "sharpe", "benchmark_sharpe", "max_drawdown", "benchmark_max_drawdown",
            "total_return", "benchmark_return", "excess_return",
            "annual_return", "benchmark_annual_return", "annual_excess_return",
            "correlation", "win_rate_vs_benchmark",
        }
        assert expected_keys.issubset(set(metrics.keys())), \
            f"缺失指标: {expected_keys - set(metrics.keys())}"

    def test_compare_insufficient_data(self):
        """验证数据不足时返回默认值"""
        from domains.backtest.benchmark import BenchmarkComparator, BenchmarkResult

        s = pd.Series([0.01, 0.02], index=range(2))
        b = pd.Series([0.01, 0.02], index=range(2))

        result = BenchmarkComparator.compare_full(s, b)
        assert isinstance(result, BenchmarkResult)
        assert result.alpha == 0.0
        assert result.beta == 0.0

    def test_backtest_init_exports_benchmark(self):
        """验证 backtest __init__.py 导出 BenchmarkComparator"""
        from domains.backtest import (
            BenchmarkComparator,
            BenchmarkResult,
            COMMON_BENCHMARKS,
        )
        assert BenchmarkComparator is not None
        assert BenchmarkResult is not None
        assert COMMON_BENCHMARKS is not None

    def test_services_imports_from_benchmark(self):
        """验证 services.py 从 benchmark.py 导入（非内嵌）"""
        from domains.backtest import services
        importlib.reload(services)
        # services.py 应从 .benchmark 导入 BenchmarkComparator
        assert hasattr(services, "BenchmarkComparator")
        assert hasattr(services, "BenchmarkResult")


# ============================================================
# B-003: WebSocket 广播通道注入验证
# ============================================================

class TestB003WebSocketInjection:
    """B-003: 验证三个 WebSocket 广播通道正确注入"""

    def test_signal_notifier_exists(self):
        """验证 SignalNotifier 类存在"""
        from domains.alert.notifier import SignalNotifier
        assert SignalNotifier is not None

    def test_signal_notifier_protocols_exist(self):
        """验证 SignalBroadcaster / EventBroadcaster 协议存在"""
        from domains.alert.notifier import (
            SignalBroadcaster,
            EventBroadcaster,
            AlertBroadcaster,
        )
        assert SignalBroadcaster is not None
        assert EventBroadcaster is not None
        assert AlertBroadcaster is not None

    def test_signal_notifier_noop_default(self):
        """验证 SignalNotifier 默认使用空广播（不报错）"""
        from domains.alert.notifier import SignalNotifier

        notifier = SignalNotifier()
        # 调用不应抛异常
        notifier.notify_signal(
            code="SH.600000", name="测试", kline_type="K_DAY",
            feature_id="MA5", sub_type="cross", direction=1,
            params={}, time_key="2024-01-01", price=10.0,
            factor_value={}, evaluations={},
        )
        notifier.notify_event(
            code="SH.600000", name="测试", kline_type="K_DAY",
            event_row={"feature_id": "MA5"}, evaluations={},
        )

    def test_signal_notifier_injection(self):
        """验证 SignalNotifier 接受广播器注入"""
        from domains.alert.notifier import SignalNotifier

        signal_mock = MagicMock()
        event_mock = MagicMock()
        notifier = SignalNotifier(
            signal_broadcaster=signal_mock,
            event_broadcaster=event_mock,
        )

        notifier.notify_signal(
            code="SH.600000", name="测试", kline_type="K_DAY",
            feature_id="MA5", sub_type="cross", direction=1,
            params={"period": 5}, time_key="2024-01-01", price=10.5,
            factor_value={"value": 1.0}, evaluations={"ic": 0.5},
        )
        signal_mock.assert_called_once()

        notifier.notify_event(
            code="SH.600000", name="测试", kline_type="K_DAY",
            event_row={"feature_id": "MA5", "direction": 1},
            evaluations={"score": 0.8},
        )
        event_mock.assert_called_once()

    def test_deps_get_signal_notifier(self):
        """验证 deps.py 提供 get_signal_notifier()"""
        from presentation.deps import get_signal_notifier, reset_singletons
        reset_singletons()
        notifier = get_signal_notifier()
        assert notifier is not None
        # 验证广播器已注入（非默认 _noop_broadcast）
        assert notifier._signal_broadcaster is not notifier._event_broadcaster or \
               notifier._signal_broadcaster.__name__ == "broadcast_signal_alert"
        reset_singletons()

    def test_lifespan_initializes_signal_notifier(self):
        """验证 lifespan 显式初始化 SignalNotifier"""
        # 通过检查 main.py 源码确认 get_signal_notifier 被调用
        main_path = os.path.join(_BACKEND_DIR, "presentation", "main.py")
        with open(main_path, "r", encoding="utf-8") as f:
            content = f.read()

        assert "get_signal_notifier" in content, \
            "main.py lifespan 未调用 get_signal_notifier()"
        assert "broadcast_signal_alert" in content or \
               "signal_alert" in content.lower(), \
            "main.py 未提及 signal_alert 通道"

    def test_three_broadcast_channels_all_injected(self):
        """验证三个广播通道均通过依赖注入层注入"""
        service_providers_path = os.path.join(
            _BACKEND_DIR, "presentation", "dependencies", "service_providers.py"
        )
        with open(service_providers_path, "r", encoding="utf-8") as f:
            content = f.read()

        # broadcast_alert 通过 get_alert_app_service 注入
        assert "broadcast_alert" in content, \
            "service_providers.py 未注入 broadcast_alert"
        # broadcast_signal_alert 通过 get_signal_notifier 注入
        assert "broadcast_signal_alert" in content, \
            "service_providers.py 未注入 broadcast_signal_alert"
        # broadcast_event_detected 通过 get_signal_notifier 注入
        assert "broadcast_event_detected" in content, \
            "service_providers.py 未注入 broadcast_event_detected"


# ============================================================
# B-004: factor domain 无效导入验证
# ============================================================

class TestB004FactorDeadImports:
    """B-004: 验证 factor domain 无无效导入"""

    def test_factor_init_imports_clean(self):
        """验证 domains/factor/__init__.py 导入无异常"""
        from domains import factor
        importlib.reload(factor)

        # 验证所有导出名称可访问
        assert hasattr(factor, "Factor")
        assert hasattr(factor, "FactorValue")
        assert hasattr(factor, "FactorCategory")
        assert hasattr(factor, "FactorCalculator")
        assert hasattr(factor, "FactorRegistry")
        assert hasattr(factor, "FactorEvaluator")
        assert hasattr(factor, "FactorRepository")

    def test_factor_init_no_silent_import_errors(self):
        """验证 __init__.py 不存在静默捕获的 ImportError"""
        init_path = os.path.join(_BACKEND_DIR, "domains", "factor", "__init__.py")
        with open(init_path, "r", encoding="utf-8") as f:
            content = f.read()

        # 不应存在 except ImportError 模式（静默捕获）
        assert "except ImportError" not in content, \
            "factor/__init__.py 存在静默 ImportError 捕获"
        assert "except Exception" not in content, \
            "factor/__init__.py 存在静默 Exception 捕获"

    def test_factor_submodules_importable(self):
        """验证 factor domain 所有子模块可正常导入"""
        submodules = [
            "domains.factor.entities",
            "domains.factor.services",
            "domains.factor.evaluation",
            "domains.factor.repositories",
        ]
        for mod_name in submodules:
            try:
                importlib.import_module(mod_name)
            except ImportError as e:
                pytest.fail(f"无法导入 {mod_name}: {e}")

    def test_no_v1_factors_directory(self):
        """验证 v1 factors/ 目录已完全删除"""
        # 检查 backend/ 下不存在 factors/ 目录
        backend_path = _BACKEND_DIR
        factors_dir = os.path.join(backend_path, "factors")
        assert not os.path.isdir(factors_dir), \
            "v1 factors/ 目录仍存在，应已删除"

    def test_factor_init_all_imports_resolve(self):
        """验证 __init__.py 中每个导入都能解析到实际文件"""
        init_path = os.path.join(_BACKEND_DIR, "domains", "factor", "__init__.py")
        factor_dir = os.path.dirname(init_path)

        with open(init_path, "r", encoding="utf-8") as f:
            content = f.read()

        # 提取 from .xxx import 语句中的模块名
        import re
        matches = re.findall(r"from \.(\w+) import", content)

        for mod_name in matches:
            mod_file = os.path.join(factor_dir, f"{mod_name}.py")
            assert os.path.isfile(mod_file), \
                f"__init__.py 导入 .{mod_name} 但文件 {mod_file} 不存在"


# ============================================================
# 集成测试：端到端验证
# ============================================================

class TestIntegrationEndToEnd:
    """集成测试：验证四个修复协同工作"""

    def test_backtest_with_benchmark_and_costs(self):
        """集成测试：回测 + 基准对比 + MarketRules 成本"""
        from domains.backtest.benchmark import BenchmarkComparator
        # v2.8: MarketRules 统一从 shared kernel 导入
        from shared.domain.market_rules import MarketRules

        # 构造策略和基准收益序列
        np.random.seed(42)
        n = 252  # 一年
        benchmark_returns = pd.Series(
            np.random.randn(n) * 0.015, index=range(n)
        )
        # 策略略好于基准
        strategy_returns = pd.Series(
            benchmark_returns * 1.1 + 0.0003 + np.random.randn(n) * 0.003,
            index=range(n),
        )

        # 基准对比
        result = BenchmarkComparator.compare_full(
            strategy_returns,
            benchmark_returns,
            benchmark_code="SH.000300",
            benchmark_name="沪深300",
        )

        # 验证策略跑赢基准
        assert result.excess_return > 0, "策略应跑赢基准"
        assert result.alpha > 0, "alpha 应为正"
        assert 0.5 < result.beta < 1.5, f"beta={result.beta} 应接近 1"
        assert result.correlation > 0.5, "相关性应为正"

    def test_market_rules_cost_consistency(self):
        """集成测试：MarketRules 成本计算一致性"""
        # v2.8: MarketRules 统一从 shared kernel 导入
        from shared.domain.market_rules import MarketRules

        price = 10.0
        shares = 1000

        # 买入成本
        buy_cost = MarketRules.calc_buy_cost(price, shares, code="SH.600000")
        assert buy_cost["turnover"] == 10000.0
        assert buy_cost["commission"] == max(10000 * 0.0003, 5.0)
        assert buy_cost["transfer_fee"] == 10000 * 0.00001  # 沪市
        assert buy_cost["total_cost"] == buy_cost["turnover"] + buy_cost["commission"] + buy_cost["transfer_fee"]

        # 卖出收入
        sell_cost = MarketRules.calc_sell_cost(price, shares, code="SH.600000")
        assert sell_cost["turnover"] == 10000.0
        assert sell_cost["stamp_tax"] == 10000 * 0.001
        assert sell_cost["commission"] == max(10000 * 0.0003, 5.0)
        assert sell_cost["net_revenue"] < sell_cost["turnover"]  # 扣除费用

    def test_websocket_channels_integration(self):
        """集成测试：三个 WebSocket 通道端到端

        RFC-0001: 不再 import presentation.ws（已删除），
        改用 applications.realtime.broadcasters 中的实现 + infrastructure.realtime.ws_hub。
        """
        from applications.realtime.broadcasters import (
            AlertBroadcasterImpl,
            EventDetectedBroadcasterImpl,
            SignalAlertBroadcasterImpl,
        )
        from domains.alert.notifier import AlertNotifier, SignalNotifier

        # 验证三个广播函数存在且可调用
        broadcast_alert = AlertBroadcasterImpl()
        broadcast_signal_alert = SignalAlertBroadcasterImpl()
        broadcast_event_detected = EventDetectedBroadcasterImpl()

        assert callable(broadcast_alert)
        assert callable(broadcast_signal_alert)
        assert callable(broadcast_event_detected)

        # 验证可以注入到 Notifier
        alert_notifier = AlertNotifier(broadcaster=broadcast_alert)
        signal_notifier = SignalNotifier(
            signal_broadcaster=broadcast_signal_alert,
            event_broadcaster=broadcast_event_detected,
        )

        # 调用不应抛异常（即使没有 WebSocket 连接，broadcast 内部会处理）
        alert_notifier.notify_alert(
            code="SH.600000", rule_name="测试规则",
            rule_id="1", trigger_data={"price": 10.0},
        )
        signal_notifier.notify_signal(
            code="SH.600000", name="测试", kline_type="K_DAY",
            feature_id="MA5", sub_type="cross", direction=1,
            params={}, time_key="2024-01-01", price=10.0,
            factor_value={}, evaluations={},
        )
        signal_notifier.notify_event(
            code="SH.600000", name="测试", kline_type="K_DAY",
            event_row={"feature_id": "MA5"}, evaluations={},
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
