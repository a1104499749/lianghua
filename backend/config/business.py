"""
业务配置（v2.5 DDD config/business.py）

迁移自旧 config.py：BACKTEST_CONFIG / ANOMALY_CONFIG / ALERT_CONFIG / WEB_*。
"""
BACKTEST_CONFIG = {
    "initial_capital": 1_000_000,
    "commission_rate": 0.0003,
    "stamp_tax_rate": 0.001,
    "slippage": 0.001,
    "position_size": 0.5,
}

ANOMALY_CONFIG = {
    "volume_multiplier": 3.0,
    "price_change_threshold": 0.05,
    "amplitude_threshold": 0.08,
    "capital_flow_threshold": 1e8,
    "lookback_days": 60,
}

ALERT_CONFIG = {
    "enabled": True,
    "poll_interval": 60,
    "max_history": 500,
    "cooldown_seconds": 300,
}

WEB_HOST = "127.0.0.1"
WEB_PORT = 5023
DEBUG = True
