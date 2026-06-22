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
    from pydantic import field_validator

    class Settings(BaseSettings):
        """全局配置（Pydantic Settings 版）"""
        model_config = SettingsConfigDict(
            env_file=".env",
            env_file_encoding="utf-8",
            case_sensitive=False,
            extra="ignore",
        )

        @staticmethod
        def _parse_comma_list(value):
            """将逗号分隔字符串解析为字符串列表，兼容 list/json 输入。"""
            if value is None:
                return []
            if isinstance(value, list):
                return [str(v).strip() for v in value if str(v).strip()]
            if isinstance(value, str):
                if not value.strip():
                    return []
                return [v.strip() for v in value.split(",") if v.strip()]
            return []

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

        # 富途实时订阅(v2.1 方式 C)
        REALTIME_ENABLED: bool = False
        REALTIME_CODES: list[str] = []
        REALTIME_SUBTYPES: list[str] = ["QUOTE"]
        REALTIME_DB_BATCH_SIZE: int = 200
        REALTIME_WS_BROADCAST: bool = True

        @field_validator("REALTIME_CODES", "REALTIME_SUBTYPES", mode="before")
        @classmethod
        def _validate_comma_lists(cls, v):
            return cls._parse_comma_list(v)

except ImportError:
    # 回退：纯 dataclass（Python 3.13 venv 无 pydantic-settings 时使用）
    from dataclasses import dataclass, field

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
        # 告警
        ALERT_WEBSOCKET_ENABLED: bool = True

        # 富途实时订阅(v2.1 方式 C)
        REALTIME_ENABLED: bool = False
        # dataclass 不允许 list 默认值，必须用 default_factory
        REALTIME_CODES: list[str] = field(default_factory=list)
        REALTIME_SUBTYPES: list[str] = field(default_factory=lambda: ["QUOTE"])
        REALTIME_DB_BATCH_SIZE: int = 200
        REALTIME_WS_BROADCAST: bool = True

        def __post_init__(self):
            """dataclass 回退模式下，解析 .env 中的逗号分隔 list 字段"""
            self._load_from_env()

        def _load_from_env(self) -> None:
            """从环境变量/.env 加载配置（dataclass 回退模式的简易实现）"""
            import os
            from pathlib import Path as _Path
            # 尝试读取 .env 文件
            env_path = _Path(".env")
            env_vars: dict[str, str] = {}
            if env_path.exists():
                for line in env_path.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, _, v = line.partition("=")
                    env_vars[k.strip()] = v.strip()
            # 合并 os.environ（os.environ 优先）
            for k, v in {**env_vars, **os.environ}.items():
                attr = k.upper()
                if not hasattr(self, attr):
                    continue
                cur = getattr(self, attr)
                if isinstance(cur, bool):
                    setattr(self, attr, v.strip().lower() in ("1", "true", "yes", "on"))
                elif isinstance(cur, int):
                    try:
                        setattr(self, attr, int(v))
                    except ValueError:
                        pass
                elif isinstance(cur, list):
                    # 支持 JSON 数组或逗号分隔
                    import json as _json
                    try:
                        parsed = _json.loads(v)
                        if isinstance(parsed, list):
                            setattr(self, attr, [str(x).strip() for x in parsed if str(x).strip()])
                            continue
                    except (_json.JSONDecodeError, TypeError):
                        pass
                    setattr(self, attr, [x.strip() for x in v.split(",") if x.strip()])
                elif isinstance(cur, str):
                    setattr(self, attr, v)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """获取单例配置（lru_cache 保证进程内唯一）"""
    return Settings()
