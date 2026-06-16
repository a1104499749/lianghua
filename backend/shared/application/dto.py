"""
shared.application.dto — 跨上下文复用的基础 DTO。

- PageRequest: 通用分页请求（page/size）
- PageResponse: 通用分页响应（items/total/page/size）
- TimeRange: 通用时间范围（start/end）
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Generic, List, TypeVar

T = TypeVar("T")


@dataclass
class TimeRange:
    """通用时间范围。"""

    start: str  # ISO YYYY-MM-DD 或 datetime
    end: str


@dataclass
class PageRequest:
    """通用分页请求。"""

    page: int = 1
    size: int = 20

    def __post_init__(self) -> None:
        if self.page < 1:
            self.page = 1
        if self.size < 1 or self.size > 200:
            self.size = 20


@dataclass
class PageResponse(Generic[T]):
    """通用分页响应。"""

    items: List[T] = field(default_factory=list)
    total: int = 0
    page: int = 1
    size: int = 20

    @property
    def total_pages(self) -> int:
        if self.size == 0:
            return 0
        return (self.total + self.size - 1) // self.size


__all__ = ["TimeRange", "PageRequest", "PageResponse"]
