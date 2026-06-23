"""
集成测试：K线→因子依赖链（Phase 2）

端到端验证整个依赖链：
提交因子任务 → 自动等待 K 线 → K 线就绪 → 因子计算 → 血缘记录 → 版本递增

测试内容：
1. 基本依赖链：因子依赖 K 线，K 线就绪后因子自动计算
2. 多因子并行计算
3. 血缘自动记录（上游资产、处理步骤、计算引擎）
4. 版本自动递增
5. 失效传播：K 线更新 → 因子自动失效
6. DAGFactorRepository 端到端使用
"""
from __future__ import annotations

import time
from typing import Optional

import numpy as np
import pandas as pd
import pytest

from data_infrastructure.assets.base import AssetPriority, AssetStatus, AssetType
from data_infrastructure.dag.engine import DAGEngineImpl
from data_infrastructure.dag.providers.factor_provider import FactorProvider
from data_infrastructure.dag.providers.kline_provider import KLineProvider
from data_infrastructure.dag.providers.registry import ProviderRegistry
from data_infrastructure.lineage.impl import LineageTrackerImpl
from data_infrastructure.repositories.factor_repository import DAGFactorRepository
from data_infrastructure.versioning.impl import VersionManagerImpl
from domains.factor.services import FactorCalculator


# ────────── Fake 仓储 ──────────


class FakeKLineRepository:
    """Fake K 线仓储"""

    def __init__(self):
        self._kline_data = {}
        self._fetch_count = 0

    def set_kline_data(self, code: str, kline_type: str, adjust: str, df: pd.DataFrame):
        self._kline_data[(code, kline_type, adjust.upper())] = df

    @property
    def fetch_count(self) -> int:
        return self._fetch_count

    def get_kline(
        self, code: str, kline_type: str = "K_DAY",
        start: Optional[str] = None, end: Optional[str] = None,
        adjust: str = "NONE", count: int = 0,
    ) -> pd.DataFrame:
        self._fetch_count += 1
        key = (code, kline_type, adjust.upper())
        df = self._kline_data.get(key)
        if df is None:
            return pd.DataFrame()
        return df.copy()


class FakeFactorResultRepository:
    """Fake 因子结果仓储"""

    def __init__(self):
        self._results = {}

    def save_results(self, code: str, kline_type: str, factor_name: str, series: pd.Series) -> int:
        self._results[(code, kline_type, factor_name)] = series.copy()
        return len(series)

    def load_results(
        self, code: str, kline_type: str, factor_name: str,
        start: Optional[str] = None, end: Optional[str] = None, limit: int = 0,
    ) -> pd.Series:
        key = (code, kline_type, factor_name)
        series = self._results.get(key)
        if series is None:
            return pd.Series(dtype="float64")
        return series.copy()


def _make_kline_df(n: int = 100, seed: int = 42) -> pd.DataFrame:
    """生成测试用 K 线 DataFrame"""
    np.random.seed(seed)
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    base_price = 100.0
    returns = np.random.normal(0.001, 0.02, n)
    close = base_price * np.cumprod(1 + returns)
    high = close * (1 + np.abs(np.random.normal(0, 0.01, n)))
    low = close * (1 - np.abs(np.random.normal(0, 0.01, n)))
    open_ = close * (1 + np.random.normal(0, 0.005, n))
    volume = np.random.randint(100000, 1000000, n).astype(float)

    df = pd.DataFrame({
        "time_key": dates.strftime("%Y-%m-%d"),
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    })
    return df


# ────────── fixtures ──────────


@pytest.fixture
def kline_repo():
    """Fake K 线仓储"""
    repo = FakeKLineRepository()
    df = _make_kline_df(100)
    repo.set_kline_data("SH.600519", "K_DAY", "NONE", df)
    return repo


@pytest.fixture
def factor_result_repo():
    """Fake 因子结果仓储"""
    return FakeFactorResultRepository()


@pytest.fixture
def factor_calc():
    """FactorCalculator"""
    return FactorCalculator()


