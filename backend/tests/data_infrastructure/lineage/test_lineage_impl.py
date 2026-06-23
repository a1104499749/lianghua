"""
LineageTrackerImpl 测试（Phase 2 — 25+ 用例）

测试内容：
1. 基本记录和查询
2. 溯源查询（多级上游）
3. 影响分析（多级下游）
4. 版本对比
5. 条件查询
6. 计算引擎记录（talib / fallback）
7. 处理步骤记录
8. 质量评分记录
9. 并发安全
"""
from __future__ import annotations

import threading
from datetime import datetime, timedelta
from typing import List

import pytest

from data_infrastructure.lineage.impl import LineageTrackerImpl
from data_infrastructure.lineage.tracker import LineageRecord, ProcessingStep


@pytest.fixture
def tracker() -> LineageTrackerImpl:
    """LineageTrackerImpl fixture"""
    return LineageTrackerImpl()


def _make_record(
    asset_id: str,
    version: int = 1,
    source_type: str = "computed",
    upstream: List[tuple] = None,
    compute_engine: str = "talib",
    quality_score: float = 0.95,
    steps: List[ProcessingStep] = None,
) -> LineageRecord:
    """创建测试用 LineageRecord"""
    return LineageRecord(
        lineage_id="",
        asset_id=asset_id,
        version=version,
        source_type=source_type,
        upstream_assets=upstream or [],
        processing_steps=steps or [],
        compute_engine=compute_engine,
        quality_score=quality_score,
        quality_issues=[],
    )


# ────────── 基本记录和查询测试 ──────────


class TestRecordAndQuery:
    """基本记录和查询测试"""

    def test_record_lineage_returns_id(self, tracker):
        """record_lineage 返回 lineage_id"""
        record = _make_record("factor:rsi_14:SH.600519:K_DAY", version=1)
        lineage_id = tracker.record_lineage(record)
        assert lineage_id is not None
        assert isinstance(lineage_id, str)
        assert len(lineage_id) > 0

    def test_record_lineage_id_starts_with_lin(self, tracker):
        """lineage_id 以 lin- 开头"""
        record = _make_record("factor:rsi_14:SH.600519:K_DAY", version=1)
        lineage_id = tracker.record_lineage(record)
        assert lineage_id.startswith("lin-")

    def test_get_lineage_after_record(self, tracker):
        """记录后可以查询到"""
        record = _make_record("factor:rsi_14:SH.600519:K_DAY", version=1, quality_score=0.95)
        lineage_id = tracker.record_lineage(record)

        result = tracker.get_lineage("factor:rsi_14:SH.600519:K_DAY")
        assert result is not None
        assert result.lineage_id == lineage_id
        assert result.asset_id == "factor:rsi_14:SH.600519:K_DAY"
        assert result.version == 1
        assert result.quality_score == 0.95

    def test_get_lineage_with_specific_version(self, tracker):
        """按指定版本查询"""
        record1 = _make_record("factor:rsi_14:SH.600519:K_DAY", version=1, quality_score=0.9)
        record2 = _make_record("factor:rsi_14:SH.600519:K_DAY", version=2, quality_score=0.95)
        tracker.record_lineage(record1)
        tracker.record_lineage(record2)

        result_v1 = tracker.get_lineage("factor:rsi_14:SH.600519:K_DAY", version=1)
        assert result_v1 is not None
        assert result_v1.version == 1
        assert result_v1.quality_score == 0.9

        result_v2 = tracker.get_lineage("factor:rsi_14:SH.600519:K_DAY", version=2)
        assert result_v2 is not None
        assert result_v2.version == 2
        assert result_v2.quality_score == 0.95

    def test_get_lineage_default_is_latest(self, tracker):
        """version=None 时取最新版本"""
        record1 = _make_record("factor:rsi_14:SH.600519:K_DAY", version=1)
        record2 = _make_record("factor:rsi_14:SH.600519:K_DAY", version=3)
        tracker.record_lineage(record1)
        tracker.record_lineage(record2)

        result = tracker.get_lineage("factor:rsi_14:SH.600519:K_DAY")
        assert result is not None
        assert result.version == 3

    def test_get_lineage_nonexistent(self, tracker):
        """查询不存在的资产返回 None"""
        result = tracker.get_lineage("nonexistent_asset")
        assert result is None

    def test_get_lineage_nonexistent_version(self, tracker):
        """查询不存在的版本返回 None"""
        record = _make_record("factor:rsi_14:SH.600519:K_DAY", version=1)
        tracker.record_lineage(record)

        result = tracker.get_lineage("factor:rsi_14:SH.600519:K_DAY", version=99)
        assert result is None

    def test_record_count(self, tracker):
        """记录计数"""
        assert tracker.get_record_count() == 0
        tracker.record_lineage(_make_record("asset1", version=1))
        assert tracker.get_record_count() == 1
        tracker.record_lineage(_make_record("asset2", version=1))
        assert tracker.get_record_count() == 2
        tracker.record_lineage(_make_record("asset1", version=2))
        assert tracker.get_record_count() == 3

    def test_clear(self, tracker):
        """清空所有记录"""
        tracker.record_lineage(_make_record("asset1", version=1))
        tracker.record_lineage(_make_record("asset2", version=1))
        assert tracker.get_record_count() == 2

        tracker.clear()
        assert tracker.get_record_count() == 0
        assert tracker.get_lineage("asset1") is None
        assert tracker.get_lineage("asset2") is None


