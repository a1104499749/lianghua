"""
回测上下文 - 手续费计算模块（v2.6 DDD domains/backtest/commission.py）

BE-01 (P0): 独立手续费计算模块
- 4 种费率模型：固定金额/按比例/分层/全包
- A 股标准配置：佣金万3（最低5元）+ 印花千1 + 过户费十万1
- 纯净实现，零核心依赖
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class CommissionModel(Enum):
    """手续费模型"""
    SIMPLE = "simple"           # 单一比率
    TIERED = "tiered"           # 分层费率
    A_SHARE_STANDARD = "ashare" # A 股标准（佣金+印花税+过户费）
    FULLY_INCLUSIVE = "full"    # 全包（含规费）


@dataclass(frozen=True)
class CommissionConfig:
    """手续费配置（DDD 纯净版）"""
    model: CommissionModel = CommissionModel.A_SHARE_STANDARD
    rate: float = 0.0003                 # 佣金率（万3）
    min_fee: float = 5.0                 # 最低佣金
    stamp_tax_rate: float = 0.001        # 印花税率（千1，仅卖出）
    transfer_fee_rate: float = 0.00001   # 过户费率（十万1）
    # 分层费率（按成交额分段）
    tier1_threshold: float = 100_000     # 10万以下
    tier1_rate: float = 0.0003
    tier2_threshold: float = 1_000_000   # 100万以下
    tier2_rate: float = 0.0002
    tier3_rate: float = 0.0001           # 100万以上

    @classmethod
    def zero(cls) -> "CommissionConfig":
        """零手续费配置（用于纯策略性能评估）"""
        return cls(
            model=CommissionModel.SIMPLE,
            rate=0.0,
            min_fee=0.0,
            stamp_tax_rate=0.0,
            transfer_fee_rate=0.0,
        )


@dataclass
class CommissionBreakdown:
    """手续费分项明细"""
    turnover: float
    commission: float
    stamp_tax: float
    transfer_fee: float
    total_fee: float

    def as_dict(self) -> dict:
        return {
            "turnover": round(self.turnover, 2),
            "commission": round(self.commission, 2),
            "stamp_tax": round(self.stamp_tax, 2),
            "transfer_fee": round(self.transfer_fee, 2),
            "total_fee": round(self.total_fee, 2),
        }


class CommissionCalculator:
    """手续费计算器（DDD 领域服务）

    设计原则：
    1. 单次调用：calc(turnover, side) -> CommissionBreakdown
    2. 支持 A 股标准 / 自定义模型
    3. 与 MarketRules 完全解耦（独立模块，可单独使用）
    """

    def __init__(self, config: Optional[CommissionConfig] = None):
        self.config = config or CommissionConfig()

    def calc(
        self,
        price: float,
        shares: int,
        side: str,
        is_shanghai: bool = True,
    ) -> CommissionBreakdown:
        """计算单笔交易手续费

        Args:
            price: 成交价
            shares: 成交股数
            side: "buy" / "sell"
            is_shanghai: 是否沪市（仅沪市有过户费）

        Returns:
            CommissionBreakdown 明细
        """
        turnover = price * shares
        side_lower = side.lower()

        if self.config.model == CommissionModel.A_SHARE_STANDARD:
            commission, stamp_tax, transfer_fee = self._a_share(turnover, side_lower, is_shanghai)
        elif self.config.model == CommissionModel.TIERED:
            commission, stamp_tax, transfer_fee = self._tiered(turnover, side_lower)
        elif self.config.model == CommissionModel.FULLY_INCLUSIVE:
            commission = max(turnover * (self.config.rate + 0.00005), self.config.min_fee)
            stamp_tax = 0.0
            transfer_fee = 0.0
        else:  # SIMPLE
            commission = max(turnover * self.config.rate, self.config.min_fee)
            stamp_tax = 0.0
            transfer_fee = 0.0

        # 印花税仅卖出
        if side_lower != "sell":
            stamp_tax = 0.0
        # 过户费仅沪市
        if not is_shanghai:
            transfer_fee = 0.0

        total_fee = commission + stamp_tax + transfer_fee
        return CommissionBreakdown(
            turnover=turnover,
            commission=round(commission, 2),
            stamp_tax=round(stamp_tax, 2),
            transfer_fee=round(transfer_fee, 2),
            total_fee=round(total_fee, 2),
        )

    def _a_share(
        self, turnover: float, side: str, is_shanghai: bool
    ) -> tuple[float, float, float]:
        """A 股标准：佣金万3（最低5）+ 印花千1（仅卖出）+ 过户费十万1（仅沪市）"""
        commission = max(turnover * self.config.rate, self.config.min_fee)
        stamp_tax = turnover * self.config.stamp_tax_rate if side == "sell" else 0.0
        transfer_fee = (
            turnover * self.config.transfer_fee_rate if is_shanghai else 0.0
        )
        return commission, stamp_tax, transfer_fee

    def _tiered(self, turnover: float, side: str) -> tuple[float, float, float]:
        """分层费率：成交额越大，佣金率越低"""
        if turnover <= self.config.tier1_threshold:
            rate = self.config.tier1_rate
        elif turnover <= self.config.tier2_threshold:
            rate = self.config.tier2_rate
        else:
            rate = self.config.tier3_rate
        commission = max(turnover * rate, self.config.min_fee)
        stamp_tax = turnover * self.config.stamp_tax_rate if side == "sell" else 0.0
        return commission, stamp_tax, 0.0

    # ===== 便捷方法（与 MarketRules 接口对齐）=====

    def calc_buy_total(self, price: float, shares: int, is_shanghai: bool = True) -> dict:
        """买入总成本 = 成交额 + 手续费"""
        bd = self.calc(price, shares, "buy", is_shanghai)
        return {
            "turnover": bd.turnover,
            "commission": bd.commission,
            "transfer_fee": bd.transfer_fee,
            "total_cost": round(bd.turnover + bd.total_fee, 2),
        }

    def calc_sell_net(self, price: float, shares: int, is_shanghai: bool = True) -> dict:
        """卖出净收入 = 成交额 - 手续费"""
        bd = self.calc(price, shares, "sell", is_shanghai)
        return {
            "turnover": bd.turnover,
            "commission": bd.commission,
            "stamp_tax": bd.stamp_tax,
            "transfer_fee": bd.transfer_fee,
            "total_fee": bd.total_fee,
            "net_revenue": round(bd.turnover - bd.total_fee, 2),
        }


def make_default_commission() -> CommissionCalculator:
    """创建默认手续费计算器（A 股标准）"""
    return CommissionCalculator(CommissionConfig())
