"""
K线类型与全市场配置（v2.5 DDD config/kline.py）

迁移自旧 config.py：KL_TYPE_MAP / KLINE_TYPE_PRIORITY / LONG_PERIOD_TYPES /
MA_PERIODS / EMA_PERIODS / STOCK_INDUSTRY / FUTU_*。
"""
# ===== K 线类型映射 =====
KL_TYPE_MAP = {
    "1m": "K_1M",
    "3m": "K_3M",
    "5m": "K_5M",
    "10m": "K_10M",
    "15m": "K_15M",
    "30m": "K_30M",
    "60m": "K_60M",
    "120m": "K_120M",
    "180m": "K_180M",
    "240m": "K_240M",
    "day": "K_DAY",
    "week": "K_WEEK",
    "month": "K_MON",
    "quarter": "K_QUARTER",
    "year": "K_YEAR",
}

KLINE_TYPE_PRIORITY = [
    "K_DAY",
    "K_WEEK",
    "K_MON",
    "K_QUARTER",
    "K_YEAR",
    "K_60M",
    "K_30M",
    "K_15M",
    "K_10M",
    "K_5M",
    "K_3M",
    "K_1M",
]

LONG_PERIOD_TYPES = {"K_WEEK", "K_MON", "K_QUARTER", "K_YEAR"}

# ===== 均线周期 =====
MA_PERIODS = [5, 10, 20, 30, 60, 120, 250]
EMA_PERIODS = [5, 10, 20, 30, 60, 120, 250]

# ===== 行业映射 =====
STOCK_INDUSTRY = {
    "SH.601138": "电子设备制造",
    "SZ.002594": "新能源汽车",
    "SZ.300059": "互联网金融",
    "SH.600905": "新能源发电",
}

# ===== Futu API 配置 =====
FUTU_HOST = "127.0.0.1"
FUTU_PORT = 11111
FUTU_USER_ID = 7320091
