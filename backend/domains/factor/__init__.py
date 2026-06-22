"""因子上下文（v2.8 DDD domains/factor/）

v2.8 重构：消除全局可变状态 FACTOR_REGISTRY / FACTOR_CATEGORIES，
改为实例化 FactorRegistry + 依赖注入。

v2.9（2026-06-22）：仓储接口 ABC → Protocol 迁移，去掉 I 前缀（P1-7）。
"""
from .entities import Factor, FactorValue, FactorCategory
from .services import FactorCalculator, FactorRegistry
from .evaluation import FactorEvaluator
from .scoring import FactorScoringService, FactorScore, FactorScoreConfig
from .correlation import FactorCorrelationAnalyzer, CorrelationResult
from .repositories import FactorRepository

__all__ = [
    "Factor", "FactorValue", "FactorCategory",
    "FactorCalculator", "FactorRegistry", "FactorEvaluator",
    "FactorScoringService", "FactorScore", "FactorScoreConfig",
    "FactorCorrelationAnalyzer", "CorrelationResult",
    "FactorRepository",
]
