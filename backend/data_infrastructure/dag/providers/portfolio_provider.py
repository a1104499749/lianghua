"""持仓数据提供者。

包装现有 PortfolioApplicationService，集成血缘追踪、版本管理，
作为 DAG 引擎的持仓数据源。

职责：
1. 调用 PortfolioApplicationService 获取持仓/订单/成交
2. 结构校验
3. 记录血缘（持仓为 append-only 交易数据，无上游数据依赖）
4. 上报进度

asset_id 格式：
- position:{portfolio_id}                — 全部持仓，返回 list[dict]
- position:{portfolio_id}:status         — 组合状态，返回 dict
- position:{portfolio_id}:{code}         — 单股持仓，返回 dict

持仓数据是 append-only 交易驱动的，无上游数据依赖（不同于因子依赖 K 线）。
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any, Optional

from data_infrastructure.assets.base import AssetType, DataAsset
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
from data_infrastructure.quality.validators.portfolio_validator import (
    PORTFOLIO_VALIDATORS,
)
from data_infrastructure.versioning.manager import VersionManager
from event_bus.bus import event_bus

logger = logging.getLogger(__name__)


class PortfolioProvider:
    """持仓数据提供者。

    实现 DataProvider Protocol，负责持仓数据的加载与血缘记录。
    内部委托给现有的 PortfolioApplicationService（应用编排层）。

    依赖倒置：不直接 import sqlite3，通过注入的 ApplicationService 访问。
    """

    def __init__(
        self,
        portfolio_service: Any,
        quality_engine: Optional[QualityEngine] = None,
        lineage_tracker: Optional[LineageTracker] = None,
        version_manager: Optional[VersionManager] = None,
    ) -> None:
        """
        Args:
            portfolio_service: PortfolioApplicationService 实例
            quality_engine: 质量引擎（可选）
            lineage_tracker: 血缘追踪器（可选）
            version_manager: 版本管理器（可选）
        """
        self._service = portfolio_service
        self._quality = quality_engine
        self._lineage = lineage_tracker
        self._versioning = version_manager
        self._progress: dict[str, float] = {}

        # 注册持仓校验器
        if self._quality is not None:
            for validator in PORTFOLIO_VALIDATORS:
                self._quality.register_validator("portfolio", validator)

    @property
    def asset_type(self) -> AssetType:
        return AssetType.POSITION

    def load_asset(self, asset: DataAsset) -> Any:
        """加载持仓数据。

        流程：
        1. 解析 asset_id 提取 portfolio_id/operation/code
        2. 调用 PortfolioApplicationService 获取数据
        3. 结构校验
        4. 记录血缘（append-only，无上游）
        5. 返回 list[dict] 或 dict
        """
        start_time = time.perf_counter()
        portfolio_id, operation, code = self._parse_asset_id(asset.asset_id)
        self._progress[asset.asset_id] = 0.1
        self._publish_progress(asset.asset_id, 0.1, "开始加载持仓")

        # 1. 调用应用服务
        fetch_start = time.perf_counter()
        if operation == "status":
            result = self._service.get_portfolio_status()
            data_engine = "portfolio_status"
        elif operation == "positions":
            result = self._service.list_positions()
            data_engine = "position_repo"
        elif operation == "orders":
            result = self._service.list_orders()
            data_engine = "order_repo"
        elif operation == "trades":
            result = self._service.list_trades()
            data_engine = "trade_repo"
        elif operation == "single":
            # 单股持仓：从全部持仓中过滤
            all_positions = self._service.list_positions()
            result = next(
                (p for p in all_positions if p.get("code") == code),
                {"code": code, "error": "无持仓"},
            )
            data_engine = "position_repo"
        else:
            raise ValueError(f"未知的持仓操作: {operation}")
        fetch_duration = (time.perf_counter() - fetch_start) * 1000
        self._progress[asset.asset_id] = 0.7
        self._publish_progress(asset.asset_id, 0.7, "持仓数据就绪")

        # 2. 结构校验（委托质量引擎 + 内联补充）
        quality_score = 100.0
        quality_issues: list[str] = []
        if result is None:
            quality_score = 0.0
            quality_issues.append("返回值为 None")
        elif isinstance(result, list) and len(result) == 0:
            quality_score = 80.0  # 空持仓不算错误，但降分
        # 委托质量引擎执行注册校验器（list/dict 数据）
        if self._quality is not None and result is not None:
            qr = self._quality.validate(asset.asset_id, "portfolio", result)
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
                description=f"持仓 {operation}（portfolio={portfolio_id}）",
            )

        # 4. 记录血缘（持仓为 append-only 原始数据，无上游）
        if self._lineage is not None:
            total_duration = (time.perf_counter() - start_time) * 1000
            record = LineageRecord(
                lineage_id=LineageTrackerImpl.make_lineage_id(),
                asset_id=asset.asset_id,
                version=version,
                source_type=SourceType.RAW_DATA,
                upstream_assets=[],  # append-only，无上游
                processing_steps=[
                    ProcessingStep(
                        name="fetch_position",
                        engine=data_engine,
                        duration_ms=fetch_duration,
                        detail=operation,
                    ),
                ],
                compute_engine=data_engine,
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

    @staticmethod
    def _parse_asset_id(asset_id: str) -> tuple[str, str, Optional[str]]:
        """解析 asset_id 提取 portfolio_id、operation、code。

        asset_id 格式：
            position:{portfolio_id}                — 全部持仓
            position:{portfolio_id}:status         — 组合状态
            position:{portfolio_id}:orders         — 订单列表
            position:{portfolio_id}:trades         — 成交列表
            position:{portfolio_id}:{code}         — 单股持仓

        Returns:
            (portfolio_id, operation, code)
            operation 为 "positions" / "status" / "orders" / "trades" / "single"
            code 仅在单股持仓时非 None
        """
        parts = asset_id.split(":")
        if len(parts) < 2:
            raise ValueError(f"无效的持仓 asset_id: {asset_id}")
        portfolio_id = parts[1]
        if len(parts) == 2:
            return portfolio_id, "positions", None
        suffix = parts[2]
        if suffix == "status":
            return portfolio_id, "status", None
        if suffix == "orders":
            return portfolio_id, "orders", None
        if suffix == "trades":
            return portfolio_id, "trades", None
        # 否则视为股票代码
        return portfolio_id, "single", suffix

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
