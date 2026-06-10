"""
因子分析工具模块

提供 IC 分析、分层回测、因子衰减分析、因子相关性矩阵等功能。
用于评估单个因子的有效性和多个因子之间的关系。
"""

import numpy as np
import pandas as pd
from typing import List, Optional, Dict

from .base import BaseFactor


class FactorAnalyzer:
    """因子分析工具

    提供因子有效性评估的常用方法：
    - IC (Information Coefficient): 因子值与未来收益的相关系数
    - IC_IR: IC 的均值 / 标准差，衡量因子稳定性
    - 分层回测: 按因子值分组，比较各组平均收益
    - 因子衰减: IC 随持有期变化的趋势
    - 因子相关性矩阵: 检测因子间共线性

    典型用法::

        factor = MomentumFactor(n=5)
        analyzer = FactorAnalyzer(factor)
        ic_series = analyzer.calculate_ic(df, forward_days=5)
        ic_ir = analyzer.calculate_ic_ir(ic_series)
    """

    def __init__(self, factor: BaseFactor):
        """初始化因子分析器

        Args:
            factor: 要分析的因子实例
        """
        self.factor = factor

    def calculate_ic(
        self,
        df: pd.DataFrame,
        forward_days: int = 5,
        method: str = "spearman"
    ) -> pd.Series:
        """计算因子 IC（信息系数）

        IC = corr(factor_value, future_return)

        使用逐日滚动计算: 对每个交易日，计算截面上的因子值与未来 N 日收益的秩相关系数。
        由于单只股票的逐日IC意义有限（仅1个数据点），
        此方法计算单股时间序列IC: 在时间维度上计算因子值与未来收益的相关性。

        Args:
            df: OHLCV 数据
            forward_days: 未来收益天数，默认 5
            method: 相关系数方法，'spearman'（秩相关）或 'pearson'

        Returns:
            pd.Series: IC 时间序列（滚动窗口计算）
        """
        factor_values = self.factor.calculate(df)
        close = df['close'].astype(float)
        future_return = close.shift(-forward_days) / close - 1

        # 去除NaN
        valid_mask = factor_values.notna() & future_return.notna()
        fv = factor_values[valid_mask]
        fr = future_return[valid_mask]

        if len(fv) < 20:
            return pd.Series(dtype=float, index=df.index)

        # 使用滚动窗口计算IC (窗口内的时间序列相关)
        window = min(60, len(fv) // 2)
        window = max(window, 20)

        aligned = pd.DataFrame({
            'factor': fv,
            'future_return': fr
        })

        if method == "spearman":
            ic_series = aligned['factor'].rolling(window=window, min_periods=window).corr(
                aligned['future_return'], pairwise=True
            )
        else:
            ic_series = aligned['factor'].rolling(window=window, min_periods=window).corr(
                aligned['future_return']
            )

        # 对齐到原始索引
        ic_series = ic_series.reindex(df.index)
        return ic_series

    def calculate_ic_ir(self, ic_series: pd.Series) -> float:
        """计算 IC_IR = IC 均值 / IC 标准差

        IC_IR 衡量因子的有效性和稳定性:
        - IC_IR > 0.5: 优秀因子
        - 0.3 < IC_IR < 0.5: 良好因子
        - IC_IR < 0.3: 一般因子

        Args:
            ic_series: IC 时间序列

        Returns:
            float: IC_IR 值，标准差为0时返回 0.0
        """
        valid_ic = ic_series.dropna()
        if len(valid_ic) < 2:
            return 0.0

        ic_mean = valid_ic.mean()
        ic_std = valid_ic.std()

        if ic_std < 1e-10 or np.isnan(ic_std):
            return 0.0

        ic_ir = ic_mean / ic_std
        return float(ic_ir)

    def layer_backtest(
        self,
        df: pd.DataFrame,
        n_groups: int = 5,
        forward_days: int = 5
    ) -> pd.DataFrame:
        """分层回测

        按因子值将历史数据分成 N 组，计算每组的平均未来收益。
        如果因子有效，各组收益应呈单调递增或递减趋势。

        Args:
            df: OHLCV 数据
            n_groups: 分组数量，默认 5
            forward_days: 未来收益天数，默认 5

        Returns:
            pd.DataFrame: 包含以下列:
                - group: 分组编号 (1 到 N)
                - count: 该组数据点数量
                - mean_return: 平均未来收益
                - median_return: 中位未来收益
                - std_return: 收益标准差
                - annual_return: 年化收益率 (%)
        """
        factor_values = self.factor.calculate(df)
        close = df['close'].astype(float)
        future_return = close.shift(-forward_days) / close - 1

        # 合并并去除 NaN
        combined = pd.DataFrame({
            'factor': factor_values,
            'future_return': future_return
        }).dropna()

        if len(combined) < n_groups:
            return pd.DataFrame()

        # 按因子值分组 (等频分位)
        try:
            combined['group'] = pd.qcut(
                combined['factor'],
                q=n_groups,
                labels=range(1, n_groups + 1),
                duplicates='drop'
            )
        except ValueError:
            # 如果分位失败（数据太集中），用等宽分组
            combined['group'] = pd.cut(
                combined['factor'],
                bins=n_groups,
                labels=range(1, n_groups + 1)
            )

        # 计算各组统计
        result_rows = []
        for group_id in sorted(combined['group'].unique()):
            group_data = combined[combined['group'] == group_id]['future_return']
            if len(group_data) == 0:
                continue

            mean_ret = group_data.mean()
            median_ret = group_data.median()
            std_ret = group_data.std()
            # 年化收益: 假设 forward_days 为一个持有期，一年约 252 个交易日
            annual_ret = ((1 + mean_ret) ** (252 / forward_days) - 1) * 100

            result_rows.append({
                'group': int(group_id),
                'count': len(group_data),
                'mean_return': float(mean_ret) if not pd.isna(mean_ret) else 0.0,
                'median_return': float(median_ret) if not pd.isna(median_ret) else 0.0,
                'std_return': float(std_ret) if not pd.isna(std_ret) else 0.0,
                'annual_return': float(annual_ret) if not pd.isna(annual_ret) else 0.0,
            })

        result_df = pd.DataFrame(result_rows)
        return result_df

    def factor_decay(
        self,
        df: pd.DataFrame,
        max_days: int = 20,
        step: int = 1
    ) -> pd.DataFrame:
        """因子衰减分析

        计算不同持有期的 IC 值，观察因子预测力随时间的衰减情况。

        有效因子的 IC 通常随持有期增加而衰减，
        衰减速度快的因子更适合短期交易。

        Args:
            df: OHLCV 数据
            max_days: 最大持有期，默认 20
            step: 持有期步长，默认 1

        Returns:
            pd.DataFrame: 包含以下列:
                - forward_days: 持有期（交易日）
                - ic_mean: 平均 IC
                - ic_std: IC 标准差
                - ic_ir: IC_IR
                - ic_positive_pct: IC 为正的比例
        """
        factor_values = self.factor.calculate(df)
        close = df['close'].astype(float)

        result_rows = []
        for days in range(1, max_days + 1, step):
            future_return = close.shift(-days) / close - 1

            # 合并并去除 NaN
            valid_mask = factor_values.notna() & future_return.notna()
            fv = factor_values[valid_mask]
            fr = future_return[valid_mask]

            if len(fv) < 20:
                result_rows.append({
                    'forward_days': days,
                    'ic_mean': 0.0,
                    'ic_std': 0.0,
                    'ic_ir': 0.0,
                    'ic_positive_pct': 0.0,
                })
                continue

            # 滚动IC计算
            window = min(60, len(fv) // 2)
            window = max(window, 20)

            aligned = pd.DataFrame({'factor': fv, 'future_return': fr})
            ic_series = aligned['factor'].rolling(window=window, min_periods=window).corr(
                aligned['future_return']
            ).dropna()

            if len(ic_series) == 0:
                result_rows.append({
                    'forward_days': days,
                    'ic_mean': 0.0,
                    'ic_std': 0.0,
                    'ic_ir': 0.0,
                    'ic_positive_pct': 0.0,
                })
                continue

            ic_mean = ic_series.mean()
            ic_std = ic_series.std()
            ic_ir = ic_mean / ic_std if ic_std > 0 else 0.0
            ic_positive_pct = (ic_series > 0).sum() / len(ic_series)

            result_rows.append({
                'forward_days': days,
                'ic_mean': float(ic_mean) if not pd.isna(ic_mean) else 0.0,
                'ic_std': float(ic_std) if not pd.isna(ic_std) else 0.0,
                'ic_ir': float(ic_ir) if not pd.isna(ic_ir) else 0.0,
                'ic_positive_pct': float(ic_positive_pct) if not pd.isna(ic_positive_pct) else 0.0,
            })

        result_df = pd.DataFrame(result_rows)
        return result_df

    @staticmethod
    def correlation_matrix(
        df: pd.DataFrame,
        factors: List[BaseFactor]
    ) -> pd.DataFrame:
        """计算因子相关性矩阵

        检测多个因子之间的共线性。
        高相关性（|r| > 0.7）的因子在多因子模型中应谨慎使用。

        Args:
            df: OHLCV 数据
            factors: 因子实例列表

        Returns:
            pd.DataFrame: 因子相关性矩阵，行和列为因子名称
        """
        if not factors:
            return pd.DataFrame()

        # 计算所有因子值
        factor_data = {}
        for factor in factors:
            name = factor.get_name()
            values = factor.calculate(df)
            factor_data[name] = values

        factor_df = pd.DataFrame(factor_data)

        # 删除全NaN的行后计算相关性
        factor_df = factor_df.dropna(how='all')
        if len(factor_df) < 2:
            return pd.DataFrame()

        corr_matrix = factor_df.corr(method='spearman')
        return corr_matrix
