"""因子上下文（v2.5 DDD domains/factor/）"""
from .entities import Factor, FactorValue, FactorCategory
from .services import FactorCalculator, FACTOR_REGISTRY, FACTOR_CATEGORIES
from .evaluation import FactorEvaluator
from .scoring import FactorScoringService, FactorScore, FactorScoreConfig
from .correlation import FactorCorrelationAnalyzer, CorrelationResult
from .repositories import IFactorRepository

__all__ = [
    "Factor", "FactorValue", "FactorCategory",
    "FactorCalculator", "FactorEvaluator", "FACTOR_REGISTRY", "FACTOR_CATEGORIES",
    "FactorScoringService", "FactorScore", "FactorScoreConfig",
    "FactorCorrelationAnalyzer", "CorrelationResult",
    "IFactorRepository",
]
