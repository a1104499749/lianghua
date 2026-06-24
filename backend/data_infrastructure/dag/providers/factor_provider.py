"""因子数据提供者。

包装现有 FactorCalculator + SQLiteFactorResultRepository，
集成质量引擎、血缘追踪、版本管理，作为 DAG 引擎的因子数据源。

职责：
1. 等待 K 线依赖就绪（DAG 引擎自动处理）
2. 从 MarketDataRepository 获取 K 线（缓存命中，DAG 已加载）
3. 调用 FactorCalculator 计算因子
4. 质量校验因子值
5. 持久化到 FactorResultRepository
6. 记录血缘（上游 = K 线资产 + 版本）
7. 上报进度

asset_id 格式：
- factor:{code}:{kline_type}:{factor_name}  — 单因子，返回 pd.Series
- factor:{code}:{kline_type}                 — 全部因子，返回 pd.DataFrame（宽表）

不包含业务逻辑（因子算法在领域层 FactorCalculator）。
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
from data_infrastructure.quality.validators.factor_validator import (
    FACTOR_VALIDATORS,
)
from data_infrastructure.versioning.manager import VersionManager
from event_bus.bus import event_bus

logger = logging.getLogger(__name__)


class FactorProvider:
    """因子数据提供者。

    实现 DataProvider Protocol，负责因子数据的计算、校验、持久化与血缘记录。
    内部委托给现有的 FactorCalculator（领域层）和 SQLiteFactorResultRepository（基础设施层）。

    依赖倒置：不直接 import sqlite3/futu，通过注入的 Repository 协议访问数据。
    """

    def __init__(
        self,
        market_data_repo: Any,
        factor_calculator: Any,
        result_repo: Any,
        quality_engine: Optional[QualityEngine] = None,
        lineage_tracker: Optional[LineageTracker] = None,
        version_manager: Optional[VersionManager] = None,
    ) -> None:
        """
        Args:
            market_data_repo: 实现 MarketDataRepository Protocol 的仓储
                              （用于获取 K 线数据，DAG 已加载后命中缓存）
            factor_calculator: FactorCalculator 实例（领域层，49 因子计算）
            result_repo: SQLiteFactorResultRepository 实例（因子结果持久化）
            quality_engine: 质量引擎（可选，None 则跳过校验）
            lineage_tracker: 血缘追踪器（可选，None 则跳过记录）
            version_manager: 版本管理器（可选，None 则跳过版本管理）
        """
        self._market = market_data_repo
        self._calc = factor_calculator
        self._results = result_repo
        self._quality = quality_engine
        self._lineage = lineage_tracker
        self._versioning = version_manager
        self._progress: dict[str, float] = {}

        # 注册因子校验器
        if self._quality is not None:
            for validator in FACTOR_VALIDATORS:
                self._quality.register_validator("factor", validator)

    @property
    def asset_type(self) -> AssetType:
        return AssetType.FACTOR

    def load_asset(self, asset: DataAsset) -> Any:
        """加载因子数据。

        流程：
        1. 解析 asset_id 提取 code/kline_type/factor_name
        2. 从 MarketDataRepository 获取 K 线（DAG 已确保 K 线就绪，命中缓存）
        3. 调用 FactorCalculator 计算因子
        4. 质量校验
        5. 持久化到 ResultRepository
        6. 记录血缘（上游 = K 线资产 + 版本）
        7. 返回 Series（单因子）或 DataFrame（全部因子）

        注意：调用此方法时，DAG 引擎已确保上游 K 线资产 READY。
        """
        start_time = time.perf_counter()
        code, kline_type, factor_name = self._parse_asset_id(asset.asset_id)
        self._progress[asset.asset_id] = 0.1
        self._publish_progress(asset.asset_id, 0.1, "开始加载因子")

        # 1. 获取 K 线数据（DAG 已加载，命中缓存）
        fetch_start = time.perf_counter()
        df = self._market.get_kline(code=code, kline_type=kline_type, adjust="qfq")
        fetch_duration = (time.perf_counter() - fetch_start) * 1000

        if df is None or df.empty:
            raise RuntimeError(
                f"{code} {kline_type} K 线数据为空，无法计算因子"
            )
        self._progress[asset.asset_id] = 0.3
        self._publish_progress(
            asset.asset_id, 0.3, f"K 线就绪（{len(df)} 条）"
        )

        # 2. 计算因子
        compute_start = time.perf_counter()
        if factor_name is not None:
            # 单因子模式
            series = self._calc.compute(factor_name, df)
            compute_engine = self._detect_compute_engine(factor_name)
            result_data: Any = series
            self._publish_progress(
                asset.asset_id, 0.6, f"因子 {factor_name} 计算完成"
            )
        else:
            # 全部因子模式
            all_factors = self._calc.list_factors()
            result_data = self._calc.batch_compute(all_factors, df)
            compute_engine = "batch"
            self._publish_progress(
                asset.asset_id, 0.6, f"全部 {len(all_factors)} 个因子计算完成"
            )
        compute_duration = (time.perf_counter() - compute_start) * 1000
        self._progress[asset.asset_id] = 0.7

        # 3. 质量校验
        quality_score = 100.0
        quality_issues: list[str] = []
        quality_duration = 0.0
        if self._quality is not None:
            quality_start = time.perf_counter()
            # 质量引擎期望 DataFrame，Series 转单列 DataFrame
            if isinstance(result_data, pd.Series):
                validate_df = result_data.to_frame(name=factor_name or "value")
            else:
                validate_df = result_data
            result = self._quality.validate(
                asset.asset_id, "factor", validate_df
            )
            quality_duration = (time.perf_counter() - quality_start) * 1000
            quality_score = result.score
            quality_issues = [i.message for i in result.issues]

            if not result.passed:
                logger.warning(
                    "[factor_provider] %s 质量校验未通过 (score=%.1f)",
                    asset.asset_id,
                    quality_score,
                )
        self._progress[asset.asset_id] = 0.8

        # 4. 持久化（单因子模式才持久化，批量模式由调用方决定）
        persist_duration = 0.0
        if factor_name is not None and self._results is not None:
            persist_start = time.perf_counter()
            try:
                self._results.save_results(
                    code=code,
                    kline_type=kline_type,
                    factor_name=factor_name,
                    series=series,
                )
                persist_duration = (time.perf_counter() - persist_start) * 1000
            except Exception as e:  # noqa: BLE001
                logger.warning(
                    "[factor_provider] %s 持久化失败: %s",
                    asset.asset_id,
                    e,
                )
        self._progress[asset.asset_id] = 0.9

        # 5. 版本管理
        version = asset.version
        if self._versioning is not None:
            version = self._versioning.next_version(asset.asset_id)
            self._versioning.record_version(
                asset_id=asset.asset_id,
                version=version,
                created_at=datetime.now(timezone.utc).isoformat(),
                description=f"因子 {factor_name or 'all'} 计算（{code} {kline_type}）",
            )

        # 6. 记录血缘
        if self._lineage is not None:
            total_duration = (time.perf_counter() - start_time) * 1000
            # 上游资产 = K 线资产
            kline_asset_id = make_asset_id(AssetType.KLINE, code, kline_type)
            upstream_version = 0
            if self._versioning is not None:
                upstream_version = self._versioning.get_current_version(
                    kline_asset_id
                )
            record = LineageRecord(
                lineage_id=LineageTrackerImpl.make_lineage_id(),
                asset_id=asset.asset_id,
                version=version,
                source_type=SourceType.COMPUTED,
                upstream_assets=[(kline_asset_id, upstream_version)],
                processing_steps=[
                    ProcessingStep(
                        name="fetch_kline",
                        engine="market_data_repo",
                        duration_ms=fetch_duration,
                    ),
                    ProcessingStep(
                        name="compute_factor",
                        engine=compute_engine,
                        duration_ms=compute_duration,
                        detail=factor_name or "all",
                    ),
                    ProcessingStep(
                        name="validate",
                        engine="quality_engine",
                        duration_ms=quality_duration,
                    ),
                    ProcessingStep(
                        name="persist",
                        engine="sqlite",
                        duration_ms=persist_duration,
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

        return result_data

    def get_progress(self, asset_id: str) -> float:
        return self._progress.get(asset_id, 0.0)

    def cancel(self, asset_id: str) -> None:
        self._progress.pop(asset_id, None)

    # ---------- 内部工具 ----------

    @staticmethod
    def _parse_asset_id(asset_id: str) -> tuple[str, str, Optional[str]]:
        """解析 asset_id 提取 code、kline_type、factor_name。

        asset_id 格式：
            factor:{code}:{kline_type}              — 全部因子
            factor:{code}:{kline_type}:{factor_name} — 单因子

        Returns:
            (code, kline_type, factor_name) — factor_name 为 None 表示全部因子
        """
        parts = asset_id.split(":")
        if len(parts) < 3:
            raise ValueError(f"无效的因子 asset_id: {asset_id}")
        code = parts[1]
        kline_type = parts[2]
        factor_name = parts[3] if len(parts) >= 4 else None
        return code, kline_type, factor_name

    @staticmethod
    def _detect_compute_engine(factor_name: str) -> str:
        """检测因子的计算引擎（talib / pandas / fallback）。

        根据 factor_name 前缀推断：
        - rsi_14/macd_*/boll_*/atr_14/k_value/d_value/kdj_j → talib
        - ema*/ma_cross_*/momentum_*/reversion_*/volatility_* → pandas
        - 其他 → pandas
        """
        talib_factors = {
            "rsi_14", "macd_signal", "macd_hist", "boll_position",
            "boll_up", "boll_mid", "boll_low", "boll_width",
            "atr_14", "k_value", "d_value", "kdj_j", "close_position",
        }
        if factor_name in talib_factors:
            return "talib"
        if factor_name.startswith("ema"):
            return "talib"
        return "pandas"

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
