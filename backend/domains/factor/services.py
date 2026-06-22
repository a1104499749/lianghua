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

import logging
import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Dict, List, Callable, Optional

from .entities import FactorCategory

logger = logging.getLogger(__name__)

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


# ────────── 因子注册表（实例化，替代全局状态） ──────────


@dataclass
class FactorRegistry:
    """因子注册表（实例化，消除全局可变状态）

    v2.8 重构：将模块级 FACTOR_REGISTRY / FACTOR_CATEGORIES 全局字典
    封装为实例化注册表，支持依赖注入和测试隔离。
    """
    _registry: Dict[str, Callable[[pd.DataFrame], pd.Series]] = field(default_factory=dict)
    _categories: Dict[str, FactorCategory] = field(default_factory=dict)

    def register(
        self,
        name: str,
        category: FactorCategory,
        fn: Callable[[pd.DataFrame], pd.Series],
    ) -> None:
        """注册因子函数并记录分类"""
        self._registry[name] = fn
        self._categories[name] = category

    def get(self, name: str) -> Optional[Callable[[pd.DataFrame], pd.Series]]:
        """获取因子函数"""
        return self._registry.get(name)

    def get_category(self, name: str) -> Optional[FactorCategory]:
        """获取因子分类"""
        return self._categories.get(name)

    def list_factors(self) -> List[str]:
        """列出所有因子名称（排序）"""
        return sorted(self._registry.keys())

    def factor_count(self) -> int:
        """获取因子数量"""
        return len(self._registry)

    def has(self, name: str) -> bool:
        """判断因子是否已注册"""
        return name in self._registry

    def __contains__(self, name: str) -> bool:
        """支持 `name in registry` 语法"""
        return name in self._registry

    def __len__(self) -> int:
        """支持 len(registry) 语法"""
        return len(self._registry)

    def keys(self):
        """支持 registry.keys() 语法（兼容旧代码）"""
        return self._registry.keys()


# ────────── 动量类因子 ──────────


def momentum_5(df: pd.DataFrame) -> pd.Series:
    # pct_change 更直观，TA-Lib 的 MOM 是绝对差值、ROCR 是比值，语义不一致，保留手写
    return df["close"].pct_change(5)


def momentum_10(df: pd.DataFrame) -> pd.Series:
    return df["close"].pct_change(10)


def momentum_20(df: pd.DataFrame) -> pd.Series:
    return df["close"].pct_change(20)


def momentum_60(df: pd.DataFrame) -> pd.Series:
    return df["close"].pct_change(60)


# ────────── 均值回归类 ──────────


def reversion_5(df: pd.DataFrame) -> pd.Series:
    return -df["close"].pct_change(5)


def reversion_10(df: pd.DataFrame) -> pd.Series:
    return -df["close"].pct_change(10)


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


def volatility_5(df: pd.DataFrame) -> pd.Series:
    if _HAS_TALIB:
        return _volatility_talib(df, 5)
    return _volatility_pandas(df, 5)


def volatility_20(df: pd.DataFrame) -> pd.Series:
    if _HAS_TALIB:
        return _volatility_talib(df, 20)
    return _volatility_pandas(df, 20)


def volatility_60(df: pd.DataFrame) -> pd.Series:
    if _HAS_TALIB:
        return _volatility_talib(df, 60)
    return _volatility_pandas(df, 60)


# ────────── 成交量类 ──────────


def volume_ratio_5(df: pd.DataFrame) -> pd.Series:
    # 无直接 TA-Lib 映射（TA-Lib 无 volume rolling mean ratio），保留手写
    return df["volume"] / df["volume"].rolling(5).mean()


def volume_ratio_20(df: pd.DataFrame) -> pd.Series:
    return df["volume"] / df["volume"].rolling(20).mean()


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


def ma_cross_5_20(df: pd.DataFrame) -> pd.Series:
    close = df["close"]
    if _HAS_TALIB:
        ma5 = _sma_talib(close, 5)
        ma20 = _sma_talib(close, 20)
    else:
        ma5 = close.rolling(5).mean()
        ma20 = close.rolling(20).mean()
    return (ma5 - ma20) / close


