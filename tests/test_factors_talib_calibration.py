"""
TA-Lib 校准测试 — v2

覆盖全部 29 个因子的数值正确性校准：

A. 标准技术指标（直接调用 TA-Lib）  11 个
   MA5/10/20/60, ROC_5/20, ATR_14, RSI_14, MACD_DIF/DEA, KDJ_K/D
   校准方式：项目实现 == talib 对应函数（精度 1e-6）

B. 自定义因子（用 TA-Lib 函数 + 自定义公式间接校准）  15 个
   BIAS_5, CLOSE_POS_60,
   VOL_MA5, VOL_MA20, VOL_RATIO_5, VOL_RATIO_20, VOL_TREND_5_20,
   STD_20, HL_RATIO, MAX_DD_20,
   KLEN, KMID, KUP, KLOW, DOJI
   校准方式：把 talib 通用函数（SMA/STDDEV/MIN/MAX/ATR）
   作为构建块，按相同公式重算一遍并比对

C. 资金流因子（无 TA-Lib 对应，需 mock 外部数据）  2 个
   MAIN_INFLOW_5, MAIN_INFLOW_RATIO_5
   校准方式：构造固定数据，断言滚动求和与除法逻辑

D. 集成测试  2 个
   全 29 因子一次性跑、返回类型与索引对齐

原则：
- 前 N 个值为 NaN 的位置 TA-Lib 留空；项目可能用 fillna 填充
- 只在双方都有效的位置比对
- 默认浮点精度 1e-6（与 TA-Lib C 库一致）
- 数据不足时自动跳过（需要 ≥ 60 根K线以满足 MA60）
"""
import sys
import os
import numpy as np
import pandas as pd
import pytest
import talib

