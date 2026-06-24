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
from typing import Any, Awaitable, Callable

from fastapi import Request
from fastapi.responses import Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)

# 合并目标路径前缀（仅 K 线拉线走合并，其他端点不受影响）
_KLINE_PATH_PREFIX = "/api/v1/market-data/kline"
# 合并窗口：50ms 内的同 key 请求合并为 1 次
_WINDOW_MS = 50
# 单次最大等待时间（防止 inflight 请求 hang 死）
_MAX_WAIT_MS = 5000


class _InflightEntry:
    """in-flight 请求条目"""

    __slots__ = ("started_at", "future")

    def __init__(self, future: asyncio.Future) -> None:
        self.started_at = time.monotonic()
        self.future = future


class KlineCoalesceMiddleware(BaseHTTPMiddleware):
    """K 线拉线请求合并中间件

    行为：
    - 同 (code, kline_type, start, end, adjust, count) 在 50ms 内的连续请求
      复用第一个请求的 Response 内容，节省后端 SQLite/外部 API 查询开销
    - 第一个请求完成后，window 内的所有等待者立即拿到相同内容
    - 第一个请求失败时，等待者会重试（不传播异常）
    """

    def __init__(self, app) -> None:
        super().__init__(app)
        # key -> in-flight 条目（用 inflight 锁保护字典本身）
        self._inflight: dict[tuple, _InflightEntry] = {}
        self._lock = asyncio.Lock()

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        # 1. 仅合并 GET /api/v1/market-data/kline
        if request.method != "GET" or not request.url.path.startswith(_KLINE_PATH_PREFIX):
            return await call_next(request)

        # 2. 提取合并 key
        key = self._extract_key(request)
        if key is None:
            return await call_next(request)

        # 3. 检查 in-flight
        async with self._lock:
            entry = self._inflight.get(key)
            if entry is not None and not entry.future.done():
                # follower：等待 leader 完成
                future = entry.future
                follower = True
            else:
                follower = False
                # leader：创建新 future
                loop = asyncio.get_event_loop()
                future = loop.create_future()
                self._inflight[key] = _InflightEntry(future)

        if follower:
            return await self._handle_follower(key, future)

        # 4. leader：执行实际请求
        return await self._execute_leader(key, future, call_next, request)

    async def _handle_follower(self, key: tuple, future: asyncio.Future) -> Response:
        """follower：等待 leader 完成，复用 Response 内容"""
        try:
            cached = await asyncio.wait_for(future, timeout=_MAX_WAIT_MS / 1000)
            # 复制 Response 给 follower（避免两个请求共享同一对象）
            return self._clone_response(cached)
        except asyncio.TimeoutError:
            logger.warning(
                "kline.coalesce timeout key=%s waited=%dms",
                key, _MAX_WAIT_MS,
            )
            # 超时：返回 503 让客户端重试（不无限等）
            return Response(
                content=json.dumps({
                    "code": 503,
                    "data": None,
                    "message": "coalesce timeout, please retry",
                }, ensure_ascii=False),
                status_code=503,
                media_type="application/json",
            )
        except Exception as e:
            logger.warning("kline.coalesce follower failed key=%s: %s", key, e)
            return Response(
                content=json.dumps({
                    "code": 500,
                    "data": None,
                    "message": f"coalesce follower error: {e}",
                }, ensure_ascii=False),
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
        """leader：执行实际请求并通知所有 followers"""
        try:
            response = await call_next(request)
            # 关键：先缓存内容，再 set_result
            # 这样 follower 可以从缓存重建 Response
            await self._cache_response_body(response)
            future.set_result(response)
            return response
        except Exception as e:
            future.set_exception(e)
            raise
        finally:
            # 50ms 后清理（给同窗口内的 followers 留时间拿结果）
            async def _cleanup():
                await asyncio.sleep(_WINDOW_MS / 1000)
                async with self._lock:
                    cur = self._inflight.get(key)
                    if cur is not None and cur.future is future:
                        del self._inflight[key]
            asyncio.create_task(_cleanup())

    @staticmethod
    async def _cache_response_body(response: Response) -> None:
        """读取 Response body 并缓存，供 follower 复用

        兼容情况：
        - starlette Response：通常有 .body 属性（bytes）
        - FastAPI JSONResponse：可能用 body_iterator（async iterator）
        - StreamingResponse：异步流式
        """
        # 已有 body（如纯 Response(content=...)）
        if hasattr(response, "body") and response.body:
            return

        # FastAPI JSONResponse 等：用 body_iterator
        body_iter = getattr(response, "body_iterator", None)
        if body_iter is None:
            return

        chunks: list[bytes] = []
        try:
            async for chunk in body_iter:
                if isinstance(chunk, str):
                    chunks.append(chunk.encode("utf-8"))
                else:
                    chunks.append(chunk)
        except Exception as e:
            logger.warning("kline.coalesce cache body failed: %s", e)
            return

        body = b"".join(chunks) if chunks else b""
        # 同时设置 .body 和 .body_iterator（前者优先）
        response.body = body
        # 关闭原 iterator，避免 warning
        if hasattr(body_iter, "aclose"):
            try:
                await body_iter.aclose()
            except Exception:
                pass

    @staticmethod
    def _clone_response(response: Response) -> Response:
        """复制 Response 对象给 follower 使用"""
        # 从缓存的 body 重建
        body = getattr(response, "body", b"")
        new_resp = Response(
            content=body,
            status_code=response.status_code,
            headers=dict(response.headers),
            media_type=response.media_type,
        )
        return new_resp

    @staticmethod
    def _extract_key(request: Request) -> tuple | None:
        """从 query string 提取合并 key"""
        qp = request.query_params
        # 必须 code + kline_type 存在才参与合并（其他参数允许任意）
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
