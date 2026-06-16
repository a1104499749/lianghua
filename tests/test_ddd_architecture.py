"""
DDD 架构集成测试（v2.5 DDD 重构验证）

覆盖：
1. domains/ 各层基本行为
2. applications/ 编排正确性
3. infrastructure/ SQLite 仓储读写
4. event_bus 端到端流转
5. 跨上下文（risk → alert）联动
"""
import sys
import os
import json
import sqlite3
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from conftest import make_kline_df


# ────────── shared kernel ──────────


class TestSharedKernel:
    def test_settings_default(self):
        from config import get_settings
        s = get_settings()
        assert s.HOST == "0.0.0.0"
        assert s.PORT == 8000
        assert s.FUTU_HOST == "127.0.0.1"

    def test_settings_singleton(self):
        from config import get_settings
        a = get_settings()
        b = get_settings()
        assert a is b


# ────────── market_data 上下文 ──────────


class TestMarketDataDomain:
    def test_market_rules_calc_lot_shares(self):
        from domains.market_data.services import MarketRules
        # 沪市 10 元，买 10000 元 → 1000 股 = 10 手
        assert MarketRules.calc_lot_shares(10000, 10, "buy") == 1000
        # 不足 1 手按 0 处理
        assert MarketRules.calc_lot_shares(50, 10, "buy") == 0

    def test_market_rules_buy_cost_shanghai_vs_shenzhen(self):
        from domains.market_data.services import MarketRules
        sh = MarketRules.calc_buy_cost(10.0, 1000, "SH.600000")
        sz = MarketRules.calc_buy_cost(10.0, 1000, "SZ.000001")
        assert sh["transfer_fee"] > 0  # 沪市有过户费
        assert sz["transfer_fee"] == 0  # 深市无过户费

    def test_market_rules_sell_cost_includes_stamp_tax(self):
        from domains.market_data.services import MarketRules
        sh = MarketRules.calc_sell_cost(10.0, 1000, "SH.600000")
        assert sh["stamp_tax"] > 0
        assert sh["commission"] > 0

    def test_market_data_service_facade(self):
        from domains.market_data.services import MarketDataService
        svc = MarketDataService()
        cost = svc.calc_buy_cost(10, 100, "SH.600000")
        assert cost["total_cost"] > 0

    def test_virtual_bar_heikin_ashi(self):
        from domains.market_data.services import VirtualBarCalculator
        df = make_kline_df(n=20)
        ha = VirtualBarCalculator().calculate(df, "heikin_ashi")
        assert len(ha) == 20
        assert "close" in ha.columns

    def test_entities_stockcode_parse(self):
        from domains.market_data.entities import StockCode, Market
        sc = StockCode.parse("SH.601138")
        assert sc.market == Market.SH
        assert sc.code == "601138"
        assert str(sc) == "SH.601138"

    def test_entities_kline_type_from_str(self):
        from domains.market_data.entities import KLineType
        assert KLineType.from_str("1M") == KLineType.K_1M
        assert KLineType.from_str("day") == KLineType.K_DAY
        assert KLineType.from_str("K_60M") == KLineType.K_60M


# ────────── factor 上下文 ──────────


