"""
因子质量校验器（Phase 3b — FactorValidator）

对因子数据进行多维度质量校验：
1. NaN/Inf 检查
2. 范围检查（因子值在合理范围内）
3. 分布检查（标准差、偏度）
4. 与 K 线长度一致性检查
5. 时序连续性检查

校验器输入：
    - factor_data: 因子数据（pd.Series 或 list[float]）
    - factor_name: 因子名称
    - reference_length: 参考长度（K 线长度，用于一致性检查）

校验器输出：
    - QualityResult: 包含 passed、score、issues 等
"""
from __future__ import annotations

import hashlib
import math
from typing import Any, List, Optional, Tuple

from data_infrastructure.quality.engine import QualityIssue, QualityResult
from data_infrastructure.quality.validators.base import BaseValidator

# ---- 常量定义 ----

# 评分权重（满分 100）
SCORE_WEIGHTS: dict[str, float] = {
    "nan_inf": 30.0,       # NaN/Inf 检查（最关键）
    "range": 20.0,          # 范围检查
    "distribution": 20.0,   # 分布检查
    "length_consistency": 20.0,  # 长度一致性
    "continuity": 10.0,     # 时序连续性
}

# 默认因子值范围（标准化因子通常在 -3 ~ 3 之间）
DEFAULT_FACTOR_MIN = -10.0
DEFAULT_FACTOR_MAX = 10.0

# 标准差阈值（因子值应该有一定的波动，否则无意义）
MIN_STD_DEV = 0.001

# 最大 NaN 比例（警告阈值）
WARN_NAN_RATIO = 0.1  # 10%
ERROR_NAN_RATIO = 0.3  # 30%

# 最大连续 NaN 长度（警告）
MAX_CONSECUTIVE_NAN = 5


def _is_number(val: Any) -> bool:
    """判断值是否为有效数字（排除 NaN/Inf/bool/None）。"""
    return BaseValidator._is_number(val)


def _to_float_list(data: Any) -> Tuple[List[Optional[float]], List[QualityIssue]]:
    """将输入数据转换为 float 列表

    支持的输入格式：
    - pd.Series
    - list[float/int]
    - numpy array

    Returns:
        (values, issues) - 值列表（可能包含 None）和格式问题
    """
    issues: List[QualityIssue] = []
    values: List[Optional[float]] = []

    if data is None:
        issues.append(QualityIssue(
            level="error",
            category="format",
            message="因子数据为 None",
            fix_suggestion="请检查因子计算是否成功",
        ))
        return values, issues

    # pd.Series
    if hasattr(data, "tolist") and hasattr(data, "index"):
        try:
            raw_list = data.tolist()
        except Exception as e:
            issues.append(QualityIssue(
                level="error",
                category="format",
                message=f"无法转换因子数据: {e}",
                fix_suggestion="请检查因子数据格式",
            ))
            return values, issues
    elif isinstance(data, list):
        raw_list = data
    else:
        # 尝试迭代
        try:
            raw_list = list(data)
        except Exception:
            issues.append(QualityIssue(
                level="error",
                category="format",
                message=f"不支持的因子数据类型: {type(data).__name__}",
                fix_suggestion="请使用 pd.Series 或 list 格式的因子数据",
            ))
            return values, issues

    for i, val in enumerate(raw_list):
        if val is None:
            values.append(None)
            continue
        try:
            fval = float(val)
            if math.isnan(fval) or math.isinf(fval):
                values.append(None)  # NaN/Inf 视为缺失
            else:
                values.append(fval)
        except (TypeError, ValueError):
            values.append(None)
            issues.append(QualityIssue(
                level="warning",
                category="format",
                message=f"第 {i} 个因子值无法转换为数字: {val!r}",
                fix_suggestion="请检查因子计算逻辑",
            ))

    return values, issues


def _compute_std(values: List[float]) -> float:
    """计算标准差（总体标准差，容忍空值）。"""
    return BaseValidator._compute_std(values)


