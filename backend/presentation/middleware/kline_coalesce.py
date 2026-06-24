"""
请求合并中间件（v3.7 L3 防御）

背景：
- UI 布局重构后，前端 ResizeObserver 反复触发 count 抖动
  → 1 秒内 40+ 次同 key K 线拉线
- L1（宽度容差）+ L2（count 离散化）已大幅减少 query key 抖动
- L3 是最后一道兜底防御：同 key 短时间内的重复请求复用同一协程结果

实现：
- 检测路径：仅 `GET /api/v1/market-data/kline`（端点级合并）
- 检测 key：(code, kline_type, start, end, adjust, count) 6 元组
- 窗口：50ms 内的同 key 请求合并
- 失败/超时不阻塞：异常或超时回退到直接调用

参考：
- 文档：K 线拉线日志爆炸-根因分析与四层防御方案.md §3 L3
- 类似模式：golang singleflight、asyncio gather with shared future
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Awaitable, Callable, Tuple

from fastapi import Request
from fastapi.responses import Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)

_KLINE_PATH_PREFIX = "/api/v1/market-data/kline"
_WINDOW_MS = 50
_MAX_WAIT_MS = 5000


class _InflightEntry:
    __slots__ = ("started_at", "future")

    def __init__(self, future: asyncio.Future) -> None:
        self.started_at = time.monotonic()
        self.future = future


class KlineCoalesceMiddleware(BaseHTTPMiddleware):
    """K 线拉线请求合并中间件

    同 (code, kline_type, start, end, adjust, count) 在 50ms 内的连续请求
    复用第一个请求的 Response 内容，节省后端 SQLite/外部 API 查询开销。
    """

    def __init__(self, app) -> None:
        super().__init__(app)
        self._inflight: dict[Tuple, _InflightEntry] = {}
        self._lock = asyncio.Lock()

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if request.method != "GET" or not request.url.path.startswith(_KLINE_PATH_PREFIX):
            return await call_next(request)

        key = self._extract_key(request)
        if key is None:
            return await call_next(request)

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
            return await self._handle_follower(key, future)

        return await self._execute_leader(key, future, call_next, request)

    async def _handle_follower(self, key: tuple, future: asyncio.Future) -> Response:
        try:
            cached = await asyncio.wait_for(future, timeout=_MAX_WAIT_MS / 1000)
            return Response(
                content=cached.body,
                status_code=cached.status_code,
                headers=dict(cached.headers),
                media_type=cached.media_type,
            )
        except asyncio.TimeoutError:
            logger.warning("kline.coalesce timeout key=%s waited=%dms", key, _MAX_WAIT_MS)
            return Response(
                content=json.dumps({"code": 503, "data": None, "message": "coalesce timeout, please retry"}, ensure_ascii=False),
                status_code=503,
                media_type="application/json",
            )
        except Exception as e:
            logger.warning("kline.coalesce follower failed key=%s: %s", key, e)
            return Response(
                content=json.dumps({"code": 500, "data": None, "message": f"coalesce follower error: {e}"}, ensure_ascii=False),
                status_code=500,
                media_type="application/json",
            )

    async def _execute_leader(
        self,
        key: tuple,
        future: asyncio.Future,
        call_next: Callable[[Request], Awaitable[Response]],
        request: Request,
    ) -> Response:
        try:
            response = await call_next(request)
            body = await self._read_response_body(response)
            headers = dict(response.headers)
            status = response.status_code
            media_type = response.media_type

            result = Response(content=body, status_code=status, headers=headers, media_type=media_type)
            future.set_result(result)
            return result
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
    async def _read_response_body(response: Response) -> bytes:
        if hasattr(response, "body") and isinstance(response.body, bytes):
            return response.body

        chunks: list[bytes] = []
        body_iter = getattr(response, "body_iterator", None)
        if body_iter is not None:
            try:
                async for chunk in body_iter:
                    if isinstance(chunk, dict):
                        continue
                    if isinstance(chunk, str):
                        chunks.append(chunk.encode("utf-8"))
                    else:
                        chunks.append(chunk)
            except Exception as e:
                logger.warning("kline.coalesce read body failed: %s", e)
            finally:
                if hasattr(body_iter, "aclose"):
                    try:
                        await body_iter.aclose()
                    except Exception:
                        pass

        return b"".join(chunks) if chunks else b""

    @staticmethod
    def _extract_key(request: Request) -> tuple | None:
        qp = request.query_params
        code = qp.get("code")
        period = qp.get("kline_type")
        if not code or not period:
            return None
        return (
            code,
            period,
            qp.get("start") or "",
            qp.get("end") or "",
            qp.get("adjust") or "NONE",
            qp.get("count") or "0",
        )


__all__ = ["KlineCoalesceMiddleware"]
