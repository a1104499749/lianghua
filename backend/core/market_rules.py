"""
A股交易规则模块
- T+1 规则: 今日买入，次日才能卖出
- 涨跌停限制: 主板±10%, 创业板±20%, ST±5%, 科创板±20%
- 交易成本: 佣金(万3, 最低5元) + 印花税(千1, 仅卖出) + 过户费(十万1, 仅上海)
- 整手规则: 买入必须100股整数倍，卖出可零股
"""
import logging
from enum import Enum
from typing import Optional, Tuple

import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


class BoardType(Enum):
    """板块类型"""
    MAIN = "main"           # 主板 (600xxx, 601xxx, 603xxx, 000xxx, 001xxx, 002xxx, 003xxx)
    GEM = "gem"             # 创业板 (300xxx, 301xxx)
    STAR = "star"           # 科创板 (688xxx, 689xxx)
    BSE = "bse"             # 北交所 (8xxxxx, 4xxxxx)
    ST = "st"               # ST/*ST (名称含 ST)
    UNKNOWN = "unknown"


class MarketRules:
    """A股交易规则引擎"""

    # ===== 涨跌停幅度配置 =====
    LIMIT_RATES = {
        BoardType.MAIN: 0.10,       # 主板 ±10%
        BoardType.GEM: 0.20,        # 创业板 ±20%
        BoardType.STAR: 0.20,       # 科创板 ±20%
        BoardType.BSE: 0.30,        # 北交所 ±30%
        BoardType.ST: 0.05,         # ST ±5%
        BoardType.UNKNOWN: 0.10,    # 未知默认 ±10%
    }

    # ===== 交易成本配置 =====
    COMMISSION_RATE = 0.0003        # 佣金费率 万3
    COMMISSION_MIN = 5.0            # 佣金最低 5 元
    STAMP_TAX_RATE = 0.001          # 印花税 千1 (仅卖出)
    TRANSFER_FEE_RATE = 0.00001    # 过户费 十万分1 (仅上海)

    # ===== 整手规则 =====
    LOT_SIZE = 100                  # 一手 = 100股

    @staticmethod
    def get_board_type(code: str, name: str = "") -> BoardType:
        """
        根据股票代码和名称判断板块类型

        Args:
            code: 股票代码 (如 'SH.601138', 'SZ.300059')
            name: 股票名称 (用于判断ST)

        Returns:
            BoardType 枚举值
        """
        # 提取纯数字代码
        pure_code = code.split(".")[-1] if "." in code else code

        # ST判断优先（名称中含ST）
        if name and ("ST" in name.upper() or "*ST" in name.upper()):
            return BoardType.ST

        # 按代码前缀判断
        if pure_code.startswith(("688", "689")):
            return BoardType.STAR
        elif pure_code.startswith(("300", "301")):
            return BoardType.GEM
        elif pure_code.startswith(("600", "601", "603", "605", "000", "001", "002", "003")):
            return BoardType.MAIN
        elif pure_code.startswith(("8", "4")):
            return BoardType.BSE
        else:
            return BoardType.UNKNOWN

    @staticmethod
    def get_limit_rate(code: str, name: str = "") -> float:
        """
        获取股票涨跌停幅度

        Args:
            code: 股票代码
            name: 股票名称

        Returns:
            涨跌停幅度 (如 0.10 表示 ±10%)
        """
        board = MarketRules.get_board_type(code, name)
        return MarketRules.LIMIT_RATES.get(board, 0.10)

    @staticmethod
    def calc_limit_prices(prev_close: float, code: str, name: str = "") -> Tuple[float, float]:
        """
        计算涨停价和跌停价

        Args:
            prev_close: 前收盘价
            code: 股票代码
            name: 股票名称

        Returns:
            (涨停价, 跌停价)，保留2位小数
        """
        limit_rate = MarketRules.get_limit_rate(code, name)
        limit_up = round(prev_close * (1 + limit_rate), 2)
        limit_down = round(prev_close * (1 - limit_rate), 2)
        return limit_up, limit_down

    @staticmethod
    def is_limit_up(price: float, prev_close: float, code: str, name: str = "") -> bool:
        """
        判断是否涨停

        Args:
            price: 当前价格
            prev_close: 前收盘价
            code: 股票代码
            name: 股票名称

        Returns:
            是否涨停
        """
        if prev_close <= 0:
            return False
        limit_up, _ = MarketRules.calc_limit_prices(prev_close, code, name)
        # 涨停价附近0.01元容差
        return price >= limit_up - 0.01

    @staticmethod
    def is_limit_down(price: float, prev_close: float, code: str, name: str = "") -> bool:
        """
        判断是否跌停

        Args:
            price: 当前价格
            prev_close: 前收盘价
            code: 股票代码
            name: 股票名称

        Returns:
            是否跌停
        """
        if prev_close <= 0:
            return False
        _, limit_down = MarketRules.calc_limit_prices(prev_close, code, name)
        # 跌停价附近0.01元容差
        return price <= limit_down + 0.01

    @staticmethod
    def can_buy(price: float, prev_close: float, code: str, name: str = "") -> bool:
        """
        判断是否可以买入 (涨停时无法买入)

        Returns:
            是否可以买入
        """
        return not MarketRules.is_limit_up(price, prev_close, code, name)

    @staticmethod
    def can_sell(price: float, prev_close: float, code: str, name: str = "") -> bool:
        """
        判断是否可以卖出 (跌停时无法卖出)

        Returns:
            是否可以卖出
        """
        return not MarketRules.is_limit_down(price, prev_close, code, name)

    @staticmethod
    def is_shanghai(code: str) -> bool:
        """判断是否为上海股票 (需收取过户费)"""
        pure_code = code.split(".")[-1] if "." in code else code
        prefix = code.split(".")[0] if "." in code else ""
        return prefix == "SH" or pure_code.startswith(("6", "9"))

    @staticmethod
    def calc_buy_cost(price: float, shares: int, code: str) -> dict:
        """
        计算买入成本

        Args:
            price: 买入价格
            shares: 买入股数
            code: 股票代码

        Returns:
            {
                "stock_cost": 股票价值,
                "commission": 佣金,
                "transfer_fee": 过户费,
                "total_cost": 总成本,
                "total_fee": 总费用,
            }
        """
        stock_cost = price * shares

        # 佣金 (万3, 最低5元)
        commission = max(stock_cost * MarketRules.COMMISSION_RATE, MarketRules.COMMISSION_MIN)

        # 过户费 (仅上海股票)
        transfer_fee = 0.0
        if MarketRules.is_shanghai(code):
            transfer_fee = stock_cost * MarketRules.TRANSFER_FEE_RATE

        total_fee = commission + transfer_fee
        total_cost = stock_cost + total_fee

        return {
            "stock_cost": stock_cost,
            "commission": round(commission, 2),
            "transfer_fee": round(transfer_fee, 2),
            "stamp_tax": 0.0,
            "total_fee": round(total_fee, 2),
            "total_cost": round(total_cost, 2),
        }

    @staticmethod
    def calc_sell_cost(price: float, shares: int, code: str) -> dict:
        """
        计算卖出成本

        Args:
            price: 卖出价格
            shares: 卖出股数
            code: 股票代码

        Returns:
            {
                "stock_revenue": 股票价值,
                "commission": 佣金,
                "stamp_tax": 印花税,
                "transfer_fee": 过户费,
                "total_fee": 总费用,
                "net_revenue": 净收入,
            }
        """
        stock_revenue = price * shares

        # 佣金 (万3, 最低5元)
        commission = max(stock_revenue * MarketRules.COMMISSION_RATE, MarketRules.COMMISSION_MIN)

        # 印花税 (千1, 仅卖出)
        stamp_tax = stock_revenue * MarketRules.STAMP_TAX_RATE

        # 过户费 (仅上海股票)
        transfer_fee = 0.0
        if MarketRules.is_shanghai(code):
            transfer_fee = stock_revenue * MarketRules.TRANSFER_FEE_RATE

        total_fee = commission + stamp_tax + transfer_fee
        net_revenue = stock_revenue - total_fee

        return {
            "stock_revenue": stock_revenue,
            "commission": round(commission, 2),
            "stamp_tax": round(stamp_tax, 2),
            "transfer_fee": round(transfer_fee, 2),
            "total_fee": round(total_fee, 2),
            "net_revenue": round(net_revenue, 2),
        }

    @staticmethod
    def calc_lot_shares(amount: float, price: float, direction: str = "buy") -> int:
        """
        计算整手股数

        Args:
            amount: 可用金额 (买入) 或 持仓股数 (卖出)
            price: 股票价格
            direction: "buy" (必须100整数倍) 或 "sell" (可零股)

        Returns:
            股数
        """
        if price <= 0:
            return 0

        if direction == "buy":
            # 买入必须100股整数倍
            return int(amount / (price * MarketRules.LOT_SIZE)) * MarketRules.LOT_SIZE
        else:
            # 卖出可零股
            return int(amount)


