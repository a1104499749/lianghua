"""
市场数据领域服务（v2.5 DDD domains/market_data/services.py）

纯净实现：不引用 core/，内部内联核心业务逻辑。
未来 core/market_rules.py 等废弃后，本文件即为唯一实现来源。
"""
from __future__ import annotations

import pandas as pd
from typing import List, Optional
from dataclasses import dataclass
from enum import Enum


# ────────── A股规则（内联自 core/market_rules.py，DDD 纯净版）──────────


class BoardType(Enum):
    """板块类型"""
    MAIN = "main"
    GEM = "gem"
    STAR = "star"
    BSE = "bse"
    ST = "st"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class MarketRules:
    """A股交易规则值对象（DDD 纯净实现）"""
    COMMISSION_RATE: float = 0.0003
    COMMISSION_MIN: float = 5.0
    STAMP_TAX_RATE: float = 0.001
    TRANSFER_FEE_RATE: float = 0.00001
    LOT_SIZE: int = 100

    LIMIT_RATES = {
        BoardType.MAIN: 0.10,
        BoardType.GEM: 0.20,
        BoardType.STAR: 0.20,
        BoardType.BSE: 0.30,
        BoardType.ST: 0.05,
        BoardType.UNKNOWN: 0.10,
    }

    @staticmethod
    def get_board_type(code: str, name: str = "") -> BoardType:
        pure = code.split(".")[-1] if "." in code else code
        if name and ("ST" in name.upper() or "*ST" in name.upper()):
            return BoardType.ST
        if pure.startswith(("688", "689")):
            return BoardType.STAR
        if pure.startswith(("300", "301")):
            return BoardType.GEM
        if pure.startswith(("600", "601", "603", "605", "000", "001", "002", "003")):
            return BoardType.MAIN
        if pure.startswith(("8", "4")):
            return BoardType.BSE
        return BoardType.UNKNOWN

    @staticmethod
    def get_limit_rate(code: str, name: str = "") -> float:
        board = MarketRules.get_board_type(code, name)
        return MarketRules.LIMIT_RATES.get(board, 0.10)

    @staticmethod
    def calc_lot_shares(amount: float, price: float, side: str) -> int:
        """整手计算：买入按手数对齐，卖出可零股"""
        if price <= 0 or amount <= 0:
            return 0
        raw_shares = int(amount / price)
        if side.lower() == "buy":
            return (raw_shares // MarketRules.LOT_SIZE) * MarketRules.LOT_SIZE
        return raw_shares

    @staticmethod
    def is_shanghai(code: str) -> bool:
        pure = code.split(".")[-1] if "." in code else code
        return pure.startswith(("600", "601", "603", "605", "688"))

    @staticmethod
    def calc_buy_cost(price: float, shares: int, code: str = "") -> dict:
        """买入成本 = 佣金(万3，最低5) + 过户费(仅沪市，十万分1)"""
        turnover = price * shares
        commission = max(turnover * MarketRules.COMMISSION_RATE, MarketRules.COMMISSION_MIN)
        transfer_fee = 0.0
        if code and MarketRules.is_shanghai(code):
            transfer_fee = turnover * MarketRules.TRANSFER_FEE_RATE
        total_cost = turnover + commission + transfer_fee
        return {
            "turnover": turnover,
            "commission": round(commission, 2),
            "transfer_fee": round(transfer_fee, 2),
            "total_cost": round(total_cost, 2),
            "net_cost": round(total_cost, 2),
        }

    @staticmethod
    def calc_sell_cost(price: float, shares: int, code: str = "") -> dict:
        """卖出收入 = 佣金(万3，最低5) + 印花税(千1) + 过户费(仅沪市)"""
        turnover = price * shares
        commission = max(turnover * MarketRules.COMMISSION_RATE, MarketRules.COMMISSION_MIN)
        stamp_tax = turnover * MarketRules.STAMP_TAX_RATE
        transfer_fee = 0.0
        if code and MarketRules.is_shanghai(code):
            transfer_fee = turnover * MarketRules.TRANSFER_FEE_RATE
        total_fee = commission + stamp_tax + transfer_fee
        net_revenue = turnover - total_fee
        return {
            "turnover": turnover,
            "commission": round(commission, 2),
            "stamp_tax": round(stamp_tax, 2),
            "transfer_fee": round(transfer_fee, 2),
            "total_fee": round(total_fee, 2),
            "net_revenue": round(net_revenue, 2),
        }


# ────────── 虚拟 K 线 ─────────


class VirtualBarCalculator:
    """虚拟 K 线计算服务"""

    def calculate(self, df: pd.DataFrame, method: str = "heikin_ashi") -> pd.DataFrame:
        if method == "heikin_ashi":
            return self._heikin_ashi(df)
        if method == "line_break":
            return self._line_break(df)
        return df

    def _heikin_ashi(self, df: pd.DataFrame) -> pd.DataFrame:
        ha = pd.DataFrame(index=df.index)
        ha["close"] = (df["open"] + df["high"] + df["low"] + df["close"]) / 4
        ha["open"] = df["open"].iloc[0]
        ha["high"] = df["high"].copy()
        ha["low"] = df["low"].copy()
        for i in range(1, len(df)):
            ha.loc[df.index[i], "open"] = (ha.loc[df.index[i-1], "open"] + ha.loc[df.index[i-1], "close"]) / 2
            ha.loc[df.index[i], "high"] = max(
                ha.loc[df.index[i], "high"],
                ha.loc[df.index[i], "open"],
                ha.loc[df.index[i], "close"],
            )
            ha.loc[df.index[i], "low"] = min(
                ha.loc[df.index[i], "low"],
                ha.loc[df.index[i], "open"],
                ha.loc[df.index[i], "close"],
            )
        return ha

    def _line_break(self, df: pd.DataFrame, n: int = 3) -> pd.DataFrame:
        lb = pd.DataFrame(index=df.index)
        lb["close"] = df["close"]
        lb["open"] = df["close"].shift(1)
        return lb


# ────────── 分钟聚合 ─────────


class MinuteAggregator:
    """分钟 K 线聚合服务"""

    def aggregate(self, df: pd.DataFrame, period: str = "5min") -> pd.DataFrame:
        if "time_key" not in df.columns or len(df) == 0:
            return pd.DataFrame()
        plot_df = df.copy()
        plot_df["ts"] = pd.to_datetime(plot_df["time_key"])
        plot_df = plot_df.set_index("ts")
        freq_map = {"1min": "1T", "5min": "5T", "15min": "15T", "30min": "30T", "60min": "60T"}
        freq = freq_map.get(period.lower().replace("min", "min"), "5T")
        agg = plot_df.resample(freq).agg({
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
            "volume": "sum",
        }).dropna()
        agg["time_key"] = agg.index.strftime("%Y-%m-%d %H:%M:%S")
        return agg.reset_index(drop=True)


# ────────── 多周期分析 ─────────


class MultiPeriodAnalyzer:
    """多周期对齐分析服务"""

    PERIOD_MAP = {
        "K_1M": "1T", "K_3M": "3T", "K_5M": "5T", "K_10M": "10T",
        "K_15M": "15T", "K_30M": "30T", "K_60M": "60T", "K_120M": "120T",
        "K_DAY": "D", "K_WEEK": "W", "K_MON": "ME",
        "K_QUARTER": "QE", "K_YEAR": "YE",
    }

    def analyze(self, df: pd.DataFrame, periods: List[str] = None) -> dict:
        periods = periods or ["K_DAY", "K_WEEK"]
        result = {}
        for p in periods:
            freq = self.PERIOD_MAP.get(p, "D")
            agg = self._resample(df, freq)
            result[p] = agg
        return result

    def _resample(self, df: pd.DataFrame, freq: str) -> pd.DataFrame:
        if "time_key" not in df.columns or len(df) == 0:
            return pd.DataFrame()
        plot_df = df.copy()
        plot_df["ts"] = pd.to_datetime(plot_df["time_key"])
        plot_df = plot_df.set_index("ts")
        agg = plot_df.resample(freq).agg({
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
            "volume": "sum",
        }).dropna()
        agg["time_key"] = agg.index.strftime("%Y-%m-%d")
        return agg.reset_index(drop=True)


# ────────── 市场数据服务门面 ─────────


class MarketDataService:
    """市场数据领域服务（DDD 纯净实现）"""

    def __init__(self):
        self.market_rules = MarketRules()
        self.virtual_bar = VirtualBarCalculator()
        self.minute_aggregator = MinuteAggregator()
        self.multi_period = MultiPeriodAnalyzer()

    def calc_lot_shares(self, amount: float, price: float, side: str) -> int:
        return MarketRules.calc_lot_shares(amount, price, side)

    def calc_buy_cost(self, price: float, shares: int, code: str = "") -> dict:
        return MarketRules.calc_buy_cost(price, shares, code)

    def calc_sell_cost(self, price: float, shares: int, code: str = "") -> dict:
        return MarketRules.calc_sell_cost(price, shares, code)

    def calc_limit_prices(self, prev_close: float, code: str, name: str = "") -> tuple:
        rate = MarketRules.get_limit_rate(code, name)
        return round(prev_close * (1 + rate), 2), round(prev_close * (1 - rate), 2)

    def calc_virtual_bar(self, df: pd.DataFrame, method: str = "heikin_ashi") -> pd.DataFrame:
        return self.virtual_bar.calculate(df, method)

    def aggregate_minute(self, df: pd.DataFrame, period: str = "5min") -> pd.DataFrame:
        return self.minute_aggregator.aggregate(df, period)

    def multi_period_analysis(self, df: pd.DataFrame, periods: List[str] = None) -> dict:
        return self.multi_period.analyze(df, periods)
