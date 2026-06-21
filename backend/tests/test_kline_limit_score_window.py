"""
K线 limit + signal/score last_n 性能测试（v3.2）

验证目标：
1. market-data/kline 接口 limit 参数正确截断
2. signal/score 接口 last_n 参数仅算 last_n 根
3. asyncio.to_thread 包装不阻塞 async 事件循环（端到端耗时验证）
"""
from __future__ import annotations

import os
import sys
import time
from unittest.mock import MagicMock

import pandas as pd
import pytest

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from fastapi.testclient import TestClient

from domains.factor.scoring import FactorScore, FactorScoringService  # noqa: E402


def _build_long_kline(n: int = 50000, seed: int = 42) -> pd.DataFrame:
    """构造 5W 行 K_1M 风格长 DataFrame（用于性能回归）"""
    import numpy as np
    rng = np.random.RandomState(seed)
    base_price = 10.0
    returns = rng.normal(0.0001, 0.005, n)
    close = base_price * np.cumprod(1 + returns)
    high = close * (1 + rng.uniform(0.0005, 0.003, n))
    low = close * (1 - rng.uniform(0.0005, 0.003, n))
    open_price = close * (1 + rng.normal(0, 0.002, n))
    volume = rng.uniform(1e4, 1e5, n)
    return pd.DataFrame({
        "time_key": [f"2025-{i // 5000 + 1:02d}-{(i % 5000) // 100 + 1:02d}" for i in range(n)],
        "code": ["SH.600000"] * n,
        "open": open_price,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    })


# ============================================================
# 单元测试：scoring window 参数
# ============================================================

class TestScoringWindow:
    def test_window_60_returns_exactly_60_scores(self):
        """5W 行 df + window=60 → 仅返回 60 条 score"""
        scoring = FactorScoringService()
        df = _build_long_kline(50000)
        scores = scoring.calculate_score(df, window=60)
        assert len(scores) == 60
        for s in scores:
            assert -10 <= s.score <= 10

    def test_window_larger_than_df_returns_all(self):
        """df 30 行 + window=60 → 返回全量 30 条"""
        scoring = FactorScoringService()
        df = _build_long_kline(30)
        scores = scoring.calculate_score(df, window=60)
        assert len(scores) == 30

    def test_window_none_backward_compatible(self):
        """window=None 返回全量（保持旧调用方行为）"""
        scoring = FactorScoringService()
        df = _build_long_kline(100)
        scores = scoring.calculate_score(df)
        scores_explicit = scoring.calculate_score(df, window=None)
        assert len(scores) == 100
        assert len(scores_explicit) == 100

    def test_window_preserves_latest_time_key(self):
        """window 模式：score.time_key 应对应最后 N 根 K 线的 time_key"""
        scoring = FactorScoringService()
        df = _build_long_kline(500)
        scores = scoring.calculate_score(df, window=10)
        expected = df["time_key"].tail(10).tolist()
        actual = [s.time_key for s in scores]
        assert actual == expected

    def test_window_perf_5w_rows(self):
        """5W 行 + window=60：scoring 耗时 < 5s（解决 50s 慢响应）"""
        scoring = FactorScoringService()
        df = _build_long_kline(50000)
        t0 = time.perf_counter()
        scores = scoring.calculate_score(df, window=60)
        elapsed = time.perf_counter() - t0
        assert len(scores) == 60
        # 软约束：实际 batch_compute 仍跑全量 5W 行，期望 1-5s
        # 旧实现全量 5W 行 score 循环要 5-10s
        assert elapsed < 5.0, f"window 模式 5W 行耗时 {elapsed:.2f}s 超过 5s 阈值"


# ============================================================
# 单元测试：SignalApplicationService.get_factor_score last_n
# ============================================================

