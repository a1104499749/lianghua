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

    def __init__(self, event_bus_instance=None, repository=None):
        self.bus = event_bus_instance or event_bus
        self.repository = repository  # 可选：SQLiteStrategyRepository 持久化策略配置/信号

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
        """生成原始信号（不含风控）

        v2.7: 通过 BaseStrategy.generate_signals 编排，
        不再调用 strategy.backtest()（BaseStrategy 无此方法）
        """
        strategy = registry.create(strategy_name, params or {})
        df_with_sig = strategy.generate_signals(df)
        if "signal" in df_with_sig.columns:
            return df_with_sig["signal"]
        return pd.Series(0, index=df.index)

    def run_backtest(
        self,
        strategy_name: str,
        df: pd.DataFrame,
        params: Optional[dict] = None,
        initial_capital: float = 1_000_000,
        kline_type: str = "K_DAY",
    ) -> Dict[str, Any]:
        """单策略回测（不含风控）

        v2.7: 通过 BacktestEngine 编排，不再调用 strategy.backtest()。
        委托给 backtest 应用服务（跨领域编排走 application 层）。
        """
        from applications.backtest.services import BacktestApplicationService, BacktestRequest
        svc = BacktestApplicationService()
        req = BacktestRequest(
            df=df, code="", kline_type=kline_type,
            strategy_name=strategy_name, params=params or {},
            initial_capital=initial_capital,
        )
        resp = svc.run_backtest(req)
        return {
            "strategy": strategy_name,
            "total_return": resp.total_return,
            "sharpe": resp.sharpe,
            "max_drawdown": resp.max_drawdown,
            "win_rate": resp.win_rate,
            "total_trades": resp.total_trades,
            "execution_mode": resp.execution_mode,
            "metrics": resp.metrics,
        }

    def publish_event(self, event: BaseEvent) -> int:
        """通过 event_bus 发布领域事件"""
        return self.bus.publish(event)