# ────────── 溯源查询测试 ──────────


class TestGetUpstream:
    """溯源查询测试"""

    def test_no_upstream(self, tracker):
        """没有上游资产"""
        tracker.record_lineage(_make_record("kline:SH.600519:K_DAY", version=1, source_type="raw_data"))
        upstream = tracker.get_upstream("kline:SH.600519:K_DAY")
        assert upstream == []

    def test_single_level_upstream(self, tracker):
        """单级上游"""
        tracker.record_lineage(_make_record("kline:SH.600519:K_DAY", version=1, source_type="raw_data"))
        tracker.record_lineage(_make_record(
            "factor:rsi_14:SH.600519:K_DAY", version=1,
            upstream=[("kline:SH.600519:K_DAY", 1)],
        ))

        upstream = tracker.get_upstream("factor:rsi_14:SH.600519:K_DAY")
        assert len(upstream) == 1
        assert ("kline:SH.600519:K_DAY", 1) in upstream

    def test_multi_level_upstream(self, tracker):
        """多级上游（三级链路）"""
        # kline -> factor -> signal
        tracker.record_lineage(_make_record("kline:SH.600519:K_DAY", version=1, source_type="raw_data"))
        tracker.record_lineage(_make_record(
            "factor:rsi_14:SH.600519:K_DAY", version=1,
            upstream=[("kline:SH.600519:K_DAY", 1)],
        ))
        tracker.record_lineage(_make_record(
            "signal:SH.600519:RSI_OVERSOLD", version=1,
            upstream=[("factor:rsi_14:SH.600519:K_DAY", 1)],
        ))

        upstream = tracker.get_upstream("signal:SH.600519:RSI_OVERSOLD")
        assert len(upstream) == 2
        assert ("kline:SH.600519:K_DAY", 1) in upstream
        assert ("factor:rsi_14:SH.600519:K_DAY", 1) in upstream

    def test_multiple_upstream_same_level(self, tracker):
        """同一资产有多个上游"""
        tracker.record_lineage(_make_record("kline:SH.600519:K_DAY", version=1, source_type="raw_data"))
        tracker.record_lineage(_make_record("kline:SZ.000001:K_DAY", version=1, source_type="raw_data"))
        tracker.record_lineage(_make_record(
            "factor:spread:SH.600519_SZ.000001", version=1,
            upstream=[
                ("kline:SH.600519:K_DAY", 1),
                ("kline:SZ.000001:K_DAY", 1),
            ],
        ))

        upstream = tracker.get_upstream("factor:spread:SH.600519_SZ.000001")
        assert len(upstream) == 2

    def test_upstream_no_duplicates(self, tracker):
        """上游列表没有重复"""
        # 构造一个钻石形依赖（B->D, C->D, A->B, A->C）
        tracker.record_lineage(_make_record("A", version=1, source_type="raw_data"))
        tracker.record_lineage(_make_record("B", version=1, upstream=[("A", 1)]))
        tracker.record_lineage(_make_record("C", version=1, upstream=[("A", 1)]))
        tracker.record_lineage(_make_record("D", version=1, upstream=[("B", 1), ("C", 1)]))

        upstream = tracker.get_upstream("D")
        # A 不应该出现两次
        assert len(upstream) == 3  # A, B, C
        upstream_ids = [u[0] for u in upstream]
        assert upstream_ids.count("A") == 1

    def test_upstream_nonexistent_asset(self, tracker):
        """查询不存在资产的上游返回空列表"""
        upstream = tracker.get_upstream("nonexistent")
        assert upstream == []


