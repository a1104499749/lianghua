"""市场数据上下文（v2.8 DDD domains/market_data/）

v2.8 变更：MarketRules 已抽到 shared.domain.market_rules（Shared Kernel）。
        仍从此处 re-export 以保持向后兼容。

v2.9（2026-06-22）：仓储接口 ABC → Protocol 迁移，去掉 I 前缀（P1-7）。
"""
from .entities import KLine, Stock, StockCode
from .services import MarketDataService, MarketRules
from .repositories import MarketDataRepository

__all__ = [
    "KLine", "Stock", "StockCode",
    "MarketDataService", "MarketRules", "MarketDataRepository",
]
