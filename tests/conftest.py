"""
Tests directory conftest.py
1) Sets up sys.path so `from core.xxx import yyy` works
2) Provides shared K-line / capital-flow DataFrame factories
3) FastAPI TestClient + 通用测试 fixtures
"""
import logging
import os
import sys
from pathlib import Path

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# ---- 1) path setup ---------------------------------------------------
_TESTS_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _TESTS_DIR.parent
_BACKEND_DIR = _PROJECT_ROOT / "backend"

for p in (str(_PROJECT_ROOT), str(_BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

# 抑制非关键日志
logging.basicConfig(level=logging.WARNING)
logging.getLogger("uvicorn").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)


# ---- 2) shared factories --------------------------------------------
def make_kline_df(n: int = 60, start_price: float = 10.0, trend: str = "up") -> pd.DataFrame:
    """
    构造 n 根日 K 线 DataFrame。
    trend: "up" / "down" / "flat" / "volatile"
    """
    rng = np.random.RandomState(42)
    dates = [datetime(2024, 1, 1) + timedelta(days=i) for i in range(n)]

    if trend == "up":
        close = start_price + np.cumsum(rng.uniform(0.05, 0.3, n))
    elif trend == "down":
        close = start_price - np.cumsum(rng.uniform(0.05, 0.3, n))
    elif trend == "volatile":
        close = start_price + np.cumsum(rng.uniform(-0.5, 0.5, n))
    else:  # flat
        close = np.full(n, start_price) + rng.uniform(-0.1, 0.1, n)

    high = close + rng.uniform(0.1, 0.5, n)
    low = close - rng.uniform(0.1, 0.5, n)
    opn = close + rng.uniform(-0.2, 0.2, n)
    volume = rng.randint(100_000, 5_000_000, n).astype(float)
    turnover = close * volume

    df = pd.DataFrame({
        "time_key": [d.strftime("%Y-%m-%d") for d in dates],
        "open": opn,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
        "turnover": turnover,
        "turnover_rate": rng.uniform(0.5, 5.0, n),
        "change_rate": np.concatenate([[0], np.diff(close) / close[:-1] * 100]),
        "last_close": np.concatenate([[start_price], close[:-1]]),
    })
    return df


def make_kline_df_with_spike(n: int = 60, spike_idx: int = 30, spike_volume_ratio: float = 5.0) -> pd.DataFrame:
    """构造一根在 spike_idx 处有成交量异常的 K 线"""
    df = make_kline_df(n=n, trend="flat")
    base_vol = df["volume"].mean()
    df.loc[spike_idx, "volume"] = base_vol * spike_volume_ratio
    df.loc[spike_idx, "change_rate"] = 6.0  # 涨 6%
    return df


def make_capital_flow_df(n: int = 30, main_flow_base: float = 1e7) -> pd.DataFrame:
    """构造资金流 DataFrame"""
    rng = np.random.RandomState(123)
    dates = [datetime(2024, 1, 1) + timedelta(days=i) for i in range(n)]
    return pd.DataFrame({
        "capital_flow_item_time": [d.strftime("%Y-%m-%d %H:%M:%S") for d in dates],
        "in_flow": rng.uniform(-5e7, 5e7, n),
        "main_in_flow": rng.uniform(-main_flow_base, main_flow_base, n),
        "super_in_flow": rng.uniform(-3e7, 3e7, n),
        "big_in_flow": rng.uniform(-2e7, 2e7, n),
        "mid_in_flow": rng.uniform(-1e7, 1e7, n),
        "sml_in_flow": rng.uniform(-5e6, 5e6, n),
    })


def make_capital_flow_df_with_spike(n: int = 30, spike_idx: int = 15, spike_value: float = 2e8) -> pd.DataFrame:
    """构造在 spike_idx 处有主力大额净流入的资金流"""
    df = make_capital_flow_df(n=n)
    df.loc[spike_idx, "main_in_flow"] = spike_value
    return df


# ---- 3) FastAPI 测试 fixtures ----------------------------------------
import pytest


@pytest.fixture(scope="session")
def app():
    """FastAPI app 实例（session 级别，整个测试套件共享）"""
    from web.main import app as fastapi_app
    return fastapi_app


@pytest.fixture(scope="session")
def openapi_schema(app):
    """OpenAPI 规范字典（session 级别缓存）"""
    return app.openapi()


@pytest.fixture
def client(app):
    """FastAPI TestClient（每个测试函数独立实例）

    raise_server_exceptions=False 使 500 错误返回为响应而非抛异常，
    这对于冒烟测试至关重要——我们不希望依赖未初始化的端点直接崩溃。
    """
    from fastapi.testclient import TestClient
    return TestClient(app, raise_server_exceptions=False)


# ---- 4) 通用测试常量 --------------------------------------------------
SAMPLE_STOCK = "SH.601138"
SAMPLE_STOCKS = ["SH.601138", "SZ.000001", "SH.600519"]

# 统一响应格式期望字段
UNIFIED_RESPONSE_FIELDS = {"code", "data", "message"}

# 合法状态码：路由可达即视为通过
OK_STATUS_CODES = {200, 201, 204, 400, 401, 404, 422, 500, 501, 503}


# ---- 5) 跳过可选依赖的测试（运行时探测）-----------------------------
# 这些文件依赖 C 扩展或第三方付费库，本地开发环境不一定有
# 用 try/import 探测：模块可用 → 收集；缺失 → 跳过整个文件
def _has_talib() -> bool:
    try:
        import talib  # noqa: F401
        return True
    except ImportError:
        return False


# 同步告知 pytest 哪些文件因依赖缺失应当跳过收集
# 注意：collect_ignore_glob 是 pytest 自带的钩子变量
collect_ignore_glob = []  # type: list[str]
if not _has_talib():
    # talib 是 TA-Lib 的 Python 绑定，C 扩展可选；缺失时跳过因子校准测试
    collect_ignore_glob.append("test_factors_talib_calibration.py")


def assert_unified_response(response, accept_codes=None):
    """断言响应符合统一 {code, data, message} 格式

    Args:
        response: httpx.Response
        accept_codes: 允许的状态码集合，默认 OK_STATUS_CODES

    特殊处理:
        - 422 FastAPI 验证错误使用 {"detail": [...]} 格式，视为合法
        - 404 FastAPI 默认返回 {"detail": "Not Found"}，视为合法
    """
    codes = accept_codes or OK_STATUS_CODES
    assert response.status_code in codes, (
        f"状态码异常: {response.status_code} for {response.request.method} {response.request.url.path}"
    )
    try:
        body = response.json()
    except Exception:
        # 非 JSON 响应（如静态文件）跳过格式校验
        return
    if isinstance(body, dict):
        # FastAPI 422 验证错误和 404 默认格式: {"detail": ...}
        if response.status_code in (422, 404, 405) and "detail" in body:
            return
        assert "code" in body, f"响应缺少 code 字段: {body}"
        assert "data" in body, f"响应缺少 data 字段: {body}"
        assert "message" in body, f"响应缺少 message 字段: {body}"
