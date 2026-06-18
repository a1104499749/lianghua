"""
RSI 策略（v2.7 DDD domains/strategy/strategies/rsi_strategy.py）

- RSI 指标计算
- 超买/超卖信号
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .base import BaseStrategy


def calc_rsi(close_series: pd.Series, period: int = 14) -> pd.Series:
    """计算 RSI（相对强弱指标）

    使用 Wilder 平滑法（等价于 span=2*period-1 的 EMA）。
    """
    delta = close_series.diff()

    gain = delta.where(delta > 0, 0.0)
    loss = (-delta).where(delta < 0, 0.0)

    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))

    # avg_loss 为 0 时 RSI = 100
    return rsi.fillna(100.0)


class RSIStrategy(BaseStrategy):
    """RSI 策略 - 超卖回升买入，超买回落卖出"""

    name = "rsi"
    description = "RSI 策略：RSI 从超卖区回升买入，从超买区回落卖出"
    version = "1.0"

    param_schema = {
        "rsi_period": {
            "type": "int", "default": 14, "min": 2, "max": 100,
            "label": "RSI 周期",
        },
        "overbought": {
            "type": "int", "default": 70, "min": 50, "max": 95,
            "label": "超买阈值",
        },
        "oversold": {
            "type": "int", "default": 30, "min": 5, "max": 50,
            "label": "超卖阈值",
        },
        "volume_confirm": {
            "type": "bool", "default": True,
            "label": "要求成交量确认",
        },
        "volume_ratio": {
            "type": "float", "default": 1.5, "min": 1.0, "max": 5.0,
            "label": "量比阈值",
        },
    }

    def default_params(self) -> dict:
        return {
            "rsi_period": 14,
            "overbought": 70,
            "oversold": 30,
            "volume_confirm": True,
            "volume_ratio": 1.5,
        }

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """生成 RSI 超买/超卖信号"""
        df = df.copy()

        overbought = self.params["overbought"]
        oversold = self.params["oversold"]

        # 计算 RSI
        df["rsi"] = calc_rsi(df["close"], period=self.params["rsi_period"])
        df["rsi_prev"] = df["rsi"].shift(1)

        df["signal"] = 0

        # 超卖回升 → 买入
        buy_mask = (df["rsi_prev"] < oversold) & (df["rsi"] >= oversold)
        df.loc[buy_mask, "signal"] = 1

        # 超买回落 → 卖出
        sell_mask = (df["rsi_prev"] > overbought) & (df["rsi"] <= overbought)
        df.loc[sell_mask, "signal"] = -1

        # 成交量确认
        if self.params.get("volume_confirm", False):
            vol_ma = df["volume"].rolling(20, min_periods=1).mean()
            vol_ratio = self.params.get("volume_ratio", 1.5)
            df["vol_confirmed"] = df["volume"] > vol_ma * vol_ratio
            # 未通过成交量确认的信号一律置 0
            df.loc[~df["vol_confirmed"], "signal"] = 0

        return df
