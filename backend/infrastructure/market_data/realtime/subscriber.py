"""
实时订阅管理器(v2.2 HandlerRegistry 热更版)

- 维护当前订阅集合
- 自动重连
- 启动/停止
- 通过 HandlerRegistry 运行时替换 handler，不重建 OpenD 连接
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Optional

from domains.market_data.repositories import RealtimeMarketDataRepository
from shared.domain.broadcasting import RealtimeQuoteBroadcaster

from .futu_push_client import FutuPushClient
from .handler_registry import HandlerRegistry
from .sink import RealtimeSink

logger = logging.getLogger(__name__)

# 富途限制：至少订阅 60 秒才能反订阅
_UNSUBSCRIBE_COOLDOWN_SECONDS = 60.0


class RealtimeSubscriber:
    """富途实时订阅管理器"""

    def __init__(
        self,
        repo: RealtimeMarketDataRepository,
        handler_registry: HandlerRegistry,
        host: str = "127.0.0.1",
        port: int = 11111,
        batch_size: int = 200,
        broadcast_enabled: bool = True,
        broadcaster: Optional[RealtimeQuoteBroadcaster] = None,
        default_subtypes: Optional[list[str]] = None,
        initial_codes: Optional[list[str]] = None,
    ):
        self.repo = repo
        self.registry = handler_registry
        self.host = host
        self.port = port
        self.batch_size = batch_size
        self.broadcast_enabled = broadcast_enabled
        self.broadcaster = broadcaster
        self.default_subtypes = default_subtypes or ["QUOTE"]
        self.initial_codes = initial_codes or []
        self._client: Optional[FutuPushClient] = None
        self._sink: Optional[RealtimeSink] = None
        self._subscribed: set[tuple[str, str]] = set()
        self._subscribed_at: dict[tuple[str, str], float] = {}
        self._pending_unsubscribe: set[tuple[str, str]] = set()
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()

    def _subtype_to_futu(self, name: str) -> Any:
        from futu import SubType
        return getattr(SubType, name, SubType.QUOTE)

    def _build_client(self) -> FutuPushClient:
        client = FutuPushClient(host=self.host, port=self.port)
        # sink 由 registry 持有，reload 时复用
        sink = self.registry.sink
        self._sink = sink

        # 从 registry 获取所有已注册的 handler，注册到 OpenD
        for subtype_name, handler in self.registry.get_all_handlers().items():
            futu_subtype = self._subtype_to_futu(subtype_name)
            client.set_handler(futu_subtype, handler)

        return client

    async def start(self) -> None:
        async with self._lock:
            if self._running:
                return
            self._running = True
        self._task = asyncio.create_task(self._run_forever())
        logger.info("Realtime subscriber started")

    async def stop(self) -> None:
        async with self._lock:
            self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        if self._sink:
            self._sink.stop()
        if self._client:
            self._client.close()
        logger.info("Realtime subscriber stopped")

    async def _run_forever(self) -> None:
        backoff = 1.0
        while self._running:
            try:
                await asyncio.to_thread(self._connect_and_subscribe)
                backoff = 1.0
                # 连接成功后保持运行,每秒检查一次是否需要重新订阅
                while self._running:
                    await asyncio.sleep(1.0)
            except Exception as e:
                logger.error("Realtime subscriber error: %s", e, exc_info=True)
                await asyncio.sleep(min(backoff, 60.0))
                backoff = min(backoff * 2, 60.0)

    def _connect_and_subscribe(self) -> dict:
        if self._client is None:
            self._client = self._build_client()
        results = []
        for code in self.initial_codes:
            results.append(self.subscribe(code, self.default_subtypes))
        if self._subscribed:
            codes = list({code for code, _ in self._subscribed})
            subtypes = list({st for _, st in self._subscribed})
            futu_subtypes = [self._subtype_to_futu(s) for s in subtypes]
            ret, data = self._client.subscribe(codes, futu_subtypes)
            results.append({"ret": ret, "data": str(data), "codes": codes, "subtypes": subtypes})
        return {"results": results}

    def subscribe(self, code: str, subtypes: Optional[list[str]] = None) -> dict:
        subtypes = subtypes or self.default_subtypes
        new = {(code, st) for st in subtypes}
        added = new - self._subscribed
        if not added:
            return {"ret": 0, "data": "already subscribed", "added": []}
        now = time.monotonic()
        for key in added:
            self._subscribed_at[key] = now
            self._pending_unsubscribe.discard(key)
        self._subscribed |= added
        if self._client is None:
            return {"ret": 0, "data": "pending (client not ready)", "added": sorted(added)}
        codes = list({c for c, _ in added})
        sts = list({st for _, st in added})
        futu_subtypes = [self._subtype_to_futu(s) for s in sts]
        ret, data = self._client.subscribe(codes, futu_subtypes)
        logger.info("Subscribed realtime: %s ret=%s data=%s", added, ret, data)
        return {"ret": ret, "data": str(data), "codes": codes, "subtypes": sts}

    def unsubscribe(self, code: str, subtypes: Optional[list[str]] = None) -> dict:
        if subtypes is None:
            to_remove = {(c, st) for c, st in self._subscribed if c == code}
        else:
            to_remove = {(code, st) for st in subtypes}
        if not to_remove:
            return {"ret": 0, "data": "not subscribed", "removed": []}

        now = time.monotonic()
        immediate: set[tuple[str, str]] = set()
        delayed: set[tuple[str, str]] = set()
        for key in to_remove:
            subscribed_at = self._subscribed_at.get(key, 0)
            if now - subscribed_at >= _UNSUBSCRIBE_COOLDOWN_SECONDS:
                immediate.add(key)
            else:
                delayed.add(key)
                self._pending_unsubscribe.add(key)

        result = {"ret": 0, "data": "", "removed": [], "delayed": []}
        if immediate:
            result = self._do_unsubscribe(immediate)

        if delayed:
            delay = max(
                _UNSUBSCRIBE_COOLDOWN_SECONDS - (now - self._subscribed_at.get(key, now))
                for key in delayed
            )
            asyncio.create_task(self._delayed_unsubscribe(delayed, delay))
            logger.info(
                "Delayed unsubscribe (cooldown %.0fs): %s",
                _UNSUBSCRIBE_COOLDOWN_SECONDS,
                delayed,
            )
            result["delayed"] = sorted(delayed)
        return result

    def _do_unsubscribe(self, to_remove: set[tuple[str, str]]) -> dict:
        """立即执行反订阅（内部方法，不检查冷却期）"""
        if not to_remove:
            return {"ret": 0, "data": "", "removed": []}
        actually_removed = to_remove & self._subscribed
        self._subscribed -= actually_removed
        for key in actually_removed:
            self._subscribed_at.pop(key, None)
            self._pending_unsubscribe.discard(key)
        if self._client is None:
            return {"ret": 0, "data": "client not ready", "removed": sorted(actually_removed)}
        codes = list({c for c, _ in actually_removed})
        sts = list({st for _, st in actually_removed})
        if not codes or not sts:
            return {"ret": 0, "data": "", "removed": sorted(actually_removed)}
        futu_subtypes = [self._subtype_to_futu(s) for s in sts]
        ret, data = self._client.unsubscribe(codes, futu_subtypes)
        logger.info("Unsubscribed realtime: %s ret=%s data=%s", actually_removed, ret, data)
        return {"ret": ret, "data": str(data), "codes": codes, "subtypes": sts, "removed": sorted(actually_removed)}

    async def _delayed_unsubscribe(
        self, keys: set[tuple[str, str]], delay: float
    ) -> None:
        """冷却期结束后执行反订阅"""
        await asyncio.sleep(delay)
        # 仅对仍在 pending 且仍被订阅的 key 执行反订阅
        still_pending = keys & self._pending_unsubscribe & self._subscribed
        if still_pending:
            self._do_unsubscribe(still_pending)

    def query_subscription(self) -> dict[str, Any]:
        """查询富途订阅状态（额度 + 当前连接订阅列表）"""
        if self._client is None:
            return {
                "connected": False,
                "local_subscribed": [
                    {"code": c, "subtype": st} for c, st in sorted(self._subscribed)
                ],
            }
        return self._client.query_subscription()

    def is_connected(self) -> bool:
        """OpenD 连接是否就绪（供 main.py lifespan 轮询，替代硬编码 sleep）"""
        return self._client is not None

    def get_local_subscription_status(self) -> dict[str, Any]:
        """本地维护的订阅状态（不访问 OpenD）"""
        by_code: dict[str, list[str]] = {}
        for code, st in sorted(self._subscribed):
            by_code.setdefault(code, []).append(st)
        return {
            "subscribed_codes": list(by_code.keys()),
            "subscriptions": [
                {"code": code, "subtypes": subtypes}
                for code, subtypes in sorted(by_code.items())
            ],
            "pending_unsubscribe": [
                {"code": c, "subtype": st} for c, st in sorted(self._pending_unsubscribe)
            ],
        }

    def apply_reloaded_handlers(self) -> int:
        """将 registry 中 reload 后的新 handler 重新注册到 OpenD

        由 SubscriptionReloadService 在 reload 流程中调用。
        只替换回调函数指针，不影响 OpenD 连接和订阅状态。
        """
        if self._client is None:
            return self.registry.version

        for subtype_name, handler in self.registry.get_all_handlers().items():
            futu_subtype = self._subtype_to_futu(subtype_name)
            self._client.set_handler(futu_subtype, handler)

        logger.info(
            "Applied reloaded handlers to OpenD: version=%d",
            self.registry.version,
        )
        return self.registry.version
