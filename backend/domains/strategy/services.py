"""
strategy 边界上下文服务（v2.7 DDD domains/strategy/services.py）

v2 plan §2.3 ADR-004: strategy 与 risk 解耦。
本文件仅保留策略相关服务（信号生成协调器 + 通用信号工具），不再包含风控逻辑。

风险相关已迁移到 `domains/risk/` 独立上下文：
- RiskManager, RiskAction, RiskConfig → domains/risk/services.py
- 5 类风险事件 → domains/risk/services.py（RISK_EVENT_* 常量）
"""
from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd

from .entities import Position, Signal, SignalType

logger = logging.getLogger(__name__)


# ===== 信号生成器（v2.7 保留 strategy 核心职责）=====


class SignalGenerator:
    """信号生成器（v2.7 strategy 核心服务）

    职责：
    1. 注册信号回调
    2. 协调多策略信号
    3. 不包含任何风控逻辑（已分离到 risk）
    """

    def __init__(self):
        self._handlers: Dict[str, List[Callable]] = {}

    def register(self, signal_type: str, handler: Callable) -> None:
        """注册信号处理函数"""
        self._handlers.setdefault(signal_type, []).append(handler)

    def emit(self, signal: Signal) -> List[Any]:
        """触发信号"""
        results = []
        for handler in self._handlers.get(signal.signal_type.value, []):
            try:
                results.append(handler(signal))
            except Exception as e:  # noqa: BLE001
                logger.warning(f"signal handler raised: {e}")
        return results


# ===== 通用工具函数 =====


def generate_signals_from_df(
    df: pd.DataFrame,
    signal_column: str = "signal",
) -> List[Signal]:
    """从 DataFrame 提取 Signal 实体列表

    Args:
        df: 含 signal_column 的 DataFrame
        signal_column: 信号列名（1=买, -1=卖, 0=持有）
    """
    signals: List[Signal] = []
    if signal_column not in df.columns:
        return signals

    for idx, row in df.iterrows():
        sig_val = int(row[signal_column])
        if sig_val == 0:
            continue
        sig_type = SignalType.BUY if sig_val > 0 else SignalType.SELL
        signals.append(
            Signal(
                code=str(row.get("code", "")),
                signal_type=sig_type,
                price=float(row.get("close", 0.0)),
                time_key=str(idx),
                strength=abs(sig_val),
                reason="",
            )
        )
    return signals


def aggregate_positions(positions: List[Position]) -> Dict[str, Any]:
    """聚合多持仓统计"""
    total_shares = sum(p.shares for p in positions)
    total_cost = sum(p.entry_price * p.shares for p in positions)
    total_market = sum(p.shares * (p.current_price or p.entry_price) for p in positions)
    return {
        "position_count": len(positions),
        "total_shares": total_shares,
        "total_cost": total_cost,
        "total_market_value": total_market,
        "unrealized_pnl": total_market - total_cost,
    }
