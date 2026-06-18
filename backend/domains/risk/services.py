"""
risk 边界上下文 - 风控门面 + 6 个子算法（v2.7 DDD domains/risk/services.py）

v2 plan §2.3 ADR-004: risk 独立于 strategy 的边界上下文。
v2 plan §5.6: 止损止盈/集中度/回撤/夏普 全部封装在本文件。

子算法（v2.7 全部内联，DDD 纯净版）：
1. FixedStopLoss / TrailingStopLoss / ATRStopLoss / TimeStopLoss（止损 4 种）
2. FixedTakeProfit / TrailingTakeProfit / PartialTakeProfit（止盈 3 种）
3. FixedPositionSizer / KellyPositionSizer / VolatilityPositionSizer（仓位 3 种）
4. DrawdownController（回撤控制）
5. ConcentrationController（集中度控制）
6. RiskMetrics（风险指标：Sharpe / Sortino / Calmar / MaxDD）

门面：RiskManager（统一对外接口）
"""
from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd

from .entities import (
    PositionInfo, PositionSizerType, RiskAction, RiskProfile,
    StopLossType, TakeProfitType,
)

logger = logging.getLogger(__name__)


# ===== 1. 止损策略（4 种）=====


class StopLossStrategy:
    """止损策略基类（v2.7 risk 抽象）"""

    def check(
        self,
        entry_price: float,
        current_price: float,
        highest_price: float,
        holding_days: int = 0,
        market_data: Optional[pd.DataFrame] = None,
    ) -> Tuple[bool, str]:
        """检查是否触发止损

        Returns:
            (是否触发, 原因)
        """
        raise NotImplementedError


class FixedStopLoss(StopLossStrategy):
    """固定百分比止损"""

    def __init__(self, pct: float = 0.05):
        self.pct = pct

    def check(self, entry_price, current_price, highest_price, **kw) -> Tuple[bool, str]:
        if entry_price <= 0:
            return False, ""
        pnl_pct = (current_price - entry_price) / entry_price
        if pnl_pct <= -self.pct:
            return True, f"固定止损 {self.pct*100:.1f}%"
        return False, ""


class TrailingStopLoss(StopLossStrategy):
    """移动止损（从最高点回落）"""

    def __init__(self, pct: float = 0.03):
        self.pct = pct

    def check(self, entry_price, current_price, highest_price, **kw) -> Tuple[bool, str]:
        if highest_price <= 0:
            return False, ""
        trail = (highest_price - current_price) / highest_price
        if trail >= self.pct:
            return True, f"移动止损 {self.pct*100:.1f}%"
        return False, ""


class ATRStopLoss(StopLossStrategy):
    """ATR 波动率止损"""

    def __init__(self, multiplier: float = 2.0, atr_period: int = 14):
        self.multiplier = multiplier
        self.atr_period = atr_period

    def check(self, entry_price, current_price, highest_price, market_data=None, **kw) -> Tuple[bool, str]:
        if market_data is None or len(market_data) < self.atr_period:
            return False, ""
        # 计算 ATR
        high = market_data["high"]
        low = market_data["low"]
        close = market_data["close"]
        tr = pd.concat([
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs(),
        ], axis=1).max(axis=1)
        atr = tr.rolling(self.atr_period, min_periods=1).mean().iloc[-1]
        threshold = entry_price - self.multiplier * atr
        if current_price <= threshold:
            return True, f"ATR 止损 {self.multiplier}×ATR"
        return False, ""


class TimeStopLoss(StopLossStrategy):
    """时间止损（持有 N 天强制平仓）"""

    def __init__(self, days: int = 10):
        self.days = days

    def check(self, entry_price, current_price, highest_price, holding_days=0, **kw) -> Tuple[bool, str]:
        if holding_days >= self.days:
            return True, f"时间止损 {self.days} 天"
        return False, ""


# ===== 2. 止盈策略（3 种）=====