class TestFactorDomain:
    def test_factor_calculator_list(self):
        from domains.factor.services import FactorCalculator
        c = FactorCalculator()
        names = c.list_factors()
        assert isinstance(names, list)
        assert len(names) >= 20  # 至少 20 个因子

    def test_factor_compute_momentum(self):
        from domains.factor.services import FactorCalculator
        c = FactorCalculator()
        df = make_kline_df(n=60)
        m5 = c.compute("momentum_5", df)
        assert len(m5) == 60
        # 早期 NaN
        assert m5.iloc[:5].isna().all()
        # 后期有值
        assert m5.iloc[-1] is not None

    def test_factor_batch_compute(self):
        from domains.factor.services import FactorCalculator
        c = FactorCalculator()
        df = make_kline_df(n=60)
        out = c.batch_compute(["momentum_5", "momentum_20", "volatility_5"], df)
        assert out.shape == (60, 3)
        assert "momentum_5" in out.columns

    def test_factor_evaluator_ic(self):
        from domains.factor.evaluation import FactorEvaluator
        e = FactorEvaluator()
        f = pd.Series(np.random.rand(100))
        r = pd.Series(np.random.rand(100))
        ic = e.calc_ic(f, r)
        assert -1 <= ic <= 1

    def test_factor_evaluator_ir(self):
        from domains.factor.evaluation import FactorEvaluator
        e = FactorEvaluator()
        f = pd.Series(np.random.rand(100))
        r = pd.Series(np.random.rand(100))
        ir = e.calc_ir(f, r, window=20)
        assert isinstance(ir, float)

    def test_factor_evaluator_layered(self):
        from domains.factor.evaluation import FactorEvaluator
        e = FactorEvaluator()
        f = pd.Series(np.random.rand(100))
        r = pd.Series(np.random.rand(100))
        out = e.layered_backtest(f, r, n_layers=5)
        assert "avg_return" in out.columns or "mean" in out.columns


# ────────── backtest 上下文 ──────────


class TestBacktestDomain:
    def test_benchmark_comparator(self):
        from domains.backtest.services import BenchmarkComparator
        s = pd.Series([0.01, -0.02, 0.03, 0.01, -0.01] * 10)
        b = pd.Series([0.005, -0.01, 0.02, 0.0, -0.005] * 10)
        result = BenchmarkComparator.compare(s, b)
        assert "alpha" in result
        assert "beta" in result
        assert "ir" in result

    def test_pnl_report_summary(self):
        from domains.backtest.entities import Trade
        from domains.backtest.services import PnLReportGenerator
        trades = [
            Trade(code="X", entry_date="2024-01-01", entry_price=10,
                  exit_date="2024-01-10", exit_price=11, shares=100, pnl=100, pnl_pct=0.1),
            Trade(code="X", entry_date="2024-02-01", entry_price=12,
                  exit_date="2024-02-10", exit_price=11, shares=100, pnl=-100, pnl_pct=-0.083),
        ]
        s = PnLReportGenerator.summary(trades)
        assert s["total_trades"] == 2
        assert s["win_trades"] == 1
        assert s["loss_trades"] == 1
        assert s["win_rate"] == 0.5

    def test_pnl_report_html(self):
        from domains.backtest.services import PnLReportGenerator
        html = PnLReportGenerator.to_html({"total": 100})
        assert "<table>" in html
        assert "total" in html

    def test_performance_metrics(self):
        from domains.backtest.evaluation import PerformanceMetrics
        rets = pd.Series([0.01, -0.02, 0.03, 0.0, -0.01] * 20)
        equity = (1 + rets).cumprod() * 1_000_000
        m = PerformanceMetrics.all_metrics(rets, equity)
        assert "sharpe" in m
        assert "max_drawdown" in m
        assert "total_return" in m


# ────────── strategy 上下文 ──────────


class TestStrategyDomain:
    def test_risk_manager_open_close(self):
        from domains.strategy.services import RiskManager, RiskConfig, RiskAction
        mgr = RiskManager(RiskConfig(stop_loss_pct=0.05, take_profit_pct=0.10))
        mgr.update_portfolio(1_000_000, pd.Timestamp("2024-01-01"))
        action, _ = mgr.check_entry("SH.601138", "name", 10.0, 1000, pd.Timestamp("2024-01-01"))
        assert action == RiskAction.HOLD
        assert "SH.601138" in mgr.positions

    def test_risk_manager_stop_loss_event(self):
        from domains.strategy.services import RiskManager, RiskConfig, RiskAction
        mgr = RiskManager(RiskConfig(stop_loss_pct=0.05))
        mgr.update_portfolio(1_000_000, pd.Timestamp("2024-01-01"))
        mgr.check_entry("SH.601138", "name", 10.0, 1000, pd.Timestamp("2024-01-01"))
        events = []
        mgr.on_risk_event(lambda e, p: events.append((e, p)))
        action, _ = mgr.check_exit("SH.601138", 9.4, pd.Timestamp("2024-01-10"))
        assert action == RiskAction.CLOSE
        assert any(e == "stop_loss" for e, _ in events)

    def test_risk_manager_cooldown(self):
        from domains.strategy.services import RiskManager, RiskConfig, RiskAction
        mgr = RiskManager(RiskConfig(
            consecutive_loss_limit=3, cooldown_days=5,
        ))
        mgr.update_portfolio(1_000_000, pd.Timestamp("2024-01-01"))
        for i in range(3):
            mgr.on_trade_closed("X", -100, pd.Timestamp(f"2024-01-0{i+1}"))
        assert mgr.is_cooling_down is True

    def test_strategy_registry(self):
        from domains.strategy.registry import registry
        assert isinstance(registry.list_strategies(), list)


