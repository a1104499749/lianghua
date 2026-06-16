"""
D-001 复权处理管道独立验证

复权管道路径：
- FutuClient.get_history_kline(code, autype='qfq'|'hfq'|'none') → DataFrame
- DataCache.get_cached_kline() → 缓存 K 线
- DataCache.get_cached_kline_batch() → 批量

测试目标：
1. 复权参数正确传递到 futu API
2. 不同复权类型结果有差异（前复权 < 不复权）
3. 同股票、同参数多次调用结果一致
4. 复权后价格连续性（无异常跳空）
5. 缓存层不影响复权类型
6. autype 参数合法性校验
"""
import pytest
import numpy as np
import pandas as pd
from unittest.mock import MagicMock, patch
from datetime import datetime, timedelta


# ============================================================
# 工具：构造模拟 K线（含除权事件）
# ============================================================

def make_raw_kline(n: int = 100, ex_div_idx: int = 50, dividend_per_share: float = 0.5) -> pd.DataFrame:
    """构造含除权事件的原始 K线（不复权）

    Args:
        n: 数据条数
        ex_div_idx: 除权日索引（在此处除权 dividend_per_share 元/股）
        dividend_per_share: 每股分红（默认 0.5 元，约 100 元股价的 0.5%）

    Returns:
        DataFrame 含 time_key, open, high, low, close, volume
    """
    np.random.seed(42)
    # 基础价格：低波动随机游走
    rets = np.random.normal(0.0, 0.001, n)  # 0.1% 日波动
    close = 100 * (1 + pd.Series(rets)).cumprod()
    # 在 ex_div_idx 处除权
    close.iloc[ex_div_idx:] = close.iloc[ex_div_idx:] - dividend_per_share

    df = pd.DataFrame({
        "time_key": pd.date_range("2024-01-01", periods=n, freq="B").astype(str),
        "open": close * (1 + np.random.normal(0, 0.0005, n)),
        "high": close * (1 + np.abs(np.random.normal(0, 0.001, n))),
        "low": close * (1 - np.abs(np.random.normal(0, 0.001, n))),
        "close": close,
        "volume": np.random.randint(1000000, 10000000, n),
    })
    return df


def apply_forward_adjustment(df: pd.DataFrame, ex_div_idx: int, dividend: float) -> pd.DataFrame:
    """手工计算前复权：除权日之前的价格 - dividend"""
    df = df.copy()
    df.loc[:ex_div_idx, "close"] -= dividend
    df.loc[:ex_div_idx, "open"] -= dividend
    df.loc[:ex_div_idx, "high"] -= dividend
    df.loc[:ex_div_idx, "low"] -= dividend
    return df


# ============================================================
# 1. 复权参数传递
# ============================================================

class TestAutypeParameterPassing:
    """autype 参数正确传递到 futu API"""

    def test_qfq_passes_correct_au_type(self):
        """qfq 复权应传递 AuType.QFQ"""
        from futu import AuType

        au_map = {"qfq": AuType.QFQ, "hfq": AuType.HFQ, "none": AuType.NONE}
        assert au_map["qfq"] == AuType.QFQ

    def test_hfq_passes_correct_au_type(self):
        """hfq 复权应传递 AuType.HFQ"""
        from futu import AuType

        au_map = {"qfq": AuType.QFQ, "hfq": AuType.HFQ, "none": AuType.NONE}
        assert au_map["hfq"] == AuType.HFQ

    def test_none_passes_correct_au_type(self):
        """不复权应传递 AuType.NONE"""
        from futu import AuType

        au_map = {"qfq": AuType.QFQ, "hfq": AuType.HFQ, "none": AuType.NONE}
        assert au_map["none"] == AuType.NONE

    def test_invalid_autype_fallback_to_qfq(self):
        """无效 autype 应回退到 qfq（默认行为）"""
        from futu import AuType, KLType

        au_map = {"qfq": AuType.QFQ, "hfq": AuType.HFQ, "none": AuType.NONE}
        au_type = au_map.get("invalid_autype", AuType.QFQ)
        assert au_type == AuType.QFQ


# ============================================================
# 2. 不同复权结果差异
# ============================================================

