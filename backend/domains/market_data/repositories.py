"""
市场数据仓储接口（v2.5 DDD domains/market_data/repositories.py）

接口定义放在领域层，具体实现在 infrastructure/market_data/repositories.py
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Optional

import pandas as pd


class IMarketDataRepository(ABC):
    """市场数据仓储接口"""

    @abstractmethod
    def get_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "NONE",
    ) -> pd.DataFrame:
        """获取 K 线数据"""
        ...

    @abstractmethod
    def save_kline(self, code: str, kline_type: str, df: pd.DataFrame) -> int:
        """保存 K 线数据，返回写入行数"""
        ...

    @abstractmethod
    def list_codes(self) -> List[str]:
        """列出所有股票代码"""
        ...

    @abstractmethod
    def get_stock(self, code: str) -> Optional[dict]:
        """获取股票基本信息"""
        ...

    @abstractmethod
    def save_stock(self, stock: dict) -> int:
        """保存股票基本信息"""
        ...