@pytest.fixture
def lineage_tracker():
    """血缘追踪器"""
    return LineageTrackerImpl()


@pytest.fixture
def version_manager():
    """版本管理器"""
    return VersionManagerImpl()


@pytest.fixture
def dag_engine(kline_repo, factor_calc, factor_result_repo, lineage_tracker, version_manager):
    """配置好的 DAG 引擎（带 K线+因子 Provider，血缘+版本）"""
    # 创建 Provider
    kline_provider = KLineProvider(kline_repo)

    factor_provider = FactorProvider(
        factor_calculator=factor_calc,
        result_repo=factor_result_repo,
    )
    factor_provider.set_kline_repo(kline_repo)

    # 注册 Provider
    providers = ProviderRegistry()
    providers.register("kline", kline_provider)
    providers.register("factor", factor_provider)

    # 创建 DAG 引擎
    engine = DAGEngineImpl(
        providers=providers,
        lineage_tracker=lineage_tracker,
        version_manager=version_manager,
    )

    # 注册类型级依赖
    engine.register_dependency("factor", "kline")

    # 启动引擎
    engine.start()

    yield engine

    # 停止引擎
    engine.stop()


# ────────── 基本依赖链测试 ──────────


class TestKlineToFactorDependency:
    """K线→因子依赖链测试"""

    def test_factor_depends_on_kline(self, dag_engine):
        """因子依赖 K 线：先提交因子任务，K 线就绪后因子自动计算"""
        # 构造 asset_id
        kline_id = "kline:SH.600519:K_DAY:NONE"
        factor_id = "factor:rsi_14:SH.600519:K_DAY"

        # 先注册依赖关系（资产级）
        dag_engine.register_asset(kline_id, depends_on=[])
        dag_engine.register_asset(factor_id, depends_on=[kline_id])

        # 只提交因子任务
        dag_engine.submit(factor_id, priority=AssetPriority.P1)

        # 因子应该在等待 K 线
        time.sleep(0.05)  # 给调度器一点时间
        asset = dag_engine.get_asset(factor_id)
        assert asset is not None
        # 因子可能在 PENDING 或 WAITING 状态
        assert asset.status in (AssetStatus.PENDING, AssetStatus.LOADING)

        # 现在提交 K 线任务
        dag_engine.submit(kline_id, priority=AssetPriority.P1)

        # 等待因子就绪
        ready = dag_engine.wait_for_asset(factor_id, timeout=5.0)
        assert ready is True, f"因子未就绪: {dag_engine.get_asset(factor_id).status}"

        # 验证因子数据
        factor_data = dag_engine.get_asset_data(factor_id)
        assert factor_data is not None
        assert isinstance(factor_data, pd.Series)
        assert len(factor_data) == 100

    def test_submit_together(self, dag_engine):
        """同时提交 K 线和因子任务"""
        kline_id = "kline:SH.600519:K_DAY:NONE"
        factor_id = "factor:momentum_5:SH.600519:K_DAY"

        dag_engine.register_asset(kline_id, depends_on=[])
        dag_engine.register_asset(factor_id, depends_on=[kline_id])

        # 同时提交
        dag_engine.submit(kline_id, priority=AssetPriority.P2)
        dag_engine.submit(factor_id, priority=AssetPriority.P2)

        # 等待 K 线就绪
        kline_ready = dag_engine.wait_for_asset(kline_id, timeout=5.0)
        assert kline_ready

        # 等待因子就绪
        factor_ready = dag_engine.wait_for_asset(factor_id, timeout=5.0)
        assert factor_ready

        factor_data = dag_engine.get_asset_data(factor_id)
        assert factor_data is not None
        assert isinstance(factor_data, pd.Series)

    def test_kline_already_ready(self, dag_engine):
        """K 线已就绪时，因子直接计算"""
        kline_id = "kline:SH.600519:K_DAY:NONE"
        factor_id = "factor:boll_position:SH.600519:K_DAY"

        dag_engine.register_asset(kline_id, depends_on=[])
        dag_engine.register_asset(factor_id, depends_on=[kline_id])

        # 先加载 K 线
        dag_engine.submit(kline_id, priority=AssetPriority.P1)
        kline_ready = dag_engine.wait_for_asset(kline_id, timeout=5.0)
        assert kline_ready

        # K 线就绪后再提交因子
        dag_engine.submit(factor_id, priority=AssetPriority.P1)
        factor_ready = dag_engine.wait_for_asset(factor_id, timeout=5.0)
        assert factor_ready

        factor_data = dag_engine.get_asset_data(factor_id)
        assert factor_data is not None
        assert len(factor_data) == 100


