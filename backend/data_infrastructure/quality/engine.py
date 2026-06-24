"""数据质量引擎接口与实现。

质量引擎是所有数据进入系统的"安检口"：
1. 完整性校验（空数据、缺失交易日）
2. 格式校验（价格正数、成交量非负）
3. 逻辑校验（OHLC 关系、涨跌幅限制）
4. 时序校验（升序、无重复）
5. 异常值检测（3-sigma）
6. 质量评分（0-100）

边界：质量引擎只做"数据本身是否正确"的校验，
不做业务规则校验（如因子计算是否正确）。
"""
from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Optional, Protocol

import pandas as pd

logger = logging.getLogger(__name__)


class QualityLevel(str, Enum):
    """质量问题严重级别。"""

    INFO = "info"        # 提示（不影响使用）
    WARNING = "warning"  # 警告（可能影响部分功能）
    ERROR = "error"      # 错误（数据不可用）


@dataclass
class QualityIssue:
    """质量问题。"""

    level: QualityLevel
    category: str       # 完整性/格式/逻辑/时序/异常值
    message: str
    row_index: Optional[int] = None
    column: Optional[str] = None


@dataclass
class QualityResult:
    """质量校验结果。"""

    asset_id: str
    passed: bool
    score: float  # 0.0 ~ 100.0
    issues: list[QualityIssue] = field(default_factory=list)
    row_count: int = 0

    @property
    def has_errors(self) -> bool:
        return any(i.level == QualityLevel.ERROR for i in self.issues)


# 校验器函数签名：接收数据（DataFrame / dict / list）+ asset_id，返回问题列表
Validator = Callable[[Any, str], list[QualityIssue]]


class QualityEngine(Protocol):
    """质量引擎接口。"""

    def register_validator(
        self, asset_type: str, validator: Validator
    ) -> None:
        """注册校验器"""
        ...

    def validate(
        self, asset_id: str, asset_type: str, data: Any
    ) -> QualityResult:
        """校验数据，返回结果

        Args:
            asset_id: 数据资产 ID
            asset_type: 数据类型（kline/factor/signal/portfolio/risk/alert/backtest/realtime_quote）
            data: 数据内容（DataFrame / dict / list）
        """
        ...

    def get_quality_score(self, asset_id: str) -> Optional[float]:
        """获取最近一次质量评分"""
        ...


class QualityEngineImpl:
    """质量引擎实现。"""

    def __init__(self) -> None:
        self._validators: dict[str, list[Validator]] = {}
        self._scores: dict[str, float] = {}
        # 质量事件历史（最近 200 条）
        self._quality_events: deque = deque(maxlen=200)

    def register_validator(
        self, asset_type: str, validator: Validator
    ) -> None:
        self._validators.setdefault(asset_type, []).append(validator)

    def validate(
        self, asset_id: str, asset_type: str, data: Any
    ) -> QualityResult:
        validators = self._validators.get(asset_type, [])
        all_issues: list[QualityIssue] = []

        for validator in validators:
            try:
                issues = validator(data, asset_id)
                all_issues.extend(issues)
            except Exception as e:  # noqa: BLE001
                logger.warning(
                    "[quality] 校验器 %s 执行失败: %s",
                    getattr(validator, "__name__", str(validator)),
                    e,
                )
                all_issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="校验器异常",
                        message=f"校验器执行失败: {e}",
                    )
                )

        # 计算评分
        error_count = sum(1 for i in all_issues if i.level == QualityLevel.ERROR)
        warning_count = sum(1 for i in all_issues if i.level == QualityLevel.WARNING)
        row_count = self._count_rows(data)

        # 评分公式：100 - error*20 - warning*5，下限 0
        score = max(0.0, 100.0 - error_count * 20.0 - warning_count * 5.0)
        passed = error_count == 0

        result = QualityResult(
            asset_id=asset_id,
            passed=passed,
            score=score,
            issues=all_issues,
            row_count=row_count,
        )
        self._scores[asset_id] = score

        # 记录质量事件
        self._quality_events.append({
            "asset_id": asset_id,
            "asset_type": asset_type,
            "score": score,
            "passed": passed,
            "error_count": error_count,
            "warning_count": warning_count,
            "timestamp": datetime.now().isoformat(),
        })

        if not passed:
            logger.warning(
                "[quality] %s 校验未通过: score=%.1f, errors=%d, warnings=%d",
                asset_id,
                score,
                error_count,
                warning_count,
            )

        return result

    def get_quality_score(self, asset_id: str) -> Optional[float]:
        return self._scores.get(asset_id)

    def get_quality_events(self, limit: int = 50) -> list[dict]:
        """获取最近质量事件。"""
        return list(self._quality_events)[-limit:]

    def get_quality_coverage(self) -> dict[str, int]:
        """获取各类型质量校验覆盖情况（已注册校验器的类型数）。"""
        return {
            asset_type: len(validators)
            for asset_type, validators in self._validators.items()
            if validators
        }

    @staticmethod
    def _count_rows(data: Any) -> int:
        """统计数据行数（兼容 DataFrame / dict / list）。"""
        if isinstance(data, pd.DataFrame):
            return len(data)
        if isinstance(data, pd.Series):
            return len(data)
        if isinstance(data, list):
            return len(data)
        if isinstance(data, dict):
            # dict 视为 1 行（单条记录）
            return 1
        return 0
