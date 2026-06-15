"""
Tests directory conftest.py
1) Sets up sys.path so `from core.xxx import yyy` works
2) Provides shared K-line / capital-flow DataFrame factories
"""
import os
import sys
from pathlib import Path

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# ---- 1) path setup ---------------------------------------------------
_TESTS_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _TESTS_DIR.parent
_BACKEND_DIR = _PROJECT_ROOT / "backend"

for p in (str(_PROJECT_ROOT), str(_BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)


# ---- 2) shared factories --------------------------------------------
def make_kline_df(n: int = 60, start_price: float = 10.0, trend: str = "up") -> pd.DataFrame:
    """
    构造 n 根日 K 线 DataFrame。
    trend: "up" / "down" / "flat" / "volatile"
    """
    rng = np.random.RandomState(42)
    dates = [datetime(2024, 1, 1) + timedelta(days=i) for i in range(n)]

    if trend == "up":
        close = start_price + np.cumsum(rng.uniform(0.05, 0.3, n))
    elif trend == "down":
        close = start_price - np.cumsum(rng.uniform(0.05, 0.3, n))
    elif trend == "volatile":
        close = start_price + np.cumsum(rng.uniform(-0.5, 0.5, n))
    else:  # flat
        close = np.full(n, start_price) + rng.uniform(-0.1, 0.1, n)

    high = close + rng.uniform(0.1, 0.5, n)
    low = close - rng.uniform(0.1, 0.5, n)
    opn = close + rng.uniform(-0.2, 0.2, n)
    volume = rng.randint(100_000, 5_000_000, n).astype(float)
    turnover = close * volume

    df = pd.DataFrame({
        "time_key": [d.strftime("%Y-%m-%d") for d in dates],
        "open": opn,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
        "turnover": turnover,
        "turnover_rate": rng.uniform(0.5, 5.0, n),
        "change_rate": np.concatenate([[0], np.diff(close) / close[:-1] * 100]),
        "last_close": np.concatenate([[start_price], close[:-1]]),
    })
    return df


def make_kline_df_with_spike(n: int = 60, spike_idx: int = 30, spike_volume_ratio: float = 5.0) -> pd.DataFrame:
    """构造一根在 spike_idx 处有成交量异常的 K 线"""
    df = make_kline_df(n=n, trend="flat")
    base_vol = df["volume"].mean()
    df.loc[spike_idx, "volume"] = base_vol * spike_volume_ratio
    df.loc[spike_idx, "change_rate"] = 6.0  # 涨 6%
    return df


def make_capital_flow_df(n: int = 30, main_flow_base: float = 1e7) -> pd.DataFrame:
    """构造资金流 DataFrame"""
    rng = np.random.RandomState(123)
    dates = [datetime(2024, 1, 1) + timedelta(days=i) for i in range(n)]
    return pd.DataFrame({
        "capital_flow_item_time": [d.strftime("%Y-%m-%d %H:%M:%S") for d in dates],
        "in_flow": rng.uniform(-5e7, 5e7, n),
        "main_in_flow": rng.uniform(-main_flow_base, main_flow_base, n),
        "super_in_flow": rng.uniform(-3e7, 3e7, n),
        "big_in_flow": rng.uniform(-2e7, 2e7, n),
        "mid_in_flow": rng.uniform(-1e7, 1e7, n),
        "sml_in_flow": rng.uniform(-5e6, 5e6, n),
    })


def make_capital_flow_df_with_spike(n: int = 30, spike_idx: int = 15, spike_value: float = 2e8) -> pd.DataFrame:
    """构造在 spike_idx 处有主力大额净流入的资金流"""
    df = make_capital_flow_df(n=n)
    df.loc[spike_idx, "main_in_flow"] = spike_value
    return df
