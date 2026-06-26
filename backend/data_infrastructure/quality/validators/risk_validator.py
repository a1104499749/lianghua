"""风控数据质量校验器。

针对风控评估结果（dict 格式）进行校验，支持 3 种数据形态：
1. metrics — 风险指标（Sharpe/Sortino/Calmar/MaxDD/Volatility/TotalReturn）
2. concentration — 集中度检查结果（breach/reason/exposures）
3. drawdown — 回撤检查结果（breach/reason/max_drawdown）

校验层：
1. 完整性：必备字段存在
2. 格式：数值字段类型正确
3. 逻辑：max_drawdown ∈ [0,1]（或 abs 值）、Sharpe 合理范围、比率在合理区间
4. 异常值：volatility 极端高、单一类别极端集中、极端回撤深度

边界：只校验"数据结构是否合理"，不校验风控算法正确性。
"""
from __future__ import annotations

import logging
from typing import Any

from data_infrastructure.quality.engine import QualityIssue, QualityLevel

logger = logging.getLogger(__name__)


# metrics 结果必备字段
_METRICS_REQUIRED_KEYS = {
    "sharpe_ratio", "sortino_ratio", "max_drawdown",
    "calmar_ratio", "volatility", "total_return",
}

# concentration / drawdown 结果必备字段
_CHECK_RESULT_REQUIRED_KEYS = {"breach", "reason"}

# Sharpe/Sortino/Calmar 合理范围（绝对值上限，极端值视为异常）
_RATIO_BOUND = 10.0

# volatility 极端高阈值（年化 > 100% 视为异常）
_VOLATILITY_EXTREME = 1.0
# 单一类别极端集中阈值（exposure 单值 > 50%）
_SINGLE_EXPOSURE_EXTREME = 0.50
# 极端回撤深度阈值（abs(max_drawdown) > 70%）
_EXTREME_DRAWDOWN = 0.70


class RiskCompletenessValidator:
    """第一层：完整性校验（检查必要字段存在）。"""

    def __call__(self, data: Any, asset_id: str) -> list[QualityIssue]:
        issues: list[QualityIssue] = []

        if data is None:
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="完整性",
                    message="风控数据为空",
                )
            )
            return issues

        if not isinstance(data, dict):
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="完整性",
                    message=f"风控数据应为 dict，实际为 {type(data).__name__}",
                )
            )
            return issues

        if len(data) == 0:
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="完整性",
                    message="风控数据 dict 为空",
                )
            )
            return issues

        # 根据数据形态判断必备字段
        if "sharpe_ratio" in data or "volatility" in data:
            # metrics 形态
            missing = _METRICS_REQUIRED_KEYS - set(data.keys())
            if missing:
                issues.append(
                    QualityIssue(
                        level=QualityLevel.ERROR,
                        category="完整性",
                        message=f"metrics 缺失字段: {missing}",
                    )
                )
        elif "breach" in data:
            # concentration / drawdown 形态
            missing = _CHECK_RESULT_REQUIRED_KEYS - set(data.keys())
            if missing:
                issues.append(
                    QualityIssue(
                        level=QualityLevel.ERROR,
                        category="完整性",
                        message=f"检查结果缺失字段: {missing}",
                    )
                )
            # drawdown 应有 max_drawdown 字段
            if "max_drawdown" not in data and "drawdown" in asset_id:
                issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="完整性",
                        message="drawdown 结果缺少 max_drawdown 字段",
                    )
                )
            # concentration 应有 exposures 字段
            if "exposures" not in data and "concentration" in asset_id:
                issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="完整性",
                        message="concentration 结果缺少 exposures 字段",
                    )
                )
        else:
            # 未知形态，至少应有基础结构
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="完整性",
                    message="风控数据形态未知，无法判断必备字段",
                )
            )

        return issues


