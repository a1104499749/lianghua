"""
回撤控制模块
实现最大回撤限制、连续亏损暂停、冷却期等机制
"""

import pandas as pd
import numpy as np
from typing import Optional, Dict
from dataclasses import dataclass


@dataclass
class DrawdownState:
    """回撤状态"""
    peak_value: float = 0.0
    current_value: float = 0.0
    max_drawdown: float = 0.0
    current_drawdown: float = 0.0
    consecutive_losses: int = 0
    is_cooling_down: bool = False
    cooldown_end_date: Optional[pd.Timestamp] = None
    trade_count: int = 0
    win_count: int = 0
    loss_count: int = 0


class DrawdownController:
    """回撤控制器"""

    def __init__(self, max_drawdown_pct: float = 0.15,
                 consecutive_loss_limit: int = 3,
                 cooldown_days: int = 5,
                 daily_drawdown_limit: float = 0.05):
        """
        Args:
            max_drawdown_pct: 最大回撤限制，如0.15表示15%
            consecutive_loss_limit: 连续亏损次数限制
            cooldown_days: 冷却期天数
            daily_drawdown_limit: 单日回撤限制
        """
        self.max_drawdown_pct = max_drawdown_pct
        self.consecutive_loss_limit = consecutive_loss_limit
        self.cooldown_days = cooldown_days
        self.daily_drawdown_limit = daily_drawdown_limit

        # 状态
        self.state = DrawdownState()
        self.daily_start_value: Optional[float] = None
        self.last_date: Optional[pd.Timestamp] = None

        # 历史记录
        self.drawdown_history = []

    def update(self, portfolio_value: float, current_date: pd.Timestamp):
        """
        更新投资组合状态

        Args:
            portfolio_value: 当前组合价值
            current_date: 当前日期
        """
        # 更新每日起始值
        if self.last_date is None or current_date.date() != self.last_date.date():
            self.daily_start_value = portfolio_value
            self.last_date = current_date

        # 更新峰值
        if portfolio_value > self.state.peak_value:
            self.state.peak_value = portfolio_value

        # 更新当前值
        self.state.current_value = portfolio_value

        # 计算回撤
        if self.state.peak_value > 0:
            self.state.current_drawdown = (
                self.state.peak_value - portfolio_value
            ) / self.state.peak_value

            # 更新最大回撤
            self.state.max_drawdown = max(
                self.state.max_drawdown,
                self.state.current_drawdown
            )

        # 记录历史
        self.drawdown_history.append({
            'date': current_date,
            'value': portfolio_value,
            'drawdown': self.state.current_drawdown
        })

        # 检查冷却期结束
        if self.state.is_cooling_down and self.state.cooldown_end_date:
            if current_date >= self.state.cooldown_end_date:
                self.state.is_cooling_down = False
                self.state.cooldown_end_date = None

    def on_trade_closed(self, pnl: float, current_date: pd.Timestamp):
        """
        交易关闭回调

        Args:
            pnl: 盈亏金额
            current_date: 当前日期
        """
        self.state.trade_count += 1

        if pnl >= 0:
            self.state.win_count += 1
            self.state.consecutive_losses = 0
        else:
            self.state.loss_count += 1
            self.state.consecutive_losses += 1

            # 检查连续亏损
            if self.state.consecutive_losses >= self.consecutive_loss_limit:
                self._trigger_cooldown(current_date)

    def _trigger_cooldown(self, current_date: pd.Timestamp):
        """触发冷却期"""
        self.state.is_cooling_down = True
        self.state.cooldown_end_date = current_date + pd.Timedelta(days=self.cooldown_days)

    def allow_new_entry(self) -> bool:
        """
        是否允许新开仓

        Returns:
            是否允许
        """
        # 检查冷却期
        if self.state.is_cooling_down:
            return False

        # 检查最大回撤
        if self.state.current_drawdown >= self.max_drawdown_pct:
            return False

        return True

    def check_daily_drawdown(self, current_value: float) -> bool:
        """
        检查单日回撤

        Args:
            current_value: 当前价值

        Returns:
            是否触发单日回撤限制
        """
        if self.daily_start_value is None or self.daily_start_value == 0:
            return False

        daily_drawdown = (self.daily_start_value - current_value) / self.daily_start_value

        return daily_drawdown >= self.daily_drawdown_limit

    def get_position_scale(self) -> float:
        """
        根据回撤情况获取仓位缩放系数

        Returns:
            仓位缩放系数 (0.0 - 1.0)
        """
        if self.state.current_drawdown < 0.05:
            return 1.0
        elif self.state.current_drawdown < 0.10:
            return 0.8
        elif self.state.current_drawdown < 0.15:
            return 0.5
        else:
            return 0.2

    def get_status(self) -> Dict:
        """
        获取回撤控制状态

        Returns:
            状态字典
        """
        return {
            'peak_value': self.state.peak_value,
            'current_value': self.state.current_value,
            'max_drawdown': self.state.max_drawdown,
            'current_drawdown': self.state.current_drawdown,
            'consecutive_losses': self.state.consecutive_losses,
            'is_cooling_down': self.state.is_cooling_down,
            'cooldown_end': self.state.cooldown_end_date,
            'trade_count': self.state.trade_count,
            'win_rate': self.state.win_count / self.state.trade_count if self.state.trade_count > 0 else 0,
            'position_scale': self.get_position_scale()
        }

    def get_drawdown_series(self) -> pd.DataFrame:
        """
        获取回撤历史序列

        Returns:
            DataFrame with date, value, drawdown columns
        """
        if not self.drawdown_history:
            return pd.DataFrame()

        return pd.DataFrame(self.drawdown_history)

    def reset(self):
        """重置状态"""
        self.state = DrawdownState()
        self.daily_start_value = None
        self.last_date = None
        self.drawdown_history.clear()