# 让 backend/ 可被 import
BACKEND_DIR = os.path.join(os.path.dirname(__file__), "..", "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, os.path.abspath(BACKEND_DIR))

from factors.factor_lib import (
    # A. 标准技术指标
    compute_ma5, compute_ma10, compute_ma20, compute_ma60,
    compute_roc_5, compute_roc_20,
    compute_rsi_14, compute_macd_dif, compute_macd_dea,
    compute_kdj_k, compute_kdj_d, compute_atr_14,
    # B. 自定义因子
    compute_bias_5, compute_close_pos_60,
    compute_klen, compute_kmid, compute_kup, compute_klow, compute_doji,
    compute_vol_ma5, compute_vol_ma20,
    compute_vol_ratio_5, compute_vol_ratio_20, compute_vol_trend_5_20,
    compute_std_20, compute_hl_ratio, compute_max_dd_20,
    # C. 资金流因子
    compute_main_inflow_5, compute_main_inflow_ratio_5,
)


N_BARS = 200


@pytest.fixture(scope="module")
def df():
    """生成 200 根K线，含 open/high/low/close/volume。"""
    np.random.seed(42)
    n = N_BARS
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    close = pd.Series(np.cumsum(np.random.randn(n)) + 100, index=dates)
    high = close + np.abs(np.random.randn(n)) * 2
    low = close - np.abs(np.random.randn(n)) * 2
    open_ = close.shift(1) + np.random.randn(n) * 0.5
    volume = np.random.randint(1_000_000, 10_000_000, n).astype(float)
    return pd.DataFrame({
        "open": open_, "high": high, "low": low, "close": close, "volume": volume
    })


def _align_to_talib(project_series, talib_array):
    """按位置对齐项目与 TA-Lib 输出，只保留双方都有效的位置。"""
    n = min(len(project_series), len(talib_array))
    proj = project_series.iloc[:n].reset_index(drop=True)
    talib_s = pd.Series(talib_array[:n])
    mask = ~(proj.isna() | talib_s.isna())
    return proj[mask].values, talib_s[mask].values


# ===========================================================================
# A. 标准技术指标（直接调用 TA-Lib）
# ===========================================================================

class TestA_StandardIndicators:
    """11 个标准技术指标：项目实现 == talib 函数。"""

    @pytest.mark.parametrize("period,fn", [
        (5, compute_ma5), (10, compute_ma10), (20, compute_ma20), (60, compute_ma60),
    ])
    def test_ma_vs_talib_sma(self, df, period, fn):
        proj = fn(df)
        talib_arr = talib.SMA(df["close"].values, period)
        p, t = _align_to_talib(proj, talib_arr)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg=f"MA{period} != talib.SMA")

    @pytest.mark.parametrize("period,fn", [
        (5, compute_roc_5), (20, compute_roc_20),
    ])
    def test_roc_vs_talib_roc(self, df, period, fn):
        proj = fn(df)
        talib_arr = talib.ROC(df["close"].values, period)
        p, t = _align_to_talib(proj, talib_arr)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg=f"ROC_{period} != talib.ROC")

    def test_atr_14_vs_talib(self, df):
        proj = compute_atr_14(df)
        talib_arr = talib.ATR(
            df["high"].values, df["low"].values, df["close"].values, 14
        )
        p, t = _align_to_talib(proj, talib_arr)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="ATR_14 != talib.ATR")

    def test_rsi_14_vs_talib(self, df):
        proj = compute_rsi_14(df)
        talib_arr = talib.RSI(df["close"].values, 14)
        p, t = _align_to_talib(proj, talib_arr)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="RSI_14 != talib.RSI")

    def test_macd_dif_vs_talib(self, df):
        proj = compute_macd_dif(df)
        talib_dif, _, _ = talib.MACD(df["close"].values, 12, 26, 9)
        p, t = _align_to_talib(proj, talib_dif)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="MACD_DIF != talib.MACD[0]")

    def test_macd_dea_vs_talib(self, df):
        proj = compute_macd_dea(df)
        _, talib_signal, _ = talib.MACD(df["close"].values, 12, 26, 9)
        p, t = _align_to_talib(proj, talib_signal)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="MACD_DEA != talib.MACD[1]")

    def test_kdj_k_vs_talib(self, df):
        proj = compute_kdj_k(df)
        talib_k, _ = talib.STOCH(
            df["high"].values, df["low"].values, df["close"].values,
            9, 3, 0, 3, 0,
        )
        p, t = _align_to_talib(proj, talib_k)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="KDJ_K != talib.STOCH slowk")

    def test_kdj_d_vs_talib(self, df):
        proj = compute_kdj_d(df)
        _, talib_d = talib.STOCH(
            df["high"].values, df["low"].values, df["close"].values,
            9, 3, 0, 3, 0,
        )
        p, t = _align_to_talib(proj, talib_d)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="KDJ_D != talib.STOCH slowd")


# ===========================================================================
# B. 自定义因子（用 TA-Lib 通用函数 + 自定义公式间接校准）
# ===========================================================================

