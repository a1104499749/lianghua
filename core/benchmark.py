"""
基准对比模块
- 获取基准指数数据 (沪深300/中证500/上证指数)
- 计算超额收益 = 策略收益 - 基准收益
- 计算信息比率 (Information Ratio)
- 基准数据缓存到 SQLite

基准代码:
  - 沪深300: SH.000300
  - 中证500: SH.000905
  - 上证指数: SH.000001
  - 深证成指: SZ.399001
  - 创业板指: SZ.399006
"""
import logging
from typing import Optional, Dict, List
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

# 常用基准指数
BENCHMARK_INDICES = {
    "hs300": {"code": "SH.000300", "name": "沪深300"},
    "zz500": {"code": "SH.000905", "name": "中证500"},
    "szse":  {"code": "SH.000001", "name": "上证指数"},
    "szci":  {"code": "SZ.399001", "name": "深证成指"},
    "cyb":   {"code": "SZ.399006", "name": "创业板指"},
}


class BenchmarkManager:
    """基准指数管理器"""

    def __init__(self, cache=None):
        """
        Args:
            cache: DataCache 实例，用于缓存基准数据
        """
        self.cache = cache

    def get_benchmark_data(
        self,
        benchmark: str = "hs300",
        start_date: str = None,
        end_date: str = None,
        ktype: str = "K_DAY",
    ) -> pd.DataFrame:
        """
        获取基准指数K线数据

        Args:
            benchmark: 基准标识 (hs300/zz500/szse/szci/cyb)
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)
            ktype: K线类型

        Returns:
            基准K线 DataFrame
        """
        info = BENCHMARK_INDICES.get(benchmark)
        if info is None:
            logger.warning(f"未知基准: {benchmark}")
            return pd.DataFrame()

        code = info["code"]

        # 尝试从缓存获取
        if self.cache:
            try:
                df = self.cache.get_cached_kline(code, ktype)
                if not df.empty:
                    df["time_key"] = df["time_key"].astype(str).str[:10]
                    if start_date:
                        df = df[df["time_key"] >= start_date]
                    if end_date:
                        df = df[df["time_key"] <= end_date]
                    return df.reset_index(drop=True)
            except Exception as e:
                logger.warning(f"从缓存获取基准数据失败: {e}")

        # 尝试从 Futu API 获取
        try:
            from core.futu_client import FutuClient
            client = FutuClient()
            if start_date is None:
                start_date = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
            if end_date is None:
                end_date = datetime.now().strftime("%Y-%m-%d")

            df = client.get_kline(code, ktype, start_date, end_date)
            if not df.empty and self.cache:
                self.cache.save_kline(code, info["name"], ktype, df)
            return df
        except Exception as e:
            logger.warning(f"从 Futu API 获取基准数据失败: {e}")
            return pd.DataFrame()

    def calc_benchmark_return(
        self,
        benchmark_df: pd.DataFrame,
        initial_capital: float = 1_000_000,
    ) -> dict:
        """
        计算基准收益率

        Args:
            benchmark_df: 基准K线数据
            initial_capital: 初始资金 (用于计算等权收益)

        Returns:
            {
                "total_return": 总收益率,
                "annual_return": 年化收益率,
                "max_drawdown": 最大回撤,
                "equity_curve": 权益曲线,
                "daily_returns": 日收益率序列,
            }
        """
        if benchmark_df.empty or "close" not in benchmark_df.columns:
            return {
                "total_return": 0,
                "annual_return": 0,
                "max_drawdown": 0,
                "equity_curve": [],
                "daily_returns": [],
            }

        df = benchmark_df.sort_values("time_key").reset_index(drop=True)

        # 日收益率
        daily_returns = df["close"].pct_change().fillna(0)

        # 累计收益
        cum_returns = (1 + daily_returns).cumprod()

        # 权益曲线
        equity = initial_capital * cum_returns
        equity_curve = [
            {"time": str(df["time_key"].iloc[i]), "equity": float(equity.iloc[i])}
            for i in range(len(df))
        ]

        # 总收益率
        total_return = float(cum_returns.iloc[-1] - 1)

        # 年化收益率
        days = len(df)
        if days > 0:
            annual_return = (1 + total_return) ** (252 / days) - 1
        else:
            annual_return = 0

        # 最大回撤
        max_equity = equity.cummax()
        drawdown = (max_equity - equity) / max_equity
        max_drawdown = float(drawdown.max())

        return {
            "total_return": total_return,
            "annual_return": annual_return,
            "max_drawdown": max_drawdown,
            "equity_curve": equity_curve,
            "daily_returns": daily_returns.tolist(),
        }

    def calc_excess_return(
        self,
        strategy_return: float,
        benchmark_return: float,
    ) -> float:
        """
        计算超额收益

        Args:
            strategy_return: 策略收益率
            benchmark_return: 基准收益率

        Returns:
            超额收益率
        """
        return strategy_return - benchmark_return

    def calc_information_ratio(
        self,
        strategy_returns: list,
        benchmark_returns: list,
    ) -> float:
        """
        计算信息比率 (Information Ratio)

        IR = (策略收益 - 基准收益) / 跟踪误差
        跟踪误差 = std(策略日收益 - 基准日收益)

        Args:
            strategy_returns: 策略日收益率列表
            benchmark_returns: 基准日收益率列表

        Returns:
            信息比率
        """
        if len(strategy_returns) < 2 or len(benchmark_returns) < 2:
            return 0.0

        s = np.array(strategy_returns, dtype=np.float64)
        b = np.array(benchmark_returns[:len(s)], dtype=np.float64)

        excess = s - b
        tracking_error = np.std(excess, ddof=1)

        if tracking_error < 1e-10:
            return 0.0

        return float(np.mean(excess) * 252 / tracking_error)

    def calc_beta(
        self,
        strategy_returns: list,
        benchmark_returns: list,
    ) -> float:
        """
        计算 Beta (系统性风险暴露)

        Beta = Cov(Rs, Rb) / Var(Rb)

        Args:
            strategy_returns: 策略日收益率列表
            benchmark_returns: 基准日收益率列表

        Returns:
            Beta 值
        """
        if len(strategy_returns) < 2 or len(benchmark_returns) < 2:
            return 0.0

        s = np.array(strategy_returns, dtype=np.float64)
        b = np.array(benchmark_returns[:len(s)], dtype=np.float64)

        cov = np.cov(s, b)
        var_b = np.var(b, ddof=1)

        if var_b < 1e-10:
            return 0.0

        return float(cov[0, 1] / var_b)

    def calc_alpha(
        self,
        strategy_annual_return: float,
        benchmark_annual_return: float,
        beta: float,
        risk_free_rate: float = 0.03,
    ) -> float:
        """
        计算 Alpha (超额收益，CAPM模型)

        Alpha = Rp - [Rf + Beta * (Rm - Rf)]

        Args:
            strategy_annual_return: 策略年化收益率
            benchmark_annual_return: 基准年化收益率
            beta: Beta 值
            risk_free_rate: 无风险利率 (默认3%)

        Returns:
            Alpha 值
        """
        return strategy_annual_return - (risk_free_rate + beta * (benchmark_annual_return - risk_free_rate))

    def compare_with_benchmark(
        self,
        strategy_result: dict,
        benchmark: str = "hs300",
        start_date: str = None,
        end_date: str = None,
    ) -> dict:
        """
        与基准进行全面比较

        Args:
            strategy_result: 策略回测结果 (需含 equity_curve, total_return 等)
            benchmark: 基准标识
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            {
                "benchmark_name": str,
                "benchmark_return": dict,
                "excess_return": float,
                "information_ratio": float,
                "beta": float,
                "alpha": float,
            }
        """
        info = BENCHMARK_INDICES.get(benchmark, BENCHMARK_INDICES["hs300"])

        # 获取基准数据
        benchmark_df = self.get_benchmark_data(benchmark, start_date, end_date)
        benchmark_result = self.calc_benchmark_return(benchmark_df)

        # 策略日收益率
        equity_curve = strategy_result.get("equity_curve", [])
        if len(equity_curve) >= 2:
            strategy_equity = [e["equity"] for e in equity_curve]
            strategy_daily_returns = [
                (strategy_equity[i] - strategy_equity[i-1]) / strategy_equity[i-1]
                for i in range(1, len(strategy_equity))
            ]
        else:
            strategy_daily_returns = []

        benchmark_daily_returns = benchmark_result["daily_returns"]

        # 计算各项指标
        excess_return = self.calc_excess_return(
            strategy_result.get("total_return", 0),
            benchmark_result["total_return"],
        )

        info_ratio = self.calc_information_ratio(
            strategy_daily_returns, benchmark_daily_returns
        )

        beta = self.calc_beta(strategy_daily_returns, benchmark_daily_returns)

        alpha = self.calc_alpha(
            strategy_result.get("total_return", 0) * 252 / max(len(equity_curve), 1),
            benchmark_result["annual_return"],
            beta,
        )

        return {
            "benchmark_name": info["name"],
            "benchmark_code": info["code"],
            "benchmark_return": benchmark_result,
            "excess_return": excess_return,
            "information_ratio": info_ratio,
            "beta": beta,
            "alpha": alpha,
        }
