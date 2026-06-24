"""K 线数据质量校验器。

六层校验：完整性、格式、逻辑、时序、异常值、（血缘由 lineage 记录）。
"""
from __future__ import annotations

from typing import Optional

import pandas as pd

from data_infrastructure.quality.engine import QualityIssue, QualityLevel


def validate_completeness(df: pd.DataFrame, asset_id: str) -> list[QualityIssue]:
    """第一层：完整性校验。"""
    issues: list[QualityIssue] = []
    if df is None or df.empty:
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message="数据为空",
            )
        )
        return issues

    required_cols = {"time_key", "open", "high", "low", "close", "volume"}
    missing = required_cols - set(df.columns)
    if missing:
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message=f"缺失列: {missing}",
            )
        )

    # 缺失值检查
    for col in ["open", "high", "low", "close"]:
        if col in df.columns and df[col].isna().any():
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="完整性",
                    message=f"列 {col} 存在 NaN",
                    column=col,
                )
            )
    return issues


def validate_format(df: pd.DataFrame, asset_id: str) -> list[QualityIssue]:
    """第二层：格式校验。"""
    issues: list[QualityIssue] = []
    if df is None or df.empty:
        return issues

    for col in ["open", "high", "low", "close"]:
        if col in df.columns:
            if (df[col] <= 0).any():
                issues.append(
                    QualityIssue(
                        level=QualityLevel.ERROR,
                        category="格式",
                        message=f"列 {col} 存在非正数",
                        column=col,
                    )
                )

    if "volume" in df.columns and (df["volume"] < 0).any():
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="格式",
                message="volume 存在负数",
                column="volume",
            )
        )
    return issues


def validate_logic(df: pd.DataFrame, asset_id: str) -> list[QualityIssue]:
    """第三层：逻辑校验（OHLC 关系）。"""
    issues: list[QualityIssue] = []
    if df is None or df.empty:
        return issues
    if not {"open", "high", "low", "close"}.issubset(df.columns):
        return issues

    # high >= max(open, close) >= low
    body_max = df[["open", "close"]].max(axis=1)
    bad_high = df["high"] < body_max
    bad_low = df["low"] > body_max
    bad_hl = df["high"] < df["low"]

    for mask, msg in [
        (bad_high, "high < max(open,close)"),
        (bad_low, "low > min(open,close)"),
        (bad_hl, "high < low"),
    ]:
        if mask.any():
            bad_idx = df.index[mask].tolist()[:5]
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="逻辑",
                    message=f"{msg}，行: {bad_idx}",
                )
            )
    return issues


def validate_timeseries(df: pd.DataFrame, asset_id: str) -> list[QualityIssue]:
    """第四层：时序校验（升序、无重复）。"""
    issues: list[QualityIssue] = []
    if df is None or df.empty or "time_key" not in df.columns:
        return issues

    times = df["time_key"]
    # 重复
    dup_count = times.duplicated().sum()
    if dup_count > 0:
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="时序",
                message=f"存在 {dup_count} 个重复时间戳",
            )
        )

    # 升序
    if not times.is_monotonic_increasing:
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="时序",
                message="时间序列非升序",
            )
        )
    return issues


def validate_outliers(df: pd.DataFrame, asset_id: str) -> list[QualityIssue]:
    """第五层：异常值检测（3-sigma 涨跌幅）。"""
    issues: list[QualityIssue] = []
    if df is None or df.empty or "close" not in df.columns:
        return issues
    if len(df) < 10:
        return issues

    pct_change = df["close"].pct_change().dropna()
    if pct_change.empty:
        return issues

    mean = pct_change.mean()
    std = pct_change.std()
    if std == 0 or pd.isna(std):
        return issues

    # 涨跌幅超过 3-sigma（A 股日常 ±10%，此处用更宽松的统计阈值）
    threshold = mean + 3 * std
    outliers = pct_change[pct_change.abs() > max(abs(threshold), 0.15)]
    if not outliers.empty:
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="异常值",
                message=f"检测到 {len(outliers)} 个异常涨跌幅（3-sigma）",
            )
        )
    return issues


KLINE_VALIDATORS = [
    validate_completeness,
    validate_format,
    validate_logic,
    validate_timeseries,
    validate_outliers,
]
