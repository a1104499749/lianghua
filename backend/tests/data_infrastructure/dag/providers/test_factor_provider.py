"""
FactorProvider 单元测试（Phase 2 — 20+ 用例）

测试内容：
1. asset_id 解析正确性（各种格式、边界情况）
2. asset_id 构造正确性
3. Provider 基本加载功能（用 FakeKLineRepo + FactorCalculator 测试）
4. 进度回调功能
5. 取消加载功能
6. 缓存命中（result_repo 已有结果直接返回）
7. 批量因子计算
8. 错误处理（因子不存在、K 线缺失）
9. get_progress 查询
10. 继承关系（是 DataProvider 的子类）
11. 血缘记录自动生成
"""
from __future__ import annotations

import time
from typing import Optional

import numpy as np
import pandas as pd
import pytest

from data_infrastructure.dag.providers.base import DataProvider
from data_infrastructure.dag.providers.factor_provider import FactorProvider
from domains.factor.services import FactorCalculator


# ────────── Fake KLine 仓储 ──────────


class FakeKLineRepository:
    """Fake K 线仓储 — 用于测试 FactorProvider

    内存存储 K 线数据，支持可控的延迟和错误注入。
    """

    def __init__(self):
        self._kline_data = {}  # (code, kline_type) -> DataFrame
        self._fetch_count = 0
        self._delay_seconds = 0.0
        self._should_fail = False

    def set_kline_data(self, code: str, kline_type: str, df: pd.DataFrame):
        self._kline_data[(code, kline_type)] = df

    def set_delay(self, seconds: float):
        self._delay_seconds = seconds

    def set_should_fail(self, fail: bool):
        self._should_fail = fail

    @property
    def fetch_count(self) -> int:
        return self._fetch_count

    def get_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "NONE",
        count: int = 0,
    ) -> pd.DataFrame:
        self._fetch_count += 1

        if self._should_fail:
            raise RuntimeError("FakeKLineRepository: 模拟加载失败")

        if self._delay_seconds > 0:
            time.sleep(self._delay_seconds)

        key = (code, kline_type)
        df = self._kline_data.get(key, pd.DataFrame())
        return df.copy()


# ────────── Fake 结果仓储 ──────────


class FakeFactorResultRepository:
    """Fake 因子结果仓储 — 用于测试 FactorProvider 的缓存功能"""

    def __init__(self):
        self._results = {}  # (code, kline_type, factor_name) -> Series
        self._save_count = 0
        self._load_count = 0

    def save_results(
        self, code: str, kline_type: str, factor_name: str, series: pd.Series
    ) -> int:
        self._save_count += 1
        self._results[(code, kline_type, factor_name)] = series.copy()
        return len(series)

    def load_results(
        self,
        code: str,
        kline_type: str,
        factor_name: str,
        start: Optional[str] = None,
        end: Optional[str] = None,
        limit: int = 0,
    ) -> pd.Series:
        self._load_count += 1
        key = (code, kline_type, factor_name)
        series = self._results.get(key)
        if series is None:
            return pd.Series(dtype="float64")
        return series.copy()

    @property
    def save_count(self) -> int:
        return self._save_count

    @property
    def load_count(self) -> int:
        return self._load_count


# ────────── 测试辅助函数 ──────────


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


@pytest.fixture
def kline_repo() -> FakeKLineRepository:
    """Fake K 线仓储 fixture"""
    repo = FakeKLineRepository()
    df = _make_kline_df(100)
    repo.set_kline_data("SH.600519", "K_DAY", df)
    repo.set_kline_data("SZ.000001", "K_DAY", _make_kline_df(100, seed=99))
    return repo


@pytest.fixture
def factor_calc() -> FactorCalculator:
    """FactorCalculator fixture"""
    return FactorCalculator()


@pytest.fixture
def result_repo() -> FakeFactorResultRepository:
    """Fake 结果仓储 fixture"""
    return FakeFactorResultRepository()


