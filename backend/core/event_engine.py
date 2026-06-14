"""
事件引擎 - 因子值 + Filter 模式的事件检测

设计原则：
- 事件引擎不重新计算因子，只读取已缓存的因子值
- 每个事件 = 一个 Filter（boolean mask）+ 子类型 + 方向
- 同一形态的正反两面合并为同一事件 + direction 字段

10 个核心事件：
1. ma_cross           均线交叉
2. ma_align           均线排列
3. ma_penetrate_3     一阳穿三线
4. consecutive        连续N阳/N阴
5. volume_spike       放量
6. macd_cross         MACD 金叉死叉
7. rsi_extreme        RSI 超买超卖
8. kdj_cross          KDJ 金叉死叉
9. breakout_high      突破N日新高
10. limit_move        涨停跌停

形态事件（v1.1 新增）：
11. gap               跳空缺口
12. boll_break        布林带突破
"""
from __future__ import annotations

import json
import hashlib
from typing import Optional, List, Dict, Any, Tuple
import numpy as np
import pandas as pd


# ============================================================
# 事件定义
# ============================================================

# 事件 ID 常量
EVT_MA_CROSS = "ma_cross"
EVT_MA_ALIGN = "ma_align"
EVT_MA_PENETRATE_3 = "ma_penetrate_3"
EVT_CONSECUTIVE = "consecutive"
EVT_VOLUME_SPIKE = "volume_spike"
EVT_MACD_CROSS = "macd_cross"
EVT_RSI_EXTREME = "rsi_extreme"
EVT_KDJ_CROSS = "kdj_cross"
EVT_BREAKOUT_HIGH = "breakout_high"
EVT_LIMIT_MOVE = "limit_move"
EVT_GAP = "gap"
EVT_BOLL_BREAK = "boll_break"


# A股涨跌停阈值（按板块）
def _limit_threshold(code: str) -> float:
    """返回某股票的涨跌停阈值（百分比）"""
    if not code:
        return 9.5
    c = str(code)
    if c.startswith("SZ.30") or c.startswith("30") or c.startswith("SZ.300") or c.startswith("300"):
        return 19.5  # 创业板
    if c.startswith("SH.68") or c.startswith("68") or c.startswith("SH.688"):
        return 19.5  # 科创板
    if c.startswith("BJ.8") or c.startswith("8") or c.startswith("BJ.83") or c.startswith("83"):
        return 29.5  # 北交所
    return 9.5  # 主板


# ============================================================
# 事件输出 schema
# ============================================================
# 所有检测器返回 DataFrame，列：
#   time_key     : 触发时间
#   sub_type     : 子类型
#   direction    : +1 / -1 / 0
#   feature_id   : 事件ID
#   params_hash  : 参数 hash
#   trigger_price: 触发时 close
#   factor_values: dict, 触发时相关因子值


def _empty_event_df() -> pd.DataFrame:
    return pd.DataFrame(columns=[
        "time_key", "sub_type", "direction", "feature_id",
        "params_hash", "trigger_price", "factor_values"
    ])


def _make_event_df(times, sub_types, directions, prices, factor_snapshots, feature_id, params_hash) -> pd.DataFrame:
    return pd.DataFrame({
        "time_key": times,
        "sub_type": sub_types,
        "direction": directions,
        "feature_id": [feature_id] * len(times),
        "params_hash": [params_hash] * len(times),
        "trigger_price": prices,
        "factor_values": factor_snapshots,
    })


def _hash_params(params: dict) -> str:
    if not params:
        return ""
    canonical = json.dumps(params, sort_keys=True, ensure_ascii=False)
    return hashlib.md5(canonical.encode()).hexdigest()[:12]


def _snapshot(row, factor_ids: list) -> dict:
    """生成触发时的因子值快照"""
    snap = {}
    for fid in factor_ids:
        if fid in row.index:
            v = row[fid]
            if not pd.isna(v):
                snap[fid] = round(float(v), 4)
    return snap


# ============================================================
# 事件检测器
# ============================================================

