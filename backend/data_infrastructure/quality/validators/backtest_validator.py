"""回测结果数据质量校验器。

针对回测结果（dict 格式，对应 BacktestResponse）进行校验：
1. 完整性：strategy/code/total_return/sharpe/max_drawdown 字段存在
2. 格式：数值字段类型正确
3. 逻辑：max_drawdown <= 0、total_trades >= 0、win_rate ∈ [0,1]
4. 净值曲线：pnl_report 不为空、metrics 完整
5. 异常值：total_return 极端高、净值曲线异常跳跃

边界：只校验"回测结果结构是否合理"，不校验策略正确性。
"""
from __future__ import annotations

import logging
from typing import Any

from data_infrastructure.quality.engine import QualityIssue, QualityLevel

logger = logging.getLogger(__name__)

# total_return 极端值阈值（绝对值 > 500% 视为异常）
_TOTAL_RETURN_EXTREME = 5.0
# 净值曲线相邻跳跃阈值（单日 > 20% 视为异常跳跃）
_EQUITY_JUMP_THRESHOLD = 0.20
# 净值曲线检测最小长度
_MIN_CURVE_LENGTH = 5


def validate_completeness(data: Any, asset_id: str) -> list[QualityIssue]:
    """第一层：完整性校验。"""
    issues: list[QualityIssue] = []

    if data is None:
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message="回测结果为空",
            )
        )
        return issues

    if not isinstance(data, dict):
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message=f"回测结果应为 dict，实际为 {type(data).__name__}",
            )
        )
        return issues

    required_keys = {"strategy", "code", "total_return", "sharpe", "max_drawdown"}
    missing = required_keys - set(data.keys())
    if missing:
        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message=f"缺失字段: {missing}",
            )
        )

    # pnl_report 与 metrics 应存在
    if "pnl_report" not in data:
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="完整性",
                message="缺失 pnl_report 字段",
            )
        )
    if "metrics" not in data:
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="完整性",
                message="缺失 metrics 字段",
            )
        )

    return issues


def validate_format(data: Any, asset_id: str) -> list[QualityIssue]:
    """第二层：格式校验（数值字段类型）。"""
    issues: list[QualityIssue] = []
    if not isinstance(data, dict):
        return issues

    # 字段名 -> (允许的类型, 是否整数型)
    numeric_fields: dict[str, tuple[tuple[type, ...], bool]] = {
        "total_return": ((int, float), False),
        "sharpe": ((int, float), False),
        "max_drawdown": ((int, float), False),
        "win_rate": ((int, float), False),
        "total_trades": ((int,), True),
    }

    for field_name, (allowed_types, is_int_only) in numeric_fields.items():
        val = data.get(field_name)
        if val is None:
            continue
        # bool 是 int 子类，需排除
        if isinstance(val, bool):
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="格式",
                    message=f"{field_name} 应为数值，实际为 bool",
                    column=field_name,
                )
            )
            continue
        if not isinstance(val, allowed_types):
            expected_str = "int" if is_int_only else "number"
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="格式",
                    message=f"{field_name} 类型错误: 期望 {expected_str}, 实际 {type(val).__name__}",
                    column=field_name,
                )
            )

    # strategy/code 应为 str
    for str_field in ("strategy", "code", "kline_type", "execution_mode"):
        val = data.get(str_field)
        if val is not None and not isinstance(val, str):
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="格式",
                    message=f"{str_field} 应为 str，实际为 {type(val).__name__}",
                    column=str_field,
                )
            )

    return issues


def validate_logic(data: Any, asset_id: str) -> list[QualityIssue]:
    """第三层：逻辑校验（数值合理性）。"""
    issues: list[QualityIssue] = []
    if not isinstance(data, dict):
        return issues

    # max_drawdown 应 <= 0（回撤为负值）
    mdd = data.get("max_drawdown")
    if isinstance(mdd, (int, float)) and not isinstance(mdd, bool):
        if mdd > 0:
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="逻辑",
                    message=f"max_drawdown 应为非正数，实际为 {mdd}",
                    column="max_drawdown",
                )
            )

    # total_trades 应 >= 0
    trades = data.get("total_trades")
    if isinstance(trades, int) and not isinstance(trades, bool):
        if trades < 0:
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="逻辑",
                    message=f"total_trades 负数: {trades}",
                    column="total_trades",
                )
            )

    # win_rate 应 ∈ [0, 1]
    wr = data.get("win_rate")
    if isinstance(wr, (int, float)) and not isinstance(wr, bool):
        if wr < 0 or wr > 1:
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="逻辑",
                    message=f"win_rate 超出 [0,1] 范围: {wr}",
                    column="win_rate",
                )
            )

    # sharpe 合理范围（-10, 10），极端值视为异常
    sharpe = data.get("sharpe")
    if isinstance(sharpe, (int, float)) and not isinstance(sharpe, bool):
        if abs(sharpe) > 10:
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="异常值",
                    message=f"sharpe 极端值: {sharpe}（绝对值 > 10）",
                    column="sharpe",
                )
            )

    return issues


