"""
report 仓储实现（v2.7 DDD infrastructure/report/repositories.py）

实现 domains/report/repositories.py 的 ReportRepository 接口。
持久化报告（SQLite + JSON 序列化）。

Report 实体结构：
- metadata: ReportMetadata（report_id/report_type/title/...）
- sections: List[ReportSection]
- summary: dict
- raw_data: dict
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import List, Optional

from domains.report.entities import (
    Report, ReportMetadata, ReportSection, ReportType, ReportFormat,
)


class InMemoryReportRepository:
    """内存报告仓储（测试用）"""

    def __init__(self):
        self._reports: dict[str, Report] = {}

    def save(self, report: Report) -> None:
        self._reports[report.metadata.report_id] = report

    def get(self, report_id: str) -> Optional[Report]:
        return self._reports.get(report_id)

    def list(self, report_type: Optional[str] = None, limit: int = 100) -> List[Report]:
        result = list(self._reports.values())
        if report_type is not None:
            result = [r for r in result if r.metadata.report_type.value == report_type]
        return result[-limit:]

    def delete(self, report_id: str) -> bool:
        return self._reports.pop(report_id, None) is not None


class SQLiteReportRepository:
    """SQLite 报告仓储（持久化整份报告为 JSON）"""

    def __init__(self, db_path: str = "data/reports.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS reports (
                    report_id TEXT PRIMARY KEY,
                    report_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT DEFAULT (datetime('now'))
                );
                CREATE INDEX IF NOT EXISTS idx_reports_type ON reports(report_type);
            """)
            conn.commit()

    def save(self, report: Report) -> None:
        report_id = report.metadata.report_id
        report_type = report.metadata.report_type.value
        title = report.metadata.title
        payload = json.dumps(report.to_dict(), ensure_ascii=False, default=str)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO reports (report_id, report_type, title, payload) "
                "VALUES (?,?,?,?)",
                (report_id, report_type, title, payload),
            )
            conn.commit()

    def get(self, report_id: str) -> Optional[Report]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT payload FROM reports WHERE report_id=?", (report_id,)
            ).fetchone()
        if row is None:
            return None
        return _dict_to_report(json.loads(row["payload"]))

    def list(self, report_type: Optional[str] = None, limit: int = 100) -> List[Report]:
        query = "SELECT payload FROM reports"
        params: list = []
        if report_type is not None:
            query += " WHERE report_type=?"
            params.append(report_type)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(query, params).fetchall()
        return [_dict_to_report(json.loads(r["payload"])) for r in rows]

    def delete(self, report_id: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute("DELETE FROM reports WHERE report_id=?", (report_id,))
            conn.commit()
            return cur.rowcount > 0


def _dict_to_report(d: dict) -> Report:
    """反序列化 dict → Report"""
    meta = d.get("metadata", {})
    metadata = ReportMetadata(
        report_id=meta.get("report_id", ""),
        report_type=ReportType(meta.get("report_type", "pnl")),
        title=meta.get("title", ""),
        description=meta.get("description", ""),
        period_start=meta.get("period_start", ""),
        period_end=meta.get("period_end", ""),
        generated_at=meta.get("generated_at", ""),
        format=ReportFormat(meta.get("format", "json")),
        extra=meta.get("extra", {}),
    )
    sections = [
        ReportSection(
            section_id=s.get("section_id", ""),
            title=s.get("title", ""),
            content=s.get("content", {}),
            order=s.get("order", 0),
        )
        for s in d.get("sections", [])
    ]
    return Report(
        metadata=metadata,
        sections=sections,
        summary=d.get("summary", {}),
        raw_data=d.get("raw_data", {}),
    )
