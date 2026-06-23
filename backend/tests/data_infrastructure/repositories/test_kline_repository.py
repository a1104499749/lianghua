"""
DAGKLineRepository 单元测试（Phase 1 — 10+ 用例）

测试内容：
1. DAGKLineRepository 实现了 MarketDataRepository Protocol（结构子类型）
2. get_kline 走 DAG 引擎流程
3. 非 K 线方法直接委托（get_stock / search_stock / get_snapshot 等）
4. 等待超时处理（fallback 到底层 repo）
5. 数据完整性（从 DAG 返回的数据正确）
6. save_kline 触发失效
7. count_kline 委托
8. peek_kline_any_adjust 委托
9. list_codes 委托
10. fetch_kline / fetch_and_cache_kline 走 DAG
11. is_futu_available 委托
"""
from __future__ import annotations

import time
from typing import List, Optional

import pandas as pd
import pytest

from data_infrastructure.assets.base import AssetPriority
from data_infrastructure.dag import create_default_dag_engine
from data_infrastructure.dag.engine import DAGEngineImpl
from data_infrastructure.repositories.kline_repository import DAGKLineRepository


# ────────── Fake 仓储 ──────────


class FakeMarketDataRepository:
    """Fake MarketDataRepository — 用于测试 DAGKLineRepository

    内存存储 K 线和股票数据，支持可控行为。
    """

    def __init__(self):
        self._kline = {}  # (code, kline_type, adjust) -> DataFrame
        self._stocks = {}  # code -> dict
        self._get_kline_count = 0
        self._get_stock_count = 0
        self._search_count = 0
        self._snapshot_count = 0
        self._delay_seconds = 0.0
        self._is_futu_available = True

    def set_kline(self, code: str, kline_type: str, adjust: str, df: pd.DataFrame):
        self._kline[(code, kline_type, adjust.upper())] = df

    def set_stock(self, stock: dict):
        self._stocks[stock["code"]] = stock

    def set_delay(self, seconds: float):
        self._delay_seconds = seconds

    @property
    def get_kline_count(self) -> int:
        return self._get_kline_count

    @property
    def get_stock_count(self) -> int:
        return self._get_stock_count

    # ---- MarketDataRepository Protocol 方法 ----

    def get_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "NONE",
        count: int = 0,
    ) -> pd.DataFrame:
        self._get_kline_count += 1
        if self._delay_seconds > 0:
            time.sleep(self._delay_seconds)
        key = (code, kline_type, adjust.upper())
        df = self._kline.get(key, pd.DataFrame())
        result = df.copy()
        if start and "time_key" in result.columns:
            result = result[result["time_key"] >= start]
        if end and "time_key" in result.columns:
            result = result[result["time_key"] <= end]
        if count > 0 and len(result) > count:
            result = result.tail(count).reset_index(drop=True)
        return result

    def count_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "NONE",
    ) -> int:
        df = self.get_kline(code, kline_type, start, end, adjust)
        return len(df)

    def save_kline(self, code: str, kline_type: str, df: pd.DataFrame) -> int:
        self._kline[(code, kline_type, "NONE")] = df.copy()
        return len(df)

    def clear_kline(
        self,
        code: Optional[str] = None,
        kline_type: Optional[str] = None,
    ) -> int:
        keys_to_remove = [
            k for k in self._kline.keys()
            if (code is None or k[0] == code)
            and (kline_type is None or k[1] == kline_type)
        ]
        for k in keys_to_remove:
            del self._kline[k]
        return len(keys_to_remove)

    def peek_kline_any_adjust(self, code: str, kline_type: str) -> bool:
        for (c, kt, _), df in self._kline.items():
            if c == code and kt == kline_type and not df.empty:
                return True
        return False

    def list_codes(self) -> List[str]:
        return list({k[0] for k in self._kline.keys()})

    def get_stock(self, code: str) -> Optional[dict]:
        self._get_stock_count += 1
        return self._stocks.get(code)

    def save_stock(self, stock: dict) -> int:
        self._stocks[stock["code"]] = stock
        return 1

    def fetch_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "qfq",
        count: int = 1000,
    ) -> pd.DataFrame:
        return self.get_kline(code, kline_type, start, end, adjust.upper(), count)

    def fetch_and_cache_kline(
        self,
        code: str,
        kline_type: str = "K_DAY",
        start: Optional[str] = None,
        end: Optional[str] = None,
        adjust: str = "qfq",
        count: int = 1000,
    ) -> pd.DataFrame:
        df = self.get_kline(code, kline_type, start, end, adjust.upper(), count)
        self.save_kline(code, kline_type, df)
        return df

    def get_snapshot(self, codes: List[str]) -> pd.DataFrame:
        self._snapshot_count += 1
        rows = []
        for code in codes:
            stock = self._stocks.get(code, {})
            rows.append({
                "code": code,
                "name": stock.get("name", ""),
                "last_price": 0.0,
            })
        return pd.DataFrame(rows)

    def search_stock(self, keyword: str) -> pd.DataFrame:
        self._search_count += 1
        rows = []
        for code, stock in self._stocks.items():
            if keyword in code or keyword in stock.get("name", ""):
                rows.append({
                    "code": code,
                    "name": stock.get("name", ""),
                    "last_price": 0.0,
                    "market": stock.get("market", ""),
                })
        return pd.DataFrame(rows)

    def is_futu_available(self) -> bool:
        return self._is_futu_available


