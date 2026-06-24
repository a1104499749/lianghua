"""信号数据质量校验器。

针对信号扫描结果（dict 格式）进行校验：
1. 完整性：code/kline_type/signals 字段存在
2. 格式：signals 为 list，每个元素必备字段齐全
3. 逻辑：direction 合法、trigger_price > 0
4. 时效性：time_key 非空

边界：只校验"信号数据结构是否合理"，不校验信号策略正确性。
"""
from __future__ import annotations

from typing import Any

from data_infrastructure.quality.engine import QualityIssue, QualityLevel

# 合法的信号方向
_VALID_DIRECTIONS = {"long", "short", "buy", "sell"}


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


SIGNAL_VALIDATORS = [
    validate_completeness,
    validate_format,
    validate_logic,
    validate_timeliness,
]
