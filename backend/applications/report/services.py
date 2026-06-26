"""
report 应用服务（v2.7 DDD applications/report/services.py）

v2 plan §3 / ADR-005: 满足"跨领域调用"条件，使用 application 编排。
- PnL 报告：backtest + risk 数据组合 + quantstats HTML 渲染
- 持仓报告：portfolio 实时数据
- 交易报告：portfolio 成交记录
- HTML 导出：quantstats 优先，纯 HTML 兜底

为什么有 application 层：
1. 跨领域：report 服务要消费 backtest/portfolio/risk 三领域数据
2. 事务边界：报告生成 + 保存是一个工作单元
3. 复杂流程：原始数据 → 报告聚合根 → HTML 渲染 → 落盘
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from domains.backtest.pnl_report import (
    calc_extended_metrics,
    generate_quantstats_html,
    is_quantstats_available,
)
from domains.report import (
    HTMLReportRenderer,
    PnLReportGenerator,
    PositionReportGenerator,
    Report,
    ReportFormat,
    TradeReportGenerator,
)
from domains.report.repositories import ReportRepository

logger = logging.getLogger(__name__)


class ReportApplicationService:
    """report 应用服务（v2.7 编排层）

    职责：
    1. 接收回测结果 + 风控指标 → 生成 PnL 报告
    2. 接收持仓快照 → 生成持仓报告
    3. 接收成交记录 → 生成交易报告
    4. 报告持久化（保存到仓储 + 落盘 HTML）
    5. quantstats 集成：PnL 报告优先用 quantstats 渲染 HTML
    """

    def __init__(
        self,
        report_repo: Optional[ReportRepository] = None,
        output_dir: str = "data/reports",
    ):
        """初始化 report 应用服务

        Args:
            report_repo: 报告仓储（None 则只生成不持久化）
            output_dir: HTML 报告输出目录
        """
        self.report_repo = report_repo
        self.output_dir = output_dir
        # 确保输出目录存在
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)

    def generate_pnl_report(
        self,
        backtest_result: Dict[str, Any],
        risk_metrics: Optional[Dict[str, Any]] = None,
        benchmark_result: Optional[Dict[str, Any]] = None,
        title: str = "PnL 损益归因报告",
        save_html: bool = True,
    ) -> Report:
        """生成 PnL 报告

        Args:
            backtest_result: BacktestService 返回的字典
            risk_metrics: RiskManager.evaluate() 返回的字典
            benchmark_result: BenchmarkComparator 返回的字典
            title: 报告标题
            save_html: 是否同时落盘 HTML

        Returns:
            Report 聚合根
        """
        # v2.7: 尝试用 quantstats 计算扩展指标（合并到 risk_metrics）
        extended_metrics = self._extract_extended_metrics(backtest_result)
        if extended_metrics:
            risk_metrics = {**(risk_metrics or {}), **extended_metrics}

        report = PnLReportGenerator.build(
            backtest_result=backtest_result,
            risk_metrics=risk_metrics,
            benchmark_result=benchmark_result,
            title=title,
        )

        # 落盘 HTML（quantstats 优先，兜底纯 HTML 模板）
        if save_html:
            html = self._render_pnl_html_with_quantstats(report, backtest_result, benchmark_result)
            self._save_html(report.metadata.report_id, html)

        # 持久化
        if self.report_repo:
            self.report_repo.save(report)

        return report

    def generate_position_report(
        self,
        positions: List[Dict[str, Any]],
        title: str = "持仓分析报告",
        save_html: bool = True,
    ) -> Report:
        """生成持仓报告

        Args:
            positions: 持仓列表，每项含 code/name/shares/market_value/unrealized_pnl
            title: 报告标题
            save_html: 是否同时落盘 HTML
        """
        report = PositionReportGenerator.build(positions=positions, title=title)

        if save_html:
            html = HTMLReportRenderer.render_pnl_html(report)
            self._save_html(report.metadata.report_id, html)

        if self.report_repo:
            self.report_repo.save(report)

        return report

    def generate_trade_report(
        self,
        trades: List[Dict[str, Any]],
        title: str = "交易记录报告",
        save_html: bool = True,
    ) -> Report:
        """生成交易报告

        Args:
            trades: 成交列表，每项含 trade_id/code/side/price/shares/pnl
            title: 报告标题
            save_html: 是否同时落盘 HTML
        """
        report = TradeReportGenerator.build(trades=trades, title=title)

        if save_html:
            html = HTMLReportRenderer.render_pnl_html(report)
            self._save_html(report.metadata.report_id, html)

        if self.report_repo:
            self.report_repo.save(report)

        return report

    def get_report(self, report_id: str) -> Optional[Report]:
        """获取报告"""
        if self.report_repo is None:
            return None
        return self.report_repo.get(report_id)

    def list_reports(
        self,
        report_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[Report]:
        """列出报告"""
        if self.report_repo is None:
            return []
        return self.report_repo.list(report_type=report_type, limit=limit)

    def delete_report(self, report_id: str) -> bool:
        """删除报告（同时删除 HTML 文件）"""
        if self.report_repo is None:
            return False
        # 删除 HTML 文件
        html_path = Path(self.output_dir) / f"{report_id}.html"
        if html_path.exists():
            html_path.unlink()
        return self.report_repo.delete(report_id)

    def export_to_dict(self, report: Report) -> Dict[str, Any]:
        """导出报告为 dict（前端展示用）"""
        return report.to_dict()

    def export_to_json(self, report: Report) -> str:
        """导出报告为 JSON 字符串"""
        return json.dumps(report.to_dict(), ensure_ascii=False, indent=2)

    def export_to_html(self, report: Report) -> str:
        """导出报告为 HTML 字符串"""
        return HTMLReportRenderer.render_pnl_html(report)

    # ────────── v2.7 quantstats 集成 ──────────

    def _extract_extended_metrics(self, backtest_result: Dict[str, Any]) -> Dict[str, Any]:
        """从回测结果中提取权益曲线，用 quantstats 计算扩展指标

        Returns:
            扩展指标字典（quantstats 不可用时返回空字典）
        """
        if not is_quantstats_available():
            return {}

        equity_curve = self._extract_equity_curve(backtest_result)
        if equity_curve is None or len(equity_curve) == 0:
            return {}

        try:
            return calc_extended_metrics(equity_curve)
        except Exception as e:
            logger.warning("quantstats 扩展指标计算失败: %s", e)
            return {}

    def _extract_equity_curve(self, backtest_result: Dict[str, Any]) -> Optional[pd.Series]:
        """从回测结果中提取权益曲线

        支持多种字段名：
        - equity_curve: pd.Series 或 list
        - equity: pd.Series 或 list
        - portfolio_value: list
        """
        for key in ("equity_curve", "equity", "portfolio_value"):
            val = backtest_result.get(key)
            if val is None:
                continue
            if isinstance(val, pd.Series):
                return val
            if isinstance(val, list) and len(val) > 0:
                return pd.Series(val, dtype="float64")
        return None

    def _render_pnl_html_with_quantstats(
        self,
        report: Report,
        backtest_result: Dict[str, Any],
        benchmark_result: Optional[Dict[str, Any]] = None,
    ) -> str:
        """用 quantstats 渲染 PnL HTML（失败回退到纯 HTML 模板）"""
        if not is_quantstats_available():
            return HTMLReportRenderer.render_pnl_html(report)

        equity_curve = self._extract_equity_curve(backtest_result)
        if equity_curve is None or len(equity_curve) == 0:
            logger.warning("回测结果无 equity_curve，回退到纯 HTML 模板")
            return HTMLReportRenderer.render_pnl_html(report)

        # 提取基准曲线
        benchmark_curve = None
        if benchmark_result:
            for key in ("equity_curve", "equity", "benchmark_curve"):
                val = benchmark_result.get(key)
                if val is not None:
                    if isinstance(val, pd.Series):
                        benchmark_curve = val
                    elif isinstance(val, list) and len(val) > 0:
                        benchmark_curve = pd.Series(val, dtype="float64")
                    if benchmark_curve is not None:
                        break

        try:
            html = generate_quantstats_html(
                equity_curve,
                benchmark=benchmark_curve,
                title=report.metadata.title,
            )
            if html:
                return html
            logger.warning("quantstats 返回空 HTML，回退到纯 HTML 模板")
        except Exception as e:
            logger.error("quantstats HTML 渲染失败: %s", e, exc_info=True)

        return HTMLReportRenderer.render_pnl_html(report)

    def _save_html(self, report_id: str, html: str) -> str:
        """落盘 HTML 文件

        Returns:
            落盘文件的绝对路径
        """
        file_path = Path(self.output_dir) / f"{report_id}.html"
        file_path.write_text(html, encoding="utf-8")
        logger.info("Report HTML saved: %s", file_path)
        return str(file_path.absolute())
