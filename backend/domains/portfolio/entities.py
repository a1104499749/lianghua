"""
portfolio 边界上下文（DDD v2.7）

模拟交易（撮合引擎）相关领域实体。

- Order: 订单聚合根
- Position: 持仓
- Cash: 资金账户
- Trade: 成交记录

v2 plan §2.3 ADR-004 明确 portfolio 为独立业务上下文。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, List, Dict, Any


# ===== 订单/方向枚举 =====

class OrderSide(str, Enum):
    """订单方向"""
    BUY = "buy"
    SELL = "sell"


class OrderType(str, Enum):
    """订单类型"""
    MARKET = "market"      # 市价单（按当前价立即成交）
    LIMIT = "limit"        # 限价单（达到指定价才成交）


class OrderStatus(str, Enum):
    """订单状态"""
    PENDING = "pending"         # 待成交
    PARTIAL = "partial"         # 部分成交
    FILLED = "filled"           # 已成交
    CANCELLED = "cancelled"     # 已撤单
    REJECTED = "rejected"       # 已拒绝


# ===== 订单聚合根 =====

@dataclass
class Order:
    """订单聚合根（v2.7 模拟交易核心实体）"""
    order_id: str
    code: str
    side: OrderSide
    order_type: OrderType
    shares: int
    price: float                          # 限价单为限价；市价单为期望价
    time_key: str
    status: OrderStatus = OrderStatus.PENDING
    filled_shares: int = 0
    avg_filled_price: float = 0.0
    commission: float = 0.0               # 实际佣金
    stamp_tax: float = 0.0                # 实际印花税
    transfer_fee: float = 0.0             # 实际过户费
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    filled_at: Optional[str] = None
    reject_reason: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def remaining_shares(self) -> int:
        return max(0, self.shares - self.filled_shares)

    @property
    def total_fee(self) -> float:
        return self.commission + self.stamp_tax + self.transfer_fee

    def is_done(self) -> bool:
        return self.status in (
            OrderStatus.FILLED,
            OrderStatus.CANCELLED,
            OrderStatus.REJECTED,
        )


# ===== 持仓 =====

@dataclass
class Position:
    """持仓（v2.7 portfolio 实体）"""
    code: str
    name: str
    shares: int
    entry_price: float
    entry_date: str
    current_price: float = 0.0
    highest_price: float = 0.0
    lowest_price: float = 0.0
    holding_days: int = 0
    realized_pnl: float = 0.0
    unrealized_pnl: float = 0.0
    unrealized_pnl_pct: float = 0.0
    # T+1 可用股数（买入当日 available_shares=0，次日才可用）
    available_shares: int = 0
    # 持仓方向（buy=多头持仓）
    side: OrderSide = OrderSide.BUY

    def __post_init__(self):
        if self.highest_price == 0.0:
            self.highest_price = self.entry_price
        if self.lowest_price == 0.0:
            self.lowest_price = self.entry_price
        if self.available_shares == 0 and self.shares > 0:
            # 兼容旧数据：默认全部可用（仅新建持仓时由 MatchingEngine 控制 T+1）
            pass

    def mark_to_market(self, current_price: float, current_date: str) -> None:
        """按当前价更新浮盈浮亏"""
        self.current_price = current_price
        self.highest_price = max(self.highest_price, current_price)
        self.lowest_price = min(self.lowest_price, current_price)
        self.unrealized_pnl = (current_price - self.entry_price) * self.shares
        self.unrealized_pnl_pct = (
            (current_price - self.entry_price) / self.entry_price
            if self.entry_price > 0 else 0.0
        )


# ===== 资金账户 =====

@dataclass
class Cash:
    """资金账户（v2.7 portfolio 实体）"""
    available: float = 0.0          # 可用资金
    frozen: float = 0.0             # 冻结资金（未成交订单占用）
    total: float = 0.0              # 总资金（available + frozen）

    def freeze(self, amount: float) -> bool:
        """冻结资金（市价/限价单挂单时调用）"""
        if amount > self.available:
            return False
        self.available -= amount
        self.frozen += amount
        return True

    def unfreeze(self, amount: float) -> None:
        """取消冻结（撤单时调用）"""
        unfreeze_amt = min(amount, self.frozen)
        self.frozen -= unfreeze_amt
        self.available += unfreeze_amt

    def settle_buy(self, amount: float) -> None:
        """买入结算：扣除 frozen 资金 + 手续费"""
        if amount > self.frozen:
            amount = self.frozen
        self.frozen -= amount
        # 手续费从 available 扣
        # 注意：amount 已包含手续费，所以这里不再处理
        self._sync_total()

    def settle_sell(self, net_revenue: float) -> None:
        """卖出结算：增加 available（净收入已扣除手续费）"""
        self.available += net_revenue
        self._sync_total()

    def _sync_total(self) -> None:
        self.total = self.available + self.frozen


# ===== 成交记录 =====

@dataclass
class Trade:
    """成交记录（v2.7 portfolio 实体）

    支持两类来源：
    1. 模拟撮合生成的 Trade（order_id 必填）
    2. 从券商对账单导入的真实成交（order_id 为空，使用对账单字段）
    """
    trade_id: str
    order_id: str
    code: str
    side: OrderSide
    price: float
    shares: int
    timestamp: str
    commission: float = 0.0
    stamp_tax: float = 0.0
    transfer_fee: float = 0.0
    cash_flow: float = 0.0           # 正数=入金，负数=出金
    name: str = ""                   # 证券名称（对账单）
    business_type: str = ""          # 业务说明，如"证券买入"
    settle_date: str = ""            # 交收日期 YYYYMMDD
    amount: float = 0.0              # 成交金额
    other_fee: float = 0.0           # 其他费用
    source_pdf: str = ""             # 来源 PDF 文件名

    @property
    def total_fee(self) -> float:
        return self.commission + self.stamp_tax + self.transfer_fee + self.other_fee