def detect_ma_cross(
    factor_df: pd.DataFrame,
    fast_period: int = 5,
    slow_period: int = 10,
) -> pd.DataFrame:
    """均线交叉

    子类型: golden_cross / death_cross
    方向:   +1 / -1
    """
    fast_col = f"MA{fast_period}"
    slow_col = f"MA{slow_period}"
    if fast_col not in factor_df.columns or slow_col not in factor_df.columns:
        return _empty_event_df()
    if "time_key" not in factor_df.columns:
        return _empty_event_df()

    fast = factor_df[fast_col]
    slow = factor_df[slow_col]
    above = (fast > slow).astype(int)
    cross = above.diff()
    golden = cross == 1
    death = cross == -1
    mask = golden | death
    if not mask.any():
        return _empty_event_df()

    times = factor_df.loc[mask, "time_key"].astype(str).tolist()
    sub_types = ["golden_cross" if g else "death_cross" for g in golden.loc[mask]]
    directions = [1 if g else -1 for g in golden.loc[mask]]
    prices = factor_df.loc[mask, "close"].astype(float).tolist()
    snaps = [
        _snapshot(row, [fast_col, slow_col])
        for _, row in factor_df.loc[mask].iterrows()
    ]
    params = {"fast": fast_period, "slow": slow_period}
    return _make_event_df(times, sub_types, directions, prices, snaps, EVT_MA_CROSS, _hash_params(params))


def detect_ma_align(factor_df: pd.DataFrame) -> pd.DataFrame:
    """均线排列

    多头: MA5 > MA10 > MA20 > MA60
    空头: MA5 < MA10 < MA20 < MA60
    """
    cols = ["MA5", "MA10", "MA20", "MA60"]
    if not all(c in factor_df.columns for c in cols):
        return _empty_event_df()

    bullish = (factor_df[cols[0]] > factor_df[cols[1]]) & \
              (factor_df[cols[1]] > factor_df[cols[2]]) & \
              (factor_df[cols[2]] > factor_df[cols[3]])
    bearish = (factor_df[cols[0]] < factor_df[cols[1]]) & \
              (factor_df[cols[1]] < factor_df[cols[2]]) & \
              (factor_df[cols[2]] < factor_df[cols[3]])

    # v1.1 修复：避免 fillna + object dtype 触发 pandas FutureWarning
    # 改用 combine_first：shifter 缺失位置用 bullish（bool）补齐
    bullish = bullish.astype(bool)
    bearish = bearish.astype(bool)

    # 只在状态变化的当天触发
    shifted_bull = bullish.shift(1)
    shifted_bear = bearish.shift(1)
    # combine_first 在不缺失位置用 shifted，缺失位置用 False Series
    prev_bullish = shifted_bull.where(shifted_bull.notna(), False).astype(bool)
    prev_bearish = shifted_bear.where(shifted_bear.notna(), False).astype(bool)
    new_bull = bullish & ~prev_bullish
    new_bear = bearish & ~prev_bearish
    mask = new_bull | new_bear
    if not mask.any():
        return _empty_event_df()

    times = factor_df.loc[mask, "time_key"].astype(str).tolist()
    sub_types = ["bullish_align" if b else "bearish_align" for b in new_bull.loc[mask]]
    directions = [1 if b else -1 for b in new_bull.loc[mask]]
    prices = factor_df.loc[mask, "close"].astype(float).tolist()
    snaps = [
        _snapshot(row, cols)
        for _, row in factor_df.loc[mask].iterrows()
    ]
    return _make_event_df(times, sub_types, directions, prices, snaps, EVT_MA_ALIGN, _hash_params({}))


def detect_ma_penetrate_3(factor_df: pd.DataFrame, periods: List[int] = None) -> pd.DataFrame:
    """一阳穿三线 / 一阴穿三线

    收盘价同时突破/跌破 MA5/MA10/MA20
    且前一根 bar 收盘价低于/高于至少一条均线
    """
    if periods is None:
        periods = [5, 10, 20]
    cols = [f"MA{p}" for p in periods]
    if not all(c in factor_df.columns for c in cols):
        return _empty_event_df()

    close = factor_df["close"]
    close_prev = close.shift(1)
    # 当日 close > 所有均线
    above_all = (close > factor_df[cols[0]]) & \
                (close > factor_df[cols[1]]) & \
                (close > factor_df[cols[2]])
    # 前一根 close 低于至少一条均线
    below_any = (close_prev <= factor_df[cols[0]]) | \
                (close_prev <= factor_df[cols[1]]) | \
                (close_prev <= factor_df[cols[2]])
    penetrate_up = above_all & below_any

    # 反向：一阴穿三线
    below_all = (close < factor_df[cols[0]]) & \
                (close < factor_df[cols[1]]) & \
                (close < factor_df[cols[2]])
    above_any = (close_prev >= factor_df[cols[0]]) | \
                (close_prev >= factor_df[cols[1]]) | \
                (close_prev >= factor_df[cols[2]])
    penetrate_down = below_all & above_any

    mask = penetrate_up | penetrate_down
    if not mask.any():
        return _empty_event_df()

    times = factor_df.loc[mask, "time_key"].astype(str).tolist()
    sub_types = ["penetrate_3_up" if u else "penetrate_3_down" for u in penetrate_up.loc[mask]]
    directions = [1 if u else -1 for u in penetrate_up.loc[mask]]
    prices = factor_df.loc[mask, "close"].astype(float).tolist()
    snaps = [
        _snapshot(row, cols)
        for _, row in factor_df.loc[mask].iterrows()
    ]
    params = {"periods": periods}
    return _make_event_df(times, sub_types, directions, prices, snaps, EVT_MA_PENETRATE_3, _hash_params(params))


