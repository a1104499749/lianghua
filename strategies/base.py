"""
策略基类 - 所有策略必须继承此类
定义统一接口，支持参数化、回测、信号生成
"""
import logging
from abc import ABC, abstractmethod
from typing import Dict, List, Optional
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


class BaseStrategy(ABC):
    """策略基类"""

    # 子类必须覆盖
    name: str = "base"
    description: str = ""
    version: str = "1.0"

    # 参数定义（用于前端自动生成参数表单）
    param_schema: Dict[str, dict] = {}
    # 示例: {"fast": {"type": "int", "default": 10, "min": 2, "max": 250, "label": "快线周期"}}

    def __init__(self, params: dict = None):
        """
        Args:
            params: 策略参数，未提供则使用 default_params()
        """
        self.params = {**self.default_params(), **(params or {})}
        self._validate_params()

    @abstractmethod
    def default_params(self) -> dict:
        """返回默认参数"""
        return {}

    @abstractmethod
    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        生成交易信号

        Args:
            df: K线数据，至少包含 close, volume 列

        Returns:
            添加了 signal 列的 DataFrame
            signal: 1=买入, -1=卖出, 0=无信号
        """
        pass

    def backtest(
        self,
        df: pd.DataFrame,
        initial_capital: float = 1_000_000,
        commission: float = 0.0003,
        stamp_tax: float = 0.001,
        position_size: float = 0.5,
    ) -> dict:
        """
        运行回测

        Returns:
            {
                "strategy": str,
                "params": dict,
                "total_trades": int,
                "win_trades": int,
                "lose_trades": int,
                "win_rate": float,
                "total_return": float,
                "max_drawdown": float,
                "sharpe_ratio": float,
                "equity_curve": list,
                "trades": list,
                "signals": list,
            }
        """
        df = self.generate_signals(df.copy())
        signals = df[df["signal"] != 0]

        if signals.empty:
            return self._empty_result()

        capital = initial_capital
        position = 0
        entry_price = 0
        trades = []
        equity_curve = []
        max_equity = initial_capital
        max_drawdown = 0.0

        for i in range(len(df)):
            row = df.iloc[i]
            sig = row["signal"]
            price = row["close"]
            time_val = str(row.get("time_key", row.get("time", "")))

            if sig > 0 and position == 0:
                # 买入
                buy_amount = capital * position_size
                shares = int(buy_amount / (price * 100)) * 100
                if shares > 0:
                    cost = shares * price * (1 + commission)
                    capital -= cost
                    position = shares
                    entry_price = price

            elif sig < 0 and position > 0:
                # 卖出
                revenue = position * price * (1 - commission - stamp_tax)
                pnl = revenue - position * entry_price
                capital += revenue
                trades.append({
                    "entry_price": entry_price,
                    "exit_price": price,
                    "shares": position,
                    "pnl": pnl,
                    "return_pct": (price - entry_price) / entry_price,
                    "win": pnl > 0,
                    "exit_time": time_val,
                })
                position = 0
                entry_price = 0

            # 记录权益
            equity = capital + position * price
            equity_curve.append({"time": time_val, "equity": equity})
            max_equity = max(max_equity, equity)
            dd = (max_equity - equity) / max_equity if max_equity > 0 else 0
            max_drawdown = max(max_drawdown, dd)

        # 统计
        win_trades = sum(1 for t in trades if t["win"])
        lose_trades = len(trades) - win_trades
        final_equity = capital + (position * df["close"].iloc[-1] if position > 0 else 0)
        total_return = (final_equity - initial_capital) / initial_capital

        # 夏普比率
        returns = np.array([t["return_pct"] for t in trades], dtype=np.float64)
        if len(returns) >= 2:
            sharpe = (total_return - 0.03) / (np.std(returns, ddof=1) + 1e-10)
        else:
            sharpe = total_return - 0.03

        return {
            "strategy": self.name,
            "params": self.params,
            "total_trades": len(trades),
            "win_trades": win_trades,
            "lose_trades": lose_trades,
            "win_rate": win_trades / len(trades) if trades else 0,
            "total_return": total_return,
            "max_drawdown": max_drawdown,
            "sharpe_ratio": sharpe,
            "final_equity": final_equity,
            "equity_curve": equity_curve,
            "trades": trades,
        }

    def describe(self) -> dict:
        """返回策略描述（用于前端展示）"""
        return {
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "params": self.params,
            "param_schema": self.param_schema,
        }

    def _validate_params(self):
        """校验参数范围"""
        for key, schema in self.param_schema.items():
            if key not in self.params:
                continue
            val = self.params[key]
            if "min" in schema and val < schema["min"]:
                logger.warning(f"参数 {key}={val} 小于最小值 {schema['min']}，已修正")
                self.params[key] = schema["min"]
            if "max" in schema and val > schema["max"]:
                logger.warning(f"参数 {key}={val} 大于最大值 {schema['max']}，已修正")
                self.params[key] = schema["max"]

    @staticmethod
    def _empty_result() -> dict:
        return {
            "strategy": "",
            "params": {},
            "total_trades": 0,
            "win_trades": 0,
            "lose_trades": 0,
            "win_rate": 0,
            "total_return": 0,
            "max_drawdown": 0,
            "sharpe_ratio": 0,
            "final_equity": 0,
            "equity_curve": [],
            "trades": [],
        }
