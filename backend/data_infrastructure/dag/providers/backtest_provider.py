"""回测数据提供者。

包装现有 BacktestApplicationService，集成血缘追踪、版本管理，
作为 DAG 引擎的回测数据源。

职责：
1. 等待依赖就绪（KLINE + FACTOR，DAG 引擎自动处理）
2. 调用 BacktestApplicationService 执行回测
3. 结构校验
4. 记录血缘（上游 = K 线 + 因子）
5. 上报进度

asset_id 格式：
- backtest:{code}:{kline_type}:{strategy_name}  — 单策略回测
- backtest:{code}:{kline_type}:multi             — 多策略对比

不包含业务逻辑（回测引擎在领域层 BacktestEngine）。
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from types import SimpleNamespace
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
from data_infrastructure.quality.validators.backtest_validator import (
    BACKTEST_VALIDATORS,
)
from data_infrastructure.versioning.manager import VersionManager
from event_bus.bus import event_bus

logger = logging.getLogger(__name__)


class BacktestProvider:
    """回测数据提供者。

    实现 DataProvider Protocol，负责回测数据的执行与血缘记录。
    内部委托给现有的 BacktestApplicationService（应用编排层）。

    依赖倒置：不直接 import 领域服务，通过注入的 ApplicationService 访问。
    """

    def __init__(
        self,
        backtest_service: Any,
        market_data_repo: Any = None,
        quality_engine: Optional[QualityEngine] = None,
        lineage_tracker: Optional[LineageTracker] = None,
        version_manager: Optional[VersionManager] = None,
    ) -> None:
        """
        Args:
            backtest_service: BacktestApplicationService 实例
            market_data_repo: MarketDataRepository（用于获取 K 线，DAG 已加载后命中缓存）
            quality_engine: 质量引擎（可选）
            lineage_tracker: 血缘追踪器（可选）
            version_manager: 版本管理器（可选）
        """
        self._service = backtest_service
        self._market = market_data_repo
        self._quality = quality_engine
        self._lineage = lineage_tracker
        self._versioning = version_manager
        self._progress: dict[str, float] = {}

        # 注册回测结果校验器
        if self._quality is not None:
            for validator in BACKTEST_VALIDATORS:
                self._quality.register_validator("backtest", validator)

    @property
    def asset_type(self) -> AssetType:
        return AssetType.BACKTEST

    def load_asset(self, asset: DataAsset) -> Any:
        """加载回测数据。

        流程：
        1. 解析 asset_id 提取 code/kline_type/strategy_name
        2. 从 MarketDataRepository 获取 K 线（DAG 已加载，命中缓存）
        3. 调用 BacktestApplicationService 执行回测
        4. 结构校验
        5. 记录血缘（上游 = K 线 + 因子）
        6. 返回 BacktestResponse 或 dict
        """
        start_time = time.perf_counter()
        code, kline_type, strategy_name = self._parse_asset_id(asset.asset_id)
        self._progress[asset.asset_id] = 0.1
        self._publish_progress(asset.asset_id, 0.1, "开始回测")

        # 1. 获取 K 线数据（DAG 已加载，命中缓存）
        fetch_start = time.perf_counter()
        if self._market is None:
            raise RuntimeError("BacktestProvider 未注入 market_data_repo")
        df = self._market.get_kline(code=code, kline_type=kline_type, adjust="qfq")
        if df is None or df.empty:
            raise RuntimeError(f"{code} {kline_type} K 线数据为空，无法回测")
        fetch_duration = (time.perf_counter() - fetch_start) * 1000
        self._progress[asset.asset_id] = 0.3
        self._publish_progress(asset.asset_id, 0.3, f"K 线就绪（{len(df)} 条）")

        # 2. 执行回测
        compute_start = time.perf_counter()
        params = asset.metadata.get("params", {}) if asset.metadata else {}
        if strategy_name == "multi":
            # 多策略对比
            strategy_specs = asset.metadata.get("strategy_specs", []) if asset.metadata else []
            result = self._service.run_multi_strategy(
                df=df,
                strategy_specs=strategy_specs,
                code=code,
                kline_type=kline_type,
            )
            compute_engine = "backtest_engine_multi"
        else:
            # 单策略回测
            # v2.8 修复：data_infrastructure 层不 import applications 层，
            # 使用 SimpleNamespace 构造兼容 BacktestRequest 属性的请求对象（duck typing）。
            # run_backtest 仅通过属性访问 req.df/code/kline_type/strategy_name/params 等，
            # 无需引入 applications.backtest.services.BacktestRequest 具体类。
            req = SimpleNamespace(
                df=df,
                code=code,
                kline_type=kline_type,
                strategy_name=strategy_name,
                params=params,
                benchmark_returns=None,
                initial_capital=1_000_000,
                execution=None,
            )
            result = self._service.run_backtest(req)
            compute_engine = "backtest_engine"
        compute_duration = (time.perf_counter() - compute_start) * 1000
        self._progress[asset.asset_id] = 0.8
        self._publish_progress(asset.asset_id, 0.8, "回测完成")

        # 3. 结构校验（委托质量引擎 + 内联补充）
        quality_score = 100.0
        quality_issues: list[str] = []
        if result is None:
            quality_score = 0.0
            quality_issues.append("回测返回值为 None")
        # 委托质量引擎执行注册校验器（BacktestResponse 转 dict）
        if self._quality is not None and result is not None:
            from dataclasses import asdict, is_dataclass

            bt_data = asdict(result) if is_dataclass(result) else result
            if isinstance(bt_data, dict):
                qr = self._quality.validate(asset.asset_id, "backtest", bt_data)
                quality_score = qr.score
                quality_issues.extend(i.message for i in qr.issues)
        self._progress[asset.asset_id] = 0.9

        # 4. 版本管理
        version = asset.version
        if self._versioning is not None:
            version = self._versioning.next_version(asset.asset_id)
            self._versioning.record_version(
                asset_id=asset.asset_id,
                version=version,
                created_at=datetime.now(timezone.utc).isoformat(),
                description=f"回测 {strategy_name}（{code} {kline_type}）",
            )

        # 5. 记录血缘
        if self._lineage is not None:
            total_duration = (time.perf_counter() - start_time) * 1000
            kline_asset_id = make_asset_id(AssetType.KLINE, code, kline_type)
            factor_asset_id = make_asset_id(AssetType.FACTOR, code, kline_type)
            upstream: list[tuple[str, int]] = []
            if self._versioning is not None:
                for uid in (kline_asset_id, factor_asset_id):
                    upstream.append((uid, self._versioning.get_current_version(uid)))
            else:
                upstream = [(kline_asset_id, 0), (factor_asset_id, 0)]
            record = LineageRecord(
                lineage_id=LineageTrackerImpl.make_lineage_id(),
                asset_id=asset.asset_id,
                version=version,
                source_type=SourceType.COMPUTED,
                upstream_assets=upstream,
                processing_steps=[
                    ProcessingStep(
                        name="fetch_kline",
                        engine="market_data_repo",
                        duration_ms=fetch_duration,
                    ),
                    ProcessingStep(
                        name="run_backtest",
                        engine=compute_engine,
                        duration_ms=compute_duration,
                        detail=strategy_name,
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
    def _parse_asset_id(asset_id: str) -> tuple[str, str, str]:
        """解析 asset_id 提取 code、kline_type、strategy_name。

        asset_id 格式：
            backtest:{code}:{kline_type}:{strategy_name}
            backtest:{code}:{kline_type}:multi

        Returns:
            (code, kline_type, strategy_name)
        """
        parts = asset_id.split(":")
        if len(parts) < 4:
            raise ValueError(f"无效的回测 asset_id: {asset_id}")
        return parts[1], parts[2], parts[3]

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
