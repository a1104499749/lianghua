"""
全局配置（v2.5 DDD config/settings.py）
- 基于 pydantic-settings 的强类型配置
- 兼容旧 config.py（同名字段）
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

# 使用 pydantic-settings；若未安装则回退到 dataclass
try:
    from pydantic_settings import BaseSettings, SettingsConfigDict
    from pydantic import Field

    class Settings(BaseSettings):
        """全局配置（Pydantic Settings 版）"""
        model_config = SettingsConfigDict(
            env_file=".env",
            env_file_encoding="utf-8",
            case_sensitive=False,
            extra="ignore",
        )

        # 服务器
        HOST: str = "0.0.0.0"
        PORT: int = 8000
        DEBUG: bool = False

        # 富途 OpenD
        FUTU_HOST: str = "127.0.0.1"
        FUTU_PORT: int = 11111
        FUTU_TRADE_PWD: str = ""
        FUTU_MARKET: str = "HK"

        # 数据目录
        DATA_DIR: Path = Path("data")
        CACHE_DB_PATH: str = "data/quant_cache.db"
        DUCKDB_PATH: str = "data/analytics.duckdb"

        # 日志
        LOG_LEVEL: str = "INFO"
        LOG_FILE: Optional[str] = None

        # 调度器
        SCHEDULER_ENABLED: bool = True
        SCHEDULER_DB_PATH: str = "data/scheduler.db"

        # 告警
        ALERT_WEBSOCKET_ENABLED: bool = True

except ImportError:
    # 回退：纯 dataclass
    from dataclasses import dataclass

    @dataclass
    class Settings:
        HOST: str = "0.0.0.0"
        PORT: int = 8000
        DEBUG: bool = False

        FUTU_HOST: str = "127.0.0.1"
        FUTU_PORT: int = 11111
        FUTU_TRADE_PWD: str = ""
        FUTU_MARKET: str = "HK"

        DATA_DIR: Path = Path("data")
        CACHE_DB_PATH: str = "data/quant_cache.db"
        DUCKDB_PATH: str = "data/analytics.duckdb"

        LOG_LEVEL: str = "INFO"
        LOG_FILE: Optional[str] = None

        SCHEDULER_ENABLED: bool = True
        SCHEDULER_DB_PATH: str = "data/scheduler.db"

        ALERT_WEBSOCKET_ENABLED: bool = True


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """获取单例配置（lru_cache 保证进程内唯一）"""
    return Settings()
