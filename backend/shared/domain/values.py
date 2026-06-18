"""
shared.domain.values — DDD 共享领域值对象。

定义跨边界上下文复用的值对象（不可变对象 + 值相等性）。
按 V2 架构调整：从 core/market_rules.py 和分散的枚举中提取。

- StockCode: 股票代码（A 股 / 港股 / 美股 统一表示）
- KLineType: K线周期类型（日/周/月/分钟）
- Period: 周期时间范围
- Market: 市场（沪/深/港/美）
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Tuple


class Market(str, Enum):
    """市场枚举。"""

    A_SHARE = "A_SHARE"      # A 股（沪/深）
    HK = "HK"                # 港股
    US = "US"                # 美股
    UNKNOWN = "UNKNOWN"

    @property
    def display_name(self) -> str:
        return {
            Market.A_SHARE: "A股",
            Market.HK: "港股",
            Market.US: "美股",
            Market.UNKNOWN: "未知",
        }[self]


class KLineType(str, Enum):
    """K线周期类型（与 futu API 命名保持一致）。

    命名空间与 futu.KLType 一一对应(完全匹配),便于在 futu_client.py 中
    `kl_map = {k: getattr(KLType, k) for k in _kl_candidates if hasattr(KLType, k)}` 安全映射。
    富途支持 13 个枚举;本类完整暴露 13 个,与 futu.KLType 等价。
    """

    # 日级及以上
    K_DAY = "K_DAY"
    K_WEEK = "K_WEEK"
    K_MON = "K_MON"
    K_QUARTER = "K_QUARTER"
    K_YEAR = "K_YEAR"
    # 分钟级
    K_1M = "K_1M"
    K_3M = "K_3M"
    K_5M = "K_5M"
    K_10M = "K_10M"
    K_15M = "K_15M"
    K_30M = "K_30M"
    K_60M = "K_60M"
    K_120M = "K_120M"

    @property
    def is_intraday(self) -> bool:
        """是否日内 K 线(1M/3M/5M/10M/15M/30M/60M/120M)。"""
        return self in {
            KLineType.K_1M, KLineType.K_3M, KLineType.K_5M, KLineType.K_10M,
            KLineType.K_15M, KLineType.K_30M, KLineType.K_60M, KLineType.K_120M,
        }

    @property
    def seconds(self) -> int:
        """K线周期对应的秒数。"""
        return {
            KLineType.K_DAY: 86400,
            KLineType.K_WEEK: 86400 * 7,
            KLineType.K_MON: 86400 * 30,
            KLineType.K_QUARTER: 86400 * 90,
            KLineType.K_YEAR: 86400 * 365,
            KLineType.K_1M: 60,
            KLineType.K_3M: 180,
            KLineType.K_5M: 300,
            KLineType.K_10M: 600,
            KLineType.K_15M: 900,
            KLineType.K_30M: 1800,
            KLineType.K_60M: 3600,
            KLineType.K_120M: 7200,
        }[self]


# 股票代码格式：
# - A 股：SH.600000 / SZ.000001
# - 港股：HK.00700
# - 美股：US.AAPL
_STOCK_CODE_PATTERN = re.compile(r"^(SH|SZ|HK|US)\.\d{6}$|^US\.[A-Z]{1,5}$")


@dataclass(frozen=True)
class StockCode:
    """股票代码值对象。

    Examples:
        >>> StockCode.from_futu("SH.600000")
        StockCode(market=<Market.A_SHARE: 'A_SHARE'>, code='SH.600000')
    """

    market: Market
    code: str  # futu 格式原始代码（含 SH./SZ. 前缀）

    def __post_init__(self) -> None:
        if not _STOCK_CODE_PATTERN.match(self.code):
            raise ValueError(f"无效的股票代码格式: {self.code}（期望 SH.600000 / SZ.000001 / HK.00700 / US.AAPL）")

    @classmethod
    def from_futu(cls, code: str) -> "StockCode":
        """从 futu 格式代码创建。"""
        if not _STOCK_CODE_PATTERN.match(code):
            raise ValueError(f"无效的股票代码格式: {code}")
        prefix = code.split(".")[0]
        market = {
            "SH": Market.A_SHARE,
            "SZ": Market.A_SHARE,
            "HK": Market.HK,
            "US": Market.US,
        }.get(prefix, Market.UNKNOWN)
        return cls(market=market, code=code)

    @property
    def short_code(self) -> str:
        """返回不带市场前缀的代码（如 '600000'）。"""
        return self.code.split(".")[-1]

    def __str__(self) -> str:
        return self.code


@dataclass(frozen=True)
class Period:
    """时间周期值对象（开始/结束日期）。"""

    start: str  # ISO 格式 YYYY-MM-DD
    end: str    # ISO 格式 YYYY-MM-DD

    def __post_init__(self) -> None:
        if self.start > self.end:
            raise ValueError(f"Period 起始日期 ({self.start}) 必须 ≤ 结束日期 ({self.end})")

    def contains(self, date_str: str) -> bool:
        return self.start <= date_str <= self.end

    def days(self) -> int:
        from datetime import date
        d1 = date.fromisoformat(self.start)
        d2 = date.fromisoformat(self.end)
        return (d2 - d1).days


__all__ = [
    "Market",
    "KLineType",
    "StockCode",
    "Period",
]