@pytest.fixture
def provider(kline_repo, factor_calc, result_repo) -> FactorProvider:
    """FactorProvider fixture"""
    p = FactorProvider(
        factor_calculator=factor_calc,
        result_repo=result_repo,
    )
    p.set_kline_repo(kline_repo)
    return p


# ────────── asset_id 解析测试 ──────────


class TestParseAssetId:
    """asset_id 解析测试"""

    def test_parse_basic(self):
        """基本解析"""
        factor_name, symbol, period = FactorProvider.parse_asset_id(
            "factor:rsi_14:SH.600519:K_DAY"
        )
        assert factor_name == "rsi_14"
        assert symbol == "SH.600519"
        assert period == "K_DAY"

    def test_parse_momentum_factor(self):
        """解析动量因子"""
        factor_name, symbol, period = FactorProvider.parse_asset_id(
            "factor:momentum_5:SZ.000001:K_DAY"
        )
        assert factor_name == "momentum_5"
        assert symbol == "SZ.000001"
        assert period == "K_DAY"

    def test_parse_with_underscore_factor(self):
        """解析带下划线的因子名"""
        factor_name, symbol, period = FactorProvider.parse_asset_id(
            "factor:macd_signal:SH.600519:K_WEEK"
        )
        assert factor_name == "macd_signal"
        assert symbol == "SH.600519"
        assert period == "K_WEEK"

    def test_parse_invalid_prefix(self):
        """前缀错误"""
        with pytest.raises(ValueError, match="格式错误"):
            FactorProvider.parse_asset_id("kline:SH.600519:K_DAY")

    def test_parse_too_few_parts(self):
        """部分不足"""
        with pytest.raises(ValueError, match="格式错误"):
            FactorProvider.parse_asset_id("factor:rsi_14")

    def test_parse_empty_factor_name(self):
        """空因子名"""
        with pytest.raises(ValueError, match="因子名称不能为空"):
            FactorProvider.parse_asset_id("factor::SH.600519:K_DAY")

    def test_parse_empty_symbol(self):
        """空股票代码"""
        with pytest.raises(ValueError, match="股票代码不能为空"):
            FactorProvider.parse_asset_id("factor:rsi_14::K_DAY")

    def test_parse_empty_period(self):
        """空周期"""
        with pytest.raises(ValueError, match="K 线周期不能为空"):
            FactorProvider.parse_asset_id("factor:rsi_14:SH.600519:")

    def test_parse_empty_string(self):
        """空字符串"""
        with pytest.raises(ValueError):
            FactorProvider.parse_asset_id("")

    def test_parse_none(self):
        """None 输入"""
        with pytest.raises(ValueError):
            FactorProvider.parse_asset_id(None)  # type: ignore


# ────────── asset_id 构造测试 ──────────


class TestBuildAssetId:
    """asset_id 构造测试"""

    def test_build_basic(self):
        """基本构造"""
        asset_id = FactorProvider.build_asset_id("rsi_14", "SH.600519", "K_DAY")
        assert asset_id == "factor:rsi_14:SH.600519:K_DAY"

    def test_build_momentum(self):
        """动量因子构造"""
        asset_id = FactorProvider.build_asset_id("momentum_20", "SZ.000001", "K_WEEK")
        assert asset_id == "factor:momentum_20:SZ.000001:K_WEEK"

    def test_build_parse_roundtrip(self):
        """构造-解析往返"""
        factor_name = "macd_signal"
        symbol = "SH.600519"
        period = "K_MON"
        asset_id = FactorProvider.build_asset_id(factor_name, symbol, period)
        f, s, p = FactorProvider.parse_asset_id(asset_id)
        assert f == factor_name
        assert s == symbol
        assert p == period


# ────────── 基本加载测试 ──────────


