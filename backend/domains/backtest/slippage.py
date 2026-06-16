"""
回测上下文 - 滑点模拟模块（v2.6 DDD domains/backtest/slippage.py）

BE-01 (P0): 独立滑点模拟模块，解耦交易成本计算
- 4 种滑点模型：固定/百分比/波动率/成交量
- 纯净实现，零核心依赖
- 可被 BacktestEngine 注入使用
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

import numpy as np
import pandas as pd


class SlippageModel(Enum):
    """滑点模型"""
    NONE = "none"             # 无滑点
    FIXED = "fixed"           # 固定滑点（每股 X 元）
    PERCENTAGE = "percentage" # 百分比滑点（成交价的 X%）
    VOLATILITY = "volatility" # 波动率滑点（与当日振幅相关）
    VOLUME = "volume"         # 成交量滑点（按成交量比例放大）


@dataclass(frozen=True)
class SlippageConfig:
    """滑点配置"""
    model: SlippageModel = SlippageModel.PERCENTAGE
    fixed_amount: float = 0.01           # FIXED 模型：每股 0.01 元
    percentage: float = 0.001            # PERCENTAGE 模型：0.1%（万1）
    volatility_factor: float = 0.5       # VOLATILITY 模型：振幅的 50%
    volume_factor: float = 0.1           # VOLUME 模型：成交量影响系数

    @classmethod
    def zero(cls) -> "SlippageConfig":
        """零滑点配置（用于回测一致性测试）"""
        return cls(model=SlippageModel.NONE)


class SlippageCalculator:
    """滑点计算器（DDD 领域服务）

    负责在回测过程中，根据所选模型为每笔成交计算"实际成交价"。
    买入时实际价格 = 基准价 + 滑点（向上滑）
    卖出时实际价格 = 基准价 - 滑点（向下滑）
    """

    def __init__(self, config: Optional[SlippageConfig] = None):
        self.config = config or SlippageConfig()

    def calc_slippage(
        self,
        price: float,
        side: str,
        df: Optional[pd.DataFrame] = None,
        idx: int = 0,
        volume: float = 0.0,
    ) -> float:
        """计算滑点（绝对金额，单位：元）

        Args:
            price: 基准价
            side: "buy" / "sell"
            df: 上下文 K 线 DataFrame（VOLATILITY / VOLUME 模型需要）
            idx: 当前 K 线索引
            volume: 计划成交量（股，VOLUME 模型需要）

        Returns:
            滑点金额（绝对值），方向由调用方根据 side 处理
        """
        if price <= 0:
            return 0.0

        model = self.config.model
        if model == SlippageModel.NONE:
            return 0.0
        if model == SlippageModel.FIXED:
            return self.config.fixed_amount
        if model == SlippageModel.PERCENTAGE:
            return price * self.config.percentage
        if model == SlippageModel.VOLATILITY:
            return self._volatility_slippage(price, df, idx)
        if model == SlippageModel.VOLUME:
            return self._volume_slippage(price, volume)
        return 0.0

    def apply_to_price(
        self,
        price: float,
        side: str,
        df: Optional[pd.DataFrame] = None,
        idx: int = 0,
        volume: float = 0.0,
    ) -> float:
        """应用滑点到价格（买入上滑、卖出下滑）"""
        slippage = self.calc_slippage(price, side, df, idx, volume)
        if side.lower() == "buy":
            return price + slippage
        return price - slippage

    def _volatility_slippage(
        self, price: float, df: Optional[pd.DataFrame], idx: int
    ) -> float:
        """基于波动率的滑点：滑点 = 振幅 * 价格 * factor"""
        if df is None or len(df) == 0 or idx >= len(df):
            return 0.0
        row = df.iloc[idx]
        high = float(row.get("high", price))
        low = float(row.get("low", price))
        amplitude = (high - low) / price if price > 0 else 0.0
        return price * amplitude * self.config.volatility_factor

    def _volume_slippage(self, price: float, volume: float) -> float:
        """基于成交量的滑点：滑点 ∝ sqrt(volume / adv）

        这里简化为：滑点 = price * volume_factor * log10(1 + volume / 10000)
        """
        if volume <= 0:
            return 0.0
        factor = self.config.volume_factor * np.log10(1 + volume / 10_000)
        return price * factor


def make_default_slippage() -> SlippageCalculator:
    """创建默认滑点计算器（0.1% 百分比模型，与 A 股实盘接近）"""
    return SlippageCalculator(SlippageConfig())
