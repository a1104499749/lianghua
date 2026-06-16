"""
策略基类（v2.7 DDD domains/strategy/strategies/base.py）

所有可插拔策略必须继承 BaseStrategy。
统一接口：参数化、信号生成、回测、风控联动。

v2 plan §2.3 ADR-004: 策略不含风控逻辑，风控由 domains/risk/ 提供。
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Dict, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


class BaseStrategy(ABC):
    """策略基类（v2.7）

    子类约定：
    - name: 唯一注册名（snake_case）
    - description: 人类可读描述
    - version: 策略版本
    - param_schema: 参数 schema（用于前端自动生成表单）
    - default_params(): 默认参数
    - generate_signals(df): 生成 1/-1/0 信号
    """

    # 子类必须覆盖
    name: str = "base"
    description: str = ""
    version: str = "1.0"

    # 参数定义
    param_schema: Dict[str, dict] = {}

    def __init__(self, params: dict = None):
        self.params = {**self.default_params(), **(params or {})}
        self._validate_params()

    @abstractmethod
    def default_params(self) -> dict:
        return {}

    @abstractmethod
    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """生成交易信号

        Args:
            df: K线数据，至少含 close, volume 列

        Returns:
            添加了 signal 列的 DataFrame（1=买入, -1=卖出, 0=无信号）
        """
        pass

    def describe(self) -> dict:
        """返回策略描述（用于前端展示）"""
        return {
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "params": self.params,
            "param_schema": self.param_schema,
        }

    def _validate_params(self):
        """校验参数范围"""
        for key, schema in self.param_schema.items():
            if key not in self.params:
                continue
            val = self.params[key]
            if "min" in schema and val < schema["min"]:
                logger.warning(f"参数 {key}={val} 小于最小值 {schema['min']}，已修正")
                self.params[key] = schema["min"]
            if "max" in schema and val > schema["max"]:
                logger.warning(f"参数 {key}={val} 大于最大值 {schema['max']}，已修正")
                self.params[key] = schema["max"]
