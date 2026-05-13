"""
配置文件 - 富途量化分析系统
"""

# ===== 股票代码配置 =====
STOCKS = {
    "工业富联": {"a_share": "SH.601138", "hk": None},
    "比亚迪": {"a_share": "SZ.002594", "hk": "HK.01211"},
    "东方财富": {"a_share": "SZ.300059", "hk": None},
    "三峡能源": {"a_share": "SH.600905", "hk": None},
}

# 行业板块映射（通过 get_owner_plate 自动获取，此处为备用）
STOCK_INDUSTRY = {
    "SH.601138": "电子设备制造",
    "SZ.002594": "新能源汽车",
    "SZ.300059": "互联网金融",
    "SH.600905": "新能源发电",
}

# ===== Futu API 配置 =====
FUTU_HOST = "127.0.0.1"
FUTU_PORT = 11111
FUTU_USER_ID = 7320091  # 牛牛号

# K线类型映射
KL_TYPE_MAP = {
    "1m": "K_1M",
    "5m": "K_5M",
    "15m": "K_15M",
    "30m": "K_30M",
    "60m": "K_60M",
    "day": "K_DAY",
    "week": "K_WEEK",
    "month": "K_MON",
}

# ===== 均线配置 =====
MA_PERIODS = [5, 10, 20, 30, 60, 120, 250]
EMA_PERIODS = [5, 10, 20, 30, 60, 120, 250]

# ===== 异常检测参数 =====
ANOMALY_CONFIG = {
    "volume_multiplier": 3.0,      # 成交量超过均量N倍视为异常
    "price_change_threshold": 0.05,  # 涨跌幅超过5%视为异常
    "amplitude_threshold": 0.08,     # 振幅超过8%视为异常
    "capital_flow_threshold": 1e8,   # 资金流超过1亿视为异常
    "lookback_days": 60,             # 回看天数
}

# ===== 回测参数 =====
BACKTEST_CONFIG = {
    "initial_capital": 1_000_000,   # 初始资金100万
    "commission_rate": 0.0003,      # 佣金费率
    "stamp_tax_rate": 0.001,        # 印花税（卖出）
    "slippage": 0.001,              # 滑点
    "position_size": 0.5,           # 单次仓位比例
}

# ===== Web 配置 =====
WEB_HOST = "0.0.0.0"
WEB_PORT = 8888
DEBUG = True

# ===== 数据缓存 =====
import os
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
DB_PATH = os.path.join(DATA_DIR, "quant_cache.db")
