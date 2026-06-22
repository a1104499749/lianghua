"""
Handler 注册表（v2.2 热更核心）

职责:
- 持有 handler 实例的 (SubType → Handler) 映射
- 持有 sink 引用（reload 时复用）
- 通过 importlib.reload 重建 handler 类
- 线程安全（reload 与 push 回调可能并发）

v2.9（2026-06-22）：ABC → Protocol 迁移，移除显式继承（Protocol 结构子类型）。
"""
from __future__ import annotations

import importlib
import logging
import threading
from typing import Any, Optional

logger = logging.getLogger(__name__)

# handler 模块路径（相对于 backend/）
_HANDLER_MODULE_PATH = "infrastructure.market_data.realtime.handlers"


class HandlerRegistry:
    """可热更的处理器注册表

    实现 domains.market_data.repositories.HandlerRegistry 协议。
    """

    def __init__(self, sink: Any):
        self._sink = sink
        self._handlers: dict[str, Any] = {}
        self._version: int = 0
        self._lock = threading.Lock()

    @property
    def version(self) -> int:
        return self._version

    @property
    def sink(self) -> Any:
        return self._sink

    def get_handler(self, subtype: str) -> Optional[Any]:
        with self._lock:
            return self._handlers.get(subtype)

    def get_all_handlers(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._handlers)

    def register(self, subtype: str, handler: Any) -> None:
        """注册一个 handler（初始注册时使用）"""
        with self._lock:
            self._handlers[subtype] = handler
        logger.info("Handler registered: subtype=%s, version=%d", subtype, self._version)

    def register_defaults(self, subtypes: list[str]) -> None:
        """从当前 handlers 模块加载默认 handler 并注册"""
        module = importlib.import_module(_HANDLER_MODULE_PATH)
        handler_factory_map = _get_factory_map(module)

        for st in subtypes:
            factory = handler_factory_map.get(st)
            if factory:
                handler = factory(self._sink)
                self.register(st, handler)
            else:
                logger.warning("No handler factory for subtype: %s", st)

    def reload_all(self) -> int:
        """热更所有 handler：reload 模块 → 重建实例 → 返回新版本号

        Raises:
            RuntimeError: reload 失败时抛出，旧 handler 保持不变
        """
        with self._lock:
            old_handlers = dict(self._handlers)
            try:
                # Step 1: importlib.reload 重新加载模块字节码
                module = importlib.import_module(_HANDLER_MODULE_PATH)
                reloaded = importlib.reload(module)

                # Step 2: 用新模块中的类重建 handler 实例
                handler_factory_map = _get_factory_map(reloaded)
                new_handlers: dict[str, Any] = {}

                for subtype in self._handlers:
                    factory = handler_factory_map.get(subtype)
                    if factory is None:
                        # 新模块中没有这个 handler 的工厂 → 保留旧实例
                        logger.warning(
                            "Handler factory for %s missing after reload, keeping old",
                            subtype,
                        )
                        new_handlers[subtype] = old_handlers[subtype]
                    else:
                        new_handlers[subtype] = factory(self._sink)

                # Step 3: 原子替换
                self._handlers = new_handlers
                self._version += 1

                logger.info(
                    "Handlers reloaded: version=%d, count=%d",
                    self._version,
                    len(self._handlers),
                )
                return self._version

            except Exception as e:
                # reload 失败 → 回滚到旧 handler
                self._handlers = old_handlers
                logger.error(
                    "Handler reload failed, keeping old handlers: %s",
                    e,
                    exc_info=True,
                )
                raise RuntimeError("Handler reload failed") from e

    def reload(self, subtype: str) -> int:
        """热更单个 subtype 的 handler"""
        with self._lock:
            old_handler = self._handlers.get(subtype)
            if old_handler is None:
                raise ValueError("No handler registered for subtype: %s" % subtype)

            try:
                module = importlib.import_module(_HANDLER_MODULE_PATH)
                reloaded = importlib.reload(module)
                factory_map = _get_factory_map(reloaded)
                factory = factory_map.get(subtype)

                if factory is None:
                    raise ValueError(
                        "No handler factory for %s in reloaded module" % subtype
                    )

                self._handlers[subtype] = factory(self._sink)
                self._version += 1
                logger.info(
                    "Handler reloaded: subtype=%s, version=%d",
                    subtype,
                    self._version,
                )
                return self._version
            except Exception as e:
                # 失败回滚
                if old_handler is not None:
                    self._handlers[subtype] = old_handler
                logger.error(
                    "Handler reload failed for %s: %s", subtype, e, exc_info=True
                )
                raise


def _get_factory_map(module: Any) -> dict[str, Any]:
    """从 handler 模块中提取 {SubTypeName: factory_function} 映射

    约定: handler 模块必须提供 create_handler(subtype_name, sink) 工厂函数，
    或者提供以 SubType 名称命名的 create_xxx_handler(sink) 函数。
    """
    # 优先使用模块级的 create_handler 统一工厂
    if hasattr(module, "create_handler"):
        # 返回一个 lambda，调用时传入 subtype 和 sink
        unified = module.create_handler
        # 需要知道有哪些 subtype → 从模块的 HANDLER_SUBTYPES 常量获取
        subtypes = getattr(module, "HANDLER_SUBTYPES", ["QUOTE", "TICKER"])
        return {st: lambda sink, _st=st: unified(_st, sink) for st in subtypes}

    # 否则使用约定命名: create_quote_handler(sink), create_ticker_handler(sink), ...
    factory_map: dict[str, Any] = {}
    for attr_name in dir(module):
        if attr_name.startswith("create_") and attr_name.endswith("_handler"):
            # create_quote_handler → QUOTE
            subtype = attr_name[len("create_"):-len("_handler")].upper()
            factory_map[subtype] = getattr(module, attr_name)
    return factory_map
