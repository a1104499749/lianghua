"""KLineProvider 测试。

KLineProvider 是 8 类 Provider 中唯一无专属测试的 Provider，本测试补齐：
1. load_asset 正常流程
2. cancel 取消
3. get_progress 进度
4. asset_type 返回 KLINE
5. 依赖关系注册（KLINE_VALIDATORS 注入质量引擎）
6. asset_id 格式校验
"""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd
import pytest

from data_infrastructure.assets.base import AssetType, DataAsset
from data_infrastructure.dag.providers.kline_provider import KLineProvider
from data_infrastructure.lineage.tracker import LineageTrackerImpl, SourceType
from data_infrastructure.quality.engine import QualityEngineImpl
from data_infrastructure.versioning.manager import VersionManagerImpl


# Bug 已修复：quality_duration 在 df 为空时初始化为 0.0（kline_provider.py 第 109 行）
def _KLINE_EMPTY_BUG(func):
    """no-op decorator — bug 已修复，保留装饰器位置以最小化 diff"""
    return func


class MockMarketDataRepo:
    """模拟市场数据仓储（不联网、不 import sqlite3/futu）。"""

    def __init__(self, df: Optional[pd.DataFrame] = None) -> None:
        self._df = df if df is not None else self._make_default_df()
        self.fetch_calls: list[tuple[str, str, str]] = []

    @staticmethod
    def _make_default_df() -> pd.DataFrame:
        """生成 30 根合法 K 线（OHLC 满足逻辑约束、时间升序）。"""
        np.random.seed(42)
        n = 30
        close = 100.0 + np.cumsum(np.random.normal(0, 0.5, n))
        return pd.DataFrame({
            "time_key": pd.date_range("2026-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
            "open": close - 0.1,
            "high": close + 0.3,
            "low": close - 0.3,
            "close": close,
            "volume": np.random.randint(1000, 5000, n).astype(float),
        })

    def get_kline(self, code: str, kline_type: str, adjust: str = "qfq") -> pd.DataFrame:
        self.fetch_calls.append((code, kline_type, adjust))
        return self._df.copy()


class EmptyMarketDataRepo:
    """始终返回空 DataFrame 的仓储。"""

    def get_kline(self, code: str, kline_type: str, adjust: str = "qfq") -> pd.DataFrame:
        return pd.DataFrame()


class TestKLineProvider:
    """KLineProvider 测试。"""

    @pytest.fixture(autouse=True)
    def setup_provider(self) -> None:
        self.repo = MockMarketDataRepo()
        self.quality = QualityEngineImpl()
        self.lineage = LineageTrackerImpl(db_path=":memory:")
        self.versioning = VersionManagerImpl()
        self.provider = KLineProvider(
            market_data_repo=self.repo,
            quality_engine=self.quality,
            lineage_tracker=self.lineage,
        )

    # ---- asset_type ----

    def test_asset_type_is_kline(self) -> None:
        """asset_type 返回 KLINE。"""
        assert self.provider.asset_type == AssetType.KLINE

    # ---- asset_id 解析 ----

    def test_parse_asset_id_valid(self) -> None:
        """合法 asset_id 正确解析。"""
        code, kline_type = KLineProvider._parse_asset_id("kline:SH.600519:K_DAY")
        assert code == "SH.600519"
        assert kline_type == "K_DAY"

    def test_parse_asset_id_with_extra_segments(self) -> None:
        """asset_id 含额外段也能解析（取前两段为 code/kline_type）。"""
        code, kline_type = KLineProvider._parse_asset_id("kline:SZ.000001:K_5M:extra")
        assert code == "SZ.000001"
        assert kline_type == "K_5M"

    def test_parse_asset_id_invalid_too_short(self) -> None:
        """段数不足 3 抛 ValueError。"""
        with pytest.raises(ValueError, match="无效的 K 线 asset_id"):
            KLineProvider._parse_asset_id("kline:SH.600519")

    def test_parse_asset_id_invalid_format(self) -> None:
        """完全非法的 asset_id 抛 ValueError。"""
        with pytest.raises(ValueError, match="无效的 K 线 asset_id"):
            KLineProvider._parse_asset_id("invalid")

    # ---- load_asset 正常流程 ----

    def test_load_asset_returns_dataframe(self) -> None:
        """load_asset 返回 DataFrame。"""
        asset = DataAsset(
            asset_id="kline:SH.600519:K_DAY",
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        df = self.provider.load_asset(asset)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 30
        # 必备列齐全
        for col in ("time_key", "open", "high", "low", "close", "volume"):
            assert col in df.columns

    def test_load_asset_calls_repo_with_correct_args(self) -> None:
        """load_asset 正确委托给 repo.get_kline。"""
        asset = DataAsset(
            asset_id="kline:SH.600519:K_DAY",
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)
        assert len(self.repo.fetch_calls) == 1
        code, kline_type, adjust = self.repo.fetch_calls[0]
        assert code == "SH.600519"
        assert kline_type == "K_DAY"
        # 默认 adjust=qfq
        assert adjust == "qfq"

    def test_load_asset_metadata_adjust_override(self) -> None:
        """asset.metadata 中的 adjust 参数生效。"""
        asset = DataAsset(
            asset_id="kline:SH.600519:K_DAY",
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
            metadata={"adjust": "hfq"},
        )
        self.provider.load_asset(asset)
        _, _, adjust = self.repo.fetch_calls[0]
        assert adjust == "hfq"

    @_KLINE_EMPTY_BUG
    def test_load_asset_empty_df_returns_empty(self) -> None:
        """空 DataFrame 时也返回 DataFrame（不抛错）。

        注：当前 kline_provider.py 在 quality_engine 非 None + df 为空路径下
        会触发 quality_duration 未绑定异常，已用 xfail 标记。
        """
        empty_repo = EmptyMarketDataRepo()
        provider = KLineProvider(
            market_data_repo=empty_repo,
            quality_engine=self.quality,
            lineage_tracker=self.lineage,
        )
        asset = DataAsset(
            asset_id="kline:SH.999999:K_DAY",
            asset_type=AssetType.KLINE,
            symbol="SH.999999",
            period="K_DAY",
        )
        df = provider.load_asset(asset)
        assert isinstance(df, pd.DataFrame)
        assert df.empty

    # ---- 依赖关系注册 ----

    def test_kline_validators_registered_on_construction(self) -> None:
        """构造 Provider 时把 KLINE_VALIDATORS 注入质量引擎。"""
        # 构造时已经注册（setup_provider 中）
        coverage = self.quality.get_quality_coverage()
        assert "kline" in coverage
        # KLINE_VALIDATORS 有 5 个校验器
        assert coverage["kline"] == 5

    def test_no_quality_engine_skips_validation(self) -> None:
        """不传 quality_engine 时不报错（跳过校验）。"""
        provider = KLineProvider(
            market_data_repo=self.repo,
            quality_engine=None,
            lineage_tracker=self.lineage,
        )
        asset = DataAsset(
            asset_id="kline:SH.600519:K_DAY",
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        df = provider.load_asset(asset)
        assert len(df) == 30

    def test_no_lineage_tracker_skips_record(self) -> None:
        """不传 lineage_tracker 时不记录血缘。"""
        provider = KLineProvider(
            market_data_repo=self.repo,
            quality_engine=self.quality,
            lineage_tracker=None,
        )
        asset = DataAsset(
            asset_id="kline:SH.600519:K_DAY",
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        provider.load_asset(asset)
        # 无 lineage_tracker，不应抛错
        assert self.lineage.get_lineage("kline:SH.600519:K_DAY") == []

    # ---- 血缘记录 ----

    def test_lineage_recorded_as_raw_data(self) -> None:
        """血缘记录：source_type=RAW_DATA、无上游、compute_engine=futu_opend。"""
        asset = DataAsset(
            asset_id="kline:SH.600519:K_DAY",
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)
        records = self.lineage.get_lineage("kline:SH.600519:K_DAY")
        assert len(records) == 1
        record = records[0]
        assert record.source_type == SourceType.RAW_DATA
        # K 线是原始数据，无上游
        assert record.upstream_assets == []
        assert record.compute_engine == "futu_opend"
        # 处理步骤包含 fetch / validate
        step_names = [s.name for s in record.processing_steps]
        assert "fetch" in step_names
        assert "validate" in step_names

    def test_lineage_quality_score_for_valid_data(self) -> None:
        """合法 K 线血缘记录的 quality_score 应为 100。"""
        asset = DataAsset(
            asset_id="kline:SH.600519:K_DAY",
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)
        records = self.lineage.get_lineage("kline:SH.600519:K_DAY")
        assert len(records) == 1
        # 合法数据评分 100
        assert records[0].quality_score == 100.0
        assert records[0].quality_issues == []

    def test_lineage_quality_score_for_empty_data(self) -> None:
        """空 DataFrame 时跳过质量校验，quality_score 保持默认 100.0。

        Bug 已修复：quality_duration 初始化为 0.0，空数据不再触发异常。
        设计：provider 在 df.empty 时跳过质量校验（无数据可校验）。
        """
        empty_repo = EmptyMarketDataRepo()
        provider = KLineProvider(
            market_data_repo=empty_repo,
            quality_engine=self.quality,
            lineage_tracker=self.lineage,
        )
        asset = DataAsset(
            asset_id="kline:SH.999999:K_DAY",
            asset_type=AssetType.KLINE,
            symbol="SH.999999",
            period="K_DAY",
        )
        provider.load_asset(asset)
        records = self.lineage.get_lineage("kline:SH.999999:K_DAY")
        assert len(records) == 1
        # 空数据跳过质量校验，保持默认评分
        assert records[0].quality_score == 100.0
        assert records[0].quality_issues == []

    def test_quality_score_cached_in_engine(self) -> None:
        """质量引擎缓存了最近一次评分。"""
        asset = DataAsset(
            asset_id="kline:SH.600519:K_DAY",
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)
        score = self.quality.get_quality_score("kline:SH.600519:K_DAY")
        assert score is not None
        assert score == 100.0

    # ---- 进度跟踪 ----

    def test_get_progress_zero_after_completion(self) -> None:
        """load_asset 完成后进度清空，返回 0。"""
        asset_id = "kline:SH.600519:K_DAY"
        asset = DataAsset(
            asset_id=asset_id,
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)
        assert self.provider.get_progress(asset_id) == 0.0

    def test_get_progress_unknown_asset(self) -> None:
        """未知 asset_id 进度为 0。"""
        assert self.provider.get_progress("kline:SH.UNKNOWN:K_DAY") == 0.0

    # ---- cancel ----

    def test_cancel_removes_progress(self) -> None:
        """cancel 移除进度条目（即便不存在也不抛错）。"""
        # 未加载过的 asset_id 调 cancel 不应抛错
        self.provider.cancel("kline:SH.600519:K_DAY")
        assert self.provider.get_progress("kline:SH.600519:K_DAY") == 0.0

    def test_cancel_after_load_is_idempotent(self) -> None:
        """load 完成 + cancel 仍能正常工作。"""
        asset_id = "kline:SH.600519:K_DAY"
        asset = DataAsset(
            asset_id=asset_id,
            asset_type=AssetType.KLINE,
            symbol="SH.600519",
            period="K_DAY",
        )
        self.provider.load_asset(asset)
        # 已自然清空，cancel 是幂等的
        self.provider.cancel(asset_id)
        assert self.provider.get_progress(asset_id) == 0.0