def ma_cross_10_30(df: pd.DataFrame) -> pd.Series:
    close = df["close"]
    if _HAS_TALIB:
        ma10 = _sma_talib(close, 10)
        ma30 = _sma_talib(close, 30)
    else:
        ma10 = close.rolling(10).mean()
        ma30 = close.rolling(30).mean()
    return (ma10 - ma30) / close


def ma_cross_5_60(df: pd.DataFrame) -> pd.Series:
    close = df["close"]
    if _HAS_TALIB:
        ma5 = _sma_talib(close, 5)
        ma60 = _sma_talib(close, 60)
    else:
        ma5 = close.rolling(5).mean()
        ma60 = close.rolling(60).mean()
    return (ma5 - ma60) / close


def trend_strength(df: pd.DataFrame) -> pd.Series:
    close = df["close"]
    ma = _sma_talib(close, 20) if _HAS_TALIB else close.rolling(20).mean()
    return (close - ma) / ma


def price_ma_ratio(df: pd.DataFrame) -> pd.Series:
    close = df["close"]
    ma20 = _sma_talib(close, 20) if _HAS_TALIB else close.rolling(20).mean()
    return close / ma20


# ────────── 隔夜跳空 ──────────


def overnight_gap(df: pd.DataFrame) -> pd.Series:
    # 无 TA-Lib 映射，保留手写
    return (df["open"] - df["close"].shift(1)) / df["close"].shift(1)


def intraday_return(df: pd.DataFrame) -> pd.Series:
    return (df["close"] - df["open"]) / df["open"]


# ────────── 技术指标类（TA-Lib 主实现） ──────────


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


def boll_position(df: pd.DataFrame) -> pd.Series:
    """TA-Lib BBANDS 位置：(close - lower) / (upper - lower)"""
    close = df["close"]
    if _HAS_TALIB:
        upper, middle, lower = talib.BBANDS(
            close.values.astype("float64"),
            timeperiod=20, nbdevup=2, nbdevdn=2, matype=0,
        )
        width = upper - lower
        # width 为 0 时（价格走平/无波动）返回 NaN，避免除零警告
        safe_width = np.where(width == 0, np.nan, width)
        return _to_series((close.values - lower) / safe_width, close.index)
    # SMA fallback
    ma20 = close.rolling(20).mean()
    std20 = close.rolling(20).std(ddof=0)  # 与 TA-Lib 一致
    upper = ma20 + 2 * std20
    lower = ma20 - 2 * std20
    width = (upper - lower).replace(0, np.nan)
    return (close - lower) / width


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
    # TA-Lib 对 index 0 只用 high-low（无 prev_close），pandas 产生 NaN → 修正
    tr.iloc[0] = df["high"].iloc[0] - df["low"].iloc[0]
    # Wilder 平滑：ATR_t = (ATR_{t-1} * (n-1) + TR_t) / n
    # 初值 = 前 n 期 TR 的 SMA（TA-Lib 算法）
    n = 14
    atr = pd.Series(np.nan, index=close.index, dtype="float64")
    if len(tr) >= n:
        atr.iloc[n - 1] = tr.iloc[:n].mean()  # 前 14 期 TR SMA
        for i in range(n, len(tr)):
            atr.iloc[i] = (atr.iloc[i - 1] * (n - 1) + tr.iloc[i]) / n
    return atr / close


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


def hl_ratio(df: pd.DataFrame) -> pd.Series:
    # 无 TA-Lib 映射，保留手写
    return (df["high"] - df["low"]) / df["close"]


def close_position(df: pd.DataFrame) -> pd.Series:
    # 无 TA-Lib 映射，保留手写
    return (df["close"] - df["low"]) / (df["high"] - df["low"]).replace(0, np.nan)


def amount_ratio_5(df: pd.DataFrame) -> pd.Series:
    # 无 TA-Lib 映射，保留手写
    amt = df["close"] * df["volume"]
    return amt / amt.rolling(5).mean()