# ────────── 影响分析测试 ──────────


class TestGetDownstream:
    """影响分析测试"""

    def test_no_downstream(self, tracker):
        """没有下游资产"""
        tracker.record_lineage(_make_record("factor:rsi_14:SH.600519:K_DAY", version=1))
        downstream = tracker.get_downstream("factor:rsi_14:SH.600519:K_DAY")
        assert downstream == []

    def test_single_level_downstream(self, tracker):
        """单级下游"""
        tracker.record_lineage(_make_record("kline:SH.600519:K_DAY", version=1, source_type="raw_data"))
        tracker.record_lineage(_make_record(
            "factor:rsi_14:SH.600519:K_DAY", version=1,
            upstream=[("kline:SH.600519:K_DAY", 1)],
        ))

        downstream = tracker.get_downstream("kline:SH.600519:K_DAY")
        assert len(downstream) == 1
        assert ("factor:rsi_14:SH.600519:K_DAY", 1) in downstream

    def test_multi_level_downstream(self, tracker):
        """多级下游（三级链路）"""
        tracker.record_lineage(_make_record("kline:SH.600519:K_DAY", version=1, source_type="raw_data"))
        tracker.record_lineage(_make_record(
            "factor:rsi_14:SH.600519:K_DAY", version=1,
            upstream=[("kline:SH.600519:K_DAY", 1)],
        ))
        tracker.record_lineage(_make_record(
            "signal:SH.600519:RSI_OVERSOLD", version=1,
            upstream=[("factor:rsi_14:SH.600519:K_DAY", 1)],
        ))

        downstream = tracker.get_downstream("kline:SH.600519:K_DAY")
        assert len(downstream) == 2
        downstream_ids = [d[0] for d in downstream]
        assert "factor:rsi_14:SH.600519:K_DAY" in downstream_ids
        assert "signal:SH.600519:RSI_OVERSOLD" in downstream_ids

    def test_multiple_downstream_same_level(self, tracker):
        """同一上游有多个下游"""
        tracker.record_lineage(_make_record("kline:SH.600519:K_DAY", version=1, source_type="raw_data"))
        tracker.record_lineage(_make_record(
            "factor:rsi_14:SH.600519:K_DAY", version=1,
            upstream=[("kline:SH.600519:K_DAY", 1)],
        ))
        tracker.record_lineage(_make_record(
            "factor:macd:SH.600519:K_DAY", version=1,
            upstream=[("kline:SH.600519:K_DAY", 1)],
        ))

        downstream = tracker.get_downstream("kline:SH.600519:K_DAY")
        assert len(downstream) == 2

    def test_downstream_no_duplicates(self, tracker):
        """下游列表没有重复（钻石形）"""
        tracker.record_lineage(_make_record("A", version=1, source_type="raw_data"))
        tracker.record_lineage(_make_record("B", version=1, upstream=[("A", 1)]))
        tracker.record_lineage(_make_record("C", version=1, upstream=[("A", 1)]))
        tracker.record_lineage(_make_record("D", version=1, upstream=[("B", 1), ("C", 1)]))

        downstream = tracker.get_downstream("A")
        assert len(downstream) == 3  # B, C, D
        downstream_ids = [d[0] for d in downstream]
        assert downstream_ids.count("D") == 1

    def test_downstream_nonexistent_asset(self, tracker):
        """查询不存在资产的下游返回空列表"""
        downstream = tracker.get_downstream("nonexistent")
        assert downstream == []


# ────────── 版本对比测试 ──────────


