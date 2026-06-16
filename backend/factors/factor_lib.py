"""
因子库 - 29 个核心因子的统一实现

所有因子是纯函数：
- 输入：pd.DataFrame (含 open/high/low/close/volume 等列)
- 输出：pd.Series (与输入 DataFrame 索引对齐)

因子命名规则：
- 全大写 + 下划线
- 周期后缀用 _N
- 不含方向（方向属性属于事件）

依赖关系：
- MA5 → BIAS_5
- MACD_DIF → MACD_DEA
- KDJ_K → KDJ_D
- VOL_MA5 / VOL_MA20 → VOL_RATIO_5 / VOL_RATIO_20 → VOL_TREND_5_20
- MAIN_INFLOW_5 → MAIN_INFLOW_RATIO_5
"""
from __future__ import annotations

import json
import hashlib
import numpy as np
import pandas as pd
from typing import Optional, Dict, List

try:
    import talib
    _HAS_TALIB = True
except ImportError:
    talib = None
    _HAS_TALIB = False


# ============================================================
# TA-Lib 纯 Python 回退实现（数学等价）
# 当 TA-Lib C 库未安装时使用 pandas/numpy 计算，结果一致
# ============================================================

def _wilder_smooth(arr: np.ndarray, period: int) -> np.ndarray:
    """Wilder 平滑（等价于 EMA alpha=1/period），与 TA-Lib 内部实现一致"""
    result = np.full(len(arr), np.nan)
    if len(arr) < period:
        return result
    result[period - 1] = np.nanmean(arr[:period])
    for i in range(period, len(arr)):
        if np.isnan(arr[i]):
            result[i] = result[i - 1]
        else:
            result[i] = (result[i - 1] * (period - 1) + arr[i]) / period
    return result


def _talib_atr(high, low, close, period=14) -> np.ndarray:
    """ATR 回退实现：True Range + Wilder 平滑"""
    h = np.asarray(high, dtype=np.float64)
    l = np.asarray(low, dtype=np.float64)
    c = np.asarray(close, dtype=np.float64)
    n = len(h)
    tr = np.empty(n)
    tr[0] = h[0] - l[0]
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    return _wilder_smooth(tr, period)


def _talib_rsi(close, period=14) -> np.ndarray:
    """RSI 回退实现：Wilder 平滑的涨跌幅比"""
    c = np.asarray(close, dtype=np.float64)
    n = len(c)
    result = np.full(n, np.nan)
    if n < period + 1:
        return result
    delta = np.diff(c)
    gain = np.where(delta > 0, delta, 0.0)
    loss = np.where(delta < 0, -delta, 0.0)

    avg_gain = np.mean(gain[:period])
    avg_loss = np.mean(loss[:period])

    if avg_loss == 0:
        result[period] = 100.0
    else:
        rs = avg_gain / avg_loss
        result[period] = 100.0 - 100.0 / (1.0 + rs)

    for i in range(period, len(delta)):
        avg_gain = (avg_gain * (period - 1) + gain[i]) / period
        avg_loss = (avg_loss * (period - 1) + loss[i]) / period
        if avg_loss == 0:
            result[i + 1] = 100.0
        else:
            rs = avg_gain / avg_loss
            result[i + 1] = 100.0 - 100.0 / (1.0 + rs)
    return result


def _talib_macd(close, fast=12, slow=26, signal=9):
    """MACD 回退实现：EMA 差值 + 信号线"""
    c = pd.Series(np.asarray(close, dtype=np.float64))
    ema_fast = c.ewm(span=fast, adjust=False).mean()
    ema_slow = c.ewm(span=slow, adjust=False).mean()
    dif = ema_fast - ema_slow
    dea = dif.ewm(span=signal, adjust=False).mean()
    hist = (dif - dea) * 2  # TA-Lib MACD histogram = (DIF - DEA) * 2
    return dif.values, dea.values, hist.values


def _talib_stoch(high, low, close, fastk_period=9, slowk_period=3,
                  slowk_matype=0, slowd_period=3, slowd_matype=0):
    """STOCH 回退实现：与 TA-Lib STOCH 默认参数一致"""
    h = pd.Series(np.asarray(high, dtype=np.float64))
    l = pd.Series(np.asarray(low, dtype=np.float64))
    c = pd.Series(np.asarray(close, dtype=np.float64))

    # Fast %K = (close - LL) / (HH - LL) * 100
    hh = h.rolling(window=fastk_period, min_periods=fastk_period).max()
    ll = l.rolling(window=fastk_period, min_periods=fastk_period).min()
    fast_k = (c - ll) / (hh - ll).replace(0, np.nan) * 100

    # Slow %K = SMA(Fast %K, slowk_period)
    slow_k = fast_k.rolling(window=slowk_period, min_periods=slowk_period).mean()
    # %D = SMA(Slow %K, slowd_period)
    slow_d = slow_k.rolling(window=slowd_period, min_periods=slowd_period).mean()

    return slow_k.values, slow_d.values


