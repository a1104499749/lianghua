"""
回测上下文仓储接口（v2.7 DDD domains/backtest/repositories.py）

v2 plan §2.3: 领域层定义 Protocol 接口，infrastructure 层实现。
回测结果可持久化为 JSON / SQLite（用于历史回测对比）。
"""
from __future__ import annotations

from typing import Protocol, List, Optional
from .entities import Backtest


class BacktestRepository(Protocol):
    """回测结果仓储接口"""

    def save(self, backtest: Backtest) -> str:
        """保存回测结果，返回 backtest_id"""
        ...

    def get(self, backtest_id: str) -> Optional[Backtest]:
        """按 ID 获取回测结果"""
        ...

    def list(
        self,
        code: Optional[str] = None,
        strategy_name: Optional[str] = None,
        limit: int = 100,
    ) -> List[Backtest]:
        """列出回测结果（可按股票/策略过滤）"""
        ...

    def delete(self, backtest_id: str) -> bool:
        """删除回测结果"""
        ...