def detect_consecutive(factor_df: pd.DataFrame, n: int = 3) -> pd.DataFrame:
    """连续 N 根阳线 / 阴线"""
    if "close" not in factor_df.columns or "open" not in factor_df.columns:
        return _empty_event_df()

    is_bull = factor_df["close"] > factor_df["open"]
    is_bear = factor_df["close"] < factor_df["open"]

    # 连续 N 根
    # v1.1 修复：rolling+sum 产生 object dtype，== 比较后再转 bool 保证后续 fillna 不触发 FutureWarning
    bull_streak = (is_bull.rolling(window=n, min_periods=n).sum() == n).astype(bool)
    bear_streak = (is_bear.rolling(window=n, min_periods=n).sum() == n).astype(bool)

    # 只在 N 根的最后一天触发（即从第 N 根开始）
    # v1.1 修复：避免 fillna + object dtype 触发 pandas FutureWarning，用 where+notna 替代
    bull_shifted = bull_streak.shift(1)
    bear_shifted = bear_streak.shift(1)
    prev_bull = bull_shifted.where(bull_shifted.notna(), False).astype(bool)
    prev_bear = bear_shifted.where(bear_shifted.notna(), False).astype(bool)
    bull_trigger = bull_streak & ~prev_bull
    bear_trigger = bear_streak & ~prev_bear

    mask = bull_trigger | bear_trigger
    if not mask.any():
        return _empty_event_df()

    times = factor_df.loc[mask, "time_key"].astype(str).tolist()
    sub_types = [f"n_bull_{n}" if b else f"n_bear_{n}" for b in bull_trigger.loc[mask]]
    directions = [1 if b else -1 for b in bull_trigger.loc[mask]]
    prices = factor_df.loc[mask, "close"].astype(float).tolist()
    snaps = [
        _snapshot(row, ["close", "open"])
        for _, row in factor_df.loc[mask].iterrows()
    ]
    params = {"n": n}
    return _make_event_df(times, sub_types, directions, prices, snaps, EVT_CONSECUTIVE, _hash_params(params))


def detect_volume_spike(factor_df: pd.DataFrame, multiplier: float = 2.0) -> pd.DataFrame:
    """放量 (基于 VOL_RATIO_20)"""
    if "VOL_RATIO_20" not in factor_df.columns:
        return _empty_event_df()

    mask = factor_df["VOL_RATIO_20"] >= multiplier
    if not mask.any():
        return _empty_event_df()

    times = factor_df.loc[mask, "time_key"].astype(str).tolist()
    sub_types = []
    for _, row in factor_df.loc[mask].iterrows():
        ratio = row.get("VOL_RATIO_20", 0)
        if ratio >= 5:
            sub_types.append("extreme_5x")
        elif ratio >= 3:
            sub_types.append("heavy_3x")
        elif ratio >= 2:
            sub_types.append("moderate_2x")
        else:
            sub_types.append("mild_1.5x")
    directions = [0] * len(times)  # 放量本身中性
    prices = factor_df.loc[mask, "close"].astype(float).tolist()
    snaps = [
        _snapshot(row, ["VOL_RATIO_20", "VOL_RATIO_5", "volume"])
        for _, row in factor_df.loc[mask].iterrows()
    ]
    params = {"multiplier": multiplier}
    return _make_event_df(times, sub_types, directions, prices, snaps, EVT_VOLUME_SPIKE, _hash_params(params))


