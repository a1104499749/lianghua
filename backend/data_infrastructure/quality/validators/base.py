"""
数据质量校验器基类（Phase 1）

所有数据质量校验器的基类，定义统一的校验接口和公共工具方法。
每种数据类型（K线、因子、信号等）都有对应的 Validator 实现。

公共工具方法：
- _is_number: 判断值是否为有效数字
- _compute_std: 计算序列的标准差（容忍空值）
- _validate_dataframe_basic: DataFrame 基础校验（非空、行数阈值）
"""
from __future__ import annotations

import logging
import math
from typing import Iterable, Optional

import pandas as pd

logger = logging.getLogger(__name__)


class BaseValidator:
    """数据质量校验器基类

    子类需要重写 `validate` 方法实现具体校验逻辑。
    基类提供通用的数值判断和统计工具方法。

    Attributes:
        name: 校验器名称（用于日志和报告）
    """

    name: str = "base_validator"

    def validate(self, data: object, **kwargs: object) -> dict:
        """执行数据质量校验

        Args:
            data: 待校验的数据（通常是 DataFrame）
            **kwargs: 额外的校验参数

        Returns:
            校验结果字典，包含：
            - passed: bool，是否通过
            - score: float，质量评分（0~100）
            - issues: list[dict]，问题列表
            - stats: dict，统计信息
        """
        raise NotImplementedError(
            f"{self.__class__.__name__}.validate 未实现"
        )

    # ────────── 公共工具方法 ──────────

    @staticmethod
    def _is_number(value: object) -> bool:
        """判断值是否为有效数字

        排除 bool、None、NaN、Inf 和非数值类型。
        注意：bool 是 int 的子类，需要显式排除。
        注意：字符串数字不认为是有效数字（必须是数值类型）。

        Args:
            value: 待判断的值

        Returns:
            是否为有效数字
        """
        if value is None:
            return False
        # 显式排除 bool（bool 是 int 的子类）
        if isinstance(value, bool):
            return False
        # 只接受数值类型（int/float），不接受字符串转换
        if not isinstance(value, (int, float)):
            return False
        try:
            num = float(value)
            return not math.isnan(num) and not math.isinf(num)
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _compute_std(series: Iterable[float]) -> float:
        """计算序列的标准差（容忍空值）

        使用总体标准差（除以 N）。空值会被自动跳过。

        Args:
            series: 数值序列

        Returns:
            标准差；如果有效样本不足则返回 0.0
        """
        valid = [float(x) for x in series if BaseValidator._is_number(x)]
        n = len(valid)
        if n < 2:
            return 0.0
        mean = sum(valid) / n
        variance = sum((x - mean) ** 2 for x in valid) / n
        return math.sqrt(variance)

    @staticmethod
    def _validate_dataframe_basic(
        df: pd.DataFrame,
        min_rows: int = 1,
        required_columns: Optional[list[str]] = None,
    ) -> tuple[bool, list[dict]]:
        """DataFrame 基础校验

        检查 DataFrame 是否为空、行数是否达标、必需列是否存在。

        Args:
            df: 待校验的 DataFrame
            min_rows: 最小行数要求
            required_columns: 必需列名列表（可选）

        Returns:
            (是否通过, 问题列表) 二元组
        """
        issues: list[dict] = []

        if df is None or df.empty:
            issues.append({
                "level": "error",
                "code": "empty_dataframe",
                "message": "数据为空",
            })
            return False, issues

        if len(df) < min_rows:
            issues.append({
                "level": "warning",
                "code": "insufficient_rows",
                "message": f"数据行数不足: {len(df)} < {min_rows}",
            })

        if required_columns:
            missing = [col for col in required_columns if col not in df.columns]
            if missing:
                issues.append({
                    "level": "error",
                    "code": "missing_columns",
                    "message": f"缺少必需列: {missing}",
                    "details": {"missing": missing},
                })
                return False, issues

        return True, issues
