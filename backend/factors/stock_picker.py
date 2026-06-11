"""
多因子选股模块

提供因子合成、综合打分、选股池筛选等功能。
支持等权加权和 IC 加权两种因子合成方式。
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple

from .base import BaseFactor
from .analyzer import FactorAnalyzer


class MultiFactorPicker:
    """多因子选股器

    支持添加多个因子并赋予不同权重，计算综合得分后进行选股。

    权重模式:
    - 等权加权: 所有因子权重相同
    - IC 加权: 根据历史 IC 值自动调整权重（IC 高的因子权重更大）

    典型用法::

        picker = MultiFactorPicker()
        picker.add_factor(MomentumFactor(n=5), weight=1.0)
        picker.add_factor(VolatilityFactor(n=20), weight=-0.5)
        stocks = picker.pick_stocks(df, n_stocks=10)
    """

    def __init__(self):
        """初始化多因子选股器"""
        # name -> (factor_instance, weight)
        self.factors: Dict[str, Tuple[BaseFactor, float]] = {}

    def add_factor(self, factor: BaseFactor, weight: float = 1.0):
        """添加因子

        Args:
            factor: 因子实例
            weight: 权重，正值表示越大越好（如动量），
                    负值表示越小越好（如波动率）。默认 1.0
        """
        name = factor.get_name()
        self.factors[name] = (factor, weight)

    def remove_factor(self, name: str):
        """移除因子

        Args:
            name: 因子名称

        Raises:
            KeyError: 因子不存在
        """
        if name not in self.factors:
            raise KeyError(f"因子 '{name}' 不存在")
        del self.factors[name]

    def list_factors(self) -> List[dict]:
        """列出已添加的因子

        Returns:
            List[dict]: 每个元素包含 name, weight, category, description
        """
        result = []
        for name, (factor, weight) in self.factors.items():
            result.append({
                "name": name,
                "weight": weight,
                "category": factor.get_category(),
                "description": factor.get_description(),
            })
        return result

    def calculate_composite_score(
        self,
        df: pd.DataFrame,
        weight_mode: str = "equal"
    ) -> pd.Series:
        """计算综合得分

        对每个因子:
        1. 计算原始因子值
        2. 标准化（截面 z-score）
        3. 按权重加权求和

        Args:
            df: OHLCV 数据
            weight_mode: 权重模式
                - 'equal': 使用 add_factor 设置的权重（默认）
                - 'ic_weighted': IC 加权，需较多历史数据

        Returns:
            pd.Series: 综合得分序列，index 与 df 对齐
        """
        if not self.factors:
            return pd.Series(0.0, index=df.index)

        scores = []
        weights = []

        for name, (factor, weight) in self.factors.items():
            try:
                raw_values = factor.calculate(df)
            except NotImplementedError:
                # 跳过未实现的基本面因子
                continue

            # 标准化: z-score (去均值除标准差)
            valid_values = raw_values.dropna()
            if len(valid_values) < 5:
                continue

            mean_val = valid_values.mean()
            std_val = valid_values.std()

            if std_val == 0 or np.isnan(std_val):
                normalized = pd.Series(0.0, index=df.index)
            else:
                normalized = (raw_values - mean_val) / std_val

            # 处理IC加权模式
            actual_weight = weight
            if weight_mode == "ic_weighted":
                try:
                    analyzer = FactorAnalyzer(factor)
                    ic_series = analyzer.calculate_ic(df, forward_days=5)
                    ic_mean = ic_series.dropna().mean()
                    if not np.isnan(ic_mean):
                        actual_weight = ic_mean * weight
                    else:
                        actual_weight = weight
                except Exception:
                    actual_weight = weight

            scores.append(normalized * actual_weight)
            weights.append(abs(actual_weight))

        if not scores:
            return pd.Series(0.0, index=df.index)

        # 加权求和
        total_score = pd.Series(0.0, index=df.index)
        total_weight = sum(weights) if sum(weights) > 0 else 1.0

        for score, w in zip(scores, weights):
            total_score = total_score + score.fillna(0)

        return total_score

    def pick_stocks(
        self,
        df: pd.DataFrame,
        n_stocks: int = 10,
        weight_mode: str = "equal",
        ascending: bool = False
    ) -> List[int]:
        """选股: 返回得分最高的 N 个数据点索引

        注意: 对于单只股票的时序数据，返回的是得分最高/最低的日期索引。
        对于多只股票的截面数据，返回的是得分最高的股票索引。

        Args:
            df: OHLCV 数据
            n_stocks: 选取数量，默认 10
            weight_mode: 权重模式 ('equal' 或 'ic_weighted')
            ascending: True 表示选得分最低的（适用于负向因子）

        Returns:
            List[int]: 被选中的 df 行索引列表
        """
        composite_score = self.calculate_composite_score(df, weight_mode)

        # 去除 NaN
        valid_score = composite_score.dropna()
        if len(valid_score) == 0:
            return []

        # 按得分排序
        sorted_score = valid_score.sort_values(ascending=ascending)

        # 取前 N 个
        selected_indices = sorted_score.head(n_stocks).index.tolist()
        return selected_indices

    def pick_top_stocks(
        self,
        stock_data: Dict[str, pd.DataFrame],
        n_stocks: int = 10,
        weight_mode: str = "equal"
    ) -> List[dict]:
        """多股票截面选股

        对多只股票计算最新因子得分，返回得分最高的股票列表。

        Args:
            stock_data: {股票代码: OHLCV DataFrame} 字典
            n_stocks: 选取数量
            weight_mode: 权重模式

        Returns:
            List[dict]: 按得分排序的股票列表，每项包含 code, score, latest_close 等
        """
        stock_scores = []

        for code, df in stock_data.items():
            if df.empty or len(df) < 20:
                continue

            try:
                score_series = self.calculate_composite_score(df, weight_mode)
                latest_score = score_series.dropna().iloc[-1] if not score_series.dropna().empty else np.nan

                if np.isnan(latest_score):
                    continue

                latest_close = float(df['close'].iloc[-1]) if 'close' in df.columns else 0.0

                stock_scores.append({
                    "code": code,
                    "score": float(latest_score),
                    "latest_close": latest_close,
                    "data_points": len(df),
                })
            except Exception:
                continue

        # 按得分降序排列
        stock_scores.sort(key=lambda x: x['score'], reverse=True)
        return stock_scores[:n_stocks]

    def calculate_factor_exposure(self, df: pd.DataFrame) -> dict:
        """计算因子暴露度

        返回每只股票/每个时间点对各因子的标准化暴露值。
        用于分析组合的风险来源。

        Args:
            df: OHLCV 数据

        Returns:
            dict: {因子名称: 标准化因子值 Series}
        """
        exposures = {}

        for name, (factor, weight) in self.factors.items():
            try:
                raw_values = factor.calculate(df)
            except NotImplementedError:
                continue

            valid_values = raw_values.dropna()
            if len(valid_values) < 5:
                exposures[name] = pd.Series(0.0, index=df.index)
                continue

            mean_val = valid_values.mean()
            std_val = valid_values.std()

            if std_val == 0 or np.isnan(std_val):
                exposures[name] = pd.Series(0.0, index=df.index)
            else:
                exposures[name] = (raw_values - mean_val) / std_val

        return exposures
