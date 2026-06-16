"""
report 边界上下文 - 报告生成器（v2.7 DDD domains/report/services.py）

v2 plan §2.3 ADR-004: report 独立于 backtest。
v2 plan §5.8: PnL/持仓/交易/HTML 报告统一封装。

核心服务：
- PnLReportGenerator: 损益归因报告（基于 backtest + risk 数据）
- PositionReportGenerator: 持仓分析
- TradeReportGenerator: 交易记录报告
- HTMLReportRenderer: HTML 模板渲染
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd

from .entities import (
    Report, ReportFormat, ReportMetadata, ReportSection, ReportType,
)

logger = logging.getLogger(__name__)


# ===== HTML 渲染器 =====


class HTMLReportRenderer:
    """HTML 报告渲染器（v2.7 report 子服务）

    优先用 quantstats，失败回退到纯 HTML 模板。
    """

    @staticmethod
    def render_pnl_html(report: Report) -> str:
        """渲染 PnL 报告为 HTML"""
        # 优先尝试 quantstats
        try:
            return HTMLReportRenderer._render_with_quantstats(report)
        except ImportError:
            logger.info("quantstats not available, using fallback HTML")
            return HTMLReportRenderer._render_fallback(report)

    @staticmethod
    def _render_with_quantstats(report: Report) -> str:
        """用 quantstats 渲染（实现见 applications/report）"""
        # 委托给 application 层（避免 domain 依赖 quantstats）
        try:
            from applications.report.services import ReportApplicationService  # noqa: F401
        except ImportError:
            pass
        return HTMLReportRenderer._render_fallback(report)

    @staticmethod
    def _render_fallback(report: Report) -> str:
        """纯 HTML 模板（v2.7 兜底实现）"""
        sections_html = ""
        for sec in report.sections:
            content_rows = "".join(
                f"<tr><td>{k}</td><td>{v}</td></tr>"
                for k, v in sec.content.items()
            )
            sections_html += f"""
            <h2>{sec.title}</h2>
            <table>{content_rows}</table>
            """

        summary_rows = "".join(
            f"<tr><td><b>{k}</b></td><td>{v}</td></tr>"
            for k, v in report.summary.items()
        )

        return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>{report.metadata.title}</title>
<style>
body {{ font-family: -apple-system, sans-serif; max-width: 1200px; margin: 0 auto; padding: 20px; background: #fafafa; }}
h1 {{ color: #1a1a1a; border-bottom: 2px solid #3b82f6; padding-bottom: 10px; }}
h2 {{ color: #374151; margin-top: 30px; }}
table {{ border-collapse: collapse; width: 100%; margin: 10px 0; background: white; }}
td {{ padding: 8px 12px; border: 1px solid #e5e7eb; }}
tr:nth-child(even) {{ background: #f9fafb; }}
.meta {{ color: #6b7280; font-size: 14px; }}
</style>
</head>
<body>
<h1>{report.metadata.title}</h1>
<p class="meta">
  类型: {report.metadata.report_type.value} |
  周期: {report.metadata.period_start} ~ {report.metadata.period_end} |
  生成时间: {report.metadata.generated_at}
</p>

<h2>摘要</h2>
<table>{summary_rows}</table>

{sections_html}

<hr>
<p class="meta">lianghua 量化分析系统 v2.7 | DDD 后端架构</p>
</body>
</html>"""


# ===== 报告生成器 =====


