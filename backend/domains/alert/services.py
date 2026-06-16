"""
告警领域服务（v2.5 DDD domains/alert/services.py）

AlertEngine 门面：规则管理、事件触发、日志保存（DDD 纯净实现）。
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from .entities import AlertRule, AlertEvent, AlertSeverity

logger = logging.getLogger(__name__)


class AlertEngine:
    """告警引擎（DDD 纯净实现）

    职责：
    1. 规则 CRUD
    2. 事件触发 → 日志记录
    3. 风险事件转发（兼容 RiskAlertBridge 协议）
    4. 通知器抽象
    """

    def __init__(self, repository: Optional[Any] = None, notifier: Optional[Any] = None):
        self.repository = repository
        self.notifier = notifier
        self._rules: List[Dict[str, Any]] = []
        self._logs: List[Dict[str, Any]] = []
        self._next_rule_id = 1

    # ────────── 规则管理 ──────────

    def create_rule(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """创建告警规则"""
        rule = {
            "id": str(self._next_rule_id),
            "code": data.get("code", ""),
            "name": data.get("name", ""),
            "period": data.get("period", "day"),
            "conditions": data.get("conditions", []),
            "logic": data.get("logic", "AND"),
            "enabled": data.get("enabled", True),
        }
        self._next_rule_id += 1
        self._rules.append(rule)
        return rule

    def get_rules(self, code: Optional[str] = None) -> List[Dict[str, Any]]:
        if code is None:
            return list(self._rules)
        return [r for r in self._rules if r["code"] == code]

    def update_rule(self, rule_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        for r in self._rules:
            if r["id"] == rule_id:
                r.update(data)
                return r
        return None

    def delete_rule(self, rule_id: str) -> bool:
        for i, r in enumerate(self._rules):
            if r["id"] == rule_id:
                self._rules.pop(i)
                return True
        return False

    # ────────── 事件触发 ──────────

    def save_alert_log(
        self,
        rule_id: int,
        rule_name: str,
        code: str,
        trigger_data: str,
    ) -> int:
        """保存告警日志"""
        log = {
            "rule_id": rule_id,
            "rule_name": rule_name,
            "code": code,
            "trigger_data": trigger_data,
        }
        self._logs.append(log)
        return len(self._logs)

    def list_alert_logs(
        self, code: Optional[str] = None, limit: int = 100,
    ) -> List[Dict[str, Any]]:
        if code is None:
            return self._logs[-limit:]
        return [l for l in self._logs if l["code"] == code][-limit:]

    def trigger_risk_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        """RiskAlertBridge 兼容入口：直接将风控事件写入告警日志"""
        code = payload.get("code") or "PORTFOLIO"
        rule_name = f"风控_{event_type}"
        # 自动创建规则（如果不存在）
        existing = next((r for r in self._rules if r["code"] == code and r["name"] == rule_name), None)
        if existing is None:
            existing = self.create_rule({
                "code": code,
                "name": rule_name,
                "conditions": [{"type": "risk_event", "event_type": event_type}],
                "logic": "AND",
                "enabled": True,
            })

        import json
        self.save_alert_log(
            rule_id=int(existing["id"]),
            rule_name=rule_name,
            code=code,
            trigger_data=json.dumps({"event_type": event_type, **payload}, ensure_ascii=False, default=str),
        )

        if self.notifier:
            try:
                self.notifier.notify_alert(
                    code=code,
                    rule_name=rule_name,
                    rule_id=existing["id"],
                    trigger_data={"event_type": event_type, **payload},
                )
            except Exception as e:  # noqa: BLE001
                logger.warning(f"notifier push failed: {e}")

    def stats(self) -> Dict[str, int]:
        """诊断信息"""
        return {
            "rules": len(self._rules),
            "logs": len(self._logs),
        }
