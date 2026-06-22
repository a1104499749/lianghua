"""
富途推送 handlers(v2.1 方式 C)

把 OpenD 推送数据解析为 DDD 实体 RealtimeTick,通过 sink 批量落盘 + 广播.
"""
from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .sink import RealtimeSink

logger = logging.getLogger(__name__)


def _now_ms() -> int:
    return int(time.time() * 1000)


def _parse_timestamp_ms(raw: dict) -> int:
    """优先使用推送中的 server_timestamp 或 update_time,否则取本地时间"""
    ts = raw.get("server_timestamp") or raw.get("update_time")
    if ts:
        try:
            ts = int(ts)
            if ts < 1_000_000_000_000:
                return ts * 1000
            return ts
        except (ValueError, TypeError):
            pass
    return _now_ms()


def _row_to_dict(row: Any) -> dict:
    """把 DataFrame row 或 dict 转成普通 dict"""
    if isinstance(row, dict):
        return row
    try:
        return dict(row)
    except Exception:
        return {}


try:
    from futu import StockQuoteHandlerBase, TickerHandlerBase, OrderBookHandlerBase, RET_OK
    _HAS_FUTU_HANDLERS = True
except ImportError as _e:
    # P2-2 修复：futu 不可用时不再静默降级为 object（会导致 super().on_recv_rsp() 崩溃）。
    # 改为定义一个会在实例化时抛错的基础类，让问题在启动时暴露而非运行时崩溃。
    _FUTU_IMPORT_ERROR = _e
    _HAS_FUTU_HANDLERS = False
    RET_OK = 0

    class _FutuHandlerUnavailable:
        """futu-api 未安装时的占位基类

        实例化时抛 ImportError，确保问题在 handler 工厂创建时立即暴露，
        而非等到 on_recv_rsp 调用 super() 时才 AttributeError。
        """

        def __init__(self, *args, **kwargs):
            raise ImportError(
                "futu-api 未安装，无法创建实时推送 handler。"
                "请执行 `pip install futu-api` 或确认运行环境依赖完整。"
            ) from _FUTU_IMPORT_ERROR

        def on_recv_rsp(self, rsp_pb):  # pragma: no cover - 不会执行到此处
            raise ImportError("futu-api unavailable") from _FUTU_IMPORT_ERROR

    StockQuoteHandlerBase = _FutuHandlerUnavailable
    TickerHandlerBase = _FutuHandlerUnavailable
    OrderBookHandlerBase = _FutuHandlerUnavailable


class QuoteHandler(StockQuoteHandlerBase):
    """实时报价 handler"""

    def __init__(self, sink: "RealtimeSink"):
        super().__init__()
        self.sink = sink

    def on_recv_rsp(self, rsp_pb: Any) -> tuple[int, Any]:
        ret, data = super().on_recv_rsp(rsp_pb)
        if ret != RET_OK:
            return ret, data
        for _, row in data.iterrows():
            raw = _row_to_dict(row)
            tick = self._parse_quote_row(raw)
            self.sink.enqueue(tick)
        return ret, data

    def _parse_quote_row(self, raw: dict) -> Any:
        from domains.market_data.entities import RealtimeTick, TickDirection
        code = str(raw.get("code", ""))
        last_price = float(raw.get("last_price", 0) or 0)
        volume = int(raw.get("volume", 0) or 0)
        turnover = float(raw.get("turnover", 0) or 0)
        # v2.2.1: QUOTE 快照包含日内 OHLC，直接解析减少前端再计算
        open_price = float(raw.get("open_price", 0) or raw.get("open", 0) or 0)
        high_price = float(raw.get("high_price", 0) or raw.get("high", 0) or 0)
        low_price = float(raw.get("low_price", 0) or raw.get("low", 0) or 0)
        prev_close = float(raw.get("prev_close", 0) or raw.get("prev_close_price", 0) or 0)
        return RealtimeTick(
            code=code,
            timestamp_ms=_parse_timestamp_ms(raw),
            last_price=last_price,
            volume=volume,
            turnover=turnover,
            direction=TickDirection.NEUTRAL.value,
            raw=raw,
            open_price=open_price,
            high_price=high_price,
            low_price=low_price,
            prev_close=prev_close,
            subtype="QUOTE",
        )


