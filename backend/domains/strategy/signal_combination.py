"""
信号组合引擎（v3.0 domains/strategy/signal_combination.py）

一票否决制（AND）：3-5 个弱相关因子同时满足才出信号，有一个不满足就否决。
禁忌：
- 打分制（强因子掩盖弱因子）
- 超过 5 个因子（信息冗余）
- 高相关因子堆砌（ρ > 0.5）

4 个内置信号模板：
1. 趋势确认信号（MA20向上 + MACD金叉 + 放量）
2. 有效突破信号（价格新高 + ATR过滤 + 主力流入）
3. 多周期共振信号（日线向上 + 60分背离 + 15分止跌）
4. 逃顶信号（价格新高 + MACD不新高 + 缩量）
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Protocol, Union

import numpy as np
import pandas as pd


# ────────── 实体 ──────────


class SignalDirection(str, Enum):
    BUY = "buy"
    SELL = "sell"


class SignalTemplate(str, Enum):
    TREND_CONFIRM = "trend_confirm"
    BREAKOUT_EFFECTIVE = "breakout_effective"
    MULTI_PERIOD_RESONANCE = "multi_period_resonance"
    ESCAPE_TOP = "escape_top"
    CUSTOM = "custom"


@dataclass
class FactorCondition:
    """单个因子条件"""
    factor_id: str  # 如 "ma_cross_5_20", "macd_signal", "rsi_14"
    operator: str  # ">", "<", ">=", "<=", "==", "cross_above", "cross_below"
    value: Union[float, str]  # 数值或另一个因子 ID
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SignalRule:
    """信号规则（一票否决）"""
    id: str
    name: str
    template: SignalTemplate
    conditions: List[FactorCondition]
    direction: SignalDirection
    cooldown_days: int = 3
    enabled: bool = True
    is_builtin: bool = False


@dataclass
class SignalResult:
    """信号触发结果"""
    rule_id: str
    rule_name: str
    code: str
    kline_type: str
    time_key: str
    trigger_price: float
    direction: SignalDirection
    factor_values: Dict[str, float] = field(default_factory=dict)
    filtered: bool = False
    filter_reasons: List[str] = field(default_factory=list)
    cooldown_days: int = 3


# ────────── 内置信号模板 ──────────


BUILTIN_TEMPLATES: List[SignalRule] = [
    # 模板 1：趋势确认信号（买入）
    # MA20 向上 + MACD 金叉 + 放量
    SignalRule(
        id="tmpl_trend_confirm_buy",
        name="趋势确认信号",
        template=SignalTemplate.TREND_CONFIRM,
        direction=SignalDirection.BUY,
        cooldown_days=3,
        is_builtin=True,
        conditions=[
            FactorCondition(
                factor_id="trend_strength",
                operator=">",
                value=0.0,  # 价格在 MA20 之上
            ),
            FactorCondition(
                factor_id="macd_signal",
                operator="cross_above",
                value=0.0,  # MACD 柱由负转正（金叉）
            ),
            FactorCondition(
                factor_id="volume_ratio_20",
                operator=">=",
                value=1.5,  # 放量（成交量 >= 1.5 倍均量）
            ),
        ],
    ),

    # 模板 2：有效突破信号（买入）
    # 价格新高 + ATR 过滤 + 量能确认
    SignalRule(
        id="tmpl_breakout_effective_buy",
        name="有效突破信号",
        template=SignalTemplate.BREAKOUT_EFFECTIVE,
        direction=SignalDirection.BUY,
        cooldown_days=5,
        is_builtin=True,
        conditions=[
            FactorCondition(
                factor_id="close_position",
                operator=">=",
                value=0.95,  # 收盘价在当日高位 95% 以上
            ),
            FactorCondition(
                factor_id="hl_ratio",
                operator=">=",
                value=0.02,  # 当日振幅 >= 2%（有效突破非窄幅）
            ),
            FactorCondition(
                factor_id="volume_ratio_5",
                operator=">=",
                value=1.3,  # 成交量 >= 1.3 倍 5 日均量
            ),
        ],
    ),

    # 模板 3：多周期共振信号（买入）
    # 日线趋势向上 + MACD 底背离 + 量价配合
    # 注：简化版——真正的多周期需跨周期数据，此处用单周期因子近似
    SignalRule(
        id="tmpl_multi_period_resonance_buy",
        name="多周期共振信号",
        template=SignalTemplate.MULTI_PERIOD_RESONANCE,
        direction=SignalDirection.BUY,
        cooldown_days=5,
        is_builtin=True,
        conditions=[
            FactorCondition(
                factor_id="trend_strength",
                operator=">",
                value=0.02,  # 日线趋势向上（强于 2%）
            ),
            FactorCondition(
                factor_id="macd_bottom_div",
                operator="==",
                value=1.0,  # MACD 底背离触发
            ),
            FactorCondition(
                factor_id="volume_ratio_20",
                operator=">=",
                value=1.2,  # 量能配合
            ),
        ],
    ),

    # 模板 4：逃顶信号（卖出）
    # 价格新高 + MACD 顶背离 + 缩量
    SignalRule(
        id="tmpl_escape_top_sell",
        name="逃顶信号",
        template=SignalTemplate.ESCAPE_TOP,
        direction=SignalDirection.SELL,
        cooldown_days=3,
        is_builtin=True,
        conditions=[
            FactorCondition(
                factor_id="close_position",
                operator=">=",
                value=0.9,  # 收盘价在高位
            ),
            FactorCondition(
                factor_id="macd_top_div",
                operator="==",
                value=1.0,  # MACD 顶背离触发
            ),
            FactorCondition(
                factor_id="volume_ratio_20",
                operator="<",
                value=0.8,  # 缩量（量比 < 0.8）
            ),
        ],
    ),
]


# ────────── 信号组合引擎 ──────────


class SignalCombinationEngine:
    """信号组合引擎（一票否决制）"""

    def __init__(self, factor_calculator):
        """
        Args:
            factor_calculator: FactorCalculator 实例
        """
        self.calculator = factor_calculator

    def scan(
        self,
        df: pd.DataFrame,
        code: str,
        kline_type: str,
        rules: Optional[List[SignalRule]] = None,
    ) -> List[SignalResult]:
        """
        扫描某股票某周期的所有规则

        Args:
            df: K 线 DataFrame（含 OHLCV + time_key）
            code: 股票代码
            kline_type: K 线周期
            rules: 信号规则列表（默认使用内置模板）

        Returns:
            List[SignalResult]: 触发的信号列表
        """
        if rules is None:
            rules = [r for r in BUILTIN_TEMPLATES if r.enabled]

        if df is None or len(df) < 60:
            return []

        # 收集所有规则用到的因子（去重）
        all_factor_ids = set()
        for rule in rules:
            for cond in rule.conditions:
                all_factor_ids.add(cond.factor_id)

        # 统一计算因子（避免重复计算）
        factor_df = self.calculator.batch_compute(sorted(all_factor_ids), df)

        # 保留 time_key 列
        if "time_key" in df.columns:
            factor_df["time_key"] = df["time_key"].values
        if "close" in df.columns:
            factor_df["close"] = df["close"].values

        # 逐规则评估
        results: List[SignalResult] = []
        for rule in rules:
            if not rule.enabled:
                continue
            signals = self._evaluate_rule(rule, factor_df, code, kline_type)
            results.extend(signals)

        # 信号去重 + 冷却期
        results = self._apply_cooldown(results)

        return results

    def _evaluate_rule(
        self,
        rule: SignalRule,
        factor_df: pd.DataFrame,
        code: str,
        kline_type: str,
    ) -> List[SignalResult]:
        """评估单条规则（一票否决）"""
        signals: List[SignalResult] = []
        last_signal_time: Optional[str] = None

        for i in range(1, len(factor_df)):  # 从第 2 行开始（cross_above/cross_below 需要前一行）
            all_met = True
            factor_values: Dict[str, float] = {}

            for cond in rule.conditions:
                if cond.factor_id not in factor_df.columns:
                    all_met = False
                    break

                value = factor_df[cond.factor_id].iloc[i]
                factor_values[cond.factor_id] = float(value) if pd.notna(value) else 0.0

                if not self._check_condition(
                    value, cond.operator, cond.value, cond.factor_id, factor_df, i
                ):
                    all_met = False
                    break  # 一票否决

            if all_met:
                time_key = str(factor_df.iloc[i].get("time_key", ""))
                close_price = float(factor_df.iloc[i].get("close", 0))

                # 冷却期检查
                if last_signal_time and self._within_cooldown(
                    time_key, last_signal_time, rule.cooldown_days
                ):
                    continue

                signals.append(SignalResult(
                    rule_id=rule.id,
                    rule_name=rule.name,
                    code=code,
                    kline_type=kline_type,
                    time_key=time_key,
                    trigger_price=close_price,
                    direction=rule.direction,
                    factor_values=factor_values,
                    cooldown_days=rule.cooldown_days,
                ))
                last_signal_time = time_key

        return signals

    def _check_condition(
        self,
        value: Any,
        operator: str,
        target: Union[float, str],
        factor_id: str,
        df: pd.DataFrame,
        idx: int,
    ) -> bool:
        """单条件检查（含 cross_above/cross_below）"""
        if pd.isna(value):
            return False

        # 解析 target（可能是另一个因子 ID）
        if isinstance(target, str) and target in df.columns:
            target_value = df[target].iloc[idx]
            if pd.isna(target_value):
                return False
            target_float = float(target_value)
        elif isinstance(target, (int, float)):
            target_float = float(target)
        else:
            try:
                target_float = float(target)
            except (ValueError, TypeError):
                return False

        if operator == ">":
            return float(value) > target_float
        if operator == "<":
            return float(value) < target_float
        if operator == ">=":
            return float(value) >= target_float
        if operator == "<=":
            return float(value) <= target_float
        if operator == "==":
            return abs(float(value) - target_float) < 1e-6
        if operator == "cross_above":
            if idx < 1:
                return False
            prev_value = df[factor_id].iloc[idx - 1]
            if pd.isna(prev_value):
                return False
            return float(prev_value) <= target_float and float(value) > target_float
        if operator == "cross_below":
            if idx < 1:
                return False
            prev_value = df[factor_id].iloc[idx - 1]
            if pd.isna(prev_value):
                return False
            return float(prev_value) >= target_float and float(value) < target_float

        return False

    def _apply_cooldown(self, signals: List[SignalResult]) -> List[SignalResult]:
        """同规则 N 天内不重复触发（N 取自各规则的 cooldown_days）"""
        deduped: List[SignalResult] = []
        last_trigger: Dict[str, str] = {}

        for sig in signals:
            last = last_trigger.get(sig.rule_id)
            if last and self._within_cooldown(sig.time_key, last, sig.cooldown_days):
                continue
            deduped.append(sig)
            last_trigger[sig.rule_id] = sig.time_key

        return deduped

    def _within_cooldown(
        self, time_key: str, last_time: str, cooldown_days: int
    ) -> bool:
        """判断是否在冷却期内"""
        try:
            from datetime import datetime
            # 支持多种日期格式
            for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y%m%d"):
                try:
                    current = datetime.strptime(time_key[:10], "%Y-%m-%d")
                    last = datetime.strptime(last_time[:10], "%Y-%m-%d")
                    return (current - last).days < cooldown_days
                except ValueError:
                    continue
            return False
        except Exception:
            return False


# ────────── 信号规则仓储接口 ──────────


class ISignalRuleRepository(Protocol):
    """信号规则仓储（Protocol 接口，遵循 DDD 依赖倒置）"""

    def list_rules(self) -> List[SignalRule]: ...

    def get_rule(self, rule_id: str) -> Optional[SignalRule]: ...

    def save_rule(self, rule: SignalRule) -> None: ...

    def delete_rule(self, rule_id: str) -> None: ...
