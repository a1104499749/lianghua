"""交易/持仓数据质量校验器。

针对组合数据（list of dict 或 dict）进行校验，支持 4 种数据形态：
1. positions — 持仓列表（list of dict）
2. status — 组合状态（dict）
3. orders — 订单列表（list of dict）
4. trades — 成交列表（list of dict）

校验层：
1. 完整性：必备字段存在
2. 格式：字段类型正确
3. 逻辑：shares >= 0、price > 0、金额一致性
4. 异常值：单一标的重仓、持仓/订单数量异常

边界：只校验"数据结构是否合理"，不校验业务规则（如撮合正确性）。
"""
from __future__ import annotations

import logging
from typing import Any

from data_infrastructure.quality.engine import QualityIssue, QualityLevel

logger = logging.getLogger(__name__)

# 持仓/订单数量异常阈值：超过此值视为数据量异常（可能数据源错误）
_RECORD_COUNT_THRESHOLD = 50
# 单一标的重仓阈值：单只持仓市值占总市值比例 > 此值视为重仓
_CONCENTRATION_THRESHOLD = 0.30
# 重仓检测的最小持仓数：持仓数 < 此值时不做重仓检测（单只持仓是合法状态）
_MIN_POSITIONS_FOR_CONCENTRATION = 3


def _is_list_of_dict(data: Any) -> bool:
    return isinstance(data, list)


def validate_completeness(data: Any, asset_id: str) -> list[QualityIssue]:
    """第一层：完整性校验。"""
    issues: list[QualityIssue] = []

    if data is None:
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message="组合数据为空",
            )
        )
        return issues

    # list 形态（positions/orders/trades）
    if isinstance(data, list):
        if len(data) == 0:
            # 空列表视为 WARNING（可能 legitimately 无持仓）
            issues.append(
                QualityIssue(
                    level=QualityLevel.INFO,
                    category="完整性",
                    message="组合数据列表为空",
                )
            )
        return issues

    # dict 形态（status 或单条记录）
    if isinstance(data, dict):
        if len(data) == 0:
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="完整性",
                    message="组合数据 dict 为空",
                )
            )
        return issues

    issues.append(
        QualityIssue(
            level=QualityLevel.ERROR,
            category="完整性",
            message=f"组合数据类型非法: {type(data).__name__}",
        )
    )
    return issues


def validate_format(data: Any, asset_id: str) -> list[QualityIssue]:
    """第二层：格式校验（字段类型）。"""
    issues: list[QualityIssue] = []

    # 判断数据形态
    if _is_list_of_dict(data):
        records = data
    elif isinstance(data, dict):
        records = [data]
    else:
        return issues

    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="格式",
                    message=f"records[{idx}] 非 dict: {type(rec).__name__}",
                    row_index=idx,
                )
            )
            continue

        # code 字段（持仓/订单/成交都有）
        code = rec.get("code")
        if code is not None and not isinstance(code, str):
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="格式",
                    message=f"records[{idx}] code 非 str: {type(code).__name__}",
                    row_index=idx,
                    column="code",
                )
            )

        # shares 字段（持仓/订单/成交）
        shares = rec.get("shares")
        if shares is not None:
            if not isinstance(shares, (int, float)):
                issues.append(
                    QualityIssue(
                        level=QualityLevel.ERROR,
                        category="格式",
                        message=f"records[{idx}] shares 非数值: {shares}",
                        row_index=idx,
                        column="shares",
                    )
                )

        # price 类字段
        for price_field in ("entry_price", "current_price", "price", "avg_filled_price"):
            val = rec.get(price_field)
            if val is not None and not isinstance(val, (int, float)):
                issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="格式",
                        message=f"records[{idx}] {price_field} 非数值: {val}",
                        row_index=idx,
                        column=price_field,
                    )
                )

    return issues