def _make_sample_df(n: int = 100, start_date: str = "2025-01-01") -> pd.DataFrame:
    """生成示例 K 线 DataFrame"""
    dates = pd.date_range(start_date, periods=n, freq="D")
    return pd.DataFrame({
        "time_key": dates.strftime("%Y-%m-%d"),
        "open": [100.0 + i * 0.1 for i in range(n)],
        "high": [101.0 + i * 0.1 for i in range(n)],
        "low": [99.0 + i * 0.1 for i in range(n)],
        "close": [100.5 + i * 0.1 for i in range(n)],
        "volume": [10000 + i * 100 for i in range(n)],
        "turnover": [1000000 + i * 10000 for i in range(n)],
    })


@pytest.fixture
def fake_repo() -> FakeMarketDataRepository:
    """Fake 仓储 fixture"""
    repo = FakeMarketDataRepository()
    repo.set_kline("SH.600519", "K_DAY", "NONE", _make_sample_df(100))
    repo.set_kline("SH.600519", "K_DAY", "QFQ", _make_sample_df(100))
    repo.set_kline("SH.600519", "K_WEEK", "NONE", _make_sample_df(50))
    repo.set_kline("SZ.000001", "K_DAY", "NONE", _make_sample_df(80))
    repo.set_stock({
        "code": "SH.600519",
        "name": "贵州茅台",
        "market": "SH",
        "lot_size": 100,
    })
    repo.set_stock({
        "code": "SZ.000001",
        "name": "平安银行",
        "market": "SZ",
        "lot_size": 100,
    })
    return repo


@pytest.fixture
def dag_engine(fake_repo: FakeMarketDataRepository) -> DAGEngineImpl:
    """DAG 引擎 fixture（带 KLineProvider）"""
    engine = create_default_dag_engine(
        market_data_repo=fake_repo,
        prefetch_service=None,
        auto_start=True,
    )
    yield engine
    engine.stop()


@pytest.fixture
def dag_repo(
    dag_engine: DAGEngineImpl,
    fake_repo: FakeMarketDataRepository,
) -> DAGKLineRepository:
    """DAGKLineRepository fixture"""
    return DAGKLineRepository(
        dag_engine=dag_engine,
        underlying_repo=fake_repo,
        wait_timeout=5.0,
        priority=AssetPriority.P1,
    )


# ────────── 测试 1: Protocol 兼容性 ──────────


def test_implements_market_data_protocol(dag_repo):
    """DAGKLineRepository 实现了 MarketDataRepository Protocol（结构子类型）

    使用 runtime_checkable 的 Protocol 可以用 isinstance 检查。
    这里通过检查所有必要方法是否存在来验证。
    """
    # 检查 K 线方法
    assert callable(getattr(dag_repo, "get_kline", None))
    assert callable(getattr(dag_repo, "count_kline", None))
    assert callable(getattr(dag_repo, "save_kline", None))
    assert callable(getattr(dag_repo, "clear_kline", None))
    assert callable(getattr(dag_repo, "peek_kline_any_adjust", None))
    assert callable(getattr(dag_repo, "list_codes", None))

    # 检查股票方法
    assert callable(getattr(dag_repo, "get_stock", None))
    assert callable(getattr(dag_repo, "save_stock", None))

    # 检查 futu-api 方法
    assert callable(getattr(dag_repo, "fetch_kline", None))
    assert callable(getattr(dag_repo, "fetch_and_cache_kline", None))
    assert callable(getattr(dag_repo, "get_snapshot", None))
    assert callable(getattr(dag_repo, "search_stock", None))
    assert callable(getattr(dag_repo, "is_futu_available", None))