def validate_pnl_report(data: Any, asset_id: str) -> list[QualityIssue]:
    """第四层：净值曲线/PnL 报告校验。"""
    issues: list[QualityIssue] = []
    if not isinstance(data, dict):
        return issues

    pnl = data.get("pnl_report")
    if pnl is None:
        return issues

    if not isinstance(pnl, dict):
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="格式",
                message=f"pnl_report 应为 dict，实际为 {type(pnl).__name__}",
                column="pnl_report",
            )
        )
        return issues

    if len(pnl) == 0:
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="完整性",
                message="pnl_report 为空 dict",
                column="pnl_report",
            )
        )

    # metrics dict 应非空
    metrics = data.get("metrics")
    if isinstance(metrics, dict) and len(metrics) == 0:
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="完整性",
                message="metrics 为空 dict",
                column="metrics",
            )
        )

    return issues


def validate_outliers(data: Any, asset_id: str) -> list[QualityIssue]:
    """第五层：异常值检测（total_return 极端高 + 净值曲线异常跳跃）。

    1. total_return 极端值：绝对值 > 500% 视为异常（可能数据错误或杠杆过高）
    2. 净值曲线异常跳跃：pnl_report.equity_curve / curve 中相邻跳跃 > 20%
       （可能数据缺口或滑点异常）

    所有异常仅标记告警，不修改回测结果。
    """
    issues: list[QualityIssue] = []
    if not isinstance(data, dict):
        return issues

    # 1. total_return 极端值
    tr = data.get("total_return")
    if isinstance(tr, (int, float)) and not isinstance(tr, bool):
        if abs(tr) > _TOTAL_RETURN_EXTREME:
            logger.warning(
                "[quality.backtest] %s total_return 极端值: %.4f（> %.1f）",
                asset_id, tr, _TOTAL_RETURN_EXTREME,
            )
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="异常值",
                    message=(
                        "total_return 极端值: %.4f（绝对值 > %.0f%%），可能数据错误或杠杆过高，已标记告警"
                        % (tr, _TOTAL_RETURN_EXTREME * 100)
                    ),
                    column="total_return",
                )
            )

    # 2. 净值曲线异常跳跃
    issues.extend(_detect_equity_curve_jumps(data, asset_id))
    return issues


def _detect_equity_curve_jumps(data: dict, asset_id: str) -> list[QualityIssue]:
    """检测净值曲线相邻跳跃异常。

    支持 pnl_report 下的 equity_curve / curve / nav 字段（list of float）。
    """
    issues: list[QualityIssue] = []
    pnl = data.get("pnl_report")
    if not isinstance(pnl, dict):
        return issues

    curve: Any = None
    for field_name in ("equity_curve", "curve", "nav", "net_values"):
        candidate = pnl.get(field_name)
        if isinstance(candidate, list):
            curve = candidate
            break

    if not isinstance(curve, list) or len(curve) < _MIN_CURVE_LENGTH:
        return issues

    # 转为 float，过滤非数值
    numeric_curve: list[float] = []
    for v in curve:
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            numeric_curve.append(float(v))
    if len(numeric_curve) < _MIN_CURVE_LENGTH:
        return issues

    # 检测相邻跳跃 > 阈值
    jumps: list[int] = []
    for i in range(1, len(numeric_curve)):
        prev = numeric_curve[i - 1]
        curr = numeric_curve[i]
        if prev <= 0:
            continue
        change = abs(curr - prev) / prev
        if change > _EQUITY_JUMP_THRESHOLD:
            jumps.append(i)

    if jumps:
        sample = jumps[:5]
        logger.warning(
            "[quality.backtest] %s 净值曲线检测到 %d 个异常跳跃（> %.0f%%），位置: %s",
            asset_id, len(jumps), _EQUITY_JUMP_THRESHOLD * 100, sample,
        )
        issues.append(
            QualityIssue(
                level=QualityLevel.WARNING,
                category="异常值",
                message=(
                    "净值曲线检测到 %d 个异常跳跃（相邻变化 > %.0f%%），可能数据缺口或滑点异常，已标记告警"
                    % (len(jumps), _EQUITY_JUMP_THRESHOLD * 100)
                ),
                column="pnl_report",
            )
        )
    return issues


BACKTEST_VALIDATORS = [
    validate_completeness,
    validate_format,
    validate_logic,
    validate_pnl_report,
    validate_outliers,
]