def turnover_stability(df: pd.DataFrame) -> pd.Series:
    # 无 TA-Lib 映射，保留手写
    vol = df["volume"].rolling(20).std()
    return vol / df["volume"].rolling(20).mean()


# ────────── EMA 均线类（新增 #30-#34） ──────────


def _ema_series(close: pd.Series, span: int) -> pd.Series:
    """EMA 计算：TA-Lib 优先，fallback 用 talib 兼容算法"""
    if _HAS_TALIB:
        return _to_series(
            talib.EMA(close.values.astype("float64"), timeperiod=span),
            close.index,
        )
    return _ema_talib_compatible(close, span)


def ema5(df: pd.DataFrame) -> pd.Series:
    return _ema_series(df["close"], 5)


def ema12(df: pd.DataFrame) -> pd.Series:
    return _ema_series(df["close"], 12)


def ema20(df: pd.DataFrame) -> pd.Series:
    return _ema_series(df["close"], 20)


def ema26(df: pd.DataFrame) -> pd.Series:
    return _ema_series(df["close"], 26)


def ema60(df: pd.DataFrame) -> pd.Series:
    return _ema_series(df["close"], 60)


# ────────── 技术指标扩展（新增 #35-#36） ──────────


def macd_hist(df: pd.DataFrame) -> pd.Series:
    """MACD 柱状值 = (DIF - DEA) * 2，TA-Lib 优先"""
    close = df["close"]
    if _HAS_TALIB:
        _, _, hist = talib.MACD(
            close.values.astype("float64"),
            fastperiod=12, slowperiod=26, signalperiod=9,
        )
        return _to_series(hist * 2, close.index)
    # fallback
    ema12 = _ema_talib_compatible(close, 12)
    ema26 = _ema_talib_compatible(close, 26)
    dif = ema12 - ema26
    dif_valid = dif.dropna()
    dea_valid = _ema_talib_compatible(dif_valid, 9)
    dea = pd.Series(np.nan, index=close.index, dtype="float64")
    dea.loc[dif_valid.index] = dea_valid.values
    return (dif - dea) * 2


def kdj_j(df: pd.DataFrame) -> pd.Series:
    """J = 3*K - 2*D"""
    k = k_value(df)
    d = d_value(df)
    return 3 * k - 2 * d


# ────────── 布林带类（新增 #37-#40） ──────────


def _boll_bands(df: pd.DataFrame, period: int = 20, mult: float = 2.0):
    """布林带三轨计算（TA-Lib 优先）"""
    close = df["close"]
    if _HAS_TALIB:
        upper, middle, lower = talib.BBANDS(
            close.values.astype("float64"),
            timeperiod=period, nbdevup=mult, nbdevdn=mult, matype=0,
        )
        return (
            _to_series(upper, close.index),
            _to_series(middle, close.index),
            _to_series(lower, close.index),
        )
    ma = close.rolling(period).mean()
    std = close.rolling(period).std(ddof=0)  # 与 TA-Lib 一致（总体标准差）
    return ma + mult * std, ma, ma - mult * std


def boll_up(df: pd.DataFrame) -> pd.Series:
    upper, _, _ = _boll_bands(df)
    return upper


def boll_mid(df: pd.DataFrame) -> pd.Series:
    _, mid, _ = _boll_bands(df)
    return mid


def boll_low(df: pd.DataFrame) -> pd.Series:
    _, _, lower = _boll_bands(df)
    return lower


def boll_width(df: pd.DataFrame) -> pd.Series:
    upper, mid, lower = _boll_bands(df)
    return (upper - lower) / mid.replace(0, np.nan) * 100


# ────────── 背离因子（新增 #41-#46） ──────────

try:
    from scipy.signal import argrelextrema as _argrelextrema
    _HAS_SCIPY = True
except ImportError:  # pragma: no cover
    _HAS_SCIPY = False