def detect_macd_cross(factor_df: pd.DataFrame) -> pd.DataFrame:
    """MACD 金叉 / 死叉"""
    if "MACD_DIF" not in factor_df.columns or "MACD_DEA" not in factor_df.columns:
        return _empty_event_df()

    dif = factor_df["MACD_DIF"]
    dea = factor_df["MACD_DEA"]
    above = (dif > dea).astype(int)
    cross = above.diff()
    golden = cross == 1
    death = cross == -1
    mask = golden | death
    if not mask.any():
        return _empty_event_df()

    times = factor_df.loc[mask, "time_key"].astype(str).tolist()
    sub_types = ["macd_golden" if g else "macd_death" for g in golden.loc[mask]]
    directions = [1 if g else -1 for g in golden.loc[mask]]
    prices = factor_df.loc[mask, "close"].astype(float).tolist()
    snaps = [
        _snapshot(row, ["MACD_DIF", "MACD_DEA"])
        for _, row in factor_df.loc[mask].iterrows()
    ]
    return _make_event_df(times, sub_types, directions, prices, snaps, EVT_MACD_CROSS, _hash_params({}))


def detect_rsi_extreme(factor_df: pd.DataFrame, overbought: float = 70, oversold: float = 30) -> pd.DataFrame:
    """RSI 超买 / 超卖

    只在状态变化当天触发（避免连续多天 RSI < 30 反复触发）
    """
    if "RSI_14" not in factor_df.columns:
        return _empty_event_df()

    rsi = factor_df["RSI_14"]
    rsi_prev = rsi.shift(1)
    ob_cross = (rsi > overbought) & (rsi_prev <= overbought)
    os_cross = (rsi < oversold) & (rsi_prev >= oversold)
    mask = ob_cross | os_cross
    if not mask.any():
        return _empty_event_df()

    times = factor_df.loc[mask, "time_key"].astype(str).tolist()
    sub_types = ["overbought" if o else "oversold" for o in ob_cross.loc[mask]]
    directions = [-1 if o else 1 for o in ob_cross.loc[mask]]  # 超买→回调看空, 超卖→反弹看多
    prices = factor_df.loc[mask, "close"].astype(float).tolist()
    snaps = [
        _snapshot(row, ["RSI_14"])
        for _, row in factor_df.loc[mask].iterrows()
    ]
    params = {"overbought": overbought, "oversold": oversold}
    return _make_event_df(times, sub_types, directions, prices, snaps, EVT_RSI_EXTREME, _hash_params(params))


def detect_kdj_cross(factor_df: pd.DataFrame) -> pd.DataFrame:
    """KDJ 金叉 / 死叉"""
    if "KDJ_K" not in factor_df.columns or "KDJ_D" not in factor_df.columns:
        return _empty_event_df()

    k = factor_df["KDJ_K"]
    d = factor_df["KDJ_D"]
    above = (k > d).astype(int)
    cross = above.diff()
    golden = cross == 1
    death = cross == -1
    mask = golden | death
    if not mask.any():
        return _empty_event_df()

    times = factor_df.loc[mask, "time_key"].astype(str).tolist()
    sub_types = ["kdj_golden" if g else "kdj_death" for g in golden.loc[mask]]
    directions = [1 if g else -1 for g in golden.loc[mask]]
    prices = factor_df.loc[mask, "close"].astype(float).tolist()
    snaps = [
        _snapshot(row, ["KDJ_K", "KDJ_D"])
        for _, row in factor_df.loc[mask].iterrows()
    ]
    return _make_event_df(times, sub_types, directions, prices, snaps, EVT_KDJ_CROSS, _hash_params({}))


def detect_breakout_high(factor_df: pd.DataFrame, period: int = 60) -> pd.DataFrame:
    """突破 N 日新高"""
    if "high" not in factor_df.columns or "close" not in factor_df.columns:
        return _empty_event_df()

    high_n = factor_df["high"].rolling(window=period, min_periods=period).max()
    # 突破：close > 之前 period 根的最高 (不含当前)
    high_n_prev = factor_df["high"].rolling(window=period, min_periods=period).max().shift(1)
    breakout = (factor_df["close"] > high_n_prev) & (factor_df["close"] == high_n)
    # v1.1 修复：避免 fillna + object dtype 触发 pandas FutureWarning，用 where+notna 替代
    mask = breakout.where(breakout.notna(), False).astype(bool)
    if not mask.any():
        return _empty_event_df()

    times = factor_df.loc[mask, "time_key"].astype(str).tolist()
    sub_types = [f"breakout_high_{period}"] * len(times)
    directions = [1] * len(times)
    prices = factor_df.loc[mask, "close"].astype(float).tolist()
    snaps = [
        _snapshot(row, ["close", "high"])
        for _, row in factor_df.loc[mask].iterrows()
    ]
    params = {"period": period}
    return _make_event_df(times, sub_types, directions, prices, snaps, EVT_BREAKOUT_HIGH, _hash_params(params))