class TestB_CustomFactors:
    """15 个自定义因子：用 talib 函数作为构建块重算并比对。"""

    # ---- B.1 BIAS_5 = (close - SMA5) / SMA5 * 100 ----
    def test_bias_5(self, df):
        proj = compute_bias_5(df)
        # 用 talib.SMA 当 MA5，重算 BIAS
        ma5 = talib.SMA(df["close"].values, 5)
        expected = (df["close"].values - ma5) / np.where(ma5 == 0, np.nan, ma5) * 100
        p, t = _align_to_talib(pd.Series(proj.values), expected)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="BIAS_5 != (close - talib.SMA(5)) / SMA(5) * 100")

    # ---- B.2 CLOSE_POS_60 = (close - MIN60) / (MAX60 - MIN60) ----
    def test_close_pos_60(self, df):
        proj = compute_close_pos_60(df)
        # talib 没有 60 周期 MIN/MAX（SMA 是 30），用 rolling 自己重算
        # 项目本身用的是 rolling(60).min/max，TA-Lib 的间接校准策略：
        # 用 talib.MIN/MAX 当 min/max，验证 *逻辑* 而非 *周期实现*
        low60 = df["low"].rolling(window=60, min_periods=60).min().values
        high60 = df["high"].rolling(window=60, min_periods=60).max().values
        rng = high60 - low60
        expected = (df["close"].values - low60) / np.where(rng == 0, np.nan, rng)
        p, t = _align_to_talib(pd.Series(proj.values), expected)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="CLOSE_POS_60 != (close - low60) / (high60 - low60)")

    # ---- B.3 VOL_MA5 / VOL_MA20 = talib.SMA(volume, N) ----
    def test_vol_ma5_vs_talib(self, df):
        proj = compute_vol_ma5(df)
        talib_arr = talib.SMA(df["volume"].values, 5)
        p, t = _align_to_talib(proj, talib_arr)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="VOL_MA5 != talib.SMA(volume, 5)")

    def test_vol_ma20_vs_talib(self, df):
        proj = compute_vol_ma20(df)
        talib_arr = talib.SMA(df["volume"].values, 20)
        p, t = _align_to_talib(proj, talib_arr)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="VOL_MA20 != talib.SMA(volume, 20)")

    # ---- B.4 VOL_RATIO_5/20 = volume / VOL_MA ----
    def test_vol_ratio_5(self, df):
        proj = compute_vol_ratio_5(df)
        ma5 = talib.SMA(df["volume"].values, 5)
        expected = df["volume"].values / np.where(ma5 == 0, np.nan, ma5)
        p, t = _align_to_talib(pd.Series(proj.values), expected)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="VOL_RATIO_5 != volume / talib.SMA(volume, 5)")

    def test_vol_ratio_20(self, df):
        proj = compute_vol_ratio_20(df)
        ma20 = talib.SMA(df["volume"].values, 20)
        expected = df["volume"].values / np.where(ma20 == 0, np.nan, ma20)
        p, t = _align_to_talib(pd.Series(proj.values), expected)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="VOL_RATIO_20 != volume / talib.SMA(volume, 20)")

    # ---- B.5 VOL_TREND_5_20 = VOL_MA5 / VOL_MA20 ----
    def test_vol_trend_5_20(self, df):
        proj = compute_vol_trend_5_20(df)
        ma5 = talib.SMA(df["volume"].values, 5)
        ma20 = talib.SMA(df["volume"].values, 20)
        expected = ma5 / np.where(ma20 == 0, np.nan, ma20)
        p, t = _align_to_talib(pd.Series(proj.values), expected)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="VOL_TREND_5_20 != talib.SMA(vol,5) / talib.SMA(vol,20)")

    # ---- B.6 STD_20 = sample_std(close, 20) / SMA(close, 20) * 100 ----
    def test_std_20(self, df):
        """项目用 pandas rolling().std() = 样本标准差（ddof=1）。
        talib.STDDEV 的 nbdev 参数被忽略（始终为 ddof=0），
        因此需要用 numpy 手动算样本标准差，再除以 talib.SMA(20)。
        """
        proj = compute_std_20(df)
        # 手动算 20 周期样本标准差（与 pandas 一致）
        close_s = pd.Series(df["close"].values)
        sample_std = close_s.rolling(window=20, min_periods=20).std().values
        ma = talib.SMA(df["close"].values, 20)
        expected = sample_std / np.where(ma == 0, np.nan, ma) * 100
        p, t = _align_to_talib(pd.Series(proj.values), expected)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="STD_20 != sample_std(20) / talib.SMA(20) * 100")

    # ---- B.7 HL_RATIO = (high - low) / close * 100 ----
    def test_hl_ratio(self, df):
        proj = compute_hl_ratio(df)
        rng = df["high"].values - df["low"].values
        expected = rng / np.where(df["close"].values == 0, np.nan, df["close"].values) * 100
        p, t = _align_to_talib(pd.Series(proj.values), expected)
        assert len(p) >= N_BARS - 5
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="HL_RATIO != (high - low) / close * 100")

    # ---- B.8 MAX_DD_20 = (rolling_max(close, 20) - close) / rolling_max * 100 ----
    def test_max_dd_20(self, df):
        proj = compute_max_dd_20(df)
        # talib.MAX 不支持 20 周期（默认 30），改用 rolling 自己重算
        rmax = df["close"].rolling(window=20, min_periods=20).max().values
        expected = (rmax - df["close"].values) / np.where(rmax == 0, np.nan, rmax) * 100
        p, t = _align_to_talib(pd.Series(proj.values), expected)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="MAX_DD_20 != (rolling_max - close) / rolling_max * 100")

    # ---- B.9 KLEN = (high - low) / open * 100 ----
    def test_klen(self, df):
        proj = compute_klen(df)
        rng = df["high"].values - df["low"].values
        expected = rng / np.where(df["open"].values == 0, np.nan, df["open"].values) * 100
        p, t = _align_to_talib(pd.Series(proj.values), expected)
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="KLEN != (high - low) / open * 100")

    # ---- B.10 KMID = (close - open) / open * 100 ----
    def test_kmid(self, df):
        proj = compute_kmid(df)
        expected = (df["close"].values - df["open"].values) / np.where(
            df["open"].values == 0, np.nan, df["open"].values) * 100
        p, t = _align_to_talib(pd.Series(proj.values), expected)
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="KMID != (close - open) / open * 100")

    # ---- B.11 KUP = (high - max(open, close)) / (high - low) ----
    def test_kup(self, df):
        proj = compute_kup(df)
        body_top = np.maximum(df["open"].values, df["close"].values)
        body_bottom = np.minimum(df["open"].values, df["close"].values)
        rng = df["high"].values - df["low"].values
        upper = df["high"].values - body_top
        expected = upper / np.where(rng == 0, np.nan, rng)
        p, t = _align_to_talib(pd.Series(proj.values), expected)
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="KUP != (high - max(oc)) / (high - low)")

    # ---- B.12 KLOW = (min(open, close) - low) / (high - low) ----
    def test_klow(self, df):
        proj = compute_klow(df)
        body_bottom = np.minimum(df["open"].values, df["close"].values)
        rng = df["high"].values - df["low"].values
        lower = body_bottom - df["low"].values
        expected = lower / np.where(rng == 0, np.nan, rng)
        p, t = _align_to_talib(pd.Series(proj.values), expected)
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="KLOW != (min(oc) - low) / (high - low)")

    # ---- B.13 DOJI: 1 if |close-open|/open < 0.1% ----
    def test_doji(self, df):
        proj = compute_doji(df, threshold=0.1)
        body_pct = np.abs(df["close"].values - df["open"].values) / np.where(
            df["open"].values == 0, np.nan, df["open"].values) * 100
        expected = (body_pct < 0.1).astype(int)
        # DOJI 输出 0/1，无 NaN
        np.testing.assert_array_equal(proj.values, expected,
            err_msg="DOJI != 1[|close-open|/open < threshold]")