def _detect_top_divergence(
    close: np.ndarray,
    indicator: np.ndarray,
    order: int = 5,
    lookback: int = 30,
) -> np.ndarray:
    """
    顶背离检测（天然防未来函数：argrelextrema 只用 order 窗口内的数据）

    Returns:
        np.ndarray: 1=触发顶背离, 0=未触发, -1=失效
    """
    n = len(close)
    result = np.zeros(n, dtype="float64")
    if n < lookback + order:
        return result

    if _HAS_SCIPY:
        local_max_idx = _argrelextrema(close, np.greater, order=order)[0]
    else:
        # 手写 fallback：前后各 order 根 K 线内最大
        local_max_idx = []
        for i in range(order, n - order):
            window = close[i - order: i + order + 1]
            if close[i] == window.max() and close[i] == window[order]:
                local_max_idx.append(i)
        local_max_idx = np.array(local_max_idx, dtype=int)

    for i, idx in enumerate(local_max_idx):
        if idx < lookback or i == 0:
            continue
        # 当前高点是否 lookback 日新高
        if close[idx] != close[idx - lookback: idx + 1].max():
            continue
        prev_idx = local_max_idx[i - 1]
        # 价格创新高但指标未创新高 → 顶背离
        if close[idx] > close[prev_idx] and indicator[idx] < indicator[prev_idx]:
            result[idx] = 1
            for j in range(idx + 1, n):
                if close[j] < close[idx]:
                    result[j] = -1
                    break
                result[j] = 1
    return result


def _detect_bottom_divergence(
    close: np.ndarray,
    indicator: np.ndarray,
    order: int = 5,
    lookback: int = 30,
) -> np.ndarray:
    """
    底背离检测（对称实现）

    Returns:
        np.ndarray: 1=触发底背离, 0=未触发, -1=失效
    """
    n = len(close)
    result = np.zeros(n, dtype="float64")
    if n < lookback + order:
        return result

    if _HAS_SCIPY:
        local_min_idx = _argrelextrema(close, np.less, order=order)[0]
    else:
        local_min_idx = []
        for i in range(order, n - order):
            window = close[i - order: i + order + 1]
            if close[i] == window.min() and close[i] == window[order]:
                local_min_idx.append(i)
        local_min_idx = np.array(local_min_idx, dtype=int)

    for i, idx in enumerate(local_min_idx):
        if idx < lookback or i == 0:
            continue
        # 当前低点是否 lookback 日新低
        if close[idx] != close[idx - lookback: idx + 1].min():
            continue
        prev_idx = local_min_idx[i - 1]
        # 价格创新低但指标未创新低 → 底背离
        if close[idx] < close[prev_idx] and indicator[idx] > indicator[prev_idx]:
            result[idx] = 1
            for j in range(idx + 1, n):
                if close[j] > close[idx]:
                    result[j] = -1
                    break
                result[j] = 1
    return result


def _get_macd_dif(close: pd.Series) -> np.ndarray:
    """内部辅助：计算 MACD DIF 序列（复用 macd_signal 注册因子的 EMA 计算）"""
    if _HAS_TALIB:
        macd, _, _ = talib.MACD(
            close.values.astype("float64"),
            fastperiod=12, slowperiod=26, signalperiod=9,
        )
        return macd
    # 复用 _ema_talib_compatible（与 macd_signal / macd_hist 相同算法）
    ema12 = _ema_talib_compatible(close, 12)
    ema26 = _ema_talib_compatible(close, 26)
    return (ema12 - ema26).values.astype("float64")


def _get_rsi_14(close: pd.Series) -> np.ndarray:
    """内部辅助：计算 RSI(14) 序列（复用 rsi_14 注册因子）"""
    return rsi_14(pd.DataFrame({"close": close})).values.astype("float64")


def _get_kdj_k(df: pd.DataFrame) -> np.ndarray:
    """内部辅助：计算 KDJ K 序列"""
    return k_value(df).values.astype("float64")


def macd_top_div(df: pd.DataFrame) -> pd.Series:
    """MACD 顶背离：价格新高但 DIF 未新高，趋势衰竭信号"""
    close = df["close"].values.astype("float64")
    dif = _get_macd_dif(df["close"])
    result = _detect_top_divergence(close, dif)
    return pd.Series(result, index=df.index, dtype="float64")