def detect_limit_move(factor_df: pd.DataFrame, code: str = "") -> pd.DataFrame:
    """涨停 / 跌停"""
    if "change_rate" not in factor_df.columns:
        return _empty_event_df()

    threshold = _limit_threshold(code)
    up = factor_df["change_rate"] >= threshold
    down = factor_df["change_rate"] <= -threshold
    mask = up | down
    if not mask.any():
        return _empty_event_df()

    times = factor_df.loc[mask, "time_key"].astype(str).tolist()
    sub_types = ["limit_up" if u else "limit_down" for u in up.loc[mask]]
    directions = [1 if u else -1 for u in up.loc[mask]]
    prices = factor_df.loc[mask, "close"].astype(float).tolist()
    snaps = [
        _snapshot(row, ["change_rate"])
        for _, row in factor_df.loc[mask].iterrows()
    ]
    return _make_event_df(times, sub_types, directions, prices, snaps, EVT_LIMIT_MOVE, _hash_params({}))


def detect_gap(factor_df: pd.DataFrame, threshold: float = 0.01) -> pd.DataFrame:
    """跳空缺口（v1.1 新增）

    定义：
    - up_gap: open > prev_close * (1 + threshold)  → 跳空向上
    - down_gap: open < prev_close * (1 - threshold) → 跳空向下
    """
    if "open" not in factor_df.columns or "close" not in factor_df.columns:
        return _empty_event_df()

    open_ = factor_df["open"].astype(float)
    close = factor_df["close"].astype(float)
    prev_close = close.shift(1)
    # 避免除零
    safe_prev = prev_close.where(prev_close != 0, np.nan)

    # 跳空阈值
    up_gap_mask = (open_ > safe_prev * (1 + threshold)) & prev_close.notna()
    down_gap_mask = (open_ < safe_prev * (1 - threshold)) & prev_close.notna()

    # v1.1 修复：where + notna 替代 fillna(False) 避免 pandas FutureWarning
    up_gap_mask = up_gap_mask.where(up_gap_mask.notna(), False).astype(bool)
    down_gap_mask = down_gap_mask.where(down_gap_mask.notna(), False).astype(bool)

    up_gap_mask = up_gap_mask.infer_objects(copy=False).fillna(False)
    down_gap_mask = down_gap_mask.infer_objects(copy=False).fillna(False)

    mask = up_gap_mask | down_gap_mask
    if not mask.any():
        return _empty_event_df()

    times = factor_df.loc[mask, "time_key"].astype(str).tolist()
    sub_types = ["up_gap" if u else "down_gap"
                 for u in up_gap_mask.loc[mask]]
    directions = [1 if u else -1 for u in up_gap_mask.loc[mask]]
    prices = factor_df.loc[mask, "open"].astype(float).tolist()
    snaps = [
        _snapshot(row, ["open", "close"])
        for _, row in factor_df.loc[mask].iterrows()
    ]
    params = {"threshold": threshold}
    return _make_event_df(times, sub_types, directions, prices, snaps, EVT_GAP, _hash_params(params))


def detect_boll_break(factor_df: pd.DataFrame, period: int = 20, std: float = 2.0) -> pd.DataFrame:
    """布林带突破（v1.1 新增）

    计算：MA(N) ± std*STD(N)
    - upper_break: close > MA + std*STD
    - lower_break: close < MA - std*STD
    """
    if "close" not in factor_df.columns:
        return _empty_event_df()

    close = factor_df["close"].astype(float)
    ma = close.rolling(window=period, min_periods=period).mean()
    sigma = close.rolling(window=period, min_periods=period).std()
    upper = ma + std * sigma
    lower = ma - std * sigma

    upper_break = (close > upper) & ma.notna() & sigma.notna()
    lower_break = (close < lower) & ma.notna() & sigma.notna()

    upper_break = upper_break.where(upper_break.notna(), False).astype(bool)
    lower_break = lower_break.where(lower_break.notna(), False).astype(bool)

    mask = upper_break | lower_break
    if not mask.any():
        return _empty_event_df()

    times = factor_df.loc[mask, "time_key"].astype(str).tolist()
    sub_types = ["upper_break" if u else "lower_break"
                 for u in upper_break.loc[mask]]
    directions = [1 if u else -1 for u in upper_break.loc[mask]]
    prices = factor_df.loc[mask, "close"].astype(float).tolist()
    snaps = [
        _snapshot(row, ["close"])
        for _, row in factor_df.loc[mask].iterrows()
    ]
    params = {"period": period, "std": std}
    return _make_event_df(times, sub_types, directions, prices, snaps, EVT_BOLL_BREAK, _hash_params(params))