# ────────── 多因子并行测试 ──────────


class TestMultipleFactors:
    """多因子并行计算测试"""

    def test_multiple_factors_same_stock(self, dag_engine):
        """同一股票多个因子并行计算"""
        kline_id = "kline:SH.600519:K_DAY:NONE"
        factor_ids = [
            f"factor:{name}:SH.600519:K_DAY"
            for name in ["rsi_14", "momentum_5", "volatility_20", "boll_position", "atr_14"]
        ]

        # 注册依赖
        dag_engine.register_asset(kline_id, depends_on=[])
        for fid in factor_ids:
            dag_engine.register_asset(fid, depends_on=[kline_id])

        # 提交所有任务
        dag_engine.submit(kline_id, priority=AssetPriority.P2)
        for fid in factor_ids:
            dag_engine.submit(fid, priority=AssetPriority.P2)

        # 等待所有因子就绪
        all_ready = True
        for fid in factor_ids:
            ready = dag_engine.wait_for_asset(fid, timeout=5.0)
            if not ready:
                all_ready = False
                break

        assert all_ready, "部分因子未就绪"

        # 验证每个因子都有数据
        for fid in factor_ids:
            data = dag_engine.get_asset_data(fid)
            assert data is not None
            assert isinstance(data, pd.Series)
            assert len(data) == 100


# ────────── 血缘自动记录测试 ──────────


class TestLineageAutoRecord:
    """血缘自动记录测试"""

    def test_lineage_recorded_for_kline(self, dag_engine, lineage_tracker):
        """K 线加载后自动记录血缘"""
        kline_id = "kline:SH.600519:K_DAY:NONE"
        dag_engine.register_asset(kline_id, depends_on=[])
        dag_engine.submit(kline_id, priority=AssetPriority.P1)

        ready = dag_engine.wait_for_asset(kline_id, timeout=5.0)
        assert ready

        # 给血缘记录一点时间（异步记录）
        time.sleep(0.05)

        # 验证血缘记录存在
        lineage = lineage_tracker.get_lineage(kline_id)
        assert lineage is not None
        assert lineage.asset_id == kline_id
        assert lineage.source_type == "raw_data"

    def test_lineage_recorded_for_factor(self, dag_engine, lineage_tracker):
        """因子计算后自动记录血缘，包含上游 K 线"""
        kline_id = "kline:SH.600519:K_DAY:NONE"
        factor_id = "factor:rsi_14:SH.600519:K_DAY"

        dag_engine.register_asset(kline_id, depends_on=[])
        dag_engine.register_asset(factor_id, depends_on=[kline_id])

        dag_engine.submit(kline_id, priority=AssetPriority.P1)
        dag_engine.submit(factor_id, priority=AssetPriority.P1)

        ready = dag_engine.wait_for_asset(factor_id, timeout=5.0)
        assert ready

        time.sleep(0.05)  # 给血缘记录一点时间

        # 验证因子血缘记录
        lineage = lineage_tracker.get_lineage(factor_id)
        assert lineage is not None
        assert lineage.asset_id == factor_id
        assert lineage.source_type == "computed"
        assert len(lineage.upstream_assets) >= 1

        # 验证上游包含 K 线
        upstream_ids = [u[0] for u in lineage.upstream_assets]
        assert kline_id in upstream_ids

    def test_lineage_upstream_traversal(self, dag_engine, lineage_tracker):
        """溯源查询：因子 → K 线"""
        kline_id = "kline:SH.600519:K_DAY:NONE"
        factor_id = "factor:momentum_5:SH.600519:K_DAY"

        dag_engine.register_asset(kline_id, depends_on=[])
        dag_engine.register_asset(factor_id, depends_on=[kline_id])

        dag_engine.submit(kline_id, priority=AssetPriority.P1)
        dag_engine.submit(factor_id, priority=AssetPriority.P1)

        ready = dag_engine.wait_for_asset(factor_id, timeout=5.0)
        assert ready
        time.sleep(0.05)

        # 溯源查询
        upstream = lineage_tracker.get_upstream(factor_id)
        upstream_ids = [u[0] for u in upstream]
        assert kline_id in upstream_ids

    def test_lineage_downstream_traversal(self, dag_engine, lineage_tracker):
        """影响分析：K 线 → 因子"""
        kline_id = "kline:SH.600519:K_DAY:NONE"
        factor_id = "factor:rsi_14:SH.600519:K_DAY"

        dag_engine.register_asset(kline_id, depends_on=[])
        dag_engine.register_asset(factor_id, depends_on=[kline_id])

        dag_engine.submit(kline_id, priority=AssetPriority.P1)
        dag_engine.submit(factor_id, priority=AssetPriority.P1)

        ready = dag_engine.wait_for_asset(factor_id, timeout=5.0)
        assert ready
        time.sleep(0.05)

        # 影响分析
        downstream = lineage_tracker.get_downstream(kline_id)
        downstream_ids = [d[0] for d in downstream]
        assert factor_id in downstream_ids


