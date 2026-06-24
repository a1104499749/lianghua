"""预警数据提供者。

包装现有 AlertApplicationService，集成血缘追踪、版本管理，
作为 DAG 引擎的预警数据源。

职责：
1. 等待依赖就绪（SIGNAL + REALTIME_QUOTE，DAG 引擎自动处理）
2. 调用 AlertApplicationService 获取规则/日志/统计
3. 结构校验
4. 记录血缘（上游 = 信号 + 实时行情）
5. 上报进度

asset_id 格式：
- alert:{code}:rules   — 预警规则列表
- alert:{code}:logs    — 预警日志
- alert:{code}:stats   — 预警统计
- alert:all:rules      — 全部规则

不包含业务逻辑（预警引擎在领域层 AlertEngine）。
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any, Optional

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
from data_infrastructure.quality.validators.alert_validator import (
    register_alert_validators,
)
from data_infrastructure.versioning.manager import VersionManager
from event_bus.bus import event_bus

logger = logging.getLogger(__name__)


class AlertProvider:
    """预警数据提供者。

    实现 DataProvider Protocol，负责预警数据的加载与血缘记录。
    内部委托给现有的 AlertApplicationService（应用编排层）。
    """

    def __init__(
        self,
        alert_service: Any,
        quality_engine: Optional[QualityEngine] = None,
        lineage_tracker: Optional[LineageTracker] = None,
        version_manager: Optional[VersionManager] = None,
    ) -> None:
        """
        Args:
            alert_service: AlertApplicationService 实例
            quality_engine: 质量引擎（可选）
            lineage_tracker: 血缘追踪器（可选）
            version_manager: 版本管理器（可选）
        """
        self._service = alert_service
        self._quality = quality_engine
        self._lineage = lineage_tracker
        self._versioning = version_manager
        self._progress: dict[str, float] = {}

        # 注册预警校验器
        if self._quality is not None:
            register_alert_validators(self._quality)

    @property
    def asset_type(self) -> AssetType:
        return AssetType.ALERT

    def load_asset(self, asset: DataAsset) -> Any:
        """加载预警数据。

        流程：
        1. 解析 asset_id 提取 code/operation
        2. 调用 AlertApplicationService 获取数据
        3. 结构校验
        4. 记录血缘（上游 = 信号 + 实时行情）
        5. 返回 list[dict] 或 dict
        """
        start_time = time.perf_counter()
        code, operation = self._parse_asset_id(asset.asset_id)
        self._progress[asset.asset_id] = 0.1
        self._publish_progress(asset.asset_id, 0.1, "开始加载预警")

        # 1. 调用应用服务
        fetch_start = time.perf_counter()
        if operation == "rules":
            filter_code = None if code == "all" else code
            result = self._service.list_rules(code=filter_code)
            data_engine = "alert_engine"
        elif operation == "logs":
            filter_code = None if code == "all" else code
            result = self._service.list_logs(code=filter_code)
            data_engine = "alert_log_repo"
        elif operation == "stats":
            result = self._service.stats()
            data_engine = "alert_engine"
        else:
            raise ValueError(f"未知的预警操作: {operation}")
        fetch_duration = (time.perf_counter() - fetch_start) * 1000
        self._progress[asset.asset_id] = 0.7
        self._publish_progress(asset.asset_id, 0.7, "预警数据就绪")

        # 2. 结构校验（委托质量引擎 + 内联补充）
        quality_score = 100.0
        quality_issues: list[str] = []
        if result is None:
            quality_score = 0.0
            quality_issues.append("返回值为 None")
        elif isinstance(result, list) and len(result) == 0:
            quality_score = 80.0  # 空列表不算错误，但降分
        # 委托质量引擎执行注册校验器（list/dict 数据）
        if self._quality is not None and result is not None:
            qr = self._quality.validate(asset.asset_id, "alert", result)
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
                description=f"预警 {operation}（code={code}）",
            )

        # 4. 记录血缘
        if self._lineage is not None:
            total_duration = (time.perf_counter() - start_time) * 1000
            # 上游资产 = 信号（如果 code 非 all）
            upstream: list[tuple[str, int]] = []
            if code != "all":
                signal_asset_id = make_asset_id(
                    AssetType.SIGNAL, code, "K_DAY", "scan"
                )
                if self._versioning is not None:
                    upstream.append(
                        (signal_asset_id, self._versioning.get_current_version(signal_asset_id))
                    )
                else:
                    upstream.append((signal_asset_id, 0))
            record = LineageRecord(
                lineage_id=LineageTrackerImpl.make_lineage_id(),
                asset_id=asset.asset_id,
                version=version,
                source_type=SourceType.COMPUTED,
                upstream_assets=upstream,
                processing_steps=[
                    ProcessingStep(
                        name="fetch_alert",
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
    def _parse_asset_id(asset_id: str) -> tuple[str, str]:
        """解析 asset_id 提取 code 和 operation。

        asset_id 格式：
            alert:{code}:rules   — 规则列表
            alert:{code}:logs    — 日志
            alert:{code}:stats   — 统计
            alert:all:rules      — 全部规则

        Returns:
            (code, operation)  code 为 "all" 或具体股票代码
        """
        parts = asset_id.split(":")
        if len(parts) < 3:
            raise ValueError(f"无效的预警 asset_id: {asset_id}")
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
