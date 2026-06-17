"""
因子上下文实体（v2.5 DDD domains/factor/entities.py）
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List


class FactorCategory(str, Enum):
    """因子分类"""
    MOMENTUM = "momentum"          # 动量
    MEAN_REVERSION = "mean_reversion"  # 均值回归
    VOLATILITY = "volatility"      # 波动率
    VOLUME = "volume"              # 成交量
    TREND = "trend"                # 趋势
    OVERNIGHT = "overnight"        # 隔夜跳空
    TECHNICAL = "technical"        # 技术指标
    EMA = "ema"                    # 指数均线
    BOLL = "boll"                  # 布林带
    DIVERGENCE = "divergence"      # 背离
    ZHONGSHU = "zhongshu"          # 简化中枢


@dataclass(frozen=True)
class Factor:
    """因子定义"""
    name: str
    category: FactorCategory
    description: str = ""
    formula: str = ""

    def __post_init__(self):
        if not self.name:
            raise ValueError("Factor name cannot be empty")


@dataclass
class FactorValue:
    """单条因子计算结果"""
    factor_name: str
    code: str
    time_key: str
    value: float
    rank: Optional[int] = None
    zscore: Optional[float] = None