# ────────── 版本自动递增测试 ──────────


class TestVersionAutoIncrement:
    """版本自动递增测试"""

    def test_version_increments_on_load(self, dag_engine, version_manager):
        """资产加载后版本数据被保存"""
        kline_id = "kline:SH.600519:K_DAY:NONE"
        dag_engine.register_asset(kline_id, depends_on=[])
        dag_engine.submit(kline_id, priority=AssetPriority.P1)

        ready = dag_engine.wait_for_asset(kline_id, timeout=5.0)
        assert ready

        # 验证版本管理器中有数据
        data = version_manager.get_data_at_version(kline_id, 1)
        assert data is not None
        assert isinstance(data, pd.DataFrame)

    def test_factor_version_recorded(self, dag_engine, version_manager):
        """因子计算后版本数据被保存"""
        kline_id = "kline:SH.600519:K_DAY:NONE"
        factor_id = "factor:rsi_14:SH.600519:K_DAY"

        dag_engine.register_asset(kline_id, depends_on=[])
        dag_engine.register_asset(factor_id, depends_on=[kline_id])

        dag_engine.submit(kline_id, priority=AssetPriority.P1)
        dag_engine.submit(factor_id, priority=AssetPriority.P1)

        ready = dag_engine.wait_for_asset(factor_id, timeout=5.0)
        assert ready

        # 验证因子版本数据
        data = version_manager.get_data_at_version(factor_id, 1)
        assert data is not None
        assert isinstance(data, pd.Series)
        assert len(data) == 100

    def test_version_count_after_multiple_loads(self, dag_engine, version_manager):
        """多次加载后版本数量增加"""
        kline_id = "kline:SH.600519:K_DAY:NONE"

        # 第一次加载
        dag_engine.register_asset(kline_id, depends_on=[])
        dag_engine.submit(kline_id, priority=AssetPriority.P1)
        ready = dag_engine.wait_for_asset(kline_id, timeout=5.0)
        assert ready

        # 失效并重新加载
        dag_engine.invalidate(kline_id, cascade=False)
        dag_engine.submit(kline_id, priority=AssetPriority.P1)
        ready = dag_engine.wait_for_asset(kline_id, timeout=5.0)
        assert ready

        # 验证有 2 个版本
        count = version_manager.get_version_count(kline_id)
        assert count >= 2


