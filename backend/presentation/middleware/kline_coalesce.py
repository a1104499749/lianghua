"""K 线拉线请求合并中间件（纯 ASGI 版本）

同 (code, kline_type, start, end, adjust, count) 在 50ms 内的连续请求
复用第一个请求的 Response 内容，节省后端 SQLite/外部 API 查询开销。

纯 ASGI 实现：
- 不继承 BaseHTTPMiddleware，避免 body_iterator 被消费后响应体截断
- 直接缓存 ASGI 消息（http.response.start + http.response.body），follower 重放
- 消息是不可变字典，重放安全，不破坏响应流
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from urllib.parse import parse_qs

from starlette.types import ASGIApp, Receive, Scope, Send

logger = logging.getLogger(__name__)

_KLINE_PATH_PREFIX = "/api/v1/market-data/kline"
_WINDOW_MS = 50
_MAX_WAIT_MS = 5000


class _InflightEntry:
    __slots__ = ("started_at", "future")

    def __init__(self, future: asyncio.Future) -> None:
        self.started_at = time.monotonic()
        self.future = future


class KlineCoalesceMiddleware:
    """K 线拉线请求合并中间件（纯 ASGI）"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self._inflight: dict[tuple, _InflightEntry] = {}
        self._lock = asyncio.Lock()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "")
        path = scope.get("path", "")
        if method != "GET" or not path.startswith(_KLINE_PATH_PREFIX):
            await self.app(scope, receive, send)
            return

        key = self._extract_key(scope)
        if key is None:
            await self.app(scope, receive, send)
            return

        async with self._lock:
            entry = self._inflight.get(key)
            if entry is not None and not entry.future.done():
                future = entry.future
                follower = True
            else:
                follower = False
                loop = asyncio.get_event_loop()
                future = loop.create_future()
                self._inflight[key] = _InflightEntry(future)

        if follower:
            await self._handle_follower(key, future, send)
        else:
            await self._execute_leader(key, future, scope, receive, send)

    async def _handle_follower(self, key: tuple, future: asyncio.Future, send: Send) -> None:
        """follower：等待 leader 完成后重放缓存的 ASGI 消息"""
        try:
            cached = await asyncio.wait_for(future, timeout=_MAX_WAIT_MS / 1000)
            # 重放 start + body 消息（消息是不可变字典，重放安全）
            await send(cached["start"])
            for body_msg in cached["bodies"]:
                await send(body_msg)
        except asyncio.TimeoutError:
            logger.warning("kline.coalesce timeout key=%s waited=%dms", key, _MAX_WAIT_MS)
            await self._send_error(send, 503, "coalesce timeout, please retry")
        except Exception as e:
            logger.warning("kline.coalesce follower failed key=%s: %s", key, e)
            await self._send_error(send, 500, f"coalesce follower error: {e}")

    async def _execute_leader(
        self,
        key: tuple,
        future: asyncio.Future,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """leader：执行实际请求，缓存 ASGI 消息供 follower 重放"""
        cached: dict = {"start": None, "bodies": []}

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                cached["start"] = message
            elif message["type"] == "http.response.body":
                cached["bodies"].append(message)
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
            future.set_result(cached)
        except Exception as e:
            future.set_exception(e)
            raise
        finally:
            async def _cleanup():
                await asyncio.sleep(_WINDOW_MS / 1000)
                async with self._lock:
                    cur = self._inflight.get(key)
                    if cur is not None and cur.future is future:
                        del self._inflight[key]
            asyncio.create_task(_cleanup())

    @staticmethod
    async def _send_error(send: Send, status_code: int, message: str) -> None:
        body = json.dumps(
            {"code": status_code, "data": None, "message": message},
            ensure_ascii=False,
        ).encode("utf-8")
        await send({
            "type": "http.response.start",
            "status": status_code,
            "headers": [
                (b"content-type", b"application/json; charset=utf-8"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        })
        await send({"type": "http.response.body", "body": body, "more_body": False})

    @staticmethod
    def _extract_key(scope: Scope) -> tuple | None:
        """从 query string 提取合并 key"""
        qs = scope.get("query_string", b"").decode("latin-1")
        params = parse_qs(qs)
        code = params.get("code", [""])[0]
        period = params.get("kline_type", [""])[0]
        if not code or not period:
            return None
        return (
            code,
            period,
            params.get("start", [""])[0],
            params.get("end", [""])[0],
            params.get("adjust", ["NONE"])[0],
            params.get("count", ["0"])[0],
        )


__all__ = ["KlineCoalesceMiddleware"]
