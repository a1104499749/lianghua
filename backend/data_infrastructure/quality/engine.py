"""
数据质量引擎接口与实现（Phase 1）

定义数据质量校验的核心接口，负责：
- 多维度质量校验（完整性、格式、逻辑、时序、异常值）
- 质量评分（0-100）
- 校验器注册与管理
- 质量统计与追踪
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Protocol


@dataclass
class QualityIssue:
    """质量问题

    描述一个具体的数据质量问题。

    Attributes:
        level: 问题级别（error / warning / info）
        category: 问题类别（completeness / format / logic / timing / outlier）
        message: 问题描述
        fix_suggestion: 修复建议
    """

    level: str  # "error" / "warning" / "info"
    category: str  # "completeness" / "format" / "logic" / "timing" / "outlier"
    message: str
    fix_suggestion: str = ""


@dataclass
class QualityResult:
    """质量校验结果

    Attributes:
        passed: 是否通过校验（无 error 级问题且评分 ≥ 60）
        score: 质量评分 0-100
        issues: 质量问题列表
        data_hash: 数据哈希，用于版本比对
    """

    passed: bool
    score: float  # 0-100
    issues: list[QualityIssue] = field(default_factory=list)
    data_hash: str = ""  # 数据哈希，用于比对


class QualityEngine(Protocol):
    """数据质量引擎接口

    对各类数据资产进行质量校验，返回质量评分和问题列表。
    具体实现（基于规则 / 基于统计 / 基于机器学习等）由 Phase 1+ 提供。
    """

    def validate(self, asset_type: str, data: object) -> QualityResult:
        """校验数据质量，返回结果

        Args:
            asset_type: 资产类型
            data: 待校验的数据

        Returns:
            QualityResult 校验结果
        """
        ...

    def check_quality(self, asset_id: str) -> Optional[QualityResult]:
        """获取指定资产的质量结果

        查询已缓存的质量校验结果。

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            QualityResult，无记录则返回 None
        """
        ...

    def get_quality_score(self, asset_id: str) -> Optional[float]:
        """获取质量评分

        便捷方法，直接返回质量评分。

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            质量评分 0-100，无记录则返回 None
        """
        ...

    def register_validator(self, asset_type: str, validator: object) -> None:
        """注册指定类型的质量校验器

        Args:
            asset_type: 资产类型
            validator: 校验器实例（需符合 Validator Protocol，即有 validate(data) 方法）
        """
        ...

    def get_statistics(self) -> Dict[str, Any]:
        """获取质量统计

        返回整体质量统计信息，如校验总数、通过率、平均得分等。

        Returns:
            统计信息字典
        """
        ...


# ---- 质量统计 ----

@dataclass
class _QualityStatistics:
    """质量统计信息。"""

    total_validations: int = 0
    passed_count: int = 0
    failed_count: int = 0
    total_score: float = 0.0
    by_type: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    @property
    def pass_rate(self) -> float:
        if self.total_validations == 0:
            return 0.0
        return self.passed_count / self.total_validations

    @property
    def avg_score(self) -> float:
        if self.total_validations == 0:
            return 0.0
        return self.total_score / self.total_validations


# ---- 质量引擎实现 ----

class QualityEngineImpl:
    """数据质量引擎实现（Phase 1）。

    功能：
    - 注册不同类型的 validator
    - 根据 asset_type 分派到对应的 validator
    - 缓存质量校验结果（避免重复校验，基于 data_hash）
    - 维护质量统计

    线程安全：所有公共方法均加锁保护。
    """

    def __init__(self) -> None:
        """初始化质量引擎。"""
        # 已注册的校验器：{asset_type: validator_instance}
        self._validators: Dict[str, Any] = {}

        # 质量结果缓存：{asset_id: QualityResult}
        # （以 asset_id 为 key，保存最近一次校验结果）
        self._result_cache: Dict[str, QualityResult] = {}

        # 统计信息
        self._stats = _QualityStatistics()

        # 锁
        self._lock = threading.RLock()

        # 自动注册内置校验器（延迟导入避免循环依赖）
        self._register_builtin_validators()

    def _register_builtin_validators(self) -> None:
        """注册内置的校验器（延迟导入）。"""
        try:
            from data_infrastructure.quality.validators.kline_validator import KLineValidator

            # 注册 K 线校验器（默认周期 K_DAY）
            self._validators["kline"] = KLineValidator(period="K_DAY")
        except ImportError:
            # 校验器未就绪时跳过
            pass

        try:
            from data_infrastructure.quality.validators.factor_validator import FactorValidator

            # 注册因子校验器
            self._validators["factor"] = FactorValidator()
        except ImportError:
            # 校验器未就绪时跳过
            pass

    # ---- 公共 API ----

    def validate(self, asset_type: str, data: object) -> QualityResult:
        """校验数据质量，返回结果。

        根据 asset_type 分派到对应的校验器。
        如果没有注册对应类型的校验器，返回默认通过的结果（带 warning）。

        Args:
            asset_type: 资产类型
            data: 待校验的数据

        Returns:
            QualityResult 校验结果
        """
        with self._lock:
            validator = self._validators.get(asset_type)

        if validator is None:
            # 没有对应校验器，返回带警告的默认结果
            result = QualityResult(
                passed=True,
                score=80.0,
                issues=[QualityIssue(
                    level="warning",
                    category="format",
                    message=f"未注册 {asset_type} 类型的校验器，跳过质量校验",
                    fix_suggestion=f"请为 {asset_type} 类型注册对应的质量校验器",
                )],
                data_hash="",
            )
        else:
            # 调用校验器
            result = validator.validate(data)

        # 更新统计
        with self._lock:
            self._stats.total_validations += 1
            if result.passed:
                self._stats.passed_count += 1
            else:
                self._stats.failed_count += 1
            self._stats.total_score += result.score

            # 按类型统计
            if asset_type not in self._stats.by_type:
                self._stats.by_type[asset_type] = {
                    "total": 0,
                    "passed": 0,
                    "failed": 0,
                    "total_score": 0.0,
                }
            type_stats = self._stats.by_type[asset_type]
            type_stats["total"] += 1
            if result.passed:
                type_stats["passed"] += 1
            else:
                type_stats["failed"] += 1
            type_stats["total_score"] += result.score

        return result

    def check_quality(self, asset_id: str) -> Optional[QualityResult]:
        """获取指定资产的质量结果（从缓存）。

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            QualityResult，无记录则返回 None
        """
        with self._lock:
            return self._result_cache.get(asset_id)

    def get_quality_score(self, asset_id: str) -> Optional[float]:
        """获取质量评分（便捷方法）。

        Args:
            asset_id: 数据资产唯一标识

        Returns:
            质量评分 0-100，无记录则返回 None
        """
        result = self.check_quality(asset_id)
        if result is None:
            return None
        return result.score

    def register_validator(self, asset_type: str, validator: object) -> None:
        """注册指定类型的质量校验器。

        校验器需要有 validate(data) -> QualityResult 方法。

        Args:
            asset_type: 资产类型
            validator: 校验器实例
        """
        if not hasattr(validator, "validate"):
            raise ValueError(
                f"validator 必须有 validate 方法: {type(validator).__name__}"
            )
        with self._lock:
            self._validators[asset_type] = validator

    def cache_result(self, asset_id: str, result: QualityResult) -> None:
        """缓存质量校验结果。

        Args:
            asset_id: 数据资产唯一标识
            result: 质量校验结果
        """
        with self._lock:
            self._result_cache[asset_id] = result

    def get_statistics(self) -> Dict[str, Any]:
        """获取质量统计。

        Returns:
            统计信息字典
        """
        with self._lock:
            by_type_result: Dict[str, Any] = {}
            for atype, tstats in self._stats.by_type.items():
                avg = tstats["total_score"] / tstats["total"] if tstats["total"] > 0 else 0.0
                pass_r = tstats["passed"] / tstats["total"] if tstats["total"] > 0 else 0.0
                by_type_result[atype] = {
                    "total": tstats["total"],
                    "passed": tstats["passed"],
                    "failed": tstats["failed"],
                    "avg_score": round(avg, 2),
                    "pass_rate": round(pass_r, 4),
                }

            return {
                "total_validations": self._stats.total_validations,
                "passed": self._stats.passed_count,
                "failed": self._stats.failed_count,
                "pass_rate": round(self._stats.pass_rate, 4),
                "avg_score": round(self._stats.avg_score, 2),
                "by_type": by_type_result,
                "registered_validators": list(self._validators.keys()),
                "cached_results": len(self._result_cache),
            }

    def clear_cache(self) -> None:
        """清空质量结果缓存。"""
        with self._lock:
            self._result_cache.clear()

    def reset_stats(self) -> None:
        """重置统计信息。"""
        with self._lock:
            self._stats = _QualityStatistics()
