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

v3.0 持久化：SQLite 存储（data/quant_cache.db 同库，lineage 表），重启不丢失。
"""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional, Protocol

logger = logging.getLogger(__name__)


class SourceType(str, Enum):
    """数据来源类型。"""

    RAW_DATA = "raw_data"
    COMPUTED = "computed"
    MANUAL = "manual"


@dataclass
class ProcessingStep:
    """处理步骤。"""

    name: str
    engine: Optional[str] = None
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
    computed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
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
    """血缘追踪器实现（SQLite 持久化，同库 data/quant_cache.db）。

    表结构：
    - lineage_records: 血缘主表
    - lineage_upstream: 上游资产关联表
    - lineage_steps: 处理步骤表
    - lineage_issues: 质量问题表
    """

    def __init__(self, db_path: str = "data/quant_cache.db") -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        self._mem_conn: Optional[sqlite3.Connection] = None
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        if self.db_path == ":memory:":
            if self._mem_conn is None:
                self._mem_conn = sqlite3.connect(":memory:", timeout=10, check_same_thread=False)
                self._mem_conn.execute("PRAGMA journal_mode=MEMORY")
                self._mem_conn.execute("PRAGMA foreign_keys=ON")
                self._mem_conn.row_factory = sqlite3.Row
            return self._mem_conn
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS lineage_records (
                    lineage_id TEXT PRIMARY KEY,
                    asset_id TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 0,
                    source_type TEXT NOT NULL,
                    compute_engine TEXT,
                    computed_at TEXT NOT NULL,
                    compute_duration_ms REAL NOT NULL DEFAULT 0,
                    quality_score REAL NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_lineage_asset ON lineage_records(asset_id);

                CREATE TABLE IF NOT EXISTS lineage_upstream (
                    lineage_id TEXT NOT NULL,
                    upstream_asset_id TEXT NOT NULL,
                    upstream_version INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (lineage_id) REFERENCES lineage_records(lineage_id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_lineage_upstream ON lineage_upstream(upstream_asset_id);

                CREATE TABLE IF NOT EXISTS lineage_steps (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    lineage_id TEXT NOT NULL,
                    step_name TEXT NOT NULL,
                    engine TEXT,
                    duration_ms REAL NOT NULL DEFAULT 0,
                    detail TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (lineage_id) REFERENCES lineage_records(lineage_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS lineage_issues (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    lineage_id TEXT NOT NULL,
                    issue TEXT NOT NULL,
                    FOREIGN KEY (lineage_id) REFERENCES lineage_records(lineage_id) ON DELETE CASCADE
                );
            """)

    def record_lineage(self, record: LineageRecord) -> None:
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    """INSERT INTO lineage_records
                       (lineage_id, asset_id, version, source_type, compute_engine,
                        computed_at, compute_duration_ms, quality_score)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        record.lineage_id,
                        record.asset_id,
                        record.version,
                        record.source_type.value,
                        record.compute_engine,
                        record.computed_at.isoformat(),
                        record.compute_duration_ms,
                        record.quality_score,
                    ),
                )
                for upstream_id, upstream_ver in record.upstream_assets:
                    conn.execute(
                        "INSERT INTO lineage_upstream (lineage_id, upstream_asset_id, upstream_version) VALUES (?, ?, ?)",
                        (record.lineage_id, upstream_id, upstream_ver),
                    )
                for step in record.processing_steps:
                    conn.execute(
                        "INSERT INTO lineage_steps (lineage_id, step_name, engine, duration_ms, detail) VALUES (?, ?, ?, ?, ?)",
                        (record.lineage_id, step.name, step.engine, step.duration_ms, step.detail),
                    )
                for issue in record.quality_issues:
                    conn.execute(
                        "INSERT INTO lineage_issues (lineage_id, issue) VALUES (?, ?)",
                        (record.lineage_id, issue),
                    )
            logger.debug(
                "[lineage] 记录 %s v%d (source=%s, upstream=%d, %.1fms, q=%.1f)",
                record.asset_id,
                record.version,
                record.source_type.value,
                len(record.upstream_assets),
                record.compute_duration_ms,
                record.quality_score,
            )

    def get_lineage(self, asset_id: str) -> list[LineageRecord]:
        with self._lock:
            with self._connect() as conn:
                rows = conn.execute(
                    "SELECT * FROM lineage_records WHERE asset_id = ? ORDER BY computed_at DESC",
                    (asset_id,),
                ).fetchall()

                records: list[LineageRecord] = []
                for row in rows:
                    lineage_id = row["lineage_id"]

                    up_rows = conn.execute(
                        "SELECT upstream_asset_id, upstream_version FROM lineage_upstream WHERE lineage_id = ?",
                        (lineage_id,),
                    ).fetchall()
                    upstream = [(r["upstream_asset_id"], r["upstream_version"]) for r in up_rows]

                    step_rows = conn.execute(
                        "SELECT step_name, engine, duration_ms, detail FROM lineage_steps WHERE lineage_id = ? ORDER BY id",
                        (lineage_id,),
                    ).fetchall()
                    steps = [
                        ProcessingStep(
                            name=r["step_name"],
                            engine=r["engine"],
                            duration_ms=r["duration_ms"],
                            detail=r["detail"],
                        )
                        for r in step_rows
                    ]

                    issue_rows = conn.execute(
                        "SELECT issue FROM lineage_issues WHERE lineage_id = ?",
                        (lineage_id,),
                    ).fetchall()
                    issues = [r["issue"] for r in issue_rows]

                    try:
                        computed_at = datetime.fromisoformat(row["computed_at"])
                    except (ValueError, TypeError):
                        computed_at = datetime.now(timezone.utc)

                    records.append(LineageRecord(
                        lineage_id=lineage_id,
                        asset_id=row["asset_id"],
                        version=row["version"],
                        source_type=SourceType(row["source_type"]),
                        upstream_assets=upstream,
                        processing_steps=steps,
                        compute_engine=row["compute_engine"],
                        computed_at=computed_at,
                        compute_duration_ms=row["compute_duration_ms"],
                        quality_score=row["quality_score"],
                        quality_issues=issues,
                    ))
                return records

    def get_downstream_impact(self, asset_id: str) -> list[str]:
        """影响分析：查找所有血缘记录中，上游包含该资产的资产ID列表。"""
        with self._lock:
            with self._connect() as conn:
                rows = conn.execute(
                    """SELECT DISTINCT lr.asset_id
                       FROM lineage_records lr
                       JOIN lineage_upstream lu ON lr.lineage_id = lu.lineage_id
                       WHERE lu.upstream_asset_id = ?""",
                    (asset_id,),
                ).fetchall()
                return [r["asset_id"] for r in rows]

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