# ============================================================
# 事件引擎 - 统一入口
# ============================================================

class EventEngine:
    """事件引擎（统一入口）"""

    def __init__(self, factor_df: pd.DataFrame, code: str = ""):
        """
        Args:
            factor_df: 已包含所有因子的 DataFrame（含 time_key, close 等基础列）
            code: 股票代码（用于涨跌停阈值判断）
        """
        self.df = factor_df
        self.code = code

    def detect_all(self) -> pd.DataFrame:
        """检测所有事件"""
        all_events = []
        detectors = [
            lambda: detect_ma_cross(self.df, 5, 10),
            lambda: detect_ma_cross(self.df, 5, 20),
            lambda: detect_ma_cross(self.df, 10, 20),
            lambda: detect_ma_cross(self.df, 10, 60),
            lambda: detect_ma_align(self.df),
            lambda: detect_ma_penetrate_3(self.df),
            lambda: detect_consecutive(self.df, 3),
            lambda: detect_consecutive(self.df, 5),
            lambda: detect_volume_spike(self.df, 1.5),
            lambda: detect_volume_spike(self.df, 2.0),
            lambda: detect_volume_spike(self.df, 3.0),
            lambda: detect_volume_spike(self.df, 5.0),
            lambda: detect_macd_cross(self.df),
            lambda: detect_rsi_extreme(self.df, 70, 30),
            lambda: detect_kdj_cross(self.df),
            lambda: detect_breakout_high(self.df, 60),
            lambda: detect_limit_move(self.df, self.code),
            # v1.1 新增
            lambda: detect_gap(self.df, 0.01),
            lambda: detect_boll_break(self.df, 20, 2.0),
        ]
        for fn in detectors:
            try:
                df = fn()
                if not df.empty:
                    all_events.append(df)
            except Exception:
                continue
        if not all_events:
            return _empty_event_df()
        result = pd.concat(all_events, ignore_index=True)
        result = result.sort_values("time_key").reset_index(drop=True)
        return result

    def detect_by_feature(self, feature_id: str, params: dict = None) -> pd.DataFrame:
        """根据 feature_id 检测单个事件"""
        params = params or {}
        df = self.df
        if feature_id == EVT_MA_CROSS:
            return detect_ma_cross(df, params.get("fast", 5), params.get("slow", 10))
        elif feature_id == EVT_MA_ALIGN:
            return detect_ma_align(df)
        elif feature_id == EVT_MA_PENETRATE_3:
            return detect_ma_penetrate_3(df, params.get("periods", [5, 10, 20]))
        elif feature_id == EVT_CONSECUTIVE:
            return detect_consecutive(df, params.get("n", 3))
        elif feature_id == EVT_VOLUME_SPIKE:
            return detect_volume_spike(df, params.get("multiplier", 2.0))
        elif feature_id == EVT_MACD_CROSS:
            return detect_macd_cross(df)
        elif feature_id == EVT_RSI_EXTREME:
            return detect_rsi_extreme(df, params.get("overbought", 70), params.get("oversold", 30))
        elif feature_id == EVT_KDJ_CROSS:
            return detect_kdj_cross(df)
        elif feature_id == EVT_BREAKOUT_HIGH:
            return detect_breakout_high(df, params.get("period", 60))
        elif feature_id == EVT_LIMIT_MOVE:
            return detect_limit_move(df, self.code)
        elif feature_id == EVT_GAP:
            return detect_gap(df, params.get("threshold", 0.01))
        elif feature_id == EVT_BOLL_BREAK:
            return detect_boll_break(df, params.get("period", 20), params.get("std", 2.0))
        return _empty_event_df()

    def detect_latest(self, lookback: int = 5) -> pd.DataFrame:
        """只检测最新 N 根 K 线是否触发事件 (用于实时检测)

        Args:
            lookback: 向前看几根 K 线，默认 5
                       （跨状态事件如 MA 交叉，至少需要 2 根；RSI 状态变化至少 1 根）
        """
        if self.df is None or len(self.df) == 0:
            return _empty_event_df()
        # 取末尾 N 根 K 线 + 之前的少量历史（用于跨状态比较）
        tail_n = max(lookback + 5, 10)
        if len(self.df) <= tail_n:
            sub = self.df.copy()
        else:
            sub = self.df.tail(tail_n).copy().reset_index(drop=True)
        engine = EventEngine(sub, code=self.code)
        return engine.detect_all()

    def detect_incremental(self, last_kline_count: int) -> pd.DataFrame:
        """增量检测：检测从 last_kline_count 到当前之间新增的事件

        Args:
            last_kline_count: 上次检测时的 K 线总数
        """
        if self.df is None or len(self.df) == 0:
            return _empty_event_df()
        if last_kline_count >= len(self.df):
            return _empty_event_df()
        # 截取从 last_kline_count 开始的数据
        sub = self.df.iloc[last_kline_count:].copy().reset_index(drop=True)
        engine = EventEngine(sub, code=self.code)
        return engine.detect_all()


