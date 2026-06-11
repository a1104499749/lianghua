"""
复权处理模块
- 前复权: 以最新价格为基准，向前调整历史价格 (回测推荐)
- 后复权: 以上市价格为基准，向后调整历史价格
- 除权除息数据获取: 通过 Futu API 或本地缓存

A股复权计算公式:
  除权价 = (前收盘价 - 每股分红 + 配股价 × 配股比例) / (1 + 送股比例 + 配股比例)
"""
import logging
from typing import Optional
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


def adjust_forward(df: pd.DataFrame, adj_df: pd.DataFrame) -> pd.DataFrame:
    """
    前复权 (Forward Adjustment)

    以最新价格为基准，向前调整历史价格。
    用于回测：确保历史价格与当前价格可比。

    Args:
        df: K线数据 DataFrame，需含列:
            - time_key: 日期
            - open, high, low, close: OHLC 价格
            - volume: 成交量 (可选，会调整)
        adj_df: 除权除息数据 DataFrame，需含列:
            - ex_date: 除权日 (YYYY-MM-DD)
            - dividend: 每股分红 (税前)
            - bonus_shares: 每10股送股数
            - allot_shares: 每10股配股数
            - allot_price: 配股价

    Returns:
        前复权后的 DataFrame
    """
    if df.empty or adj_df.empty:
        return df.copy()

    result = df.copy()
    result = result.sort_values("time_key").reset_index(drop=True)

    # 按除权日从近到远排序
    adj_df = adj_df.sort_values("ex_date", ascending=False).reset_index(drop=True)

    # 逐个除权事件，从最近的开始向前调整
    for _, adj_row in adj_df.iterrows():
        ex_date = str(adj_row.get("ex_date", ""))[:10]
        dividend = float(adj_row.get("dividend", 0))      # 每股分红
        bonus = float(adj_row.get("bonus_shares", 0)) / 10  # 每股送股
        allot = float(adj_row.get("allot_shares", 0)) / 10  # 每股配股
        allot_price = float(adj_row.get("allot_price", 0))   # 配股价

        # 复权因子 = 1 + 送股 + 配股
        # 除权价 = (前收盘 - 分红 + 配股价 × 配股) / (1 + 送股 + 配股)
        factor_denom = 1 + bonus + allot
        if factor_denom <= 0:
            continue

        # 找除权日的前收盘价
        ex_date_rows = result[result["time_key"].astype(str).str[:10] == ex_date]
        if ex_date_rows.empty:
            # 尝试模糊匹配
            ex_date_rows = result[result["time_key"].astype(str).str[:10] >= ex_date]
            if ex_date_rows.empty:
                continue

        ex_idx = ex_date_rows.index[0]
        if "prev_close" in result.columns:
            prev_close = result.loc[ex_idx, "prev_close"]
        elif ex_idx > 0:
            prev_close = result.loc[ex_idx - 1, "close"]
        else:
            continue

        if prev_close <= 0:
            continue

        # 除权价
        adj_price = (prev_close - dividend + allot_price * allot) / factor_denom
        # 复权因子
        adj_factor = adj_price / prev_close

        # 调整除权日之前的所有价格
        price_cols = ["open", "high", "low", "close"]
        for col in price_cols:
            if col in result.columns:
                mask = result.index < ex_idx
                result.loc[mask, col] = result.loc[mask, col] * adj_factor
                result.loc[mask, col] = result.loc[mask, col].round(2)

        # 调整前收盘价
        if "prev_close" in result.columns:
            mask = result.index < ex_idx
            result.loc[mask, "prev_close"] = result.loc[mask, "prev_close"] * adj_factor
            result.loc[mask, "prev_close"] = result.loc[mask, "prev_close"].round(2)

        # 调整成交量 (送股/配股会增加流通股，成交量相应调整)
        if "volume" in result.columns and factor_denom != 1:
            mask = result.index < ex_idx
            result.loc[mask, "volume"] = (result.loc[mask, "volume"] / factor_denom).astype(int)

    return result