# ============================================================
# A. 价格动量 (8个)
# ============================================================

def compute_ma(df: pd.DataFrame, period: int = 5) -> pd.Series:
    """简单移动均线"""
    return df['close'].astype(float).rolling(window=period, min_periods=period).mean()


def compute_ma5(df: pd.DataFrame) -> pd.Series:
    return compute_ma(df, 5)


def compute_ma10(df: pd.DataFrame) -> pd.Series:
    return compute_ma(df, 10)


def compute_ma20(df: pd.DataFrame) -> pd.Series:
    return compute_ma(df, 20)


def compute_ma60(df: pd.DataFrame) -> pd.Series:
    return compute_ma(df, 60)


def compute_roc(df: pd.DataFrame, period: int = 5) -> pd.Series:
    """N日变化率 = (close - close_N_ago) / close_N_ago"""
    close = df['close'].astype(float)
    return (close - close.shift(period)) / close.shift(period) * 100


def compute_roc_5(df: pd.DataFrame) -> pd.Series:
    return compute_roc(df, 5)


def compute_roc_20(df: pd.DataFrame) -> pd.Series:
    return compute_roc(df, 20)


def compute_bias_5(df: pd.DataFrame) -> pd.Series:
    """5日乖离率 = (close - MA5) / MA5 * 100（依赖 MA5 因子）"""
    close = df['close'].astype(float)
    if 'MA5' in df.columns:
        ma5 = df['MA5']
    else:
        ma5 = compute_ma5(df)
    return (close - ma5) / ma5.replace(0, np.nan) * 100


def compute_close_pos_60(df: pd.DataFrame) -> pd.Series:
    """当前价在60日区间位置 = (close - low60) / (high60 - low60)"""
    close = df['close'].astype(float)
    low60 = df['low'].astype(float).rolling(window=60, min_periods=60).min()
    high60 = df['high'].astype(float).rolling(window=60, min_periods=60).max()
    return (close - low60) / (high60 - low60).replace(0, np.nan)


# ============================================================
# B. K线形态 (5个)
# ============================================================

def compute_klen(df: pd.DataFrame) -> pd.Series:
    """振幅 = (high - low) / open * 100"""
    open_ = df['open'].astype(float)
    return (df['high'].astype(float) - df['low'].astype(float)) / open_.replace(0, np.nan) * 100


def compute_kmid(df: pd.DataFrame) -> pd.Series:
    """实体涨跌幅 = (close - open) / open * 100"""
    open_ = df['open'].astype(float)
    return (df['close'].astype(float) - open_) / open_.replace(0, np.nan) * 100


def compute_kup(df: pd.DataFrame) -> pd.Series:
    """上影线比例 = (high - max(open, close)) / (high - low)"""
    high = df['high'].astype(float)
    low = df['low'].astype(float)
    open_ = df['open'].astype(float)
    close = df['close'].astype(float)
    body_top = pd.concat([open_, close], axis=1).max(axis=1)
    body_bottom = pd.concat([open_, close], axis=1).min(axis=1)
    return (high - body_top) / (high - low).replace(0, np.nan)


def compute_klow(df: pd.DataFrame) -> pd.Series:
    """下影线比例 = (min(open, close) - low) / (high - low)"""
    high = df['high'].astype(float)
    low = df['low'].astype(float)
    open_ = df['open'].astype(float)
    close = df['close'].astype(float)
    body_bottom = pd.concat([open_, close], axis=1).min(axis=1)
    return (body_bottom - low) / (high - low).replace(0, np.nan)


def compute_doji(df: pd.DataFrame, threshold: float = 0.1) -> pd.Series:
    """十字星识别：|close - open| / open < threshold% → 1, else 0"""
    open_ = df['open'].astype(float)
    close = df['close'].astype(float)
    body_pct = (close - open_).abs() / open_.replace(0, np.nan) * 100
    return (body_pct < threshold).astype(int)