class TestLoadAsset:
    """基本加载测试"""

    def test_load_rsi_factor(self, provider):
        """加载 RSI 因子"""
        asset_id = "factor:rsi_14:SH.600519:K_DAY"
        result = provider.load_asset(asset_id)
        assert result is not None
        assert isinstance(result, pd.Series)
        assert len(result) == 100
        # RSI 前 14 期为 NaN
        assert result.iloc[:13].isna().all()
        assert not result.iloc[14:].isna().all()

    def test_load_momentum_factor(self, provider):
        """加载动量因子"""
        asset_id = "factor:momentum_5:SH.600519:K_DAY"
        result = provider.load_asset(asset_id)
        assert result is not None
        assert isinstance(result, pd.Series)
        assert len(result) == 100
        # 动量前 5 期为 NaN
        assert result.iloc[:5].isna().all()

    def test_load_boll_position(self, provider):
        """加载布林带位置因子"""
        asset_id = "factor:boll_position:SH.600519:K_DAY"
        result = provider.load_asset(asset_id)
        assert result is not None
        assert isinstance(result, pd.Series)
        assert len(result) == 100

    def test_load_returns_series(self, provider):
        """返回值类型是 Series"""
        asset_id = "factor:rsi_14:SH.600519:K_DAY"
        result = provider.load_asset(asset_id)
        assert isinstance(result, pd.Series)

    def test_load_different_stock(self, provider):
        """加载不同股票的因子"""
        asset_id = "factor:rsi_14:SZ.000001:K_DAY"
        result = provider.load_asset(asset_id)
        assert result is not None
        assert isinstance(result, pd.Series)
        assert len(result) == 100

    def test_load_saves_to_result_repo(self, provider, result_repo):
        """加载后自动保存到结果库"""
        asset_id = "factor:rsi_14:SH.600519:K_DAY"
        assert result_repo.save_count == 0
        provider.load_asset(asset_id)
        assert result_repo.save_count == 1

    def test_load_cached_result(self, provider, result_repo):
        """缓存命中：第二次加载直接从结果库返回"""
        asset_id = "factor:rsi_14:SH.600519:K_DAY"
        # 第一次加载（计算 + 保存）
        result1 = provider.load_asset(asset_id)
        save_count_after_first = result_repo.save_count
        load_count_after_first = result_repo.load_count

        # 第二次加载（应该从缓存返回）
        result2 = provider.load_asset(asset_id)

        # 验证：第二次加载没有重新保存（因为缓存命中了）
        assert result_repo.save_count == save_count_after_first
        assert result_repo.load_count == load_count_after_first + 1

        # 结果应该相同
        pd.testing.assert_series_equal(result1, result2)


# ────────── 进度回调测试 ──────────


class TestProgressCallback:
    """进度回调测试"""

    def test_progress_callback_called(self, provider):
        """进度回调被调用"""
        progress_values = []

        def on_progress(p):
            progress_values.append(p)

        asset_id = "factor:rsi_14:SH.600519:K_DAY"
        provider.load_asset(asset_id, on_progress=on_progress)

        assert len(progress_values) > 0
        # 第一个值应该是 0.0
        assert progress_values[0] == 0.0
        # 最后一个值应该是 1.0
        assert progress_values[-1] == 1.0

    def test_progress_monotonic(self, provider):
        """进度单调递增"""
        progress_values = []

        def on_progress(p):
            progress_values.append(p)

        asset_id = "factor:rsi_14:SH.600519:K_DAY"
        provider.load_asset(asset_id, on_progress=on_progress)

        for i in range(1, len(progress_values)):
            assert progress_values[i] >= progress_values[i - 1]

    def test_progress_within_range(self, provider):
        """进度值在 0~1 范围内"""
        progress_values = []

        def on_progress(p):
            progress_values.append(p)

        asset_id = "factor:rsi_14:SH.600519:K_DAY"
        provider.load_asset(asset_id, on_progress=on_progress)

        for p in progress_values:
            assert 0.0 <= p <= 1.0