class TestCompareVersions:
    """版本对比测试"""

    def test_compare_identical(self, tracker):
        """相同版本对比"""
        record = _make_record("factor:rsi_14:SH.600519:K_DAY", version=1)
        tracker.record_lineage(record)
        # 同一个版本对比，两个记录是同一个
        tracker.record_lineage(_make_record("factor:rsi_14:SH.600519:K_DAY", version=2))

        result = tracker.compare_versions("factor:rsi_14:SH.600519:K_DAY", 1, 2)
        assert result is not None
        assert "upstream_changed" in result
        assert "compute_engine_changed" in result
        assert "quality_score_changed" in result

    def test_compare_upstream_changed(self, tracker):
        """上游变化对比"""
        tracker.record_lineage(_make_record("kline_v1", version=1, source_type="raw_data"))
        tracker.record_lineage(_make_record("kline_v2", version=2, source_type="raw_data"))
        record1 = _make_record(
            "factor:rsi_14:SH.600519:K_DAY", version=1,
            upstream=[("kline_v1", 1)],
        )
        record2 = _make_record(
            "factor:rsi_14:SH.600519:K_DAY", version=2,
            upstream=[("kline_v2", 2)],
        )
        tracker.record_lineage(record1)
        tracker.record_lineage(record2)

        result = tracker.compare_versions("factor:rsi_14:SH.600519:K_DAY", 1, 2)
        assert "upstream_changed" in result
        assert len(result["upstream_changed"]["removed"]) == 1
        assert len(result["upstream_changed"]["added"]) == 1

    def test_compare_quality_score_changed(self, tracker):
        """质量评分变化对比"""
        record1 = _make_record("factor:rsi_14:SH.600519:K_DAY", version=1, quality_score=0.8)
        record2 = _make_record("factor:rsi_14:SH.600519:K_DAY", version=2, quality_score=0.95)
        tracker.record_lineage(record1)
        tracker.record_lineage(record2)

        result = tracker.compare_versions("factor:rsi_14:SH.600519:K_DAY", 1, 2)
        assert result["quality_score_changed"]["old"] == 0.8
        assert result["quality_score_changed"]["new"] == 0.95
        assert result["quality_score_changed"]["diff"] == pytest.approx(0.15)

    def test_compare_compute_engine_changed(self, tracker):
        """计算引擎变化对比"""
        record1 = _make_record("factor:rsi_14:SH.600519:K_DAY", version=1, compute_engine="talib")
        record2 = _make_record("factor:rsi_14:SH.600519:K_DAY", version=2, compute_engine="pandas")
        tracker.record_lineage(record1)
        tracker.record_lineage(record2)

        result = tracker.compare_versions("factor:rsi_14:SH.600519:K_DAY", 1, 2)
        assert result["compute_engine_changed"]["changed"] is True
        assert result["compute_engine_changed"]["old"] == "talib"
        assert result["compute_engine_changed"]["new"] == "pandas"

    def test_compare_both_missing(self, tracker):
        """两个版本都不存在"""
        result = tracker.compare_versions("nonexistent", 1, 2)
        assert result["both_missing"] is True

    def test_compare_version_a_missing(self, tracker):
        """版本 A 不存在"""
        tracker.record_lineage(_make_record("asset1", version=2))
        result = tracker.compare_versions("asset1", 1, 2)
        assert result["version_a_missing"] is True

    def test_compare_version_b_missing(self, tracker):
        """版本 B 不存在"""
        tracker.record_lineage(_make_record("asset1", version=1))
        result = tracker.compare_versions("asset1", 1, 2)
        assert result["version_b_missing"] is True

    def test_compare_processing_steps_changed(self, tracker):
        """处理步骤变化对比"""
        steps1 = [
            ProcessingStep(step_name="normalize", input_version=1, output_version=1),
        ]
        steps2 = [
            ProcessingStep(step_name="normalize", input_version=2, output_version=2),
            ProcessingStep(step_name="validate", input_version=2, output_version=2),
        ]
        record1 = _make_record("asset1", version=1, steps=steps1)
        record2 = _make_record("asset1", version=2, steps=steps2)
        tracker.record_lineage(record1)
        tracker.record_lineage(record2)

        result = tracker.compare_versions("asset1", 1, 2)
        assert "processing_steps_changed" in result
        assert "validate" in result["processing_steps_changed"]["added"]


# ────────── 条件查询测试 ──────────