def _compute_skewness(values: List[float]) -> float:
    """计算偏度（Pearson 偏度系数）。"""
    n = len(values)
    if n < 3:
        return 0.0
    mean = sum(values) / n
    std = _compute_std(values)
    if std == 0:
        return 0.0
    skewness = sum((v - mean) ** 3 for v in values) / (n * std ** 3)
    return skewness


class FactorValidator(BaseValidator):
    """因子质量校验器

    对因子数据进行五层质量校验，并输出质量评分。
    评分低于 60 分则 passed=False，禁止下游计算。
    """

    name = "factor_validator"

    def __init__(
        self,
        factor_name: str = "",
        expected_min: float = DEFAULT_FACTOR_MIN,
        expected_max: float = DEFAULT_FACTOR_MAX,
        reference_length: Optional[int] = None,
    ) -> None:
        """初始化因子校验器

        Args:
            factor_name: 因子名称
            expected_min: 因子值合理范围最小值
            expected_max: 因子值合理范围最大值
            reference_length: 参考长度（K 线长度，用于一致性检查）
        """
        self.factor_name = factor_name
        self.expected_min = expected_min
        self.expected_max = expected_max
        self.reference_length = reference_length

    # ---- 主入口 ----

    def validate(self, data: Any) -> QualityResult:
        """执行完整的因子质量校验

        Args:
            data: 因子数据（pd.Series 或 list）

        Returns:
            QualityResult 校验结果
        """
        issues: List[QualityIssue] = []

        # 标准化数据
        values, format_issues = _to_float_list(data)
        issues.extend(format_issues)

        # 计算数据哈希
        data_hash = self._compute_hash(values)

        # 空数据直接返回
        if not values:
            issues.append(QualityIssue(
                level="error",
                category="completeness",
                message="因子数据为空",
                fix_suggestion="请检查因子计算是否成功",
            ))
            return QualityResult(
                passed=False,
                score=0.0,
                issues=issues,
                data_hash=data_hash,
            )

        # 有效数值（排除 NaN/Inf）
        valid_values = [v for v in values if v is not None]
        total_count = len(values)
        valid_count = len(valid_values)
        nan_count = total_count - valid_count

        # ---- 第一层：NaN/Inf 检查 ----
        nan_score, nan_issues = self._check_nan_inf(
            total_count, nan_count, values
        )
        issues.extend(nan_issues)

        # 如果有效数据太少，直接返回
        if valid_count == 0:
            issues.append(QualityIssue(
                level="error",
                category="completeness",
                message="因子数据全部为 NaN/Inf",
                fix_suggestion="请检查因子计算逻辑或输入数据质量",
            ))
            return QualityResult(
                passed=False,
                score=0.0,
                issues=issues,
                data_hash=data_hash,
            )

        # ---- 第二层：范围检查 ----
        range_score, range_issues = self._check_range(valid_values)
        issues.extend(range_issues)

        # ---- 第三层：分布检查 ----
        dist_score, dist_issues = self._check_distribution(valid_values)
        issues.extend(dist_issues)

        # ---- 第四层：长度一致性检查 ----
        length_score, length_issues = self._check_length_consistency(
            total_count
        )
        issues.extend(length_issues)

        # ---- 第五层：时序连续性检查 ----
        continuity_score, continuity_issues = self._check_continuity(values)
        issues.extend(continuity_issues)

        # ---- 质量评分 ----
        total_score = (
            nan_score
            + range_score
            + dist_score
            + length_score
            + continuity_score
        )
        total_score = round(total_score, 2)
        total_score = max(0.0, min(100.0, total_score))

        # 是否通过：无 error 级问题 且 得分 ≥ 60
        has_error = any(issue.level == "error" for issue in issues)
        passed = (not has_error) and (total_score >= 60.0)

        return QualityResult(
            passed=passed,
            score=total_score,
            issues=issues,
            data_hash=data_hash,
        )

    # ---- 第一层：NaN/Inf 检查 ----

    def _check_nan_inf(
        self,
        total_count: int,
        nan_count: int,
        values: List[Optional[float]],
    ) -> Tuple[float, List[QualityIssue]]:
        """NaN/Inf 检查

        Returns:
            (得分, 问题列表)
        """
        issues: List[QualityIssue] = []
        max_score = SCORE_WEIGHTS["nan_inf"]

        if total_count == 0:
            return 0.0, issues

        nan_ratio = nan_count / total_count

        if nan_ratio >= ERROR_NAN_RATIO:
            issues.append(QualityIssue(
                level="error",
                category="completeness",
                message=(
                    f"因子数据 NaN/Inf 比例过高: {nan_ratio*100:.1f}% "
                    f"({nan_count}/{total_count})"
                ),
                fix_suggestion="请检查因子计算逻辑，大量 NaN 可能导致下游计算异常",
            ))
            score = max_score * 0.2  # 严重扣分
        elif nan_ratio >= WARN_NAN_RATIO:
            issues.append(QualityIssue(
                level="warning",
                category="completeness",
                message=(
                    f"因子数据 NaN/Inf 比例较高: {nan_ratio*100:.1f}% "
                    f"({nan_count}/{total_count})"
                ),
                fix_suggestion="建议检查因子计算逻辑，考虑填充缺失值",
            ))
            score = max_score * 0.6  # 中度扣分
        elif nan_count > 0:
            issues.append(QualityIssue(
                level="info",
                category="completeness",
                message=(
                    f"因子数据存在少量 NaN/Inf: {nan_ratio*100:.1f}% "
                    f"({nan_count}/{total_count})"
                ),
                fix_suggestion="少量缺失属正常范围，一般不影响分析",
            ))
            score = max_score * 0.9  # 轻微扣分
        else:
            score = max_score  # 满分

        # 检查连续 NaN
        consecutive_nans = self._detect_consecutive_nan(values)
        if consecutive_nans:
            for start, length in consecutive_nans[:3]:
                if length >= MAX_CONSECUTIVE_NAN:
                    issues.append(QualityIssue(
                        level="warning",
                        category="completeness",
                        message=(
                            f"检测到连续 NaN 段: 位置 {start}，长度 {length}"
                        ),
                        fix_suggestion="连续缺失可能影响因子的时序特性，建议检查",
                    ))
            if len(consecutive_nans) > 0:
                score *= 0.9  # 再扣 10%

        return round(score, 2), issues

    def _detect_consecutive_nan(
        self, values: List[Optional[float]]
    ) -> List[Tuple[int, int]]:
        """检测连续 NaN 段

        Returns:
            [(起始位置, 长度), ...] 列表
        """
        segments: List[Tuple[int, int]] = []
        i = 0
        while i < len(values):
            if values[i] is None:
                start = i
                while i < len(values) and values[i] is None:
                    i += 1
                length = i - start
                if length >= MAX_CONSECUTIVE_NAN:
                    segments.append((start, length))
            else:
                i += 1
        return segments

    # ---- 第二层：范围检查 ----

    def _check_range(
        self, values: List[float]
    ) -> Tuple[float, List[QualityIssue]]:
        """范围检查

        检查因子值是否在合理范围内。

        Returns:
            (得分, 问题列表)
        """
        issues: List[QualityIssue] = []
        max_score = SCORE_WEIGHTS["range"]

        if not values:
            return 0.0, issues

        min_val = min(values)
        max_val = max(values)

        out_of_range_count = sum(
            1 for v in values
            if v < self.expected_min or v > self.expected_max
        )
        out_of_range_ratio = out_of_range_count / len(values)

        if out_of_range_ratio > 0.1:
            issues.append(QualityIssue(
                level="warning",
                category="logic",
                message=(
                    f"因子值超出合理范围的比例较高: {out_of_range_ratio*100:.1f}% "
                    f"(范围: [{self.expected_min}, {self.expected_max}], "
                    f"实际: [{min_val:.4f}, {max_val:.4f}])"
                ),
                fix_suggestion="请检查因子计算是否正确，或考虑对因子值进行缩尾处理",
            ))
            score = max_score * 0.6
        elif out_of_range_count > 0:
            issues.append(QualityIssue(
                level="info",
                category="logic",
                message=(
                    f"少量因子值超出合理范围: {out_of_range_count}/{len(values)} "
                    f"(范围: [{self.expected_min}, {self.expected_max}])"
                ),
                fix_suggestion="少量异常值可能为正常极值，建议关注",
            ))
            score = max_score * 0.9
        else:
            score = max_score

        return round(score, 2), issues

    # ---- 第三层：分布检查 ----

    def _check_distribution(
        self, values: List[float]
    ) -> Tuple[float, List[QualityIssue]]:
        """分布检查

        检查因子值的标准差、偏度等统计特性。

        Returns:
            (得分, 问题列表)
        """
        issues: List[QualityIssue] = []
        max_score = SCORE_WEIGHTS["distribution"]

        if len(values) < 3:
            issues.append(QualityIssue(
                level="warning",
                category="logic",
                message=f"因子数据量过少（{len(values)} 个有效值），无法进行分布检查",
                fix_suggestion="建议使用更多数据点计算因子",
            ))
            return max_score * 0.5, issues

        std_dev = _compute_std(values)
        skewness = _compute_skewness(values)
        mean_val = sum(values) / len(values)

        # 标准差检查：因子应该有一定波动
        if std_dev < MIN_STD_DEV:
            issues.append(QualityIssue(
                level="warning",
                category="logic",
                message=(
                    f"因子标准差过小 ({std_dev:.6f})，因子值几乎无波动"
                ),
                fix_suggestion="因子值几乎恒定可能无法提供预测能力，请检查因子计算",
            ))
            std_score = max_score * 0.4
        elif std_dev < 0.01:
            issues.append(QualityIssue(
                level="info",
                category="logic",
                message=f"因子标准差较小 ({std_dev:.6f})，波动较小",
                fix_suggestion="因子波动小可能降低预测能力，建议关注",
            ))
            std_score = max_score * 0.7
        else:
            std_score = max_score * 0.6  # 标准差占分布检查的 60% 权重

        # 偏度检查
        if abs(skewness) > 3.0:
            issues.append(QualityIssue(
                level="warning",
                category="logic",
                message=(
                    f"因子分布严重偏态: 偏度={skewness:.4f} "
                    f"(均值={mean_val:.4f}, 标准差={std_dev:.4f})"
                ),
                fix_suggestion="严重偏态可能影响模型效果，建议进行变换（如对数变换）",
            ))
            skew_score = max_score * 0.3
        elif abs(skewness) > 1.0:
            issues.append(QualityIssue(
                level="info",
                category="logic",
                message=f"因子分布有一定偏态: 偏度={skewness:.4f}",
                fix_suggestion="中度偏态属正常范围，可考虑进行标准化",
            ))
            skew_score = max_score * 0.3 * 0.8
        else:
            skew_score = max_score * 0.4  # 偏度占分布检查的 40% 权重

        score = std_score + skew_score
        return round(min(max_score, score), 2), issues

    # ---- 第四层：长度一致性检查 ----

    def _check_length_consistency(
        self, total_count: int
    ) -> Tuple[float, List[QualityIssue]]:
        """与 K 线长度一致性检查

        Returns:
            (得分, 问题列表)
        """
        issues: List[QualityIssue] = []
        max_score = SCORE_WEIGHTS["length_consistency"]

        if self.reference_length is None:
            # 没有参考长度，给满分（无依据扣分）
            return max_score, issues

        if total_count == 0:
            issues.append(QualityIssue(
                level="error",
                category="completeness",
                message="因子数据长度为 0",
                fix_suggestion="请检查因子计算是否成功",
            ))
            return 0.0, issues

        if total_count > self.reference_length:
            issues.append(QualityIssue(
                level="warning",
                category="completeness",
                message=(
                    f"因子数据长度 ({total_count}) 超过参考 K 线长度 "
                    f"({self.reference_length})"
                ),
                fix_suggestion="因子数据不应超过 K 线长度，请检查计算逻辑",
            ))
            score = max_score * 0.5
        elif total_count < self.reference_length * 0.5:
            issues.append(QualityIssue(
                level="warning",
                category="completeness",
                message=(
                    f"因子数据长度 ({total_count}) 远小于 K 线长度 "
                    f"({self.reference_length})，缺失 {self.reference_length - total_count} 个点"
                ),
                fix_suggestion="因子值缺失过多可能影响回测和信号计算的准确性",
            ))
            score = max_score * 0.4
        elif total_count < self.reference_length * 0.8:
            issues.append(QualityIssue(
                level="info",
                category="completeness",
                message=(
                    f"因子数据长度 ({total_count}) 略小于 K 线长度 "
                    f"({self.reference_length})"
                ),
                fix_suggestion="因子值在起始部分缺失属正常现象（如需要前 N 天数据的因子）",
            ))
            score = max_score * 0.8
        else:
            score = max_score

        return round(score, 2), issues

    # ---- 第五层：时序连续性检查 ----

    def _check_continuity(
        self, values: List[Optional[float]]
    ) -> Tuple[float, List[QualityIssue]]:
        """时序连续性检查

        检查因子值的变化是否合理（避免跳变过大）。

        Returns:
            (得分, 问题列表)
        """
        issues: List[QualityIssue] = []
        max_score = SCORE_WEIGHTS["continuity"]

        # 提取有效值用于计算
        valid = [v for v in values if v is not None]
        if len(valid) < 3:
            return max_score, issues  # 数据太少，跳过检查

        # 计算变化率
        changes: List[float] = []
        for i in range(1, len(valid)):
            if valid[i - 1] != 0:
                change = abs((valid[i] - valid[i - 1]) / valid[i - 1])
                changes.append(change)

        if not changes:
            return max_score, issues

        # 检查极端跳变（变化率 > 100% 视为异常）
        jump_count = sum(1 for c in changes if c > 1.0)
        jump_ratio = jump_count / len(changes) if changes else 0

        if jump_ratio > 0.1:
            issues.append(QualityIssue(
                level="warning",
                category="timing",
                message=(
                    f"因子值跳变比例较高: {jump_ratio*100:.1f}% "
                    f"({jump_count}/{len(changes)} 个变化 > 100%)"
                ),
                fix_suggestion="因子值频繁大幅跳变可能表示计算不稳定或数据有问题",
            ))
            score = max_score * 0.5
        elif jump_count > 0:
            issues.append(QualityIssue(
                level="info",
                category="timing",
                message=f"因子值存在少量大幅跳变: {jump_count} 次",
                fix_suggestion="少量跳变可能为正常极值，建议关注",
            ))
            score = max_score * 0.8
        else:
            score = max_score

        return round(score, 2), issues

    # ---- 工具方法 ----

    def _compute_hash(self, values: List[Optional[float]]) -> str:
        """计算因子数据的哈希值，用于版本比对。"""
        if not values:
            return ""
        # 用首尾值 + 数量 + 平均值做快速哈希
        valid = [v for v in values if v is not None]
        if not valid:
            return ""
        first = valid[0]
        last = valid[-1]
        count = len(values)
        mean_val = sum(valid) / len(valid)
        content = f"{first:.6f}|{last:.6f}|{count}|{mean_val:.6f}"
        return hashlib.md5(content.encode()).hexdigest()