# ────────── 失效传播测试 ──────────


class TestInvalidationPropagation:
    """失效传播测试"""

    def test_kline_invalidate_cascades_to_factor(self, dag_engine):
        """K 线失效后，因子也自动失效"""
        kline_id = "kline:SH.600519:K_DAY:NONE"
        factor_id = "factor:rsi_14:SH.600519:K_DAY"

        dag_engine.register_asset(kline_id, depends_on=[])
        dag_engine.register_asset(factor_id, depends_on=[kline_id])

        # 先加载完成
        dag_engine.submit(kline_id, priority=AssetPriority.P1)
        dag_engine.submit(factor_id, priority=AssetPriority.P1)
        assert dag_engine.wait_for_asset(factor_id, timeout=5.0)

        # 失效 K 线（级联）
        invalidated = dag_engine.invalidate(kline_id, cascade=True)
        assert invalidated >= 2  # K 线 + 因子

        # 验证因子已失效
        factor_asset = dag_engine.get_asset(factor_id)
        assert factor_asset.status == AssetStatus.STALE

    def test_invalidate_then_recompute(self, dag_engine):
        """失效后重新计算"""
        kline_id = "kline:SH.600519:K_DAY:NONE"
        factor_id = "factor:momentum_5:SH.600519:K_DAY"

        dag_engine.register_asset(kline_id, depends_on=[])
        dag_engine.register_asset(factor_id, depends_on=[kline_id])

        # 第一次加载
        dag_engine.submit(kline_id, priority=AssetPriority.P1)
        dag_engine.submit(factor_id, priority=AssetPriority.P1)
        assert dag_engine.wait_for_asset(factor_id, timeout=5.0)

        # 失效并重新提交
        dag_engine.invalidate(kline_id, cascade=True)
        dag_engine.submit(kline_id, priority=AssetPriority.P1)
        dag_engine.submit(factor_id, priority=AssetPriority.P1)

        # 重新就绪
        assert dag_engine.wait_for_asset(factor_id, timeout=5.0)
        factor_data = dag_engine.get_asset_data(factor_id)
        assert factor_data is not None


# ────────── DAGFactorRepository 端到端测试 ──────────


class TestDAGFactorRepositoryE2E:
    """DAGFactorRepository 端到端测试"""

    def test_compute_by_code(self, dag_engine, factor_calc):
        """DAGFactorRepository.compute_by_code 端到端"""
        kline_id = "kline:SH.600519:K_DAY:NONE"
        factor_id = "factor:rsi_14:SH.600519:K_DAY"

        # 注册依赖
        dag_engine.register_asset(kline_id, depends_on=[])
        dag_engine.register_asset(factor_id, depends_on=[kline_id])

        # 先提交 K 线
        dag_engine.submit(kline_id, priority=AssetPriority.P1)

        # 创建 DAGFactorRepository
        repo = DAGFactorRepository(
            dag_engine=dag_engine,
            factor_calculator=factor_calc,
            wait_timeout=5.0,
        )

        # 通过 repo 计算因子
        result = repo.compute_by_code("rsi_14", "SH.600519", "K_DAY")
        assert result is not None
        assert isinstance(result, pd.Series)
        assert len(result) == 100

    def test_batch_compute_by_code(self, dag_engine, factor_calc):
        """DAGFactorRepository.batch_compute_by_code 端到端"""
        kline_id = "kline:SH.600519:K_DAY:NONE"
        factor_names = ["rsi_14", "momentum_5", "volatility_20"]
        factor_ids = [f"factor:{n}:SH.600519:K_DAY" for n in factor_names]

        # 注册依赖
        dag_engine.register_asset(kline_id, depends_on=[])
        for fid in factor_ids:
            dag_engine.register_asset(fid, depends_on=[kline_id])

        # 先提交 K 线
        dag_engine.submit(kline_id, priority=AssetPriority.P1)

        # 创建 DAGFactorRepository
        repo = DAGFactorRepository(
            dag_engine=dag_engine,
            factor_calculator=factor_calc,
            wait_timeout=5.0,
        )

        # 批量计算
        result = repo.batch_compute_by_code(factor_names, "SH.600519", "K_DAY")
        assert result is not None
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 100
        assert set(result.columns) == set(factor_names)

    def test_list_factors(self, dag_engine, factor_calc):
        """list_factors 返回因子列表"""
        repo = DAGFactorRepository(
            dag_engine=dag_engine,
            factor_calculator=factor_calc,
        )
        factors = repo.list_factors()
        assert len(factors) > 0
        assert "rsi_14" in factors
        assert "momentum_5" in factors

    def test_compute_with_dataframe(self, dag_engine, factor_calc):
        """compute 直接接收 DataFrame（不走 DAG）"""
        repo = DAGFactorRepository(
            dag_engine=dag_engine,
            factor_calculator=factor_calc,
        )
        df = _make_kline_df(50)
        result = repo.compute("rsi_14", df)
        assert isinstance(result, pd.Series)
        assert len(result) == 50

    def test_batch_compute_with_dataframe(self, dag_engine, factor_calc):
        """batch_compute 直接接收 DataFrame（不走 DAG）"""
        repo = DAGFactorRepository(
            dag_engine=dag_engine,
            factor_calculator=factor_calc,
        )
        df = _make_kline_df(50)
        result = repo.batch_compute(["rsi_14", "momentum_5"], df)
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 50
        assert "rsi_14" in result.columns
        assert "momentum_5" in result.columns


