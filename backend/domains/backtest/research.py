"""
vectorbt 向量化回测筛选器 - 研究阶段参数快速扫描

设计定位:
    两层回测架构（行业标准做法）
    - 第一层: vectorbt 向量化快速扫描（100-1000x 加速），找出 Top-N 参数组合
    - 第二层: BacktestEngine 事件驱动精细回测（含 A 股 T+1、涨跌停规则）

    本模块只负责第一层（快速初筛），精细验证交给 BacktestEngine。

约束:
    - vectorbt 开源版 (MIT)，不使用 PRO 功能
    - 交易成本统一从 MarketRules / TransactionCostModel 派生（v2.7 B-001 修复）
    - 不做 T+1 检查（容忍少量误差，精细验证交给 BacktestEngine）

用法:
    from research.vectorbt_screener import VectorBTScreener

    screener = VectorBTScreener()
    result = screener.scan_ma_parameters(kline_df, fast_range=range(5,31,5), slow_range=range(20,121,10))
    top10 = result["top_n"]

    # v2.8: 跨策略编排用 application service（消除跨域 import 违规）
    from applications.backtest.services import BacktestApplicationService
    from domains.strategy.strategies.ma_strategy import MACrossStrategy
    from domains.backtest.services import BacktestEngine
    app = BacktestApplicationService(engine=BacktestEngine())
    for params in top10:
        strategy = MACrossStrategy(params={"fast": params["fast"], "slow": params["slow"]})
        bt = app.engine.run_strategy(df=kline_df, strategy=strategy, code="SH.601138")
"""
import logging
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

# v2.7 B-001: 统一从 MarketRules / TransactionCostModel 派生成本参数，
# 不再使用硬编码常量（原 A_SHARE_COMMISSION / A_SHARE_SLIPPAGE / A_SHARE_STAMP_TAX）
# v2.8: MarketRules 改从 shared kernel 导入（消除跨域 import 违规）
from shared.domain.market_rules import MarketRules
from domains.backtest.slippage import SlippageConfig

logger = logging.getLogger(__name__)


def _derive_vectorbt_rates() -> Tuple[float, float]:
    """从 MarketRules / SlippageConfig 派生 vectorbt 所需的费率

    vectorbt 的 `fees` / `slippage` 参数为单边统一费率，
    无法表达"最低佣金 5 元"或"印花税仅卖出"等复杂规则。
    本函数将 A 股成本模型近似为 vectorbt 可用的费率：

    - fees ≈ 佣金率 + 印花税率/2 + 过户费率（双边平均近似）
    - slippage = SlippageConfig.percentage（默认 0.1%）

    Returns:
        (fees, slippage) 两个费率
    """
    # 佣金率（万3）+ 印花税率（千1，仅卖出，取半）+ 过户费率（十万分1）
    fees = (
        MarketRules.COMMISSION_RATE
        + MarketRules.STAMP_TAX_RATE / 2
        + MarketRules.TRANSFER_FEE_RATE
    )
    slippage = SlippageConfig().percentage
    return fees, slippage


# 派生 vectorbt 费率（模块级常量，启动时计算一次）
_VBT_FEES, _VBT_SLIPPAGE = _derive_vectorbt_rates()


def _check_vectorbt() -> bool:
    """检查 vectorbt 是否可用"""
    try:
        import vectorbt
        return True
    except ImportError:
        return False