def macd_bottom_div(df: pd.DataFrame) -> pd.Series:
    """MACD 底背离：价格新低但 DIF 未新低，反转信号"""
    close = df["close"].values.astype("float64")
    dif = _get_macd_dif(df["close"])
    result = _detect_bottom_divergence(close, dif)
    return pd.Series(result, index=df.index, dtype="float64")


def rsi_top_div(df: pd.DataFrame) -> pd.Series:
    """RSI 顶背离：价格新高但 RSI 未新高"""
    close = df["close"].values.astype("float64")
    rsi = _get_rsi_14(df["close"])
    result = _detect_top_divergence(close, rsi)
    return pd.Series(result, index=df.index, dtype="float64")


def rsi_bottom_div(df: pd.DataFrame) -> pd.Series:
    """RSI 底背离：价格新低但 RSI 未新低"""
    close = df["close"].values.astype("float64")
    rsi = _get_rsi_14(df["close"])
    result = _detect_bottom_divergence(close, rsi)
    return pd.Series(result, index=df.index, dtype="float64")


def kdj_top_div(df: pd.DataFrame) -> pd.Series:
    """KDJ 顶背离：价格新高但 K 值未新高"""
    close = df["close"].values.astype("float64")
    k = _get_kdj_k(df)
    result = _detect_top_divergence(close, k)
    return pd.Series(result, index=df.index, dtype="float64")


def kdj_bottom_div(df: pd.DataFrame) -> pd.Series:
    """KDJ 底背离：价格新低但 K 值未新低"""
    close = df["close"].values.astype("float64")
    k = _get_kdj_k(df)
    result = _detect_bottom_divergence(close, k)
    return pd.Series(result, index=df.index, dtype="float64")


# ────────── 简化中枢因子（新增 #47-#48） ──────────


def box_strength(df: pd.DataFrame) -> pd.Series:
    """
    震荡区间强度（简化中枢）

    用价格区间密度替代 DBSCAN 聚类（避免引入 sklearn 依赖）：
    1. 取最近 period 根 K 线的 mid_price = (high+low)/2
    2. 按价格排序，用滑动窗口找最大密度簇
    3. 强度 = 最大簇样本数 / period（0~1）

    Returns:
        pd.Series: 0~1，值越大表示震荡越密集
    """
    period = 20
    eps = 0.05
    min_samples = 5
    n = len(df)
    result = np.zeros(n, dtype="float64")

    mid = ((df["high"].values + df["low"].values) / 2).astype("float64")
    close = df["close"].values.astype("float64")

    for i in range(period, n):
        window_mid = mid[i - period: i]
        window_close = close[i - 1]  # 用前一根作为基准（避免未来函数）
        if window_close <= 0:
            continue

        # 归一化价格
        normalized = window_mid / window_close

        # 滑动窗口密度聚类（替代 DBSCAN）
        sorted_prices = np.sort(normalized)
        max_count = 0
        best_left = 0
        left = 0
        for right in range(len(sorted_prices)):
            while sorted_prices[right] - sorted_prices[left] > eps:
                left += 1
            count = right - left + 1
            if count > max_count:
                max_count = count
                best_left = left

        if max_count < min_samples:
            result[i] = 0.0
            continue

        strength = max_count / period

        # 箱体高度过滤（太窄不算中枢）
        cluster_prices = sorted_prices[
            (sorted_prices >= sorted_prices[best_left]) &
            (sorted_prices <= sorted_prices[best_left] + eps)
        ]
        if len(cluster_prices) >= 2:
            box_height = cluster_prices[-1] - cluster_prices[0]
            if box_height < 0.02:
                result[i] = 0.0
                continue

        result[i] = strength

    return pd.Series(result, index=df.index, dtype="float64")


