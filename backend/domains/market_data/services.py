"""
市场数据领域服务（v2.8 DDD domains/market_data/services.py）

v2.8 变更：BoardType / MarketRules 抽到 shared.domain.market_rules（Shared Kernel）。
            详见 docs/trae规则/reports/fix-report-2026-06-22.md

纯净实现：不引用 core/，内部内联核心业务逻辑。
未来 core/market_rules.py 等废弃后，本文件即为唯一实现来源。
"""
from __future__ import annotations

import pandas as pd
from typing import List, Optional

# v2.8: MarketRules / BoardType 已抽到 Shared Kernel
# 仍可从本路径导入以保持向后兼容（重导出）
from shared.domain.market_rules import BoardType, MarketRules  # noqa: F401


# ────────── A股规则 ──────────
# BoardType / MarketRules 现位于 shared.domain.market_rules（v2.8 DDD 调整）
# 保留 `from domains.market_data.services import MarketRules` 兼容老代码。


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