def validate_logic(data: Any, asset_id: str) -> list[QualityIssue]:
    """第三层：逻辑校验（数值合理性 + 金额一致性）。"""
    issues: list[QualityIssue] = []

    if _is_list_of_dict(data):
        records = data
    elif isinstance(data, dict):
        records = [data]
    else:
        return issues

    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            continue

        # shares 非负（持仓可为 0，订单/成交必须 > 0）
        shares = rec.get("shares")
        if isinstance(shares, (int, float)) and shares < 0:
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="逻辑",
                    message=f"records[{idx}] shares 负数: {shares}",
                    row_index=idx,
                    column="shares",
                )
            )

        # 价格类字段必须为正
        for price_field in ("entry_price", "current_price", "price", "avg_filled_price"):
            val = rec.get(price_field)
            if isinstance(val, (int, float)) and val <= 0:
                # current_price 可能为 0（停牌），降级为 WARNING
                level = QualityLevel.WARNING if price_field == "current_price" else QualityLevel.ERROR
                issues.append(
                    QualityIssue(
                        level=level,
                        category="逻辑",
                        message=f"records[{idx}] {price_field} 非正数: {val}",
                        row_index=idx,
                        column=price_field,
                    )
                )

        # 金额一致性：market_value ≈ shares * current_price（容差 1%）
        shares_val = rec.get("shares")
        price_val = rec.get("current_price")
        mv = rec.get("market_value")
        if (
            isinstance(shares_val, (int, float))
            and isinstance(price_val, (int, float))
            and isinstance(mv, (int, float))
            and shares_val > 0
            and price_val > 0
        ):
            expected_mv = shares_val * price_val
            if expected_mv > 0 and abs(mv - expected_mv) / expected_mv > 0.01:
                issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="逻辑",
                        message=f"records[{idx}] market_value={mv} 与 shares*price={expected_mv:.2f} 偏差 > 1%",
                        row_index=idx,
                        column="market_value",
                    )
                )

    return issues


def validate_outliers(data: Any, asset_id: str) -> list[QualityIssue]:
    """第四层：异常值检测（重仓 + 数量异常）。

    1. 持仓/订单/成交数量异常：记录数 > 阈值 → 告警（可能数据源错误或批量导入）
    2. 单一标的重仓：单只持仓市值占总市值 > 30%（且持仓数 >= 3）→ 告警（集中度风险）

    仅标记告警，不修改持仓。
    """
    issues: list[QualityIssue] = []

    if _is_list_of_dict(data):
        records = data
    elif isinstance(data, dict):
        records = [data]
    else:
        return issues

    # 1. 数量异常
    if len(records) > _RECORD_COUNT_THRESHOLD:
        logger.info(
            "[quality.portfolio] %s 记录数量异常: %d（阈值 %d）",
            asset_id, len(records), _RECORD_COUNT_THRESHOLD,
        )
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="异常值",
                message=(
                    "记录数量异常: %d（> %d 阈值），可能数据源错误，已标记"
                    % (len(records), _RECORD_COUNT_THRESHOLD)
                ),
            )
        )

    # 2. 单一标的重仓检测（仅对含 market_value 的记录有意义）
    if len(records) < _MIN_POSITIONS_FOR_CONCENTRATION:
        return issues

    holdings: list[tuple[str, float]] = []
    for rec in records:
        if not isinstance(rec, dict):
            continue
        code = rec.get("code")
        mv = rec.get("market_value")
        if (
            isinstance(code, str)
            and isinstance(mv, (int, float))
            and not isinstance(mv, bool)
            and mv > 0
        ):
            holdings.append((code, float(mv)))

    if len(holdings) < _MIN_POSITIONS_FOR_CONCENTRATION:
        return issues

    total_mv = sum(mv for _, mv in holdings)
    if total_mv <= 0:
        return issues

    # 找出占比超阈值的标的
    concentrated = [
        (code, mv, mv / total_mv)
        for code, mv in holdings
        if mv / total_mv > _CONCENTRATION_THRESHOLD
    ]
    if concentrated:
        sample = [(code, ratio) for code, _, ratio in concentrated[:3]]
        logger.warning(
            "[quality.portfolio] %s 检测到 %d 个重仓标的（占比 > %.0f%%），示例: %s",
            asset_id, len(concentrated), _CONCENTRATION_THRESHOLD * 100, sample,
        )
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="异常值",
                message=(
                    "检测到 %d 个重仓标的（市值占比 > %.0f%%），集中度风险，已标记告警"
                    % (len(concentrated), _CONCENTRATION_THRESHOLD * 100)
                ),
                column="market_value",
            )
        )

    return issues


PORTFOLIO_VALIDATORS = [
    validate_completeness,
    validate_format,
    validate_logic,
    validate_outliers,
]
