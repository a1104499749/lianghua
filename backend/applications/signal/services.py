"""
信号应用服务（v3.0 DDD applications/signal/services.py）

编排：因子计算 → 信号扫描 → 信号持久化 → 因子评分。
"""
from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any, Dict, List, Optional

import pandas as pd

from domains.factor.services import FactorCalculator
from domains.factor.scoring import FactorScoringService, FactorScore, FactorScoreConfig
from domains.factor.correlation import FactorCorrelationAnalyzer
from domains.strategy.signal_combination import (
    BUILTIN_TEMPLATES,
    ISignalRuleRepository,
    SignalCombinationEngine,
    SignalResult,
    SignalRule,
)

logger = logging.getLogger(__name__)


class SignalApplicationService:
    """信号应用服务（编排层）"""

    def __init__(
        self,
        factor_calculator: Optional[FactorCalculator] = None,
        scoring_service: Optional[FactorScoringService] = None,
        signal_engine: Optional[SignalCombinationEngine] = None,
        correlation_analyzer: Optional[FactorCorrelationAnalyzer] = None,
        signal_rule_repo: Optional[ISignalRuleRepository] = None,
        signal_log_repo: Any = None,
        market_data_repo: Any = None,
    ):
        self.calculator = factor_calculator or FactorCalculator()
        self.scoring = scoring_service or FactorScoringService(self.calculator)
        self.signal_engine = signal_engine or SignalCombinationEngine(self.calculator)
        self.correlation = correlation_analyzer or FactorCorrelationAnalyzer(self.calculator)
        self.signal_rule_repo = signal_rule_repo
        self.signal_log_repo = signal_log_repo
        self.market_data_repo = market_data_repo

    # ────────── 因子评分 ──────────

    def get_factor_score(
        self,
        code: str,
        kline_type: str = "K_DAY",
        config: Optional[FactorScoreConfig] = None,
    ) -> Dict[str, Any]:
        """
        获取因子评分（拉 K 线 → 计算因子 → 评分）

        Returns:
            {code, kline_type, latest_score, score_history}
        """
        df = self._get_kline(code, kline_type)
        if df is None or df.empty:
            return {"code": code, "error": f"无K线数据: {code}"}

        scores = self.scoring.calculate_score(df, code, config)
        if not scores:
            return {"code": code, "error": "评分计算失败"}

        # 补充 time_key 和 code
        for i, s in enumerate(scores):
            s.code = code
            if i < len(df):
                s.time_key = str(df.iloc[i].get("time_key", ""))

        latest = scores[-1]
        return {
            "code": code,
            "kline_type": kline_type,
            "latest_score": {
                "time_key": latest.time_key,
                "score": latest.score,
                "direction": latest.direction,
                "factor_count": latest.factor_count,
                "positive_count": latest.positive_count,
                "negative_count": latest.negative_count,
            },
            "score_history": [
                {
                    "time_key": s.time_key,
                    "score": s.score,
                    "direction": s.direction,
                }
                for s in scores[-60:]  # 最近 60 根
            ],
        }

    def batch_factor_score(
        self,
        codes: List[str],
        kline_type: str = "K_DAY",
        config: Optional[FactorScoreConfig] = None,
    ) -> List[Dict[str, Any]]:
        """批量获取因子评分"""
        results = []
        for code in codes:
            try:
                result = self.get_factor_score(code, kline_type, config)
                results.append(result)
            except Exception as e:
                logger.warning("因子评分失败 %s: %s", code, e)
                results.append({"code": code, "error": str(e)})
        return results

    # ────────── 信号扫描 ──────────

    def scan_signals(
        self,
        code: str,
        kline_type: str = "K_DAY",
        rule_ids: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        扫描信号（拉 K 线 → 计算因子 → 评估规则 → 持久化）

        Returns:
            {code, kline_type, signals}
        """
        df = self._get_kline(code, kline_type)
        if df is None or df.empty:
            return {"code": code, "error": f"无K线数据: {code}"}

        # 确定规则
        rules = self._resolve_rules(rule_ids)

        # 扫描信号
        signals = self.signal_engine.scan(df, code, kline_type, rules)

        # 持久化信号日志
        if self.signal_log_repo:
            for sig in signals:
                try:
                    self.signal_log_repo.save_signal(sig)
                except Exception as e:
                    logger.warning("信号日志保存失败: %s", e)

        return {
            "code": code,
            "kline_type": kline_type,
            "signals": [
                {
                    "rule_id": s.rule_id,
                    "rule_name": s.rule_name,
                    "time_key": s.time_key,
                    "trigger_price": s.trigger_price,
                    "direction": s.direction.value,
                    "factor_values": s.factor_values,
                }
                for s in signals
            ],
            "signal_count": len(signals),
        }

    # ────────── 信号规则管理 ──────────

    def list_rules(self) -> List[Dict[str, Any]]:
        """列出所有信号规则"""
        if self.signal_rule_repo is None:
            # 无仓储时返回内置模板
            return [self._rule_to_dict(r) for r in BUILTIN_TEMPLATES]

        rules = self.signal_rule_repo.list_rules()
        return [self._rule_to_dict(r) for r in rules]

    def get_rule(self, rule_id: str) -> Optional[Dict[str, Any]]:
        if self.signal_rule_repo is None:
            for r in BUILTIN_TEMPLATES:
                if r.id == rule_id:
                    return self._rule_to_dict(r)
            return None
        rule = self.signal_rule_repo.get_rule(rule_id)
        return self._rule_to_dict(rule) if rule else None

    def save_rule(self, rule_data: Dict[str, Any]) -> Dict[str, Any]:
        """保存自定义规则"""
        from domains.strategy.signal_combination import (
            FactorCondition,
            SignalDirection,
            SignalRule,
            SignalTemplate,
        )

        conditions = [
            FactorCondition(
                factor_id=c["factor_id"],
                operator=c["operator"],
                value=c["value"],
                params=c.get("params", {}),
            )
            for c in rule_data.get("conditions", [])
        ]

        rule = SignalRule(
            id=rule_data["id"],
            name=rule_data["name"],
            template=SignalTemplate(rule_data.get("template", "custom")),
            conditions=conditions,
            direction=SignalDirection(rule_data["direction"]),
            cooldown_days=rule_data.get("cooldown_days", 3),
            enabled=rule_data.get("enabled", True),
            is_builtin=False,
        )

        if self.signal_rule_repo:
            self.signal_rule_repo.save_rule(rule)

        return self._rule_to_dict(rule)

    def delete_rule(self, rule_id: str) -> bool:
        if self.signal_rule_repo is None:
            return False
        self.signal_rule_repo.delete_rule(rule_id)
        return True

    def list_templates(self) -> List[Dict[str, Any]]:
        """列出内置信号模板"""
        return [self._rule_to_dict(r) for r in BUILTIN_TEMPLATES]

    # ────────── 信号历史 ──────────

    def get_signal_history(
        self,
        code: Optional[str] = None,
        rule_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict]:
        """查询历史信号"""
        if self.signal_log_repo is None:
            return []
        return self.signal_log_repo.list_signals(code=code, rule_id=rule_id, limit=limit)

    def get_signal_stats(self) -> Dict:
        """信号统计"""
        if self.signal_log_repo is None:
            return {}
        return self.signal_log_repo.get_stats()

    # ────────── 因子相关性 ──────────

    def analyze_correlation(
        self,
        code: str,
        kline_type: str = "K_DAY",
        factor_names: Optional[List[str]] = None,
        threshold: float = 0.5,
    ) -> Dict[str, Any]:
        """因子相关性分析"""
        df = self._get_kline(code, kline_type)
        if df is None or df.empty:
            return {"code": code, "error": f"无K线数据: {code}"}

        result = self.correlation.analyze(df, factor_names, threshold)
        return {
            "code": code,
            "high_correlation_pairs": result.high_correlation_pairs[:20],
            "groups": result.groups,
            "total_pairs": len(result.factor_pairs),
            "high_corr_count": len(result.high_correlation_pairs),
        }

    # ────────── 内部方法 ──────────

    def _get_kline(self, code: str, kline_type: str) -> Optional[pd.DataFrame]:
        """获取 K 线数据"""
        if self.market_data_repo is None:
            return None
        try:
            df = self.market_data_repo.get_kline(code=code, kline_type=kline_type)
            return df if not df.empty else None
        except Exception as e:
            logger.warning("获取K线失败 %s: %s", code, e)
            return None

    def _resolve_rules(self, rule_ids: Optional[List[str]]) -> List[SignalRule]:
        """解析规则列表"""
        if rule_ids is None:
            # 默认使用所有可用规则
            if self.signal_rule_repo:
                return [r for r in self.signal_rule_repo.list_rules() if r.enabled]
            return [r for r in BUILTIN_TEMPLATES if r.enabled]

        rules = []
        for rid in rule_ids:
            if self.signal_rule_repo:
                rule = self.signal_rule_repo.get_rule(rid)
                if rule and rule.enabled:
                    rules.append(rule)
            else:
                for r in BUILTIN_TEMPLATES:
                    if r.id == rid and r.enabled:
                        rules.append(r)
                        break
        return rules

    def _rule_to_dict(self, rule: SignalRule) -> Dict[str, Any]:
        """规则序列化"""
        return {
            "id": rule.id,
            "name": rule.name,
            "template": rule.template.value if hasattr(rule.template, "value") else str(rule.template),
            "conditions": [
                {
                    "factor_id": c.factor_id,
                    "operator": c.operator,
                    "value": c.value,
                    "params": c.params,
                }
                for c in rule.conditions
            ],
            "direction": rule.direction.value if hasattr(rule.direction, "value") else str(rule.direction),
            "cooldown_days": rule.cooldown_days,
            "enabled": rule.enabled,
            "is_builtin": rule.is_builtin,
        }