# ============================================================
# 事件元信息
# ============================================================

EVENT_REGISTRY = {
    EVT_MA_CROSS: {
        "name": "均线交叉",
        "description": "短均线上穿/下穿长均线",
        "params_schema": [
            {"name": "fast", "type": "int", "default": 5, "min": 2, "max": 60},
            {"name": "slow", "type": "int", "default": 10, "min": 5, "max": 250},
        ],
        "directions": ["long", "short", "both"],
        "sub_types": ["golden_cross", "death_cross"],
    },
    EVT_MA_ALIGN: {
        "name": "均线排列",
        "description": "MA5/MA10/MA20/MA60 多头/空头排列",
        "params_schema": [],
        "directions": ["long", "short", "both"],
        "sub_types": ["bullish_align", "bearish_align"],
    },
    EVT_MA_PENETRATE_3: {
        "name": "一阳穿三线",
        "description": "收盘价同时突破 MA5/MA10/MA20",
        "params_schema": [
            {"name": "periods", "type": "list", "default": [5, 10, 20]},
        ],
        "directions": ["long", "short", "both"],
        "sub_types": ["penetrate_3_up", "penetrate_3_down"],
    },
    EVT_CONSECUTIVE: {
        "name": "连续阳/阴",
        "description": "连续 N 根阳线/阴线",
        "params_schema": [
            {"name": "n", "type": "int", "default": 3, "min": 2, "max": 10},
        ],
        "directions": ["long", "short", "both"],
        "sub_types": ["n_bull_N", "n_bear_N"],
    },
    EVT_VOLUME_SPIKE: {
        "name": "放量",
        "description": "成交量 > N 倍均量",
        "params_schema": [
            {"name": "multiplier", "type": "float", "default": 2.0, "min": 1.0, "max": 10.0},
        ],
        "directions": ["both"],
        "sub_types": ["mild_1.5x", "moderate_2x", "heavy_3x", "extreme_5x"],
    },
    EVT_MACD_CROSS: {
        "name": "MACD 交叉",
        "description": "DIF 上穿/下穿 DEA",
        "params_schema": [],
        "directions": ["long", "short", "both"],
        "sub_types": ["macd_golden", "macd_death"],
    },
    EVT_RSI_EXTREME: {
        "name": "RSI 超买超卖",
        "description": "RSI 突破超买/超卖阈值",
        "params_schema": [
            {"name": "overbought", "type": "int", "default": 70, "min": 50, "max": 95},
            {"name": "oversold", "type": "int", "default": 30, "min": 5, "max": 50},
        ],
        "directions": ["long", "short", "both"],
        "sub_types": ["overbought", "oversold"],
    },
    EVT_KDJ_CROSS: {
        "name": "KDJ 交叉",
        "description": "K 线上穿/下穿 D 线",
        "params_schema": [],
        "directions": ["long", "short", "both"],
        "sub_types": ["kdj_golden", "kdj_death"],
    },
    EVT_BREAKOUT_HIGH: {
        "name": "突破新高",
        "description": "收盘价突破 N 日新高",
        "params_schema": [
            {"name": "period", "type": "int", "default": 60, "min": 5, "max": 250},
        ],
        "directions": ["long"],
        "sub_types": ["breakout_high_N"],
    },
    EVT_LIMIT_MOVE: {
        "name": "涨停/跌停",
        "description": "当日涨跌幅达到板块涨跌停",
        "params_schema": [],
        "directions": ["long", "short", "both"],
        "sub_types": ["limit_up", "limit_down"],
    },
    # v1.1 新增
    EVT_GAP: {
        "name": "跳空缺口",
        "description": "开盘价相对前一日收盘价跳空（高开/低开）",
        "params_schema": [
            {"name": "threshold", "type": "float", "default": 0.01, "min": 0.001, "max": 0.10,
             "description": "跳空幅度阈值（占前一日收盘价的比例）"},
        ],
        "directions": ["long", "short", "both"],
        "sub_types": ["up_gap", "down_gap"],
    },
    EVT_BOLL_BREAK: {
        "name": "布林带突破",
        "description": "收盘价突破布林带上轨/下轨",
        "params_schema": [
            {"name": "period", "type": "int", "default": 20, "min": 5, "max": 60},
            {"name": "std", "type": "float", "default": 2.0, "min": 1.0, "max": 3.0},
        ],
        "directions": ["long", "short", "both"],
        "sub_types": ["upper_break", "lower_break"],
    },
}


