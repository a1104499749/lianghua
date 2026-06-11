"""
因子基类模块

所有因子必须继承 BaseFactor 并实现 calculate / get_name / get_category 方法。
"""

from abc import ABC, abstractmethod
import pandas as pd


class BaseFactor(ABC):
    """因子抽象基类

    所有因子类（技术因子、基本面因子等）必须继承此类并实现抽象方法。
    因子接收包含 OHLCV 数据的 DataFrame，返回与 DataFrame 索引对齐的因子值序列。

    典型用法::

        factor = MomentumFactor(n=5)
        values = factor.calculate(df)
    """

    @abstractmethod
    def calculate(self, df: pd.DataFrame) -> pd.Series:
        """计算因子值

        Args:
            df: 包含 OHLCV 数据的 DataFrame，列名约定:
                - open: 开盘价
                - high: 最高价
                - low: 最低价
                - close: 收盘价
                - volume: 成交量
                - turnover: 成交额（可选）
                - turnover_rate: 换手率（可选）

        Returns:
            pd.Series: 因子值序列，index 与 df 对齐。
                       缺失值（NaN）表示该时间点无法计算因子。
        """
        pass

    @abstractmethod
    def get_name(self) -> str:
        """返回因子名称

        Returns:
            str: 因子的唯一标识名称，如 'momentum_5', 'rsi_14'
        """
        pass

    @abstractmethod
    def get_category(self) -> str:
        """返回因子分类

        Returns:
            str: 因子分类，可选值:
                - 'technical': 技术因子（基于价格/成交量）
                - 'fundamental': 基本面因子（基于财务数据）
                - 'other': 其他因子
        """
        pass

    def get_description(self) -> str:
        """返回因子描述（可选覆写）

        Returns:
            str: 因子的详细描述文本
        """
        return ""

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name='{self.get_name()}' category='{self.get_category()}'>"