def test_protocol_method_signatures(dag_repo):
    """验证方法签名的关键参数"""
    import inspect

    # get_kline 签名检查
    sig = inspect.signature(dag_repo.get_kline)
    params = list(sig.parameters.keys())
    assert "code" in params
    assert "kline_type" in params
    assert "start" in params
    assert "end" in params
    assert "adjust" in params
    assert "count" in params


# ────────── 测试 2-3: get_kline 走 DAG 引擎 ──────────


def test_get_kline_through_dag(dag_repo, dag_engine):
    """get_kline 通过 DAG 引擎获取数据"""
    df = dag_repo.get_kline("SH.600519", "K_DAY", adjust="NONE")

    assert isinstance(df, pd.DataFrame)
    assert len(df) == 100
    assert "close" in df.columns
    assert "time_key" in df.columns

    # 验证 DAG 引擎中该资产已就绪
    asset = dag_engine.get_asset("kline:SH.600519:K_DAY:NONE")
    assert asset is not None
    assert asset.status.value == "ready"


def test_get_kline_with_count(dag_repo):
    """get_kline 支持 count 参数"""
    df = dag_repo.get_kline("SH.600519", "K_DAY", adjust="NONE", count=10)
    assert len(df) == 10


def test_get_kline_with_start_end(dag_repo):
    """get_kline 支持 start / end 过滤"""
    df = dag_repo.get_kline(
        "SH.600519", "K_DAY",
        adjust="NONE",
        start="2025-01-10",
        end="2025-01-20",
    )
    assert len(df) == 11  # 10日到20日共11天


# ────────── 测试 4: 非 K 线方法直接委托 ──────────


def test_get_stock_delegates_to_underlying(dag_repo, fake_repo):
    """get_stock 直接委托给底层 repo"""
    initial_count = fake_repo.get_stock_count
    stock = dag_repo.get_stock("SH.600519")

    assert stock is not None
    assert stock["code"] == "SH.600519"
    assert stock["name"] == "贵州茅台"
    # 验证调用了底层 repo
    assert fake_repo.get_stock_count == initial_count + 1


def test_search_stock_delegates(dag_repo, fake_repo):
    """search_stock 直接委托给底层 repo"""
    initial_count = fake_repo._search_count
    result = dag_repo.search_stock("茅台")

    assert isinstance(result, pd.DataFrame)
    assert len(result) == 1
    assert result.iloc[0]["code"] == "SH.600519"
    assert fake_repo._search_count == initial_count + 1


def test_get_snapshot_delegates(dag_repo, fake_repo):
    """get_snapshot 直接委托给底层 repo"""
    initial_count = fake_repo._snapshot_count
    result = dag_repo.get_snapshot(["SH.600519", "SZ.000001"])

    assert isinstance(result, pd.DataFrame)
    assert len(result) == 2
    assert fake_repo._snapshot_count == initial_count + 1


def test_is_futu_available_delegates(dag_repo, fake_repo):
    """is_futu_available 直接委托给底层 repo"""
    assert dag_repo.is_futu_available() == fake_repo.is_futu_available()


def test_list_codes_delegates(dag_repo, fake_repo):
    """list_codes 直接委托给底层 repo"""
    codes = dag_repo.list_codes()
    assert isinstance(codes, list)
    assert "SH.600519" in codes
    assert "SZ.000001" in codes


# ────────── 测试 5: 等待超时处理 ──────────


def test_get_kline_timeout_fallback(fake_repo):
    """DAG 等待超时时 fallback 到底层 repo"""
    # 让底层 repo 的加载非常慢
    fake_repo.set_delay(2.0)

    engine = create_default_dag_engine(
        market_data_repo=fake_repo,
        auto_start=True,
    )

    try:
        repo = DAGKLineRepository(
            dag_engine=engine,
            underlying_repo=fake_repo,
            wait_timeout=0.1,  # 非常短的超时
            priority=AssetPriority.P1,
        )

        # 第一次调用会超时，然后 fallback 到底层 repo
        # 注意：fallback 也会调用底层 repo 的 get_kline，所以也会慢
        # 这里主要验证不抛异常、能返回数据
        start_time = time.time()
        df = repo.get_kline("SH.600519", "K_DAY", adjust="NONE")
        elapsed = time.time() - start_time

        # 应该能拿到数据（来自 fallback）
        assert isinstance(df, pd.DataFrame)
        # 至少需要等待超时时间 + fallback 时间
        assert elapsed >= 0.1
    finally:
        engine.stop()