class RiskFormatValidator:
    """第二层：格式校验（数值范围合理）。"""

    def __call__(self, data: Any, asset_id: str) -> list[QualityIssue]:
        issues: list[QualityIssue] = []

        if not isinstance(data, dict):
            return issues

        # 数值字段校验（metrics 形态）
        numeric_fields = (
            "sharpe_ratio", "sortino_ratio", "max_drawdown",
            "calmar_ratio", "volatility", "total_return",
        )
        for field_name in numeric_fields:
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
            if not isinstance(val, (int, float)):
                issues.append(
                    QualityIssue(
                        level=QualityLevel.ERROR,
                        category="格式",
                        message=f"{field_name} 类型错误: 期望 number, 实际 {type(val).__name__}",
                        column=field_name,
                    )
                )

        # breach 应为 bool
        breach = data.get("breach")
        if breach is not None and not isinstance(breach, bool):
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="格式",
                    message=f"breach 应为 bool，实际为 {type(breach).__name__}",
                    column="breach",
                )
            )

        # reason 应为 str
        reason = data.get("reason")
        if reason is not None and not isinstance(reason, str):
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="格式",
                    message=f"reason 应为 str，实际为 {type(reason).__name__}",
                    column="reason",
                )
            )

        # exposures 应为 dict
        exposures = data.get("exposures")
        if exposures is not None and not isinstance(exposures, dict):
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="格式",
                    message=f"exposures 应为 dict，实际为 {type(exposures).__name__}",
                    column="exposures",
                )
            )

        return issues


class RiskLogicValidator:
    """第三层：逻辑校验（回撤在 0-1 之间，夏普比率合理范围）。"""

    def __call__(self, data: Any, asset_id: str) -> list[QualityIssue]:
        issues: list[QualityIssue] = []

        if not isinstance(data, dict):
            return issues

        # max_drawdown 校验：
        # - metrics 形态返回负值（如 -0.15 表示 15% 回撤），abs 应在 [0, 1]
        # - drawdown check 返回正值（controller.last_max_drawdown = abs），应在 [0, 1]
        mdd = data.get("max_drawdown")
        if isinstance(mdd, (int, float)) and not isinstance(mdd, bool):
            abs_mdd = abs(mdd)
            if abs_mdd > 1:
                issues.append(
                    QualityIssue(
                        level=QualityLevel.ERROR,
                        category="逻辑",
                        message=f"max_drawdown 绝对值超出 [0,1] 范围: {mdd}",
                        column="max_drawdown",
                    )
                )
            elif abs_mdd > 0.5:
                # 回撤超过 50% 视为警告
                issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="逻辑",
                        message=f"max_drawdown 绝对值较大: {abs_mdd:.2%}（>50%）",
                        column="max_drawdown",
                    )
                )

        # volatility 应为非负
        vol = data.get("volatility")
        if isinstance(vol, (int, float)) and not isinstance(vol, bool):
            if vol < 0:
                issues.append(
                    QualityIssue(
                        level=QualityLevel.ERROR,
                        category="逻辑",
                        message=f"volatility 为负数: {vol}",
                        column="volatility",
                    )
                )

        # Sharpe / Sortino / Calmar 合理范围（绝对值 > 10 视为极端异常）
        for ratio_field in ("sharpe_ratio", "sortino_ratio", "calmar_ratio"):
            val = data.get(ratio_field)
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                if abs(val) > _RATIO_BOUND:
                    issues.append(
                        QualityIssue(
                            level=QualityLevel.WARNING,
                            category="异常值",
                            message=f"{ratio_field} 极端值: {val:.4f}（绝对值 > {_RATIO_BOUND}）",
                            column=ratio_field,
                        )
                    )

        # total_return 合理范围（超过 ±100% 即 ±1.0 视为警告，不报错）
        tr = data.get("total_return")
        if isinstance(tr, (int, float)) and not isinstance(tr, bool):
            if abs(tr) > 5:
                issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="异常值",
                        message=f"total_return 极端值: {tr:.4f}（绝对值 > 500%）",
                        column="total_return",
                    )
                )

        # exposures 占比之和应 ≈ 1.0（容差 5%）
        exposures = data.get("exposures")
        if isinstance(exposures, dict) and len(exposures) > 0:
            total_exposure = sum(
                v for v in exposures.values()
                if isinstance(v, (int, float)) and not isinstance(v, bool)
            )
            if total_exposure > 0 and abs(total_exposure - 1.0) > 0.05:
                issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="逻辑",
                        message=f"exposures 占比之和={total_exposure:.4f}，偏离 1.0 超过 5%",
                        column="exposures",
                    )
                )

        return issues