# ────────── 完整链路集成测试 ──────────


class TestFullPipeline:
    """完整链路集成测试"""

    def test_full_pipeline_kline_to_factor_with_lineage_and_version(
        self, dag_engine, lineage_tracker, version_manager
    ):
        """完整链路：K线加载 → 因子计算 → 血缘记录 → 版本管理"""
        kline_id = "kline:SH.600519:K_DAY:NONE"
        factor_id = "factor:rsi_14:SH.600519:K_DAY"

        # 1. 注册依赖
        dag_engine.register_asset(kline_id, depends_on=[])
        dag_engine.register_asset(factor_id, depends_on=[kline_id])

        # 2. 提交任务
        dag_engine.submit(kline_id, priority=AssetPriority.P1)
        dag_engine.submit(factor_id, priority=AssetPriority.P1)

        # 3. 等待因子就绪
        factor_ready = dag_engine.wait_for_asset(factor_id, timeout=5.0)
        assert factor_ready, "因子未就绪"

        # 给异步记录一点时间
        time.sleep(0.05)

        # 4. 验证因子数据
        factor_data = dag_engine.get_asset_data(factor_id)
        assert factor_data is not None
        assert isinstance(factor_data, pd.Series)
        assert len(factor_data) == 100

        # 5. 验证血缘记录
        kline_lineage = lineage_tracker.get_lineage(kline_id)
        assert kline_lineage is not None
        assert kline_lineage.source_type == "raw_data"

        factor_lineage = lineage_tracker.get_lineage(factor_id)
        assert factor_lineage is not None
        assert factor_lineage.source_type == "computed"
        assert len(factor_lineage.upstream_assets) >= 1

        # 6. 验证版本数据
        kline_v1 = version_manager.get_data_at_version(kline_id, 1)
        assert kline_v1 is not None
        assert isinstance(kline_v1, pd.DataFrame)

        factor_v1 = version_manager.get_data_at_version(factor_id, 1)
        assert factor_v1 is not None
        assert isinstance(factor_v1, pd.Series)

        # 7. 溯源验证
        upstream = lineage_tracker.get_upstream(factor_id)
        upstream_ids = [u[0] for u in upstream]
        assert kline_id in upstream_ids

        # 8. 影响分析验证
        downstream = lineage_tracker.get_downstream(kline_id)
        downstream_ids = [d[0] for d in downstream]
        assert factor_id in downstream_ids
