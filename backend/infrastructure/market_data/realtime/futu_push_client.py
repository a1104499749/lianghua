"""
富途推送客户端薄封装(v2.1 方式 C)

职责:
- 管理 OpenQuoteContext 长连接
- 设置 handler
- 订阅/取消订阅指定 (code, subtype)
"""
from __future__ import annotations

import logging
from typing import Any, Optional

# P3-5 修复：统一使用 RET_OK 常量，避免硬编码 0
try:
    from futu import RET_OK
except ImportError:
    # futu-api 未安装时的占位（实际使用时会在 _get_ctx 中再次失败）
    RET_OK = 0

logger = logging.getLogger(__name__)


class FutuPushClient:
    """富途推送客户端(独立于查询 client,避免长连接污染)"""

    def __init__(self, host: str = "127.0.0.1", port: int = 11111):
        self.host = host
        self.port = port
        self._quote_ctx: Optional[Any] = None
        self._handlers: dict = {}

    def _get_ctx(self):
        if self._quote_ctx is None:
            from futu import OpenQuoteContext
            self._quote_ctx = OpenQuoteContext(host=self.host, port=self.port)
            logger.info("Futu push client connected")
        return self._quote_ctx

    def set_handler(self, subtype: Any, handler: Any) -> None:
        """设置某种 subtype 的 handler"""
        self._handlers[subtype] = handler
        self._get_ctx().set_handler(handler)
        logger.debug("Set handler for subtype %s", subtype)

    def subscribe(self, codes: list[str], subtypes: list[Any]) -> tuple[int, Any]:
        """订阅推送"""
        ctx = self._get_ctx()
        ret, data = ctx.subscribe(codes, subtypes, subscribe_push=True)
        if ret == RET_OK:
            logger.info("Subscribed %s subtypes %s", codes, subtypes)
        else:
            logger.warning("Subscribe failed: %s %s %s", codes, subtypes, data)
        return ret, data

    def unsubscribe(self, codes: list[str], subtypes: list[Any]) -> tuple[int, Any]:
        """取消订阅"""
        ctx = self._get_ctx()
        ret, data = ctx.unsubscribe(codes, subtypes)
        if ret == RET_OK:
            logger.info("Unsubscribed %s subtypes %s", codes, subtypes)
        else:
            logger.warning("Unsubscribe failed: %s %s %s", codes, subtypes, data)
        return ret, data

    def query_subscription(self, is_all_conn: bool = True) -> dict[str, Any]:
        """查询订阅状态

        Returns:
            {
                "connected": True,
                "total_used": int,
                "remain": int,
                "own_used": int,
                "subscriptions": {"QUOTE": ["HK.00700", ...]},
            }
        """
        ctx = self._get_ctx()
        ret, data = ctx.query_subscription(is_all_conn=is_all_conn)
        if ret != RET_OK:
            logger.warning("Query subscription failed: %s", data)
            return {"connected": True, "error": str(data), "subscriptions": {}}

        total_used = data.get("total_used", 0) if isinstance(data, dict) else 0
        remain = data.get("remain", 0) if isinstance(data, dict) else 0
        own_used = data.get("own_used", 0) if isinstance(data, dict) else 0
        sub_list = data.get("sub_list", {}) if isinstance(data, dict) else {}

        subscriptions: dict[str, list[str]] = {}
        if isinstance(sub_list, dict):
            for k, v in sub_list.items():
                key = str(k).split(".")[-1] if hasattr(k, "name") else str(k)
                subscriptions[key] = v if isinstance(v, list) else [v]

        return {
            "connected": True,
            "total_used": total_used,
            "remain": remain,
            "own_used": own_used,
            "subscriptions": subscriptions,
        }

    def close(self) -> None:
        if self._quote_ctx:
            try:
                self._quote_ctx.close()
            except Exception as e:
                logger.warning("Error closing push client: %s", e)
            self._quote_ctx = None
