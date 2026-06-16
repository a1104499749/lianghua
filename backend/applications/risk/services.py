"""
risk 应用服务（v2.7 DDD applications/risk/services.py）

v2 plan §3 / ADR-005: risk 独立领域，application 层提供编排入口。
主要场景：
1. 创建/更新 RiskProfile（风控配置）
2. 单笔交易前风控检查（开仓/加仓）
3. 持仓中风控监控（止损/止盈/回撤触发）
4. 风险指标评估（夏普/索提诺/最大回撤）
"""
from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from domains.risk import (
    ConcentrationController,
    DrawdownController,
    RiskAction,
    RiskManager,
    RiskMetrics,
    RiskProfile,
    RiskProfileRepository,
)

logger = logging.getLogger(__name__)


class RiskApplicationService:
    """risk 应用服务（编排层）"""

    def __init__(
        self,
        risk_manager: Optional[RiskManager] = None,
        profile_repo: Optional[RiskProfileRepository] = None,
        default_profile: Optional[RiskProfile] = None,
    ):
        self.profile_repo = profile_repo
        self.profile = default_profile or RiskProfile()
        self.risk_manager = risk_manager or RiskManager(self.profile)

    # ===== Profile 管理 =====

    def update_profile(self, profile: RiskProfile) -> RiskProfile:
        """更新风控配置"""
        self.profile = profile
        self.risk_manager.profile = profile
        if self.profile_repo:
            self.profile_repo.save(profile)
        return profile

    def get_profile(self) -> Dict[str, Any]:
        """导出当前配置"""
        return self.profile.to_dict()

    # ===== 单笔交易前风控 =====

    def check_entry(
        self,
        code: str,
        name: str,
        price: float,
        shares: int,
        current_date: Optional[pd.Timestamp] = None,
    ) -> Dict[str, Any]:
        """开仓风控检查"""
        current_date = current_date or pd.Timestamp.now()
        allowed, adjusted_shares, reason = self.risk_manager.check_entry(
            code=code, name=name, price=price, shares=shares, current_date=current_date,
        )
        return {
            "allowed": allowed,
            "adjusted_shares": adjusted_shares,
            "reason": reason,
            "action": "open" if allowed else "stop_new",
        }

    # ===== 持仓中风控监控 =====

    def check_exit(
        self,
        code: str,
        current_price: float,
        current_date: Optional[pd.Timestamp] = None,
        market_data: Optional[pd.DataFrame] = None,
    ) -> Dict[str, Any]:
        """出场风控检查（止损/止盈）"""
        current_date = current_date or pd.Timestamp.now()
        action, reason = self.risk_manager.check_exit(
            code=code, current_price=current_price,
            current_date=current_date, market_data=market_data,
        )
        return {
            "action": action.value if hasattr(action, "value") else str(action),
            "reason": reason,
        }

    # ===== 风险指标评估 =====

    def evaluate_metrics(
        self,
        equity_curve: pd.Series,
        returns: Optional[pd.Series] = None,
    ) -> Dict[str, float]:
        """评估风险指标（Sharpe/Sortino/Calmar/MaxDD/Volatility）"""
        if returns is None:
            returns = equity_curve.pct_change().dropna()
        return RiskMetrics.calculate_all(returns, equity_curve)

    # ===== 集中度与回撤 =====

    def check_concentration(
        self,
        positions: Dict[str, float],
        sector_map: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """集中度检查（单股/行业）"""
        controller = ConcentrationController(
            max_single_position=self.profile.concentration.max_single_position,
            max_sector_exposure=self.profile.concentration.max_sector_exposure,
            max_correlation=self.profile.concentration.max_correlation,
        )
        breach, reason = controller.check(positions, sector_map or {})
        return {
            "breach": breach,
            "reason": reason,
            "exposures": controller.last_exposures,
        }

    def check_drawdown(self, equity_curve: pd.Series) -> Dict[str, Any]:
        """回撤检查"""
        controller = DrawdownController(
            max_drawdown_pct=self.profile.drawdown.max_drawdown_pct,
            consecutive_loss_limit=self.profile.drawdown.consecutive_loss_limit,
            cooldown_days=self.profile.drawdown.cooldown_days,
        )
        breach, reason = controller.check(equity_curve)
        return {
            "breach": breach,
            "reason": reason,
            "max_drawdown": controller.last_max_drawdown,
        }