def box_breakout(df: pd.DataFrame) -> pd.Series:
    """
    突破方向：1=向上突破, -1=向下突破, 0=区间内

    基于 box_strength 同样的密度聚类，找箱体上下沿，
    判断当前 close 相对位置。
    """
    period = 20
    eps = 0.05
    min_samples = 5
    n = len(df)
    result = np.zeros(n, dtype="float64")

    high = df["high"].values.astype("float64")
    low = df["low"].values.astype("float64")
    mid = (high + low) / 2
    close = df["close"].values.astype("float64")

    for i in range(period, n):
        window_mid = mid[i - period: i]
        window_high = high[i - period: i]
        window_low = low[i - period: i]
        ref_close = close[i - 1]  # 前一根收盘价（避免未来函数）
        if ref_close <= 0:
            continue

        normalized = window_mid / ref_close

        # 滑动窗口找最大密度簇
        sorted_idx = np.argsort(normalized)
        sorted_prices = normalized[sorted_idx]
        max_count = 0
        best_left = 0
        left = 0
        for right in range(len(sorted_prices)):
            while sorted_prices[right] - sorted_prices[left] > eps:
                left += 1
            count = right - left + 1
            if count > max_count:
                max_count = count
                best_left = left

        if max_count < min_samples:
            result[i] = 0.0
            continue

        # 箱体上下沿（用原始 high/low）
        cluster_mask = (normalized >= sorted_prices[best_left]) & \
                       (normalized <= sorted_prices[best_left] + eps)
        cluster_high = window_high[cluster_mask].max() if cluster_mask.any() else 0
        cluster_low = window_low[cluster_mask].min() if cluster_mask.any() else 0

        if cluster_high <= 0 or cluster_low <= 0:
            result[i] = 0.0
            continue

        current_close = close[i]
        if current_close > cluster_high * 1.01:
            result[i] = 1   # 向上突破
        elif current_close < cluster_low * 0.99:
            result[i] = -1  # 向下突破
        # else 0 = 区间内

    return pd.Series(result, index=df.index, dtype="float64")


# ────────── 因子计算服务 ──────────


