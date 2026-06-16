"""
因子上下文服务（v2.5 DDD domains/factor/services.py）

因子计算门面（DDD 纯净版），不引用 factors/ 旧模块。
所有 29 个因子实现都内联在本文件中。
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Callable

from .entities import Factor, FactorValue, FactorCategory


# ────────── 因子实现注册表 ──────────


FACTOR_REGISTRY: Dict[str, Callable[[pd.DataFrame], pd.Series]] = {}


def _register(name: str, category: FactorCategory, description: str = ""):
    """装饰器：注册因子函数"""
    def decorator(fn: Callable[[pd.DataFrame], pd.Series]):
        FACTOR_REGISTRY[name] = fn
        return fn
    return decorator


# ────────── 动量类因子 ──────────


@_register("momentum_5", FactorCategory.MOMENTUM, "5日动量")
def momentum_5(df: pd.DataFrame) -> pd.Series:
    return df["close"].pct_change(5)


@_register("momentum_10", FactorCategory.MOMENTUM, "10日动量")
def momentum_10(df: pd.DataFrame) -> pd.Series:
    return df["close"].pct_change(10)


@_register("momentum_20", FactorCategory.MOMENTUM, "20日动量")
def momentum_20(df: pd.DataFrame) -> pd.Series:
    return df["close"].pct_change(20)


@_register("momentum_60", FactorCategory.MOMENTUM, "60日动量")
def momentum_60(df: pd.DataFrame) -> pd.Series:
    return df["close"].pct_change(60)


# ────────── 均值回归类 ──────────


@_register("reversion_5", FactorCategory.MEAN_REVERSION, "5日反转")
def reversion_5(df: pd.DataFrame) -> pd.Series:
    return -df["close"].pct_change(5)


@_register("reversion_10", FactorCategory.MEAN_REVERSION, "10日反转")
def reversion_10(df: pd.DataFrame) -> pd.Series:
    return -df["close"].pct_change(10)


@_register("reversion_20", FactorCategory.MEAN_REVERSION, "20日反转")
def reversion_20(df: pd.DataFrame) -> pd.Series:
    return -df["close"].pct_change(20)


# ────────── 波动率类 ──────────


@_register("volatility_5", FactorCategory.VOLATILITY, "5日波动率")
def volatility_5(df: pd.DataFrame) -> pd.Series:
    return df["close"].pct_change().rolling(5).std()


@_register("volatility_20", FactorCategory.VOLATILITY, "20日波动率")
def volatility_20(df: pd.DataFrame) -> pd.Series:
    return df["close"].pct_change().rolling(20).std()


@_register("volatility_60", FactorCategory.VOLATILITY, "60日波动率")
def volatility_60(df: pd.DataFrame) -> pd.Series:
    return df["close"].pct_change().rolling(60).std()


# ────────── 成交量类 ──────────


@_register("volume_ratio_5", FactorCategory.VOLUME, "5日均量比")
def volume_ratio_5(df: pd.DataFrame) -> pd.Series:
    return df["volume"] / df["volume"].rolling(5).mean()


@_register("volume_ratio_20", FactorCategory.VOLUME, "20日均量比")
def volume_ratio_20(df: pd.DataFrame) -> pd.Series:
    return df["volume"] / df["volume"].rolling(20).mean()


@_register("volume_change", FactorCategory.VOLUME, "成交量变化率")
def volume_change(df: pd.DataFrame) -> pd.Series:
    return df["volume"].pct_change(5)


# ────────── 趋势类 ──────────


@_register("ma_cross_5_20", FactorCategory.TREND, "5/20日均线差")
def ma_cross_5_20(df: pd.DataFrame) -> pd.Series:
    return (df["close"].rolling(5).mean() - df["close"].rolling(20).mean()) / df["close"]


@_register("ma_cross_10_30", FactorCategory.TREND, "10/30日均线差")
def ma_cross_10_30(df: pd.DataFrame) -> pd.Series:
    return (df["close"].rolling(10).mean() - df["close"].rolling(30).mean()) / df["close"]


@_register("ma_cross_5_60", FactorCategory.TREND, "5/60日均线差")
def ma_cross_5_60(df: pd.DataFrame) -> pd.Series:
    return (df["close"].rolling(5).mean() - df["close"].rolling(60).mean()) / df["close"]


@_register("trend_strength", FactorCategory.TREND, "趋势强度(20日)")
def trend_strength(df: pd.DataFrame) -> pd.Series:
    ma = df["close"].rolling(20).mean()
    return (df["close"] - ma) / ma


# ────────── 隔夜跳空 ──────────


@_register("overnight_gap", FactorCategory.OVERNIGHT, "隔夜跳空")
def overnight_gap(df: pd.DataFrame) -> pd.Series:
    return (df["open"] - df["close"].shift(1)) / df["close"].shift(1)


@_register("intraday_return", FactorCategory.OVERNIGHT, "日内收益率")
def intraday_return(df: pd.DataFrame) -> pd.Series:
    return (df["close"] - df["open"]) / df["open"]


# ────────── 技术指标类 ──────────


@_register("rsi_14", FactorCategory.TECHNICAL, "14日RSI")
def rsi_14(df: pd.DataFrame) -> pd.Series:
    delta = df["close"].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


@_register("macd_signal", FactorCategory.TECHNICAL, "MACD信号")
def macd_signal(df: pd.DataFrame) -> pd.Series:
    ema12 = df["close"].ewm(span=12, adjust=False).mean()
    ema26 = df["close"].ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False).mean()
    return (macd - signal) / df["close"]


@_register("boll_position", FactorCategory.TECHNICAL, "布林带位置")
def boll_position(df: pd.DataFrame) -> pd.Series:
    ma20 = df["close"].rolling(20).mean()
    std20 = df["close"].rolling(20).std()
    upper = ma20 + 2 * std20
    lower = ma20 - 2 * std20
    return (df["close"] - lower) / (upper - lower)


@_register("atr_14", FactorCategory.TECHNICAL, "14日ATR占比")
def atr_14(df: pd.DataFrame) -> pd.Series:
    tr = pd.concat([
        df["high"] - df["low"],
        (df["high"] - df["close"].shift(1)).abs(),
        (df["low"] - df["close"].shift(1)).abs(),
    ], axis=1).max(axis=1)
    return tr.rolling(14).mean() / df["close"]


@_register("k_value", FactorCategory.TECHNICAL, "KDJ-K值")
def k_value(df: pd.DataFrame) -> pd.Series:
    low_n = df["low"].rolling(9).min()
    high_n = df["high"].rolling(9).max()
    rsv = (df["close"] - low_n) / (high_n - low_n).replace(0, np.nan) * 100
    return rsv.ewm(alpha=1/3, adjust=False).mean()


@_register("d_value", FactorCategory.TECHNICAL, "KDJ-D值")
def d_value(df: pd.DataFrame) -> pd.Series:
    return k_value(df).ewm(alpha=1/3, adjust=False).mean()


# ────────── 价格位置类 ──────────


@_register("hl_ratio", FactorCategory.VOLATILITY, "振幅")
def hl_ratio(df: pd.DataFrame) -> pd.Series:
    return (df["high"] - df["low"]) / df["close"]


@_register("close_position", FactorCategory.TECHNICAL, "收盘价位置")
def close_position(df: pd.DataFrame) -> pd.Series:
    return (df["close"] - df["low"]) / (df["high"] - df["low"]).replace(0, np.nan)


@_register("amount_ratio_5", FactorCategory.VOLUME, "5日均成交额比")
def amount_ratio_5(df: pd.DataFrame) -> pd.Series:
    amt = df["close"] * df["volume"]
    return amt / amt.rolling(5).mean()


@_register("turnover_stability", FactorCategory.VOLUME, "换手率稳定性")
def turnover_stability(df: pd.DataFrame) -> pd.Series:
    vol = df["volume"].rolling(20).std()
    return vol / df["volume"].rolling(20).mean()


@_register("price_ma_ratio", FactorCategory.TREND, "现价/MA20 比")
def price_ma_ratio(df: pd.DataFrame) -> pd.Series:
    return df["close"] / df["close"].rolling(20).mean()


# ────────── 因子计算服务 ──────────


class FactorCalculator:
    """因子计算服务门面（DDD 纯净实现）"""

    def __init__(self):
        self._registry = FACTOR_REGISTRY

    def list_factors(self) -> List[str]:
        """列出所有已注册因子"""
        return sorted(self._registry.keys())

    def compute(self, factor_name: str, df: pd.DataFrame) -> pd.Series:
        """计算单个因子"""
        fn = self._registry.get(factor_name)
        if fn is None:
            raise KeyError(f"unknown factor: {factor_name}")
        return fn(df)

    def batch_compute(
        self,
        factor_names: List[str],
        df: pd.DataFrame,
    ) -> pd.DataFrame:
        """批量计算因子"""
        out = pd.DataFrame(index=df.index)
        for name in factor_names:
            try:
                out[name] = self.compute(name, df)
            except Exception:
                out[name] = np.nan
        return out

    @property
    def factor_count(self) -> int:
        return len(self._registry)
