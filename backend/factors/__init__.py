"""
因子计算框架 - Phase 3

提供技术因子、基本面因子（待实现）、因子分析和多因子选股功能。
"""

from .base import BaseFactor
from .technical import (
    MomentumFactor,
    ReverseFactor,
    VolatilityFactor,
    ATRFactor,
    TurnoverFactor,
    VolumeFactor,
    RSIFactor,
    MACDFactor,
    KDJFactor,
    BollingerFactor,
)
from .fundamental import (
    PEFactor,
    PBFactor,
    PSFactor,
    ROEFactor,
    ROAFactor,
    RevenueGrowthFactor,
    ProfitGrowthFactor,
    DividendYieldFactor,
)
from .analyzer import FactorAnalyzer
from .stock_picker import MultiFactorPicker


# 因子注册表: name -> FactorClass
FACTOR_REGISTRY = {
    # 动量因子
    "momentum_5": lambda: MomentumFactor(n=5),
    "momentum_10": lambda: MomentumFactor(n=10),
    "momentum_20": lambda: MomentumFactor(n=20),
    "momentum_60": lambda: MomentumFactor(n=60),
    # 反转因子
    "reverse_5": lambda: ReverseFactor(n=5),
    "reverse_10": lambda: ReverseFactor(n=10),
    "reverse_20": lambda: ReverseFactor(n=20),
    # 波动率因子
    "volatility_20": lambda: VolatilityFactor(n=20),
    "volatility_60": lambda: VolatilityFactor(n=60),
    "atr_14": lambda: ATRFactor(n=14),
    # 换手率因子
    "turnover_5": lambda: TurnoverFactor(n=5),
    "turnover_20": lambda: TurnoverFactor(n=20),
    "volume_5": lambda: VolumeFactor(n=5),
    "volume_20": lambda: VolumeFactor(n=20),
    # 技术指标因子
    "rsi_14": lambda: RSIFactor(n=14),
    "macd": lambda: MACDFactor(),
    "kdj": lambda: KDJFactor(),
    "bollinger_20": lambda: BollingerFactor(n=20),
    # 基本面因子 (需要 Phase 4 数据)
    "pe": lambda: PEFactor(),
    "pb": lambda: PBFactor(),
    "ps": lambda: PSFactor(),
    "roe": lambda: ROEFactor(),
    "roa": lambda: ROAFactor(),
    "revenue_growth": lambda: RevenueGrowthFactor(),
    "profit_growth": lambda: ProfitGrowthFactor(),
    "dividend_yield": lambda: DividendYieldFactor(),
}


def get_factor_by_name(name: str) -> BaseFactor:
    """根据名称获取因子实例

    Args:
        name: 因子名称，如 'momentum_5', 'rsi_14'

    Returns:
        BaseFactor 实例

    Raises:
        ValueError: 未知的因子名称
    """
    factory = FACTOR_REGISTRY.get(name)
    if factory is None:
        raise ValueError(f"未知的因子: {name}。可用因子: {list(FACTOR_REGISTRY.keys())}")
    return factory()


def list_available_factors() -> list:
    """返回所有可用因子信息列表"""
    result = []
    for name, factory in FACTOR_REGISTRY.items():
        factor = factory()
        result.append({
            "name": name,
            "display_name": factor.get_name(),
            "category": factor.get_category(),
            "description": factor.get_description(),
        })
    return result


__all__ = [
    "BaseFactor",
    "MomentumFactor", "ReverseFactor", "VolatilityFactor", "ATRFactor",
    "TurnoverFactor", "VolumeFactor", "RSIFactor", "MACDFactor",
    "KDJFactor", "BollingerFactor",
    "PEFactor", "PBFactor", "PSFactor", "ROEFactor", "ROAFactor",
    "RevenueGrowthFactor", "ProfitGrowthFactor", "DividendYieldFactor",
    "FactorAnalyzer",
    "MultiFactorPicker",
    "FACTOR_REGISTRY",
    "get_factor_by_name",
    "list_available_factors",
]