class FactorCalculator:
    """因子计算服务门面（DDD 纯净实现）

    v2.8 重构：消除全局可变状态，使用实例化 FactorRegistry。
    - 支持依赖注入：可通过 registry 参数传入自定义注册表
    - 支持测试隔离：每个测试用例可创建独立的 FactorCalculator 实例
    - 消除并发安全风险：不再共享全局字典
    """

    def __init__(self, registry: Optional[FactorRegistry] = None):
        """
        Args:
            registry: 因子注册表实例，如果为 None 则创建默认注册表（注册所有内置因子）
        """
        self._registry = registry if registry is not None else self._create_default_registry()

    def _create_default_registry(self) -> FactorRegistry:
        """创建默认注册表（注册所有内置因子）"""
        registry = FactorRegistry()
        self._register_builtin_factors(registry)
        return registry

    def _register_builtin_factors(self, registry: FactorRegistry) -> None:
        """注册所有内置因子到指定注册表

        v2.8 重构：从 @_register 装饰器改为显式注册，
        消除模块加载时的副作用。
        """
        # ── 动量类因子 ──
        registry.register("momentum_5", FactorCategory.MOMENTUM, momentum_5)
        registry.register("momentum_10", FactorCategory.MOMENTUM, momentum_10)
        registry.register("momentum_20", FactorCategory.MOMENTUM, momentum_20)
        registry.register("momentum_60", FactorCategory.MOMENTUM, momentum_60)

        # ── 均值回归类因子 ──
        registry.register("reversion_5", FactorCategory.MEAN_REVERSION, reversion_5)
        registry.register("reversion_10", FactorCategory.MEAN_REVERSION, reversion_10)
        registry.register("reversion_20", FactorCategory.MEAN_REVERSION, reversion_20)

        # ── 波动率类因子 ──
        registry.register("volatility_5", FactorCategory.VOLATILITY, volatility_5)
        registry.register("volatility_20", FactorCategory.VOLATILITY, volatility_20)
        registry.register("volatility_60", FactorCategory.VOLATILITY, volatility_60)

        # ── 成交量类因子 ──
        registry.register("volume_ratio_5", FactorCategory.VOLUME, volume_ratio_5)
        registry.register("volume_ratio_20", FactorCategory.VOLUME, volume_ratio_20)
        registry.register("volume_change", FactorCategory.VOLUME, volume_change)
        registry.register("amount_ratio_5", FactorCategory.VOLUME, amount_ratio_5)
        registry.register("turnover_stability", FactorCategory.VOLUME, turnover_stability)

        # ── 趋势类因子 ──
        registry.register("ma_cross_5_20", FactorCategory.TREND, ma_cross_5_20)
        registry.register("ma_cross_10_30", FactorCategory.TREND, ma_cross_10_30)
        registry.register("ma_cross_5_60", FactorCategory.TREND, ma_cross_5_60)
        registry.register("trend_strength", FactorCategory.TREND, trend_strength)
        registry.register("price_ma_ratio", FactorCategory.TREND, price_ma_ratio)

        # ── 隔夜跳空类因子 ──
        registry.register("overnight_gap", FactorCategory.OVERNIGHT, overnight_gap)
        registry.register("intraday_return", FactorCategory.OVERNIGHT, intraday_return)

        # ── 技术指标类因子 ──
        registry.register("rsi_14", FactorCategory.TECHNICAL, rsi_14)
        registry.register("macd_signal", FactorCategory.TECHNICAL, macd_signal)
        registry.register("boll_position", FactorCategory.TECHNICAL, boll_position)
        registry.register("atr_14", FactorCategory.TECHNICAL, atr_14)
        registry.register("k_value", FactorCategory.TECHNICAL, k_value)
        registry.register("d_value", FactorCategory.TECHNICAL, d_value)
        registry.register("close_position", FactorCategory.TECHNICAL, close_position)
        registry.register("macd_hist", FactorCategory.TECHNICAL, macd_hist)
        registry.register("kdj_j", FactorCategory.TECHNICAL, kdj_j)

        # ── EMA 均线类因子 ──
        registry.register("ema5", FactorCategory.EMA, ema5)
        registry.register("ema12", FactorCategory.EMA, ema12)
        registry.register("ema20", FactorCategory.EMA, ema20)
        registry.register("ema26", FactorCategory.EMA, ema26)
        registry.register("ema60", FactorCategory.EMA, ema60)

        # ── 布林带类因子 ──
        registry.register("boll_up", FactorCategory.BOLL, boll_up)
        registry.register("boll_mid", FactorCategory.BOLL, boll_mid)
        registry.register("boll_low", FactorCategory.BOLL, boll_low)
        registry.register("boll_width", FactorCategory.BOLL, boll_width)

        # ── 背离类因子 ──
        registry.register("macd_top_div", FactorCategory.DIVERGENCE, macd_top_div)
        registry.register("macd_bottom_div", FactorCategory.DIVERGENCE, macd_bottom_div)
        registry.register("rsi_top_div", FactorCategory.DIVERGENCE, rsi_top_div)
        registry.register("rsi_bottom_div", FactorCategory.DIVERGENCE, rsi_bottom_div)
        registry.register("kdj_top_div", FactorCategory.DIVERGENCE, kdj_top_div)
        registry.register("kdj_bottom_div", FactorCategory.DIVERGENCE, kdj_bottom_div)

        # ── 中枢类因子 ──
        registry.register("box_strength", FactorCategory.ZHONGSHU, box_strength)
        registry.register("box_breakout", FactorCategory.ZHONGSHU, box_breakout)

        # ── 振幅类因子 ──
        registry.register("hl_ratio", FactorCategory.VOLATILITY, hl_ratio)

    def list_factors(self) -> List[str]:
        """列出所有已注册因子"""
        return self._registry.list_factors()

    def get_category(self, factor_name: str) -> str:
        """获取因子分类名称"""
        cat = self._registry.get_category(factor_name)
        return cat.value if cat else ""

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
            except Exception as e:
                logger.warning("因子计算失败 %s: %s", name, e)
                out[name] = np.nan
        return out

    @property
    def factor_count(self) -> int:
        return self._registry.factor_count()
