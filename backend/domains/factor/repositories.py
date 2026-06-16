"""因子仓储接口（v2.5 DDD domains/factor/repositories.py）"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Optional
import pandas as pd


class IFactorRepository(ABC):
    """因子仓储接口"""

    @abstractmethod
    def list_factors(self) -> List[str]:
        """列出所有已注册因子"""
        ...

    @abstractmethod
    def compute(self, factor_name: str, df: pd.DataFrame, **kwargs) -> pd.Series:
        """计算因子"""
        ...

    @abstractmethod
    def batch_compute(
        self,
        factor_names: List[str],
        df: pd.DataFrame,
        **kwargs,
    ) -> pd.DataFrame:
        """批量计算因子"""
        ...
