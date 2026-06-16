"""
因子上下文服务（v2.5 DDD domains/factor/services.py）

因子计算门面（DDD 纯净版），不引用 factors/ 旧模块。
所有 29 个因子实现都内联在本文件中。

L1 因子算法策略（v2.7）：
- 能直接接入 TA-Lib 的因子（RSI/MACD/BBANDS/ATR/KDJ/SMA/STDDEV 等）改为 TA-Lib 实现
- 无 TA-Lib 直接映射的因子（overnight_gap/intraday_return/close_position/hl_ratio/
  volume_ratio_*/amount_ratio_5/turnover_stability/volume_change）保留手写 pandas/numpy
- TA-Lib 不可用时自动 fallback 到等价手写实现（保证 DDD 领域层零硬依赖）
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from typing import Dict, List, Callable

from .entities import FactorCategory

# ────────── TA-Lib 可选依赖（领域层零硬依赖） ──────────

try:
    import talib  # type: ignore
    _HAS_TALIB = True
except ImportError:  # pragma: no cover - 环境差异
    talib = None  # type: ignore
    _HAS_TALIB = False


def _to_series(arr: np.ndarray, index: pd.Index) -> pd.Series:
    """将 TA-Lib 输出的 ndarray 转回 pd.Series（保留 NaN）"""
    return pd.Series(arr, index=index, dtype="float64")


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
    # pct_change 更直观，TA-Lib 的 MOM 是绝对差值、ROCR 是比值，语义不一致，保留手写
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


def _volatility_talib(df: pd.DataFrame, period: int) -> pd.Series:
    """TA-Lib 实现：波动率 = STDDEV(pct_change, period)

    注：不使用 talib.ROCP（TA-Lib 0.6.8 的 ROCP 有 10 期 warmup，与 pandas pct_change 不一致），
    改为直接对 pandas pct_change 结果调用 talib.STDDEV（ddof=0，与 pandas ddof=0 一致）。
    """
    rocp = df["close"].pct_change().values.astype("float64")
    std = talib.STDDEV(rocp, timeperiod=period, nbdev=1.0)
    return _to_series(std, df.index)


def _volatility_pandas(df: pd.DataFrame, period: int) -> pd.Series:
    """手写 fallback：与 TA-Lib 等价（ddof=0，与 talib.STDDEV 一致）"""
    return df["close"].pct_change().rolling(period).std(ddof=0)


@_register("volatility_5", FactorCategory.VOLATILITY, "5日波动率")
def volatility_5(df: pd.DataFrame) -> pd.Series:
    if _HAS_TALIB:
        return _volatility_talib(df, 5)
    return _volatility_pandas(df, 5)


@_register("volatility_20", FactorCategory.VOLATILITY, "20日波动率")
def volatility_20(df: pd.DataFrame) -> pd.Series:
    if _HAS_TALIB:
        return _volatility_talib(df, 20)
    return _volatility_pandas(df, 20)


@_register("volatility_60", FactorCategory.VOLATILITY, "60日波动率")
def volatility_60(df: pd.DataFrame) -> pd.Series:
    if _HAS_TALIB:
        return _volatility_talib(df, 60)
    return _volatility_pandas(df, 60)


# ────────── 成交量类 ──────────


@_register("volume_ratio_5", FactorCategory.VOLUME, "5日均量比")
def volume_ratio_5(df: pd.DataFrame) -> pd.Series:
    # 无直接 TA-Lib 映射（TA-Lib 无 volume rolling mean ratio），保留手写
    return df["volume"] / df["volume"].rolling(5).mean()


@_register("volume_ratio_20", FactorCategory.VOLUME, "20日均量比")
def volume_ratio_20(df: pd.DataFrame) -> pd.Series:
    return df["volume"] / df["volume"].rolling(20).mean()


@_register("volume_change", FactorCategory.VOLUME, "成交量变化率")
def volume_change(df: pd.DataFrame) -> pd.Series:
    return df["volume"].pct_change(5)


# ────────── 趋势类 ──────────


def _sma_talib(series: pd.Series, period: int) -> pd.Series:
    return _to_series(talib.SMA(series.values.astype("float64"), timeperiod=period), series.index)


def _ema_talib_compatible(series: pd.Series, period: int) -> pd.Series:
    """TA-Lib 兼容的 EMA fallback：前 period 期 SMA 作为初值，之后递推

    TA-Lib EMA 算法：
    - 初值 = 前 period 期 SMA
    - EMA_t = (2 * price + (period - 1) * EMA_{t-1}) / (period + 1)
    """
    n = period
    values = series.values.astype("float64")
    out = np.full(len(values), np.nan, dtype="float64")
    if len(values) >= n:
        out[n - 1] = values[:n].mean()
        alpha = 2.0 / (n + 1)
        for i in range(n, len(values)):
            out[i] = (1 - alpha) * out[i - 1] + alpha * values[i]
    return pd.Series(out, index=series.index, dtype="float64")


@_register("ma_cross_5_20", FactorCategory.TREND, "5/20日均线差")
def ma_cross_5_20(df: pd.DataFrame) -> pd.Series:
    close = df["close"]
    if _HAS_TALIB:
        ma5 = _sma_talib(close, 5)
        ma20 = _sma_talib(close, 20)
    else:
        ma5 = close.rolling(5).mean()
        ma20 = close.rolling(20).mean()
    return (ma5 - ma20) / close


@_register("ma_cross_10_30", FactorCategory.TREND, "10/30日均线差")
def ma_cross_10_30(df: pd.DataFrame) -> pd.Series:
    close = df["close"]
    if _HAS_TALIB:
        ma10 = _sma_talib(close, 10)
        ma30 = _sma_talib(close, 30)
    else:
        ma10 = close.rolling(10).mean()
        ma30 = close.rolling(30).mean()
    return (ma10 - ma30) / close


@_register("ma_cross_5_60", FactorCategory.TREND, "5/60日均线差")
def ma_cross_5_60(df: pd.DataFrame) -> pd.Series:
    close = df["close"]
    if _HAS_TALIB:
        ma5 = _sma_talib(close, 5)
        ma60 = _sma_talib(close, 60)
    else:
        ma5 = close.rolling(5).mean()
        ma60 = close.rolling(60).mean()
    return (ma5 - ma60) / close


@_register("trend_strength", FactorCategory.TREND, "趋势强度(20日)")
def trend_strength(df: pd.DataFrame) -> pd.Series:
    close = df["close"]
    ma = _sma_talib(close, 20) if _HAS_TALIB else close.rolling(20).mean()
    return (close - ma) / ma


@_register("price_ma_ratio", FactorCategory.TREND, "现价/MA20 比")
def price_ma_ratio(df: pd.DataFrame) -> pd.Series:
    close = df["close"]
    ma20 = _sma_talib(close, 20) if _HAS_TALIB else close.rolling(20).mean()
    return close / ma20


# ────────── 隔夜跳空 ──────────


@_register("overnight_gap", FactorCategory.OVERNIGHT, "隔夜跳空")
def overnight_gap(df: pd.DataFrame) -> pd.Series:
    # 无 TA-Lib 映射，保留手写
    return (df["open"] - df["close"].shift(1)) / df["close"].shift(1)


@_register("intraday_return", FactorCategory.OVERNIGHT, "日内收益率")
def intraday_return(df: pd.DataFrame) -> pd.Series:
    return (df["close"] - df["open"]) / df["open"]


# ────────── 技术指标类（TA-Lib 主实现） ──────────


@_register("rsi_14", FactorCategory.TECHNICAL, "14日RSI")
def rsi_14(df: pd.DataFrame) -> pd.Series:
    """TA-Lib RSI（Wilder 平滑），fallback 用 Wilder 手写"""
    close = df["close"]
    if _HAS_TALIB:
        return _to_series(talib.RSI(close.values.astype("float64"), timeperiod=14), close.index)
    # Wilder 平滑 fallback（与 TA-Lib 一致：前 n 期 SMA 作为初值）
    delta = close.diff()
    gain = delta.clip(lower=0).fillna(0)
    loss = (-delta.clip(upper=0)).fillna(0)
    n = 14
    avg_gain = pd.Series(np.nan, index=close.index, dtype="float64")
    avg_loss = pd.Series(np.nan, index=close.index, dtype="float64")
    if len(close) > n:
        avg_gain.iloc[n] = gain.iloc[1:n + 1].mean()
        avg_loss.iloc[n] = loss.iloc[1:n + 1].mean()
        for i in range(n + 1, len(close)):
            avg_gain.iloc[i] = (avg_gain.iloc[i - 1] * (n - 1) + gain.iloc[i]) / n
            avg_loss.iloc[i] = (avg_loss.iloc[i - 1] * (n - 1) + loss.iloc[i]) / n
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


@_register("macd_signal", FactorCategory.TECHNICAL, "MACD信号")
def macd_signal(df: pd.DataFrame) -> pd.Series:
    """TA-Lib MACD histogram / close（归一化）"""
    close = df["close"]
    if _HAS_TALIB:
        macd, signal, hist = talib.MACD(
            close.values.astype("float64"),
            fastperiod=12, slowperiod=26, signalperiod=9,
        )
        return _to_series(hist, close.index) / close
    # TA-Lib 兼容 EMA fallback（前 N 期 SMA 作为初值）
    ema12 = _ema_talib_compatible(close, 12)
    ema26 = _ema_talib_compatible(close, 26)
    macd = ema12 - ema26
    # signal EMA：在 macd 的有效区间内计算，初值 = 前 9 期 macd SMA
    # TA-Lib 行为：signal 从 macd 第一个有效值开始算 9 期 EMA
    macd_valid = macd.dropna()
    signal_valid = _ema_talib_compatible(macd_valid, 9)
    signal = pd.Series(np.nan, index=close.index, dtype="float64")
    signal.loc[macd_valid.index] = signal_valid.values
    return (macd - signal) / close


@_register("boll_position", FactorCategory.TECHNICAL, "布林带位置")
def boll_position(df: pd.DataFrame) -> pd.Series:
    """TA-Lib BBANDS 位置：(close - lower) / (upper - lower)"""
    close = df["close"]
    if _HAS_TALIB:
        upper, middle, lower = talib.BBANDS(
            close.values.astype("float64"),
            timeperiod=20, nbdevup=2, nbdevdn=2, matype=0,
        )
        width = upper - lower
        return _to_series((close.values - lower) / width, close.index)
    # SMA fallback
    ma20 = close.rolling(20).mean()
    std20 = close.rolling(20).std()
    upper = ma20 + 2 * std20
    lower = ma20 - 2 * std20
    return (close - lower) / (upper - lower)


@_register("atr_14", FactorCategory.TECHNICAL, "14日ATR占比")
def atr_14(df: pd.DataFrame) -> pd.Series:
    """TA-Lib ATR（Wilder 平滑）/ close"""
    high = df["high"].values.astype("float64")
    low = df["low"].values.astype("float64")
    close = df["close"]
    close_arr = close.values.astype("float64")
    if _HAS_TALIB:
        atr = talib.ATR(high, low, close_arr, timeperiod=14)
        return _to_series(atr, close.index) / close
    # Wilder 平滑 fallback（与 TA-Lib 一致：前 14 期 SMA 作为初值）
    tr = pd.concat([
        df["high"] - df["low"],
        (df["high"] - df["close"].shift(1)).abs(),
        (df["low"] - df["close"].shift(1)).abs(),
    ], axis=1).max(axis=1)
    # Wilder 平滑：ATR_t = (ATR_{t-1} * (n-1) + TR_t) / n
    # 初值 = 前 n 期 TR 的 SMA（TA-Lib 算法）
    n = 14
    atr = pd.Series(np.nan, index=close.index, dtype="float64")
    if len(tr) >= n:
        atr.iloc[n - 1] = tr.iloc[1:n].mean()  # 第 n 期 ATR = 前 n 期 TR SMA
        for i in range(n, len(tr)):
            atr.iloc[i] = (atr.iloc[i - 1] * (n - 1) + tr.iloc[i]) / n
    return atr / close


@_register("k_value", FactorCategory.TECHNICAL, "KDJ-K值")
def k_value(df: pd.DataFrame) -> pd.Series:
    """TA-Lib STOCH slowk（fastk=9, slowk=3, SMA 平滑）"""
    high = df["high"].values.astype("float64")
    low = df["low"].values.astype("float64")
    close = df["close"]
    close_arr = close.values.astype("float64")
    if _HAS_TALIB:
        slowk, _ = talib.STOCH(
            high, low, close_arr,
            fastk_period=9, slowk_period=3, slowk_matype=0,
            slowd_period=3, slowd_matype=0,
        )
        return _to_series(slowk, close.index)
    # 手写 fallback（SMA 平滑，与 TA-Lib 一致）
    low_n = df["low"].rolling(9).min()
    high_n = df["high"].rolling(9).max()
    rsv = (df["close"] - low_n) / (high_n - low_n).replace(0, np.nan) * 100
    return rsv.rolling(3).mean()


@_register("d_value", FactorCategory.TECHNICAL, "KDJ-D值")
def d_value(df: pd.DataFrame) -> pd.Series:
    """TA-Lib STOCH slowd（fastk=9, slowd=3, SMA 平滑）"""
    high = df["high"].values.astype("float64")
    low = df["low"].values.astype("float64")
    close = df["close"]
    close_arr = close.values.astype("float64")
    if _HAS_TALIB:
        _, slowd = talib.STOCH(
            high, low, close_arr,
            fastk_period=9, slowk_period=3, slowk_matype=0,
            slowd_period=3, slowd_matype=0,
        )
        return _to_series(slowd, close.index)
    # 手写 fallback：K 的 3 日 SMA
    return k_value(df).rolling(3).mean()


# ────────── 价格位置类 ──────────


@_register("hl_ratio", FactorCategory.VOLATILITY, "振幅")
def hl_ratio(df: pd.DataFrame) -> pd.Series:
    # 无 TA-Lib 映射，保留手写
    return (df["high"] - df["low"]) / df["close"]


@_register("close_position", FactorCategory.TECHNICAL, "收盘价位置")
def close_position(df: pd.DataFrame) -> pd.Series:
    # 无 TA-Lib 映射，保留手写
    return (df["close"] - df["low"]) / (df["high"] - df["low"]).replace(0, np.nan)


@_register("amount_ratio_5", FactorCategory.VOLUME, "5日均成交额比")
def amount_ratio_5(df: pd.DataFrame) -> pd.Series:
    # 无 TA-Lib 映射，保留手写
    amt = df["close"] * df["volume"]
    return amt / amt.rolling(5).mean()


@_register("turnover_stability", FactorCategory.VOLUME, "换手率稳定性")
def turnover_stability(df: pd.DataFrame) -> pd.Series:
    # 无 TA-Lib 映射，保留手写
    vol = df["volume"].rolling(20).std()
    return vol / df["volume"].rolling(20).mean()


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
