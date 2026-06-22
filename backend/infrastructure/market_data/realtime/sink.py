"""
实时数据 sink(v2.1 方式 C)

- 内存队列解耦 handler 线程与写盘线程
- 单写者批量写入 SQLite
- 同时通过 broadcaster 推送给前端
- v2.2.2: 新增 ORDER_BOOK 独立队列与广播
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from typing import Optional

from domains.market_data.entities import RealtimeTick, RealtimeOrderBook
from domains.market_data.realtime_aggregation import RealtimeKlineAggregator
from domains.market_data.repositories import RealtimeMarketDataRepository
from shared.domain.broadcasting import RealtimeQuoteBroadcaster

logger = logging.getLogger(__name__)


class RealtimeSink:
    """实时数据批量落盘 + 广播 + K 线聚合"""

    def __init__(
        self,
        repo: RealtimeMarketDataRepository,
        batch_size: int = 200,
        flush_interval_ms: int = 100,
        broadcaster: Optional[RealtimeQuoteBroadcaster] = None,
        broadcast_enabled: bool = True,
        aggregator: Optional[RealtimeKlineAggregator] = None,
    ):
        self.repo = repo
        self.batch_size = max(1, batch_size)
        self.flush_interval_ms = flush_interval_ms
        self.broadcaster = broadcaster
        self.broadcast_enabled = broadcast_enabled
        self.aggregator = aggregator or RealtimeKlineAggregator(repo)
        self._queue: queue.Queue[RealtimeTick] = queue.Queue(maxsize=10000)
        # v2.2.2: ORDER_BOOK 独立队列（盘口推送频率高，单独处理避免阻塞 tick 队列）
        self._order_book_queue: queue.Queue[RealtimeOrderBook] = queue.Queue(maxsize=5000)
        self._stop_event = threading.Event()
        self._worker = threading.Thread(target=self._flush_loop, daemon=True)
        self._ob_worker = threading.Thread(target=self._order_book_flush_loop, daemon=True)
        self._worker.start()
        self._ob_worker.start()

    def enqueue(self, tick: RealtimeTick) -> None:
        try:
            self._queue.put_nowait(tick)
        except queue.Full:
            logger.warning("Realtime sink queue full, dropping tick for %s", tick.code)

    def enqueue_order_book(self, ob: RealtimeOrderBook) -> None:
        """入队五档盘口数据"""
        try:
            self._order_book_queue.put_nowait(ob)
        except queue.Full:
            logger.warning("Order book queue full, dropping for %s", ob.code)

    def _flush_loop(self) -> None:
        batch: list[RealtimeTick] = []
        last_flush = time.monotonic() * 1000
        while not self._stop_event.is_set():
            try:
                tick = self._queue.get(timeout=0.05)
                batch.append(tick)
            except queue.Empty:
                pass

            now = time.monotonic() * 1000
            if len(batch) >= self.batch_size or (batch and now - last_flush >= self.flush_interval_ms):
                self._flush(batch)
                batch = []
                last_flush = now

        # 退出前刷完剩余
        while not self._queue.empty():
            try:
                batch.append(self._queue.get_nowait())
            except queue.Empty:
                break
        if batch:
            self._flush(batch)

    def _order_book_flush_loop(self) -> None:
        """五档盘口刷盘循环（独立于 tick 队列）"""
        batch: list[RealtimeOrderBook] = []
        last_flush = time.monotonic() * 1000
        while not self._stop_event.is_set():
            try:
                ob = self._order_book_queue.get(timeout=0.05)
                batch.append(ob)
            except queue.Empty:
                pass

            now = time.monotonic() * 1000
            if len(batch) >= 50 or (batch and now - last_flush >= self.flush_interval_ms):
                self._flush_order_book(batch)
                batch = []
                last_flush = now

        while not self._order_book_queue.empty():
            try:
                batch.append(self._order_book_queue.get_nowait())
            except queue.Empty:
                break
        if batch:
            self._flush_order_book(batch)

    def _flush(self, batch: list[RealtimeTick]) -> None:
        # P2-3 修复：使用批量事务写入，避免每条 tick 独立 commit
        try:
            self.repo.save_ticks_batch(batch)
        except Exception as e:
            logger.error("Failed to batch save %d ticks: %s", len(batch), e)

        # v2.2.1: tick → K_1M / K_DAY 实时聚合
        for tick in batch:
            try:
                self.aggregator.on_tick(tick)
            except Exception as e:
                logger.error("Failed to aggregate kline for %s: %s", tick.code, e)

        if self.broadcast_enabled and self.broadcaster:
            for tick in batch:
                try:
                    self.broadcaster(
                        code=tick.code,
                        price=tick.last_price,
                        volume=tick.volume,
                        turnover=tick.turnover,
                        timestamp_ms=tick.timestamp_ms,
                        open_price=tick.open_price,
                        high_price=tick.high_price,
                        low_price=tick.low_price,
                        prev_close=tick.prev_close,
                    )
                except Exception as e:
                    logger.error("Failed to broadcast tick %s: %s", tick.code, e)

    def _flush_order_book(self, batch: list[RealtimeOrderBook]) -> None:
        """刷盘五档盘口数据"""
        # P2-3 修复：使用批量事务写入
        try:
            self.repo.save_order_books_batch(batch)
        except Exception as e:
            logger.error("Failed to batch save %d order books: %s", len(batch), e)

        if self.broadcast_enabled and self.broadcaster:
            # P2-1 修复：broadcaster 现已实现 broadcast_order_book 方法
            broadcast_fn = getattr(self.broadcaster, "broadcast_order_book", None)
            if broadcast_fn is None:
                # broadcaster 不支持盘口广播（如测试桩），静默跳过
                return
            for ob in batch:
                try:
                    broadcast_fn(ob)
                except Exception as e:
                    logger.error("Failed to broadcast order book %s: %s", ob.code, e)

    def stop(self) -> None:
        self._stop_event.set()
        self._worker.join(timeout=5.0)
        self._ob_worker.join(timeout=5.0)
