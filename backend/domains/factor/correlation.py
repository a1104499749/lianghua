"""
因子相关性分析器（v3.0 domains/factor/correlation.py）

用于信号组合引擎的因子选择：
- 计算因子两两相关系数矩阵（Pearson）
- 筛选弱相关因子组（|ρ| < threshold）
- 推荐 N 个弱相关因子组合
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from .services import FactorCalculator


@dataclass
class CorrelationResult:
    """相关性分析结果"""
    factor_pairs: List[Dict[str, object]] = field(default_factory=list)
    # [{factor_a, factor_b, correlation}]
    high_correlation_pairs: List[Dict[str, object]] = field(default_factory=list)
    # |ρ| > threshold 的对
    groups: List[List[str]] = field(default_factory=list)
    # 弱相关因子分组
    factors: List[str] = field(default_factory=list)
    # 因子列表（矩阵行/列名）
    correlation_matrix: pd.DataFrame = field(default_factory=pd.DataFrame)
    # 相关系数矩阵


class FactorCorrelationAnalyzer:
    """因子相关性分析器"""

    def __init__(self, calculator: Optional[FactorCalculator] = None):
        self.calculator = calculator or FactorCalculator()

    def compute_correlation_matrix(
        self,
        df: pd.DataFrame,
        factor_names: Optional[List[str]] = None,
    ) -> pd.DataFrame:
        """
        计算因子两两相关系数矩阵（Pearson）

        Args:
            df: K 线 DataFrame
            factor_names: 要分析的因子列表（默认全部）

        Returns:
            pd.DataFrame: 相关系数矩阵（index=columns=factor_names）
        """
        if factor_names is None:
            factor_names = self.calculator.list_factors()

        factor_df = self.calculator.batch_compute(factor_names, df)
        return factor_df.corr(method="pearson")

    def analyze(
        self,
        df: pd.DataFrame,
        factor_names: Optional[List[str]] = None,
        threshold: float = 0.5,
    ) -> CorrelationResult:
        """
        完整相关性分析

        Args:
            df: K 线 DataFrame
            factor_names: 因子列表
            threshold: 高相关阈值（|ρ| > threshold 视为高相关）

        Returns:
            CorrelationResult
        """
        if factor_names is None:
            factor_names = self.calculator.list_factors()

        corr = self.compute_correlation_matrix(df, factor_names)

        # 提取所有因子对的相关系数
        pairs: List[Dict[str, object]] = []
        high_pairs: List[Dict[str, object]] = []

        for a, b in combinations(factor_names, 2):
            if a in corr.index and b in corr.columns:
                rho = corr.loc[a, b]
                if pd.isna(rho):
                    continue
                pair_info = {
                    "factor_a": a,
                    "factor_b": b,
                    "correlation": float(rho),
                }
                pairs.append(pair_info)
                if abs(rho) > threshold:
                    high_pairs.append(pair_info)

        # 按相关系数绝对值降序排列
        high_pairs.sort(key=lambda x: abs(x["correlation"]), reverse=True)

        # 筛选弱相关因子组
        groups = self._filter_weak_correlation(corr, factor_names, threshold)

        return CorrelationResult(
            factor_pairs=pairs,
            high_correlation_pairs=high_pairs,
            groups=groups,
            factors=factor_names,
            correlation_matrix=corr,
        )

    def _filter_weak_correlation(
        self,
        corr: pd.DataFrame,
        factor_names: List[str],
        threshold: float,
    ) -> List[List[str]]:
        """
        贪心分组：将因子分成若干组，每组内因子两两 |ρ| < threshold

        算法：
        1. 按因子被高相关对的数量升序排列（最"独立"的先分组）
        2. 逐个尝试放入已有组，如果与组内所有因子 |ρ| < threshold 则放入
        3. 否则新建组
        """
        # 统计每个因子的高相关对数量
        high_corr_count: Dict[str, int] = {f: 0 for f in factor_names}
        for a, b in combinations(factor_names, 2):
            if a in corr.index and b in corr.columns:
                rho = corr.loc[a, b]
                if not pd.isna(rho) and abs(rho) > threshold:
                    high_corr_count[a] = high_corr_count.get(a, 0) + 1
                    high_corr_count[b] = high_corr_count.get(b, 0) + 1

        # 按高相关对数量升序排列
        sorted_factors = sorted(factor_names, key=lambda f: high_corr_count.get(f, 0))

        groups: List[List[str]] = []
        for fid in sorted_factors:
            placed = False
            for group in groups:
                # 检查与组内所有因子的相关性
                can_place = True
                for g in group:
                    if fid in corr.index and g in corr.columns:
                        rho = corr.loc[fid, g]
                        if not pd.isna(rho) and abs(rho) >= threshold:
                            can_place = False
                            break
                if can_place:
                    group.append(fid)
                    placed = True
                    break
            if not placed:
                groups.append([fid])

        return groups

    def suggest_combinations(
        self,
        df: pd.DataFrame,
        factor_names: Optional[List[str]] = None,
        n: int = 3,
        threshold: float = 0.5,
        top_k: int = 5,
    ) -> List[List[str]]:
        """
        推荐 N 个弱相关因子组合

        Args:
            df: K 线 DataFrame
            factor_names: 候选因子列表
            n: 每组因子数
            threshold: 弱相关阈值
            top_k: 返回前 K 个推荐组合

        Returns:
            List[List[str]]: 推荐的因子组合
        """
        groups = self.analyze(df, factor_names, threshold).groups

        if len(groups) < n:
            # 组数不足，返回所有组
            return groups[:top_k]

        # 从不同组各取 1 个因子，生成组合
        result: List[List[str]] = []
        for combo in combinations(range(len(groups)), n):
            combination = [groups[g][0] for g in combo]  # 每组取第一个因子
            result.append(combination)
            if len(result) >= top_k:
                break

        return result