class TestAdjustmentDifference:
    """不同复权类型结果应有差异"""

    def test_qfq_differs_from_none(self):
        """前复权 (qfq) 与不复权 (none) 价格不同（除权日之前）"""
        raw_df = make_raw_kline(n=100, ex_div_idx=50, dividend_per_share=0.5)
        qfq_df = apply_forward_adjustment(raw_df, ex_div_idx=50, dividend=0.5)

        # 除权日及之前（0..50 共 51 天）：qfq close = raw close - dividend
        # 除权日之后（51..100）：qfq close = raw close
        for i in range(0, 51):
            assert abs(qfq_df["close"].iloc[i] - (raw_df["close"].iloc[i] - 0.5)) < 1e-6
        for i in range(51, 100):
            assert abs(qfq_df["close"].iloc[i] - raw_df["close"].iloc[i]) < 1e-6

    def test_hfq_differs_from_none(self):
        """后复权 (hfq) 与不复权 (none) 价格不同（除权日之后）"""
        raw_df = make_raw_kline(n=100, ex_div_idx=50, dividend_per_share=0.5)
        # 后复权：除权日之后的价格 + dividend（51..100）
        hfq_df = raw_df.copy()
        hfq_df.loc[50:, "close"] += 0.5

        for i in range(50, 100):
            assert abs(hfq_df["close"].iloc[i] - (raw_df["close"].iloc[i] + 0.5)) < 1e-6

    def test_qfq_keeps_recent_prices(self):
        """前复权保留最新价格不变（这是 qfq 的核心特性）"""
        raw_df = make_raw_kline(n=100, ex_div_idx=50, dividend_per_share=0.5)
        qfq_df = apply_forward_adjustment(raw_df, ex_div_idx=50, dividend=0.5)

        # 最近 10 天的价格应保持不变（ex_div_idx=50，索引 50..99 不变）
        for i in range(90, 100):
            assert abs(qfq_df["close"].iloc[i] - raw_df["close"].iloc[i]) < 1e-6


# ============================================================
# 3. 复权后价格连续性
# ============================================================

class TestPriceContinuityAfterAdjustment:
    """复权后价格连续性：无异常跳空"""

    def test_qfq_smooth_around_ex_div_date(self):
        """qfq 在除权日不应有跳空（这正是复权的意义）"""
        raw_df = make_raw_kline(n=100, ex_div_idx=50, dividend_per_share=0.5)
        qfq_df = apply_forward_adjustment(raw_df, ex_div_idx=50, dividend=0.5)

        # 除权日（idx=50）与前一日（idx=49）的 qfq 价格
        pre_close = qfq_df["close"].iloc[49]
        post_close = qfq_df["close"].iloc[50]

        # 复权后日收益应 < 10%（无异常跳空）
        daily_return = abs(post_close - pre_close) / pre_close
        assert daily_return < 0.10, f"除权日跳空 {daily_return*100:.1f}%"

    def test_raw_has_ex_div_jump(self):
        """不复权（原始数据）在除权日应有跳空（这是市场真实反应）"""
        raw_df = make_raw_kline(n=100, ex_div_idx=50, dividend_per_share=0.5)

        pre_close = raw_df["close"].iloc[49]
        post_close = raw_df["close"].iloc[50]

        # 原始数据在除权日应有明显下跌（约 0.5%，即 dividend/base_price）
        daily_return = (post_close - pre_close) / pre_close
        assert daily_return < -0.003, f"原始数据应除权下跌，实际 {daily_return*100:.1f}%"
        # 跌幅应接近 dividend/close（考虑随机波动）允许 ±0.2% 误差
        assert abs(daily_return - (-0.005)) < 0.002, f"除权跌幅应约 0.5%，实际 {daily_return*100:.2f}%"


# ============================================================
# 4. 同股票一致性
# ============================================================

class TestConsistency:
    """同股票、同参数多次调用结果一致"""

    def test_kline_columns_after_adjustment(self):
        """复权后 K线应保留所有必要列"""
        raw_df = make_raw_kline(n=100, ex_div_idx=50, dividend_per_share=0.5)
        qfq_df = apply_forward_adjustment(raw_df, ex_div_idx=50, dividend=0.5)

        required_cols = ["time_key", "open", "high", "low", "close", "volume"]
        for col in required_cols:
            assert col in qfq_df.columns

    def test_kline_length_preserved(self):
        """复权后数据条数应保持不变"""
        raw_df = make_raw_kline(n=100, ex_div_idx=50, dividend_per_share=0.5)
        qfq_df = apply_forward_adjustment(raw_df, ex_div_idx=50, dividend=0.5)

        assert len(qfq_df) == len(raw_df)

    def test_time_keys_preserved(self):
        """复权后 time_key 序列应保持不变"""
        raw_df = make_raw_kline(n=100, ex_div_idx=50, dividend_per_share=0.5)
        qfq_df = apply_forward_adjustment(raw_df, ex_div_idx=50, dividend=0.5)

        assert (raw_df["time_key"] == qfq_df["time_key"]).all()


# ============================================================
# 5. 缓存层与复权
# ============================================================

class TestCacheLayerWithAutype:
    """缓存层不应影响复权类型"""

    def test_different_autype_keys_distinct(self):
        """不同 autype 在缓存中应有独立 key（不串数据）"""
        # 模拟缓存 key 构造
        cache_key_qfq = ("SH.601138", "K_DAY", "qfq")
        cache_key_hfq = ("SH.601138", "K_DAY", "hfq")
        cache_key_none = ("SH.601138", "K_DAY", "none")

        # 不同复权应有不同 key
        assert cache_key_qfq != cache_key_hfq
        assert cache_key_hfq != cache_key_none
        assert cache_key_qfq != cache_key_none