class TakeProfitStrategy:
    """止盈策略基类"""

    def check(
        self,
        entry_price: float,
        current_price: float,
        highest_price: float,
        shares: int = 0,
    ) -> Tuple[str, str]:
        """检查止盈

        Returns:
            (动作: "close"/"reduce"/"", 原因)
        """
        raise NotImplementedError


class FixedTakeProfit(TakeProfitStrategy):
    """固定百分比止盈"""

    def __init__(self, pct: float = 0.10):
        self.pct = pct

    def check(self, entry_price, current_price, **kw) -> Tuple[str, str]:
        if entry_price <= 0:
            return "", ""
        pnl_pct = (current_price - entry_price) / entry_price
        if pnl_pct >= self.pct:
            return "close", f"固定止盈 {self.pct*100:.1f}%"
        return "", ""


class TrailingTakeProfit(TakeProfitStrategy):
    """移动止盈（半仓止盈，从最高点回落）"""

    def __init__(self, pct: float = 0.05):
        self.pct = pct

    def check(self, entry_price, current_price, highest_price, **kw) -> Tuple[str, str]:
        if highest_price <= 0 or highest_price <= entry_price:
            return "", ""
        trail = (highest_price - current_price) / highest_price
        if trail >= self.pct:
            return "reduce", f"移动止盈 {self.pct*100:.1f}%"
        return "", ""


class PartialTakeProfit(TakeProfitStrategy):
    """分批止盈（多级别）

    维护已执行级别集合，每次 check 返回所有达到但未执行的级别。
    返回动作格式：
      "reduce:N" — 需要减仓 N%（N 为该级别对应的 pcts 值）
      "reduce:done" — 所有级别已执行完毕
      "" — 未达到任何级别
    """

    def __init__(self, levels: List[float], pcts: List[float]):
        if len(levels) != len(pcts):
            raise ValueError("levels 和 pcts 长度必须相同")
        paired = sorted(zip(levels, pcts), key=lambda x: x[0])
        self.levels: List[float] = [lv for lv, _ in paired]
        self.pcts: List[float] = [pc for _, pc in paired]
        self._executed: set = set()  # 已执行级别的索引

    def reset(self) -> None:
        """重置已执行状态（新持仓时调用）"""
        self._executed.clear()

    def check(self, entry_price, current_price, shares: int = 0, **kw) -> Tuple[str, str]:
        """检查分批止盈。

        通过 **kw 可传入 executed: Set[int] 来维护跨调用的已执行级别状态。
        若不传入，则每次调用独立判断（适合单持仓场景）。
        """
        if entry_price <= 0:
            return "", ""
        pnl_pct = (current_price - entry_price) / entry_price

        executed: set = kw.get("executed", set())

        for i, (level, pct) in enumerate(zip(self.levels, self.pcts)):
            if i in executed:
                continue
            if pnl_pct >= level:
                executed.add(i)
                return "reduce", f"分批止盈 {level*100:.1f}%，减仓 {int(pct*100)}%"

        return "", ""


# ===== 3. 仓位计算器（3 种）=====


class PositionSizer:
    """仓位计算器基类"""

    def calculate(
        self,
        portfolio_value: float,
        price: float,
        market_data: Optional[pd.DataFrame] = None,
    ) -> int:
        raise NotImplementedError


class FixedPositionSizer(PositionSizer):
    """固定比例仓位"""

    def __init__(self, pct: float = 0.10):
        self.pct = pct

    def calculate(self, portfolio_value, price, market_data=None, **kw) -> int:
        if price <= 0:
            return 0
        amount = portfolio_value * self.pct
        return int(amount / price / 100) * 100