class TestQueryLineage:
    """条件查询测试"""

    def test_query_by_asset_id(self, tracker):
        """按资产 ID 查询"""
        tracker.record_lineage(_make_record("asset1", version=1))
        tracker.record_lineage(_make_record("asset2", version=1))

        results = tracker.query_lineage({"asset_id": "asset1"})
        assert len(results) == 1
        assert results[0].asset_id == "asset1"

    def test_query_by_asset_type(self, tracker):
        """按资产类型查询"""
        tracker.record_lineage(_make_record("kline:SH.600519:K_DAY", version=1, source_type="raw_data"))
        tracker.record_lineage(_make_record("factor:rsi_14:SH.600519:K_DAY", version=1))
        tracker.record_lineage(_make_record("signal:SH.600519:RSI", version=1))

        results = tracker.query_lineage({"asset_type": "factor"})
        assert len(results) == 1
        assert results[0].asset_id.startswith("factor:")

    def test_query_by_source_type(self, tracker):
        """按来源类型查询"""
        tracker.record_lineage(_make_record("asset1", version=1, source_type="raw_data"))
        tracker.record_lineage(_make_record("asset2", version=1, source_type="computed"))
        tracker.record_lineage(_make_record("asset3", version=1, source_type="manual"))

        results = tracker.query_lineage({"source_type": "computed"})
        assert len(results) == 1
        assert results[0].source_type == "computed"

    def test_query_by_compute_engine(self, tracker):
        """按计算引擎查询"""
        tracker.record_lineage(_make_record("asset1", version=1, compute_engine="talib"))
        tracker.record_lineage(_make_record("asset2", version=1, compute_engine="pandas"))
        tracker.record_lineage(_make_record("asset3", version=1, compute_engine="fallback"))

        results = tracker.query_lineage({"compute_engine": "talib"})
        assert len(results) == 1
        assert results[0].compute_engine == "talib"

    def test_query_by_min_quality_score(self, tracker):
        """按最低质量评分查询"""
        tracker.record_lineage(_make_record("asset1", version=1, quality_score=0.8))
        tracker.record_lineage(_make_record("asset2", version=1, quality_score=0.95))
        tracker.record_lineage(_make_record("asset3", version=1, quality_score=0.5))

        results = tracker.query_lineage({"min_quality_score": 0.9})
        assert len(results) == 1
        assert results[0].asset_id == "asset2"

    def test_query_by_version(self, tracker):
        """按版本号查询"""
        tracker.record_lineage(_make_record("asset1", version=1))
        tracker.record_lineage(_make_record("asset1", version=2))
        tracker.record_lineage(_make_record("asset1", version=3))

        results = tracker.query_lineage({"version": 2})
        assert len(results) >= 1
        for r in results:
            if r.asset_id == "asset1":
                assert r.version == 2

    def test_query_with_limit(self, tracker):
        """带数量限制的查询"""
        for i in range(10):
            tracker.record_lineage(_make_record(f"asset_{i}", version=1))

        results = tracker.query_lineage({"limit": 3})
        assert len(results) == 3

    def test_query_empty_filters(self, tracker):
        """空过滤条件返回所有记录"""
        tracker.record_lineage(_make_record("asset1", version=1))
        tracker.record_lineage(_make_record("asset2", version=1))

        results = tracker.query_lineage({})
        assert len(results) == 2

    def test_query_no_matches(self, tracker):
        """没有匹配的记录"""
        tracker.record_lineage(_make_record("asset1", version=1))
        results = tracker.query_lineage({"asset_id": "nonexistent"})
        assert len(results) == 0


# ────────── 计算引擎记录测试 ──────────


class TestComputeEngine:
    """计算引擎记录测试"""

    def test_talib_engine_recorded(self, tracker):
        """talib 引擎记录"""
        record = _make_record("factor:rsi_14:SH.600519:K_DAY", version=1, compute_engine="talib")
        tracker.record_lineage(record)
        result = tracker.get_lineage("factor:rsi_14:SH.600519:K_DAY")
        assert result.compute_engine == "talib"

    def test_pandas_engine_recorded(self, tracker):
        """pandas 引擎记录"""
        record = _make_record("factor:rsi_14:SH.600519:K_DAY", version=1, compute_engine="pandas")
        tracker.record_lineage(record)
        result = tracker.get_lineage("factor:rsi_14:SH.600519:K_DAY")
        assert result.compute_engine == "pandas"

    def test_fallback_engine_recorded(self, tracker):
        """fallback 引擎记录"""
        record = _make_record("factor:rsi_14:SH.600519:K_DAY", version=1, compute_engine="fallback")
        tracker.record_lineage(record)
        result = tracker.get_lineage("factor:rsi_14:SH.600519:K_DAY")
        assert result.compute_engine == "fallback"


