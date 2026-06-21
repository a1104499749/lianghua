"""
因子评分服务（v3.0 domains/factor/scoring.py）

多因子加权评分系统：
- V1.0 简单加权：每个因子值 > 0 → +权重，< 0 → -权重，总和 clamp 到 [-10, +10]
- V1.5 IC 加权：score = sum(factor_value * ic_weight * user_weight)

评分结果用于 K 线面板可视化（markers + 评分标签）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .services import FactorCalculator, FACTOR_REGISTRY


@dataclass
class FactorScore:
    """单条因子评分结果"""
    code: str
    time_key: str
    score: int  # -10 ~ +10
    direction: str  # "buy" | "sell" | "neutral"
    factor_details: Dict[str, float] = field(default_factory=dict)
    factor_count: int = 0  # 参与评分的因子数量
    positive_count: int = 0  # 看多因子数量
    negative_count: int = 0  # 看空因子数量


@dataclass
class FactorScoreConfig:
    """评分配置（用户可调）"""
    # 因子权重 {factor_name: weight}，默认全 1
    weights: Dict[str, float] = field(default_factory=dict)
    # IC 加权值 {factor_name: ic_value}，V1.5 使用
    ic_weights: Dict[str, float] = field(default_factory=dict)
    # 评分模式：simple（V1.0）| ic_weighted（V1.5）
    mode: str = "simple"
    # 参与评分的因子列表（为空则用全部）
    factor_names: List[str] = field(default_factory=list)


class FactorScoringService:
    """因子评分服务"""

    def __init__(self, calculator: Optional[FactorCalculator] = None):
        self.calculator = calculator or FactorCalculator()

    def calculate_score(
        self,
        df: pd.DataFrame,
        code: str = "",
        config: Optional[FactorScoreConfig] = None,
        window: Optional[int] = None,
    ) -> List[FactorScore]:
        """
        计算每根 K 线的因子评分

        Args:
            df: K 线 DataFrame（含 OHLCV）
            code: 股票代码
            config: 评分配置
            window: 评分窗口（仅算最后 N 根 K 线的分数）。
                     None 表示全量评分；非 None 时截断到 df.tail(window)，
                     但 batch_compute 仍需全量 df 以计算需要历史的因子
                     （EMA60 / momentum_60 / rolling(60) 等）。
                     实际 score list 长度 = min(window, len(df))。

        Returns:
            List[FactorScore]: 评分结果（窗口模式只返回最后 N 条）
        """
        if config is None:
            config = FactorScoreConfig()

        # 确定参与评分的因子
        factor_names = config.factor_names or self._default_scoring_factors()
        if not factor_names:
            return []

        if df.empty:
            return []

        # v3.2 窗口模式：仅对最后 N 根 K 线算分
        # 关键洞察：score_history 只需要 last_n 根，但 batch_compute 仍需全量 df
        # 性能优化：min(全量 batch_compute 5-10s × 5W 行, 实际只需要 last_n 根分数)
        if window is not None and window > 0 and len(df) > window:
            # 取末尾 window 行做评分；batch_compute 走全量 df
            df_score = df.tail(window).reset_index(drop=True)
            start_offset = len(df) - window
        else:
            df_score = df.reset_index(drop=True)
            start_offset = 0

        # 批量计算因子（必须用全量 df，rolling/EMA 需要历史）
        factor_df = self.calculator.batch_compute(factor_names, df)

        # 截取评分窗口对应的因子行
        if start_offset > 0:
            factor_df = factor_df.iloc[start_offset:].reset_index(drop=True)

        # 逐行评分
        scores: List[FactorScore] = []
        for i in range(len(factor_df)):
            row = factor_df.iloc[i]
            time_key = str(df_score.iloc[i].get("time_key", ""))

            if config.mode == "ic_weighted" and config.ic_weights:
                score = self._ic_weighted_score(row, config)
            else:
                score = self._simple_score(row, config)

            # v3.2 修复：直接把 time_key 赋给 score，调用方无需再赋值
            # 旧实现：score.time_key 永远是空字符串，依赖 signal/services 二次赋值
            score.time_key = time_key
            scores.append(score)

        return scores

    def calculate_latest_score(
        self,
        df: pd.DataFrame,
        code: str = "",
        config: Optional[FactorScoreConfig] = None,
    ) -> Optional[FactorScore]:
        """只计算最新一根 K 线的评分（跳过历史行的评分循环）"""
        if config is None:
            config = FactorScoreConfig()

        factor_names = config.factor_names or self._default_scoring_factors()
        if not factor_names:
            return None

        # 仍需计算全量因子（rolling/EMA 需要历史数据）
        factor_df = self.calculator.batch_compute(factor_names, df)
        if factor_df.empty:
            return None

        # 只对最后一行评分
        row = factor_df.iloc[-1]
        if config.mode == "ic_weighted" and config.ic_weights:
            score = self._ic_weighted_score(row, config)
        else:
            score = self._simple_score(row, config)

        score.code = code
        score.time_key = str(df.iloc[-1].get("time_key", ""))
        return score

    def _simple_score(self, row: pd.Series, config: FactorScoreConfig) -> FactorScore:
        """V1.0 简单加权评分"""
        total = 0.0
        details: Dict[str, float] = {}
        positive = 0
        negative = 0

        for factor_name in row.index:
            val = row[factor_name]
            if pd.isna(val):
                continue

            weight = config.weights.get(factor_name, 1.0)
            contribution = (1 if val > 0 else -1) * weight
            total += contribution
            details[factor_name] = float(val)

            if val > 0:
                positive += 1
            elif val < 0:
                negative += 1

        score = max(-10, min(10, int(total)))
        direction = "buy" if score >= 3 else "sell" if score <= -3 else "neutral"

        return FactorScore(
            code="",
            time_key="",
            score=score,
            direction=direction,
            factor_details=details,
            factor_count=positive + negative,
            positive_count=positive,
            negative_count=negative,
        )

    def _ic_weighted_score(
        self, row: pd.Series, config: FactorScoreConfig
    ) -> FactorScore:
        """V1.5 IC 加权评分"""
        total = 0.0
        details: Dict[str, float] = {}
        positive = 0
        negative = 0

        for factor_name in row.index:
            val = row[factor_name]
            if pd.isna(val):
                continue

            ic = config.ic_weights.get(factor_name, 0.0)
            user_weight = config.weights.get(factor_name, 1.0)
            contribution = val * ic * user_weight
            total += contribution
            details[factor_name] = float(val)

            if val > 0:
                positive += 1
            elif val < 0:
                negative += 1

        score = max(-10, min(10, int(total)))
        direction = "buy" if score >= 3 else "sell" if score <= -3 else "neutral"

        return FactorScore(
            code="",
            time_key="",
            score=score,
            direction=direction,
            factor_details=details,
            factor_count=positive + negative,
            positive_count=positive,
            negative_count=negative,
        )

    def _default_scoring_factors(self) -> List[str]:
        """默认参与评分的因子列表（选取最有代表性的因子）"""
        return [
            # 趋势
            "ma_cross_5_20", "ma_cross_10_30", "trend_strength",
            # 动量
            "momentum_5", "momentum_20",
            # 技术指标
            "rsi_14", "macd_signal", "macd_hist", "kdj_j",
            # 成交量
            "volume_ratio_5", "volume_ratio_20",
            # 波动率
            "atr_14",
            # 布林带
            "boll_position", "boll_width",
            # 背离（高价值）
            "macd_top_div", "macd_bottom_div",
            "rsi_top_div", "rsi_bottom_div",
            # 中枢
            "box_breakout",
        ]