class KellyPositionSizer(PositionSizer):
    """凯利公式仓位"""

    def __init__(self, fraction: float = 0.5, win_rate: float = 0.55, win_loss_ratio: float = 1.5):
        self.fraction = fraction
        self.win_rate = win_rate
        self.win_loss_ratio = win_loss_ratio

    def calculate(self, portfolio_value, price, market_data=None, **kw) -> int:
        if price <= 0:
            return 0
        # Kelly: f* = (bp - q) / b，b=盈亏比，p=胜率，q=1-p
        b = self.win_loss_ratio
        p = self.win_rate
        q = 1 - p
        kelly = (b * p - q) / b
        kelly = max(0, kelly) * self.fraction  # 半凯利
        if market_data is not None and len(market_data) >= 20:
            returns = market_data["close"].pct_change().dropna()
            if len(returns) > 0:
                # 用历史数据校准胜率与盈亏比
                wins = returns[returns > 0]
                losses = returns[returns < 0]
                if len(wins) > 0 and len(losses) > 0:
                    p = len(wins) / len(returns)
                    b = abs(wins.mean() / losses.mean()) if losses.mean() != 0 else self.win_loss_ratio
                    kelly = max(0, (b * p - (1 - p)) / b) * self.fraction
        amount = portfolio_value * kelly
        return int(amount / price / 100) * 100


class VolatilityPositionSizer(PositionSizer):
    """波动率目标仓位"""

    def __init__(self, target_vol: float = 0.02, lookback: int = 20):
        self.target_vol = target_vol
        self.lookback = lookback

    def calculate(self, portfolio_value, price, market_data=None, **kw) -> int:
        if price <= 0:
            return 0
        if market_data is None or len(market_data) < self.lookback:
            return int(portfolio_value * 0.1 / price / 100) * 100
        returns = market_data["close"].pct_change().dropna().tail(self.lookback)
        if len(returns) == 0 or returns.std() == 0:
            return 0
        realized_vol = returns.std()
        # 仓位 = 目标波动 / 实现波动
        weight = self.target_vol / realized_vol
        weight = max(0, min(1, weight))
        amount = portfolio_value * weight
        return int(amount / price / 100) * 100


# ===== 4. 回撤控制 =====


class DrawdownController:
    """回撤控制器（v2.7 risk 子模块）"""

    def __init__(
        self,
        max_drawdown_pct: float = 0.15,
        consecutive_loss_limit: int = 3,
        cooldown_days: int = 5,
    ):
        self.max_drawdown_pct = max_drawdown_pct
        self.consecutive_loss_limit = consecutive_loss_limit
        self.cooldown_days = cooldown_days
        self.peak_value = 0.0
        self.consecutive_losses = 0
        self.is_cooling_down = False
        self.cooldown_end_date: Optional[pd.Timestamp] = None
        self.last_max_drawdown: float = 0.0

    def check(self, equity_curve: pd.Series) -> Tuple[bool, str]:
        """检查当前最大回撤是否超限

        Returns:
            (是否超限, 原因)
        """
        if equity_curve is None or len(equity_curve) == 0:
            return False, "无权益曲线"

        peak = equity_curve.cummax()
        drawdown = (equity_curve - peak) / peak
        max_dd = float(drawdown.min()) if len(drawdown) > 0 else 0.0
        self.last_max_drawdown = abs(max_dd)
        if abs(max_dd) >= self.max_drawdown_pct:
            return True, f"最大回撤 {abs(max_dd)*100:.2f}% 超限 {self.max_drawdown_pct*100:.0f}%"
        return False, f"最大回撤 {abs(max_dd)*100:.2f}%，未超限"

    def update(self, portfolio_value: float, current_date: pd.Timestamp) -> None:
        """更新组合状态"""
        self.peak_value = max(self.peak_value, portfolio_value)
        # 冷却期到期
        if self.is_cooling_down and self.cooldown_end_date:
            if current_date >= self.cooldown_end_date:
                self.is_cooling_down = False
                self.cooldown_end_date = None

    def allow_new_entry(self) -> bool:
        """是否允许新开仓"""
        if self.is_cooling_down:
            return False
        # 检查回撤
        return True

    def on_loss(self, current_date: pd.Timestamp) -> bool:
        """记录一次亏损，返回是否进入冷却期"""
        self.consecutive_losses += 1
        if self.consecutive_losses >= self.consecutive_loss_limit:
            was_cooling = self.is_cooling_down
            self.is_cooling_down = True
            self.cooldown_end_date = current_date + pd.Timedelta(days=self.cooldown_days)
            return not was_cooling  # 仅在刚进入冷却期时返回 True
        return False

    def on_win(self) -> None:
        self.consecutive_losses = 0

    def get_status(self) -> Dict[str, Any]:
        return {
            "peak_value": self.peak_value,
            "consecutive_losses": self.consecutive_losses,
            "is_cooling_down": self.is_cooling_down,
            "cooldown_end": str(self.cooldown_end_date) if self.cooldown_end_date else None,
        }


