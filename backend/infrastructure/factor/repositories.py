"""
因子仓储实现（v2.7 DDD infrastructure/factor/repositories.py）

实现 domains/factor/repositories.py 的 IFactorRepository 接口。
因子计算本身无状态，仓储仅用于缓存计算结果（可选）。
"""
from __future__ import annotations

from typing import List

import pandas as pd

from domains.factor.repositories import IFactorRepository
from domains.factor.services import FactorCalculator


class InMemoryFactorRepository(IFactorRepository):
    """内存因子仓储（直接委托给 FactorCalculator，无持久化）"""

    def __init__(self, calculator: FactorCalculator | None = None):
        self._calc = calculator or FactorCalculator()

    def list_factors(self) -> List[str]:
        return self._calc.list_factors()

    def compute(self, factor_name: str, df: pd.DataFrame, **kwargs) -> pd.Series:
        return self._calc.compute(factor_name, df)

    def batch_compute(
        self,
        factor_names: List[str],
        df: pd.DataFrame,
        **kwargs,
    ) -> pd.DataFrame:
        return self._calc.batch_compute(factor_names, df)
