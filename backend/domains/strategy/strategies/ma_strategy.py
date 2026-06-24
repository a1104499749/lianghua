"""
均线策略（v2.8 DDD domains/strategy/strategies/ma_strategy.py）

- SMA/EMA 均线计算（TA-Lib 优先，fallback 等价手写）
- 金叉/死叉信号
- 策略类：MACrossStrategy, VolumeBreakoutStrategy

v2.8 修复：calc_sma/calc_ema 改用 TA-Lib 实现，参考 domains/factor/services.py。
"""
from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd

from shared.indicators import _ema_talib_compatible
from .base import BaseStrategy

# ────────── TA-Lib 可选依赖 ──────────

try:
    import talib  # type: ignore
    _HAS_TALIB = True
except ImportError:  # pragma: no cover - 环境差异
    talib = None  # type: ignore
    _HAS_TALIB = False


def _to_series(arr: np.ndarray, index: pd.Index) -> pd.Series:
    """将 TA-Lib 输出的 ndarray 转回 pd.Series（保留 NaN）"""
    return pd.Series(arr, index=index, dtype="float64")


# ===== 工具函数（TA-Lib 优先） =====

def calc_sma(series: pd.Series, period: int) -> pd.Series:
    """计算简单移动平均线（TA-Lib 优先）"""
    if _HAS_TALIB:
        return _to_series(
            talib.SMA(series.values.astype("float64"), timeperiod=period),
            series.index,
        )
    return series.rolling(window=period, min_periods=period).mean()


def calc_ema(series: pd.Series, period: int) -> pd.Series:
    """计算指数移动平均线（TA-Lib 兼容算法）"""
    if _HAS_TALIB:
        return _to_series(
            talib.EMA(series.values.astype("float64"), timeperiod=period),
            series.index,
        )
    return _ema_talib_compatible(series, period)


# ===== 策略类 =====

class MACrossStrategy(BaseStrategy):
    """均线交叉策略 - 金叉买入，死叉卖出"""

    name = "ma_cross"
    description = "均线交叉策略：快线上穿慢线买入，下穿卖出"
    version = "2.1"

    param_schema = {
        "fast": {"type": "int", "default": 10, "min": 2, "max": 250, "label": "快线周期"},
        "slow": {"type": "int", "default": 30, "min": 5, "max": 250, "label": "慢线周期"},
        "ma_type": {"type": "select", "default": "EMA", "options": ["EMA", "SMA"], "label": "均线类型"},
        "volume_confirm": {"type": "bool", "default": True, "label": "要求成交量确认"},
        "volume_ratio": {"type": "float", "default": 1.5, "min": 1.0, "max": 5.0, "label": "量比阈值"},
    }

    def default_params(self) -> dict:
        return {
            "fast": 10,
            "slow": 30,
            "ma_type": "EMA",
            "volume_confirm": True,
            "volume_ratio": 1.5,
        }

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """生成均线交叉信号"""
        fast = self.params["fast"]
        slow = self.params["slow"]
        ma_type = self.params["ma_type"]

        calc_fn = calc_ema if ma_type == "EMA" else calc_sma

        df = df.copy()
        df["fast_ma"] = calc_fn(df["close"], fast)
        df["slow_ma"] = calc_fn(df["close"], slow)

        # 金叉/死叉检测
        df["fast_above"] = (df["fast_ma"] > df["slow_ma"]).astype(int)
        df["cross"] = df["fast_above"].diff()

        df["signal"] = 0
        df.loc[df["cross"] == 1, "signal"] = 1
        df.loc[df["cross"] == -1, "signal"] = -1

        # 成交量确认（可选）
        if self.params.get("volume_confirm", False):
            vol_ma = calc_sma(df["volume"], 20)
            vol_ratio = self.params.get("volume_ratio", 1.5)
            df["vol_confirmed"] = df["volume"] > vol_ma * vol_ratio
            # 未通过成交量确认的金叉/死叉信号一律置 0
            df.loc[~df["vol_confirmed"], "signal"] = 0

        return df


class VolumeBreakoutStrategy(BaseStrategy):
    """成交量突破策略 - 放量买入，持有N天卖出"""

    name = "volume_breakout"
    description = "成交量突破策略：成交量超过均量N倍时买入，持有固定天数后卖出"
    version = "1.1"

    param_schema = {
        "vol_multiplier": {"type": "float", "default": 2.0, "min": 1.0, "max": 10.0, "label": "量比阈值"},
        "hold_days": {"type": "int", "default": 3, "min": 1, "max": 30, "label": "持有天数"},
        "vol_ma_period": {"type": "int", "default": 20, "min": 5, "max": 60, "label": "均量周期"},
    }

    def default_params(self) -> dict:
        return {
            "vol_multiplier": 2.0,
            "hold_days": 3,
            "vol_ma_period": 20,
        }

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """生成成交量突破信号"""
        df = df.copy()
        vol_period = self.params["vol_ma_period"]
        vol_mult = self.params["vol_multiplier"]
        hold = self.params["hold_days"]

        df["vol_ma"] = calc_sma(df["volume"], vol_period)
        df["vol_ratio"] = df["volume"] / df["vol_ma"]

        df["signal"] = 0
        holding_until = -1

        for i in range(len(df)):
            if i <= holding_until:
                continue

            if df["vol_ratio"].iloc[i] >= vol_mult:
                df.iloc[i, df.columns.get_loc("signal")] = 1
                holding_until = i + hold

            if holding_until == i:
                df.iloc[i, df.columns.get_loc("signal")] = -1

        return df