# ===== 5. 集中度控制 =====


class ConcentrationController:
    """集中度控制器（v2.7 risk 子模块）"""

    def __init__(
        self,
        max_single_position: float = 0.30,
        max_sector_exposure: float = 0.50,
        max_correlation: float = 0.80,
    ):
        self.max_single_position = max_single_position
        self.max_sector_exposure = max_sector_exposure
        self.max_correlation = max_correlation
        self.last_exposures: Dict[str, float] = {}

    def check(
        self,
        positions: Dict[str, float],
        sector_map: Optional[Dict[str, str]] = None,
    ) -> Tuple[bool, str]:
        """批量检查集中度

        Args:
            positions: {code: market_value}
            sector_map: {code: sector_name}

        Returns:
            (是否超限, 原因)
        """
        sector_map = sector_map or {}
        total = sum(max(0.0, v) for v in positions.values())
        if total <= 0:
            return False, "无持仓"

        self.last_exposures = {k: v / total for k, v in positions.items() if v > 0}

        # 单股超限
        for code, value in positions.items():
            if value <= 0:
                continue
            pct = value / total
            if pct > self.max_single_position:
                return True, f"单股 {code} 仓位 {pct*100:.1f}% 超限 {self.max_single_position*100:.0f}%"

        # 行业超限
        sector_totals: Dict[str, float] = {}
        for code, value in positions.items():
            if value <= 0:
                continue
            sector = sector_map.get(code, "unknown")
            sector_totals[sector] = sector_totals.get(sector, 0.0) + value

        for sector, sec_total in sector_totals.items():
            pct = sec_total / total
            if pct > self.max_sector_exposure:
                return True, f"行业 {sector} 敞口 {pct*100:.1f}% 超限 {self.max_sector_exposure*100:.0f}%"

        return False, "通过"

    def check_position(
        self,
        code: str,
        position_value: float,
        total_value: float,
        positions: Dict[str, PositionInfo],
    ) -> Tuple[bool, str]:
        """检查单笔仓位是否超限

        Returns:
            (是否超限, 原因)  — 与 check() 方法保持一致
        """
        if total_value <= 0:
            return True, "无组合价值，拒绝开仓"
        if position_value / total_value > self.max_single_position:
            return True, f"单股 {code} 仓位超限 {self.max_single_position*100:.0f}%"
        return False, "通过"


# ===== 6. 风险指标 =====