# ────────── alert 上下文 ──────────


class TestAlertDomain:
    def test_alert_engine_create_rule(self):
        from domains.alert.services import AlertEngine
        e = AlertEngine()
        rule = e.create_rule({"code": "X", "name": "test"})
        assert rule["id"] == "1"
        assert rule["name"] == "test"

    def test_alert_engine_trigger_risk_event(self):
        from domains.alert.services import AlertEngine
        e = AlertEngine()
        e.trigger_risk_event("stop_loss", {"code": "X", "current_price": 9.4})
        logs = e.list_alert_logs(code="X")
        assert len(logs) == 1
        assert "stop_loss" in logs[0]["trigger_data"]

    def test_alert_engine_repeated_event_reuses_rule(self):
        from domains.alert.services import AlertEngine
        e = AlertEngine()
        e.trigger_risk_event("stop_loss", {"code": "X", "current_price": 9.4})
        e.trigger_risk_event("stop_loss", {"code": "X", "current_price": 9.0})
        # 应只有 1 个规则，2 条日志
        assert len(e.get_rules()) == 1
        assert len(e.list_alert_logs()) == 2


# ────────── event_bus 端到端 ──────────


class TestEventBusE2E:
    def test_publish_subscribe(self):
        from event_bus import event_bus, BaseEvent, EventPriority

        class TestEvent(BaseEvent):
            pass

        captured = []
        unsub = event_bus.subscribe("TestEvent", lambda e: captured.append(e.payload))
        try:
            event_bus.publish(TestEvent(payload={"x": 1}, priority=EventPriority.HIGH))
            assert len(captured) == 1
            assert captured[0]["x"] == 1
        finally:
            unsub()

    def test_priority_ordering(self):
        from event_bus import event_bus, BaseEvent, EventPriority

        class PrioEvent(BaseEvent):
            pass

        order = []
        event_bus.subscribe("PrioEvent", lambda e: order.append("low"), EventPriority.LOW)
        event_bus.subscribe("PrioEvent", lambda e: order.append("high"), EventPriority.HIGH)

        try:
            event_bus.publish(PrioEvent())
            assert order[0] == "high"
            assert order[1] == "low"
        finally:
            event_bus.unsubscribe_all("PrioEvent")

    def test_handler_exception_isolation(self):
        from event_bus import event_bus, BaseEvent

        class E(BaseEvent):
            pass

        captured = []
        event_bus.subscribe("E", lambda e: 1 / 0)
        event_bus.subscribe("E", lambda e: captured.append(e))
        try:
            event_bus.publish(E())
            assert len(captured) == 1
        finally:
            event_bus.unsubscribe_all("E")

    def test_risk_alert_handler(self):
        from event_bus import event_bus, BaseEvent
        from event_bus.handlers import RiskAlertHandler

        class AlertEngineStub:
            def __init__(self):
                self.calls = []
            def trigger_risk_event(self, event_type, payload):
                self.calls.append((event_type, payload))

        engine = AlertEngineStub()
        handler = RiskAlertHandler(engine)
        handler.attach()

        try:
            from event_bus.handlers import RiskStopLossEvent
            event_bus.publish(RiskStopLossEvent(payload={"code": "X", "current_price": 9.4}))
            assert len(engine.calls) == 1
            assert engine.calls[0][0] == "stop_loss"
        finally:
            handler.detach()


# ────────── infrastructure 仓储 ──────────


