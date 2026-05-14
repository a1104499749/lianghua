"""
多周期联合分析模块
- 对单只股票进行日/周/月多周期联合分析
- 趋势判断、均线排列、信号检测、共识评估
"""
import logging
import numpy as np
import pandas as pd
from typing import Optional

from strategies.ma_strategy import (
    add_ma_columns,
    detect_ma_cross,
    detect_multi_ma_alignment,
    generate_ma_signals,
)

logger = logging.getLogger(__name__)


class MultiPeriodAnalyzer:
    """多周期联合分析器"""

    # 周期权重（月 > 周 > 日）
    PERIOD_WEIGHT = {
        "K_DAY": 1.0,
        "K_WEEK": 2.0,
        "K_MON": 3.0,
    }

    # 趋势方向到分数的映射
    TREND_SCORE = {"UP": 1.0, "SIDEWAYS": 0.0, "DOWN": -1.0}

    def __init__(self, data_cache):
        """
        Args:
            data_cache: DataCache 实例，用于获取缓存的K线数据
        """
        self.data_cache = data_cache

    # ------------------------------------------------------------------
    # 公开接口
    # ------------------------------------------------------------------

    def analyze(self, code: str, periods: list = None) -> dict:
        """
        对单只股票进行多周期联合分析

        Args:
            code: 股票代码，如 "SH.601138"
            periods: K线周期列表，默认 ["K_DAY", "K_WEEK", "K_MON"]

        Returns:
            多周期分析结果字典
        """
        if periods is None:
            periods = ["K_DAY", "K_WEEK", "K_MON"]

        period_results = {}
        for period in periods:
            try:
                result = self._analyze_single_period(code, period)
                period_results[period] = result
            except Exception as e:
                logger.warning(f"分析 {code} {period} 失败: {e}")
                period_results[period] = {
                    "trend": "SIDEWAYS",
                    "ma_alignment": "MIXED",
                    "latest_signal": "NONE",
                    "signal_strength": 0.0,
                    "key_levels": {"support": None, "resistance": None},
                    "error": str(e),
                }

        consensus = self._calc_consensus(period_results, periods)
        recommendation = self._build_recommendation(code, period_results, consensus)

        return {
            "code": code,
            "periods": period_results,
            "consensus": consensus,
            "recommendation": recommendation,
        }

    def get_period_summary(self, code: str) -> list:
        """
        返回简化的多周期概览，适合前端展示

        Returns:
            [
                {"period": "K_DAY", "trend": "UP", "signal": "BUY", "strength": 0.8},
                ...
            ]
        """
        full = self.analyze(code)
        summary = []
        for period, info in full["periods"].items():
            summary.append({
                "period": period,
                "trend": info.get("trend", "SIDEWAYS"),
                "ma_alignment": info.get("ma_alignment", "MIXED"),
                "signal": info.get("latest_signal", "NONE"),
                "strength": round(info.get("signal_strength", 0.0), 2),
                "support": info.get("key_levels", {}).get("support"),
                "resistance": info.get("key_levels", {}).get("resistance"),
            })

        # 附加共识
        summary.append({
            "period": "CONSENSUS",
            "trend": full["consensus"]["direction"],
            "signal": full["consensus"]["direction"],
            "strength": round(full["consensus"]["confidence"], 2),
            "reason": full["consensus"]["reason"],
        })
        return summary

    # ------------------------------------------------------------------
    # 单周期分析
    # ------------------------------------------------------------------

    def _analyze_single_period(self, code: str, kline_type: str) -> dict:
        """分析单个周期"""
        df = self.data_cache.get_cached_kline(code, kline_type)
        if df is None or df.empty:
            raise ValueError(f"无 {kline_type} 数据")

        # 确保有 close 列且为数值型
        df["close"] = pd.to_numeric(df["close"], errors="coerce")
        df["volume"] = pd.to_numeric(df["volume"], errors="coerce")
        df.dropna(subset=["close"], inplace=True)

        if len(df) < 60:
            raise ValueError(f"{kline_type} 数据不足 60 条 ({len(df)})")

        trend = self._detect_trend(df)
        ma_alignment = self._detect_alignment(df)
        latest_signal, signal_strength = self._detect_signal(df, kline_type)
        key_levels = self._calc_key_levels(df)

        return {
            "trend": trend,
            "ma_alignment": ma_alignment,
            "latest_signal": latest_signal,
            "signal_strength": round(signal_strength, 3),
            "key_levels": key_levels,
        }

    def _detect_trend(self, df: pd.DataFrame) -> str:
        """
        趋势判断：EMA5 > EMA20 > EMA60 为 UP，反之 DOWN，否则 SIDEWAYS
        """
        ema5 = df["close"].ewm(span=5, adjust=False).mean().iloc[-1]
        ema20 = df["close"].ewm(span=20, adjust=False).mean().iloc[-1]
        ema60 = df["close"].ewm(span=60, adjust=False).mean().iloc[-1]

        if ema5 > ema20 > ema60:
            return "UP"
        elif ema5 < ema20 < ema60:
            return "DOWN"
        return "SIDEWAYS"

    def _detect_alignment(self, df: pd.DataFrame) -> str:
        """
        均线排列：检查 EMA10/20/30/60 是否多头/空头/无序
        """
        periods = [10, 20, 30, 60]
        ma_vals = []
        for p in periods:
            ma_vals.append(df["close"].ewm(span=p, adjust=False).mean().iloc[-1])

        # 多头：递减，空头：递增
        if all(ma_vals[i] >= ma_vals[i + 1] for i in range(len(ma_vals) - 1)):
            return "BULLISH"
        elif all(ma_vals[i] <= ma_vals[i + 1] for i in range(len(ma_vals) - 1)):
            return "BEARISH"
        return "MIXED"

    def _detect_signal(self, df: pd.DataFrame, kline_type: str) -> tuple:
        """
        检测最近的均线交叉信号并计算信号强度

        Returns:
            (signal_str, strength)  signal_str: "BUY"/"SELL"/"NONE"
        """
        # 用 10/30 EMA 检测交叉
        cross_df = detect_ma_cross(df.copy(), fast_period=10, slow_period=30, ma_type="EMA")
        non_zero = cross_df[cross_df["signal"] != 0]

        if non_zero.empty:
            return "NONE", 0.0

        last_signal = int(non_zero["signal"].iloc[-1])
        signal_str = "BUY" if last_signal > 0 else "SELL"

        # 计算信号强度
        strength = self._calc_signal_strength(df, cross_df, last_signal)
        return signal_str, strength

    def _calc_signal_strength(
        self, df: pd.DataFrame, cross_df: pd.DataFrame, signal: int
    ) -> float:
        """
        根据成交量确认、均线斜率等计算 0-1 信号强度
        """
        scores = []
        last_idx = len(df) - 1

        # 1) 成交量确认：当前量 > 20日均量 → 加分
        vol_series = df["volume"].astype(float)
        vol_ma20 = vol_series.rolling(20, min_periods=1).mean()
        if vol_ma20.iloc[last_idx] > 0:
            vol_ratio = vol_series.iloc[last_idx] / vol_ma20.iloc[last_idx]
            vol_score = min(vol_ratio / 3.0, 1.0)  # 3 倍量 = 满分
        else:
            vol_score = 0.0
        scores.append(vol_score * 0.3)

        # 2) 均线斜率：EMA20 的斜率方向与信号一致 → 加分
        ema20 = df["close"].ewm(span=20, adjust=False).mean()
        if len(ema20) >= 5:
            slope = (ema20.iloc[-1] - ema20.iloc[-5]) / ema20.iloc[-5] if ema20.iloc[-5] != 0 else 0
            slope_aligned = (slope > 0 and signal > 0) or (slope < 0 and signal < 0)
            slope_score = min(abs(slope) * 100, 1.0)  # 1% 变动 = 满分
            scores.append(slope_score * 0.3 if slope_aligned else 0.0)
        else:
            scores.append(0.0)

        # 3) 信号新鲜度：越近越好（最近 5 根 K 线内）
        non_zero = cross_df[cross_df["signal"] != 0]
        if not non_zero.empty:
            last_signal_idx = non_zero.index[-1]
            recency = max(0, 1 - (last_idx - last_signal_idx) / 10.0)
            scores.append(recency * 0.2)
        else:
            scores.append(0.0)

        # 4) 均线排列加成
        alignment = self._detect_alignment(df)
        align_map = {"BULLISH": 1.0, "BEARISH": 0.0, "MIXED": 0.3}
        if (alignment == "BULLISH" and signal > 0) or (alignment == "BEARISH" and signal < 0):
            scores.append(align_map.get(alignment, 0.3) * 0.2)
        else:
            scores.append(0.0)

        return min(sum(scores), 1.0)

    def _calc_key_levels(self, df: pd.DataFrame) -> dict:
        """
        计算近期关键支撑/阻力位
        支撑：最近 20 根 K 线的最低价
        阻力：最近 20 根 K 线的最高价
        """
        recent = df.tail(20)
        support = float(recent["low"].min()) if "low" in recent.columns else float(recent["close"].min())
        resistance = float(recent["high"].max()) if "high" in recent.columns else float(recent["close"].max())
        return {"support": round(support, 3), "resistance": round(resistance, 3)}

    # ------------------------------------------------------------------
    # 共识计算
    # ------------------------------------------------------------------

    def _calc_consensus(self, period_results: dict, periods: list) -> dict:
        """
        根据多周期结果计算共识方向与置信度

        逻辑：
        - 将趋势映射为分数 (UP=1, DOWN=-1, SIDEWAYS=0)
        - 加权平均（月>周>日）
        - 全部同向 → 高置信度；2 同向 → 中；各说各话 → 低
        """
        scores = []
        directions = []
        weights = []

        for p in periods:
            info = period_results.get(p, {})
            trend = info.get("trend", "SIDEWAYS")
            score = self.TREND_SCORE.get(trend, 0.0)
            w = self.PERIOD_WEIGHT.get(p, 1.0)

            scores.append(score * w)
            weights.append(w)
            directions.append(trend)

        total_weight = sum(weights) if weights else 1.0
        weighted_score = sum(scores) / total_weight

        # 判断方向
        if weighted_score > 0.3:
            direction = "BULLISH"
        elif weighted_score < -0.3:
            direction = "BEARISH"
        else:
            direction = "NEUTRAL"

        # 计算置信度
        up_count = directions.count("UP")
        down_count = directions.count("DOWN")

        if up_count == len(periods) or down_count == len(periods):
            # 全部同向
            confidence = 0.85 + min(abs(weighted_score), 1.0) * 0.15
        elif up_count >= 2 or down_count >= 2:
            # 2 同向
            confidence = 0.5 + abs(weighted_score) * 0.3
        else:
            # 各说各话
            confidence = 0.2 + abs(weighted_score) * 0.2

        confidence = round(min(confidence, 1.0), 3)
        reason = self._build_reason_text(period_results, periods, direction, confidence)

        return {
            "direction": direction,
            "confidence": confidence,
            "reason": reason,
        }

    def _build_reason_text(
        self, period_results: dict, periods: list, direction: str, confidence: float
    ) -> str:
        """生成共识理由文字"""
        parts = []
        label_map = {"K_DAY": "日线", "K_WEEK": "周线", "K_MON": "月线"}

        for p in periods:
            info = period_results.get(p, {})
            label = label_map.get(p, p)
            trend = info.get("trend", "SIDEWAYS")
            sig = info.get("latest_signal", "NONE")
            trend_zh = {"UP": "看涨", "DOWN": "看跌", "SIDEWAYS": "震荡"}.get(trend, trend)
            parts.append(f"{label}{trend_zh}")

        up_count = sum(1 for p in periods if period_results.get(p, {}).get("trend") == "UP")
        down_count = sum(1 for p in periods if period_results.get(p, {}).get("trend") == "DOWN")

        if up_count == len(periods):
            return "多周期共振看涨，趋势一致，高置信度"
        elif down_count == len(periods):
            return "多周期共振看跌，趋势一致，建议回避"
        elif up_count >= 2:
            return "、".join(parts) + "；多数周期偏多，中期偏乐观"
        elif down_count >= 2:
            return "、".join(parts) + "；多数周期偏空，中期偏谨慎"
        else:
            return "、".join(parts) + "；多空分歧大，建议观望"

    def _build_recommendation(
        self, code: str, period_results: dict, consensus: dict
    ) -> str:
        """生成操作建议"""
        direction = consensus["direction"]
        confidence = consensus["confidence"]

        if direction == "BULLISH" and confidence > 0.7:
            return f"{code} 多周期共振看涨（置信度 {confidence:.0%}），可考虑逢低布局，注意日线支撑位"
        elif direction == "BULLISH":
            return f"{code} 中期偏多（置信度 {confidence:.0%}），但周期间存在分歧，建议小仓位试探"
        elif direction == "BEARISH" and confidence > 0.7:
            return f"{code} 多周期共振看跌（置信度 {confidence:.0%}），建议回避或减仓"
        elif direction == "BEARISH":
            return f"{code} 中期偏空（置信度 {confidence:.0%}），谨慎操作，关注是否有企稳信号"
        else:
            return f"{code} 多空分歧（置信度 {confidence:.0%}），建议观望，等待方向明确后再操作"
