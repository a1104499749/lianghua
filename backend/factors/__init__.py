"""
因子计算框架 - 因子系统重构版

新架构：
- factor_lib.py  : 29 个因子的统一实现（纯函数）
- base.py        : 抽象基类（保留，向后兼容）
- technical.py   : 旧版技术因子（保留，向后兼容）
- fundamental.py : 旧版基本面因子（保留，向后兼容）
- analyzer.py    : IC分析（保留）
- stock_picker.py: 智能选股（保留，暂不接入）
"""

from .base import BaseFactor
from .factor_lib import (
    FACTOR_REGISTRY,
    FactorScheduler,
    hash_params,
    get_factor_spec,
    list_factors,
)

# 保留旧版（向后兼容）
try:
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
except ImportError:
    pass

try:
    from .fundamental import (
        PEFactor, PBFactor, PSFactor, ROEFactor, ROAFactor,
        RevenueGrowthFactor, ProfitGrowthFactor, DividendYieldFactor,
    )
except ImportError:
    pass

try:
    from .analyzer import FactorAnalyzer
except ImportError:
    FactorAnalyzer = None

try:
    from .stock_picker import MultiFactorPicker
except ImportError:
    MultiFactorPicker = None


# 向后兼容：旧版 FACTOR_REGISTRY 仍可用
LEGACY_FACTOR_REGISTRY = {}
try:
    from . import technical, fundamental

    for n in [5, 10, 20, 60]:
        LEGACY_FACTOR_REGISTRY[f"momentum_{n}"] = lambda n=n: MomentumFactor(n=n)
    for n in [5, 10, 20]:
        LEGACY_FACTOR_REGISTRY[f"reverse_{n}"] = lambda n=n: ReverseFactor(n=n)
    for n in [20, 60]:
        LEGACY_FACTOR_REGISTRY[f"volatility_{n}"] = lambda n=n: VolatilityFactor(n=n)
    LEGACY_FACTOR_REGISTRY["atr_14"] = lambda: ATRFactor(n=14)
    for n in [5, 20]:
        LEGACY_FACTOR_REGISTRY[f"turnover_{n}"] = lambda n=n: TurnoverFactor(n=n)
        LEGACY_FACTOR_REGISTRY[f"volume_{n}"] = lambda n=n: VolumeFactor(n=n)
    LEGACY_FACTOR_REGISTRY["rsi_14"] = lambda: RSIFactor(n=14)
    LEGACY_FACTOR_REGISTRY["macd"] = lambda: MACDFactor()
    LEGACY_FACTOR_REGISTRY["kdj"] = lambda: KDJFactor()
    LEGACY_FACTOR_REGISTRY["bollinger_20"] = lambda: BollingerFactor(n=20)
    # 基本面
    for name, cls in [("pe", PEFactor), ("pb", PBFactor), ("ps", PSFactor),
                      ("roe", ROEFactor), ("roa", ROAFactor),
                      ("revenue_growth", RevenueGrowthFactor),
                      ("profit_growth", ProfitGrowthFactor),
                      ("dividend_yield", DividendYieldFactor)]:
        LEGACY_FACTOR_REGISTRY[name] = cls
except Exception:
    pass


def get_factor_by_name(name: str) -> BaseFactor:
    """根据名称获取因子实例（向后兼容，优先返回旧版类）

    新代码应使用 factor_lib.FACTOR_REGISTRY
    """
    factory = LEGACY_FACTOR_REGISTRY.get(name)
    if factory is None:
        raise ValueError(f"未知的因子: {name}。可用因子: {list(LEGACY_FACTOR_REGISTRY.keys())}")
    return factory()


def list_available_factors() -> list:
    """返回所有可用因子信息列表（向后兼容）

    新代码应使用 factor_lib.list_factors()
    """
    result = []
    for name, factory in LEGACY_FACTOR_REGISTRY.items():
        try:
            factor = factory()
            result.append({
                "name": name,
                "display_name": factor.get_name(),
                "category": factor.get_category(),
                "description": factor.get_description(),
            })
        except Exception:
            pass
    return result


# 创建全局调度器实例
factor_scheduler = FactorScheduler()


__all__ = [
    # 新版
    "FACTOR_REGISTRY",
    "FactorScheduler",
    "factor_scheduler",
    "hash_params",
    "get_factor_spec",
    "list_factors",
    # 旧版（向后兼容）
    "BaseFactor",
    "MomentumFactor", "ReverseFactor", "VolatilityFactor", "ATRFactor",
    "TurnoverFactor", "VolumeFactor", "RSIFactor", "MACDFactor",
    "KDJFactor", "BollingerFactor",
    "PEFactor", "PBFactor", "PSFactor", "ROEFactor", "ROAFactor",
    "RevenueGrowthFactor", "ProfitGrowthFactor", "DividendYieldFactor",
    "FactorAnalyzer", "MultiFactorPicker",
    "LEGACY_FACTOR_REGISTRY",
    "get_factor_by_name",
    "list_available_factors",
]