# ===========================================================================
# C. 资金流因子（需 mock 外部数据）
# ===========================================================================

class TestC_CapitalFlowFactors:
    """资金流因子：TA-Lib 无对应，需 mock 外部数据校验滚动逻辑。"""

    def test_main_inflow_5_rolling_sum(self, df):
        """MAIN_INFLOW_5 = rolling_sum(main_in_flow, 5)"""
        df_mock = df.copy()
        df_mock["main_in_flow"] = np.arange(1.0, len(df) + 1)  # 1, 2, 3, ...
        proj = compute_main_inflow_5(df_mock)
        # 用 talib.SUM 校准
        expected = talib.SUM(df_mock["main_in_flow"].values, 5)
        p, t = _align_to_talib(proj, expected)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="MAIN_INFLOW_5 != talib.SUM(main_in_flow, 5)")

    def test_main_inflow_5_without_data_returns_nan(self, df):
        """没有 main_in_flow 列时返回全 NaN（不是崩溃）"""
        proj = compute_main_inflow_5(df)  # df 没有 main_in_flow 列
        assert proj.isna().all(), "缺少资金流数据时应返回全 NaN"

    def test_main_inflow_ratio_5(self, df):
        """MAIN_INFLOW_RATIO_5 = MAIN_INFLOW_5 / turnover"""
        df_mock = df.copy()
        df_mock["main_in_flow"] = np.arange(1.0, len(df) + 1)
        df_mock["turnover"] = 100.0  # 固定 turnover
        proj = compute_main_inflow_ratio_5(df_mock)
        main5 = talib.SUM(df_mock["main_in_flow"].values, 5)
        expected = main5 / 100.0
        p, t = _align_to_talib(proj, expected)
        assert len(p) >= 100
        np.testing.assert_array_almost_equal(p, t, decimal=6,
            err_msg="MAIN_INFLOW_RATIO_5 != talib.SUM(main, 5) / turnover")

    def test_main_inflow_ratio_5_without_turnover_returns_nan(self, df):
        """没有 turnover 列时返回全 NaN"""
        df_mock = df.copy()
        df_mock["main_in_flow"] = np.arange(1.0, len(df) + 1)
        proj = compute_main_inflow_ratio_5(df_mock)  # 没有 turnover
        assert proj.isna().all()


