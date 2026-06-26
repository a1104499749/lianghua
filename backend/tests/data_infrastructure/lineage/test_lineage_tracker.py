"""血缘追踪器测试。"""
from __future__ import annotations

import pytest

from data_infrastructure.lineage.tracker import (
    LineageRecord,
    LineageTrackerImpl,
    ProcessingStep,
    SourceType,
)


class TestLineageTracker:
    """血缘追踪器测试。"""

    @pytest.fixture
    def tracker(self) -> LineageTrackerImpl:
        return LineageTrackerImpl(db_path=":memory:")

    def test_record_and_get(self, tracker: LineageTrackerImpl) -> None:
        """记录与查询。"""
        record = LineageRecord(
            lineage_id=LineageTrackerImpl.make_lineage_id(),
            asset_id="kline:SH.600519:K_DAY",
            version=1,
            source_type=SourceType.RAW_DATA,
            compute_duration_ms=50.0,
            quality_score=98.0,
        )
        tracker.record_lineage(record)

        records = tracker.get_lineage("kline:SH.600519:K_DAY")
        assert len(records) == 1
        assert records[0].version == 1

    def test_downstream_impact(self, tracker: LineageTrackerImpl) -> None:
        """影响分析。"""
        # K 线 v1
        tracker.record_lineage(
            LineageRecord(
                lineage_id=LineageTrackerImpl.make_lineage_id(),
                asset_id="kline:SH.600519:K_DAY",
                version=1,
                source_type=SourceType.RAW_DATA,
            )
        )
        # 因子依赖 K 线
        tracker.record_lineage(
            LineageRecord(
                lineage_id=LineageTrackerImpl.make_lineage_id(),
                asset_id="factor:SH.600519:K_DAY:rsi_14",
                version=1,
                source_type=SourceType.COMPUTED,
                upstream_assets=[("kline:SH.600519:K_DAY", 1)],
            )
        )

        impacted = tracker.get_downstream_impact("kline:SH.600519:K_DAY")
        assert "factor:SH.600519:K_DAY:rsi_14" in impacted

    def test_compare_versions(self, tracker: LineageTrackerImpl) -> None:
        """版本对比。"""
        for v in [1, 2]:
            tracker.record_lineage(
                LineageRecord(
                    lineage_id=LineageTrackerImpl.make_lineage_id(),
                    asset_id="kline:SH.600519:K_DAY",
                    version=v,
                    source_type=SourceType.RAW_DATA,
                    compute_duration_ms=50.0 * v,
                    quality_score=90.0 + v,
                )
            )

        result = tracker.compare_versions(
            "kline:SH.600519:K_DAY", 1, 2
        )
        assert result["version_a"] == 1
        assert result["version_b"] == 2
        assert result["duration_a_ms"] == 50.0
        assert result["duration_b_ms"] == 100.0
