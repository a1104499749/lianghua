"""
shared.indicators — 技术指标共享内核（TA-Lib 优先）

依据 .trae/rules/01-backend-python.md §因子算法 TA-Lib 优先：
- 能直接接入 TA-Lib 的指标（RSI/MACD/BBANDS/ATR/SMA/STDDEV/EMA）必须用 TA-Lib 主实现
- TA-Lib 不可用时自动 fallback 到手写实现
- 手写 fallback 必须与 TA-Lib 算法一致（Wilder 平滑用前 N 期 SMA 作初值）

单一数据源：factor / strategy / alert 三大领域共用本模块，避免算法重复。
"""
from __future__ import annotations

import logging
import numpy as np
import pandas as pd
from typing import Tuple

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


def _ema_talib_compatible(series: pd.Series, period: int) -> pd.Series:
    """TA-Lib 兼容的 EMA fallback：前 period 期 SMA 作为初值，之后递推

    TA-Lib EMA 算法：
    - 初值 = 前 period 期 SMA
    - EMA_t = (2 * price + (period - 1) * EMA_{t-1}) / (period + 1)

    与 pandas ewm(adjust=False) 的差异：pandas 用第一个值作初值，TA-Lib 用前 N 期 SMA。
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


# ────────── RSI ──────────

def calc_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """计算 RSI（相对强弱指标）

    TA-Lib 优先；fallback 使用 Wilder 平滑（前 N 期 SMA 作初值），与 TA-Lib 一致。

    Args:
        close: 收盘价序列
        period: RSI 周期（默认 14）

    Returns:
        RSI 序列（0-100），前 period 个值为 NaN（与 TA-Lib 一致）
    """
    if _HAS_TALIB:
        return _to_series(
            talib.RSI(close.values.astype("float64"), timeperiod=period),
            close.index,
        )

    # Wilder 平滑 fallback（与 TA-Lib 一致：前 n 期 SMA 作为初值）
    logger.warning("TA-Lib unavailable, using Wilder fallback for RSI")
    delta = close.diff()
    gain = delta.clip(lower=0).fillna(0)
    loss = (-delta.clip(upper=0)).fillna(0)
    n = period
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


# ────────── MACD ──────────

def calc_macd(
    close: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """计算 MACD 指标

    TA-Lib 优先；fallback 使用 TA-Lib 兼容 EMA（前 N 期 SMA 作初值）。

    Args:
        close: 收盘价序列
        fast: 快线周期（默认 12）
        slow: 慢线周期（默认 26）
        signal: 信号线周期（默认 9）

    Returns:
        (dif, dea, hist) 三元组：
        - dif: 快线 EMA - 慢线 EMA
        - dea: dif 的 signal 期 EMA（信号线）
        - hist: (dif - dea) * 2（柱状图，A股惯例 ×2）
    """
    if _HAS_TALIB:
        macd, sig, hist = talib.MACD(
            close.values.astype("float64"),
            fastperiod=fast,
            slowperiod=slow,
            signalperiod=signal,
        )
        idx = close.index
        # TA-Lib hist = macd - signal（未 ×2），A股惯例需 ×2
        return _to_series(macd, idx), _to_series(sig, idx), _to_series(hist * 2, idx)

    # TA-Lib 兼容 EMA fallback（前 N 期 SMA 作为初值）
    logger.warning("TA-Lib unavailable, using compatible EMA fallback for MACD")
    ema_fast = _ema_talib_compatible(close, fast)
    ema_slow = _ema_talib_compatible(close, slow)
    dif = ema_fast - ema_slow
    # signal EMA：在 dif 的有效区间内计算，初值 = 前 signal 期 dif SMA
    # TA-Lib 行为：signal 从 dif 第一个有效值开始算 signal 期 EMA
    dif_valid = dif.dropna()
    dea_valid = _ema_talib_compatible(dif_valid, signal)
    dea = pd.Series(np.nan, index=close.index, dtype="float64")
    dea.loc[dif_valid.index] = dea_valid.values
    hist = (dif - dea) * 2
    return dif, dea, hist


__all__ = [
    "calc_rsi",
    "calc_macd",
    "_ema_talib_compatible",
    "_to_series",
    "_HAS_TALIB",
]
