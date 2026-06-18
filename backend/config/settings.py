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
        FUTU_USER_ID: int = 0

        # 数据目录(统一为 Path 对象,不再 str 拼接)
        DATA_DIR: Path = Path("data")
        # CACHE_DB_PATH 由 DATA_DIR 派生(单一真相源),转换 str 给 sqlite3/duckdb 用
        @property
        def CACHE_DB_PATH(self) -> str:
            return str(self.DATA_DIR / "quant_cache.db")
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
        FUTU_USER_ID: int = 0

        DATA_DIR: Path = Path("data")
        # dataclass 模式下 @property 仍可用,所以行为与 pydantic 版一致
        @property
        def CACHE_DB_PATH(self) -> str:
            return str(self.DATA_DIR / "quant_cache.db")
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
