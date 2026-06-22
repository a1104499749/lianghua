"""
市场数据上下文实体（v2.5 DDD domains/market_data/entities.py）

设计原则:
- KLineType 等原子值对象由 shared.domain.values 统一定义,本文件不重复定义。
- Market 在本文件定义 SH/SZ 单市场(沪/深),与 shared.domain.Market(A_SHARE/HK/US/UNKNOWN)是
  不同抽象层:本处面向"交易所",shared 面向"市场大类",不互相取代。
- 业务实体(KLine / Stock)在本文件内定义。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class AdjustType(str, Enum):
    """复权类型"""
    NONE = "NONE"
    QFQ = "QFQ"
    HFQ = "HFQ"


class TickDirection(str, Enum):
    """逐笔方向"""
    BUY = "buy"
    SELL = "sell"
    NEUTRAL = "neutral"


class Market(str, Enum):
    """交易所市场(沪/深/港/美)"""
    SH = "SH"
    SZ = "SZ"
    HK = "HK"
    US = "US"


@dataclass(frozen=True)
class StockCode:
    """股票代码值对象"""
    code: str
    market: Market

    def __post_init__(self):
        if not self.code:
            raise ValueError("code cannot be empty")

    @classmethod
    def parse(cls, code: str) -> "StockCode":
        """从 "SH.601138" 格式解析"""
        if "." in code:
            market_str, raw = code.split(".", 1)
        elif code.upper().startswith(("SH", "SZ", "HK", "US")):
            market_str = code[:2].upper()
            raw = code[3:] if len(code) > 3 else code[2:]
        else:
            market_str = "SH"
            raw = code
        return cls(code=raw, market=Market(market_str.upper()))

    def __str__(self) -> str:
        return f"{self.market.value}.{self.code}"


@dataclass
class KLine:
    """单根 K 线数据"""
    time_key: str
    code: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    turnover: float = 0.0
    kline_type: str = "K_DAY"
    adjust_type: str = "NONE"

    @property
    def datetime(self) -> Optional[datetime]:
        try:
            return datetime.fromisoformat(self.time_key)
        except (ValueError, TypeError):
            return None


@dataclass
class Stock:
    """股票实体"""
    code: str
    name: str
    market: str
    lot_size: int = 100
    is_active: bool = True
    industry: Optional[str] = None
    list_date: Optional[str] = None


class PrefetchStatus(str, Enum):
    """分层预取任务状态"""
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


@dataclass
class TieredPrefetchTask:
    """K 线分层预取任务实体"""
    task_id: str
    code: str
    target_kline_type: str
    adjust: str
    status: PrefetchStatus
    progress: float = 0.0
    message: str = ""
    daily_rows: int = 0
    minute_total_rows: int = 0
    segments_done: int = 0
    segments_total: int = 0
    error: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "code": self.code,
            "target_kline_type": self.target_kline_type,
            "adjust": self.adjust,
            "status": self.status.value,
            "progress": round(self.progress, 4),
            "message": self.message,
            "daily_rows": self.daily_rows,
            "minute_total_rows": self.minute_total_rows,
            "segments_done": self.segments_done,
            "segments_total": self.segments_total,
            "error": self.error,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class RealtimeTick:
    """单条实时推送报价/逐笔(DDD 实体)

    v2.2.1 扩展：QUOTE 推送包含日内 high/low/open/prev_close，
    用于前端直接更新最后一根 K 线的完整 OHLC，避免累计 volume 重复累加。
    """
    code: str
    timestamp_ms: int
    last_price: float
    volume: int
    turnover: float
    direction: str
    raw: dict
    open_price: float = 0.0
    high_price: float = 0.0
    low_price: float = 0.0
    prev_close: float = 0.0
    subtype: str = "QUOTE"  # QUOTE / TICKER / ORDER_BOOK 等

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "timestamp_ms": self.timestamp_ms,
            "last_price": self.last_price,
            "volume": self.volume,
            "turnover": self.turnover,
            "direction": self.direction,
            "open_price": self.open_price,
            "high_price": self.high_price,
            "low_price": self.low_price,
            "prev_close": self.prev_close,
            "subtype": self.subtype,
        }


@dataclass
class RealtimeKline:
    """实时合成的单根 K 线(DDD 实体)"""
    code: str
    ktype: str
    time_key: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    turnover: float = 0.0

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "ktype": self.ktype,
            "time_key": self.time_key,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "turnover": self.turnover,
        }


@dataclass
class RealtimeOrderBook:
    """实时五档盘口(DDD 实体)

    富途 ORDER_BOOK 推送数据，包含买卖五档价格和数量。
    """
    code: str
    timestamp_ms: int
    # 买盘五档: [(price, volume), ...]
    bid: list[dict] = field(default_factory=list)
    # 卖盘五档: [(price, volume), ...]
    ask: list[dict] = field(default_factory=list)
    raw: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "timestamp_ms": self.timestamp_ms,
            "bid": self.bid,
            "ask": self.ask,
        }
