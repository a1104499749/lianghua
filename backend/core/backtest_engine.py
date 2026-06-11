"""
回测引擎
- 通用回测框架
- 多策略支持
- 结果统计
"""
import numpy as np
import pandas as pd
from typing import List, Optional
from datetime import datetime
import json

from strategies.ma_strategy import backtest_ma_strategy, multi_period_ma_backtest
from detectors.anomaly_detector import AnomalyDetector


class BacktestEngine:
    """通用回测引擎"""

    def __init__(self, initial_capital: float = 1_000_000):
        self.initial_capital = initial_capital

    def run_ma_backtest(
        self,
        df: pd.DataFrame,
        fast_period: int = 10,
        slow_period: int = 30,
        ma_type: str = "EMA",
        code: str = "",
        kline_type: str = "K_DAY"
    ) -> dict:
        """运行单个均线策略回测"""
        result = backtest_ma_strategy(
            df, fast_period, slow_period, ma_type,
            initial_capital=self.initial_capital
        )
        result['code'] = code
        result['kline_type'] = kline_type
        result['strategy'] = f"MA_CROSS_{ma_type}{fast_period}_{slow_period}"
        return result

    def run_multi_config_backtest(
        self,
        df: pd.DataFrame,
        ma_configs: list = None,
        ma_type: str = "EMA",
        code: str = "",
        kline_type: str = "K_DAY"
    ) -> List[dict]:
        """运行多参数均线回测"""
        results = multi_period_ma_backtest(df, ma_configs, ma_type)
        for r in results:
            r['code'] = code
            r['kline_type'] = kline_type
            r['strategy'] = f"MA_CROSS_{ma_type}{r['params']['fast']}_{r['params']['slow']}"
        return results

    def run_volume_backtest(
        self,
        df: pd.DataFrame,
        volume_multiplier: float = 2.0,
        hold_days: int = 3,
        code: str = "",
        kline_type: str = "K_DAY"
    ) -> dict:
        """
        成交量异常回测策略

        逻辑: 成交量超过均量N倍 → 买入
              持有N天后卖出
        """
        if df.empty or 'volume' not in df.columns:
            return {"total_trades": 0, "win_trades": 0, "win_rate": 0}

        df = df.copy()
        df['vol_ma'] = df['volume'].rolling(window=20, min_periods=1).mean()
        df['vol_ratio'] = df['volume'] / df['vol_ma']

        capital = self.initial_capital
        position = 0
        entry_price = 0
        entry_idx = 0
        trades = []

        for i in range(len(df)):
            vol_ratio = df['vol_ratio'].iloc[i]
            if pd.isna(vol_ratio):
                continue

            if position == 0 and vol_ratio >= volume_multiplier:
                # 买入
                price = df['close'].iloc[i]
                shares = int(capital * 0.5 / (price * 100)) * 100
                if shares > 0:
                    capital -= shares * price * 1.0003
                    position = shares
                    entry_price = price
                    entry_idx = i

            elif position > 0 and (i - entry_idx) >= hold_days:
                # 卖出
                price = df['close'].iloc[i]
                pnl = position * (price - entry_price) - position * price * 0.0013
                capital += position * price * 0.9987
                trades.append({
                    "entry_idx": entry_idx,
                    "exit_idx": i,
                    "entry_price": entry_price,
                    "exit_price": price,
                    "pnl": pnl,
                    "win": pnl > 0,
                    "vol_ratio": df['vol_ratio'].iloc[entry_idx],
                })
                position = 0

        win_trades = sum(1 for t in trades if t['win'])
        final_equity = capital + (position * df['close'].iloc[-1] if position > 0 else 0)

        return {
            "strategy": "VOLUME_ANOMALY",
            "code": code,
            "kline_type": kline_type,
            "total_trades": len(trades),
            "win_trades": win_trades,
            "lose_trades": len(trades) - win_trades,
            "win_rate": win_trades / len(trades) if trades else 0,
            "total_return": (final_equity - self.initial_capital) / self.initial_capital,
            "trades": trades,
            "params": {"volume_multiplier": volume_multiplier, "hold_days": hold_days}
        }

    def run_capital_flow_backtest(
        self,
        kline_df: pd.DataFrame,
        capital_df: pd.DataFrame,
        threshold: float = 5e7,
        hold_days: int = 3,
        code: str = "",
        kline_type: str = "K_DAY"
    ) -> dict:
        """
        资金流异常回测策略

        逻辑: 主力资金大幅净流入 → 买入
              持有N天后卖出
        """
        if kline_df.empty or capital_df.empty:
            return {"total_trades": 0, "win_trades": 0, "win_rate": 0}

        # 合并资金流和K线数据
        capital_df = capital_df.copy()
        capital_df['time_key'] = capital_df['capital_flow_item_time'].astype(str).str[:10]
        kline_df = kline_df.copy()
        kline_df['time_key'] = kline_df['time_key'].astype(str).str[:10]

        merged = pd.merge(kline_df, capital_df[['time_key', 'in_flow', 'main_in_flow']],
                          on='time_key', how='left', suffixes=('', '_cap'))

        capital = self.initial_capital
        position = 0
        entry_price = 0
        entry_idx = 0
        trades = []

        for i in range(len(merged)):
            main_flow = merged.iloc[i].get('main_in_flow', 0)
            if pd.isna(main_flow):
                continue

            if position == 0 and main_flow >= threshold:
                price = merged['close'].iloc[i]
                shares = int(capital * 0.5 / (price * 100)) * 100
                if shares > 0:
                    capital -= shares * price * 1.0003
                    position = shares
                    entry_price = price
                    entry_idx = i

            elif position > 0 and (i - entry_idx) >= hold_days:
                price = merged['close'].iloc[i]
                pnl = position * (price - entry_price) - position * price * 0.0013
                capital += position * price * 0.9987
                trades.append({
                    "entry_idx": entry_idx,
                    "exit_idx": i,
                    "entry_price": entry_price,
                    "exit_price": price,
                    "pnl": pnl,
                    "win": pnl > 0,
                    "main_flow": float(main_flow),
                })
                position = 0

        win_trades = sum(1 for t in trades if t['win'])
        final_equity = capital + (position * merged['close'].iloc[-1] if position > 0 else 0)

        return {
            "strategy": "CAPITAL_FLOW",
            "code": code,
            "kline_type": kline_type,
            "total_trades": len(trades),
            "win_trades": win_trades,
            "lose_trades": len(trades) - win_trades,
            "win_rate": win_trades / len(trades) if trades else 0,
            "total_return": (final_equity - self.initial_capital) / self.initial_capital,
            "trades": trades,
            "params": {"threshold": threshold, "hold_days": hold_days}
        }

    def compare_strategies(self, results: List[dict]) -> pd.DataFrame:
        """比较多个策略的回测结果"""
        comparison = []
        for r in results:
            comparison.append({
                "策略": r.get('strategy', ''),
                "股票": r.get('code', ''),
                "周期": r.get('kline_type', ''),
                "总交易": r.get('total_trades', 0),
                "盈利交易": r.get('win_trades', 0),
                "胜率": f"{r.get('win_rate', 0)*100:.1f}%",
                "总收益": f"{r.get('total_return', 0)*100:.2f}%",
                "最大回撤": f"{r.get('max_drawdown', 0)*100:.2f}%",
            })
        return pd.DataFrame(comparison)
