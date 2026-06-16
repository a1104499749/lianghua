"""
dotenv 配置加载（DDD 共享基础设施层）。

惰性加载：第一次调用 get_env() 时才 load_dotenv()。
不强制 .env 存在：缺文件时回退到环境变量 / 默认值。

调用：
    from shared.infrastructure.env import get_env, load_env

    host = get_env("FUTU_HOST", "127.0.0.1")          # 带默认值
    host = get_env("FUTU_HOST", required=True)        # 必填，缺则抛 KeyError
    load_env()                                        # 显式预加载
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv as _load_dotenv

# 项目根（backend/shared/infrastructure/env.py → 根）
_ROOT = Path(__file__).resolve().parents[3]
ENV_FILE = _ROOT / ".env"

# 全局标记
_LOADED = False


def load_env(env_file: Optional[Path] = None, override: bool = False) -> bool:
    """加载 .env 文件到 os.environ。

    Args:
        env_file: 显式指定 .env 路径，默认项目根 .env
        override: True 表示 .env 覆盖已有环境变量（默认 False）

    Returns:
        True 如果 .env 存在并加载，False 如果文件不存在
    """
    global _LOADED
    target = Path(env_file) if env_file else ENV_FILE
    if not target.exists():
        return False
    _load_dotenv(target, override=override)
    _LOADED = True
    return True


def get_env(key: str, default: Any = None, *, required: bool = False) -> str:
    """读取环境变量。

    Args:
        key: 环境变量名
        default: 默认值（key 不存在时返回）
        required: True 时 key 不存在则抛 KeyError

    Returns:
        环境变量值或 default

    Raises:
        KeyError: required=True 且 key 不存在
    """
    if not _LOADED:
        load_env()
    value = os.getenv(key, default)
    if required and value is None:
        raise KeyError(
            f"环境变量 {key} 未设置且未提供默认值。"
            f"请在 {ENV_FILE} 或系统环境变量中配置。"
        )
    return value