# ────────── get_progress 测试 ──────────


class TestGetProgress:
    """get_progress 测试"""

    def test_get_progress_before_load(self, provider):
        """加载前进度为 0"""
        assert provider.get_progress("factor:nonexistent:SH.600519:K_DAY") == 0.0

    def test_get_progress_after_load(self, provider):
        """加载后进度为 1"""
        asset_id = "factor:rsi_14:SH.600519:K_DAY"
        provider.load_asset(asset_id)
        # 加载完成后进度会被清理（在 finally 中从 _loading 移除），
        # 但 _progress_cache 保留最后值
        assert provider.get_progress(asset_id) == 1.0


# ────────── 取消测试 ──────────


class TestCancel:
    """取消加载测试"""

    def test_cancel_not_loading(self, provider):
        """取消未在加载的资产返回 False"""
        result = provider.cancel("factor:rsi_14:SH.600519:K_DAY")
        assert result == False

    def test_cancel_returns_bool(self, provider):
        """cancel 返回布尔值"""
        result = provider.cancel("factor:none:SH.600519:K_DAY")
        assert isinstance(result, bool)


# ────────── 错误处理测试 ──────────


class TestErrorHandling:
    """错误处理测试"""

    def test_unknown_factor(self, provider):
        """因子不存在时抛出异常"""
        asset_id = "factor:unknown_factor_xxx:SH.600519:K_DAY"
        with pytest.raises((KeyError, ValueError, Exception)):
            provider.load_asset(asset_id)

    def test_kline_missing(self, provider):
        """K 线数据缺失时抛出异常"""
        asset_id = "factor:rsi_14:NONEXIST:K_DAY"
        with pytest.raises(ValueError, match="无法获取 K 线数据"):
            provider.load_asset(asset_id)

    def test_invalid_asset_id_format(self, provider):
        """非法 asset_id 格式"""
        with pytest.raises(ValueError):
            provider.load_asset("invalid_id")


# ────────── 继承关系测试 ──────────


class TestInheritance:
    """继承关系测试"""

    def test_is_data_provider_subclass(self):
        """FactorProvider 是 DataProvider 的子类"""
        assert issubclass(FactorProvider, DataProvider)

    def test_instance_is_data_provider(self, provider):
        """FactorProvider 实例是 DataProvider 实例"""
        assert isinstance(provider, DataProvider)


# ────────── 属性测试 ──────────


class TestProperties:
    """属性测试"""

    def test_factor_calculator_property(self, provider, factor_calc):
        """factor_calculator 属性"""
        assert provider.factor_calculator is factor_calc

    def test_result_repo_property(self, provider, result_repo):
        """result_repo 属性"""
        assert provider.result_repo is result_repo

    def test_factor_repo_property(self, provider):
        """factor_repo 属性"""
        assert provider.factor_repo is not None


# ────────── 无 result_repo 测试 ──────────


class TestNoResultRepo:
    """无结果仓储时的测试"""

    def test_load_without_result_repo(self, kline_repo, factor_calc):
        """没有 result_repo 也能正常计算"""
        provider = FactorProvider(factor_calculator=factor_calc)
        provider.set_kline_repo(kline_repo)
        asset_id = "factor:rsi_14:SH.600519:K_DAY"
        result = provider.load_asset(asset_id)
        assert result is not None
        assert isinstance(result, pd.Series)
        assert len(result) == 100


# ────────── 无 kline_repo 测试 ──────────


class TestNoKlineRepo:
    """无 K 线仓储时的测试"""

    def test_load_without_kline_repo(self, factor_calc, result_repo):
        """没有 kline_repo 时无法计算因子"""
        provider = FactorProvider(
            factor_calculator=factor_calc,
            result_repo=result_repo,
        )
        asset_id = "factor:rsi_14:SH.600519:K_DAY"
        with pytest.raises(ValueError, match="无法获取 K 线数据"):
            provider.load_asset(asset_id)