# ────────── 测试 6: save_kline 触发失效 ──────────


def test_save_kline_triggers_invalidate(dag_repo, dag_engine):
    """save_kline 会使 DAG 中的对应资产失效"""
    # 先加载一次，让资产进入 READY 状态
    df1 = dag_repo.get_kline("SH.600519", "K_DAY", adjust="NONE")
    assert len(df1) == 100

    asset_before = dag_engine.get_asset("kline:SH.600519:K_DAY:NONE")
    assert asset_before is not None
    assert asset_before.status.value == "ready"

    # 保存新数据
    new_df = _make_sample_df(200)
    dag_repo.save_kline("SH.600519", "K_DAY", new_df)

    # 资产应该被失效（STALE）
    # 注意：save_kline 对 NONE adjust 失效
    asset_after = dag_engine.get_asset("kline:SH.600519:K_DAY:NONE")
    assert asset_after is not None
    # 状态应该是 STALE（失效后）
    assert asset_after.status.value == "stale"


# ────────── 测试 7: count_kline 委托 ──────────


def test_count_kline_delegates(dag_repo, fake_repo):
    """count_kline 委托给底层 repo"""
    count = dag_repo.count_kline("SH.600519", "K_DAY", adjust="NONE")
    assert count == 100


# ────────── 测试 8: peek_kline_any_adjust 委托 ──────────


def test_peek_kline_any_adjust_delegates(dag_repo):
    """peek_kline_any_adjust 委托给底层 repo"""
    assert dag_repo.peek_kline_any_adjust("SH.600519", "K_DAY") is True
    assert dag_repo.peek_kline_any_adjust("NONEXIST.999", "K_DAY") is False


# ────────── 测试 9: fetch_kline / fetch_and_cache_kline ──────────


def test_fetch_kline_through_dag(dag_repo, dag_engine):
    """fetch_kline 走 DAG 引擎流程（P0 优先级）"""
    df = dag_repo.fetch_kline("SH.600519", "K_WEEK", adjust="qfq", count=20)

    assert isinstance(df, pd.DataFrame)
    # 由于 QFQ 的 K_WEEK 没有预置数据，可能为空或从其他地方来
    # 主要验证不抛异常

    asset = dag_engine.get_asset("kline:SH.600519:K_WEEK:QFQ")
    assert asset is not None


def test_fetch_and_cache_kline(dag_repo, dag_engine):
    """fetch_and_cache_kline 先失效再提交"""
    # 先让资产就绪
    dag_repo.get_kline("SH.600519", "K_DAY", adjust="QFQ")

    asset_before = dag_engine.get_asset("kline:SH.600519:K_DAY:QFQ")
    assert asset_before is not None
    assert asset_before.status.value == "ready"

    # fetch_and_cache 会先失效再重新加载
    df = dag_repo.fetch_and_cache_kline("SH.600519", "K_DAY", adjust="qfq")

    assert isinstance(df, pd.DataFrame)
    # 加载完成后应该回到 READY
    asset_after = dag_engine.get_asset("kline:SH.600519:K_DAY:QFQ")
    assert asset_after is not None
    assert asset_after.status.value == "ready"


# ────────── 测试 10: 属性访问 ──────────


def test_dag_engine_property(dag_repo, dag_engine):
    """dag_engine 属性返回 DAG 引擎实例"""
    assert dag_repo.dag_engine is dag_engine


def test_underlying_repo_property(dag_repo, fake_repo):
    """underlying_repo 属性返回底层 repo"""
    assert dag_repo.underlying_repo is fake_repo


# ────────── 测试 11: save_stock 委托 ──────────


def test_save_stock_delegates(dag_repo, fake_repo):
    """save_stock 直接委托给底层 repo"""
    stock = {"code": "SH.600000", "name": "浦发银行", "market": "SH"}
    result = dag_repo.save_stock(stock)

    assert result == 1
    assert fake_repo.get_stock("SH.600000") is not None
    assert fake_repo.get_stock("SH.600000")["name"] == "浦发银行"


# ────────── 测试 12: clear_kline 委托 ──────────


def test_clear_kline_delegates(dag_repo, fake_repo):
    """clear_kline 委托给底层 repo"""
    assert fake_repo.peek_kline_any_adjust("SH.600519", "K_DAY") is True

    result = dag_repo.clear_kline("SH.600519", "K_DAY")
    assert result > 0
    assert fake_repo.peek_kline_any_adjust("SH.600519", "K_DAY") is False
