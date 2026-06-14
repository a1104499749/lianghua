"""
均线策略模块
- SMA/EMA 均线计算（向后兼容）
- 金叉/死叉信号
- 多周期联合分析
- MACrossStrategy 策略类（可插拔）

v1.1 改造：消费 factors.factor_lib 计算的因子值（可选）
"""
import numpy as np
import pandas as pd
from typing import List, Tuple, Optional
from datetime import datetime

from strategies.base import BaseStrategy


def calc_sma(series: pd.Series, period: int) -> pd.Series:
    """计算简单移动平均线"""
    return series.rolling(window=period, min_periods=1).mean()


def calc_ema(series: pd.Series, period: int) -> pd.Series:
    """计算指数移动平均线"""
    return series.ewm(span=period, adjust=False).mean()


def add_ma_columns(df: pd.DataFrame, periods: List[int] = None, ma_type: str = "EMA") -> pd.DataFrame:
    """
    为 DataFrame 添加均线列

    Args:
        df: 包含 close 列的 DataFrame
        periods: 均线周期列表，如 [10, 20, 30, 60]
        ma_type: "EMA" 或 "SMA"

    Returns:
        添加了均线列的 DataFrame
    """
    if periods is None:
        periods = [5, 10, 20, 30, 60, 120, 250]

    calc_fn = calc_ema if ma_type == "EMA" else calc_sma

    for p in periods:
        col_name = f"{ma_type.lower()}{p}"
        df[col_name] = calc_fn(df['close'], p)

    return df


def detect_ma_cross(
    df: pd.DataFrame,
    fast_period: int = 10,
    slow_period: int = 30,
    ma_type: str = "EMA"
) -> pd.DataFrame:
    """
    检测均线金叉/死叉

    若 df 已包含 MA{fast_period} / MA{slow_period} 因子列（来自 factor_lib），则直接消费；
    否则按 ma_type 自算。

    Args:
        df: 包含 close 列的 DataFrame
        fast_period: 快线周期
        slow_period: 慢线周期
        ma_type: "EMA" 或 "SMA"

    Returns:
        增加了 signal 列的 DataFrame (1=金叉买入, -1=死叉卖出, 0=无信号)
    """
    fast_col = f"MA{fast_period}"
    slow_col = f"MA{slow_period}"

    df = df.copy()
    # 优先消费 factor_lib 的因子值
    if fast_col in df.columns and slow_col in df.columns:
        df['fast_ma'] = df[fast_col].astype(float)
        df['slow_ma'] = df[slow_col].astype(float)
    else:
        calc_fn = calc_ema if ma_type == "EMA" else calc_sma
        df['fast_ma'] = calc_fn(df['close'], fast_period)
        df['slow_ma'] = calc_fn(df['close'], slow_period)

    # 判断金叉死叉
    df['fast_above'] = (df['fast_ma'] > df['slow_ma']).astype(int)
    df['cross'] = df['fast_above'].diff()

    # cross=1 金叉, cross=-1 死叉
    df['signal'] = 0
    df.loc[df['cross'] == 1, 'signal'] = 1   # 金叉买入
    df.loc[df['cross'] == -1, 'signal'] = -1  # 死叉卖出

    return df


def detect_multi_ma_alignment(
    df: pd.DataFrame,
    periods: List[int] = None,
    ma_type: str = "EMA"
) -> pd.DataFrame:
    """
    检测多头排列/空头排列

    多头排列: MA5 > MA10 > MA20 > MA30 > MA60 (看涨)
    空头排列: MA5 < MA10 < MA20 < MA30 < MA60 (看跌)

    Returns:
        增加了 alignment 列的 DataFrame (1=多头, -1=空头, 0=无序)
    """
    if periods is None:
        periods = [5, 10, 20, 30, 60]

    df = add_ma_columns(df.copy(), periods, ma_type)

    # 检查是否多头排列
    ma_cols = [f"{ma_type.lower()}{p}" for p in periods]
    df['alignment'] = 0

    for i in range(len(df)):
        vals = [df[col].iloc[i] for col in ma_cols]
        if all(vals[j] >= vals[j+1] for j in range(len(vals)-1)):
            df.iloc[i, df.columns.get_loc('alignment')] = 1   # 多头排列
        elif all(vals[j] <= vals[j+1] for j in range(len(vals)-1)):
            df.iloc[i, df.columns.get_loc('alignment')] = -1  # 空头排列

    return df


