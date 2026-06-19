"""
portfolio 边界仓储协议（DDD v2.7）

v2 plan §2.3: 领域层定义 Protocol 接口，infrastructure 层实现。

模拟交易相关仓储：
- OrderRepository: 订单
- PositionRepository: 持仓
- TradeRepository: 成交记录
- CashRepository: 资金账户
"""
from __future__ import annotations

from typing import Protocol, List, Optional
from .entities import Order, Position, Trade, Cash


class OrderRepository(Protocol):
    """订单仓储接口"""

    def save(self, order: Order) -> None: ...
    def get(self, order_id: str) -> Optional[Order]: ...
    def list(
        self,
        code: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> List[Order]: ...
    def update(self, order: Order) -> None: ...
    def delete(self, order_id: str) -> bool: ...


class PositionRepository(Protocol):
    """持仓仓储接口"""

    def save(self, position: Position) -> None: ...
    def get(self, code: str) -> Optional[Position]: ...
    def list(self) -> List[Position]: ...
    def update(self, position: Position) -> None: ...
    def delete(self, code: str) -> bool: ...


class TradeRepository(Protocol):
    """成交记录仓储接口"""

    def save(self, trade: Trade) -> None: ...
    def list(
        self,
        code: Optional[str] = None,
        order_id: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 100,
    ) -> List[Trade]: ...


class CashRepository(Protocol):
    """资金账户仓储接口"""

    def load(self) -> Cash: ...
    def save(self, cash: Cash) -> None: ...