class TPlus1Tracker:
    """
    T+1 规则追踪器

    追踪每只股票的买入日期，确保不会在买入当日卖出。
    用于回测引擎中逐Bar处理时判断是否可以卖出。
    """

    def __init__(self):
        # {code: buy_date_str} 记录每只股票的最后买入日期
        self._buy_dates = {}

    def record_buy(self, code: str, date_key: str):
        """记录买入日期"""
        self._buy_dates[code] = date_key

    def can_sell(self, code: str, current_date: str) -> bool:
        """
        判断当前日期是否可以卖出

        Args:
            code: 股票代码
            current_date: 当前日期字符串 (如 '2026-01-15')

        Returns:
            是否可以卖出 (买入次日及以后才能卖出)
        """
        buy_date = self._buy_dates.get(code)
        if buy_date is None:
            return True  # 没有买入记录，说明是之前持有的，可以卖

        # 日期比较: 当前日期 > 买入日期 才能卖出
        return current_date > buy_date

    def clear(self, code: str = None):
        """清除记录"""
        if code:
            self._buy_dates.pop(code, None)
        else:
            self._buy_dates.clear()


def enrich_kline_with_market_info(df: pd.DataFrame, code: str, name: str = "") -> pd.DataFrame:
    """
    为K线数据添加市场规则信息列

    Args:
        df: K线数据 (需含 close, open, high, low 列)
        code: 股票代码
        name: 股票名称

    Returns:
        添加了以下列的 DataFrame:
        - prev_close: 前收盘价
        - limit_up: 涨停价
        - limit_down: 跌停价
        - is_limit_up: 是否涨停 (bool)
        - is_limit_down: 是否跌停 (bool)
        - change_rate: 涨跌幅 (如果没有的话)
    """
    df = df.copy()

    # 前收盘价
    if "last_close" in df.columns:
        df["prev_close"] = df["last_close"]
    elif "prev_close" not in df.columns:
        df["prev_close"] = df["close"].shift(1)

    # 涨跌幅
    if "change_rate" not in df.columns:
        df["change_rate"] = (df["close"] - df["prev_close"]) / df["prev_close"]

    # 涨跌停价
    limit_rate = MarketRules.get_limit_rate(code, name)
    df["limit_up"] = (df["prev_close"] * (1 + limit_rate)).round(2)
    df["limit_down"] = (df["prev_close"] * (1 - limit_rate)).round(2)

    # 涨跌停判断
    df["is_limit_up"] = df["close"] >= df["limit_up"] - 0.01
    df["is_limit_down"] = df["close"] <= df["limit_down"] + 0.01

    return df
