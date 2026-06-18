"""
MACD 策略（v2.7 DDD domains/strategy/strategies/macd_strategy.py）

- DIF/DEA/MACD柱 计算
- 金叉/死叉信号
"""
from __future__ import annotations

import pandas as pd

from .base import BaseStrategy


def calc_macd(
    close_series: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> pd.DataFrame:
    """计算 MACD 指标"""
    ema_fast = close_series.ewm(span=fast, adjust=False).mean()
    ema_slow = close_series.ewm(span=slow, adjust=False).mean()

    dif = ema_fast - ema_slow
    dea = dif.ewm(span=signal, adjust=False).mean()
    hist = (dif - dea) * 2

    return pd.DataFrame({
        "macd_dif": dif,
        "macd_dea": dea,
        "macd_hist": hist,
    }, index=close_series.index)


class MACDStrategy(BaseStrategy):
    """MACD 策略 - 金叉买入，死叉卖出"""

    name = "macd"
    description = "MACD 策略：DIF 上穿 DEA 买入（金叉），下穿卖出（死叉）"
    version = "1.0"

    param_schema = {
        "fast_period": {
            "type": "int", "default": 12, "min": 2, "max": 100,
            "label": "快线周期",
        },
        "slow_period": {
            "type": "int", "default": 26, "min": 5, "max": 200,
            "label": "慢线周期",
        },
        "signal_period": {
            "type": "int", "default": 9, "min": 2, "max": 50,
            "label": "信号线周期",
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
            "fast_period": 12,
            "slow_period": 26,
            "signal_period": 9,
            "volume_confirm": True,
            "volume_ratio": 1.5,
        }

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """生成 MACD 金叉/死叉信号"""
        df = df.copy()

        macd = calc_macd(
            df["close"],
            fast=self.params["fast_period"],
            slow=self.params["slow_period"],
            signal=self.params["signal_period"],
        )
        df["macd_dif"] = macd["macd_dif"]
        df["macd_dea"] = macd["macd_dea"]
        df["macd_hist"] = macd["macd_hist"]

        # 金叉/死叉检测
        df["dif_above"] = (df["macd_dif"] > df["macd_dea"]).astype(int)
        df["cross"] = df["dif_above"].diff()

        df["signal"] = 0
        df.loc[df["cross"] == 1, "signal"] = 1
        df.loc[df["cross"] == -1, "signal"] = -1

        # 成交量确认
        if self.params.get("volume_confirm", False):
            vol_ma = df["volume"].rolling(20, min_periods=1).mean()
            vol_ratio = self.params.get("volume_ratio", 1.5)
            df["vol_confirmed"] = df["volume"] > vol_ma * vol_ratio
            # 未通过成交量确认的金叉/死叉信号一律置 0
            df.loc[~df["vol_confirmed"], "signal"] = 0

        return df
