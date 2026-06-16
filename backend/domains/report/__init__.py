"""
report 边界上下文入口（v2.7 DDD domains/report/__init__.py）

v2 plan §2.3 ADR-004: report 独立边界上下文。
"""
from .entities import (
    Report, ReportMetadata, ReportSection,
    ReportType, ReportFormat,
)
from .repositories import ReportRepository
from .services import (
    PnLReportGenerator, PositionReportGenerator, TradeReportGenerator,
    HTMLReportRenderer,
)

__all__ = [
    # entities
    "Report", "ReportMetadata", "ReportSection",
    "ReportType", "ReportFormat",
    # repositories
    "ReportRepository",
    # services
    "PnLReportGenerator", "PositionReportGenerator", "TradeReportGenerator",
    "HTMLReportRenderer",
]
