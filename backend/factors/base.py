"""
因子抽象基类

提供所有因子类的统一接口和基础能力。
新代码应优先使用 `factors/factor_lib.py` 中的纯函数（29 个核心因子），
旧版技术/基本面因子（technical.py / fundamental.py）继承此基类保持向后兼容。

设计原则：
- 抽象方法 calculate()：子类必须实现，返回 pd.Series
- 元数据方法 get_name() / get_category() / get_description()：子类可覆盖
- 与 factors/factor_lib.py 互不依赖，可独立使用
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

import pandas as pd


class BaseFactor(ABC):
    """因子抽象基类

    所有因子必须实现：
    1. calculate(df) -> pd.Series
    2. get_name() -> str
    3. get_category() -> str
    4. get_description() -> str

    因子数据契约：
    - 输入 df: 包含 OHLCV 列（open/high/low/close/volume），可能含 turnover_rate
    - 输出: pd.Series，与输入 df 索引对齐
    - 缺失值: 用 NaN 表示

    命名规则：
    - get_name() 返回的字符串是因子的唯一标识
    - 例: "momentum_5", "rsi_14", "macd", "bollinger_20"
    """

    def __init__(self, **params: Any):
        """初始化因子参数

        Args:
            **params: 因子参数，由子类解析
        """
        self.params = params

    @abstractmethod
    def calculate(self, df: pd.DataFrame) -> pd.Series:
        """计算因子值

        Args:
            df: OHLCV 数据，需包含 'close' 列（其他列视因子而定）

        Returns:
            pd.Series: 因子值序列，索引与 df 对齐
        """
        raise NotImplementedError

    @abstractmethod
    def get_name(self) -> str:
        """返回因子名称（唯一标识）"""
        raise NotImplementedError

    @abstractmethod
    def get_category(self) -> str:
        """返回因子分类

        标准分类：
        - "technical": 技术因子
        - "fundamental": 基本面因子
        - "money_flow": 资金流因子
        - "sentiment": 情绪因子
        - "composite": 合成因子
        """
        raise NotImplementedError

    @abstractmethod
    def get_description(self) -> str:
        """返回因子描述（人类可读）"""
        raise NotImplementedError

    def get_params(self) -> Dict[str, Any]:
        """返回因子参数字典"""
        return dict(self.params)

    def to_dict(self) -> Dict[str, Any]:
        """序列化为 dict

        Returns:
            dict: 包含 name/category/description/params
        """
        return {
            "name": self.get_name(),
            "category": self.get_category(),
            "description": self.get_description(),
            "params": self.get_params(),
        }

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self.get_name()}>"

    def __str__(self) -> str:
        return self.get_name()


# 旧版兼容：保留 Factor 类名（部分旧代码可能 import Factor 而非 BaseFactor）
Factor = BaseFactor


__all__ = ["BaseFactor", "Factor"]
