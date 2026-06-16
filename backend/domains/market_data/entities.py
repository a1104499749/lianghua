"""
市场数据上下文实体（v2.5 DDD domains/market_data/entities.py）
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class KLineType(str, Enum):
    """K线周期"""
    K_1M = "K_1M"
    K_5M = "K_5M"
    K_15M = "K_15M"
    K_30M = "K_30M"
    K_60M = "K_60M"
    K_DAY = "K_DAY"
    K_WEEK = "K_WEEK"
    K_MONTH = "K_MONTH"
    K_QUARTER = "K_QUARTER"
    K_YEAR = "K_YEAR"

    @classmethod
    def from_str(cls, s: str) -> "KLineType":
        s = (s or "").upper()
        # 兼容旧命名
        mapping = {
            "1M": cls.K_1M, "5M": cls.K_5M, "15M": cls.K_15M, "30M": cls.K_30M,
            "60M": cls.K_60M, "DAY": cls.K_DAY, "WEEK": cls.K_WEEK, "MONTH": cls.K_MONTH,
        }
        return mapping.get(s, cls.K_DAY) if s in mapping else cls(s)


class AdjustType(str, Enum):
    """复权类型"""
    NONE = "NONE"           # 不复权
    QFQ = "QFQ"             # 前复权
    HFQ = "HFQ"             # 后复权


class Market(str, Enum):
    """市场"""
    SH = "SH"  # 沪市
    SZ = "SZ"  # 深市
    HK = "HK"  # 港股
    US = "US"  # 美股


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
