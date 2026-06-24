"""信号数据提供者。

包装现有 SignalApplicationService，集成质量引擎、血缘追踪、版本管理，
作为 DAG 引擎的信号数据源。

职责：
1. 等待因子依赖就绪（DAG 引擎自动处理）
2. 调用 SignalApplicationService 扫描信号或计算因子评分
3. 质量校验（结构完整性）
4. 记录血缘（上游 = 因子资产 + K 线资产）
5. 上报进度

asset_id 格式：
- signal:{code}:{kline_type}:{rule_id}  — 单规则扫描，返回 dict
- signal:{code}:{kline_type}:scan        — 全规则扫描，返回 dict
- signal:{code}:{kline_type}:score       — 因子评分，返回 dict

不包含业务逻辑（信号算法在领域层 SignalCombinationEngine）。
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
from data_infrastructure.quality.validators.signal_validator import (
    SIGNAL_VALIDATORS,
)
from data_infrastructure.versioning.manager import VersionManager
from event_bus.bus import event_bus

logger = logging.getLogger(__name__)


class SignalProvider:
    """信号数据提供者。

    实现 DataProvider Protocol，负责信号数据的扫描、校验与血缘记录。
    内部委托给现有的 SignalApplicationService（应用编排层）。

    依赖倒置：不直接 import 任何领域服务，通过注入的 ApplicationService 访问。
    """

    def __init__(
        self,
        signal_service: Any,
        quality_engine: Optional[QualityEngine] = None,
        lineage_tracker: Optional[LineageTracker] = None,
        version_manager: Optional[VersionManager] = None,
    ) -> None:
        """
        Args:
            signal_service: SignalApplicationService 实例（应用编排层）
            quality_engine: 质量引擎（可选，None 则跳过校验）
            lineage_tracker: 血缘追踪器（可选，None 则跳过记录）
            version_manager: 版本管理器（可选，None 则跳过版本管理）
        """
        self._service = signal_service
        self._quality = quality_engine
        self._lineage = lineage_tracker
        self._versioning = version_manager
        self._progress: dict[str, float] = {}

        # 注册信号校验器
        if self._quality is not None:
            for validator in SIGNAL_VALIDATORS:
                self._quality.register_validator("signal", validator)

    @property
    def asset_type(self) -> AssetType:
        return AssetType.SIGNAL

    def load_asset(self, asset: DataAsset) -> Any:
        """加载信号数据。

        流程：
        1. 解析 asset_id 提取 code/kline_type/operation/rule_id
        2. 调用 SignalApplicationService 扫描信号或计算评分
        3. 结构校验
        4. 记录血缘（上游 = 因子资产 + K 线资产）
        5. 返回 dict

        注意：调用此方法时，DAG 引擎已确保上游因子资产 READY。
        """
        start_time = time.perf_counter()
        code, kline_type, operation, rule_id = self._parse_asset_id(asset.asset_id)
        self._progress[asset.asset_id] = 0.1
        self._publish_progress(asset.asset_id, 0.1, "开始加载信号")

        # 1. 调用应用服务
        compute_start = time.perf_counter()
        if operation == "score":
            result = self._service.get_factor_score(code=code, kline_type=kline_type)
            compute_engine = "factor_scoring"
        elif operation == "scan":
            result = self._service.scan_signals(code=code, kline_type=kline_type)
            compute_engine = "signal_engine"
        else:
            # 单规则扫描
            result = self._service.scan_signals(
                code=code, kline_type=kline_type, rule_ids=[rule_id]
            )
            compute_engine = "signal_engine"
        compute_duration = (time.perf_counter() - compute_start) * 1000
        self._progress[asset.asset_id] = 0.7
        self._publish_progress(asset.asset_id, 0.7, "信号计算完成")

        # 2. 结构校验（委托质量引擎 + 内联补充）
        quality_score = 100.0
        quality_issues: list[str] = []
        if not isinstance(result, dict):
            quality_score = 0.0
            quality_issues.append("返回值非 dict")
        elif "error" in result:
            quality_score = 50.0
            quality_issues.append(f"应用服务返回错误: {result['error']}")
        # 委托质量引擎执行注册校验器（dict 数据）
        if self._quality is not None and isinstance(result, dict):
            qr = self._quality.validate(asset.asset_id, "signal", result)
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
                description=f"信号 {operation}（{code} {kline_type}）",
            )

        # 4. 记录血缘
        if self._lineage is not None:
            total_duration = (time.perf_counter() - start_time) * 1000
            # 上游资产 = 因子资产 + K 线资产
            factor_asset_id = make_asset_id(AssetType.FACTOR, code, kline_type)
            kline_asset_id = make_asset_id(AssetType.KLINE, code, kline_type)
            upstream: list[tuple[str, int]] = []
            if self._versioning is not None:
                for uid in (factor_asset_id, kline_asset_id):
                    uv = self._versioning.get_current_version(uid)
                    upstream.append((uid, uv))
            else:
                upstream = [(factor_asset_id, 0), (kline_asset_id, 0)]
            record = LineageRecord(
                lineage_id=LineageTrackerImpl.make_lineage_id(),
                asset_id=asset.asset_id,
                version=version,
                source_type=SourceType.COMPUTED,
                upstream_assets=upstream,
                processing_steps=[
                    ProcessingStep(
                        name="compute_signal",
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

    @staticmethod
    def _parse_asset_id(asset_id: str) -> tuple[str, str, str, Optional[str]]:
        """解析 asset_id 提取 code、kline_type、operation、rule_id。

        asset_id 格式：
            signal:{code}:{kline_type}:score        — 因子评分
            signal:{code}:{kline_type}:scan         — 全规则扫描
            signal:{code}:{kline_type}:{rule_id}    — 单规则扫描

        Returns:
            (code, kline_type, operation, rule_id)
            operation 为 "score" / "scan" / "rule"
            rule_id 仅在单规则扫描时非 None
        """
        parts = asset_id.split(":")
        if len(parts) < 4:
            raise ValueError(f"无效的信号 asset_id: {asset_id}")
        code = parts[1]
        kline_type = parts[2]
        suffix = parts[3]
        if suffix == "score":
            return code, kline_type, "score", None
        if suffix == "scan":
            return code, kline_type, "scan", None
        return code, kline_type, "rule", suffix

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
