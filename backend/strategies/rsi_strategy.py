"""
RSI 策略模块
- RSI 指标计算 - 保留向后兼容
- 超买/超卖信号
- RSIStrategy 策略类（可插拔）

v1.1 改造：消费 factors.factor_lib 的 RSI_14 因子值（可选）
"""
import numpy as np
import pandas as pd
from typing import Dict, List

from strategies.base import BaseStrategy


def calc_rsi(close_series: pd.Series, period: int = 14, rsi_series: pd.Series = None) -> pd.Series:
    """
    计算 RSI（相对强弱指标）

    使用指数加权移动平均（Wilder 平滑法）计算 RSI。
    若提供 rsi_series（来自 factors.factor_lib 的 RSI_14），则直接返回。

    Args:
        close_series: 收盘价序列（向后兼容时使用）
        period: RSI 计算周期（默认 14）
        rsi_series: 已计算的 RSI 序列（来自 factor_lib）

    Returns:
        RSI 值序列（0~100）
    """
    if rsi_series is not None:
        return rsi_series.astype(float)

    delta = close_series.diff()

    gain = delta.where(delta > 0, 0.0)
    loss = (-delta).where(delta < 0, 0.0)

    # Wilder 平滑法（等价于 span=2*period-1 的 EMA）
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))

    # avg_loss 为 0 时 RSI = 100
    rsi = rsi.fillna(100.0)

    return rsi


class RSIStrategy(BaseStrategy):
    """
    RSI 策略 - 超卖回升买入，超买回落卖出

    信号规则：
    - RSI 从超卖区（< oversold）回升至 oversold 以上 → 买入信号 (1)
    - RSI 从超买区（> overbought）回落至 overbought 以下 → 卖出信号 (-1)
    - 可选成交量确认
    """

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
        """
        生成 RSI 超买/超卖信号

        信号逻辑：
        - 前一日 RSI < oversold 且当日 RSI >= oversold → 买入 (1)
        - 前一日 RSI > overbought 且当日 RSI <= overbought → 卖出 (-1)

        Args:
            df: K线数据，至少包含 close、volume 列

        Returns:
            添加了 signal 列的 DataFrame
            signal: 1=超卖回升买入, -1=超买回落卖出, 0=无信号
        """
        df = df.copy()

        overbought = self.params["overbought"]
        oversold = self.params["oversold"]

        # 计算 RSI
        df["rsi"] = calc_rsi(df["close"], period=self.params["rsi_period"])

        # 前一日 RSI
        df["rsi_prev"] = df["rsi"].shift(1)

        df["signal"] = 0

        # 超卖回升：前一日在超卖区，当日回升到超卖线以上
        buy_mask = (df["rsi_prev"] < oversold) & (df["rsi"] >= oversold)
        df.loc[buy_mask, "signal"] = 1

        # 超买回落：前一日在超买区，当日回落到超买线以下
        sell_mask = (df["rsi_prev"] > overbought) & (df["rsi"] <= overbought)
        df.loc[sell_mask, "signal"] = -1

        # 成交量确认（可选）
        if self.params.get("volume_confirm", False):
            vol_ma = df["volume"].rolling(20, min_periods=1).mean()
            vol_ratio = self.params.get("volume_ratio", 1.5)
            df["vol_confirmed"] = df["volume"] > vol_ma * vol_ratio
            # 不删除信号，只标记弱信号，回测时可用于过滤

        return df


# 自动注册到策略注册中心
try:
    from strategies.registry import registry
    registry.register(RSIStrategy)
except ImportError:
    pass  # 独立使用时不注册
