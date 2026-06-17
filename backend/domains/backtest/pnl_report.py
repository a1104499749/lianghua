"""
PnL 报告 quantstats 包装（v2.7 DDD domains/backtest/pnl_report.py）

v2 plan §4.4: `domains/backtest/pnl_report.py` — quantstats 包装
v2 plan §5.8: HTML 导出 = quantstats + jinja2 模板

职责：
1. 将 BacktestEngine 的 equity_curve 转换为 quantstats 可消费的日收益率 Series
2. 调用 quantstats.reports.html 生成完整 HTML 报告
3. 调用 quantstats.stats 计算扩展风险指标（供 report 领域消费）
4. quantstats 不可用时优雅降级（返回空 HTML + 空指标）

设计约束（v2 §2.4 依赖规则）：
- domain 层可 import shared/config，但 quantstats 是第三方库
- v2 §2.6 requirements.txt 已含 quantstats，允许在 domain 层使用
- 但 domain 层不依赖 infrastructure/presentation
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import pandas as pd

logger = logging.getLogger(__name__)

# 懒加载 quantstats（不可用时降级）
_qs = None
_HAS_QUANTSTATS = None


def _get_quantstats():
    """懒加载 quantstats 单例"""
    global _qs, _HAS_QUANTSTATS
    if _HAS_QUANTSTATS is None:
        try:
            import quantstats as qs
            _qs = qs
            _HAS_QUANTSTATS = True
            logger.info("quantstats 已加载，PnL 报告将使用 quantstats 渲染")
        except ImportError:
            _qs = None
            _HAS_QUANTSTATS = False
            logger.warning("quantstats 未安装，PnL 报告将使用兜底 HTML 模板")
    return _qs


def equity_to_returns(equity_curve: pd.Series) -> pd.Series:
    """将权益曲线转换为日收益率 Series

    Args:
        equity_curve: 权益曲线（index 为日期，value 为累计净值）

    Returns:
        日收益率 Series（pct_change，去掉首日 NaN）
    """
    if equity_curve is None or len(equity_curve) == 0:
        return pd.Series(dtype="float64")
    returns = equity_curve.pct_change().dropna()
    returns.name = "strategy"
    return returns


def generate_quantstats_html(
    equity_curve: pd.Series,
    benchmark: Optional[pd.Series] = None,
    title: str = "策略回测报告",
) -> str:
    """生成 quantstats HTML 报告

    Args:
        equity_curve: 权益曲线
        benchmark: 基准权益曲线（可选）
        title: 报告标题

    Returns:
        HTML 字符串（quantstats 不可用时返回空字符串）
    """
    qs = _get_quantstats()
    if qs is None:
        return ""

    returns = equity_to_returns(equity_curve)
    if len(returns) == 0:
        return ""

    benchmark_returns = None
    if benchmark is not None and len(benchmark) > 0:
        benchmark_returns = equity_to_returns(benchmark)
        benchmark_returns.name = "benchmark"

    try:
        # qs.reports.html 返回 HTML 字符串
        html = qs.reports.html(
            returns,
            benchmark=benchmark_returns,
            title=title,
            output=None,  # 返回字符串而非写文件
        )
        return html if isinstance(html, str) else str(html)
    except Exception as e:
        logger.error(f"quantstats HTML 生成失败: {e}", exc_info=True)
        return ""


def calc_extended_metrics(equity_curve: pd.Series) -> Dict[str, Any]:
    """计算 quantstats 扩展风险指标

    Args:
        equity_curve: 权益曲线

    Returns:
        指标字典（quantstats 不可用时返回空字典）
    """
    qs = _get_quantstats()
    if qs is None:
        return {}

    returns = equity_to_returns(equity_curve)
    if len(returns) == 0:
        return {}

    metrics: Dict[str, Any] = {}
    try:
        metrics["sharpe"] = float(qs.stats.sharpe(returns))
    except Exception:
        pass
    try:
        metrics["sortino"] = float(qs.stats.sortino(returns))
    except Exception:
        pass
    try:
        metrics["calmar"] = float(qs.stats.calmar(returns))
    except Exception:
        pass
    try:
        metrics["max_drawdown"] = float(qs.stats.max_drawdown(returns))
    except Exception:
        pass
    try:
        metrics["volatility"] = float(qs.stats.volatility(returns))
    except Exception:
        pass
    try:
        metrics["cvar"] = float(qs.stats.cvar(returns))
    except Exception:
        pass
    try:
        metrics["var"] = float(qs.stats.var(returns))
    except Exception:
        pass
    try:
        metrics["win_rate"] = float(qs.stats.win_rate(returns))
    except Exception:
        pass
    try:
        metrics["cagr"] = float(qs.stats.cagr(returns))
    except Exception:
        pass
    return metrics


def is_quantstats_available() -> bool:
    """检查 quantstats 是否可用（供上层决定是否降级）"""
    return _get_quantstats() is not None
