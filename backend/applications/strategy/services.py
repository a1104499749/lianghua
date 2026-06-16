"""
strategy 应用服务（v2.7 DDD applications/strategy/services.py）

v2 plan §2.3 ADR-004: risk 独立。strategy 不再直接持有 RiskManager。
风控校验由 application 层显式编排：调用 strategy 域生成信号后，
由 application 层组合 risk 域 services 完成校验。
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import pandas as pd

from domains.strategy.registry import registry
from event_bus.bus import BaseEvent, event_bus

logger = logging.getLogger(__name__)


class StrategyApplicationService:
    """strategy 应用服务（编排层）

    注意：
    - 本服务不依赖 risk（R-001 风险独立）
    - 跨领域风控由调用方（portfolio/backtest 编排）显式完成
    """

    def __init__(self, event_bus_instance=None):
        self.bus = event_bus_instance or event_bus

    def list_strategies(self) -> List[str]:
        return registry.list_strategies()

    def list_strategy_specs(self) -> List[Dict[str, Any]]:
        """列出策略规格（含描述与默认参数）"""
        return [{"name": n} for n in self.list_strategies()]

    def generate_signals(
        self,
        strategy_name: str,
        df: pd.DataFrame,
        params: Optional[dict] = None,
    ) -> pd.Series:
        """生成原始信号（不含风控）"""
        strategy = registry.create(strategy_name, params or {})
        if hasattr(strategy, "generate_signals"):
            return strategy.generate_signals(df)
        result = strategy.backtest(df)
        if "signals" in result:
            return result["signals"]
        return pd.Series(0, index=df.index)

    def run_backtest(
        self,
        strategy_name: str,
        df: pd.DataFrame,
        params: Optional[dict] = None,
        initial_capital: float = 1_000_000,
    ) -> Dict[str, Any]:
        """单策略回测（不含风控）"""
        strategy = registry.create(strategy_name, params or {})
        result = strategy.backtest(df, initial_capital=initial_capital)
        result["strategy"] = strategy_name
        return result

    def publish_event(self, event: BaseEvent) -> int:
        """通过 event_bus 发布领域事件"""
        return self.bus.publish(event)