class RiskMetrics:
    """风险指标计算器（v2.7 risk 子模块）"""

    @staticmethod
    def sharpe(returns: pd.Series, annual: int = 252) -> float:
        if returns.std() == 0 or len(returns) < 2:
            return 0.0
        return float(returns.mean() / returns.std() * (annual ** 0.5))

    @staticmethod
    def sortino(returns: pd.Series, annual: int = 252) -> float:
        downside = returns[returns < 0]
        if len(downside) == 0 or downside.std() == 0:
            return 0.0
        return float(returns.mean() / downside.std() * (annual ** 0.5))

    @staticmethod
    def max_drawdown(equity: pd.Series) -> float:
        if len(equity) == 0:
            return 0.0
        return float(((equity - equity.cummax()) / equity.cummax()).min())

    @staticmethod
    def calmar(returns: pd.Series, equity: pd.Series, annual: int = 252) -> float:
        if len(returns) == 0 or len(equity) == 0:
            return 0.0
        annual_return = returns.mean() * annual
        mdd = abs(RiskMetrics.max_drawdown(equity))
        return float(annual_return / mdd) if mdd > 0 else 0.0

    @staticmethod
    def calculate_all(returns: pd.Series, equity: Optional[pd.Series] = None) -> Dict[str, float]:
        if equity is None:
            equity = (1 + returns).cumprod()
        return {
            "sharpe_ratio": RiskMetrics.sharpe(returns),
            "sortino_ratio": RiskMetrics.sortino(returns),
            "max_drawdown": RiskMetrics.max_drawdown(equity),
            "calmar_ratio": RiskMetrics.calmar(returns, equity),
            "volatility": float(returns.std() * (252 ** 0.5)) if len(returns) > 1 else 0.0,
            "total_return": float((equity.iloc[-1] - 1) if len(equity) > 0 else 0.0),
        }


# ===== 风控门面（RiskManager）=====


RiskEventCallback = Callable[[str, Dict[str, Any]], None]

# 风控事件类型常量
RISK_EVENT_STOP_LOSS = "stop_loss"
RISK_EVENT_TAKE_PROFIT = "take_profit"
RISK_EVENT_PARTIAL_TAKE_PROFIT = "partial_take_profit"
RISK_EVENT_DRAWDOWN = "drawdown_limit"
RISK_EVENT_COOLDOWN = "cooldown"