class RiskOutlierValidator:
    """第四层：异常值检测（volatility 极端高 + 单一类别极端集中 + 极端回撤深度）。

    与 RiskLogicValidator 的差异：
    - LogicValidator 关注"是否合法"（mdd ∈ [0,1]、volatility >= 0）
    - OutlierValidator 关注"是否极端异常"（volatility > 100%、单类 > 50%）

    所有异常仅标记告警，不修改风控结果。
    """

    def __call__(self, data: Any, asset_id: str) -> list[QualityIssue]:
        issues: list[QualityIssue] = []

        if not isinstance(data, dict):
            return issues

        # volatility 极端高（年化 > 100%）
        vol = data.get("volatility")
        if isinstance(vol, (int, float)) and not isinstance(vol, bool):
            if vol > _VOLATILITY_EXTREME:
                logger.warning(
                    "[quality.risk] %s volatility 极端高: %.4f（> %.2f）",
                    asset_id, vol, _VOLATILITY_EXTREME,
                )
                issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="异常值",
                        message=(
                            "volatility 极端高: %.4f（> %.0f%%），标记告警"
                            % (vol, _VOLATILITY_EXTREME * 100)
                        ),
                        column="volatility",
                    )
                )

        # 极端回撤深度（abs(mdd) > 70%）
        mdd = data.get("max_drawdown")
        if isinstance(mdd, (int, float)) and not isinstance(mdd, bool):
            abs_mdd = abs(mdd)
            if abs_mdd > _EXTREME_DRAWDOWN:
                logger.warning(
                    "[quality.risk] %s 极端回撤深度: %.4f（> %.2f）",
                    asset_id, abs_mdd, _EXTREME_DRAWDOWN,
                )
                issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="异常值",
                        message=(
                            "极端回撤深度: %.2f%%（> %.0f%%），标记告警"
                            % (abs_mdd * 100, _EXTREME_DRAWDOWN * 100)
                        ),
                        column="max_drawdown",
                    )
                )

        # 单一类别极端集中（exposure 单值 > 50%）
        exposures = data.get("exposures")
        if isinstance(exposures, dict) and len(exposures) > 0:
            extreme_exposures = [
                (k, v) for k, v in exposures.items()
                if isinstance(v, (int, float))
                and not isinstance(v, bool)
                and v > _SINGLE_EXPOSURE_EXTREME
            ]
            if extreme_exposures:
                sample = [(k, v) for k, v in extreme_exposures[:3]]
                logger.warning(
                    "[quality.risk] %s 单一类别极端集中: %s",
                    asset_id, sample,
                )
                issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="异常值",
                        message=(
                            "检测到 %d 个类别 exposure 占比 > %.0f%%（极端集中），已标记告警"
                            % (len(extreme_exposures), _SINGLE_EXPOSURE_EXTREME * 100)
                        ),
                        column="exposures",
                    )
                )

        return issues


def register_risk_validators(quality_engine: Any) -> None:
    """注册风控数据校验器到质量引擎。

    Args:
        quality_engine: QualityEngine 实例
    """
    quality_engine.register_validator("risk", RiskCompletenessValidator())
    quality_engine.register_validator("risk", RiskFormatValidator())
    quality_engine.register_validator("risk", RiskLogicValidator())
    quality_engine.register_validator("risk", RiskOutlierValidator())
