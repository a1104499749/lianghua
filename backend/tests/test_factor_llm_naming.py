"""
LLM 因子命名测试（Phase 7）

验证 FactorApplicationService.name_factor() 的三种场景：
1. LLM 不可用 → 回退到原因子名
2. LLM 可用 → 返回 LLM 生成名称
3. LLM 调用异常 → 优雅回退

不依赖真实 Ollama 服务，使用 FakeLLMNamer 模拟。
"""
from __future__ import annotations

import os
import sys

import pandas as pd
import pytest

# 测试入口把 backend/ 加进 sys.path
_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from applications.factor.services import FactorApplicationService


# ────────── Fake LLM 命名器 ──────────


class FakeAvailableLLMNamer:
    """模拟可用 LLM（总是返回固定名称）"""

    def is_available(self) -> bool:
        return True

    def name_factor(self, factor_formula: str, factor_values: str = "") -> str:
        return "动量加速因子"


class FakeUnavailableLLMNamer:
    """模拟不可用 LLM"""

    def is_available(self) -> bool:
        return False

    def name_factor(self, factor_formula: str, factor_values: str = "") -> str:
        raise RuntimeError("should not be called when unavailable")


class FakeErrorLLMNamer:
    """模拟调用即抛异常的 LLM"""

    def is_available(self) -> bool:
        return True

    def name_factor(self, factor_formula: str, factor_values: str = "") -> str:
        raise ConnectionError("ollama service down")


class FakeEmptyLLMNamer:
    """模拟返回空字符串的 LLM"""

    def is_available(self) -> bool:
        return True

    def name_factor(self, factor_formula: str, factor_values: str = "") -> str:
        return ""


# ────────── Fixtures ──────────


@pytest.fixture
def sample_kline_df() -> pd.DataFrame:
    """构造 30 行 K 线用于因子取值示例"""
    import numpy as np
    rng = np.random.default_rng(42)
    n = 30
    close = 100 + np.cumsum(rng.normal(0, 1, n))
    return pd.DataFrame({
        "time_key": pd.date_range("2024-01-01", periods=n, freq="D").astype(str),
        "open": close - rng.uniform(0, 1, n),
        "high": close + rng.uniform(0, 2, n),
        "low": close - rng.uniform(0, 2, n),
        "close": close,
        "volume": rng.integers(1000, 10000, n).astype(float),
        "amount": rng.uniform(1e6, 1e7, n),
        "turnover_rate": rng.uniform(0.5, 5.0, n),
    })


# ────────── 测试 ──────────


class TestFactorApplicationServiceNoLLM:
    """未注入 LLM 命名器"""

    def test_name_factor_without_llm_returns_fallback(self):
        svc = FactorApplicationService()  # 不注入 llm_namer
        result = svc.name_factor("rsi_14")
        assert result["factor"] == "rsi_14"
        assert result["name"] == "rsi_14"
        assert result["llm_available"] is False
        assert result["source"] == "fallback"


class TestFactorApplicationServiceLLMUnavailable:
    """LLM 不可用场景"""

    def test_name_factor_unavailable_llm_returns_fallback(self):
        svc = FactorApplicationService(llm_namer=FakeUnavailableLLMNamer())
        result = svc.name_factor("macd_signal")
        assert result["factor"] == "macd_signal"
        assert result["name"] == "macd_signal"
        assert result["llm_available"] is False
        assert result["source"] == "fallback"


class TestFactorApplicationServiceLLMAvailable:
    """LLM 可用场景"""

    def test_name_factor_returns_llm_name(self, sample_kline_df):
        svc = FactorApplicationService(llm_namer=FakeAvailableLLMNamer())
        result = svc.name_factor("momentum_5", df=sample_kline_df)
        assert result["factor"] == "momentum_5"
        assert result["name"] == "动量加速因子"
        assert result["llm_available"] is True
        assert result["source"] == "llm"

    def test_name_factor_without_df_still_works(self):
        """不传 K 线也能命名（values_str 为空）"""
        svc = FactorApplicationService(llm_namer=FakeAvailableLLMNamer())
        result = svc.name_factor("rsi_14", df=None)
        assert result["name"] == "动量加速因子"
        assert result["source"] == "llm"


class TestFactorApplicationServiceLLMError:
    """LLM 调用异常场景"""

    def test_name_factor_error_returns_fallback(self, sample_kline_df):
        svc = FactorApplicationService(llm_namer=FakeErrorLLMNamer())
        result = svc.name_factor("atr_14", df=sample_kline_df)
        assert result["factor"] == "atr_14"
        assert result["name"] == "atr_14"  # 回退
        assert result["llm_available"] is True
        assert result["source"] == "fallback"


class TestFactorApplicationServiceLLMEmpty:
    """LLM 返回空字符串场景"""

    def test_name_factor_empty_returns_fallback(self):
        svc = FactorApplicationService(llm_namer=FakeEmptyLLMNamer())
        result = svc.name_factor("boll_position")
        assert result["factor"] == "boll_position"
        assert result["name"] == "boll_position"
        assert result["source"] == "fallback"


class TestFactorApplicationServiceValidation:
    """参数校验"""

    def test_name_factor_unknown_raises_keyerror(self):
        svc = FactorApplicationService()
        with pytest.raises(KeyError, match="unknown factor"):
            svc.name_factor("non_existent_factor")


class TestFactorApplicationServiceProtocolCompliance:
    """LLMClient（真实实现）符合 LLMNamerProtocol"""

    def test_real_llm_client_satisfies_protocol(self):
        """shared.infrastructure.llm.LLMClient 应满足 LLMNamerProtocol"""
        from shared.infrastructure.llm import LLMClient
        from applications.factor.services import LLMNamerProtocol

        client = LLMClient()
        # Protocol 是结构性子类型，运行时不强制检查
        # 这里只验证方法存在
        assert hasattr(client, "is_available")
        assert hasattr(client, "name_factor")
        assert callable(client.is_available)
        assert callable(client.name_factor)
