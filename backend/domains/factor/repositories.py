"""因子仓储接口（v2.5 DDD domains/factor/repositories.py）

v2.9（2026-06-22）：ABC → Protocol 迁移（P1-7），去掉 I 前缀。
"""
from __future__ import annotations

from typing import List, Protocol
import pandas as pd


class FactorRepository(Protocol):
    """因子仓储接口"""

    def list_factors(self) -> List[str]:
        """列出所有已注册因子"""
        ...

    def compute(self, factor_name: str, df: pd.DataFrame, **kwargs) -> pd.Series:
        """计算因子"""
        ...

    def batch_compute(
        self,
        factor_names: List[str],
        df: pd.DataFrame,
        **kwargs,
    ) -> pd.DataFrame:
        """批量计算因子"""
        ...
