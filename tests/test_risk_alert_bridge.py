"""
RiskAlertBridge 测试（v2.5 R-002）
- 验证 RiskManager 触发事件时桥接器正确转发
- 验证 alert_engine 收到对应规则 + 日志
- 验证回调异常隔离（不阻断主流程）
"""
import sys
import os
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from risk.risk_manager import (
    RiskManager,
    RiskConfig,
    RiskAction,
    RISK_EVENT_STOP_LOSS,
    RISK_EVENT_TAKE_PROFIT,
    RISK_EVENT_PARTIAL_TAKE_PROFIT,
    RISK_EVENT_DRAWDOWN,
    RISK_EVENT_COOLDOWN,
)
from risk.risk_alert_bridge import RiskAlertBridge, EVENT_RULE_PREFIX_MAP


class FakeAlertEngine:
    """最小化 alert_engine 替身，记录所有调用"""

    def __init__(self):
        self.rules: list = []
        self.logs: list = []
        self.notify_calls: list = []

    def create_rule(self, data: dict) -> dict:
        rid = len(self.rules) + 1
        rule = {
            "id": str(rid),
            "code": data["code"],
            "name": data["name"],
            "period": data.get("period", "day"),
            "conditions": data.get("conditions", []),
            "logic": data.get("logic", "AND"),
            "enabled": data.get("enabled", True),
        }
        self.rules.append(rule)
        return rule

    def get_rules(self, code: str = None):
        if code is None:
            return list(self.rules)
        return [r for r in self.rules if r["code"] == code]

    def save_alert_log(self, rule_id: int, rule_name: str, code: str, trigger_data: str):
        self.logs.append({
            "rule_id": rule_id,
            "rule_name": rule_name,
            "code": code,
            "trigger_data": trigger_data,
        })

    # 提供 notifier 属性
    @property
    def notifier(self):
        return None


# ─────────────────────── RiskManager 事件触发 ───────────────────────


class TestRiskManagerEmitsEvents:
    def _build_manager_with_position(self, entry_price=10.0, current_price=11.0):
        mgr = RiskManager(RiskConfig(
            stop_loss_enabled=True,
            stop_loss_pct=0.05,
            take_profit_enabled=True,
            take_profit_pct=0.10,
        ))
        mgr.update_portfolio(1_000_000, pd.Timestamp("2024-01-01"))
        mgr.check_entry(
            code="SH.601138",
            name="平安银行",
            price=entry_price,
            shares=1000,
            current_date=pd.Timestamp("2024-01-01"),
        )
        return mgr

    def test_subscribe_returns_unsubscribe(self):
        """on_risk_event 应返回 unsubscribe 函数"""
        mgr = RiskManager()
        cb = lambda e, p: None
        unsub = mgr.on_risk_event(cb)
        assert cb in mgr._risk_event_callbacks
        unsub()
        assert cb not in mgr._risk_event_callbacks

    def test_stop_loss_emits_event(self):
        """止损触发应发出 stop_loss 事件"""
        mgr = self._build_manager_with_position(entry_price=10.0, current_price=11.0)
        events = []
        mgr.on_risk_event(lambda e, p: events.append((e, p)))

        # 跌穿 5% 止损
        action, reason = mgr.check_exit(
            code="SH.601138",
            current_price=9.4,  # -6%
            current_date=pd.Timestamp("2024-01-10"),
        )
        assert action == RiskAction.CLOSE
        assert "止损" in reason
        assert any(e == RISK_EVENT_STOP_LOSS for e, _ in events)

    def test_take_profit_emits_event(self):
        """止盈触发应发出 take_profit 事件"""
        mgr = self._build_manager_with_position(entry_price=10.0, current_price=11.0)
        events = []
        mgr.on_risk_event(lambda e, p: events.append((e, p)))

        # 涨超 10% 止盈
        action, reason = mgr.check_exit(
            code="SH.601138",
            current_price=11.5,  # +15%
            current_date=pd.Timestamp("2024-01-10"),
        )
        assert action == RiskAction.CLOSE
        assert "止盈" in reason
        assert any(e == RISK_EVENT_TAKE_PROFIT for e, _ in events)

    def test_no_event_when_hold(self):
        """HOLD 状态不应触发任何事件"""
        mgr = self._build_manager_with_position(entry_price=10.0, current_price=10.0)
        events = []
        mgr.on_risk_event(lambda e, p: events.append((e, p)))

        action, _ = mgr.check_exit(
            code="SH.601138",
            current_price=10.2,  # +2%, 在 ±5% 范围内
            current_date=pd.Timestamp("2024-01-02"),
        )
        assert action == RiskAction.HOLD
        assert events == []

    def test_event_payload_contains_code_and_price(self):
        """事件 payload 应包含 code/price 等关键字段"""
        mgr = self._build_manager_with_position()
        captured = []
        mgr.on_risk_event(lambda e, p: captured.append((e, p)))

        mgr.check_exit("SH.601138", 9.4, pd.Timestamp("2024-01-10"))
        assert len(captured) == 1
        event_type, payload = captured[0]
        assert event_type == RISK_EVENT_STOP_LOSS
        assert payload["code"] == "SH.601138"
        assert payload["current_price"] == 9.4
        assert payload["entry_price"] == 10.0
        assert "reason" in payload
        assert "pnl_pct" in payload

    def test_callback_exception_does_not_break_main_flow(self):
        """回调异常应被隔离，不影响 check_exit 主流程"""
        mgr = self._build_manager_with_position()

        def bad_callback(e, p):
            raise RuntimeError("subscriber error")

        mgr.on_risk_event(bad_callback)
        mgr.on_risk_event(lambda e, p: None)  # 正常回调

        # 应正常返回 CLOSE，不抛异常
        action, reason = mgr.check_exit("SH.601138", 9.4, pd.Timestamp("2024-01-10"))
        assert action == RiskAction.CLOSE