# ────────── 处理步骤记录测试 ──────────


class TestProcessingSteps:
    """处理步骤记录测试"""

    def test_single_step_recorded(self, tracker):
        """单个处理步骤记录"""
        steps = [
            ProcessingStep(step_name="normalize", input_version=1, output_version=1, duration_ms=10),
        ]
        record = _make_record("asset1", version=1, steps=steps)
        tracker.record_lineage(record)
        result = tracker.get_lineage("asset1")
        assert len(result.processing_steps) == 1
        assert result.processing_steps[0].step_name == "normalize"
        assert result.processing_steps[0].duration_ms == 10

    def test_multiple_steps_recorded(self, tracker):
        """多个处理步骤记录"""
        steps = [
            ProcessingStep(step_name="normalize", input_version=1, output_version=1),
            ProcessingStep(step_name="validate", input_version=1, output_version=1),
            ProcessingStep(step_name="compute", input_version=1, output_version=1),
        ]
        record = _make_record("asset1", version=1, steps=steps)
        tracker.record_lineage(record)
        result = tracker.get_lineage("asset1")
        assert len(result.processing_steps) == 3

    def test_step_parameters(self, tracker):
        """步骤参数记录"""
        steps = [
            ProcessingStep(
                step_name="rsi_compute",
                input_version=1,
                output_version=1,
                parameters={"period": 14, "method": "wilder"},
            ),
        ]
        record = _make_record("asset1", version=1, steps=steps)
        tracker.record_lineage(record)
        result = tracker.get_lineage("asset1")
        assert result.processing_steps[0].parameters["period"] == 14
        assert result.processing_steps[0].parameters["method"] == "wilder"


# ────────── 质量评分记录测试 ──────────


class TestQualityScore:
    """质量评分记录测试"""

    def test_quality_score_recorded(self, tracker):
        """质量评分记录"""
        record = _make_record("asset1", version=1, quality_score=0.92)
        tracker.record_lineage(record)
        result = tracker.get_lineage("asset1")
        assert result.quality_score == 0.92

    def test_quality_issues_recorded(self, tracker):
        """质量问题记录"""
        record = _make_record("asset1", version=1, quality_score=0.7)
        record.quality_issues = ["missing_values", "outliers_detected"]
        tracker.record_lineage(record)
        result = tracker.get_lineage("asset1")
        assert len(result.quality_issues) == 2
        assert "missing_values" in result.quality_issues
        assert "outliers_detected" in result.quality_issues


# ────────── 并发安全测试 ──────────


class TestConcurrency:
    """并发安全测试"""

    def test_concurrent_records(self, tracker):
        """并发记录血缘"""
        errors = []

        def record_worker(start_id: int, count: int):
            try:
                for i in range(count):
                    record = _make_record(f"asset_{start_id}_{i}", version=1)
                    tracker.record_lineage(record)
            except Exception as e:
                errors.append(e)

        threads = []
        for t in range(5):
            thread = threading.Thread(target=record_worker, args=(t * 100, 20))
            threads.append(thread)
            thread.start()

        for thread in threads:
            thread.join()

        assert len(errors) == 0
        assert tracker.get_record_count() == 100  # 5 * 20

    def test_concurrent_read_write(self, tracker):
        """并发读写"""
        # 先写入一些数据
        for i in range(50):
            tracker.record_lineage(_make_record(f"asset_{i}", version=1))

        errors = []

        def writer():
            try:
                for i in range(20):
                    tracker.record_lineage(_make_record(f"new_asset_{i}", version=1))
            except Exception as e:
                errors.append(e)

        def reader():
            try:
                for i in range(20):
                    tracker.get_lineage(f"asset_{i % 50}")
                    tracker.get_upstream(f"asset_{i % 50}")
                    tracker.get_downstream(f"asset_{i % 50}")
            except Exception as e:
                errors.append(e)

        threads = []
        for _ in range(3):
            t1 = threading.Thread(target=writer)
            t2 = threading.Thread(target=reader)
            threads.extend([t1, t2])
            t1.start()
            t2.start()

        for t in threads:
            t.join()

        assert len(errors) == 0
