"""
report 边界上下文 - 仓储协议（v2.7 DDD domains/report/repositories.py）

报告结果可持久化为 JSON / HTML / 文件。
"""
from __future__ import annotations

from typing import Protocol, List, Optional
from .entities import Report


class ReportRepository(Protocol):
    """报告仓储接口"""

    def save(self, report: Report) -> None: ...
    def get(self, report_id: str) -> Optional[Report]: ...
    def list(self, report_type: Optional[str] = None, limit: int = 100) -> List[Report]: ...
    def delete(self, report_id: str) -> bool: ...