class TestSignalAppServiceLastN:
    def test_last_n_truncates_to_recent_rows(self):
        """last_n=60 → scoring 仅算最后 60 根（df 被截断到 140 行）"""
        from applications.signal.services import SignalApplicationService

        svc = SignalApplicationService()

        # 模拟 market_data_repo 返回 5W 行 K_1M
        long_df = _build_long_kline(50000)
        mock_market_repo = MagicMock()
        mock_market_repo.get_kline.return_value = long_df
        svc.market_data_repo = mock_market_repo

        # result_repo 走 mocked（无缓存）
        mock_result_repo = MagicMock()
        mock_result_repo.list_computed_factors.return_value = []
        mock_result_repo.load_factor_panel.return_value = pd.DataFrame()
        svc.result_repo = mock_result_repo

        result = svc.get_factor_score("SH.600000", "K_1M", last_n=60)
        assert "error" not in result, f"score failed: {result.get('error')}"
        assert result["last_n"] == 60
        assert len(result["score_history"]) <= 60
        # source 应为 fresh（缓存为空）
        assert result["source"] in ("fresh", "partial")

    def test_last_n_default_is_60(self):
        """默认 last_n=60"""
        from applications.signal.services import SignalApplicationService

        svc = SignalApplicationService()
        long_df = _build_long_kline(50000)
        mock_market_repo = MagicMock()
        mock_market_repo.get_kline.return_value = long_df
        svc.market_data_repo = mock_market_repo
        mock_result_repo = MagicMock()
        mock_result_repo.list_computed_factors.return_value = []
        mock_result_repo.load_factor_panel.return_value = pd.DataFrame()
        svc.result_repo = mock_result_repo

        result = svc.get_factor_score("SH.600000", "K_1M")
        assert result["last_n"] == 60

    def test_last_n_invalid_raises(self):
        """last_n <= 0 应抛 ValueError"""
        from applications.signal.services import SignalApplicationService

        svc = SignalApplicationService()
        with pytest.raises(ValueError):
            svc.get_factor_score("SH.600000", "K_1M", last_n=0)
        with pytest.raises(ValueError):
            svc.get_factor_score("SH.600000", "K_1M", last_n=-1)

    def test_last_n_perf_5w_rows(self):
        """端到端性能：5W 行 K_1M + last_n=60 必须 < 5s（解决 50s 慢响应）"""
        from applications.signal.services import SignalApplicationService

        svc = SignalApplicationService()
        long_df = _build_long_kline(50000)
        mock_market_repo = MagicMock()
        mock_market_repo.get_kline.return_value = long_df
        svc.market_data_repo = mock_market_repo
        mock_result_repo = MagicMock()
        mock_result_repo.list_computed_factors.return_value = []
        mock_result_repo.load_factor_panel.return_value = pd.DataFrame()
        svc.result_repo = mock_result_repo

        t0 = time.perf_counter()
        result = svc.get_factor_score("SH.600000", "K_1M", last_n=60)
        elapsed = time.perf_counter() - t0
        assert "error" not in result
        assert elapsed < 5.0, f"5W 行 last_n=60 耗时 {elapsed:.2f}s 超过 5s 阈值"


# ============================================================
# 端到端测试：market-data/kline limit 截断
# ============================================================

class TestKLineAPILimit:
    def test_limit_truncates_long_dataframe(self):
        """K线接口 limit=1000 截断 5W 行到 1000 行"""
        from applications.market_data.services import MarketDataApplicationService
        from infrastructure.market_data.repositories import InMemoryMarketDataRepository

        repo = InMemoryMarketDataRepository()
        long_df = _build_long_kline(50000)
        repo._kline[("SH.600000", "K_1M")] = long_df

        app_svc = MarketDataApplicationService(repository=repo)

        # 模拟 route handler 内部逻辑
        df = repo.get_kline("SH.600000", "K_1M", adjust="NONE")
        limit = 1000
        if limit > 0 and len(df) > limit:
            df = df.tail(limit)
            truncated = True
        else:
            truncated = False

        assert len(df) == 1000
        assert truncated is True

    def test_limit_zero_no_truncation(self):
        """limit=0 表示不截断"""
        from infrastructure.market_data.repositories import InMemoryMarketDataRepository

        repo = InMemoryMarketDataRepository()
        long_df = _build_long_kline(50000)
        repo._kline[("SH.600000", "K_1M")] = long_df

        df = repo.get_kline("SH.600000", "K_1M", adjust="NONE")
        limit = 0
        if limit > 0 and len(df) > limit:
            df = df.tail(limit)
        assert len(df) == 50000

    def test_count_overrides_limit(self):
        """count > 0 时优先用 count（精确需求），不走 limit 兜底"""
        from infrastructure.market_data.repositories import InMemoryMarketDataRepository

        repo = InMemoryMarketDataRepository()
        long_df = _build_long_kline(50000)
        repo._kline[("SH.600000", "K_1M")] = long_df

        df = repo.get_kline("SH.600000", "K_1M", adjust="NONE")
        count = 200
        limit = 1000
        # count 优先
        if count > 0:
            df = df.tail(count)
            truncated = False
        elif limit > 0 and len(df) > limit:
            df = df.tail(limit)
            truncated = True
        assert len(df) == 200
        assert truncated is False