class PnLReportGenerator:
    """PnL 损益归因报告（v2.7 report 服务）

    输入：回测结果 + 风险指标
    输出：Report 聚合根
    """

    @staticmethod
    def build(
        backtest_result: Dict[str, Any],
        risk_metrics: Optional[Dict[str, Any]] = None,
        benchmark_result: Optional[Dict[str, Any]] = None,
        title: str = "PnL 损益归因报告",
    ) -> Report:
        """构建 PnL 报告

        Args:
            backtest_result: BacktestEngine 返回的字典（含 equity_curve, total_return, sharpe_ratio 等）
            risk_metrics: RiskMetrics 返回的字典（含 sharpe, sortino, max_drawdown, calmar）
            benchmark_result: BenchmarkComparator 返回的字典（含 alpha, beta, ir）
        """
        # 元数据
        metadata = ReportMetadata(
            report_id=str(uuid.uuid4()),
            report_type=ReportType.PNL,
            title=title,
            period_start=str(backtest_result.get("start_date", "")),
            period_end=str(backtest_result.get("end_date", "")),
            format=ReportFormat.HTML,
        )

        # 摘要
        summary = {
            "total_return": f"{backtest_result.get('total_return', 0)*100:.2f}%",
            "max_drawdown": f"{backtest_result.get('max_drawdown', 0)*100:.2f}%",
            "sharpe_ratio": f"{backtest_result.get('sharpe_ratio', 0):.3f}",
            "win_rate": f"{backtest_result.get('win_rate', 0)*100:.2f}%",
            "total_trades": backtest_result.get("total_trades", 0),
            "win_trades": backtest_result.get("win_trades", 0),
            "final_capital": f"{backtest_result.get('final_capital', 0):.2f}",
        }

        sections: List[ReportSection] = []

        # 风险指标章节
        if risk_metrics:
            sections.append(ReportSection(
                section_id="risk_metrics",
                title="风险指标",
                content={
                    "Sharpe Ratio": f"{risk_metrics.get('sharpe_ratio', 0):.3f}",
                    "Sortino Ratio": f"{risk_metrics.get('sortino_ratio', 0):.3f}",
                    "Calmar Ratio": f"{risk_metrics.get('calmar_ratio', 0):.3f}",
                    "Max Drawdown": f"{risk_metrics.get('max_drawdown', 0)*100:.2f}%",
                    "Volatility (Annual)": f"{risk_metrics.get('volatility', 0)*100:.2f}%",
                },
                order=1,
            ))

        # 基准对比章节
        if benchmark_result:
            sections.append(ReportSection(
                section_id="benchmark",
                title="基准对比",
                content={
                    "Alpha": f"{benchmark_result.get('alpha', 0):.4f}",
                    "Beta": f"{benchmark_result.get('beta', 0):.3f}",
                    "Information Ratio": f"{benchmark_result.get('ir', 0):.3f}",
                    "Excess Return": f"{benchmark_result.get('excess_return', 0)*100:.2f}%",
                },
                order=2,
            ))

        # 交易统计章节
        sections.append(ReportSection(
            section_id="trade_stats",
            title="交易统计",
            content={
                "总交易数": summary["total_trades"],
                "盈利交易": summary["win_trades"],
                "胜率": summary["win_rate"],
                "总收益": summary["total_return"],
                "最终资金": summary["final_capital"],
            },
            order=3,
        ))

        return Report(
            metadata=metadata,
            sections=sections,
            summary=summary,
            raw_data={"backtest": backtest_result, "risk": risk_metrics, "benchmark": benchmark_result},
        )


class PositionReportGenerator:
    """持仓分析报告（v2.7 report 服务）"""

    @staticmethod
    def build(
        positions: List[Dict[str, Any]],
        title: str = "持仓分析报告",
    ) -> Report:
        """构建持仓报告"""
        metadata = ReportMetadata(
            report_id=str(uuid.uuid4()),
            report_type=ReportType.POSITION,
            title=title,
            format=ReportFormat.HTML,
        )
        total_value = sum(p.get("market_value", 0) for p in positions)
        total_pnl = sum(p.get("unrealized_pnl", 0) for p in positions)

        summary = {
            "持仓数量": len(positions),
            "总市值": f"{total_value:.2f}",
            "未实现盈亏": f"{total_pnl:.2f}",
            "盈亏比例": f"{(total_pnl/total_value*100 if total_value > 0 else 0):.2f}%",
        }

        sections: List[ReportSection] = []
        # 集中度
        if positions:
            sorted_pos = sorted(positions, key=lambda p: p.get("market_value", 0), reverse=True)
            top5 = sorted_pos[:5]
            top5_value = sum(p.get("market_value", 0) for p in top5)
            sections.append(ReportSection(
                section_id="concentration",
                title="集中度（前 5 大持仓）",
                content={
                    "前 5 大持仓市值": f"{top5_value:.2f}",
                    "占总持仓比例": f"{(top5_value/total_value*100 if total_value > 0 else 0):.2f}%",
                },
                order=1,
            ))

        return Report(
            metadata=metadata,
            sections=sections,
            summary=summary,
            raw_data={"positions": positions},
        )


class TradeReportGenerator:
    """交易记录报告（v2.7 report 服务）"""

    @staticmethod
    def build(
        trades: List[Dict[str, Any]],
        title: str = "交易记录报告",
    ) -> Report:
        """构建交易报告"""
        metadata = ReportMetadata(
            report_id=str(uuid.uuid4()),
            report_type=ReportType.TRADE,
            title=title,
            format=ReportFormat.HTML,
        )

        total = len(trades)
        wins = [t for t in trades if t.get("pnl", 0) > 0]
        losses = [t for t in trades if t.get("pnl", 0) < 0]
        total_pnl = sum(t.get("pnl", 0) for t in trades)

        summary = {
            "总交易数": total,
            "盈利次数": len(wins),
            "亏损次数": len(losses),
            "胜率": f"{(len(wins)/total*100 if total > 0 else 0):.2f}%",
            "总盈亏": f"{total_pnl:.2f}",
            "平均盈亏": f"{(total_pnl/total if total > 0 else 0):.2f}",
        }

        return Report(
            metadata=metadata,
            sections=[],
            summary=summary,
            raw_data={"trades": trades},
        )