class VectorBTScreener:
    """vectorbt 向量化回测筛选器"""

    def __init__(self):
        self._available = _check_vectorbt()
        if not self._available:
            logger.warning("vectorbt not installed, screener will use fallback mode")

    @property
    def available(self) -> bool:
        return self._available

    # ==================================================================
    #  MA 均线交叉参数扫描
    # ==================================================================

    def scan_ma_parameters(
        self,
        kline_df: pd.DataFrame,
        fast_range: range = range(5, 31, 5),
        slow_range: range = range(20, 121, 10),
        ma_type: str = "EMA",
        top_n: int = 10,
        metric: str = "sharpe",
    ) -> dict:
        """快速扫描 MA 均线交叉参数空间

        Args:
            kline_df: K 线 DataFrame（需包含 close 列）
            fast_range: 快线周期搜索范围
            slow_range: 慢线周期搜索范围
            ma_type: "EMA" 或 "SMA"
            top_n: 返回前 N 个最优组合
            metric: 排序指标 "sharpe" / "total_return" / "calmar"

        Returns:
            {
                "top_n": [{"fast": 10, "slow": 30, "sharpe": 1.2, "total_return": 0.35, ...}, ...],
                "all_results": [...],
                "heatmap_data": [[fast, slow, score], ...],
                "scan_time_seconds": float,
                "total_combinations": int,
                "method": "vectorbt" | "fallback",
            }
        """
        if kline_df is None or kline_df.empty or "close" not in kline_df.columns:
            return self._empty_result("no data", metric)

        if self._available:
            return self._scan_vectorbt(kline_df, fast_range, slow_range,
                                        ma_type, top_n, metric)
        else:
            return self._scan_fallback(kline_df, fast_range, slow_range,
                                        ma_type, top_n, metric)

    def _scan_vectorbt(
        self,
        kline_df: pd.DataFrame,
        fast_range: range,
        slow_range: range,
        ma_type: str,
        top_n: int,
        metric: str,
    ) -> dict:
        """vectorbt 向量化扫描

        对每对 (fast, slow) 分别构建 MA 并做交叉检测，
        再用 Portfolio.from_signals 一次性完成回测。
        vectorbt 1.0.0 提供 vbt.MA（SMA），EMA 通过 ewm 预计算后走 fallback。
        """
        import time
        import vectorbt as vbt

        start_time = time.time()

        price = kline_df["close"]
        if not isinstance(price, pd.Series):
            price = pd.Series(price)
        fast_windows = list(fast_range)
        slow_windows = list(slow_range)

        # 过滤：快线 < 慢线
        valid_pairs = [(f, s) for f in fast_windows for s in slow_windows if f < s]
        if not valid_pairs:
            return self._empty_result("no valid pairs", metric)

        # EMA 在 vectorbt 1.0.0 开源版中不可用，走 NumPy fallback
        if ma_type.upper() == "EMA":
            return self._scan_fallback(kline_df, fast_range, slow_range,
                                        ma_type, top_n, metric)

        try:
            all_results = []
            heatmap_data = []

            # 预缓存各窗口的 MA 对象（避免重复计算）
            all_windows = set(fast_windows + slow_windows)
            ma_cache = {}
            for w in all_windows:
                ma_cache[w] = vbt.MA.run(price, w)

            # 逐对交叉 + 回测
            for fast, slow in valid_pairs:
                fast_ma = ma_cache[fast]
                slow_ma = ma_cache[slow]

                entries = fast_ma.ma_crossed_above(slow_ma)
                exits = fast_ma.ma_crossed_below(slow_ma)

                pf = vbt.Portfolio.from_signals(
                    price, entries, exits,
                    fees=_VBT_FEES,
                    slippage=_VBT_SLIPPAGE,
                    freq="1D",
                )

                sharpe = float(pf.sharpe_ratio())
                total_ret = float(pf.total_return())
                max_dd = float(pf.max_drawdown())

                # NaN 清洗
                if np.isnan(sharpe):
                    sharpe = 0.0
                if np.isnan(total_ret):
                    total_ret = 0.0
                if np.isnan(max_dd):
                    max_dd = 0.0

                annual_ret = (1 + total_ret) ** (252 / max(len(kline_df), 1)) - 1
                calmar = annual_ret / abs(max_dd) if abs(max_dd) > 1e-10 else 0.0

                entry = {
                    "fast": fast,
                    "slow": slow,
                    "ma_type": ma_type,
                    "sharpe": round(sharpe, 6),
                    "total_return": round(total_ret, 6),
                    "max_drawdown": round(abs(max_dd), 6),
                    "annual_return": round(annual_ret, 6),
                    "calmar": round(calmar, 6),
                }
                all_results.append(entry)

                score = entry.get(metric, entry["sharpe"])
                heatmap_data.append([fast, slow, round(score, 6)])

        except Exception as e:
            logger.error("vectorbt scan failed: %s, falling back", e)
            return self._scan_fallback(kline_df, fast_range, slow_range,
                                        ma_type, top_n, metric)

        elapsed = time.time() - start_time

        # 排序并取 Top-N
        sort_key = metric if metric in ("sharpe", "total_return", "calmar") else "sharpe"
        all_results.sort(key=lambda x: x.get(sort_key, 0), reverse=True)
        top_results = all_results[:top_n]

        logger.info(
            "vectorbt scan: %d combos in %.2fs, best %s=%.4f (fast=%d, slow=%d)",
            len(valid_pairs), elapsed, sort_key,
            top_results[0].get(sort_key, 0) if top_results else 0,
            top_results[0]["fast"] if top_results else 0,
            top_results[0]["slow"] if top_results else 0,
        )

        return {
            "top_n": top_results,
            "all_results": all_results,
            "heatmap_data": heatmap_data,
            "scan_time_seconds": round(elapsed, 3),
            "total_combinations": len(valid_pairs),
            "method": "vectorbt",
            "metric": metric,
        }

    def _scan_fallback(
        self,
        kline_df: pd.DataFrame,
        fast_range: range,
        slow_range: range,
        ma_type: str,
        top_n: int,
        metric: str,
    ) -> dict:
        """纯 NumPy 回退扫描（无 vectorbt 时使用）

        用 NumPy 做向量化 MA 计算，虽不如 vectorbt 快但比逐 Bar 循环快 10-50 倍。
        """
        import time

        start_time = time.time()

        close = kline_df["close"].values.astype(np.float64)
        fast_windows = list(fast_range)
        slow_windows = list(slow_range)

        valid_pairs = [(f, s) for f in fast_windows for s in slow_windows if f < s]
        if not valid_pairs:
            return self._empty_result("no valid pairs", metric)

        # 预计算所有 MA
        ma_cache = {}
        for w in set(fast_windows + slow_windows):
            if ma_type.upper() == "EMA":
                ma_cache[w] = pd.Series(close).ewm(span=w, adjust=False).mean().values
            else:
                ma_cache[w] = pd.Series(close).rolling(w).mean().values

        all_results = []
        heatmap_data = []

        for fast, slow in valid_pairs:
            fast_ma = ma_cache[fast]
            slow_ma = ma_cache[slow]

            # 生成交叉信号
            diff = fast_ma - slow_ma
            diff_prev = np.roll(diff, 1)
            diff_prev[0] = 0

            # 金叉买入，死叉卖出
            buy_signals = (diff > 0) & (diff_prev <= 0)
            sell_signals = (diff < 0) & (diff_prev >= 0)

            # 简易回测（v2.7 B-001: 使用 MarketRules 精确成本计算）
            capital = 1_000_000.0
            position = 0
            avg_buy_price = 0.0
            trades = []
            max_equity = capital
            max_dd = 0.0

            for i in range(len(close)):
                if buy_signals[i] and position == 0:
                    buy_amount = capital * 0.5
                    shares = MarketRules.calc_lot_shares(buy_amount, close[i], "buy")
                    if shares > 0:
                        # 使用 MarketRules.calc_buy_cost 精确计算买入成本
                        cost_detail = MarketRules.calc_buy_cost(close[i], shares, code="")
                        cost = cost_detail["total_cost"]
                        if cost <= capital:
                            capital -= cost
                            position = shares
                            avg_buy_price = close[i]

                elif sell_signals[i] and position > 0:
                    # 使用 MarketRules.calc_sell_cost 精确计算卖出收入
                    sell_detail = MarketRules.calc_sell_cost(close[i], position, code="")
                    revenue = sell_detail["net_revenue"]
                    pnl = revenue - position * avg_buy_price
                    capital += revenue
                    trades.append({"return_pct": pnl / max(position * avg_buy_price, 1e-10)})
                    position = 0
                    avg_buy_price = 0.0

                equity = capital + position * close[i]
                max_equity = max(max_equity, equity)
                dd = (max_equity - equity) / max_equity if max_equity > 0 else 0
                max_dd = max(max_dd, dd)

            final_equity = capital + position * close[-1] if position > 0 else capital
            total_ret = (final_equity - 1_000_000) / 1_000_000

            # Sharpe 近似
            if trades:
                rets = np.array([t["return_pct"] for t in trades])
                if len(rets) > 1 and np.std(rets, ddof=1) > 1e-10:
                    sharpe = (np.mean(rets) - 0.03) / np.std(rets, ddof=1)
                else:
                    sharpe = total_ret - 0.03
            else:
                sharpe = -999.0

            annual_ret = (1 + total_ret) ** (252 / max(len(close), 1)) - 1
            calmar = annual_ret / max_dd if max_dd > 1e-10 else 0.0

            entry = {
                "fast": fast,
                "slow": slow,
                "ma_type": ma_type,
                "sharpe": round(float(sharpe), 6),
                "total_return": round(float(total_ret), 6),
                "max_drawdown": round(float(max_dd), 6),
                "annual_return": round(float(annual_ret), 6),
                "calmar": round(float(calmar), 6),
            }
            all_results.append(entry)

            score = entry.get(metric, entry["sharpe"])
            heatmap_data.append([fast, slow, round(score, 6)])

        elapsed = time.time() - start_time

        sort_key = metric if metric in ("sharpe", "total_return", "calmar") else "sharpe"
        all_results.sort(key=lambda x: x.get(sort_key, 0), reverse=True)
        top_results = all_results[:top_n]

        logger.info(
            "fallback scan: %d combos in %.2fs, best %s=%.4f",
            len(valid_pairs), elapsed, sort_key,
            top_results[0].get(sort_key, 0) if top_results else 0,
        )

        return {
            "top_n": top_results,
            "all_results": all_results,
            "heatmap_data": heatmap_data,
            "scan_time_seconds": round(elapsed, 3),
            "total_combinations": len(valid_pairs),
            "method": "numpy_fallback",
            "metric": metric,
        }

    # ==================================================================
    #  通用信号扫描
    # ==================================================================

    def scan_rsi_parameters(
        self,
        kline_df: pd.DataFrame,
        rsi_periods: List[int] = None,
        oversold_levels: List[int] = None,
        overbought_levels: List[int] = None,
        top_n: int = 10,
    ) -> dict:
        """RSI 参数扫描

        Args:
            kline_df: K 线 DataFrame
            rsi_periods: RSI 周期列表
            oversold_levels: 超卖阈值列表
            overbought_levels: 超买阈值列表
            top_n: 返回前 N 个

        Returns:
            同 scan_ma_parameters 格式
        """
        if kline_df is None or kline_df.empty:
            return self._empty_result("no data", "sharpe")

        if rsi_periods is None:
            rsi_periods = [7, 14, 21, 28]
        if oversold_levels is None:
            oversold_levels = [20, 25, 30, 35]
        if overbought_levels is None:
            overbought_levels = [65, 70, 75, 80]

        if self._available:
            return self._scan_rsi_vectorbt(kline_df, rsi_periods,
                                            oversold_levels, overbought_levels, top_n)
        else:
            return {"top_n": [], "all_results": [], "method": "not_available",
                    "message": "vectorbt required for RSI scan"}

    def _scan_rsi_vectorbt(self, kline_df, rsi_periods, oversold_levels,
                            overbought_levels, top_n) -> dict:
        """vectorbt RSI 扫描"""
        import time
        import vectorbt as vbt

        start_time = time.time()
        price = kline_df["close"]

        all_results = []
        heatmap_data = []

        for period in rsi_periods:
            rsi = vbt.RSI.run(price, window=period)

            for oversold in oversold_levels:
                for overbought in overbought_levels:
                    if oversold >= overbought:
                        continue

                    entries = rsi.rsi_below(oversold)
                    exits = rsi.rsi_above(overbought)

                    try:
                        pf = vbt.Portfolio.from_signals(
                            price, entries, exits,
                            fees=_VBT_FEES,
                            slippage=_VBT_SLIPPAGE,
                            freq="1D",
                        )

                        sharpe = float(pf.sharpe_ratio()) if not hasattr(pf.sharpe_ratio(), "iloc") else 0.0
                        total_ret = float(pf.total_return()) if not hasattr(pf.total_return(), "iloc") else 0.0
                        max_dd = float(pf.max_drawdown()) if not hasattr(pf.max_drawdown(), "iloc") else 0.0

                        if np.isnan(sharpe):
                            sharpe = 0.0
                        if np.isnan(total_ret):
                            total_ret = 0.0
                    except Exception:
                        sharpe = 0.0
                        total_ret = 0.0
                        max_dd = 0.0

                    entry = {
                        "rsi_period": period,
                        "oversold": oversold,
                        "overbought": overbought,
                        "sharpe": round(sharpe, 6),
                        "total_return": round(total_ret, 6),
                        "max_drawdown": round(abs(max_dd), 6),
                    }
                    all_results.append(entry)
                    heatmap_data.append([period, oversold, round(sharpe, 6)])

        elapsed = time.time() - start_time

        all_results.sort(key=lambda x: x["sharpe"], reverse=True)

        return {
            "top_n": all_results[:top_n],
            "all_results": all_results,
            "heatmap_data": heatmap_data,
            "scan_time_seconds": round(elapsed, 3),
            "total_combinations": len(all_results),
            "method": "vectorbt",
            "metric": "sharpe",
        }

    # ==================================================================
    #  辅助方法
    # ==================================================================

    def health_check(self) -> dict:
        """检查 vectorbt 可用性"""
        result = {"available": self._available}
        if self._available:
            try:
                import vectorbt
                result["version"] = vectorbt.__version__
            except Exception as e:
                result["error"] = str(e)
        return result

    @staticmethod
    def _empty_result(reason: str, metric: str) -> dict:
        return {
            "top_n": [],
            "all_results": [],
            "heatmap_data": [],
            "scan_time_seconds": 0,
            "total_combinations": 0,
            "method": "empty",
            "metric": metric,
            "reason": reason,
        }
