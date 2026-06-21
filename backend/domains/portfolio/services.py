"""
portfolio 边界上下文 - 撮合引擎（v2.8 DDD domains/portfolio/services.py）

v2.8: 跨域 MarketRules 导入改为从 shared.domain.market_rules 引入（Shared Kernel）。
       详见 docs/trae规则/reports/fix-report-2026-06-22.md

核心服务：
- MatchingEngine: 撮合引擎（限价/市价/T+1）
- PortfolioService: 组合账户（订单/持仓/资金统一管理）

v2 plan §2.3 ADR-004: portfolio 为独立业务上下文。
v2 plan §3: 8 大功能"模拟交易"刚需，撮合引擎独立落点。
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd

# v2.8: 跨域 MarketRules 改从 shared kernel 导入（消除 00-project-overview 硬约束 #4 违规）
from shared.domain.market_rules import MarketRules
from .entities import (
    Cash, Order, OrderSide, OrderStatus, OrderType,
    Position, Trade,
)

logger = logging.getLogger(__name__)


# ===== 撮合引擎 =====


class MatchingEngine:
    """撮合引擎（v2.7 portfolio 核心服务）

    职责：
    1. 接收订单（市价/限价）
    2. 按 K 线数据判断成交条件（T+1/限价/市价）
    3. 成交后生成 Trade 记录
    4. 更新 Order 状态（pending/partial/filled/cancelled/rejected）
    """

    def __init__(self, t_plus_one: bool = True):
        """初始化撮合引擎

        Args:
            t_plus_one: 是否启用 T+1 规则（A 股默认 True）
        """
        self.t_plus_one = t_plus_one
        self._buy_log: Dict[str, str] = {}  # code -> 买入日期（T+1 追踪）

    def can_sell(self, code: str, current_date: str) -> bool:
        """检查是否可以卖出（T+1 限制）

        Args:
            code: 股票代码
            current_date: 当前日期 (YYYY-MM-DD)
        """
        if not self.t_plus_one:
            return True
        buy_date = self._buy_log.get(code)
        if buy_date is None:
            return True
        # 次日才能卖
        try:
            buy = pd.Timestamp(buy_date)
            cur = pd.Timestamp(current_date)
            return (cur - buy).days >= 1
        except Exception:
            return True

    def record_buy(self, code: str, current_date: str) -> None:
        """记录买入（T+1 追踪）"""
        self._buy_log[code] = current_date

    def match(
        self,
        order: Order,
        current_price: float,
        current_date: str,
        is_shanghai: bool = True,
    ) -> Order:
        """尝试撮合订单

        Args:
            order: 订单
            current_price: 当前市场价
            current_date: 当前日期
            is_shanghai: 是否沪市（影响过户费）

        Returns:
            更新后的 Order（status 字段已变更）
        """
        # 1. T+1 校验（仅卖出）
        if order.side == OrderSide.SELL and not self.can_sell(order.code, current_date):
            order.status = OrderStatus.REJECTED
            order.reject_reason = "T+1 限制：当日买入次日才能卖出"
            return order

        # 2. 限价单：价格不满足则不成交
        if order.order_type == OrderType.LIMIT:
            if order.side == OrderSide.BUY and current_price > order.price:
                return order  # 等待价格回落到限价
            if order.side == OrderSide.SELL and current_price < order.price:
                return order  # 等待价格上涨到限价

        # 3. 计算可成交量
        fill_shares = order.remaining_shares
        if fill_shares <= 0:
            return order

        # 4. 计算成本（用 MarketRules 统一计算）
        if order.side == OrderSide.BUY:
            cost = MarketRules.calc_buy_cost(current_price, fill_shares, order.code)
            order.avg_filled_price = current_price
            order.commission = cost["commission"]
            order.transfer_fee = cost["transfer_fee"]
        else:  # SELL
            cost = MarketRules.calc_sell_cost(current_price, fill_shares, order.code)
            order.avg_filled_price = current_price
            order.commission = cost["commission"]
            order.stamp_tax = cost["stamp_tax"]
            order.transfer_fee = cost["transfer_fee"]

        # 5. 更新订单状态
        order.filled_shares += fill_shares
        order.filled_at = current_date
        order.status = (
            OrderStatus.FILLED
            if order.filled_shares == order.shares
            else OrderStatus.PARTIAL
        )

        return order

    def cancel(self, order: Order) -> Order:
        """撤销订单

        Args:
            order: 待撤销的订单

        Returns:
            撤销后的 Order
        """
        if order.is_done():
            return order
        order.status = OrderStatus.CANCELLED
        return order


# ===== 组合账户服务 =====


@dataclass
class PortfolioStatus:
    """组合账户状态（v2.7 编排结果）"""
    cash_available: float
    cash_frozen: float
    cash_total: float
    position_count: int
    market_value: float
    total_value: float
    realized_pnl: float
    unrealized_pnl: float
    total_pnl: float


class PortfolioService:
    """组合账户（v2.7 portfolio 领域服务）

    统一管理：订单 → 撮合 → 持仓 → 资金
    """

    def __init__(
        self,
        order_repo: Any = None,
        position_repo: Any = None,
        trade_repo: Any = None,
        cash_repo: Any = None,
        initial_cash: float = 1_000_000,
    ):
        self.order_repo = order_repo
        self.position_repo = position_repo
        self.trade_repo = trade_repo
        self.cash_repo = cash_repo
        self.initial_cash = initial_cash
        self._cash: Optional[Cash] = None
        self._engine = MatchingEngine(t_plus_one=True)

    # ────────── 资金 ──────────

    def _get_cash(self) -> Cash:
        if self._cash is None:
            if self.cash_repo:
                self._cash = self.cash_repo.load()
            else:
                self._cash = Cash(available=self.initial_cash, frozen=0.0, total=self.initial_cash)
        return self._cash

    def _save_cash(self) -> None:
        if self.cash_repo and self._cash:
            self.cash_repo.save(self._cash)

    # ────────── 持仓 ──────────

    def _get_position(self, code: str) -> Optional[Position]:
        if self.position_repo:
            return self.position_repo.get(code)
        return None

    def _save_position(self, position: Position) -> None:
        if self.position_repo:
            self.position_repo.save(position)

    # ────────── 订单 ──────────

    def submit_order(
        self,
        code: str,
        side: str,
        shares: int,
        price: float,
        order_type: str = "market",
        time_key: str = "",
    ) -> Order:
        """提交订单"""
        order = Order(
            order_id=str(uuid.uuid4()),
            code=code,
            side=OrderSide(side.lower()),
            order_type=OrderType(order_type.lower()),
            shares=shares,
            price=price,
            time_key=time_key or datetime.now(timezone.utc).isoformat(),
            status=OrderStatus.PENDING,
        )

        # 资金冻结（仅买单）
        if order.side == OrderSide.BUY:
            cash = self._get_cash()
            frozen_amount = price * shares * 1.001  # 含 0.1% 缓冲
            if not cash.freeze(frozen_amount):
                order.status = OrderStatus.REJECTED
                order.reject_reason = f"资金不足：需要 {frozen_amount:.2f}，可用 {cash.available:.2f}"
                return order

        # 保存订单
        if self.order_repo:
            self.order_repo.save(order)
        return order

    def execute_order(
        self,
        order: Order,
        current_price: float,
        current_date: str,
        is_shanghai: bool = True,
    ) -> Tuple[Order, Optional[Trade]]:
        """执行订单（撮合 + 结算）"""
        if order.is_done():
            return order, None

        # 1. 撮合
        order = self._engine.match(order, current_price, current_date, is_shanghai)

        # 2. 拒绝/撤销：解冻资金
        if order.status == OrderStatus.REJECTED:
            cash = self._get_cash()
            cash.unfreeze(order.price * order.shares * 1.001)
            self._save_cash()
            if self.order_repo:
                self.order_repo.update(order)
            return order, None

        if order.status == OrderStatus.CANCELLED:
            cash = self._get_cash()
            cash.unfreeze(order.price * order.shares * 1.001)
            self._save_cash()
            if self.order_repo:
                self.order_repo.update(order)
            return order, None

        if not order.is_done() and order.status != OrderStatus.PARTIAL:
            # 限价单未达价，状态保持 PENDING
            if self.order_repo:
                self.order_repo.update(order)
            return order, None

        # 3. 成交：生成 Trade + 更新持仓 + 结算资金
        trade = self._settle_filled(order, current_price, current_date, is_shanghai)

        # 4. 保存
        if self.order_repo:
            self.order_repo.update(order)
        if self.trade_repo and trade:
            self.trade_repo.save(trade)
        return order, trade

    def _settle_filled(
        self,
        order: Order,
        current_price: float,
        current_date: str,
        is_shanghai: bool,
    ) -> Trade:
        """结算成交订单（更新资金/持仓/T+1 记录）"""
        cash = self._get_cash()
        trade = Trade(
            trade_id=str(uuid.uuid4()),
            order_id=order.order_id,
            code=order.code,
            side=order.side,
            price=order.avg_filled_price,
            shares=order.filled_shares,
            timestamp=current_date,
            commission=order.commission,
            stamp_tax=order.stamp_tax,
            transfer_fee=order.transfer_fee,
        )

        if order.side == OrderSide.BUY:
            # 资金：扣除成交价 + 佣金 + 过户费
            turnover = order.avg_filled_price * order.filled_shares
            total = turnover + order.commission + order.transfer_fee
            # 把冻结的金额解冻，然后用 available 扣实际 total
            cash.unfreeze(turnover * 1.001)
            cash.available -= (order.commission + order.transfer_fee)
            cash._sync_total()
            trade.cash_flow = -total

            # 持仓：建仓/加仓
            pos = self._get_position(order.code)
            if pos is None:
                pos = Position(
                    code=order.code, name="",
                    shares=order.filled_shares,
                    entry_price=order.avg_filled_price,
                    entry_date=current_date,
                    current_price=current_price,
                )
            else:
                # 加仓：加权平均成本
                total_shares = pos.shares + order.filled_shares
                new_cost = (
                    (pos.entry_price * pos.shares + order.avg_filled_price * order.filled_shares)
                    / total_shares
                )
                pos.entry_price = new_cost
                pos.shares = total_shares
            self._save_position(pos)
            self._engine.record_buy(order.code, current_date)

        else:  # SELL
            turnover = order.avg_filled_price * order.filled_shares
            net_revenue = turnover - order.commission - order.stamp_tax - order.transfer_fee
            cash.available += net_revenue
            cash._sync_total()
            trade.cash_flow = net_revenue

            # 持仓：减仓
            pos = self._get_position(order.code)
            if pos is not None:
                pnl = (order.avg_filled_price - pos.entry_price) * order.filled_shares
                pos.realized_pnl += pnl
                pos.shares -= order.filled_shares
                if pos.shares <= 0:
                    if self.position_repo:
                        self.position_repo.delete(order.code)
                else:
                    self._save_position(pos)

        self._save_cash()
        return trade

    # ────────── 状态查询 ──────────

    def get_status(self, current_prices: Optional[Dict[str, float]] = None) -> PortfolioStatus:
        """获取组合状态"""
        cash = self._get_cash()
        positions = self.position_repo.list() if self.position_repo else []
        market_value = 0.0
        unrealized_pnl = 0.0
        realized_pnl = 0.0

        for pos in positions:
            cp = (current_prices or {}).get(pos.code, pos.current_price or pos.entry_price)
            pos.mark_to_market(cp, datetime.now(timezone.utc).isoformat())
            market_value += pos.shares * cp
            unrealized_pnl += pos.unrealized_pnl
            realized_pnl += pos.realized_pnl

        return PortfolioStatus(
            cash_available=cash.available,
            cash_frozen=cash.frozen,
            cash_total=cash.total,
            position_count=len(positions),
            market_value=market_value,
            total_value=cash.total + market_value,
            realized_pnl=realized_pnl,
            unrealized_pnl=unrealized_pnl,
            total_pnl=realized_pnl + unrealized_pnl,
        )