# ============================================================
# C. 成交量 (5个)
# ============================================================

def compute_vol_ma5(df: pd.DataFrame) -> pd.Series:
    return df['volume'].astype(float).rolling(window=5, min_periods=5).mean()


def compute_vol_ma20(df: pd.DataFrame) -> pd.Series:
    return df['volume'].astype(float).rolling(window=20, min_periods=20).mean()


def compute_vol_ratio_5(df: pd.DataFrame) -> pd.Series:
    """5日量比 = volume / VOL_MA5"""
    if 'VOL_MA5' in df.columns:
        vol_ma5 = df['VOL_MA5']
    else:
        vol_ma5 = compute_vol_ma5(df)
    return df['volume'].astype(float) / vol_ma5.replace(0, np.nan)


def compute_vol_ratio_20(df: pd.DataFrame) -> pd.Series:
    """20日量比 = volume / VOL_MA20"""
    if 'VOL_MA20' in df.columns:
        vol_ma20 = df['VOL_MA20']
    else:
        vol_ma20 = compute_vol_ma20(df)
    return df['volume'].astype(float) / vol_ma20.replace(0, np.nan)


def compute_vol_trend_5_20(df: pd.DataFrame) -> pd.Series:
    """量能趋势 = VOL_MA5 / VOL_MA20"""
    if 'VOL_MA5' in df.columns:
        vol_ma5 = df['VOL_MA5']
    else:
        vol_ma5 = compute_vol_ma5(df)
    if 'VOL_MA20' in df.columns:
        vol_ma20 = df['VOL_MA20']
    else:
        vol_ma20 = compute_vol_ma20(df)
    return vol_ma5 / vol_ma20.replace(0, np.nan)


# ============================================================
# D. 波动率 (4个)
# ============================================================

def compute_atr_14(df: pd.DataFrame) -> pd.Series:
    """14日真实波幅 (TA-Lib ATR 或纯 Python 回退)"""
    if _HAS_TALIB:
        atr = talib.ATR(
            df['high'].astype(float).values,
            df['low'].astype(float).values,
            df['close'].astype(float).values,
            14
        )
    else:
        atr = _talib_atr(
            df['high'].astype(float).values,
            df['low'].astype(float).values,
            df['close'].astype(float).values,
            14
        )
    return pd.Series(atr, index=df.index)


def compute_std_20(df: pd.DataFrame) -> pd.Series:
    """20日波动率 = std(close, 20) / MA20 * 100"""
    close = df['close'].astype(float)
    std = close.rolling(window=20, min_periods=20).std()
    if 'MA20' in df.columns:
        ma20 = df['MA20']
    else:
        ma20 = compute_ma20(df)
    return std / ma20.replace(0, np.nan) * 100


def compute_hl_ratio(df: pd.DataFrame) -> pd.Series:
    """日内波幅比 = (high - low) / close * 100"""
    high = df['high'].astype(float)
    low = df['low'].astype(float)
    close = df['close'].astype(float)
    return (high - low) / close.replace(0, np.nan) * 100


def compute_max_dd_20(df: pd.DataFrame) -> pd.Series:
    """20日最大回撤 = max((peak - current) / peak)"""
    close = df['close'].astype(float)
    rolling_max = close.rolling(window=20, min_periods=20).max()
    drawdown = (rolling_max - close) / rolling_max.replace(0, np.nan) * 100
    return drawdown


# ============================================================
# E. 技术指标 (5个)
# ============================================================