# ─────────────────────── RiskAlertBridge 转发 ───────────────────────


class TestRiskAlertBridge:
    def test_attach_registers_callback(self):
        """attach 应注册回调"""
        mgr = RiskManager()
        engine = FakeAlertEngine()
        bridge = RiskAlertBridge(engine)
        bridge.attach(mgr)
        assert len(mgr._risk_event_callbacks) == 1

    def test_detach_unsubscribes(self):
        """detach 应注销所有回调"""
        mgr = RiskManager()
        engine = FakeAlertEngine()
        bridge = RiskAlertBridge(engine)
        bridge.attach(mgr)
        bridge.attach(mgr)  # 再 attach 一次
        bridge.detach()
        assert len(mgr._risk_event_callbacks) == 0

    def test_event_creates_rule_and_log(self):
        """触发事件应创建告警规则 + 写入日志"""
        mgr = RiskManager(RiskConfig(stop_loss_pct=0.05, take_profit_pct=0.10))
        mgr.update_portfolio(1_000_000, pd.Timestamp("2024-01-01"))
        mgr.check_entry("SH.601138", "平安银行", 10.0, 1000, pd.Timestamp("2024-01-01"))

        engine = FakeAlertEngine()
        bridge = RiskAlertBridge(engine)
        bridge.attach(mgr)

        # 触发止损
        mgr.check_exit("SH.601138", 9.4, pd.Timestamp("2024-01-10"))

        # 应有 1 个规则 + 1 个日志
        assert len(engine.rules) == 1
        assert engine.rules[0]["code"] == "SH.601138"
        assert engine.rules[0]["name"] == EVENT_RULE_PREFIX_MAP[RISK_EVENT_STOP_LOSS]
        assert len(engine.logs) == 1
        assert engine.logs[0]["code"] == "SH.601138"
        assert "stop_loss" in engine.logs[0]["trigger_data"]

    def test_repeated_event_reuses_rule(self):
        """重复触发同一事件应复用规则，不创建新规则"""
        mgr = RiskManager(RiskConfig(stop_loss_pct=0.05))
        mgr.update_portfolio(1_000_000, pd.Timestamp("2024-01-01"))
        mgr.check_entry("SH.601138", "name", 10.0, 1000, pd.Timestamp("2024-01-01"))

        engine = FakeAlertEngine()
        bridge = RiskAlertBridge(engine)
        bridge.attach(mgr)

        # 第一次触发止损
        mgr.check_exit("SH.601138", 9.4, pd.Timestamp("2024-01-10"))
        # 第二次（开新仓后再触发）
        mgr.check_entry("SH.601138", "name", 10.0, 1000, pd.Timestamp("2024-01-11"))
        mgr.check_exit("SH.601138", 9.4, pd.Timestamp("2024-01-20"))

        # 规则仍应只有 1 个
        assert len(engine.rules) == 1
        # 日志应有 2 条
        assert len(engine.logs) == 2

    def test_no_alert_engine_no_error(self):
        """无 alert_engine 时桥接器不报错"""
        mgr = RiskManager()
        bridge = RiskAlertBridge(alert_engine=None)
        bridge.attach(mgr)
        # 不应抛异常
        assert len(mgr._risk_event_callbacks) == 1

    def test_bridge_swallows_callback_errors(self):
        """alert_engine 接口异常时应被捕获，不影响主流程"""
        class BrokenEngine:
            def get_rules(self, code=None):
                raise RuntimeError("broken")

        mgr = RiskManager()
        bridge = RiskAlertBridge(BrokenEngine())
        bridge.attach(mgr)

        # 不应抛异常
        mgr._emit_risk_event(RISK_EVENT_STOP_LOSS, {"code": "X", "current_price": 1})


# ─────────────────────── 事件类型常量 ───────────────────────


class TestEventTypeConstants:
    def test_all_event_types_have_prefix(self):
        """所有 5 类风险事件都应有规则名前缀"""
        expected = {
            RISK_EVENT_STOP_LOSS,
            RISK_EVENT_TAKE_PROFIT,
            RISK_EVENT_PARTIAL_TAKE_PROFIT,
            RISK_EVENT_DRAWDOWN,
            RISK_EVENT_COOLDOWN,
        }
        assert set(EVENT_RULE_PREFIX_MAP.keys()) == expected
        for name in EVENT_RULE_PREFIX_MAP.values():
            assert "风控" in name