class TickerHandler(TickerHandlerBase):
    """逐笔成交 handler"""

    def __init__(self, sink: "RealtimeSink"):
        super().__init__()
        self.sink = sink

    def on_recv_rsp(self, rsp_pb: Any) -> tuple[int, Any]:
        ret, data = super().on_recv_rsp(rsp_pb)
        if ret != RET_OK:
            return ret, data
        for _, row in data.iterrows():
            raw = _row_to_dict(row)
            tick = self._parse_ticker_row(raw)
            self.sink.enqueue(tick)
        return ret, data

    def _parse_ticker_row(self, raw: dict) -> Any:
        from domains.market_data.entities import RealtimeTick, TickDirection
        code = str(raw.get("code", ""))
        price = float(raw.get("price", 0) or raw.get("last_price", 0) or 0)
        volume = int(raw.get("volume", 0) or 0)
        turnover = float(raw.get("turnover", 0) or 0)
        t = str(raw.get("type", "")).lower()
        if t in ("buy", "b"):
            direction = TickDirection.BUY.value
        elif t in ("sell", "s"):
            direction = TickDirection.SELL.value
        else:
            direction = TickDirection.NEUTRAL.value
        return RealtimeTick(
            code=code,
            timestamp_ms=_parse_timestamp_ms(raw),
            last_price=price,
            volume=volume,
            turnover=turnover,
            direction=direction,
            raw=raw,
            subtype="TICKER",
        )


class OrderBookHandler(OrderBookHandlerBase):
    """五档盘口 handler

    富途 ORDER_BOOK 推送包含买卖五档价格和数量。
    解析后存入 repo 并广播给前端。
    """

    def __init__(self, sink: "RealtimeSink"):
        super().__init__()
        self.sink = sink

    def on_recv_rsp(self, rsp_pb: Any) -> tuple[int, Any]:
        ret, data = super().on_recv_rsp(rsp_pb)
        if ret != RET_OK:
            return ret, data
        # ORDER_BOOK 推送 data 是 dict（不是 DataFrame）
        raw = data if isinstance(data, dict) else _row_to_dict(data)
        order_book = self._parse_order_book(raw)
        if order_book is not None:
            self.sink.enqueue_order_book(order_book)
        return ret, data

    @staticmethod
    def _parse_order_book(raw: dict) -> Any:
        from domains.market_data.entities import RealtimeOrderBook
        code = str(raw.get("code", ""))
        if not code:
            return None

        # 富途 ORDER_BOOK 推送格式: Bid/Ask 为 list[dict]
        bid_raw = raw.get("Bid", []) or raw.get("bid", [])
        ask_raw = raw.get("Ask", []) or raw.get("ask", [])

        def _parse_level(item: Any) -> dict:
            """解析单档买卖盘数据"""
            if isinstance(item, dict):
                return {
                    "price": float(item.get("price", 0) or item.get("Price", 0) or 0),
                    "volume": int(item.get("volume", 0) or item.get("Volume", 0) or item.get("qty", 0) or 0),
                }
            # list/tuple: [price, volume]
            try:
                return {"price": float(item[0]), "volume": int(item[1])}
            except (IndexError, TypeError, ValueError):
                return {"price": 0.0, "volume": 0}

        bid = [_parse_level(item) for item in bid_raw[:5]]
        ask = [_parse_level(item) for item in ask_raw[:5]]

        return RealtimeOrderBook(
            code=code,
            timestamp_ms=_parse_timestamp_ms(raw),
            bid=bid,
            ask=ask,
            raw=raw,
        )


# ===== v2.2: 热更工厂函数 =====

# 声明本模块支持的 SubType 列表（供 HandlerRegistry 使用）
HANDLER_SUBTYPES = ["QUOTE", "TICKER", "ORDER_BOOK"]


def create_handler(subtype: str, sink: "RealtimeSink") -> Any:
    """统一工厂函数：根据 subtype 名称创建对应 handler

    HandlerRegistry.reload_all() 调用此函数重建 handler 实例。
    新增 handler 类型时只需在此处添加映射。
    """
    mapping = {
        "QUOTE": QuoteHandler,
        "TICKER": TickerHandler,
        "ORDER_BOOK": OrderBookHandler,
    }
    cls = mapping.get(subtype)
    if cls is None:
        raise ValueError("Unknown handler subtype: %s" % subtype)
    return cls(sink)


# 备选：也可以暴露独立工厂函数（HandlerRegistry 两种方式都支持）
def create_quote_handler(sink: "RealtimeSink") -> QuoteHandler:
    return QuoteHandler(sink)


def create_ticker_handler(sink: "RealtimeSink") -> TickerHandler:
    return TickerHandler(sink)


def create_order_book_handler(sink: "RealtimeSink") -> OrderBookHandler:
    return OrderBookHandler(sink)
