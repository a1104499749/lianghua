"""
report 边界上下文实体（v2.7 DDD domains/report/entities.py）

v2 plan §2.3 ADR-004: report 独立边界上下文。
PnL/HTML 报告是核心交付，独立落点避免 backtest/services.py 臃肿。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional


class ReportType(str, Enum):
    """报告类型"""
    PNL = "pnl"                  # 损益归因报告
    POSITION = "position"        # 持仓分析
    TRADE = "trade"              # 交易记录
    BACKTEST = "backtest"        # 回测总结
    PORTFOLIO = "portfolio"      # 组合月度


class ReportFormat(str, Enum):
    """报告格式"""
    JSON = "json"
    HTML = "html"
    CSV = "csv"
    PDF = "pdf"


@dataclass
class ReportMetadata:
    """报告元数据（v2.7 report 实体）"""
    report_id: str
    report_type: ReportType
    title: str
    description: str = ""
    period_start: str = ""
    period_end: str = ""
    generated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    format: ReportFormat = ReportFormat.JSON
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ReportSection:
    """报告章节"""
    section_id: str
    title: str
    content: Dict[str, Any]
    order: int = 0


@dataclass
class Report:
    """报告聚合根（v2.7 report 核心实体）"""
    metadata: ReportMetadata
    sections: List[ReportSection] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    raw_data: Dict[str, Any] = field(default_factory=dict)

    def add_section(self, section: ReportSection) -> None:
        self.sections.append(section)
        self.sections.sort(key=lambda s: s.order)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "metadata": {
                "report_id": self.metadata.report_id,
                "report_type": self.metadata.report_type.value,
                "title": self.metadata.title,
                "description": self.metadata.description,
                "period_start": self.metadata.period_start,
                "period_end": self.metadata.period_end,
                "generated_at": self.metadata.generated_at,
                "format": self.metadata.format.value,
                "extra": self.metadata.extra,
            },
            "summary": self.summary,
            "sections": [
                {
                    "section_id": s.section_id,
                    "title": s.title,
                    "content": s.content,
                    "order": s.order,
                }
                for s in self.sections
            ],
            "raw_data": self.raw_data,
        }
