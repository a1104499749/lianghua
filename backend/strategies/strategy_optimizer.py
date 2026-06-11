"""
策略参数优化器
- 均线交叉策略参数网格搜索
- 成交量异常策略参数优化
- 通用网格搜索框架
"""
import logging
import time
import numpy as np
import pandas as pd
from typing import Callable, Dict, List, Optional
from itertools import product

from strategies.ma_strategy import backtest_ma_strategy

logger = logging.getLogger(__name__)


class StrategyOptimizer:
    """策略参数优化器"""

    RISK_FREE_RATE = 0.03  # 年化无风险利率 3%

    def __init__(self, backtest_engine):
        """
        Args:
            backtest_engine: BacktestEngine 实例，用于运行回测
        """
        self.engine = backtest_engine

    # ------------------------------------------------------------------
    # 均线交叉优化
    # ------------------------------------------------------------------

    def optimize_ma_cross(
        self,
        df: pd.DataFrame,
        fast_range: range = range(5, 31, 5),
        slow_range: range = range(20, 121, 10),
        ma_type: str = "EMA",
        metric: str = "sharpe",
    ) -> dict:
        """
        遍历快慢线参数组合，找到最优均线交叉参数

        Args:
            df: K线数据 DataFrame
            fast_range: 快线周期搜索范围
            slow_range: 慢线周期搜索范围
            ma_type: "EMA" 或 "SMA"
            metric: 优化目标 "sharpe"/"return"/"win_rate"/"custom"

        Returns:
            {
                "best_params": {"fast": 10, "slow": 30, "ma_type": "EMA"},
                "best_score": 1.23,
                "best_result": { ... },
                "all_results": [ ... ],
                "heatmap_data": [[fast, slow, score], ...],
            }
        """
        if df is None or df.empty:
            logger.warning("输入数据为空，无法优化")
            return self._empty_result(metric)

        # 过滤：快线 < 慢线
        param_pairs = [(f, s) for f, s in product(fast_range, slow_range) if f < s]
        if not param_pairs:
            logger.warning("无有效参数组合（快线须小于慢线）")
            return self._empty_result(metric)

        logger.info(f"均线优化开始：{len(param_pairs)} 个参数组合，目标={metric}")

        all_results = []
        heatmap_data = []
        total = len(param_pairs)
        last_pct = -10

        for idx, (fast, slow) in enumerate(param_pairs):
            # 进度日志（每 10%）
            pct = int((idx + 1) / total * 100)
            if pct - last_pct >= 10:
                logger.info(f"均线优化进度: {pct}% ({idx + 1}/{total})")
                last_pct = pct

            try:
                result = backtest_ma_strategy(
                    df, fast_period=fast, slow_period=slow, ma_type=ma_type
                )
                score = self._calc_metric(result, metric)

                entry = {
                    "fast": fast,
                    "slow": slow,
                    "ma_type": ma_type,
                    "score": round(score, 6),
                    "total_return": result.get("total_return", 0),
                    "win_rate": result.get("win_rate", 0),
                    "max_drawdown": result.get("max_drawdown", 0),
                    "total_trades": result.get("total_trades", 0),
                }
                all_results.append(entry)
                heatmap_data.append([fast, slow, round(score, 6)])
            except Exception as e:
                logger.debug(f"参数 ({fast},{slow}) 回测失败: {e}")

        # 找最优
        if not all_results:
            logger.warning("所有参数组合均回测失败")
            return self._empty_result(metric)

        best = max(all_results, key=lambda x: x["score"])

        # 用最优参数跑一次完整回测获取详情
        best_result = backtest_ma_strategy(
            df, fast_period=best["fast"], slow_period=best["slow"], ma_type=ma_type
        )
        best_result["params"] = {"fast": best["fast"], "slow": best["slow"], "ma_type": ma_type}

        logger.info(
            f"均线优化完成: 最优参数 fast={best['fast']} slow={best['slow']} "
            f"score={best['score']:.4f}"
        )

        return {
            "best_params": {"fast": best["fast"], "slow": best["slow"], "ma_type": ma_type},
            "best_score": best["score"],
            "best_result": best_result,
            "all_results": sorted(all_results, key=lambda x: x["score"], reverse=True),
            "heatmap_data": heatmap_data,
        }

    # ------------------------------------------------------------------
    # 成交量异常策略优化
    # ------------------------------------------------------------------

    def optimize_volume_strategy(
        self,
        df: pd.DataFrame,
        vol_mult_range: list = None,
        hold_range: range = range(1, 8),
        metric: str = "sharpe",
    ) -> dict:
        """
        优化成交量异常策略参数

        Args:
            df: K线数据 DataFrame
            vol_mult_range: 成交量倍数搜索范围
            hold_range: 持有天数搜索范围
            metric: 优化目标

        Returns:
            同 optimize_ma_cross 格式
        """
        if vol_mult_range is None:
            vol_mult_range = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0]

        if df is None or df.empty:
            logger.warning("输入数据为空，无法优化")
            return self._empty_result(metric)

        param_pairs = list(product(vol_mult_range, hold_range))
        if not param_pairs:
            return self._empty_result(metric)

        logger.info(f"成交量策略优化开始：{len(param_pairs)} 个参数组合，目标={metric}")

        all_results = []
        heatmap_data = []
        total = len(param_pairs)
        last_pct = -10

        for idx, (vol_mult, hold) in enumerate(param_pairs):
            pct = int((idx + 1) / total * 100)
            if pct - last_pct >= 10:
                logger.info(f"成交量优化进度: {pct}% ({idx + 1}/{total})")
                last_pct = pct

            try:
                result = self.engine.run_volume_backtest(
                    df, volume_multiplier=vol_mult, hold_days=hold
                )
                score = self._calc_metric(result, metric)

                entry = {
                    "volume_multiplier": vol_mult,
                    "hold_days": hold,
                    "score": round(score, 6),
                    "total_return": result.get("total_return", 0),
                    "win_rate": result.get("win_rate", 0),
                    "total_trades": result.get("total_trades", 0),
                }
                all_results.append(entry)
                heatmap_data.append([vol_mult, hold, round(score, 6)])
            except Exception as e:
                logger.debug(f"参数 ({vol_mult},{hold}) 回测失败: {e}")

        if not all_results:
            logger.warning("所有参数组合均回测失败")
            return self._empty_result(metric)

        best = max(all_results, key=lambda x: x["score"])

        best_result = self.engine.run_volume_backtest(
            df, volume_multiplier=best["volume_multiplier"], hold_days=best["hold_days"]
        )
        best_result["params"] = {
            "volume_multiplier": best["volume_multiplier"],
            "hold_days": best["hold_days"],
        }

        logger.info(
            f"成交量优化完成: 最优参数 vol_mult={best['volume_multiplier']} "
            f"hold={best['hold_days']} score={best['score']:.4f}"
        )

        return {
            "best_params": {
                "volume_multiplier": best["volume_multiplier"],
                "hold_days": best["hold_days"],
            },
            "best_score": best["score"],
            "best_result": best_result,
            "all_results": sorted(all_results, key=lambda x: x["score"], reverse=True),
            "heatmap_data": heatmap_data,
        }

    # ------------------------------------------------------------------
    # 通用网格搜索
    # ------------------------------------------------------------------

    def grid_search(
        self,
        df: pd.DataFrame,
        strategy_fn: Callable,
        param_grid: dict,
        metric: str = "sharpe",
    ) -> dict:
        """
        通用网格搜索

        Args:
            df: K线数据 DataFrame
            strategy_fn: 策略函数，签名 strategy_fn(df, **params) -> dict
                         返回值需包含回测结果字段
            param_grid: 参数网格，如 {"fast": [5,10,20], "slow": [30,60]}
            metric: 优化目标

        Returns:
            {
                "best_params": {...},
                "best_score": float,
                "best_result": {...},
                "all_results": [...],
                "heatmap_data": [[...], ...],
            }
        """
        if df is None or df.empty:
            logger.warning("输入数据为空，无法优化")
            return self._empty_result(metric)

        if not param_grid:
            logger.warning("参数网格为空")
            return self._empty_result(metric)

        keys = list(param_grid.keys())
        values = list(param_grid.values())
        combos = list(product(*values))

        if not combos:
            return self._empty_result(metric)

        logger.info(f"网格搜索开始：{len(combos)} 个参数组合，参数={keys}，目标={metric}")

        all_results = []
        heatmap_data = []
        total = len(combos)
        last_pct = -10

        for idx, combo in enumerate(combos):
            pct = int((idx + 1) / total * 100)
            if pct - last_pct >= 10:
                logger.info(f"网格搜索进度: {pct}% ({idx + 1}/{total})")
                last_pct = pct

            params = dict(zip(keys, combo))
            try:
                result = strategy_fn(df, **params)
                score = self._calc_metric(result, metric)

                entry = {**params, "score": round(score, 6)}
                # 提取常用指标
                for k in ("total_return", "win_rate", "max_drawdown", "total_trades"):
                    if k in result:
                        entry[k] = result[k]

                all_results.append(entry)

                # heatmap_data：取前两个参数做 x/y
                if len(keys) >= 2:
                    heatmap_data.append([combo[0], combo[1], round(score, 6)])
                else:
                    heatmap_data.append([combo[0], 0, round(score, 6)])
            except Exception as e:
                logger.debug(f"参数 {params} 回测失败: {e}")

        if not all_results:
            logger.warning("所有参数组合均回测失败")
            return self._empty_result(metric)

        best = max(all_results, key=lambda x: x["score"])

        # 用最优参数重新跑一次
        best_params = {k: best[k] for k in keys}
        best_result = strategy_fn(df, **best_params)

        logger.info(f"网格搜索完成: 最优参数={best_params} score={best['score']:.4f}")

        return {
            "best_params": best_params,
            "best_score": best["score"],
            "best_result": best_result,
            "all_results": sorted(all_results, key=lambda x: x["score"], reverse=True),
            "heatmap_data": heatmap_data,
        }

    # ------------------------------------------------------------------
    # 评分指标
    # ------------------------------------------------------------------

    def _calc_metric(self, result: dict, metric: str) -> float:
        """
        计算优化指标分数

        - sharpe: (总收益率 - 无风险利率) / 收益标准差
        - return: 总收益率
        - win_rate: 胜率
        - custom: 收益率 × 胜率 / 最大回撤（避免除零）
        """
        total_return = result.get("total_return", 0)
        win_rate = result.get("win_rate", 0)
        max_dd = result.get("max_drawdown", 0)
        trades = result.get("trades", [])

        if metric == "return":
            return total_return

        if metric == "win_rate":
            return win_rate

        if metric == "custom":
            denom = max_dd if max_dd > 0 else 1e-8
            return (total_return * win_rate) / denom

        # 默认 sharpe
        return self._calc_sharpe(trades, total_return)

    def _calc_sharpe(self, trades: list, total_return: float) -> float:
        """
        计算夏普比率

        sharpe = (total_return - risk_free) / std(returns)
        """
        if not trades:
            return -999.0

        returns = np.array([t.get("return_pct", 0) for t in trades], dtype=np.float64)
        if len(returns) < 2:
            return total_return - self.RISK_FREE_RATE

        std = np.std(returns, ddof=1)
        if std < 1e-10:
            return total_return - self.RISK_FREE_RATE

        return (total_return - self.RISK_FREE_RATE) / std

    @staticmethod
    def _empty_result(metric: str) -> dict:
        """返回空结果"""
        return {
            "best_params": {},
            "best_score": 0.0,
            "best_result": {},
            "all_results": [],
            "heatmap_data": [],
            "metric": metric,
        }
