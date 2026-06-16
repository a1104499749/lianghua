"""
回测上下文 - 交易成本组合器（v2.6 DDD domains/backtest/transaction_cost.py）

BE-01 (P0): 滑点 + 手续费统一门面
- 单一入口提供完整的"价格 → 实际成本"换算
- 组合 SlippageCalculator + CommissionCalculator
- BacktestEngine 只需依赖此模块
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

from .slippage import (
    SlippageCalculator,
    SlippageConfig,
    SlippageModel,
    make_default_slippage,
)
from .commission import (
    CommissionCalculator,
    CommissionConfig,
    CommissionModel,
    make_default_commission,
)


@dataclass
class TradeCostBreakdown:
    """单笔交易完整成本明细（含滑点 + 手续费）"""
    side: str
    raw_price: float
    executed_price: float
    shares: int
    turnover: float
    commission: float
    stamp_tax: float
    transfer_fee: float
    slippage: float
    total_fee: float
    net_cash_flow: float  # 正=收入，负=支出

    def as_dict(self) -> dict:
        return {
            "side": self.side,
            "raw_price": round(self.raw_price, 4),
            "executed_price": round(self.executed_price, 4),
            "shares": self.shares,
            "turnover": round(self.turnover, 2),
            "commission": round(self.commission, 2),
            "stamp_tax": round(self.stamp_tax, 2),
            "transfer_fee": round(self.transfer_fee, 2),
            "slippage": round(self.slippage, 2),
            "total_fee": round(self.total_fee, 2),
            "net_cash_flow": round(self.net_cash_flow, 2),
        }


class TransactionCostModel:
    """交易成本组合模型（DDD 门面）

    统一封装：
    1. 滑点计算（影响实际成交价）
    2. 手续费计算（佣金 + 印花税 + 过户费）
    3. 净现金流计算（买入支出 / 卖出收入）
    """

    def __init__(
        self,
        slippage: Optional[SlippageCalculator] = None,
        commission: Optional[CommissionCalculator] = None,
    ):
        self.slippage = slippage or make_default_slippage()
        self.commission = commission or make_default_commission()

    def calc_trade(
        self,
        price: float,
        shares: int,
        side: str,
        is_shanghai: bool = True,
        df: Optional[pd.DataFrame] = None,
        idx: int = 0,
        volume: float = 0.0,
    ) -> TradeCostBreakdown:
        """计算单笔交易完整成本

        Args:
            price: 信号价
            shares: 计划成交股数
            side: "buy" / "sell"
            is_shanghai: 是否沪市
            df: K 线上下文（波动率滑点需要）
            idx: K 线索引
            volume: 计划成交量（成交量滑点需要）
        """
        side_lower = side.lower()

        # 1. 应用滑点 → 实际成交价
        executed_price = self.slippage.apply_to_price(
            price, side_lower, df, idx, volume
        )
        slippage_amount = abs(executed_price - price) * shares

        # 2. 计算手续费
        commission_bd = self.commission.calc(
            executed_price, shares, side_lower, is_shanghai
        )

        total_fee = commission_bd.total_fee + slippage_amount

        # 3. 净现金流
        if side_lower == "buy":
            net_cash_flow = -(commission_bd.turnover + total_fee)
        else:
            net_cash_flow = commission_bd.turnover - total_fee

        return TradeCostBreakdown(
            side=side_lower,
            raw_price=price,
            executed_price=executed_price,
            shares=shares,
            turnover=commission_bd.turnover,
            commission=commission_bd.commission,
            stamp_tax=commission_bd.stamp_tax,
            transfer_fee=commission_bd.transfer_fee,
            slippage=round(slippage_amount, 2),
            total_fee=round(total_fee, 2),
            net_cash_flow=round(net_cash_flow, 2),
        )

    @classmethod
    def zero(cls) -> "TransactionCostModel":
        """零成本模型（用于纯策略性能对比）"""
        return cls(
            slippage=SlippageCalculator(SlippageConfig(model=SlippageModel.NONE)),
            commission=CommissionCalculator(CommissionConfig.zero()),
        )

    @classmethod
    def default(cls) -> "TransactionCostModel":
        """默认 A 股成本模型（百分比滑点 + A 股标准手续费）"""
        return cls()


__all__ = [
    "SlippageCalculator",
    "SlippageConfig",
    "SlippageModel",
    "make_default_slippage",
    "CommissionCalculator",
    "CommissionConfig",
    "CommissionModel",
    "make_default_commission",
    "TransactionCostModel",
    "TradeCostBreakdown",
]
