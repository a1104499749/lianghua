"""信号数据质量校验器。

针对信号扫描结果（dict 格式）进行校验：
1. 完整性：code/kline_type/signals 字段存在
2. 格式：signals 为 list，每个元素必备字段齐全
3. 逻辑：direction 合法、trigger_price > 0
4. 时效性：time_key 非空
5. 异常值：信号密度异常、信号冲突（同 time_key 多空并存）

边界：只校验"信号数据结构是否合理"，不校验信号策略正确性。
"""
from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any

from data_infrastructure.quality.engine import QualityIssue, QualityLevel

logger = logging.getLogger(__name__)

# 合法的信号方向
_VALID_DIRECTIONS = {"long", "short", "buy", "sell"}

# 多头方向集合
_LONG_DIRECTIONS = {"long", "buy"}
# 空头方向集合
_SHORT_DIRECTIONS = {"short", "sell"}

# 信号密度异常阈值：单次扫描产出信号数 > 此值视为密度异常
_SIGNAL_DENSITY_THRESHOLD = 50


def validate_completeness(data: Any, asset_id: str) -> list[QualityIssue]:
    """第一层：完整性校验。"""
    issues: list[QualityIssue] = []

    if data is None:
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message="信号数据为空",
            )
        )
        return issues

    if not isinstance(data, dict):
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message=f"信号数据应为 dict，实际为 {type(data).__name__}",
            )
        )
        return issues

    # error 字段优先（应用服务在无 K 线时返回 {"code":..., "error":...}）
    if "error" in data:
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="完整性",
                message=f"信号扫描返回错误: {data['error']}",
            )
        )
        return issues

    required_keys = {"code", "kline_type", "signals"}
    missing = required_keys - set(data.keys())
    if missing:
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message=f"缺失字段: {missing}",
            )
        )

    return issues


def validate_format(data: Any, asset_id: str) -> list[QualityIssue]:
    """第二层：格式校验（signals 列表 + 元素字段）。"""
    issues: list[QualityIssue] = []
    if not isinstance(data, dict) or "error" in data:
        return issues

    signals = data.get("signals")
    if signals is None:
        return issues

    if not isinstance(signals, list):
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="格式",
                message=f"signals 应为 list，实际为 {type(signals).__name__}",
            )
        )
        return issues

    required_signal_keys = {"rule_id", "time_key", "trigger_price", "direction"}

    for idx, sig in enumerate(signals):
        if not isinstance(sig, dict):
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="格式",
                    message=f"signals[{idx}] 应为 dict，实际为 {type(sig).__name__}",
                    row_index=idx,
                )
            )
            continue

        missing = required_signal_keys - set(sig.keys())
        if missing:
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="格式",
                    message=f"signals[{idx}] 缺失字段: {missing}",
                    row_index=idx,
                )
            )

    return issues


def validate_logic(data: Any, asset_id: str) -> list[QualityIssue]:
    """第三层：逻辑校验（direction 合法 + 价格正数）。"""
    issues: list[QualityIssue] = []
    if not isinstance(data, dict) or "error" in data:
        return issues

    signals = data.get("signals")
    if not isinstance(signals, list):
        return issues

    for idx, sig in enumerate(signals):
        if not isinstance(sig, dict):
            continue

        # direction 合法性
        direction = sig.get("direction")
        if direction is not None and direction not in _VALID_DIRECTIONS:
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="逻辑",
                    message=f"signals[{idx}] direction 非法: {direction}",
                    row_index=idx,
                    column="direction",
                )
            )

        # trigger_price 正数
        price = sig.get("trigger_price")
        if price is not None:
            try:
                if float(price) <= 0:
                    issues.append(
                        QualityIssue(
                            level=QualityLevel.ERROR,
                            category="逻辑",
                            message=f"signals[{idx}] trigger_price 非正数: {price}",
                            row_index=idx,
                            column="trigger_price",
                        )
                    )
            except (TypeError, ValueError):
                issues.append(
                    QualityIssue(
                        level=QualityLevel.ERROR,
                        category="格式",
                        message=f"signals[{idx}] trigger_price 非数值: {price}",
                        row_index=idx,
                        column="trigger_price",
                    )
                )

    return issues


def validate_timeliness(data: Any, asset_id: str) -> list[QualityIssue]:
    """第四层：时效性校验（time_key 非空 + signal_count 一致）。"""
    issues: list[QualityIssue] = []
    if not isinstance(data, dict) or "error" in data:
        return issues

    signals = data.get("signals")
    if not isinstance(signals, list):
        return issues

    for idx, sig in enumerate(signals):
        if not isinstance(sig, dict):
            continue
        time_key = sig.get("time_key")
        if time_key is None or time_key == "":
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="时效性",
                    message=f"signals[{idx}] time_key 为空",
                    row_index=idx,
                    column="time_key",
                )
            )

    # signal_count 与实际数量一致性
    expected_count = data.get("signal_count")
    if expected_count is not None and isinstance(expected_count, int):
        if expected_count != len(signals):
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="逻辑",
                    message=f"signal_count={expected_count} 与实际 signals 数量={len(signals)} 不一致",
                )
            )

    return issues


def validate_outliers(data: Any, asset_id: str) -> list[QualityIssue]:
    """第五层：异常值检测（信号密度异常 + 信号冲突）。

    1. 信号密度异常：单次扫描信号数 > 阈值 → 标记+告警（可能策略过拟合）
    2. 信号冲突：同一 time_key 同时存在多空方向 → 标记+告警（决策矛盾）

    仅标记告警，不丢弃信号。
    """
    issues: list[QualityIssue] = []
    if not isinstance(data, dict) or "error" in data:
        return issues

    signals = data.get("signals")
    if not isinstance(signals, list):
        return issues

    # 1. 信号密度异常
    if len(signals) > _SIGNAL_DENSITY_THRESHOLD:
        logger.warning(
            "[quality.signal] %s 信号密度异常: %d 个信号（阈值 %d），可能策略过拟合",
            asset_id, len(signals), _SIGNAL_DENSITY_THRESHOLD,
        )
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="异常值",
                message=(
                    "信号密度异常: %d 个信号（> %d 阈值），可能策略过拟合，已标记"
                    % (len(signals), _SIGNAL_DENSITY_THRESHOLD)
                ),
            )
        )

    # 2. 信号冲突：同一 time_key 同时存在多空方向
    time_directions: dict[str, set[str]] = defaultdict(set)
    for sig in signals:
        if not isinstance(sig, dict):
            continue
        time_key = sig.get("time_key")
        direction = sig.get("direction")
        if time_key is None or time_key == "" or direction is None:
            continue
        if direction not in _VALID_DIRECTIONS:
            continue
        time_directions[str(time_key)].add(direction)

    conflict_keys = []
    for time_key, dirs in time_directions.items():
        has_long = bool(dirs & _LONG_DIRECTIONS)
        has_short = bool(dirs & _SHORT_DIRECTIONS)
        if has_long and has_short:
            conflict_keys.append(time_key)

    if conflict_keys:
        sample = conflict_keys[:5]
        logger.warning(
            "[quality.signal] %s 检测到 %d 个 time_key 存在多空冲突信号，示例: %s",
            asset_id, len(conflict_keys), sample,
        )
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="异常值",
                message=(
                    "检测到 %d 个 time_key 存在多空冲突信号（同时 long/buy 与 short/sell），已标记告警"
                    % len(conflict_keys)
                ),
                column="direction",
            )
        )

    return issues


SIGNAL_VALIDATORS = [
    validate_completeness,
    validate_format,
    validate_logic,
    validate_timeliness,
    validate_outliers,
]
