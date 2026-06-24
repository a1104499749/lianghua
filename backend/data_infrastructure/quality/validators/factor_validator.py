"""因子值质量校验器。

针对因子计算结果（pd.Series 或单列 DataFrame）进行校验：
1. 完整性：空数据、NaN 比例
2. 格式：数值类型、Inf 检测
3. 范围：异常值检测（3-sigma）
4. 分布：零方差检测（因子无区分度）

边界：只校验"因子值本身是否合理"，不校验因子算法正确性。
"""
from __future__ import annotations

import math
from typing import Optional

import numpy as np
import pandas as pd

from data_infrastructure.quality.engine import QualityIssue, QualityLevel


def _to_series(data: pd.DataFrame | pd.Series) -> pd.Series:
    """将 DataFrame（单列）或 Series 统一转为 Series。"""
    if isinstance(data, pd.Series):
        return data
    if isinstance(data, pd.DataFrame):
        if data.empty:
            return pd.Series(dtype="float64")
        return data.iloc[:, 0]
    return pd.Series(dtype="float64")


def validate_completeness(df: pd.DataFrame, asset_id: str) -> list[QualityIssue]:
    """第一层：完整性校验（空数据 + NaN 比例）。"""
    issues: list[QualityIssue] = []
    series = _to_series(df)

    if series.empty:
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message="因子数据为空",
            )
        )
        return issues

    # NaN 比例检查（超过 50% 视为不完整）
    nan_count = int(series.isna().sum())
    nan_ratio = nan_count / len(series)
    if nan_ratio > 0.5:
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message=f"NaN 比例 {nan_ratio:.1%} 超过 50%（{nan_count}/{len(series)}）",
            )
        )
    elif nan_ratio > 0.1:
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="完整性",
                message=f"NaN 比例 {nan_ratio:.1%}（{nan_count}/{len(series)}）",
            )
        )
    return issues


def validate_format(df: pd.DataFrame, asset_id: str) -> list[QualityIssue]:
    """第二层：格式校验（数值类型 + Inf 检测）。"""
    issues: list[QualityIssue] = []
    series = _to_series(df)
    if series.empty:
        return issues

    # Inf 检测（因子值不应出现无穷大）
    inf_count = int(np.isinf(series.dropna()).sum())
    if inf_count > 0:
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="格式",
                message=f"存在 {inf_count} 个 Inf 值",
            )
        )

    # 非数值类型检测
    non_numeric = series.apply(lambda x: not isinstance(x, (int, float, np.floating, np.integer)) and not pd.isna(x))
    if non_numeric.any():
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="格式",
                message=f"存在 {int(non_numeric.sum())} 个非数值类型",
            )
        )
    return issues


def validate_outliers(df: pd.DataFrame, asset_id: str) -> list[QualityIssue]:
    """第三层：异常值检测（3-sigma）。"""
    issues: list[QualityIssue] = []
    series = _to_series(df)
    if series.empty or len(series) < 10:
        return issues

    clean = series.dropna()
    if len(clean) < 10:
        return issues

    mean = float(clean.mean())
    std = float(clean.std())
    if std == 0 or math.isnan(std):
        return issues

    # 3-sigma 检测
    threshold = 3 * std
    outliers = clean[(clean - mean).abs() > threshold]
    if len(outliers) > 0:
        outlier_ratio = len(outliers) / len(clean)
        if outlier_ratio > 0.05:
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="异常值",
                    message=f"3-sigma 异常值比例 {outlier_ratio:.1%}（{len(outliers)}/{len(clean)}）",
                )
            )
    return issues


def validate_distribution(df: pd.DataFrame, asset_id: str) -> list[QualityIssue]:
    """第四层：分布校验（零方差 = 因子无区分度）。"""
    issues: list[QualityIssue] = []
    series = _to_series(df)
    if series.empty or len(series) < 2:
        return issues

    clean = series.dropna()
    if len(clean) < 2:
        return issues

    std = float(clean.std())
    if std == 0 or math.isnan(std):
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="分布",
                message="因子标准差为 0（无区分度）",
            )
        )
    return issues


FACTOR_VALIDATORS = [
    validate_completeness,
    validate_format,
    validate_outliers,
    validate_distribution,
]
