"""K 线数据质量校验器。

六层校验：完整性、格式、逻辑、时序、异常值、（血缘由 lineage 记录）。
"""
from __future__ import annotations

import logging
from typing import Optional

import pandas as pd

from data_infrastructure.quality.engine import QualityIssue, QualityLevel

logger = logging.getLogger(__name__)

# 异常值检测阈值
# 涨跌幅硬阈值：覆盖 A 股主板 ±10%、创业板/科创板 ±20%、北交所 ±30%；
# 超过 30% 视为明显异常（数据源错误或除权除息未处理），标记不丢弃。
_PCT_CHANGE_HARD_LIMIT = 0.30
# 涨跌幅统计阈值下限：3-sigma 检测的最低有效阈值（避免低波动期误报）。
_PCT_CHANGE_STAT_FLOOR = 0.15
# 量异常放大倍数阈值：单根 K 线成交量超过历史均值的 N 倍视为异常放大。
_VOLUME_SPIKE_RATIO = 5.0
# 量 3-sigma 检测样本下限。
_MIN_SAMPLE_FOR_OUTLIER = 10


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
    """第五层：异常值检测。

    1. 相邻涨跌幅 3-sigma 统计检测
    2. 涨跌幅超硬阈值（±30%）标记（疑似除权/数据错误），不丢弃
    3. 量异常放大检测（3-sigma + N 倍均值），标记不丢弃

    所有异常仅标记/告警，不修改原始数据。
    """
    issues: list[QualityIssue] = []
    if df is None or df.empty or "close" not in df.columns:
        return issues
    if len(df) < _MIN_SAMPLE_FOR_OUTLIER:
        return issues

    issues.extend(_detect_pct_change_outliers(df, asset_id))
    issues.extend(_detect_volume_spike(df, asset_id))
    return issues


def _detect_pct_change_outliers(df: pd.DataFrame, asset_id: str) -> list[QualityIssue]:
    """涨跌幅异常检测：3-sigma 统计 + 硬阈值标记。"""
    issues: list[QualityIssue] = []
    pct_change = df["close"].pct_change().dropna()
    if pct_change.empty:
        return issues

    mean = pct_change.mean()
    std = pct_change.std()
    if pd.isna(std) or std == 0:
        return issues

    # 3-sigma 统计阈值（取均值上下 3 倍标准差，且不低于统计下限）
    stat_upper = mean + 3 * std
    stat_lower = mean - 3 * std
    stat_threshold = max(abs(stat_upper), abs(stat_lower), _PCT_CHANGE_STAT_FLOOR)

    stat_outliers = pct_change[pct_change.abs() > stat_threshold]
    if not stat_outliers.empty:
        bad_idx = stat_outliers.index.tolist()[:5]
        logger.info(
            "[quality.kline] %s 检测到 %d 个 3-sigma 涨跌幅异常，标记不丢弃，行: %s",
            asset_id, len(stat_outliers), bad_idx,
        )
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="异常值",
                message=(
                    "检测到 %d 个 3-sigma 异常涨跌幅（阈值 ±%.2f%%），已标记"
                    % (len(stat_outliers), stat_threshold * 100)
                ),
            )
        )

    # 硬阈值标记：超 ±30% 视为明显异常（除权/数据源错误），仅标记不丢弃
    hard_outliers = pct_change[pct_change.abs() > _PCT_CHANGE_HARD_LIMIT]
    if not hard_outliers.empty:
        bad_idx = hard_outliers.index.tolist()[:5]
        logger.warning(
            "[quality.kline] %s 检测到 %d 个超硬阈值涨跌幅（>±%.0f%%），疑似除权/数据错误，行: %s",
            asset_id, len(hard_outliers), _PCT_CHANGE_HARD_LIMIT * 100, bad_idx,
        )
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="异常值",
                message=(
                    "检测到 %d 个涨跌幅超 ±%.0f%% 硬阈值，疑似除权/数据错误，已标记"
                    % (len(hard_outliers), _PCT_CHANGE_HARD_LIMIT * 100)
                ),
            )
        )
    return issues


def _detect_volume_spike(df: pd.DataFrame, asset_id: str) -> list[QualityIssue]:
    """量异常放大检测：3-sigma + N 倍均值。

    成交量异常放大通常预示：放量突破 / 重大消息 / 数据错误。
    仅标记告警，不修改成交量。
    """
    issues: list[QualityIssue] = []
    if "volume" not in df.columns:
        return issues

    vol = df["volume"]
    if vol is None or vol.empty:
        return issues
    # 仅对非负成交量做检测（负数已在格式层报错）
    clean_vol = vol[vol >= 0]
    if len(clean_vol) < _MIN_SAMPLE_FOR_OUTLIER:
        return issues

    mean = clean_vol.mean()
    std = clean_vol.std()
    if pd.isna(mean) or pd.isna(std) or mean <= 0 or std <= 0:
        return issues

    # 3-sigma 统计阈值
    stat_threshold = mean + 3 * std
    # N 倍均值阈值（量异常放大）
    spike_threshold = max(stat_threshold, mean * _VOLUME_SPIKE_RATIO)

    spikes = clean_vol[clean_vol > spike_threshold]
    if not spikes.empty:
        bad_idx = spikes.index.tolist()[:5]
        logger.info(
            "[quality.kline] %s 检测到 %d 个量异常放大（阈值 %.0f），标记不丢弃，行: %s",
            asset_id, len(spikes), spike_threshold, bad_idx,
        )
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="异常值",
                message=(
                    "检测到 %d 个量异常放大（>%.1f 倍均值或 3-sigma），已标记"
                    % (len(spikes), _VOLUME_SPIKE_RATIO)
                ),
                column="volume",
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
