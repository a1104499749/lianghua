"""
策略基类 - 所有策略必须继承此类
定义统一接口，支持参数化、回测、信号生成
集成A股交易规则: T+1、涨跌停、交易成本、基准对比
"""
import logging
from abc import ABC, abstractmethod
from typing import Dict, List, Optional
import pandas as pd
import numpy as np

from core.market_rules import MarketRules, TPlus1Tracker, enrich_kline_with_market_info
from risk.risk_manager import RiskManager, RiskConfig, RiskAction

logger = logging.getLogger(__name__)


class BaseStrategy(ABC):
    """策略基类"""

    # 子类必须覆盖
    name: str = "base"
    description: str = ""
    version: str = "1.0"

    # 参数定义（用于前端自动生成参数表单）
    param_schema: Dict[str, dict] = {}
    # 示例: {"fast": {"type": "int", "default": 10, "min": 2, "max": 250, "label": "快线周期"}}

    def __init__(self, params: dict = None):
        """
        Args:
            params: 策略参数，未提供则使用 default_params()
        """
        self.params = {**self.default_params(), **(params or {})}
        self._validate_params()

    @abstractmethod
    def default_params(self) -> dict:
        """返回默认参数"""
        return {}

    @abstractmethod
    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        生成交易信号

        Args:
            df: K线数据，至少包含 close, volume 列

        Returns:
            添加了 signal 列的 DataFrame
            signal: 1=买入, -1=卖出, 0=无信号
        """
        pass

    def backtest(
        self,
        df: pd.DataFrame,
        initial_capital: float = 1_000_000,
        commission: float = None,
        stamp_tax: float = None,
        position_size: float = 0.5,
        code: str = "",
        name: str = "",
        apply_market_rules: bool = True,
        risk_config: Optional[RiskConfig] = None,
        enable_risk_management: bool = True,
    ) -> dict:
        """
        运行回测 (集成A股交易规则)

        Args:
            df: K线数据
            initial_capital: 初始资金
            commission: 佣金费率 (None则使用MarketRules默认值)
            stamp_tax: 印花税率 (None则使用MarketRules默认值)
            position_size: 单次仓位比例
            code: 股票代码 (用于涨跌停/T+1判断)
            name: 股票名称 (用于ST判断)
            apply_market_rules: 是否应用A股规则 (T+1/涨跌停/精确成本)
            risk_config: 风控配置 (None则使用默认配置)
            enable_risk_management: 是否启用风控管理

        Returns:
            {
                "strategy": str,
                "params": dict,
                "total_trades": int,
                "win_trades": int,
                "lose_trades": int,
                "win_rate": float,
                "total_return": float,
                "max_drawdown": float,
                "sharpe_ratio": float,
                "sortino_ratio": float,
                "calmar_ratio": float,
                "final_equity": float,
                "equity_curve": list,
                "trades": list,
                "market_rules_applied": bool,
            }
        """
        df = self.generate_signals(df.copy())

        # 添加市场规则信息 (涨跌停价等)
        if apply_market_rules and code:
            df = enrich_kline_with_market_info(df, code, name)

        capital = initial_capital
        position = 0
        entry_price = 0
        entry_date = ""
        trades = []
        equity_curve = []
        max_equity = initial_capital
        max_drawdown = 0.0

        # T+1 追踪器
        t1_tracker = TPlus1Tracker() if apply_market_rules else None

        # 风控管理器
        risk_manager = None
        if enable_risk_management:
            risk_manager = RiskManager(risk_config or RiskConfig())

        for i in range(len(df)):
            row = df.iloc[i]
            sig = row.get("signal", 0)
            price = row["close"]
            prev_close = row.get("prev_close", row.get("close", 0))
            time_val = str(row.get("time_key", row.get("time", "")))

            # 更新风控状态
            if risk_manager:
                current_equity = capital + position * price
                risk_manager.update_portfolio(current_equity, pd.Timestamp(time_val))

            # ===== 买入逻辑 =====
            if sig > 0 and position == 0:
                # 涨停检查: 涨停时无法买入
                if apply_market_rules and code:
                    if not MarketRules.can_buy(price, prev_close, code, name):
                        # 涨停，跳过买入
                        pass
                    else:
                        # 风控检查
                        if risk_manager:
                            allowed, adjusted_shares, reason = risk_manager.check_entry(
                                code=code,
                                name=name,
                                price=price,
                                shares=0,  # 先用0，后面用风控计算的仓位
                                current_date=pd.Timestamp(time_val),
                                market_data=df.iloc[:i+1] if i >= 20 else None
                            )
                            if not allowed:
                                continue  # 风控拒绝开仓

                            # 使用风控计算的仓位
                            shares = adjusted_shares
                        else:
                            # 计算可买股数
                            buy_amount = capital * position_size
                            shares = MarketRules.calc_lot_shares(buy_amount, price, "buy")

                        if shares > 0:
                            # 精确交易成本
                            cost_info = MarketRules.calc_buy_cost(price, shares, code)
                            total_cost = cost_info["total_cost"]
                            if total_cost <= capital:
                                capital -= total_cost
                                position = shares
                                entry_price = price
                                entry_date = time_val
                                if t1_tracker:
                                    t1_tracker.record_buy(code, time_val)
                else:
                    # 无规则模式 (向后兼容)
                    buy_amount = capital * position_size
                    shares = int(buy_amount / (price * 100)) * 100
                    if shares > 0:
                        comm = commission if commission is not None else 0.0003
                        cost = shares * price * (1 + comm)
                        if cost <= capital:
                            capital -= cost
                            position = shares
                            entry_price = price
                            entry_date = time_val

            # ===== 卖出逻辑 =====
            elif sig < 0 and position > 0:
                can_sell = True

                # T+1 检查: 买入当日不能卖出
                if apply_market_rules and t1_tracker:
                    if not t1_tracker.can_sell(code, time_val):
                        can_sell = False

                # 跌停检查: 跌停时无法卖出
                if can_sell and apply_market_rules and code:
                    if not MarketRules.can_sell(price, prev_close, code, name):
                        can_sell = False

                if can_sell:
                    if apply_market_rules and code:
                        # 精确交易成本
                        cost_info = MarketRules.calc_sell_cost(price, position, code)
                        net_revenue = cost_info["net_revenue"]
                        total_fee = cost_info["total_fee"]
                    else:
                        comm = commission if commission is not None else 0.0003
                        stax = stamp_tax if stamp_tax is not None else 0.001
                        net_revenue = position * price * (1 - comm - stax)
                        total_fee = position * price * (comm + stax)

                    pnl = net_revenue - position * entry_price
                    capital += net_revenue

                    trades.append({
                        "entry_price": entry_price,
                        "entry_time": entry_date,
                        "exit_price": price,
                        "exit_time": time_val,
                        "shares": position,
                        "pnl": pnl,
                        "fee": total_fee,
                        "return_pct": (price - entry_price) / entry_price if entry_price > 0 else 0,
                        "win": pnl > 0,
                        "exit_reason": "signal",
                    })

                    if risk_manager:
                        risk_manager.on_trade_closed(code, pnl, pd.Timestamp(time_val))
                    position = 0
                    entry_price = 0
                    entry_date = ""

            # ===== 风控检查: 止损/止盈 =====
            if risk_manager and position > 0:
                risk_action, risk_reason = risk_manager.check_exit(
                    code=code,
                    current_price=price,
                    current_date=pd.Timestamp(time_val),
                    market_data=df.iloc[max(0, i-20):i+1] if i >= 14 else None
                )

                if risk_action == RiskAction.CLOSE:
                    # 触发止损/止盈，强制平仓
                    if apply_market_rules and code:
                        can_sell_risk = True
                        if t1_tracker and not t1_tracker.can_sell(code, time_val):
                            can_sell_risk = False
                        if can_sell_risk and not MarketRules.can_sell(price, prev_close, code, name):
                            can_sell_risk = False

                        if can_sell_risk:
                            cost_info = MarketRules.calc_sell_cost(price, position, code)
                            net_revenue = cost_info["net_revenue"]
                            total_fee = cost_info["total_fee"]
                        else:
                            can_sell_risk = False
                    else:
                        can_sell_risk = True
                        comm = commission if commission is not None else 0.0003
                        stax = stamp_tax if stamp_tax is not None else 0.001
                        net_revenue = position * price * (1 - comm - stax)
                        total_fee = position * price * (comm + stax)

                    if can_sell_risk:
                        pnl = net_revenue - position * entry_price
                        capital += net_revenue

                        trades.append({
                            "entry_price": entry_price,
                            "entry_time": entry_date,
                            "exit_price": price,
                            "exit_time": time_val,
                            "shares": position,
                            "pnl": pnl,
                            "fee": total_fee,
                            "return_pct": (price - entry_price) / entry_price if entry_price > 0 else 0,
                            "win": pnl > 0,
                            "exit_reason": risk_reason,
                        })

                        risk_manager.on_trade_closed(code, pnl, pd.Timestamp(time_val))
                        position = 0
                        entry_price = 0
                        entry_date = ""

            # ===== 记录权益 =====
            equity = capital + position * price
            equity_curve.append({"time": time_val, "equity": equity})
            max_equity = max(max_equity, equity)
            dd = (max_equity - equity) / max_equity if max_equity > 0 else 0
            max_drawdown = max(max_drawdown, dd)

        # ===== 统计 =====
        win_trades = sum(1 for t in trades if t["win"])
        lose_trades = len(trades) - win_trades
        final_equity = capital + (position * df["close"].iloc[-1] if position > 0 else 0)
        total_return = (final_equity - initial_capital) / initial_capital

        # 夏普比率 (年化)
        daily_equity = [e["equity"] for e in equity_curve]
        if len(daily_equity) >= 2:
            daily_returns = np.diff(daily_equity) / np.array(daily_equity[:-1])
            if len(daily_returns) > 1 and np.std(daily_returns, ddof=1) > 1e-10:
                sharpe = (np.mean(daily_returns) * 252 - 0.03) / (np.std(daily_returns, ddof=1) * np.sqrt(252))
            else:
                sharpe = 0.0

            # 索提诺比率 (只考虑下行风险)
            downside_returns = daily_returns[daily_returns < 0]
            if len(downside_returns) > 1:
                downside_std = np.std(downside_returns, ddof=1)
                sortino = (np.mean(daily_returns) * 252 - 0.03) / (downside_std * np.sqrt(252)) if downside_std > 1e-10 else 0.0
            else:
                sortino = 0.0
        else:
            sharpe = 0.0
            sortino = 0.0

        # 卡尔马比率 = 年化收益 / 最大回撤
        annual_return = (1 + total_return) ** (252 / max(len(equity_curve), 1)) - 1
        calmar = annual_return / max_drawdown if max_drawdown > 1e-10 else 0.0

        # 风控统计
        risk_triggered_count = sum(1 for t in trades if t.get("exit_reason", "").startswith(("止损", "止盈", "部分止盈")))
        stop_loss_count = sum(1 for t in trades if "止损" in t.get("exit_reason", ""))
        take_profit_count = sum(1 for t in trades if "止盈" in t.get("exit_reason", ""))

        return {
            "strategy": self.name,
            "params": self.params,
            "total_trades": len(trades),
            "win_trades": win_trades,
            "lose_trades": lose_trades,
            "win_rate": win_trades / len(trades) if trades else 0,
            "total_return": total_return,
            "annual_return": annual_return,
            "max_drawdown": max_drawdown,
            "sharpe_ratio": sharpe,
            "sortino_ratio": sortino,
            "calmar_ratio": calmar,
            "final_equity": final_equity,
            "equity_curve": equity_curve,
            "trades": trades,
            "market_rules_applied": apply_market_rules and bool(code),
            "risk_management": {
                "enabled": enable_risk_management and risk_manager is not None,
                "risk_triggered_count": risk_triggered_count,
                "stop_loss_count": stop_loss_count,
                "take_profit_count": take_profit_count,
                "status": risk_manager.get_status() if risk_manager else None,
            },
        }

    def describe(self) -> dict:
        """返回策略描述（用于前端展示）"""
        return {
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "params": self.params,
            "param_schema": self.param_schema,
        }

    def _validate_params(self):
        """校验参数范围"""
        for key, schema in self.param_schema.items():
            if key not in self.params:
                continue
            val = self.params[key]
            if "min" in schema and val < schema["min"]:
                logger.warning(f"参数 {key}={val} 小于最小值 {schema['min']}，已修正")
                self.params[key] = schema["min"]
            if "max" in schema and val > schema["max"]:
                logger.warning(f"参数 {key}={val} 大于最大值 {schema['max']}，已修正")
                self.params[key] = schema["max"]

    @staticmethod
    def _empty_result() -> dict:
        return {
            "strategy": "",
            "params": {},
            "total_trades": 0,
            "win_trades": 0,
            "lose_trades": 0,
            "win_rate": 0,
            "total_return": 0,
            "max_drawdown": 0,
            "sharpe_ratio": 0,
            "final_equity": 0,
            "equity_curve": [],
            "trades": [],
        }
