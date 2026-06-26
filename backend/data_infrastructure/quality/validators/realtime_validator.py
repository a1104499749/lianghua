"""实时行情数据质量校验器。

针对实时行情数据（dict 格式，对应 RealtimeTick 或 get_latest_quote 返回）进行校验：
1. 完整性：code/price 字段存在
2. 格式：price/timestamp 数值类型
3. 逻辑：price > 0、volume >= 0
4. 时效性：timestamp 不超过当前时间太多（防 stale data）
5. 异常值：价格跳变异常（与昨收偏差过大）

边界：只校验"行情数据结构是否合理"，不校验行情来源正确性。
"""
from __future__ import annotations

import logging
import time
from typing import Any

from data_infrastructure.quality.engine import QualityIssue, QualityLevel

logger = logging.getLogger(__name__)

# 时间戳偏移阈值（秒）：超过此值视为 stale data
_STALE_THRESHOLD_SECONDS = 300  # 5 分钟

# 价格跳变异常阈值：与昨收偏差 > 此值视为异常（覆盖涨跌停 ±10%/±20%/±30%）
_PRICE_JUMP_THRESHOLD = 0.30


def validate_completeness(data: Any, asset_id: str) -> list[QualityIssue]:
    """第一层：完整性校验。"""
    issues: list[QualityIssue] = []

    if data is None:
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message="实时行情数据为空",
            )
        )
        return issues

    if not isinstance(data, dict):
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message=f"实时行情应为 dict，实际为 {type(data).__name__}",
            )
        )
        return issues

    # code 字段必备
    if "code" not in data:
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message="缺失 code 字段",
            )
        )

    # 价格字段：优先 price，其次 last_price
    has_price = "price" in data or "last_price" in data
    if not has_price:
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message="缺失 price/last_price 字段",
            )
        )

    return issues


def validate_format(data: Any, asset_id: str) -> list[QualityIssue]:
    """第二层：格式校验（数值类型）。"""
    issues: list[QualityIssue] = []
    if not isinstance(data, dict):
        return issues

    # 价格字段
    for price_field in ("price", "last_price", "open_price", "high_price", "low_price"):
        val = data.get(price_field)
        if val is not None and not isinstance(val, (int, float)):
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="格式",
                    message=f"{price_field} 非数值: {val} ({type(val).__name__})",
                    column=price_field,
                )
            )

    # volume/turnover
    for num_field in ("volume", "turnover"):
        val = data.get(num_field)
        if val is not None and not isinstance(val, (int, float)):
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="格式",
                    message=f"{num_field} 非数值: {val} ({type(val).__name__})",
                    column=num_field,
                )
            )

    # timestamp_ms
    ts = data.get("timestamp_ms")
    if ts is not None and not isinstance(ts, int):
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="格式",
                message=f"timestamp_ms 非整数: {ts} ({type(ts).__name__})",
                column="timestamp_ms",
            )
        )

    return issues


def validate_logic(data: Any, asset_id: str) -> list[QualityIssue]:
    """第三层：逻辑校验（数值合理性）。"""
    issues: list[QualityIssue] = []
    if not isinstance(data, dict):
        return issues

    # 价格必须为正
    for price_field in ("price", "last_price"):
        val = data.get(price_field)
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            if val <= 0:
                issues.append(
                    QualityIssue(
                        level=QualityLevel.ERROR,
                        category="逻辑",
                        message=f"{price_field} 非正数: {val}",
                        column=price_field,
                    )
                )
            break  # 只校验存在的第一个价格字段

    # OHLC 关系：high >= max(open, low, price) >= low
    open_p = data.get("open_price")
    high_p = data.get("high_price")
    low_p = data.get("low_price")
    last_p = data.get("price") or data.get("last_price")

    if all(isinstance(v, (int, float)) and not isinstance(v, bool)
           for v in (open_p, high_p, low_p, last_p) if v is not None):
        if high_p is not None and low_p is not None and high_p < low_p:
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="逻辑",
                    message=f"high_price < low_price: {high_p} < {low_p}",
                )
            )

    # volume 非负
    vol = data.get("volume")
    if isinstance(vol, (int, float)) and not isinstance(vol, bool):
        if vol < 0:
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="逻辑",
                    message=f"volume 负数: {vol}",
                    column="volume",
                )
            )

    return issues


def validate_timeliness(data: Any, asset_id: str) -> list[QualityIssue]:
    """第四层：时效性校验（防 stale data）。"""
    issues: list[QualityIssue] = []
    if not isinstance(data, dict):
        return issues

    ts_ms = data.get("timestamp_ms")
    if not isinstance(ts_ms, int) or isinstance(ts_ms, bool):
        return issues

    now_ms = int(time.time() * 1000)
    age_seconds = (now_ms - ts_ms) / 1000.0

    # 未来时间戳（时钟漂移容忍 10s）
    if age_seconds < -10:
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="时效性",
                message=f"timestamp_ms 未来时间: 偏移 {-age_seconds:.1f}s",
                column="timestamp_ms",
            )
        )
    elif age_seconds > _STALE_THRESHOLD_SECONDS:
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="时效性",
                message=f"行情数据过期: {age_seconds:.1f}s 前（阈值 {_STALE_THRESHOLD_SECONDS}s）",
                column="timestamp_ms",
            )
        )

    return issues


def validate_outliers(data: Any, asset_id: str) -> list[QualityIssue]:
    """第五层：异常值检测（价格跳变异常）。

    与昨收（prev_close）对比，偏差 > 30% 视为异常：
    - 覆盖 A 股主板 ±10%、创业板/科创板 ±20%、北交所 ±30% 涨跌停
    - 超 30% 通常为除权除息 / 数据源错误 / 停牌恢复异常

    缺少 prev_close 时跳过检测。仅标记告警，不修改价格。
    """
    issues: list[QualityIssue] = []
    if not isinstance(data, dict):
        return issues

    price = data.get("price")
    if price is None:
        price = data.get("last_price")
    prev_close = data.get("prev_close")

    if (
        not isinstance(price, (int, float))
        or isinstance(price, bool)
        or not isinstance(prev_close, (int, float))
        or isinstance(prev_close, bool)
    ):
        return issues

    if price <= 0 or prev_close <= 0:
        # 非正数已由 validate_logic 处理
        return issues

    change = abs(price - prev_close) / prev_close
    if change > _PRICE_JUMP_THRESHOLD:
        logger.warning(
            "[quality.realtime] %s 价格跳变异常: price=%.4f, prev_close=%.4f, 偏差 %.2f%%",
            asset_id, price, prev_close, change * 100,
        )
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="异常值",
                message=(
                    "价格跳变异常: 偏差 %.2f%%（> %.0f%%），疑似除权/数据错误，已标记告警"
                    % (change * 100, _PRICE_JUMP_THRESHOLD * 100)
                ),
                column="price",
            )
        )
    return issues


REALTIME_VALIDATORS = [
    validate_completeness,
    validate_format,
    validate_logic,
    validate_timeliness,
    validate_outliers,
]