# ============================================================
# 子类型 → 方向映射（v1.1）
# 用于将 subscription.direction="both" 自动展开为多行订阅
# ============================================================
SUBTYPE_DIRECTION_MAP: Dict[str, Dict[str, str]] = {
    "ma_cross":      {"golden_cross": "long", "death_cross": "short"},
    "ma_align":      {"bullish_align": "long", "bearish_align": "short"},
    "ma_penetrate_3": {"penetrate_3_up": "long", "penetrate_3_down": "short"},
    "consecutive":   {"n_bull_N": "long", "n_bear_N": "short"},
    "macd_cross":    {"macd_golden": "long", "macd_death": "short"},
    "rsi_extreme":   {"oversold": "long", "overbought": "short"},
    "kdj_cross":     {"kdj_golden": "long", "kdj_death": "short"},
    "limit_move":    {"limit_up": "long", "limit_down": "short"},
    "gap":           {"up_gap": "long", "down_gap": "short"},
    "boll_break":    {"upper_break": "long", "lower_break": "short"},
    # 以下是方向无关的事件
    "volume_spike":  {"mild_1.5x": "both", "moderate_2x": "both", "heavy_3x": "both", "extreme_5x": "both"},
    "breakout_high": {"breakout_high_N": "long"},  # 单一子类型
}


def expand_subtype_by_direction(
    feature_id: str,
    sub_type: str,
    direction: str,
) -> List[Tuple[str, str]]:
    """
    根据 direction 展开 sub_type。

    返回: [(sub_type, direction), ...]

    规则：
    - direction="long"  → 只保留 long 子类型
    - direction="short" → 只保留 short 子类型
    - direction="both"  → 展开为 long + short 两个订阅
    - sub_type="*"      → 该 feature 全部子类型（按 direction 过滤）

    例：
    - expand("gap", "*", "long")  → [("up_gap", "long")]
    - expand("gap", "*", "both")  → [("up_gap", "long"), ("down_gap", "short")]
    - expand("ma_cross", "golden_cross", "long") → [("golden_cross", "long")]
    """
    sub_map = SUBTYPE_DIRECTION_MAP.get(feature_id, {})
    if not sub_map:
        # 未知 feature：原样返回
        return [(sub_type, direction)]

    # 解析 sub_type 列表
    if sub_type == "*" or not sub_type:
        sub_list = list(sub_map.keys())
    elif "," in sub_type:
        sub_list = [s.strip() for s in sub_type.split(",") if s.strip()]
    else:
        sub_list = [sub_type]

    result = []
    for s in sub_list:
        sub_dir = sub_map.get(s)
        if sub_dir is None:
            result.append((s, direction))  # 未知子类型：原样保留
            continue
        # 按用户 direction 过滤
        if direction == "long" and sub_dir in ("long", "both"):
            result.append((s, "long"))
        elif direction == "short" and sub_dir in ("short", "both"):
            result.append((s, "short"))
        elif direction == "both":
            if sub_dir == "long":
                result.append((s, "long"))
            elif sub_dir == "short":
                result.append((s, "short"))
            else:  # sub_dir == "both"
                result.append((s, "both"))
    return result


def list_events() -> list:
    """列出所有事件元信息"""
    result = []
    for fid, spec in EVENT_REGISTRY.items():
        result.append({
            "feature_id": fid,
            "name": spec["name"],
            "description": spec["description"],
            "params_schema": spec["params_schema"],
            "directions": spec["directions"],
            "sub_types": spec["sub_types"],
        })
    return result
