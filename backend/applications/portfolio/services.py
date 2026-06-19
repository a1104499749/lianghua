"""
portfolio 应用服务（v2.7 DDD applications/portfolio/services.py）

v2 plan §3 / ADR-005: 满足"跨领域调用"和"事务边界"条件，使用 application 编排。
下单前调用 risk 校验，下单后触发 alert 事件。

核心流程：
1. submit_order_with_risk_check: 提交订单（risk 校验 → 资金冻结 → 撮合 → 持仓更新）
2. cancel_order: 撤销订单
3. get_portfolio_status: 查询组合状态
"""
from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any, Dict, List, Optional

import pandas as pd

from domains.portfolio import (
    Cash, Order, OrderSide, OrderType, PortfolioService, PortfolioStatus,
    Position, Trade,
)
from domains.risk import (
    RiskAction, RiskManager, RiskProfile,
)

logger = logging.getLogger(__name__)


class PortfolioApplicationService:
    """portfolio 应用服务（v2.7 编排层）

    编排：strategy → risk → portfolio
    """

    def __init__(
        self,
        portfolio_service: Optional[PortfolioService] = None,
        risk_manager: Optional[RiskManager] = None,
        initial_cash: float = 1_000_000,
    ):
        self.portfolio_service = portfolio_service or PortfolioService(initial_cash=initial_cash)
        self.risk_manager = risk_manager or RiskManager(RiskProfile())

    def submit_order_with_risk_check(
        self,
        code: str,
        side: str,
        shares: int,
        price: float,
        order_type: str = "market",
        time_key: str = "",
        current_date: Optional[pd.Timestamp] = None,
    ) -> Dict[str, Any]:
        """提交订单（含风险校验）

        Returns:
            {
                "order_id": str,
                "status": str,
                "risk_action": str,
                "reason": str,
            }
        """
        current_date = current_date or pd.Timestamp.now()

        # 1. 风险校验（仅买单）
        if side.lower() == "buy":
            allowed, adjusted_shares, reason = self.risk_manager.check_entry(
                code=code, name="", price=price, shares=shares,
                current_date=current_date,
            )
            if not allowed:
                return {
                    "order_id": "",
                    "status": "rejected",
                    "risk_action": RiskAction.STOP_NEW.value,
                    "reason": reason,
                }
            if adjusted_shares > 0:
                shares = adjusted_shares

        # 2. 提交订单（含资金冻结）
        order = self.portfolio_service.submit_order(
            code=code, side=side, shares=shares,
            price=price, order_type=order_type, time_key=time_key,
        )

        return {
            "order_id": order.order_id,
            "status": order.status.value,
            "risk_action": "hold",
            "reason": "已提交，等待撮合",
            "filled_shares": order.filled_shares,
            "rejected_reason": order.reject_reason,
        }

    def execute_order(
        self,
        order_id: str,
        current_price: float,
        current_date: str,
        is_shanghai: bool = True,
    ) -> Dict[str, Any]:
        """执行订单（撮合）"""
        # 从 repo 取订单
        order = self.portfolio_service.order_repo.get(order_id) if self.portfolio_service.order_repo else None
        if order is None:
            return {"error": f"订单 {order_id} 不存在"}
        order, trade = self.portfolio_service.execute_order(
            order, current_price, current_date, is_shanghai,
        )
        return {
            "order_id": order.order_id,
            "status": order.status.value,
            "filled_shares": order.filled_shares,
            "avg_filled_price": order.avg_filled_price,
            "trade_id": trade.trade_id if trade else "",
        }

    def cancel_order(self, order_id: str) -> Dict[str, Any]:
        """撤销订单"""
        order = self.portfolio_service.order_repo.get(order_id) if self.portfolio_service.order_repo else None
        if order is None:
            return {"error": f"订单 {order_id} 不存在"}
        from domains.portfolio.services import MatchingEngine
        engine = MatchingEngine()
        order = engine.cancel(order)
        # 解冻资金
        cash = self.portfolio_service._get_cash()
        cash.unfreeze(order.price * order.shares * 1.001)
        self.portfolio_service._save_cash()
        if self.portfolio_service.order_repo:
            self.portfolio_service.order_repo.update(order)
        return {"order_id": order.order_id, "status": order.status.value}

    def get_portfolio_status(
        self, current_prices: Optional[Dict[str, float]] = None,
    ) -> Dict[str, Any]:
        """获取组合状态"""
        status = self.portfolio_service.get_status(current_prices)
        return asdict(status)

    def list_positions(
        self, current_prices: Optional[Dict[str, float]] = None,
    ) -> List[Dict[str, Any]]:
        """列出持仓明细（含实时市值）"""
        ps = self.portfolio_service
        positions = ps.position_repo.list() if ps.position_repo else []
        result = []
        for pos in positions:
            cp = (current_prices or {}).get(pos.code, pos.current_price or pos.entry_price)
            pos.mark_to_market(cp, "")
            result.append({
                "code": pos.code,
                 "name": pos.name,
                "shares": pos.shares,
                "available_shares": pos.available_shares,
                "entry_price": pos.entry_price,
                "current_price": cp,
                "market_value": pos.shares * cp,
                "unrealized_pnl": pos.unrealized_pnl,
                "unrealized_pnl_pct": (pos.unrealized_pnl / (pos.entry_price * pos.shares) * 100) if pos.entry_price > 0 and pos.shares > 0 else 0.0,
                "realized_pnl": pos.realized_pnl,
                "side": pos.side.value if hasattr(pos.side, 'value') else str(pos.side),
            })
        return result

    def list_orders(
        self,
        code: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """列出订单"""
        if self.portfolio_service.order_repo is None:
            return []
        orders = self.portfolio_service.order_repo.list(code=code, status=status, limit=limit)
        return [
            {
                "order_id": o.order_id,
                "code": o.code,
                "side": o.side.value,
                "order_type": o.order_type.value,
                "shares": o.shares,
                "filled_shares": o.filled_shares,
                "price": o.price,
                "avg_filled_price": o.avg_filled_price,
                "status": o.status.value,
                "created_at": o.created_at,
            }
            for o in orders
        ]

    def list_trades(
        self,
        code: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """列出成交记录（支持日期范围过滤）"""
        if self.portfolio_service.trade_repo is None:
            return []
        trades = self.portfolio_service.trade_repo.list(
            code=code, start_date=start_date, end_date=end_date, limit=limit
        )
        return [
            {
                "trade_id": t.trade_id,
                "order_id": t.order_id,
                "code": t.code,
                "side": t.side.value,
                "price": t.price,
                "shares": t.shares,
                "timestamp": t.timestamp,
                "commission": t.commission,
                "stamp_tax": t.stamp_tax,
                "transfer_fee": t.transfer_fee,
                "cash_flow": t.cash_flow,
                "name": t.name,
                "business_type": t.business_type,
                "settle_date": t.settle_date,
                "amount": t.amount,
                "other_fee": t.other_fee,
                "source_pdf": t.source_pdf,
            }
            for t in trades
        ]

    def get_trade_markers(self, code: str, start_date: Optional[str] = None) -> List[Dict[str, Any]]:
        """将真实成交记录转换为 K 线 markers"""
        trades = self.list_trades(code=code, start_date=start_date, limit=1000)
        markers: List[Dict[str, Any]] = []
        for t in trades:
            settle = t.get("settle_date") or t.get("timestamp") or ""
            if len(settle) == 8:
                time_key = f"{settle[:4]}-{settle[4:6]}-{settle[6:8]}"
            else:
                time_key = str(settle)[:10]
            if not time_key:
                continue
            side = t.get("side", "")
            is_buy = side == "buy"
            markers.append({
                "time": time_key,
                "source": "portfolio",
                "text": f"{'买入' if is_buy else '卖出'} {t.get('name', code)} {t.get('shares', 0)}股 @ {t.get('price', 0)}",
                "shape": "arrowUp" if is_buy else "arrowDown",
                "color": "#3b82f6" if is_buy else "#ef4444",
                "position": "belowBar" if is_buy else "aboveBar",
                "raw": t,
            })
        return markers
