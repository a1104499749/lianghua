"""
LineageTracker 接口契约测试（Phase 0）

验证血缘追踪器接口定义存在、可以 import、Protocol 方法签名正确。
不测试具体实现（Phase 1+ 实现后补充）。
"""
from __future__ import annotations

import inspect
from dataclasses import is_dataclass
from typing import Protocol

from data_infrastructure.lineage.tracker import (
    LineageRecord,
    LineageTracker,
    ProcessingStep,
)


class TestProcessingStep:
    """ProcessingStep 数据类契约测试"""

    def test_is_dataclass(self) -> None:
        """验证 ProcessingStep 是 dataclass"""
        assert is_dataclass(ProcessingStep)

    def test_create_defaults(self) -> None:
        """验证 ProcessingStep 可以创建，默认值正确"""
        step = ProcessingStep(step_name="normalize", input_version=1, output_version=2)
        assert step.step_name == "normalize"
        assert step.input_version == 1
        assert step.output_version == 2
        assert step.parameters == {}
        assert step.duration_ms == 0


class TestLineageRecord:
    """LineageRecord 数据类契约测试"""

    def test_is_dataclass(self) -> None:
        """验证 LineageRecord 是 dataclass"""
        assert is_dataclass(LineageRecord)

    def test_create_minimal(self) -> None:
        """验证 LineageRecord 可以用最少参数创建"""
        record = LineageRecord(
            lineage_id="lin-001",
            asset_id="factor:SH.600519:MACD",
            version=1,
            source_type="computed",
        )
        assert record.lineage_id == "lin-001"
        assert record.asset_id == "factor:SH.600519:MACD"
        assert record.version == 1
        assert record.source_type == "computed"
        assert record.upstream_assets == []
        assert record.processing_steps == []
        assert record.compute_engine is None
        assert record.compute_duration_ms == 0
        assert record.quality_score == 0.0
        assert record.quality_issues == []


class TestLineageTrackerProtocol:
    """LineageTracker Protocol 契约测试"""

    def test_is_protocol(self) -> None:
        """验证 LineageTracker 是 Protocol"""
        assert issubclass(LineageTracker, Protocol)

    def test_has_record_lineage_method(self) -> None:
        """验证 record_lineage 方法存在"""
        assert hasattr(LineageTracker, "record_lineage")
        sig = inspect.signature(LineageTracker.record_lineage)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "record" in params

    def test_has_get_lineage_method(self) -> None:
        """验证 get_lineage 方法存在"""
        assert hasattr(LineageTracker, "get_lineage")
        sig = inspect.signature(LineageTracker.get_lineage)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
        assert "version" in params

    def test_has_get_upstream_method(self) -> None:
        """验证 get_upstream 方法存在"""
        assert hasattr(LineageTracker, "get_upstream")
        sig = inspect.signature(LineageTracker.get_upstream)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
        assert "version" in params

    def test_has_get_downstream_method(self) -> None:
        """验证 get_downstream 方法存在"""
        assert hasattr(LineageTracker, "get_downstream")
        sig = inspect.signature(LineageTracker.get_downstream)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
        assert "version" in params

    def test_has_compare_versions_method(self) -> None:
        """验证 compare_versions 方法存在"""
        assert hasattr(LineageTracker, "compare_versions")
        sig = inspect.signature(LineageTracker.compare_versions)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "asset_id" in params
        assert "version_a" in params
        assert "version_b" in params

    def test_has_query_lineage_method(self) -> None:
        """验证 query_lineage 方法存在"""
        assert hasattr(LineageTracker, "query_lineage")
        sig = inspect.signature(LineageTracker.query_lineage)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "filters" in params
