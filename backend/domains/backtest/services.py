"""
回测领域服务（v2.6 DDD domains/backtest/services.py）

回测引擎门面，封装具体回测逻辑（DDD 纯净版）。
- 简化但完整的 BacktestEngine，可处理单标的单策略
- BenchmarkComparator：策略 vs 基准对比
- PnLReportGenerator：PnL 报告生成
- v2.6: 注入 TransactionCostModel（BE-01 闭环）

策略部分委托给 strategies/（保留旧路径调用是允许的，因为 strategies/ 本身就是 DDD 风格的代码），
但本文件内联了核心回测主循环，不引用 core/backtest_engine.py。
"""
from __future__ import annotations

import math
from datetime import datetime
from typing import Dict, List, Optional, Any, Sequence

import numpy as np
import pandas as pd

from domains.market_data.services import MarketRules
from .entities import Backtest, EquityCurve, Trade
from .transaction_cost import TransactionCostModel


# ────────── 基准对比 ──────────


class BenchmarkComparator:
    """策略 vs 基准对比器"""

    @staticmethod
    def compare(
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series,
    ) -> Dict[str, float]:
        """计算 alpha / beta / 信息比率

        Args:
            strategy_returns: 策略日收益率序列
            benchmark_returns: 基准日收益率序列
        """
        s = strategy_returns.dropna()
        b = benchmark_returns.dropna()
        common = s.index.intersection(b.index)
        if len(common) < 5:
            return {"alpha": 0.0, "beta": 0.0, "ir": 0.0, "excess_return": 0.0}

        s = s.loc[common]
        b = b.loc[common]

        # 协方差/方差
        cov = s.cov(b)
        var = b.var()
        beta = cov / var if var > 0 else 0.0

        # alpha = 平均超额收益
        excess = s - b
        alpha = excess.mean() * 252

        # IR = 超额收益均值 / 超额收益标准差
        excess_std = excess.std()
        ir = (excess.mean() / excess_std) * math.sqrt(252) if excess_std > 0 else 0.0

        return {
            "alpha": float(alpha),
            "beta": float(beta),
            "ir": float(ir),
            "excess_return": float(excess.sum()),
        }


# ────────── PnL 报告生成 ──────────


class PnLReportGenerator:
    """PnL 报告生成器（DDD 纯净版）"""

    @staticmethod
    def summary(trades: List[Trade], equity_curve: Optional[EquityCurve] = None) -> Dict[str, Any]:
        """生成汇总报告

        Args:
            trades: 交易列表
            equity_curve: 权益曲线
        """
        if not trades:
            return {
                "total_trades": 0,
                "win_trades": 0,
                "win_rate": 0.0,
                "total_pnl": 0.0,
                "avg_pnl": 0.0,
                "profit_factor": 0.0,
                "max_consecutive_wins": 0,
                "max_consecutive_losses": 0,
            }

        wins = [t for t in trades if t.pnl > 0]
        losses = [t for t in trades if t.pnl < 0]
        total_pnl = sum(t.pnl for t in trades)
        total_win = sum(t.pnl for t in wins)
        total_loss = abs(sum(t.pnl for t in losses))

        # 最大连胜/连败
        max_wins, max_losses, cur_w, cur_l = 0, 0, 0, 0
        for t in trades:
            if t.pnl > 0:
                cur_w += 1
                cur_l = 0
                max_wins = max(max_wins, cur_w)
            else:
                cur_l += 1
                cur_w = 0
                max_losses = max(max_losses, cur_l)

        return {
            "total_trades": len(trades),
            "win_trades": len(wins),
            "loss_trades": len(losses),
            "win_rate": len(wins) / len(trades) if trades else 0.0,
            "total_pnl": total_pnl,
            "avg_pnl": total_pnl / len(trades),
            "avg_win": total_win / len(wins) if wins else 0.0,
            "avg_loss": -total_loss / len(losses) if losses else 0.0,
            "profit_factor": total_win / total_loss if total_loss > 0 else float("inf"),
            "max_consecutive_wins": max_wins,
            "max_consecutive_losses": max_losses,
        }

    @staticmethod
    def to_html(report: Dict[str, Any], title: str = "PnL Report") -> str:
        """生成 HTML 报告（不依赖 quantstats，纯 DDD 渲染）"""
        rows = "".join(
            f"<tr><td>{k}</td><td>{v}</td></tr>"
            for k, v in report.items()
        )
        return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{title}</title>
