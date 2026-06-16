"""
shared.application — DDD 共享应用层。

按 V2 架构调整：
- dto.py: 跨上下文复用的 DTO（请求/响应数据对象）
"""
from .dto import PageRequest, PageResponse, TimeRange

__all__ = ["PageRequest", "PageResponse", "TimeRange"]