def adjust_backward(df: pd.DataFrame, adj_df: pd.DataFrame) -> pd.DataFrame:
    """
    后复权 (Backward Adjustment)

    以上市首日价格为基准，向后调整价格。
    用于长期收益计算。

    Args:
        df: K线数据 DataFrame (同 adjust_forward)
        adj_df: 除权除息数据 DataFrame (同 adjust_forward)

    Returns:
        后复权后的 DataFrame
    """
    if df.empty or adj_df.empty:
        return df.copy()

    result = df.copy()
    result = result.sort_values("time_key").reset_index(drop=True)

    # 按除权日从远到近排序
    adj_df = adj_df.sort_values("ex_date", ascending=True).reset_index(drop=True)

    for _, adj_row in adj_df.iterrows():
        ex_date = str(adj_row.get("ex_date", ""))[:10]
        dividend = float(adj_row.get("dividend", 0))
        bonus = float(adj_row.get("bonus_shares", 0)) / 10
        allot = float(adj_row.get("allot_shares", 0)) / 10
        allot_price = float(adj_row.get("allot_price", 0))

        factor_denom = 1 + bonus + allot
        if factor_denom <= 0:
            continue

        ex_date_rows = result[result["time_key"].astype(str).str[:10] == ex_date]
        if ex_date_rows.empty:
            continue

        ex_idx = ex_date_rows.index[0]
        if "prev_close" in result.columns:
            prev_close = result.loc[ex_idx, "prev_close"]
        elif ex_idx > 0:
            prev_close = result.loc[ex_idx - 1, "close"]
        else:
            continue

        if prev_close <= 0:
            continue

        # 除权价
        adj_price = (prev_close - dividend + allot_price * allot) / factor_denom
        adj_factor = adj_price / prev_close

        # 后复权: 调整除权日之后的所有价格
        price_cols = ["open", "high", "low", "close"]
        for col in price_cols:
            if col in result.columns:
                mask = result.index >= ex_idx
                # 后复权是反向调整: 除权后价格偏低，需要上调
                reverse_factor = 1 / adj_factor if adj_factor != 0 else 1
                result.loc[mask, col] = result.loc[mask, col] * reverse_factor
                result.loc[mask, col] = result.loc[mask, col].round(2)

        if "prev_close" in result.columns:
            mask = result.index >= ex_idx
            reverse_factor = 1 / adj_factor if adj_factor != 0 else 1
            result.loc[mask, "prev_close"] = result.loc[mask, "prev_close"] * reverse_factor
            result.loc[mask, "prev_close"] = result.loc[mask, "prev_close"].round(2)

    return result


def calc_adjustment_factor(df: pd.DataFrame, adj_df: pd.DataFrame) -> pd.Series:
    """
    计算每日累计复权因子

    Args:
        df: K线数据
        adj_df: 除权除息数据

    Returns:
        与 df 等长的复权因子 Series (前复权口径)
    """
    if df.empty:
        return pd.Series(dtype=float)

    factors = pd.Series(1.0, index=df.index)

    if adj_df.empty:
        return factors

    df_sorted = df.sort_values("time_key").reset_index(drop=True)
    adj_sorted = adj_df.sort_values("ex_date", ascending=False).reset_index(drop=True)

    for _, adj_row in adj_sorted.iterrows():
        ex_date = str(adj_row.get("ex_date", ""))[:10]
        dividend = float(adj_row.get("dividend", 0))
        bonus = float(adj_row.get("bonus_shares", 0)) / 10
        allot = float(adj_row.get("allot_shares", 0)) / 10
        allot_price = float(adj_row.get("allot_price", 0))

        factor_denom = 1 + bonus + allot
        if factor_denom <= 0:
            continue

        ex_date_rows = df_sorted[df_sorted["time_key"].astype(str).str[:10] == ex_date]
        if ex_date_rows.empty:
            continue

        ex_idx = ex_date_rows.index[0]
        if ex_idx > 0:
            prev_close = df_sorted.loc[ex_idx - 1, "close"]
        else:
            continue

        if prev_close <= 0:
            continue

        adj_price = (prev_close - dividend + allot_price * allot) / factor_denom
        adj_factor = adj_price / prev_close

        factors.iloc[:ex_idx] *= adj_factor

    return factors


def create_sample_adj_data() -> pd.DataFrame:
    """
    创建示例除权除息数据 (用于测试)

    Returns:
        示例 DataFrame
    """
    return pd.DataFrame([
        {"ex_date": "2025-06-15", "dividend": 0.5, "bonus_shares": 0, "allot_shares": 0, "allot_price": 0},
        {"ex_date": "2024-06-20", "dividend": 0.3, "bonus_shares": 2, "allot_shares": 0, "allot_price": 0},
        {"ex_date": "2023-06-10", "dividend": 0.2, "bonus_shares": 0, "allot_shares": 3, "allot_price": 10.0},
    ])


def create_sample_kline() -> pd.DataFrame:
    """
    创建示例K线数据 (用于测试)

    Returns:
        示例 DataFrame
    """
    dates = pd.date_range("2023-01-01", periods=100, freq="B")
    np.random.seed(42)
    base_price = 20.0
    prices = [base_price]
    for i in range(1, 100):
        change = np.random.normal(0, 0.02)
        prices.append(prices[-1] * (1 + change))

    df = pd.DataFrame({
        "time_key": [d.strftime("%Y-%m-%d") for d in dates],
        "open": [p * (1 + np.random.uniform(-0.005, 0.005)) for p in prices],
        "high": [p * (1 + abs(np.random.normal(0, 0.01))) for p in prices],
        "low": [p * (1 - abs(np.random.normal(0, 0.01))) for p in prices],
        "close": prices,
        "volume": [int(np.random.uniform(1e6, 5e6)) for _ in range(100)],
    })
    return df
