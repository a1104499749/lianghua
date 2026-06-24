"""实时行情数据提供者。

包装现有实时行情源（ws_hub / FutuMarketDataRepository 实时缓存），
集成血缘追踪，作为 DAG 引擎的实时行情数据源。

职责：
1. 从实时行情缓存获取最新报价
2. 结构校验（价格正数、时间戳有效）
3. 记录血缘（实时行情为原始数据，无上游）
4. 上报进度

asset_id 格式：
- realtime_quote:{code}  — 最新报价，返回 dict

实时行情是原始数据流，无上游依赖。TTL 极短（秒级），
DAG 引擎对 REALTIME_QUOTE 类型不做长期缓存。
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
from data_infrastructure.quality.validators.realtime_validator import (
    REALTIME_VALIDATORS,
)
from data_infrastructure.versioning.manager import VersionManager
from event_bus.bus import event_bus

logger = logging.getLogger(__name__)


class RealtimeProvider:
    """实时行情数据提供者。

    实现 DataProvider Protocol，负责实时行情数据的获取与血缘记录。
    内部委托给注入的实时行情源（realtime_quote_repo）。

    依赖倒置：不直接 import futu，通过注入的 Repository 协议访问。
    """

    def __init__(
        self,
        realtime_quote_repo: Any,
        quality_engine: Optional[QualityEngine] = None,
        lineage_tracker: Optional[LineageTracker] = None,
        version_manager: Optional[VersionManager] = None,
    ) -> None:
        """
        Args:
            realtime_quote_repo: 实时行情仓储（需实现 get_latest_quote(code) 方法）
            quality_engine: 质量引擎（可选）
            lineage_tracker: 血缘追踪器（可选）
            version_manager: 版本管理器（可选，实时行情通常不版本化）
        """
        self._repo = realtime_quote_repo
        self._quality = quality_engine
        self._lineage = lineage_tracker
        self._versioning = version_manager
        self._progress: dict[str, float] = {}

        # 注册实时行情校验器
        if self._quality is not None:
            for validator in REALTIME_VALIDATORS:
                self._quality.register_validator("realtime_quote", validator)

    @property
    def asset_type(self) -> AssetType:
        return AssetType.REALTIME_QUOTE

    def load_asset(self, asset: DataAsset) -> Any:
        """加载实时行情数据。

        流程：
        1. 解析 asset_id 提取 code
        2. 从实时行情仓储获取最新报价
        3. 结构校验（价格正数、时间戳有效）
        4. 记录血缘（原始数据，无上游）
        5. 返回 dict
        """
        start_time = time.perf_counter()
        code = self._parse_asset_id(asset.asset_id)
        self._progress[asset.asset_id] = 0.1
        self._publish_progress(asset.asset_id, 0.1, "获取实时行情")

        # 1. 获取最新报价
        fetch_start = time.perf_counter()
        result = self._repo.get_latest_quote(code)
        fetch_duration = (time.perf_counter() - fetch_start) * 1000
        self._progress[asset.asset_id] = 0.7

        # 2. 结构校验（委托质量引擎 + 内联补充）
        quality_score = 100.0
        quality_issues: list[str] = []
        if result is None:
            quality_score = 0.0
            quality_issues.append("无实时行情数据")
        # 委托质量引擎执行注册校验器（dict 数据）
        if self._quality is not None and result is not None:
            qr = self._quality.validate(asset.asset_id, "realtime_quote", result)
            quality_score = qr.score
            quality_issues.extend(i.message for i in qr.issues)
        elif result is not None and isinstance(result, dict):
            # 无质量引擎时保留内联校验
            price = result.get("price", 0)
            if price <= 0:
                quality_score = 50.0
                quality_issues.append(f"价格异常: {price}")
        self._progress[asset.asset_id] = 0.85

        # 3. 版本管理（实时行情通常跳过）
        version = asset.version

        # 4. 记录血缘
        if self._lineage is not None:
            total_duration = (time.perf_counter() - start_time) * 1000
            record = LineageRecord(
                lineage_id=LineageTrackerImpl.make_lineage_id(),
                asset_id=asset.asset_id,
                version=version,
                source_type=SourceType.RAW_DATA,
                upstream_assets=[],  # 实时行情为原始数据流，无上游
                processing_steps=[
                    ProcessingStep(
                        name="fetch_realtime",
                        engine="realtime_quote_repo",
                        duration_ms=fetch_duration,
                        detail=code,
                    ),
                ],
                compute_engine="realtime_quote_repo",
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
    def _parse_asset_id(asset_id: str) -> str:
        """解析 asset_id 提取 code。

        asset_id 格式：realtime_quote:{code}
        """
        parts = asset_id.split(":")
        if len(parts) < 2:
            raise ValueError(f"无效的实时行情 asset_id: {asset_id}")
        return parts[1]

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