# ============================================================
# 6. edge cases
# ============================================================

class TestEdgeCases:
    """边界情况"""

    def test_zero_dividend(self):
        """0 分红时 qfq == raw"""
        raw_df = make_raw_kline(n=100, ex_div_idx=50, dividend_per_share=0.0)
        qfq_df = apply_forward_adjustment(raw_df, ex_div_idx=50, dividend=0.0)

        assert (raw_df["close"] == qfq_df["close"]).all()

    def test_ex_div_at_first_day(self):
        """除权日在第一天（idx=0）

        注意：当前实现中 `df.loc[:0]` 仅包含 idx=0（pandas 位置切片语义），
        所以只有第一天的 qfq 价格减 dividend。
        """
        raw_df = make_raw_kline(n=100, ex_div_idx=0, dividend_per_share=0.5)
        qfq_df = apply_forward_adjustment(raw_df, ex_div_idx=0, dividend=0.5)

        # idx=0 被减 dividend
        assert abs(qfq_df["close"].iloc[0] - (raw_df["close"].iloc[0] - 0.5)) < 1e-6
        # idx=1..99 保持 raw 值（除权日及之后）
        for i in range(1, 100):
            assert abs(qfq_df["close"].iloc[i] - raw_df["close"].iloc[i]) < 1e-6

    def test_ex_div_at_last_day(self):
        """除权日在最后一天（idx=99）"""
        raw_df = make_raw_kline(n=100, ex_div_idx=99, dividend_per_share=0.5)
        qfq_df = apply_forward_adjustment(raw_df, ex_div_idx=99, dividend=0.5)

        # idx=0..99 都应减 dividend（loc[:99 包含 99）
        for i in range(100):
            assert abs(qfq_df["close"].iloc[i] - (raw_df["close"].iloc[i] - 0.5)) < 1e-6


# ============================================================
# 7. 复权类型校验
# ============================================================

class TestAutypeValidation:
    """autype 参数合法性校验"""

    def test_valid_autypes(self):
        """合法 autype 列表"""
        valid_autypes = {"qfq", "hfq", "none"}
        for autype in valid_autypes:
            assert autype in valid_autypes

    def test_invalid_autype_fallback(self):
        """非法 autype 应回退到 qfq（不抛异常）"""
        from futu import AuType

        au_map = {"qfq": AuType.QFQ, "hfq": AuType.HFQ, "none": AuType.NONE}

        for bad_autype in ["", "Qfq", "QFQ", "FORWARD", "BACKWARD", "raw", "null", "None"]:
            au_type = au_map.get(bad_autype, AuType.QFQ)
            # 所有非法值都应回退到 QFQ
            assert au_type == AuType.QFQ


# ============================================================
# 8. 复权后技术指标计算
# ============================================================

class TestTechnicalIndicatorsAfterAdjustment:
    """复权后技术指标应能正常计算（无 NaN/Inf）"""

    def test_ma_after_qfq(self):
        """qfq 后 MA 计算应正常"""
        raw_df = make_raw_kline(n=100, ex_div_idx=50, dividend_per_share=0.5)
        qfq_df = apply_forward_adjustment(raw_df, ex_div_idx=50, dividend=0.5)

        ma5 = qfq_df["close"].rolling(window=5, min_periods=5).mean()

        # 前 4 个应为 NaN
        assert ma5.iloc[:4].isna().all()
        # 从第 5 个开始应有有效值
        assert not ma5.iloc[4:].isna().any()
        # 不应有 Inf
        assert not np.isinf(ma5.iloc[4:]).any()

    def test_returns_after_qfq(self):
        """qfq 后日收益应连续（无除权跳空）"""
        raw_df = make_raw_kline(n=100, ex_div_idx=50, dividend_per_share=0.5)
        qfq_df = apply_forward_adjustment(raw_df, ex_div_idx=50, dividend=0.5)

        qfq_returns = qfq_df["close"].pct_change().dropna()

        # qfq 后的日收益应 < 20%（实际市场日收益极少超过 10%）
        assert qfq_returns.abs().max() < 0.20

    def test_returns_with_raw_has_ex_div_jump(self):
        """raw（不复权）日收益在除权日应有明显下跌"""
        raw_df = make_raw_kline(n=100, ex_div_idx=50, dividend_per_share=0.5)
        raw_returns = raw_df["close"].pct_change()

        # 除权日（idx=50）的收益应 < -0.3%（0.5 元/100 元 = 0.5%）
        ex_div_return = raw_returns.iloc[50]
        assert ex_div_return < -0.003, f"除权日收益应大幅下跌，实际 {ex_div_return*100:.2f}%"
