"""
配置文件 - 富途量化分析系统
"""
import os

# ===== 数据缓存 =====
# DATA_DIR 指向项目根目录的 data/ 文件夹（config.py 在 backend/ 下）
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(_PROJECT_ROOT, "data")
DB_PATH = os.path.join(DATA_DIR, "quant_cache.db")
STOCKS_FILE = os.path.join(DATA_DIR, "stocks.json")

# ===== 股票代码配置 =====
DEFAULT_STOCKS = {
    "工业富联": {"a_share": "SH.601138", "hk": None},
    "比亚迪": {"a_share": "SZ.002594", "hk": "HK.01211"},
    "东方财富": {"a_share": "SZ.300059", "hk": None},
    "三峡能源": {"a_share": "SH.600905", "hk": None},
}


def load_stocks():
    """从 stocks.json 加载股票列表，不存在则使用 DEFAULT_STOCKS"""
    import json as _json
    if os.path.exists(STOCKS_FILE):
        try:
            with open(STOCKS_FILE, "r", encoding="utf-8") as f:
                data = _json.load(f)
            if data:
                return data
        except Exception:
            pass
    return dict(DEFAULT_STOCKS)


def save_stocks(stocks_dict):
    """保存股票列表到 stocks.json"""
    import json as _json
    os.makedirs(os.path.dirname(STOCKS_FILE), exist_ok=True)
    with open(STOCKS_FILE, "w", encoding="utf-8") as f:
        _json.dump(stocks_dict, f, ensure_ascii=False, indent=2)


# 运行时股票列表（动态加载）
STOCKS = load_stocks()

# 一键操作用的股票列表（扁平化）
STOCK_CODES = [
    {"name": name, "code": info["a_share"], "hk": info.get("hk")}
    for name, info in STOCKS.items()
]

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

# 常用K线类型列表（按优先级排序：日线→月线→年线→分钟从大到小）
KLINE_TYPE_PRIORITY = [
    "K_DAY",       # 日线（最高优先级，点击股票后立即显示）
    "K_WEEK",      # 周线
    "K_MON",       # 月线
    "K_QUARTER",   # 季线
    "K_YEAR",      # 年线
    "K_60M",       # 60分钟
    "K_30M",       # 30分钟
    "K_15M",       # 15分钟
    "K_10M",       # 10分钟
    "K_5M",        # 5分钟
    "K_3M",        # 3分钟
    "K_1M",        # 1分钟（最低优先级）
]

# 长周期K线类型 — 数据量小（上市20年 ≈ 1000根周线/240根月线/80根季线/20根年线），默认全量拉取
LONG_PERIOD_TYPES = {'K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR'}

# 向后兼容
COMMON_KLINE_TYPES = KLINE_TYPE_PRIORITY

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

# ===== 预警配置 =====
ALERT_CONFIG = {
    "enabled": True,               # 是否启用预警
    "poll_interval": 60,           # 轮询间隔（秒）
    "max_history": 500,            # 最大历史记录数
    "cooldown_seconds": 300,       # 同一规则触发冷却时间（秒）
}

# ===== Web 配置 =====
WEB_HOST = "127.0.0.1"
WEB_PORT = 5023
DEBUG = True
