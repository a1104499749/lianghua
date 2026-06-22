"""
实时 tick → K 线聚合测试（v2.2.1）

验证：
- QUOTE 累计 volume 能正确转换为当前 bar 增量。
- TICKER 单笔 volume 直接累加。
- K_1M / K_DAY 同时聚合。
- 跨 bar 时自动开新 bar。
"""
from datetime import datetime, timezone

import pytest

from domains.market_data.entities import RealtimeTick
from domains.market_data.realtime_aggregation import RealtimeKlineAggregator
from infrastructure.market_data.realtime_repositories import InMemoryRealtimeMarketDataRepository


def _tick(
    code: str,
    ts_ms: int,
    price: float,
    volume: int,
    turnover: float = 0.0,
    subtype: str = "QUOTE",
) -> RealtimeTick:
    return RealtimeTick(
        code=code,
        timestamp_ms=ts_ms,
        last_price=price,
        volume=volume,
        turnover=turnover,
        direction="neutral",
        raw={},
        subtype=subtype,
    )


def _ts(year, month, day, hour=0, minute=0, second=0) -> int:
    dt = datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


class TestRealtimeKlineAggregation:
    def test_quote_cumulative_volume_converted_to_delta(self):
        repo = InMemoryRealtimeMarketDataRepository()
        agg = RealtimeKlineAggregator(repo)

        t1 = _ts(2026, 6, 22, 10, 0, 0)
        # QUOTE 快照 volume 为当日累计：10000, 12000
        agg.on_tick(_tick("SH.600000", t1, price=10.0, volume=10000, subtype="QUOTE"))
        agg.on_tick(_tick("SH.600000", t1 + 3000, price=10.1, volume=12000, subtype="QUOTE"))

        k1m = repo.get_latest_kline("SH.600000", "K_1M")
        assert k1m is not None
        assert k1m.ktype == "K_1M"
        assert k1m.close == 10.1
        assert k1m.high == 10.1
        assert k1m.low == 10.0
        assert k1m.volume == 2000

    def test_ticker_volume_accumulated_directly(self):
        repo = InMemoryRealtimeMarketDataRepository()
        agg = RealtimeKlineAggregator(repo)

        t1 = _ts(2026, 6, 22, 10, 5, 0)
        agg.on_tick(_tick("SH.600000", t1, price=20.0, volume=100, subtype="TICKER"))
        agg.on_tick(_tick("SH.600000", t1 + 500, price=20.1, volume=200, subtype="TICKER"))

        k1m = repo.get_latest_kline("SH.600000", "K_1M")
        assert k1m is not None
        assert k1m.volume == 300
        assert k1m.close == 20.1

    def test_new_bar_resets_quote_base(self):
        repo = InMemoryRealtimeMarketDataRepository()
        agg = RealtimeKlineAggregator(repo)

        t1 = _ts(2026, 6, 22, 10, 10, 0)
        t2 = _ts(2026, 6, 22, 10, 11, 0)
        agg.on_tick(_tick("SH.600000", t1, price=15.0, volume=50000, subtype="QUOTE"))
        agg.on_tick(_tick("SH.600000", t1 + 1000, price=15.1, volume=51000, subtype="QUOTE"))
        agg.on_tick(_tick("SH.600000", t2, price=15.2, volume=52000, subtype="QUOTE"))

        unique_keys = {k.time_key for k in repo._klines if k.code == "SH.600000" and k.ktype == "K_1M"}
        assert len(unique_keys) == 2
        bar_1010 = repo.get_latest_kline("SH.600000", "K_1M")
        assert bar_1010 is not None
        assert bar_1010.time_key == "2026-06-22T10:11:00"
        assert bar_1010.volume == 0  # 新 bar 第一笔 delta 为 0

    def test_k_day_aggregated_alongside_k_1m(self):
        repo = InMemoryRealtimeMarketDataRepository()
        agg = RealtimeKlineAggregator(repo)

        t1 = _ts(2026, 6, 22, 10, 30, 0)
        agg.on_tick(_tick("HK.00700", t1, price=300.0, volume=1000000, subtype="QUOTE"))
        agg.on_tick(_tick("HK.00700", t1 + 3000, price=301.0, volume=1100000, subtype="QUOTE"))

        day = repo.get_latest_kline("HK.00700", "K_DAY")
        assert day is not None
        assert day.ktype == "K_DAY"
        assert day.time_key == "2026-06-22"
        assert day.volume == 100000
        assert day.close == 301.0

    def test_zero_or_negative_price_ignored(self):
        repo = InMemoryRealtimeMarketDataRepository()
        agg = RealtimeKlineAggregator(repo)

        t1 = _ts(2026, 6, 22, 11, 0, 0)
        agg.on_tick(_tick("SH.600000", t1, price=0.0, volume=100, subtype="TICKER"))
        assert repo.get_latest_kline("SH.600000", "K_1M") is None