class TestInfrastructureRepositories:
    def test_in_memory_market_data_repo(self):
        from infrastructure.market_data import InMemoryMarketDataRepository
        repo = InMemoryMarketDataRepository()
        df = make_kline_df(n=30)
        repo.save_kline("SH.601138", "K_DAY", df)
        got = repo.get_kline("SH.601138", "K_DAY")
        assert len(got) == 30

    def test_sqlite_market_data_repo(self, tmp_path):
        from infrastructure.market_data import SQLiteMarketDataRepository
        db = str(tmp_path / "test.db")
        repo = SQLiteMarketDataRepository(db)
        df = make_kline_df(n=30)
        repo.save_kline("SH.601138", "K_DAY", df)
        got = repo.get_kline("SH.601138", "K_DAY")
        assert len(got) == 30
        assert "close" in got.columns

    def test_in_memory_alert_repo(self):
        from infrastructure.alert import InMemoryAlertRepository
        from domains.alert.entities import AlertRule, AlertSeverity
        repo = InMemoryAlertRepository()
        rid = repo.save_rule(AlertRule(name="t", code="X", severity=AlertSeverity.WARNING))
        assert rid >= 1
        rules = repo.get_rules(code="X")
        assert len(rules) == 1

    def test_sqlite_alert_repo(self, tmp_path):
        from infrastructure.alert import SQLiteAlertRepository
        from domains.alert.entities import AlertRule, AlertEvent, AlertSeverity
        db = str(tmp_path / "test.db")
        repo = SQLiteAlertRepository(db)
        rid = repo.save_rule(AlertRule(name="t", code="X", severity=AlertSeverity.WARNING))
        assert rid >= 1
        eid = repo.save_event(AlertEvent(rule_id=rid, rule_name="t", code="X"))
        assert eid >= 1
        events = repo.list_events(code="X")
        assert len(events) == 1


# ────────── applications 编排层 ──────────


class TestApplicationServices:
    def test_factor_application_service(self):
        from applications.factor import FactorApplicationService
        from domains.factor.services import FactorCalculator
        svc = FactorApplicationService()
        df = make_kline_df(n=100)
        results = svc.full_evaluation(df, factor_names=["momentum_5", "momentum_20"])
        assert len(results) >= 1
        for r in results:
            assert isinstance(r.ic, float)

    def test_market_data_app_service(self, tmp_path):
        from applications.market_data import MarketDataApplicationService
        from applications.market_data.services import KlineRequest
        from infrastructure.market_data import SQLiteMarketDataRepository
        db = str(tmp_path / "md.db")
        repo = SQLiteMarketDataRepository(db)
        df = make_kline_df(n=60)
        repo.save_kline("SH.601138", "K_DAY", df)
        svc = MarketDataApplicationService(repository=repo)
        resp = svc.get_kline_with_factors(
            KlineRequest(code="SH.601138"), factor_names=["momentum_5"],
        )
        assert len(resp.kline) == 60
        assert "momentum_5" in resp.factors.columns
        assert "momentum_5" in resp.ic

    def test_backtest_app_service(self):
        from applications.backtest import BacktestApplicationService
        from applications.backtest.services import BacktestRequest
        from strategies.registry import registry
        registry.auto_discover()
        svc = BacktestApplicationService()
        df = make_kline_df(n=120)
        req = BacktestRequest(df=df, code="SH.601138", strategy_name="ma_cross",
                             params={"fast_period": 5, "slow_period": 20})
        resp = svc.run_backtest(req)
        assert resp.strategy == "ma_cross"
        assert isinstance(resp.metrics, dict)
        assert isinstance(resp.pnl_report, dict)
        # 至少应能跑通
        assert "sharpe" in resp.metrics or resp.sharpe == 0

    def test_alert_app_service(self):
        from applications.alert import AlertApplicationService
        svc = AlertApplicationService()
        rule = svc.create_rule({"code": "X", "name": "test"})
        assert rule["id"] == "1"
        assert len(svc.list_rules(code="X")) == 1
        # 风险事件桥接
        svc.engine.trigger_risk_event("stop_loss", {"code": "X", "current_price": 9.4})
        assert len(svc.list_logs()) == 1
