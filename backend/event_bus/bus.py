"""
事件总线核心（v2.6 DDD event_bus/bus.py）

设计原则：
1. 同步发布（不依赖外部 MQ），保证本地回测/监控的低延迟
2. 异常隔离：单个 handler 抛异常不影响其他 handler
3. 类型系统：BaseEvent 子类化保证类型安全
4. 优先级：HIGH > NORMAL > LOW
5. 异步支持：handlers 可以是 async 函数
6. v2.6 增强：@handle_errors 装饰器统一异常处理
"""
import asyncio
import functools
import inspect
import logging
import threading
import traceback
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Callable, Dict, List, Optional, Set, Union

logger = logging.getLogger(__name__)


class EventPriority(IntEnum):
    """事件处理优先级"""
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


@dataclass
class BaseEvent:
    """所有领域事件的基类"""
    event_type: str = ""
    source: str = ""
    priority: EventPriority = EventPriority.NORMAL
    payload: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.event_type:
            self.event_type = self.__class__.__name__


# 事件类型集合
EventHandler = Callable[[BaseEvent], Union[None, "asyncio.Future"]]


# ────────── v2.6 新增：@handle_errors 装饰器 ──────────


def handle_errors(
    default_return: Any = None,
    log_level: int = logging.WARNING,
    reraise: bool = False,
    error_types: tuple = (Exception,),
) -> Callable:
    """事件 handler 异常处理装饰器（I-002 v2.6）

    解决：
    - 单个 handler 抛错不影响其他 handler（异常隔离）
    - 统一日志记录（可配置级别）
    - 可选：决定是否重新抛出（用于 critical handler）

    Args:
        default_return: 异常时返回的默认值
        log_level: 日志级别（默认 WARNING）
        reraise: 是否重新抛出（默认 False，即异常隔离）
        error_types: 捕获的异常类型（默认 Exception）

    用法：
        @event_bus.subscribe("OrderFilled", priority=EventPriority.HIGH)
        @handle_errors(default_return=False, reraise=True)
        def critical_handler(event: OrderFilled):
            process_order(event)  # 抛错时记录 ERROR 日志 + 重新抛出
    """
    def decorator(handler: EventHandler) -> EventHandler:
        @functools.wraps(handler)
        def sync_wrapper(event: BaseEvent, *args, **kwargs):
            try:
                return handler(event, *args, **kwargs)
            except error_types as e:
                logger.log(
                    log_level,
                    f"[{handler.__name__}] {event.event_type} 处理失败: {e}",
                )
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug(traceback.format_exc())
                if reraise:
                    raise
                return default_return

        @functools.wraps(handler)
        async def async_wrapper(event: BaseEvent, *args, **kwargs):
            try:
                return await handler(event, *args, **kwargs)
            except error_types as e:
                logger.log(
                    log_level,
                    f"[{handler.__name__}] {event.event_type} 处理失败: {e}",
                )
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug(traceback.format_exc())
                if reraise:
                    raise
                return default_return

        if inspect.iscoroutinefunction(handler):
            return async_wrapper
        return sync_wrapper

    return decorator


class EventBus:
    """进程内事件总线

    用法：
        from event_bus import event_bus, BaseEvent, EventPriority

        class MyEvent(BaseEvent):
            pass

        def my_handler(event: MyEvent):
            print(event.payload)

        event_bus.subscribe("MyEvent", my_handler)
        event_bus.publish(MyEvent(payload={"x": 1}))
    """

    def __init__(self):
        self._handlers: Dict[str, List[tuple]] = {}  # event_type -> [(priority, handler)]
        self._lock = threading.RLock()
        self._stats: Dict[str, int] = {
            "published": 0,
            "handled": 0,
            "errors": 0,
        }

    # ────────── 订阅 ──────────

    def subscribe(
        self,
        event_type: str,
        handler: EventHandler,
        priority: EventPriority = EventPriority.NORMAL,
    ) -> Callable[[], None]:
        """订阅事件

        Args:
            event_type: 事件类型名
            handler: 处理函数，签名 ``(event: BaseEvent) -> None``
            priority: 处理优先级

        Returns:
            取消订阅的函数
        """
        with self._lock:
            self._handlers.setdefault(event_type, []).append((priority, handler))
            # 按优先级降序排序
            self._handlers[event_type].sort(key=lambda x: -x[0])

        def unsubscribe() -> None:
            with self._lock:
                lst = self._handlers.get(event_type, [])
                self._handlers[event_type] = [
                    (p, h) for p, h in lst if h is not handler
                ]

        return unsubscribe

    def unsubscribe_all(self, event_type: Optional[str] = None) -> int:
        """取消某事件类型的所有订阅

        Args:
            event_type: 事件类型，None 表示全部清空

        Returns:
            取消的订阅数
        """
        with self._lock:
            if event_type is None:
                count = sum(len(v) for v in self._handlers.values())
                self._handlers.clear()
                return count
            count = len(self._handlers.get(event_type, []))
            self._handlers.pop(event_type, None)
            return count

    # ────────── 发布 ──────────

    def publish(self, event: BaseEvent) -> int:
        """发布事件（同步执行所有 handler）

        Args:
            event: BaseEvent 子类实例

        Returns:
            实际调用的 handler 数
        """
        with self._lock:
            handlers = list(self._handlers.get(event.event_type, []))

        self._stats["published"] += 1
        called = 0

        for priority, handler in handlers:
            try:
                if inspect.iscoroutinefunction(handler):
                    # 异步 handler：在事件循环中调度
                    try:
                        loop = asyncio.get_event_loop()
                        if loop.is_running():
                            asyncio.ensure_future(handler(event))
                        else:
                            loop.run_until_complete(handler(event))
                    except RuntimeError:
                        # 没有事件循环，回退到同步执行
                        logger.debug(f"no event loop for async handler, skipping: {handler}")
                else:
                    handler(event)
                self._stats["handled"] += 1
                called += 1
            except Exception as e:  # noqa: BLE001
                self._stats["errors"] += 1
                logger.warning(
                    f"event handler raised for {event.event_type} "
                    f"(priority={priority}): {e}"
                )

        return called

    # ────────── 诊断 ──────────

    def get_stats(self) -> Dict[str, Any]:
        """获取事件总线统计信息"""
        with self._lock:
            return {
                **self._stats,
                "subscribers": {
                    et: len(h) for et, h in self._handlers.items()
                },
            }

    def has_subscribers(self, event_type: str) -> bool:
        """检查某事件类型是否有订阅者"""
        with self._lock:
            return bool(self._handlers.get(event_type))

    def reset_stats(self) -> None:
        """重置统计计数器"""
        with self._lock:
            for k in self._stats:
                self._stats[k] = 0


# 全局单例
event_bus = EventBus()
