"""K 线数据提供者。

包装现有 MarketDataRepository（FutuMarketDataRepository），
集成质量引擎和血缘追踪，作为 DAG 引擎的 K 线数据源。

职责：
1. 从缓存/富途获取 K 线数据（委托给现有 Repository）
2. 质量校验（委托给 QualityEngine）
3. 记录血缘（委托给 LineageTracker）
4. 上报进度

不包含业务逻辑（如复权计算、多周期映射——那些在领域层）。
"""
from __future__ import annotations

import logging
import time
from typing import Any, Optional

import pandas as pd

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
from data_infrastructure.quality.validators.kline_validator import (
    KLINE_VALIDATORS,
)
from event_bus.bus import event_bus

logger = logging.getLogger(__name__)


class KLineProvider:
    """K 线数据提供者。

    实现 DataProvider Protocol，负责 K 线数据的加载与质量保障。
    内部委托给现有的 MarketDataRepository（依赖倒置，不直接 import futu/sqlite3）。
    """

    def __init__(
        self,
        market_data_repo: Any,
        quality_engine: Optional[QualityEngine] = None,
        lineage_tracker: Optional[LineageTracker] = None,
    ) -> None:
        """
        Args:
            market_data_repo: 实现 MarketDataRepository Protocol 的仓储
                              （FutuMarketDataRepository，含 SQLite 缓存 + futu 回源）
            quality_engine: 质量引擎（可选，None 则跳过校验）
            lineage_tracker: 血缘追踪器（可选，None 则跳过记录）
        """
        self._repo = market_data_repo
        self._quality = quality_engine
        self._lineage = lineage_tracker
        self._progress: dict[str, float] = {}

        # 注册 K 线校验器
        if self._quality is not None:
            for validator in KLINE_VALIDATORS:
                self._quality.register_validator("kline", validator)

    @property
    def asset_type(self) -> AssetType:
        return AssetType.KLINE

    def load_asset(self, asset: DataAsset) -> pd.DataFrame:
        """加载 K 线数据。

        流程：
        1. 解析 asset_id 提取 code/kline_type
        2. 从 Repository 获取数据（缓存优先，缺失自动回源）
        3. 质量校验
        4. 记录血缘
        5. 返回 DataFrame

        支持 asset.metadata 中的 adjust 参数（默认 qfq）。
        """
        start_time = time.perf_counter()
        code, kline_type = self._parse_asset_id(asset.asset_id)
        adjust = asset.metadata.get("adjust", "qfq") if asset.metadata else "qfq"
        self._progress[asset.asset_id] = 0.1

        # 上报进度
        self._publish_progress(asset.asset_id, 0.1, "开始加载 K 线")

        # 获取数据（委托给现有 Repository，自动缓存+回源）
        fetch_start = time.perf_counter()
        df = self._repo.get_kline(
            code=code,
            kline_type=kline_type,
            adjust=adjust,
        )
        fetch_duration = (time.perf_counter() - fetch_start) * 1000
        self._progress[asset.asset_id] = 0.6
        self._publish_progress(asset.asset_id, 0.6, f"获取 {len(df)} 条数据")

        # 质量校验
        quality_score = 100.0
        quality_issues: list[str] = []
        quality_duration = 0.0
        if self._quality is not None and df is not None and not df.empty:
            quality_start = time.perf_counter()
            result = self._quality.validate(
                asset.asset_id, "kline", df
            )
            quality_duration = (time.perf_counter() - quality_start) * 1000
            quality_score = result.score
            quality_issues = [i.message for i in result.issues]

            if not result.passed:
                logger.warning(
                    "[kline_provider] %s 质量校验未通过 (score=%.1f)",
                    asset.asset_id,
                    quality_score,
                )
            self._progress[asset.asset_id] = 0.9

        # 记录血缘
        if self._lineage is not None:
            total_duration = (time.perf_counter() - start_time) * 1000
            record = LineageRecord(
                lineage_id=LineageTrackerImpl.make_lineage_id(),
                asset_id=asset.asset_id,
                version=asset.version,
                source_type=SourceType.RAW_DATA,
                upstream_assets=[],  # K 线是原始数据，无上游
                processing_steps=[
                    ProcessingStep(
                        name="fetch",
                        engine="futu_opend",
                        duration_ms=fetch_duration,
                    ),
                    ProcessingStep(
                        name="validate",
                        engine="quality_engine",
                        duration_ms=quality_duration if self._quality else 0.0,
                    ),
                ],
                compute_engine="futu_opend",
                compute_duration_ms=total_duration,
                quality_score=quality_score,
                quality_issues=quality_issues,
            )
            self._lineage.record_lineage(record)

        self._progress[asset.asset_id] = 1.0
        self._publish_progress(asset.asset_id, 1.0, "完成")
        self._progress.pop(asset.asset_id, None)

        return df

    def get_progress(self, asset_id: str) -> float:
        return self._progress.get(asset_id, 0.0)

    def cancel(self, asset_id: str) -> None:
        self._progress.pop(asset_id, None)

    @staticmethod
    def _parse_asset_id(asset_id: str) -> tuple[str, str]:
        """解析 asset_id 提取 code 和 kline_type。

        asset_id 格式：kline:{code}:{kline_type}
        例如：kline:SH.600519:K_DAY
        """
        parts = asset_id.split(":")
        if len(parts) < 3:
            raise ValueError(f"无效的 K 线 asset_id: {asset_id}")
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
