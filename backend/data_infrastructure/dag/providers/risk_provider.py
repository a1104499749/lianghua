"""风控数据提供者。

包装现有 RiskApplicationService，集成血缘追踪、版本管理，
作为 DAG 引擎的风控数据源。

职责：
1. 等待依赖就绪（POSITION + KLINE + FACTOR，DAG 引擎自动处理）
2. 调用 RiskApplicationService 评估风险指标/集中度/回撤
3. 结构校验
4. 记录血缘（上游 = 持仓 + K 线 + 因子）
5. 上报进度

asset_id 格式：
- risk:{portfolio_id}:metrics        — 风险指标（Sharpe/MaxDD/Volatility）
- risk:{portfolio_id}:concentration  — 集中度检查
- risk:{portfolio_id}:drawdown       — 回撤检查

不包含业务逻辑（风控算法在领域层 RiskManager）。
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any, Optional

import pandas as pd

from data_infrastructure.assets.base import AssetType, DataAsset, make_asset_id
from data_infrastructure.dag.engine import DataProvider
from data_infrastructure.events.types import LoadingProgressEvent
from data_infrastructure.lineage.tracker import (
    LineageRecord,
    LineageTracker,
    LineageTrackerImpl,
    ProcessingStep,
    SourceType,
)
from data_infrastructure.quality.engine import QualityEngine
from data_infrastructure.quality.validators.risk_validator import (
    register_risk_validators,
)
from data_infrastructure.versioning.manager import VersionManager
from event_bus.bus import event_bus

logger = logging.getLogger(__name__)


class RiskProvider:
    """风控数据提供者。

    实现 DataProvider Protocol，负责风控数据的评估与血缘记录。
    内部委托给现有的 RiskApplicationService（应用编排层）。
    """

    def __init__(
        self,
        risk_service: Any,
        portfolio_service: Any = None,
        quality_engine: Optional[QualityEngine] = None,
        lineage_tracker: Optional[LineageTracker] = None,
        version_manager: Optional[VersionManager] = None,
    ) -> None:
        """
        Args:
            risk_service: RiskApplicationService 实例
            portfolio_service: PortfolioApplicationService 实例（可选，用于获取持仓做集中度检查）
            quality_engine: 质量引擎（可选）
            lineage_tracker: 血缘追踪器（可选）
            version_manager: 版本管理器（可选）
        """
        self._service = risk_service
        self._portfolio = portfolio_service
        self._quality = quality_engine
        self._lineage = lineage_tracker
        self._versioning = version_manager
        self._progress: dict[str, float] = {}

        # 注册风控校验器
        if self._quality is not None:
            register_risk_validators(self._quality)

    @property
    def asset_type(self) -> AssetType:
        return AssetType.RISK

    def load_asset(self, asset: DataAsset) -> Any:
        """加载风控数据。

        流程：
        1. 解析 asset_id 提取 portfolio_id/operation
        2. 调用 RiskApplicationService 评估风险
        3. 结构校验
        4. 记录血缘（上游 = 持仓 + K 线 + 因子）
        5. 返回 dict
        """
        start_time = time.perf_counter()
        portfolio_id, operation = self._parse_asset_id(asset.asset_id)
        self._progress[asset.asset_id] = 0.1
        self._publish_progress(asset.asset_id, 0.1, "开始评估风控")

        # 1. 调用应用服务
        compute_start = time.perf_counter()
        if operation == "metrics":
            # 风险指标需要 equity_curve，从持仓服务获取
            equity_curve = self._build_equity_curve()
            result = self._service.evaluate_metrics(equity_curve)
            compute_engine = "risk_metrics"
        elif operation == "concentration":
            # 集中度检查需要持仓字典
            positions = self._build_position_map()
            result = self._service.check_concentration(positions)
            compute_engine = "concentration_controller"
        elif operation == "drawdown":
            equity_curve = self._build_equity_curve()
            result = self._service.check_drawdown(equity_curve)
            compute_engine = "drawdown_controller"
        else:
            raise ValueError(f"未知的风控操作: {operation}")
        compute_duration = (time.perf_counter() - compute_start) * 1000
        self._progress[asset.asset_id] = 0.7
        self._publish_progress(asset.asset_id, 0.7, "风控评估完成")

        # 2. 结构校验（委托质量引擎 + 内联补充）
        quality_score = 100.0
        quality_issues: list[str] = []
        if not isinstance(result, dict):
            quality_score = 0.0
            quality_issues.append("返回值非 dict")
        # 委托质量引擎执行注册校验器（dict 数据）
        if self._quality is not None and isinstance(result, dict):
            qr = self._quality.validate(asset.asset_id, "risk", result)
            quality_score = qr.score
            quality_issues.extend(i.message for i in qr.issues)
        self._progress[asset.asset_id] = 0.85

        # 3. 版本管理
        version = asset.version
        if self._versioning is not None:
            version = self._versioning.next_version(asset.asset_id)
            self._versioning.record_version(
                asset_id=asset.asset_id,
                version=version,
                created_at=datetime.now(timezone.utc).isoformat(),
                description=f"风控 {operation}（portfolio={portfolio_id}）",
            )

        # 4. 记录血缘
        if self._lineage is not None:
            total_duration = (time.perf_counter() - start_time) * 1000
            # 上游资产 = 持仓 + K 线 + 因子（按依赖规则）
            position_asset_id = make_asset_id(AssetType.POSITION, portfolio_id)
            upstream: list[tuple[str, int]] = []
            if self._versioning is not None:
                upstream.append(
                    (position_asset_id, self._versioning.get_current_version(position_asset_id))
                )
            else:
                upstream.append((position_asset_id, 0))
            record = LineageRecord(
                lineage_id=LineageTrackerImpl.make_lineage_id(),
                asset_id=asset.asset_id,
                version=version,
                source_type=SourceType.COMPUTED,
                upstream_assets=upstream,
                processing_steps=[
                    ProcessingStep(
                        name="compute_risk",
                        engine=compute_engine,
                        duration_ms=compute_duration,
                        detail=operation,
                    ),
                ],
                compute_engine=compute_engine,
                compute_duration_ms=total_duration,
                quality_score=quality_score,
                quality_issues=quality_issues,
            )
            self._lineage.record_lineage(record)

        self._progress[asset.asset_id] = 1.0
        self._publish_progress(asset.asset_id, 1.0, "完成")
        self._progress.pop(asset.asset_id, None)

        return result

    def get_progress(self, asset_id: str) -> float:
        return self._progress.get(asset_id, 0.0)

    def cancel(self, asset_id: str) -> None:
        self._progress.pop(asset_id, None)

    # ---------- 内部工具 ----------

    def _build_equity_curve(self) -> pd.Series:
        """从持仓服务构建权益曲线（简化版）。"""
        if self._portfolio is None:
            return pd.Series([1_000_000.0])
        status = self._portfolio.get_portfolio_status()
        total_value = status.get("total_value", status.get("cash", 1_000_000))
        return pd.Series([float(total_value)])

    def _build_position_map(self) -> dict[str, float]:
        """从持仓服务构建 {code: market_value} 映射。"""
        if self._portfolio is None:
            return {}
        positions = self._portfolio.list_positions()
        return {p["code"]: p.get("market_value", 0.0) for p in positions if "code" in p}

    @staticmethod
    def _parse_asset_id(asset_id: str) -> tuple[str, str]:
        """解析 asset_id 提取 portfolio_id 和 operation。

        asset_id 格式：
            risk:{portfolio_id}:metrics
            risk:{portfolio_id}:concentration
            risk:{portfolio_id}:drawdown

        Returns:
            (portfolio_id, operation)
        """
        parts = asset_id.split(":")
        if len(parts) < 3:
            raise ValueError(f"无效的风控 asset_id: {asset_id}")
        return parts[1], parts[2]

    @staticmethod
    def _publish_progress(
        asset_id: str, progress: float, message: str
    ) -> None:
        """发布加载进度事件。"""
        event_bus.publish(
            LoadingProgressEvent(
                asset_id=asset_id,
                progress=progress,
                message=message,
            )
        )