def compute_rsi_14(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """14日 RSI (TA-Lib 或纯 Python 回退)"""
    close_vals = df['close'].astype(float).values
    if _HAS_TALIB:
        rsi = talib.RSI(close_vals, period)
    else:
        rsi = _talib_rsi(close_vals, period)
    return pd.Series(rsi, index=df.index)


def compute_macd_dif(df: pd.DataFrame, fast: int = 12, slow: int = 26) -> pd.Series:
    """MACD 快线 = MACD DIF (TA-Lib 或纯 Python 回退)"""
    close_vals = df['close'].astype(float).values
    if _HAS_TALIB:
        dif, _, _ = talib.MACD(close_vals, fast, slow, 9)
    else:
        dif, _, _ = _talib_macd(close_vals, fast, slow, 9)
    return pd.Series(dif, index=df.index)


def compute_macd_dea(df: pd.DataFrame, signal: int = 9) -> pd.Series:
    """MACD 慢线 = MACD DEA / signal line (TA-Lib 或纯 Python 回退)"""
    close_vals = df['close'].astype(float).values
    if _HAS_TALIB:
        _, dea, _ = talib.MACD(close_vals, 12, 26, signal)
    else:
        _, dea, _ = _talib_macd(close_vals, 12, 26, signal)
    return pd.Series(dea, index=df.index)


def compute_kdj_k(df: pd.DataFrame, n: int = 9, m1: int = 3) -> pd.Series:
    """KDJ K 值 (TA-Lib STOCH 或纯 Python 回退)"""
    h = df['high'].astype(float).values
    l = df['low'].astype(float).values
    c = df['close'].astype(float).values
    if _HAS_TALIB:
        k, _ = talib.STOCH(h, l, c, n, m1, 0, 3, 0)
    else:
        k, _ = _talib_stoch(h, l, c, n, m1, 0, 3, 0)
    return pd.Series(k, index=df.index)


def compute_kdj_d(df: pd.DataFrame, m2: int = 3) -> pd.Series:
    """KDJ D 值 (TA-Lib STOCH 或纯 Python 回退)"""
    h = df['high'].astype(float).values
    l = df['low'].astype(float).values
    c = df['close'].astype(float).values
    if _HAS_TALIB:
        _, d = talib.STOCH(h, l, c, 9, 3, 0, m2, 0)
    else:
        _, d = _talib_stoch(h, l, c, 9, 3, 0, m2, 0)
    return pd.Series(d, index=df.index)


# ============================================================
# F. 资金流 (2个，仅日线)
# ============================================================

def compute_main_inflow_5(df: pd.DataFrame, period: int = 5) -> pd.Series:
    """5日主力净流入累计"""
    if 'main_in_flow' not in df.columns:
        return pd.Series([np.nan] * len(df), index=df.index)
    return df['main_in_flow'].astype(float).rolling(window=period, min_periods=period).sum()


def compute_main_inflow_ratio_5(df: pd.DataFrame) -> pd.Series:
    """5日主力资金强度 = MAIN_INFLOW_5 / turnover"""
    if 'MAIN_INFLOW_5' in df.columns:
        main5 = df['MAIN_INFLOW_5']
    else:
        main5 = compute_main_inflow_5(df)
    if 'turnover' in df.columns:
        turnover = df['turnover'].astype(float)
    else:
        return pd.Series([np.nan] * len(df), index=df.index)
    return main5 / turnover.replace(0, np.nan)


# ============================================================
# 因子注册表 + 依赖图
# ============================================================

FACTOR_REGISTRY = {
    # A. 价格动量
    "MA5":              {"compute": compute_ma5,              "depends_on": [],                  "category": "价格动量", "output_type": "连续值",  "default_params": {"period": 5},  "description": "5日简单移动均线"},
    "MA10":             {"compute": compute_ma10,             "depends_on": [],                  "category": "价格动量", "output_type": "连续值",  "default_params": {"period": 10}, "description": "10日简单移动均线"},
    "MA20":             {"compute": compute_ma20,             "depends_on": [],                  "category": "价格动量", "output_type": "连续值",  "default_params": {"period": 20}, "description": "20日简单移动均线"},
    "MA60":             {"compute": compute_ma60,             "depends_on": [],                  "category": "价格动量", "output_type": "连续值",  "default_params": {"period": 60}, "description": "60日简单移动均线"},
    "ROC_5":            {"compute": compute_roc_5,            "depends_on": [],                  "category": "价格动量", "output_type": "百分比",  "default_params": {"period": 5},  "description": "5日变化率"},
    "ROC_20":           {"compute": compute_roc_20,           "depends_on": [],                  "category": "价格动量", "output_type": "百分比",  "default_params": {"period": 20}, "description": "20日变化率"},
    "BIAS_5":           {"compute": compute_bias_5,           "depends_on": ["MA5"],             "category": "价格动量", "output_type": "百分比",  "default_params": {},             "description": "5日乖离率 = (close-MA5)/MA5*100"},
    "CLOSE_POS_60":     {"compute": compute_close_pos_60,     "depends_on": [],                  "category": "价格动量", "output_type": "0~1",     "default_params": {"period": 60}, "description": "当前价在60日区间位置"},

    # B. K线形态
    "KLEN":             {"compute": compute_klen,             "depends_on": [],                  "category": "K线形态", "output_type": "百分比",   "default_params": {},             "description": "K线振幅"},
    "KMID":             {"compute": compute_kmid,             "depends_on": [],                  "category": "K线形态", "output_type": "百分比",   "default_params": {},             "description": "实体涨跌幅"},
    "KUP":              {"compute": compute_kup,              "depends_on": [],                  "category": "K线形态", "output_type": "0~1",      "default_params": {},             "description": "上影线比例"},
    "KLOW":             {"compute": compute_klow,             "depends_on": [],                  "category": "K线形态", "output_type": "0~1",      "default_params": {},             "description": "下影线比例"},
    "DOJI":             {"compute": compute_doji,             "depends_on": [],                  "category": "K线形态", "output_type": "0/1",      "default_params": {"threshold": 0.1}, "description": "十字星识别"},

    # C. 成交量
    "VOL_MA5":          {"compute": compute_vol_ma5,          "depends_on": [],                  "category": "成交量", "output_type": "数值",     "default_params": {"period": 5},  "description": "5日均量"},
    "VOL_MA20":         {"compute": compute_vol_ma20,         "depends_on": [],                  "category": "成交量", "output_type": "数值",     "default_params": {"period": 20}, "description": "20日均量"},
    "VOL_RATIO_5":      {"compute": compute_vol_ratio_5,      "depends_on": ["VOL_MA5"],         "category": "成交量", "output_type": "比例",     "default_params": {},             "description": "5日量比"},
    "VOL_RATIO_20":     {"compute": compute_vol_ratio_20,     "depends_on": ["VOL_MA20"],        "category": "成交量", "output_type": "比例",     "default_params": {},             "description": "20日量比"},
    "VOL_TREND_5_20":   {"compute": compute_vol_trend_5_20,   "depends_on": ["VOL_MA5", "VOL_MA20"], "category": "成交量", "output_type": "比例",  "default_params": {},             "description": "量能趋势 (5日均量/20日均量)"},

    # D. 波动率
    "ATR_14":           {"compute": compute_atr_14,           "depends_on": [],                  "category": "波动率", "output_type": "数值",     "default_params": {"period": 14}, "description": "14日ATR"},
    "STD_20":           {"compute": compute_std_20,           "depends_on": ["MA20"],            "category": "波动率", "output_type": "百分比",   "default_params": {"period": 20}, "description": "20日波动率"},
    "HL_RATIO":         {"compute": compute_hl_ratio,         "depends_on": [],                  "category": "波动率", "output_type": "百分比",   "default_params": {},             "description": "日内波幅比"},
    "MAX_DD_20":        {"compute": compute_max_dd_20,        "depends_on": [],                  "category": "波动率", "output_type": "百分比",   "default_params": {"period": 20}, "description": "20日最大回撤"},

    # E. 技术指标
    "RSI_14":           {"compute": compute_rsi_14,           "depends_on": [],                  "category": "技术指标", "output_type": "0~100",  "default_params": {"period": 14}, "description": "14日RSI"},
    "MACD_DIF":         {"compute": compute_macd_dif,         "depends_on": [],                  "category": "技术指标", "output_type": "数值",   "default_params": {"fast": 12, "slow": 26}, "description": "MACD快线"},
    "MACD_DEA":         {"compute": compute_macd_dea,         "depends_on": ["MACD_DIF"],        "category": "技术指标", "output_type": "数值",   "default_params": {"signal": 9}, "description": "MACD信号线"},
    "KDJ_K":            {"compute": compute_kdj_k,            "depends_on": [],                  "category": "技术指标", "output_type": "0~100",  "default_params": {"n": 9, "m1": 3}, "description": "KDJ的K值"},
    "KDJ_D":            {"compute": compute_kdj_d,            "depends_on": ["KDJ_K"],           "category": "技术指标", "output_type": "0~100",  "default_params": {"m2": 3},    "description": "KDJ的D值"},

    # F. 资金流
    "MAIN_INFLOW_5":        {"compute": compute_main_inflow_5,        "depends_on": [],                       "category": "资金流", "output_type": "数值",   "default_params": {"period": 5}, "description": "5日主力净流入累计", "kline_type_only": "K_DAY"},
    "MAIN_INFLOW_RATIO_5":  {"compute": compute_main_inflow_ratio_5,  "depends_on": ["MAIN_INFLOW_5"],        "category": "资金流", "output_type": "比例",   "default_params": {},            "description": "5日主力资金强度",  "kline_type_only": "K_DAY"},
}


# ============================================================
# 计算调度器（DAG 拓扑排序）
# ============================================================

class FactorScheduler:
    """因子计算调度器

    职责：
    1. 接收一组 factor_ids
    2. 找出所有依赖因子
    3. 拓扑排序，得到计算顺序
    4. 顺序计算并填充到 DataFrame
    """

    def __init__(self):
        self.registry = FACTOR_REGISTRY

    def get_dependencies(self, factor_ids: list) -> list:
        """获取所有需要的因子（含依赖），保持拓扑顺序"""
        needed = set()
        stack = list(factor_ids)
        while stack:
            fid = stack.pop()
            if fid in needed:
                continue
            if fid not in self.registry:
                raise ValueError(f"未知因子: {fid}")
            needed.add(fid)
            for dep in self.registry[fid].get("depends_on", []):
                if dep not in needed:
                    stack.append(dep)
        # 拓扑排序：依赖项排在前面
        ordered = []
        visited = set()
        def visit(fid):
            if fid in visited:
                return
            visited.add(fid)
            for dep in self.registry[fid].get("depends_on", []):
                visit(dep)
            ordered.append(fid)
        for fid in factor_ids:
            visit(fid)
        return ordered

    def compute(self, df: pd.DataFrame, factor_ids: list) -> pd.DataFrame:
        """计算指定因子，结果作为新列追加到 DataFrame

        Args:
            df: 原始 K线 DataFrame
            factor_ids: 要计算的因子 ID 列表

        Returns:
            原始 df 加上因子列的 DataFrame
        """
        if df.empty:
            return df
        ordered = self.get_dependencies(factor_ids)
        result = df.copy()
        for fid in ordered:
            if fid in result.columns:
                continue  # 已存在（如 K线自带字段）
            spec = self.registry[fid]
            result[fid] = spec["compute"](result)
        return result


# ============================================================
# V2 §2.8 L2 基础设施层：批量因子计算
# ============================================================

def compute_batch(
    codes_dict: Dict[str, pd.DataFrame],
    factor_ids: List[str] = None,
    n_workers: int = 4,
) -> Dict[str, Dict[str, "pd.Series"]]:
    """L2 基础设施层：N 只股票并行算因子

    性能目标：N=50 时 < 8s（ThreadPoolExecutor）

    Args:
        codes_dict: Dict[code, DataFrame]
        factor_ids: 要计算的因子列表，None 表示全部
        n_workers: 并行 worker 数

    Returns:
        Dict[code, Dict[factor_id, pd.Series(time_key -> value)]]
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    if not codes_dict:
        return {}

    scheduler = FactorScheduler()
    target_factors = factor_ids or list(scheduler.registry.keys())

    def _compute_one(code_df):
        code, df = code_df
        if df is None or df.empty:
            return code, {}
        try:
            factor_df = scheduler.compute(df, target_factors)
            return code, {
                fid: factor_df[fid] for fid in target_factors
                if fid in factor_df.columns
            }
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"compute_batch {code} error: {e}")
            return code, {}

    result: Dict[str, Dict[str, pd.Series]] = {}
    with ThreadPoolExecutor(max_workers=max(1, n_workers)) as executor:
        futures = {
            executor.submit(_compute_one, (code, df)): code
            for code, df in codes_dict.items()
        }
        for fut in as_completed(futures):
            try:
                code, factors = fut.result()
                result[code] = factors
            except Exception as e:
                code = futures[fut]
                result[code] = {}
                import logging
                logging.getLogger(__name__).warning(f"compute_batch {code} future error: {e}")

    return result


# ============================================================
# 工具函数
# ============================================================

def hash_params(params: dict) -> str:
    """参数 hash（用于缓存和订阅去重）"""
    if not params:
        return ""
    canonical = json.dumps(params, sort_keys=True, ensure_ascii=False)
    return hashlib.md5(canonical.encode()).hexdigest()[:12]


def get_factor_spec(factor_id: str) -> Optional[dict]:
    """获取因子元信息"""
    return FACTOR_REGISTRY.get(factor_id)


def list_factors() -> list:
    """列出所有因子（供 API）"""
    result = []
    for fid, spec in FACTOR_REGISTRY.items():
        result.append({
            "factor_id": fid,
            "name": fid,
            "display_name": fid,
            "category": spec["category"],
            "output_type": spec["output_type"],
            "description": spec["description"],
            "depends_on": spec["depends_on"],
            "default_params": spec["default_params"],
            "kline_type_only": spec.get("kline_type_only"),
        })
    return result