class RiskManager:
    """风控门面（v2.7 risk 独立领域服务）

    职责：
    1. 止损：固定 / 移动 / ATR / 时间
    2. 止盈：固定 / 移动 / 分批
    3. 仓位：固定 / 凯利 / 波动率目标
    4. 回撤：最大回撤 + 连续亏损冷却
    5. 集中度：单股/行业敞口
    6. 事件回调：暴露给 alert/event_bus
    """

    def __init__(self, profile: Optional[RiskProfile] = None):
        self.profile = profile or RiskProfile()
        self.positions: Dict[str, PositionInfo] = {}

        # 子模块
        self._init_stop_loss()
        self._init_take_profit()
        self._init_position_sizer()
        self.drawdown_control = DrawdownController(
            max_drawdown_pct=self.profile.drawdown.max_drawdown_pct,
            consecutive_loss_limit=self.profile.drawdown.consecutive_loss_limit,
            cooldown_days=self.profile.drawdown.cooldown_days,
        )
        self.concentration_control = ConcentrationController(
            max_single_position=self.profile.concentration.max_single_position,
            max_sector_exposure=self.profile.concentration.max_sector_exposure,
            max_correlation=self.profile.concentration.max_correlation,
        )

        # 状态
        self.portfolio_value = 0.0
        self.peak_value = 0.0

        # 事件回调
        self._risk_event_callbacks: List[RiskEventCallback] = []

    # ────────── 子模块初始化 ──────────

    def _init_stop_loss(self):
        rule = self.profile.stop_loss
        if rule.type == StopLossType.FIXED:
            self.stop_loss: StopLossStrategy = FixedStopLoss(rule.pct)
        elif rule.type == StopLossType.TRAILING:
            self.stop_loss = TrailingStopLoss(rule.trailing_pct)
        elif rule.type == StopLossType.ATR:
            self.stop_loss = ATRStopLoss(rule.atr_multiplier)
        elif rule.type == StopLossType.TIME:
            self.stop_loss = TimeStopLoss(rule.time_stop_days)
        else:
            self.stop_loss = FixedStopLoss(rule.pct)

    def _init_take_profit(self):
        rule = self.profile.take_profit
        if rule.type == TakeProfitType.FIXED:
            self.take_profit: TakeProfitStrategy = FixedTakeProfit(rule.pct)
        elif rule.type == TakeProfitType.TRAILING:
            self.take_profit = TrailingTakeProfit(rule.trailing_pct)
        elif rule.type == TakeProfitType.PARTIAL:
            self.take_profit = PartialTakeProfit(rule.partial_levels, rule.partial_pcts)
        else:
            self.take_profit = FixedTakeProfit(rule.pct)

    def _init_position_sizer(self):
        rule = self.profile.position_size
        if rule.type == PositionSizerType.FIXED:
            self.position_sizer: PositionSizer = FixedPositionSizer(rule.fixed_pct)
        elif rule.type == PositionSizerType.KELLY:
            self.position_sizer = KellyPositionSizer(rule.kelly_fraction)
        elif rule.type == PositionSizerType.VOLATILITY:
            self.position_sizer = VolatilityPositionSizer(rule.volatility_target)
        else:
            self.position_sizer = FixedPositionSizer(rule.fixed_pct)

    # ────────── 事件回调 ──────────

    def on_risk_event(self, callback: RiskEventCallback) -> Callable[[], None]:
        """注册风控事件回调"""
        self._risk_event_callbacks.append(callback)

        def unsubscribe() -> None:
            if callback in self._risk_event_callbacks:
                self._risk_event_callbacks.remove(callback)
        return unsubscribe

    def _emit_risk_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        """触发风控事件（异常隔离）"""
        for cb in list(self._risk_event_callbacks):
            try:
                cb(event_type, payload)
            except Exception as e:  # noqa: BLE001
                logger.warning(f"risk event callback raised: {e}")

    # ────────── 持仓管理 ──────────

    def check_entry(
        self,
        code: str,
        name: str,
        price: float,
        shares: int,
        current_date: pd.Timestamp,
        market_data: Optional[pd.DataFrame] = None,
    ) -> Tuple[bool, int, str]:
        """检查是否允许开仓"""
        if self.drawdown_control.is_cooling_down:
            return False, 0, f"冷却期至 {self.drawdown_control.cooldown_end_date}"
        if code in self.positions:
            return False, 0, f"已持有 {code}"

        # 仓位建议
        suggested = self.position_sizer.calculate(self.portfolio_value, price, market_data)
        shares = min(shares, suggested) if suggested > 0 else shares

        # 集中度
        position_value = price * shares
        is_exceeded, reason = self.concentration_control.check_position(
            code, position_value, self.portfolio_value, self.positions,
        )
        if is_exceeded:
            return False, 0, reason

        # 登记持仓
        self.positions[code] = PositionInfo(
            code=code, name=name,
            entry_price=price, entry_date=str(current_date),
            shares=shares, cost=position_value,
            current_price=price, highest_price=price, lowest_price=price,
        )
        return True, shares, "通过"

    def check_exit(
        self,
        code: str,
        current_price: float,
        current_date: pd.Timestamp,
        market_data: Optional[pd.DataFrame] = None,
    ) -> Tuple[RiskAction, str]:
        """检查是否需要平仓"""
        pos = self.positions.get(code)
        if pos is None:
            return RiskAction.HOLD, "无持仓"

        pos.current_price = current_price
        pos.highest_price = max(pos.highest_price, current_price)
        pos.lowest_price = min(pos.lowest_price, current_price)
        if pos.entry_date:
            pos.holding_days = (current_date - pd.Timestamp(pos.entry_date)).days
        pos.unrealized_pnl = (current_price - pos.entry_price) * pos.shares
        pos.unrealized_pnl_pct = (
            (current_price - pos.entry_price) / pos.entry_price
            if pos.entry_price > 0 else 0.0
        )

        # 1. 止损
        if self.profile.stop_loss_enabled:
            should_stop, stop_reason = self.stop_loss.check(
                entry_price=pos.entry_price,
                current_price=current_price,
                highest_price=pos.highest_price,
                holding_days=pos.holding_days,
                market_data=market_data,
            )
            if should_stop:
                self._emit_risk_event(RISK_EVENT_STOP_LOSS, {
                    "code": code, "name": pos.name,
                    "entry_price": pos.entry_price, "current_price": current_price,
                    "pnl_pct": pos.unrealized_pnl_pct,
                    "shares": pos.shares, "date": str(current_date),
                    "reason": stop_reason,
                })
                return RiskAction.CLOSE, f"止损: {stop_reason}"

        # 2. 止盈
        if self.profile.take_profit_enabled:
            tp_action, tp_reason = self.take_profit.check(
                entry_price=pos.entry_price,
                current_price=current_price,
                highest_price=pos.highest_price,
                shares=pos.shares,
                executed=pos.take_profit_executed,
            )
            if tp_action == "close":
                self._emit_risk_event(RISK_EVENT_TAKE_PROFIT, {
                    "code": code, "name": pos.name,
                    "entry_price": pos.entry_price, "current_price": current_price,
                    "pnl_pct": pos.unrealized_pnl_pct,
                    "shares": pos.shares, "date": str(current_date),
                    "reason": tp_reason,
                })
                return RiskAction.CLOSE, f"止盈: {tp_reason}"
            elif tp_action == "reduce":
                self._emit_risk_event(RISK_EVENT_PARTIAL_TAKE_PROFIT, {
                    "code": code, "name": pos.name,
                    "entry_price": pos.entry_price, "current_price": current_price,
                    "pnl_pct": pos.unrealized_pnl_pct,
                    "shares": pos.shares, "date": str(current_date),
                    "reason": tp_reason,
                })
                return RiskAction.REDUCE, f"部分止盈: {tp_reason}"

        return RiskAction.HOLD, "继续持有"

    def update_portfolio(self, portfolio_value: float, current_date: pd.Timestamp) -> None:
        """更新组合价值"""
        self.portfolio_value = portfolio_value
        self.peak_value = max(self.peak_value, portfolio_value)
        self.drawdown_control.update(portfolio_value, current_date)

        # 回撤超限事件
        if self.peak_value > 0:
            dd = (self.peak_value - portfolio_value) / self.peak_value
            if dd >= self.profile.drawdown.max_drawdown_pct:
                self._emit_risk_event(RISK_EVENT_DRAWDOWN, {
                    "portfolio_value": portfolio_value,
                    "peak_value": self.peak_value,
                    "drawdown_pct": dd,
                    "date": str(current_date),
                })

    def on_trade_closed(self, code: str, pnl: float, current_date: pd.Timestamp) -> None:
        """交易关闭回调"""
        if code in self.positions:
            del self.positions[code]
        if pnl < 0:
            just_entered = self.drawdown_control.on_loss(current_date)
            if just_entered:
                self._emit_risk_event(RISK_EVENT_COOLDOWN, {
                    "consecutive_losses": self.drawdown_control.consecutive_losses,
                    "cooldown_end_date": str(self.drawdown_control.cooldown_end_date),
                    "date": str(current_date),
                })
        else:
            self.drawdown_control.on_win()

    # ────────── 风险指标 ──────────

    def get_risk_metrics(self, returns: pd.Series) -> Dict[str, float]:
        return RiskMetrics.calculate_all(returns)

    def get_status(self) -> Dict[str, Any]:
        return {
            "portfolio_value": self.portfolio_value,
            "peak_value": self.peak_value,
            "current_drawdown": (
                (self.peak_value - self.portfolio_value) / self.peak_value
                if self.peak_value > 0 else 0.0
            ),
            "position_count": len(self.positions),
            "positions": {
                code: {
                    "name": pos.name,
                    "entry_price": pos.entry_price,
                    "current_price": pos.current_price,
                    "pnl_pct": pos.unrealized_pnl_pct,
                    "holding_days": pos.holding_days,
                }
                for code, pos in self.positions.items()
            },
            "consecutive_losses": self.drawdown_control.consecutive_losses,
            "is_cooling_down": self.drawdown_control.is_cooling_down,
            "cooldown_end": (
                str(self.drawdown_control.cooldown_end_date)
                if self.drawdown_control.cooldown_end_date else None
            ),
            "drawdown_status": self.drawdown_control.get_status(),
        }