def generate_ma_signals(
    df: pd.DataFrame,
    fast_period: int = 10,
    slow_period: int = 30,
    ma_type: str = "EMA",
    require_volume_confirm: bool = True,
    volume_ratio: float = 1.5
) -> List[dict]:
    """
    生成均线策略交易信号

    Args:
        df: K线数据
        fast_period: 快线周期
        slow_period: 慢线周期
        ma_type: 均线类型
        require_volume_confirm: 是否要求成交量确认
        volume_ratio: 成交量确认倍数

    Returns:
        信号列表 [{time, signal, price, reason}]
    """
    df = detect_ma_cross(df, fast_period, slow_period, ma_type)
    signals = []

    # 计算均量
    df['vol_ma20'] = df['volume'].rolling(window=20, min_periods=1).mean()

    for i in range(1, len(df)):
        signal = df['signal'].iloc[i]
        if signal == 0:
            continue

        time_val = df.iloc[i].get('time_key', df.iloc[i].get('time', ''))
        price = df['close'].iloc[i]
        volume = df['volume'].iloc[i]
        # 优先消费 factor_lib 的 VOL_MA20 因子，否则自算
        if 'VOL_MA20' in df.columns:
            vol_ma = df['VOL_MA20'].iloc[i]
        else:
            vol_ma = df['vol_ma20'].iloc[i]

        reason_parts = []

        if signal == 1:
            reason_parts.append(f"{ma_type}{fast_period}上穿{ma_type}{slow_period}(金叉)")
        else:
            reason_parts.append(f"{ma_type}{fast_period}下穿{ma_type}{slow_period}(死叉)")

        # 成交量确认
        vol_confirmed = volume > vol_ma * volume_ratio if vol_ma > 0 else False
        if require_volume_confirm and vol_confirmed:
            reason_parts.append(f"放量确认(量比{volume/vol_ma:.1f})")
        elif require_volume_confirm and not vol_confirmed:
            reason_parts.append("缩量(信号弱)")
            signal = signal * 0.5  # 降低信号强度

        signals.append({
            "time": str(time_val),
            "signal": signal,
            "price": price,
            "volume": volume,
            "volume_ratio": volume / vol_ma if vol_ma > 0 else 0,
            "reason": " | ".join(reason_parts),
            "fast_ma": df['fast_ma'].iloc[i],
            "slow_ma": df['slow_ma'].iloc[i],
        })

    return signals


def backtest_ma_strategy(
    df: pd.DataFrame,
    fast_period: int = 10,
    slow_period: int = 30,
    ma_type: str = "EMA",
    initial_capital: float = 1_000_000,
    commission: float = 0.0003,
    stamp_tax: float = 0.001,
    position_size: float = 0.5
) -> dict:
    """
    均线策略回测

    Args:
        df: K线数据 (需含 close, volume 列)
        fast_period: 快线周期
        slow_period: 慢线周期
        ma_type: 均线类型
        initial_capital: 初始资金
        commission: 佣金费率
        stamp_tax: 印花税率（卖出）
        position_size: 单次仓位比例

    Returns:
        回测结果字典
    """
    signals = generate_ma_signals(df, fast_period, slow_period, ma_type, require_volume_confirm=False)

    if not signals:
        return {
            "total_trades": 0, "win_trades": 0, "lose_trades": 0,
            "win_rate": 0, "total_return": 0, "max_drawdown": 0,
            "signals": [], "equity_curve": [], "trades": []
        }

    # 模拟交易
    capital = initial_capital
    position = 0  # 持仓数量
    entry_price = 0
    trades = []
    equity_curve = []
    max_equity = initial_capital
    max_drawdown = 0

    for sig in signals:
        price = sig['price']
        signal = sig['signal']

        if signal > 0 and position == 0:
            # 买入
            buy_amount = capital * position_size
            shares = int(buy_amount / (price * 100)) * 100  # 整手买入
            if shares > 0:
                cost = shares * price * (1 + commission)
                capital -= cost
                position = shares
                entry_price = price

        elif signal < 0 and position > 0:
            # 卖出
            revenue = position * price * (1 - commission - stamp_tax)
            pnl = revenue - position * entry_price
            capital += revenue

            trades.append({
                "entry_time": "",  # 简化
                "exit_time": sig['time'],
                "entry_price": entry_price,
                "exit_price": price,
                "shares": position,
                "pnl": pnl,
                "return_pct": (price - entry_price) / entry_price,
                "win": pnl > 0
            })

            position = 0
            entry_price = 0

        # 计算权益
        equity = capital + position * price
        equity_curve.append({"time": sig['time'], "equity": equity})
        max_equity = max(max_equity, equity)
        drawdown = (max_equity - equity) / max_equity
        max_drawdown = max(max_drawdown, drawdown)

    # 统计
    win_trades = sum(1 for t in trades if t['win'])
    lose_trades = len(trades) - win_trades
    final_equity = capital + position * signals[-1]['price'] if position > 0 else capital

    return {
        "total_trades": len(trades),
        "win_trades": win_trades,
        "lose_trades": lose_trades,
        "win_rate": win_trades / len(trades) if trades else 0,
        "total_return": (final_equity - initial_capital) / initial_capital,
        "max_drawdown": max_drawdown,
        "signals": signals,
        "equity_curve": equity_curve,
        "trades": trades,
        "final_equity": final_equity,
        "params": {
            "fast_period": fast_period,
            "slow_period": slow_period,
            "ma_type": ma_type,
        }
    }


