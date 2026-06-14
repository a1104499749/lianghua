"""
MACD 策略模块
- MACD 指标计算（DIF、DEA、MACD柱） - 保留向后兼容
- 金叉/死叉信号
- MACDStrategy 策略类（可插拔）

v1.1 改造：消费 factors.factor_lib 的 MACD_DIF / MACD_DEA 因子值（可选）
"""
import numpy as np
import pandas as pd
from typing import Dict, List

from strategies.base import BaseStrategy


def calc_macd(
    close_series: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
    factor_df: pd.DataFrame = None,
) -> pd.DataFrame:
    """
    计算 MACD 指标

    若 factor_df 包含 MACD_DIF / MACD_DEA 列（来自 factors.factor_lib），则直接消费；
    否则按 EMA 自算。

    Args:
        close_series: 收盘价序列（向后兼容时使用）
        fast: 快线 EMA 周期（默认 12）
        slow: 慢线 EMA 周期（默认 26）
        signal: 信号线 EMA 周期（默认 9）
        factor_df: 包含 MACD_DIF / MACD_DEA 列的因子 DataFrame（可选）

    Returns:
        DataFrame 包含三列：
        - macd_dif: DIF 线（快线EMA - 慢线EMA）
        - macd_dea: DEA/信号线（DIF 的 EMA）
        - macd_hist: MACD 柱状图（(DIF - DEA) * 2）
    """
    if factor_df is not None and 'MACD_DIF' in factor_df.columns and 'MACD_DEA' in factor_df.columns:
        dif = factor_df['MACD_DIF'].astype(float)
        dea = factor_df['MACD_DEA'].astype(float)
        hist = (dif - dea) * 2
        return pd.DataFrame({
            "macd_dif": dif,
            "macd_dea": dea,
            "macd_hist": hist,
        }, index=factor_df.index)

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
    """
    MACD 策略 - 金叉买入，死叉卖出

    信号规则：
    - 金叉（DIF 上穿 DEA）→ 买入信号 (1)
    - 死叉（DIF 下穿 DEA）→ 卖出信号 (-1)
    - 可选成交量确认：信号当日成交量需超过均量 N 倍
    """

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
        """
        生成 MACD 金叉/死叉信号

        Args:
            df: K线数据，至少包含 close、volume 列

        Returns:
            添加了 signal 列的 DataFrame
            signal: 1=金叉买入, -1=死叉卖出, 0=无信号
        """
        df = df.copy()

        # 计算 MACD 指标
        macd = calc_macd(
            df["close"],
            fast=self.params["fast_period"],
            slow=self.params["slow_period"],
            signal=self.params["signal_period"],
        )
        df["macd_dif"] = macd["macd_dif"]
        df["macd_dea"] = macd["macd_dea"]
        df["macd_hist"] = macd["macd_hist"]

        # 金叉/死叉检测：DIF 在 DEA 上方为 1，下方为 0
        df["dif_above"] = (df["macd_dif"] > df["macd_dea"]).astype(int)
        df["cross"] = df["dif_above"].diff()

        df["signal"] = 0
        df.loc[df["cross"] == 1, "signal"] = 1    # 金叉 → 买入
        df.loc[df["cross"] == -1, "signal"] = -1   # 死叉 → 卖出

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
    registry.register(MACDStrategy)
except ImportError:
    pass  # 独立使用时不注册
