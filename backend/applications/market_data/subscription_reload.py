"""
订阅热更应用服务（v2.2）

编排 handler 热更流程：
1. 触发 HandlerRegistry.reload_all()
2. 通知 RealtimeSubscriber 将新 handler 应用到 OpenD
3. 通过 ws_hub 广播 reload 事件给前端
4. 记录 reload 历史

DDD 位置: application 层（跨 infrastructure 的 handler_registry 和 subscriber 编排）
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Optional

from shared.domain.broadcasting import RealtimeQuoteBroadcaster

logger = logging.getLogger(__name__)


@dataclass
class ReloadRecord:
    """单次 reload 记录"""
    timestamp_ms: int
    version: int
    success: bool
    error: Optional[str] = None
    duration_ms: float = 0.0


class SubscriptionReloadService:
    """订阅热更编排服务"""

    def __init__(
        self,
        handler_registry,           # HandlerRegistry (domain Protocol)
        subscriber,                 # RealtimeSubscriber (infrastructure)
        broadcaster: Optional[RealtimeQuoteBroadcaster] = None,
    ):
        self._registry = handler_registry
        self._subscriber = subscriber
        self._broadcaster = broadcaster
        self._history: list[ReloadRecord] = []

    def reload_handlers(self) -> ReloadRecord:
        """编排完整的 handler 热更流程

        Returns:
            ReloadRecord: reload 结果记录
        """
        start = time.perf_counter()
        ts_ms = int(time.time() * 1000)

        try:
            # Step 1: registry 执行 importlib.reload + 重建 handler 实例
            new_version = self._registry.reload_all()

            # Step 2: subscriber 将新 handler 注册到 OpenD（只替换回调，不断连接）
            self._subscriber.apply_reloaded_handlers()

            elapsed_ms = (time.perf_counter() - start) * 1000
            record = ReloadRecord(
                timestamp_ms=ts_ms,
                version=new_version,
                success=True,
                duration_ms=elapsed_ms,
            )
            self._history.append(record)

            logger.info(
                "Handler reload completed: version=%d, duration=%.1fms",
                new_version,
                elapsed_ms,
            )

            # Step 3: 广播 reload 事件给前端（可选）
            if self._broadcaster:
                self._broadcast_reload_event(record)

            return record

        except Exception as e:
            elapsed_ms = (time.perf_counter() - start) * 1000
            record = ReloadRecord(
                timestamp_ms=ts_ms,
                version=self._registry.version,
                success=False,
                error=str(e),
                duration_ms=elapsed_ms,
            )
            self._history.append(record)
            logger.error("Handler reload failed: %s", e, exc_info=True)
            return record

    def reload_single_handler(self, subtype: str) -> ReloadRecord:
        """热更单个 subtype 的 handler"""
        start = time.perf_counter()
        ts_ms = int(time.time() * 1000)

        try:
            new_version = self._registry.reload(subtype)
            self._subscriber.apply_reloaded_handlers()

            elapsed_ms = (time.perf_counter() - start) * 1000
            record = ReloadRecord(
                timestamp_ms=ts_ms,
                version=new_version,
                success=True,
                duration_ms=elapsed_ms,
            )
            self._history.append(record)
            return record

        except Exception as e:
            elapsed_ms = (time.perf_counter() - start) * 1000
            record = ReloadRecord(
                timestamp_ms=ts_ms,
                version=self._registry.version,
                success=False,
                error=str(e),
                duration_ms=elapsed_ms,
            )
            self._history.append(record)
            return record

    def get_reload_status(self) -> dict:
        """查询当前 reload 状态"""
        return {
            "current_version": self._registry.version,
            "registered_handlers": list(self._registry.get_all_handlers().keys()),
            "history": [
                {
                    "timestamp_ms": r.timestamp_ms,
                    "version": r.version,
                    "success": r.success,
                    "error": r.error,
                    "duration_ms": round(r.duration_ms, 1),
                }
                for r in self._history[-10:]  # 最近 10 条
            ],
        }

    def _broadcast_reload_event(self, record: ReloadRecord) -> None:
        """通过 ws_hub 广播 reload 事件"""
        try:
            self._broadcaster(
                code="__system__",
                price=0,
                volume=0,
                turnover=0,
                timestamp_ms=record.timestamp_ms,
            )
        except Exception as e:
            logger.warning("Failed to broadcast reload event: %s", e)
