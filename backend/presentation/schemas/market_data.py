"""market_data API 请求/响应 schemas。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ConflictReportSchema(BaseModel):
    """K线冲突报告"""

    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    mismatched_rows: int = 0


class KLineDataPoint(BaseModel):
    """单条 K 线数据"""

    time_key: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    turnover: Optional[float] = None
    pe: Optional[float] = None

    model_config = {"extra": "allow"}


class KLineResponse(BaseModel):
    """K线查询统一响应（data 字段内容）"""

    code: str
    kline_type: str
    rows: List[KLineDataPoint] = Field(default_factory=list)
    count: int = 0
    truncated: bool = False
    requested_count: int = 0
    elapsed_ms: float = 0.0
    conflict: Optional[ConflictReportSchema] = None
    supported_factors: List[str] = Field(default_factory=list)
    kline_meta: Dict[str, Any] = Field(default_factory=dict)


class RealtimeSubscribeBody(BaseModel):
    """实时行情订阅请求体"""

    code: str
    subtypes: Optional[List[str]] = None


class RealtimeUnsubscribeBody(BaseModel):
    """实时行情取消订阅请求体"""

    code: str
    subtypes: Optional[List[str]] = None


class RealtimeSubscriptionResult(BaseModel):
    """实时行情订阅结果"""

    code: str
    subtypes: Optional[List[str]] = None
    opend_result: Any = None


class RealtimeUnsubscriptionResult(BaseModel):
    """实时行情取消订阅结果"""

    code: str
    opend_result: Any = None