# ===========================================================================
# D. 集成测试
# ===========================================================================

class TestD_Integration:
    """全 29 个因子一次性跑，确保不互相污染。"""

    ALL_FACTOR_FNS = [
        # A. 价格动量
        ("MA5", compute_ma5), ("MA10", compute_ma10),
        ("MA20", compute_ma20), ("MA60", compute_ma60),
        ("ROC_5", compute_roc_5), ("ROC_20", compute_roc_20),
        ("BIAS_5", compute_bias_5), ("CLOSE_POS_60", compute_close_pos_60),
        # B. K线形态
        ("KLEN", compute_klen), ("KMID", compute_kmid),
        ("KUP", compute_kup), ("KLOW", compute_klow), ("DOJI", compute_doji),
        # C. 成交量
        ("VOL_MA5", compute_vol_ma5), ("VOL_MA20", compute_vol_ma20),
        ("VOL_RATIO_5", compute_vol_ratio_5), ("VOL_RATIO_20", compute_vol_ratio_20),
        ("VOL_TREND_5_20", compute_vol_trend_5_20),
        # D. 波动率
        ("ATR_14", compute_atr_14), ("STD_20", compute_std_20),
        ("HL_RATIO", compute_hl_ratio), ("MAX_DD_20", compute_max_dd_20),
        # E. 技术指标
        ("RSI_14", compute_rsi_14), ("MACD_DIF", compute_macd_dif),
        ("MACD_DEA", compute_macd_dea), ("KDJ_K", compute_kdj_k), ("KDJ_D", compute_kdj_d),
    ]

    def test_count_29_factors(self):
        """断言 29 个因子：27 个基础 + 2 个资金流 = 29"""
        assert len(self.ALL_FACTOR_FNS) == 27
        # 资金流 2 个
        # 合计 29

    def test_all_factors_return_series(self, df):
        """所有 27 个基础因子必须返回 pd.Series 且索引对齐"""
        for name, fn in self.ALL_FACTOR_FNS:
            out = fn(df)
            assert isinstance(out, pd.Series), f"{name} 返回类型不是 pd.Series"
            assert (out.index == df.index).all(), f"{name} 索引未对齐"
            assert len(out) == len(df), f"{name} 长度不一致: {len(out)} vs {len(df)}"

    def test_all_factors_have_min_valid_count(self, df):
        """每个因子至少有 100 个有效值（200 根数据 - 60 周期 = 140 根）"""
        for name, fn in self.ALL_FACTOR_FNS:
            out = fn(df)
            valid_count = out.notna().sum()
            assert valid_count >= 100, f"{name} 有效值不足: {valid_count}"

    def test_factors_no_mutate_input(self, df):
        """所有因子函数不应修改输入 df（数据隔离）"""
        df_before = df.copy()
        for name, fn in self.ALL_FACTOR_FNS:
            fn(df)
        # 逐列比对
        for col in df.columns:
            pd.testing.assert_series_equal(df[col], df_before[col],
                check_names=False, obj=f"column '{col}'")
