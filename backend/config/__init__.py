"""配置层入口（v2.5 DDD config/）

聚合：Settings / STOCKS / K线 / 回测 / 异常 / 告警 / Web 配置
所有从旧 config.py 迁移的常量通过本包顶层导入即可访问。
"""
from .settings import Settings, get_settings
from .stocks import (
    STOCKS, STOCK_CODES, DEFAULT_STOCKS,
    DB_PATH, STOCKS_FILE,
    load_stocks, save_stocks,
)
from .kline import (
    KL_TYPE_MAP, KLINE_TYPE_PRIORITY, LONG_PERIOD_TYPES,
    MA_PERIODS, EMA_PERIODS, STOCK_INDUSTRY,
)
from .business import (
    BACKTEST_CONFIG, ANOMALY_CONFIG, ALERT_CONFIG,
    WEB_HOST, WEB_PORT, DEBUG,
)

__all__ = [
    "Settings", "get_settings",
    "STOCKS", "STOCK_CODES", "DEFAULT_STOCKS",
    "DB_PATH", "STOCKS_FILE",
    "load_stocks", "save_stocks",
    "KL_TYPE_MAP", "KLINE_TYPE_PRIORITY", "LONG_PERIOD_TYPES",
    "MA_PERIODS", "EMA_PERIODS", "STOCK_INDUSTRY",
    "BACKTEST_CONFIG", "ANOMALY_CONFIG", "ALERT_CONFIG",
    "WEB_HOST", "WEB_PORT", "DEBUG",
]
