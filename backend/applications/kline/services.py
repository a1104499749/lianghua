"""
kline BFF 聚合应用服务（v2.7 DDD applications/kline/services.py）

依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §6.2 + §8.1
依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.4 方案 A

编排 6 个领域的 markers 聚合：
  - factor: 因子信号（FactorCalculator 计算的极值点）
  - strategy: 策略买卖信号（StrategyApplicationService.generate_signals）
  - portfolio: 持仓买卖（PortfolioService 订单/成交）
  - risk: 风险事件（RiskApplicationService 风控触发）
  - backtest: 回测交易点（BacktestApplicationService 回测 trades）
  - monitor: 预警事件（AlertApplicationService 告警日志）

前端不跨领域 import，DDD 合规。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import pandas as pd

logger = logging.getLogger(__name__)


# ===== Marker 颜色/形状配置（与前端 MARKER_SOURCE_CONFIG 对齐）=====

MARKER_STYLE: Dict[str, Dict[str, str]] = {
    "factor": {"color": "#22c55e", "shape": "circle", "position": "belowBar"},
    "strategy": {"color": "#22c55e", "shape": "arrowUp", "position": "aboveBar"},
    "portfolio": {"color": "#3b82f6", "shape": "arrowUp", "position": "aboveBar"},
    "risk": {"color": "#ef4444", "shape": "circle", "position": "aboveBar"},
    "backtest": {"color": "#eab308", "shape": "circle", "position": "belowBar"},
    "monitor": {"color": "#f97316", "shape": "square", "position": "aboveBar"},
}


@dataclass
class KLineMarkerRequest:
    """K 线 markers 聚合请求"""
    code: str
    sources: List[str] = field(default_factory=list)  # factor/strategy/portfolio/risk/backtest/monitor
    time_range: str = "1Y"  # 1M/3M/6M/1Y/3Y/ALL
    kline_type: str = "K_DAY"


class KLineMarkerApplicationService:
    """K 线 markers BFF 聚合应用服务

    编排 6 个领域服务，聚合为统一的 KLineMarker 格式。
    各领域服务通过依赖注入接收（由 presentation/deps.py 装配）。
    """

    def __init__(
        self,
        market_data_svc: Optional[Any] = None,
        strategy_svc: Optional[Any] = None,
        portfolio_svc: Optional[Any] = None,
        backtest_svc: Optional[Any] = None,
        alert_svc: Optional[Any] = None,
        risk_svc: Optional[Any] = None,
    ) -> None:
        self.market_data_svc = market_data_svc
        self.strategy_svc = strategy_svc
        self.portfolio_svc = portfolio_svc
        self.backtest_svc = backtest_svc
        self.alert_svc = alert_svc
        self.risk_svc = risk_svc

    def aggregate(self, req: KLineMarkerRequest) -> List[Dict[str, Any]]:
        """聚合多个领域的 markers

        Args:
            req: 聚合请求

        Returns:
            KLineMarker 字典列表（与前端 KLineMarker 接口对齐）
        """
        if not req.sources:
            return []

        # 计算时间范围
        start_date = self._compute_start_date(req.time_range)

        markers: List[Dict[str, Any]] = []
        for source in req.sources:
            try:
                source_markers = self._fetch_source_markers(source, req, start_date)
                markers.extend(source_markers)
            except Exception as e:
                logger.warning("fetch markers from %s failed: %s", source, e, exc_info=True)

        # 按时间排序
        markers.sort(key=lambda m: str(m.get("time", "")))
        return markers

    def _compute_start_date(self, time_range: str) -> Optional[datetime]:
        """根据 time_range 计算起始日期"""
        now = datetime.now(timezone.utc)
        mapping = {
            "1M": timedelta(days=30),
            "3M": timedelta(days=90),
            "6M": timedelta(days=180),
            "1Y": timedelta(days=365),
            "3Y": timedelta(days=365 * 3),
            "ALL": None,
        }
        delta = mapping.get(time_range, timedelta(days=365))
        if delta is None:
            return None
        return now - delta

    def _fetch_source_markers(
        self, source: str, req: KLineMarkerRequest, start_date: Optional[datetime]
    ) -> List[Dict[str, Any]]:
        """从单个领域拉取 markers"""
        fetcher = {
            "factor": self._fetch_factor_markers,
            "strategy": self._fetch_strategy_markers,
            "portfolio": self._fetch_portfolio_markers,
            "risk": self._fetch_risk_markers,
            "backtest": self._fetch_backtest_markers,
            "monitor": self._fetch_monitor_markers,
        }.get(source)
        if fetcher is None:
            return []
        return fetcher(req, start_date)

    # ===== 各领域 markers 拉取 =====

    def _fetch_factor_markers(
        self, req: KLineMarkerRequest, start_date: Optional[datetime]
    ) -> List[Dict[str, Any]]:
        """因子信号 markers（RSI 超买超卖、MACD 金叉死叉等）

        v2.7: 从 K 线计算因子，提取极值点作为 markers。
        """
        try:
            if self.market_data_svc is None or self.market_data_svc.repository is None:
                return []
            df = self.market_data_svc.repository.get_kline(code=req.code, kline_type=req.kline_type)
            if len(df) < 30:
                return []
            # 修复：get_kline(count=0) 会把 time_key 设为索引，这里确保它是列
            if "time_key" not in df.columns:
                df = df.reset_index(drop=False)

            from domains.factor.services import FactorCalculator
            calc = FactorCalculator()
            factors_df = calc.batch_compute(["rsi_14", "macd_signal"], df)

            markers: List[Dict[str, Any]] = []
            style = MARKER_STYLE["factor"]

            # RSI 超买（>70）/ 超卖（<30）
            if "rsi_14" in factors_df.columns:
                rsi = factors_df["rsi_14"]
                for i, (idx, val) in enumerate(rsi.items()):
                    if pd.isna(val):
                        continue
                    time_key = str(df.iloc[i]["time_key"]) if i < len(df) else str(idx)
                    if val > 70:
                        markers.append(self._make_marker(
                            time=time_key, source="factor",
                            text=f"RSI超买 {val:.0f}",
                            shape="circle", color="#ef4444", position="aboveBar",
                            raw={"factor": "rsi_14", "value": float(val), "signal": "overbought"},
                        ))
                    elif val < 30:
                        markers.append(self._make_marker(
                            time=time_key, source="factor",
                            text=f"RSI超卖 {val:.0f}",
                            shape="circle", color="#22c55e", position="belowBar",
                            raw={"factor": "rsi_14", "value": float(val), "signal": "oversold"},
                        ))

            # MACD 金叉/死叉
            if "macd_signal" in factors_df.columns:
                macd_sig = factors_df["macd_signal"]
                for i in range(1, len(macd_sig)):
                    prev, curr = macd_sig.iloc[i - 1], macd_sig.iloc[i]
                    if pd.isna(prev) or pd.isna(curr):
                        continue
                    time_key = str(df.iloc[i]["time_key"])
                    if prev <= 0 and curr > 0:
                        markers.append(self._make_marker(
                            time=time_key, source="factor",
                            text="MACD金叉",
                            shape="arrowUp", color="#22c55e", position="belowBar",
                            raw={"factor": "macd_signal", "signal": "golden_cross"},
                        ))
                    elif prev >= 0 and curr < 0:
                        markers.append(self._make_marker(
                            time=time_key, source="factor",
                            text="MACD死叉",
                            shape="arrowDown", color="#ef4444", position="aboveBar",
                            raw={"factor": "macd_signal", "signal": "death_cross"},
                        ))

            return self._filter_by_date(markers, start_date)
        except Exception as e:
            logger.warning("factor markers failed: %s", e)
            return []

    def _fetch_strategy_markers(
        self, req: KLineMarkerRequest, start_date: Optional[datetime]
    ) -> List[Dict[str, Any]]:
        """策略买卖信号 markers"""
        try:
            if self.market_data_svc is None or self.market_data_svc.repository is None:
                return []
            df = self.market_data_svc.repository.get_kline(code=req.code, kline_type=req.kline_type)
            if len(df) < 30:
                return []
            # 修复：get_kline(count=0) 会把 time_key 设为索引，这里确保它是列
            if "time_key" not in df.columns:
                df = df.reset_index(drop=False)

            # 用 MA 交叉策略生成信号（示例）
            if self.strategy_svc is None:
                from applications.strategy.services import StrategyApplicationService
                strategy_svc = StrategyApplicationService()
            else:
                strategy_svc = self.strategy_svc
            available = strategy_svc.list_strategies()
            if not available:
                return []

            signals = strategy_svc.generate_signals(available[0], df)
            markers: List[Dict[str, Any]] = []
            for i, (idx, sig) in enumerate(signals.items()):
                if sig == 0 or pd.isna(sig):
                    continue
                time_key = str(df.iloc[i]["time_key"]) if i < len(df) else str(idx)
                if sig > 0:
                    markers.append(self._make_marker(
                        time=time_key, source="strategy",
                        text="策略买入",
                        shape="arrowUp", color="#22c55e", position="belowBar",
                        raw={"strategy": available[0], "signal": int(sig)},
                    ))
                elif sig < 0:
                    markers.append(self._make_marker(
                        time=time_key, source="strategy",
                        text="策略卖出",
                        shape="arrowDown", color="#ef4444", position="aboveBar",
                        raw={"strategy": available[0], "signal": int(sig)},
                    ))
            return self._filter_by_date(markers, start_date)
        except Exception as e:
            logger.warning("strategy markers failed: %s", e)
            return []

    def _fetch_portfolio_markers(
        self, req: KLineMarkerRequest, start_date: Optional[datetime]
    ) -> List[Dict[str, Any]]:
        """真实成交 markers（从 portfolio 成交记录拉取）"""
        try:
            if self.portfolio_svc is None:
                return []
            start_str = ""
            if start_date is not None:
                start_str = start_date.strftime("%Y%m%d")
            markers = self.portfolio_svc.get_trade_markers(
                code=req.code, start_date=start_str or None
            )
            style = MARKER_STYLE["portfolio"]
            for m in markers:
                m["color"] = style["color"]
            return markers
        except Exception as e:
            logger.warning("portfolio markers failed: %s", e)
            return []

    def _fetch_risk_markers(
        self, req: KLineMarkerRequest, start_date: Optional[datetime]
    ) -> List[Dict[str, Any]]:
        """风险事件 markers（风控触发记录）

        v2.7: risk 领域目前无持久化事件流，返回空。
        后续接入 RiskApplicationService 的事件日志后填充。
        """
        return []

    def _fetch_backtest_markers(
        self, req: KLineMarkerRequest, start_date: Optional[datetime]
    ) -> List[Dict[str, Any]]:
        """回测交易点 markers

        v2.7: 从最近一次回测的 trades 拉取。
        """
        try:
            if self.backtest_svc is None or self.backtest_svc.repository is None:
                return []
            backtests = self.backtest_svc.repository.list()
            if not backtests:
                return []
            # 取最近一次回测
            latest = backtests[-1]
            markers: List[Dict[str, Any]] = []
            for trade in latest.trades:
                time_key = trade.get("time_key", "")
                side = trade.get("side", "")
                if side == "buy":
                    markers.append(self._make_marker(
                        time=time_key, source="backtest",
                        text=f"回测买入",
                        shape="arrowUp", color="#eab308", position="belowBar",
                        raw=trade,
                    ))
                elif side == "sell":
                    markers.append(self._make_marker(
                        time=time_key, source="backtest",
                        text=f"回测卖出",
                        shape="arrowDown", color="#eab308", position="aboveBar",
                        raw=trade,
                    ))
            return self._filter_by_date(markers, start_date)
        except Exception as e:
            logger.warning("backtest markers failed: %s", e)
            return []

    def _fetch_monitor_markers(
        self, req: KLineMarkerRequest, start_date: Optional[datetime]
    ) -> List[Dict[str, Any]]:
        """预警事件 markers（告警触发日志）"""
        try:
            if self.alert_svc is None:
                return []
            logs = self.alert_svc.list_logs(code=req.code, limit=100)
            markers: List[Dict[str, Any]] = []
            for log in logs:
                time_key = log.get("trigger_time", log.get("time_key", ""))
                markers.append(self._make_marker(
                    time=time_key, source="monitor",
                    text=log.get("rule_name", "预警"),
                    shape="square", color="#f97316", position="aboveBar",
                    raw=log,
                ))
            return self._filter_by_date(markers, start_date)
        except Exception as e:
            logger.warning("monitor markers failed: %s", e)
            return []

    # ===== 工具方法 =====

    @staticmethod
    def _make_marker(
        time: str, source: str, text: str,
        shape: str, color: str, position: str, raw: Any = None,
    ) -> Dict[str, Any]:
        """构造 KLineMarker 字典（与前端 KLineMarker 接口对齐）"""
        return {
            "time": time,
            "source": source,
            "text": text,
            "shape": shape,
            "color": color,
            "position": position,
            "raw": raw,
        }

    @staticmethod
    def _filter_by_date(
        markers: List[Dict[str, Any]], start_date: Optional[datetime]
    ) -> List[Dict[str, Any]]:
        """按起始日期过滤 markers"""
        if start_date is None:
            return markers
        start_str = start_date.strftime("%Y-%m-%d")
        result: List[Dict[str, Any]] = []
        for m in markers:
            time_str = str(m.get("time", ""))[:10]
            if time_str >= start_str:
                result.append(m)
        return result
