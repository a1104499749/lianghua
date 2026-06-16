"""
因子评价服务（v2.5 DDD domains/factor/evaluation.py）

IC/IR 评价、分层回测，因子衰减分析。DDD 纯净实现。
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from typing import Dict, List, Optional


class FactorEvaluator:
    """因子评价器（DDD 纯净实现）"""

    def calc_ic(
        self,
        factor_values: pd.Series,
        forward_returns: pd.Series,
    ) -> float:
        """IC (Information Coefficient) = 秩相关系数"""
        valid = factor_values.notna() & forward_returns.notna()
        if valid.sum() < 2:
            return 0.0
        return factor_values[valid].corr(forward_returns[valid], method="spearman")

    def calc_ir(
        self,
        factor_values: pd.Series,
        forward_returns: pd.Series,
        window: int = 20,
    ) -> float:
        """IR (Information Ratio) = IC 均值 / IC 标准差"""
        ic_series = self.calc_ic_series(factor_values, forward_returns, window)
        if len(ic_series) < 2:
            return 0.0
        mean_ic = ic_series.mean()
        std_ic = ic_series.std()
        if std_ic == 0 or np.isnan(std_ic):
            return 0.0
        return mean_ic / std_ic

    def calc_ic_series(
        self,
        factor_values: pd.Series,
        forward_returns: pd.Series,
        window: int = 20,
    ) -> pd.Series:
        """滚动 IC 序列"""
        if len(factor_values) != len(forward_returns):
            return pd.Series(dtype=float)
        df = pd.DataFrame({"f": factor_values, "r": forward_returns}).dropna()
        if len(df) < window:
            return pd.Series(dtype=float)
        ic = []
        for i in range(window - 1, len(df)):
            chunk = df.iloc[i - window + 1: i + 1]
            if chunk["f"].std() == 0 or chunk["r"].std() == 0:
                continue
            ic.append(chunk["f"].corr(chunk["r"], method="spearman"))
        return pd.Series(ic)

    def calc_decay(
        self,
        factor_values: pd.Series,
        forward_returns: pd.Series,
        max_lag: int = 10,
    ) -> pd.DataFrame:
        """因子衰减分析：lag 1..max_lag 的 IC 序列"""
        rows = []
        for lag in range(1, max_lag + 1):
            ic = self.calc_ic(factor_values, forward_returns.shift(-lag))
            rows.append({"lag": lag, "ic": ic})
        return pd.DataFrame(rows)

    def layered_backtest(
        self,
        factor_values: pd.Series,
        forward_returns: pd.Series,
        n_layers: int = 5,
    ) -> pd.DataFrame:
        """分层回测：按因子分位分 n 层，计算每层平均收益"""
        df = pd.DataFrame({"f": factor_values, "r": forward_returns}).dropna()
        if len(df) < n_layers:
            return pd.DataFrame()
        df["layer"] = pd.qcut(df["f"], n_layers, labels=False, duplicates="drop") + 1
        grouped = df.groupby("layer")["r"].agg(["mean", "std", "count"])
        return grouped.rename(columns={"mean": "avg_return", "std": "volatility", "count": "n"})
