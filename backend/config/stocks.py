"""
股票列表配置（v2.5 DDD config/stocks.py）

将旧 config.py 中的 DEFAULT_STOCKS / STOCK_CODES / load_stocks 迁移至此。
"""
import os
import json

# 数据目录
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DATA_DIR = os.path.join(_PROJECT_ROOT, "data")
STOCKS_FILE = os.path.join(_DATA_DIR, "stocks.json")
DB_PATH = os.path.join(_DATA_DIR, "quant_cache.db")

DEFAULT_STOCKS = {
    "工业富联": {"a_share": "SH.601138", "hk": None},
    "比亚迪": {"a_share": "SZ.002594", "hk": "HK.01211"},
    "东方财富": {"a_share": "SZ.300059", "hk": None},
    "三峡能源": {"a_share": "SH.600905", "hk": None},
}


def load_stocks():
    """从 stocks.json 加载股票列表，不存在则使用 DEFAULT_STOCKS"""
    if os.path.exists(STOCKS_FILE):
        try:
            with open(STOCKS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if data:
                return data
        except Exception:
            pass
    return dict(DEFAULT_STOCKS)


def save_stocks(stocks_dict):
    """保存股票列表到 stocks.json"""
    os.makedirs(os.path.dirname(STOCKS_FILE), exist_ok=True)
    with open(STOCKS_FILE, "w", encoding="utf-8") as f:
        json.dump(stocks_dict, f, ensure_ascii=False, indent=2)


STOCKS = load_stocks()
STOCK_CODES = [
    {"name": name, "code": info["a_share"], "hk": info.get("hk")}
    for name, info in STOCKS.items()
]