def multi_period_ma_backtest(
    df: pd.DataFrame,
    ma_configs: List[Tuple[int, int]] = None,
    ma_type: str = "EMA"
) -> List[dict]:
    """
    多参数均线回测

    Args:
        df: K线数据
        ma_configs: [(fast, slow), ...] 参数组合
        ma_type: 均线类型

    Returns:
        各参数组合的回测结果列表
    """
    if ma_configs is None:
        ma_configs = [
            (5, 10), (5, 20), (5, 30), (5, 60),
            (10, 20), (10, 30), (10, 60),
            (20, 30), (20, 60), (20, 120),
            (30, 60), (30, 120), (30, 250),
            (60, 120), (60, 250),
        ]

    results = []
    for fast, slow in ma_configs:
        result = backtest_ma_strategy(df, fast, slow, ma_type)
        result['params'] = {"fast": fast, "slow": slow, "ma_type": ma_type}
        results.append(result)

    return results


# ===== 策略类封装（可插拔） =====

class MACrossStrategy(BaseStrategy):
    """均线交叉策略 - 金叉买入，死叉卖出"""

    name = "ma_cross"
    description = "均线交叉策略：快线上穿慢线买入，下穿卖出"
    version = "2.0"

    param_schema = {
        "fast": {"type": "int", "default": 10, "min": 2, "max": 250, "label": "快线周期"},
        "slow": {"type": "int", "default": 30, "min": 5, "max": 250, "label": "慢线周期"},
        "ma_type": {"type": "select", "default": "EMA", "options": ["EMA", "SMA"], "label": "均线类型"},
        "volume_confirm": {"type": "bool", "default": True, "label": "要求成交量确认"},
        "volume_ratio": {"type": "float", "default": 1.5, "min": 1.0, "max": 5.0, "label": "量比阈值"},
    }

    def default_params(self) -> dict:
        return {
            "fast": 10,
            "slow": 30,
            "ma_type": "EMA",
            "volume_confirm": True,
            "volume_ratio": 1.5,
        }

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """生成均线交叉信号"""
        fast = self.params["fast"]
        slow = self.params["slow"]
        ma_type = self.params["ma_type"]

        calc_fn = calc_ema if ma_type == "EMA" else calc_sma

        df = df.copy()
        df["fast_ma"] = calc_fn(df["close"], fast)
        df["slow_ma"] = calc_fn(df["close"], slow)

        # 金叉/死叉检测
        df["fast_above"] = (df["fast_ma"] > df["slow_ma"]).astype(int)
        df["cross"] = df["fast_above"].diff()

        df["signal"] = 0
        df.loc[df["cross"] == 1, "signal"] = 1   # 金叉
        df.loc[df["cross"] == -1, "signal"] = -1  # 死叉

        # 成交量确认（可选）
        if self.params.get("volume_confirm", False):
            vol_ma = df["volume"].rolling(20, min_periods=1).mean()
            vol_ratio = self.params.get("volume_ratio", 1.5)
            # 信号但量不足 → 降低信号强度（保留信号，但标记弱信号）
            df["vol_confirmed"] = df["volume"] > vol_ma * vol_ratio
            # 不删除信号，只在回测时可用于过滤

        return df


class VolumeBreakoutStrategy(BaseStrategy):
    """成交量突破策略 - 放量买入，持有N天卖出"""

    name = "volume_breakout"
    description = "成交量突破策略：成交量超过均量N倍时买入，持有固定天数后卖出"
    version = "1.0"

    param_schema = {
        "vol_multiplier": {"type": "float", "default": 2.0, "min": 1.0, "max": 10.0, "label": "量比阈值"},
        "hold_days": {"type": "int", "default": 3, "min": 1, "max": 30, "label": "持有天数"},
        "vol_ma_period": {"type": "int", "default": 20, "min": 5, "max": 60, "label": "均量周期"},
    }

    def default_params(self) -> dict:
        return {
            "vol_multiplier": 2.0,
            "hold_days": 3,
            "vol_ma_period": 20,
        }

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """生成成交量突破信号"""
        df = df.copy()
        vol_period = self.params["vol_ma_period"]
        vol_mult = self.params["vol_multiplier"]
        hold = self.params["hold_days"]

        df["vol_ma"] = df["volume"].rolling(window=vol_period, min_periods=1).mean()
        df["vol_ratio"] = df["volume"] / df["vol_ma"]

        df["signal"] = 0
        holding_until = -1

        for i in range(len(df)):
            if i <= holding_until:
                continue  # 还在持有期

            if df["vol_ratio"].iloc[i] >= vol_mult:
                df.iloc[i, df.columns.get_loc("signal")] = 1  # 买入
                holding_until = i + hold

            # 持有到期 → 卖出
            if holding_until == i:
                df.iloc[i, df.columns.get_loc("signal")] = -1

        return df


# 自动注册到策略注册中心
try:
    from strategies.registry import registry
    registry.register(MACrossStrategy)
    registry.register(VolumeBreakoutStrategy)
except ImportError:
    pass  # 独立使用时不注册
