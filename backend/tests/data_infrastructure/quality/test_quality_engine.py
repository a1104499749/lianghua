"""
QualityEngine 接口契约测试（Phase 0）

验证质量引擎接口定义存在、可以 import、Protocol 方法签名正确。
不测试具体实现（Phase 1+ 实现后补充）。
"""
from __future__ import annotations

import inspect
from dataclasses import is_dataclass
from typing import Protocol

from data_infrastructure.quality.engine import (
    QualityEngine,
    QualityIssue,
    QualityResult,
)


class TestQualityIssue:
    """QualityIssue 数据类契约测试"""

    def test_is_dataclass(self) -> None:
        """验证 QualityIssue 是 dataclass"""
        assert is_dataclass(QualityIssue)

    def test_create_defaults(self) -> None:
        """验证 QualityIssue 可以创建，默认值正确"""
        issue = QualityIssue(level="warning", category="format", message="test")
        assert issue.level == "warning"
        assert issue.category == "format"
        assert issue.message == "test"
        assert issue.fix_suggestion == ""


class TestQualityResult:
    """QualityResult 数据类契约测试"""

    def test_is_dataclass(self) -> None:
        """验证 QualityResult 是 dataclass"""
        assert is_dataclass(QualityResult)

    def test_create_defaults(self) -> None:
        """验证 QualityResult 可以创建，默认值正确"""
        result = QualityResult(passed=True, score=95.0)
        assert result.passed is True
        assert result.score == 95.0
        assert result.issues == []
        assert result.data_hash == ""


class TestQualityEngineProtocol:
    """QualityEngine Protocol 契约测试"""

    def test_is_protocol(self) -> None:
        """验证 QualityEngine 是 Protocol"""
        assert issubclass(QualityEngine, Protocol)

    def test_has_validate_method(self) -> None:
        """验证 validate 方法存在"""
        assert hasattr(QualityEngine, "validate")
        sig = inspect.signature(QualityEngine.validate)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_type" in params
        assert "data" in params

    def test_has_check_quality_method(self) -> None:
        """验证 check_quality 方法存在"""
        assert hasattr(QualityEngine, "check_quality")
        sig = inspect.signature(QualityEngine.check_quality)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params

    def test_has_get_quality_score_method(self) -> None:
        """验证 get_quality_score 方法存在"""
        assert hasattr(QualityEngine, "get_quality_score")
        sig = inspect.signature(QualityEngine.get_quality_score)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params

    def test_has_register_validator_method(self) -> None:
        """验证 register_validator 方法存在"""
        assert hasattr(QualityEngine, "register_validator")
        sig = inspect.signature(QualityEngine.register_validator)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_type" in params
        assert "validator" in params

    def test_has_get_statistics_method(self) -> None:
        """验证 get_statistics 方法存在"""
        assert hasattr(QualityEngine, "get_statistics")
