"""依赖配置：路径管理与初始化入口。"""
from __future__ import annotations

import os
import sys
from typing import Optional

# 把 backend/ 与项目根加入 sys.path，使 `from applications.xxx import yyy` 可用
_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


def get_project_root() -> str:
    """获取项目根目录。"""
    return _PROJECT_ROOT


def get_data_dir() -> str:
    """获取统一数据目录（确保存在）。"""
    d = os.path.join(_PROJECT_ROOT, "data")
    os.makedirs(d, exist_ok=True)
    return d


def initialize_dependencies() -> None:
    """初始化所有依赖提供者。

    在应用启动时调用一次，完成依赖注册。
    该函数幂等：重复调用不会导致重复注册或状态污染。
    """
    from .registry import get_registry
    from .service_providers import register_service_providers

    registry = get_registry()
    if "futu_client" in registry._providers:
        # 已初始化过，直接返回
        return

    # 1. 注册基础基础设施依赖
    def _create_futu_client():
        from infrastructure.market_data.futu_client import FutuClient
        try:
            from config.settings import settings
            host = getattr(settings, "FUTU_HOST", "127.0.0.1")
            port = getattr(settings, "FUTU_PORT", 11111)
        except Exception:
            host = "127.0.0.1"
            port = 11111
        return FutuClient(host=host, port=port)

    registry.register("futu_client", _create_futu_client)

    # 2. 注册应用服务提供者（当前为空，保留扩展点）
    register_service_providers()


def reset_dependencies() -> None:
    """重置所有依赖（主要用于测试）。"""
    from .registry import get_registry
    from .repository_factory import get_repository_factory
    from .service_providers import clear_service_caches

    clear_service_caches()
    get_registry().reset()
    get_repository_factory().reset()


_initialized: bool = False


def ensure_initialized() -> None:
    """确保依赖已初始化。"""
    global _initialized
    if not _initialized:
        initialize_dependencies()
        _initialized = True
