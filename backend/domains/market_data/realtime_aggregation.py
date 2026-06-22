"""
实时 tick → K 线聚合服务（v2.2.1）

职责：将 QUOTE/TICKER 等实时 tick 聚合成 K_1M / K_DAY 级别的 RealtimeKline，
      写入实时 K 线缓存表，供前端直接拉取或对照历史 K 线。

设计约束：
- 不依赖 core/，纯领域逻辑。
- volume 语义：QUOTE 推送为当日累计成交量，需计算自当前 bar 起始以来的增量；
  TICKER 为单笔成交量，直接累加。
- turnover 同理。
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from domains.market_data.entities import RealtimeKline, RealtimeTick
from domains.market_data.repositories import RealtimeMarketDataRepository

logger = logging.getLogger(__name__)


class RealtimeKlineAggregator:
    """实时 K 线聚合器

    对每个 code 维护当前 K_1M / K_DAY 的累计量基准，避免依赖前一条 tick 状态。

    P2-8 修复：内存缓存最新 kline，仅在 bar 边界切换时读库，避免每 tick 一次 SQLite 查询。
    """

    def __init__(self, repo: RealtimeMarketDataRepository):
        self.repo = repo
        # (code, ktype) -> 当前 bar 的第一笔累计 volume/turnover
        self._bar_base_volume: dict[tuple[str, str], int] = {}
        self._bar_base_turnover: dict[tuple[str, str], float] = {}
        # P2-8: (code, ktype) -> 最新已写入的 RealtimeKline（内存缓存）
        self._latest_kline_cache: dict[tuple[str, str], RealtimeKline] = {}

    def on_tick(self, tick: RealtimeTick) -> None:
        """收到 tick 时更新 K_1M 和 K_DAY"""
        if not tick.code or tick.last_price <= 0:
            return
        now_ms = tick.timestamp_ms
        for ktype in ("K_1M", "K_DAY"):
            time_key = self._time_key_for(now_ms, ktype)
            if time_key is None:
                continue
            self._update_bar(tick, ktype, time_key)

    def _update_bar(self, tick: RealtimeTick, ktype: str, time_key: str) -> None:
        key = (tick.code, ktype)
        # P2-8: 优先从内存缓存读取，仅在缓存未命中时读库
        latest = self._latest_kline_cache.get(key)
        if latest is None:
            # 缓存未命中（首次启动或被清除）：从库中加载一次
            latest = self.repo.get_latest_kline(tick.code, ktype)

        is_cumulative = self._is_quote_cumulative(tick)

        if latest is None or latest.time_key != time_key:
            # 新 bar：以当前价作为 open/high/low/close
            if is_cumulative:
                self._bar_base_volume[key] = tick.volume
                self._bar_base_turnover[key] = tick.turnover
                delta_volume = 0
                delta_turnover = 0.0
            else:
                delta_volume = tick.volume
                delta_turnover = tick.turnover

            new_kline = RealtimeKline(
                time_key=time_key,
                code=tick.code,
                open=tick.last_price,
                high=tick.last_price,
                low=tick.last_price,
                close=tick.last_price,
                volume=int(delta_volume),
                turnover=delta_turnover,
                ktype=ktype,
            )
            self.repo.save_kline(new_kline)
            self._latest_kline_cache[key] = new_kline
            return

        # 同一 bar：增量更新
        if is_cumulative:
            base_volume = self._bar_base_volume.get(key, tick.volume)
            base_turnover = self._bar_base_turnover.get(key, tick.turnover)
            # 若基准异常（如累计量减少），可能是换日/推送异常，重置基准
            if tick.volume < base_volume:
                base_volume = tick.volume
                self._bar_base_volume[key] = base_volume
            if tick.turnover < base_turnover:
                base_turnover = tick.turnover
                self._bar_base_turnover[key] = base_turnover
            delta_volume = tick.volume - base_volume
            delta_turnover = tick.turnover - base_turnover
        else:
            delta_volume = tick.volume
            delta_turnover = tick.turnover

        updated = RealtimeKline(
            time_key=time_key,
            code=tick.code,
            open=latest.open,
            high=max(latest.high, tick.last_price),
            low=min(latest.low, tick.last_price),
            close=tick.last_price,
            volume=latest.volume + int(delta_volume),
            turnover=latest.turnover + delta_turnover,
            ktype=ktype,
        )
        self.repo.save_kline(updated)
        self._latest_kline_cache[key] = updated

    @staticmethod
    def _is_quote_cumulative(tick: RealtimeTick) -> bool:
        """判断 tick.volume 是否为累计成交量（QUOTE 快照为累计量；TICKER 为单笔）。"""
        return tick.subtype == "QUOTE"

    @staticmethod
    def _time_key_for(timestamp_ms: int, ktype: str) -> Optional[str]:
        """根据毫秒时间戳生成对应周期的 time_key"""
        try:
            dt = datetime.fromtimestamp(timestamp_ms / 1000.0, tz=timezone.utc)
        except (OSError, OverflowError, ValueError):
            return None

        if ktype == "K_DAY":
            return dt.strftime("%Y-%m-%d")
        if ktype == "K_1M":
            # 精确到分钟，秒位归零
            return dt.replace(second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M:%S")
        return None