<style>body{{font-family:sans-serif;padding:20px;}}table{{border-collapse:collapse;}}td{{padding:6px 12px;border:1px solid #ddd;}}</style>
</head><body><h1>{title}</h1>
<table>{rows}</table>
</body></html>"""


# ────────── 回测引擎 ──────────


class BacktestEngine:
    """回测引擎门面（DDD 纯净实现）

    设计：
    1. 单标的单策略
    2. 交易成本由 MarketRules 统一计算
    3. 输出标准化的 Backtest 实体
    """

    def __init__(
        self,
        initial_capital: float = 1_000_000,
        cost_model: Optional[TransactionCostModel] = None,
    ):
        """初始化回测引擎

        Args:
            initial_capital: 初始资金
            cost_model: 交易成本模型（默认 A 股标准：0.1% 滑点 + 万3佣金 + 千1印花税）
        """
        self.initial_capital = initial_capital
        self.cost_model = cost_model or TransactionCostModel.default()

    def run(
        self,
        df: pd.DataFrame,
        signal_fn,
        code: str = "",
        name: str = "",
        strategy_name: str = "custom",
        kline_type: str = "K_DAY",
    ) -> Backtest:
        """执行回测

        Args:
            df: K 线 DataFrame
            signal_fn: 信号函数，签名 ``(df) -> Series``，1=买入，-1=卖出，0=持有
            code: 股票代码
            name: 股票名称
            strategy_name: 策略名
            kline_type: K线周期
        """
        if df is None or len(df) == 0:
            return Backtest(
                strategy_name=strategy_name, code=code, kline_type=kline_type,
                start_date="", end_date="",
                initial_capital=self.initial_capital,
                final_capital=self.initial_capital,
            )

        signals = signal_fn(df)
        cash = self.initial_capital
        position_shares = 0
        entry_price = 0.0
        equity_list = []
        time_list = []
        drawdown_list = []
        trades: List[Trade] = []
        peak = self.initial_capital

        for i, (idx, row) in enumerate(df.iterrows()):
            price = float(row["close"])
            time_key = str(row.get("time_key", idx))
            sig = int(signals.iloc[i]) if i < len(signals) else 0

            # 评估持仓价值
            equity = cash + position_shares * price
            peak = max(peak, equity)
            dd = (equity - peak) / peak if peak > 0 else 0
            equity_list.append(equity)
            time_list.append(time_key)
            drawdown_list.append(dd)

            # 信号处理
            if sig == 1 and position_shares == 0 and cash > 0:
                # 买入（v2.6: 使用 TransactionCostModel）
                shares = MarketRules.calc_lot_shares(cash, price, "buy")
                if shares > 0:
                    cost_bd = self.cost_model.calc_trade(
                        price=price, shares=shares, side="buy",
                        is_shanghai=MarketRules.is_shanghai(code or "SH.000000"),
                        df=df, idx=i, volume=shares,
                    )
                    cash += cost_bd.net_cash_flow  # 净现金流（负数）
                    position_shares = shares
                    entry_price = cost_bd.executed_price
                    trades.append(Trade(
                        code=code, entry_date=time_key, entry_price=cost_bd.executed_price,
                        shares=shares, side="long",
                        fee=cost_bd.total_fee,
                        reason="signal_buy",
                    ))
            elif sig == -1 and position_shares > 0:
                # 卖出（v2.6: 使用 TransactionCostModel）
                cost_bd = self.cost_model.calc_trade(
                    price=price, shares=position_shares, side="sell",
                    is_shanghai=MarketRules.is_shanghai(code or "SH.000000"),
                    df=df, idx=i, volume=position_shares,
                )
                cash += cost_bd.net_cash_flow  # 净现金流（正数）
                pnl = cost_bd.net_cash_flow - position_shares * entry_price
                pnl_pct = pnl / (position_shares * entry_price) if entry_price > 0 else 0
                if trades:
                    trades[-1] = Trade(
                        code=trades[-1].code,
                        entry_date=trades[-1].entry_date,
                        entry_price=trades[-1].entry_price,
                        exit_date=time_key, exit_price=cost_bd.executed_price,
                        shares=position_shares, side="long",
                        pnl=pnl, pnl_pct=pnl_pct,
                        fee=cost_bd.total_fee,
                        reason=trades[-1].reason,
                    )
                position_shares = 0
                entry_price = 0.0

        final_capital = cash + position_shares * float(df["close"].iloc[-1])
        total_return = (final_capital - self.initial_capital) / self.initial_capital
        win_trades = sum(1 for t in trades if t.pnl > 0)
        total_trades = len(trades)
        max_dd = min(drawdown_list) if drawdown_list else 0.0

        # 简单夏普
        returns = pd.Series(equity_list).pct_change().dropna()
        sharpe = (returns.mean() / returns.std() * math.sqrt(252)) if returns.std() > 0 else 0.0

        equity_curve = EquityCurve(
            time_key=time_list, equity=equity_list,
            drawdown=drawdown_list, returns=list(returns),
        )

        return Backtest(
            strategy_name=strategy_name,
            code=code, kline_type=kline_type,
            start_date=time_list[0] if time_list else "",
            end_date=time_list[-1] if time_list else "",
            initial_capital=self.initial_capital,
            final_capital=final_capital,
            total_return=total_return,
            max_drawdown=max_dd,
            sharpe_ratio=sharpe,
            win_rate=win_trades / total_trades if total_trades > 0 else 0.0,
            total_trades=total_trades,
            win_trades=win_trades,
            trades=trades,
            equity_curve=equity_curve,
        )

    def run_multi_strategy(
        self,
        df: pd.DataFrame,
        strategy_specs: Sequence[Dict[str, Any]],
        code: str = "",
        kline_type: str = "K_DAY",
    ) -> Dict[str, Any]:
        """跨策略基准对比（v2.7 DDD）"""
        from domains.strategy.registry import registry

        results: List[Backtest] = []
        errors: List[Dict[str, str]] = []

        for spec in strategy_specs:
            name = spec.get("name")
            params = spec.get("params") or {}
            if not name:
                errors.append({"name": "<empty>", "error": "策略名不能为空"})
                continue
            try:
                strategy = registry.create(name, params)
            except Exception as e:
                errors.append({"name": name, "error": f"创建策略失败: {e}"})
                continue
            try:
                result = strategy.backtest(df, code=code, initial_capital=self.initial_capital)
                result["strategy"] = name
                result["code"] = code
                result["kline_type"] = kline_type
                result["params"] = params
                results.append(result)
            except Exception as e:
                errors.append({"name": name, "error": f"回测执行失败: {e}"})

        comparison_df = self.compare_strategies(results) if results else pd.DataFrame()
        best = None
        if results:
            best = max(results, key=lambda r: r.get("total_return", float("-inf")))
            best = best.get("strategy") or best.get("name")

        return {
            "code": code,
            "kline_type": kline_type,
            "results": results,
            "comparison": comparison_df,
            "best_strategy": best,
            "errors": errors,
        }

    def compare_strategies(self, results: List[dict]) -> pd.DataFrame:
        """横向对比表"""
        rows = []
        for r in results:
            rows.append({
                "策略": r.get("strategy", ""),
                "股票": r.get("code", ""),
                "周期": r.get("kline_type", ""),
                "总交易": r.get("total_trades", 0),
                "盈利交易": r.get("win_trades", 0),
                "胜率": f"{r.get('win_rate', 0)*100:.1f}%",
                "总收益": f"{r.get('total_return', 0)*100:.2f}%",
                "最大回撤": f"{r.get('max_drawdown', 0)*100:.2f}%",
            })
        return pd.DataFrame(rows)
