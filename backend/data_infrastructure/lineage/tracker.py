"""血缘追踪器接口与实现。

记录每条数据的"前世今生"：
- 数据从哪来（上游资产 + 版本）
- 经过哪些处理步骤
- 用什么引擎计算（talib/pandas/fallback）
- 何时计算、耗时多少
- 质量评分

三大查询场景：
1. 溯源查询：数据从哪来
2. 影响分析：数据变了影响什么
3. 版本对比：两版差异
"""
from __future__ import annotations

import logging
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Protocol

logger = logging.getLogger(__name__)


class SourceType(str, Enum):
    """数据来源类型。"""

    RAW_DATA = "raw_data"    # 原始数据（富途 API）
    COMPUTED = "computed"    # 计算生成（因子/信号）
    MANUAL = "manual"        # 手动导入


@dataclass
class ProcessingStep:
    """处理步骤。"""

    name: str               # 步骤名（fetch/validate/compute/cache_write）
    engine: Optional[str] = None  # talib/pandas/fallback
    duration_ms: float = 0.0
    detail: str = ""


@dataclass
class LineageRecord:
    """血缘记录。"""

    lineage_id: str
    asset_id: str
    version: int
    source_type: SourceType
    upstream_assets: list[tuple[str, int]] = field(default_factory=list)
    processing_steps: list[ProcessingStep] = field(default_factory=list)
    compute_engine: Optional[str] = None
    computed_at: datetime = field(default_factory=datetime.now)
    compute_duration_ms: float = 0.0
    quality_score: float = 0.0
    quality_issues: list[str] = field(default_factory=list)


class LineageTracker(Protocol):
    """血缘追踪器接口。"""

    def record_lineage(self, record: LineageRecord) -> None:
        """记录血缘"""
        ...

    def get_lineage(self, asset_id: str) -> list[LineageRecord]:
        """溯源查询：获取资产的所有血缘记录"""
        ...

    def get_downstream_impact(self, asset_id: str) -> list[str]:
        """影响分析：获取受影响的下游资产"""
        ...

    def compare_versions(
        self, asset_id: str, version_a: int, version_b: int
    ) -> dict:
        """版本对比"""
        ...


class LineageTrackerImpl:
    """血缘追踪器实现（内存存储，后续可扩展 SQLite 持久化）。"""

    def __init__(self) -> None:
        self._records: dict[str, list[LineageRecord]] = {}
        self._lock = threading.Lock()

    def record_lineage(self, record: LineageRecord) -> None:
        with self._lock:
            self._records.setdefault(record.asset_id, []).append(record)
            logger.debug(
                "[lineage] 记录 %s v%d (source=%s, upstream=%d, %.1fms)",
                record.asset_id,
                record.version,
                record.source_type.value,
                len(record.upstream_assets),
                record.compute_duration_ms,
            )

    def get_lineage(self, asset_id: str) -> list[LineageRecord]:
        with self._lock:
            return list(self._records.get(asset_id, []))

    def get_downstream_impact(self, asset_id: str) -> list[str]:
        """影响分析：遍历所有血缘记录，找出上游包含此资产的记录。"""
        with self._lock:
            impacted: list[str] = []
            for record_asset_id, records in self._records.items():
                for record in records:
                    for upstream_id, _ in record.upstream_assets:
                        if upstream_id == asset_id:
                            if record_asset_id not in impacted:
                                impacted.append(record_asset_id)
                            break
            return impacted

    def compare_versions(
        self, asset_id: str, version_a: int, version_b: int
    ) -> dict:
        records = self.get_lineage(asset_id)
        rec_a = next((r for r in records if r.version == version_a), None)
        rec_b = next((r for r in records if r.version == version_b), None)

        if rec_a is None or rec_b is None:
            return {"error": "版本不存在"}

        return {
            "asset_id": asset_id,
            "version_a": version_a,
            "version_b": version_b,
            "compute_engine_a": rec_a.compute_engine,
            "compute_engine_b": rec_b.compute_engine,
            "duration_a_ms": rec_a.compute_duration_ms,
            "duration_b_ms": rec_b.compute_duration_ms,
            "quality_a": rec_a.quality_score,
            "quality_b": rec_b.quality_score,
            "upstream_a": rec_a.upstream_assets,
            "upstream_b": rec_b.upstream_assets,
        }

    @staticmethod
    def make_lineage_id() -> str:
        """生成唯一血缘 ID。"""
        return str(uuid.uuid4())
