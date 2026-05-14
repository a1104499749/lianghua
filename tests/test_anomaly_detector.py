"""
异常检测模块测试
- detect_volume_anomaly
- detect_price_anomaly
- detect_capital_flow_anomaly
"""
import sys
import os
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from detectors.anomaly_detector import AnomalyDetector
from conftest import (
    make_kline_df,
    make_kline_df_with_spike,
    make_capital_flow_df,
    make_capital_flow_df_with_spike,
)


@pytest.fixture
def detector():
    return AnomalyDetector(
        volume_multiplier=3.0,
        price_change_threshold=0.05,
        amplitude_threshold=0.08,
        capital_flow_threshold=1e8,
        lookback_days=60,
    )


# ===== detect_volume_anomaly =====

class TestDetectVolumeAnomaly:
    def test_spike_detected(self, detector):
        """成交量倍增应被检测为异常"""
        df = make_kline_df_with_spike(n=60, spike_idx=40, spike_volume_ratio=5.0)
        anomalies = detector.detect_volume_anomaly(df)
        times = [a["time"] for a in anomalies]
        assert df.iloc[40]["time_key"] in times

    def test_no_anomaly_in_normal_data(self, detector):
        """正常平稳数据不应产生大量异常"""
        df = make_kline_df(n=60, trend="flat")
        anomalies = detector.detect_volume_anomaly(df)
        # 平坦数据中偶尔随机尖峰也算，但不应超过 5 个
        assert len(anomalies) <= 5

    def test_empty_df(self, detector):
        """空 DataFrame 应返回空列表"""
        df = pd.DataFrame()
        assert detector.detect_volume_anomaly(df) == []

    def test_missing_volume_column(self, detector):
        """没有 volume 列应返回空列表"""
        df = pd.DataFrame({"close": [1, 2, 3]})
        assert detector.detect_volume_anomaly(df) == []

    def test_anomaly_has_required_fields(self, detector):
        """异常事件应包含必要字段"""
        df = make_kline_df_with_spike(n=60, spike_idx=40, spike_volume_ratio=6.0)
        anomalies = detector.detect_volume_anomaly(df)
        assert len(anomalies) > 0
        a = anomalies[0]
        for key in ("time", "type", "severity", "vol_ratio", "description"):
            assert key in a, f"缺少字段: {key}"

    def test_high_ratio_severity(self, detector):
        """量比 >= 5 应为 HIGH 级别"""
        df = make_kline_df_with_spike(n=60, spike_idx=40, spike_volume_ratio=6.0)
        anomalies = detector.detect_volume_anomaly(df)
        target = [a for a in anomalies if a["time"] == df.iloc[40]["time_key"]]
        assert len(target) > 0
        assert target[0]["severity"] == "HIGH"


# ===== detect_price_anomaly =====

class TestDetectPriceAnomaly:
    def test_large_change_detected(self, detector):
        """涨跌幅超过阈值应被检测"""
        df = make_kline_df(n=30, trend="flat")
        # 手动设置一个大涨日
        df.loc[15, "change_rate"] = 8.0  # 8%
        df.loc[15, "close"] = 15.0
        df.loc[15, "high"] = 15.5
        df.loc[15, "low"] = 14.0
        anomalies = detector.detect_price_anomaly(df)
        price_changes = [a for a in anomalies if a["type"] == "PRICE_CHANGE"]
        assert len(price_changes) > 0

    def test_amplitude_anomaly(self, detector):
        """振幅超过阈值应被检测"""
        df = make_kline_df(n=30, trend="flat")
        df.loc[10, "high"] = 20.0
        df.loc[10, "low"] = 10.0
        df.loc[10, "close"] = 15.0
        df.loc[10, "change_rate"] = 1.0  # 小涨
        anomalies = detector.detect_price_anomaly(df)
        amp_anomalies = [a for a in anomalies if a["type"] == "AMPLITUDE"]
        assert len(amp_anomalies) > 0

    def test_empty_df(self, detector):
        assert detector.detect_price_anomaly(pd.DataFrame()) == []

    def test_no_anomaly_small_changes(self, detector):
        """小幅波动不应触发异常"""
        df = make_kline_df(n=30, trend="flat")
        # 将 change_rate 全部设为 1%（低于 5% 阈值）
        df["change_rate"] = 1.0
        df["high"] = df["close"] * 1.01
        df["low"] = df["close"] * 0.99
        anomalies = detector.detect_price_anomaly(df)
        assert len(anomalies) == 0

    def test_anomaly_has_close_field(self, detector):
        """异常事件应包含 close 字段"""
        df = make_kline_df(n=30)
        df.loc[5, "change_rate"] = 10.0
        df.loc[5, "close"] = 25.0
        df.loc[5, "high"] = 26.0
        df.loc[5, "low"] = 23.0
        anomalies = detector.detect_price_anomaly(df)
        assert any("close" in a for a in anomalies)


# ===== detect_capital_flow_anomaly =====

class TestDetectCapitalFlowAnomaly:
    def test_large_flow_detected(self, detector):
        """主力资金超阈值应被检测"""
        df = make_capital_flow_df_with_spike(n=30, spike_idx=10, spike_value=2e8)
        anomalies = detector.detect_capital_flow_anomaly(df)
        assert len(anomalies) > 0

    def test_empty_df(self, detector):
        assert detector.detect_capital_flow_anomaly(pd.DataFrame()) == []

    def test_normal_flow_no_anomaly(self, detector):
        """正常资金流不应触发异常"""
        df = make_capital_flow_df(n=30, main_flow_base=1e7)
        anomalies = detector.detect_capital_flow_anomaly(df)
        # 主力资金在 ±1e7 范围内，低于 1e8 阈值
        assert len(anomalies) == 0

    def test_negative_flow_detected(self, detector):
        """主力大额净流出也应被检测"""
        df = make_capital_flow_df_with_spike(n=30, spike_idx=10, spike_value=-2e8)
        anomalies = detector.detect_capital_flow_anomaly(df)
        assert len(anomalies) > 0
        assert anomalies[0]["description"].find("净流出") >= 0

    def test_anomaly_has_flow_fields(self, detector):
        """异常事件应包含资金流字段"""
        df = make_capital_flow_df_with_spike(n=30, spike_idx=10, spike_value=3e8)
        anomalies = detector.detect_capital_flow_anomaly(df)
        assert len(anomalies) > 0
        a = anomalies[0]
        for key in ("main_in_flow", "in_flow", "super_in_flow", "big_in_flow"):
            assert key in a


# ===== detect_all =====

class TestDetectAll:
    def test_combined_anomalies(self, detector):
        """综合检测应返回 K 线 + 资金流异常"""
        kline_df = make_kline_df_with_spike(n=60, spike_idx=40, spike_volume_ratio=5.0)
        kline_df.loc[20, "change_rate"] = 9.0
        kline_df.loc[20, "close"] = 15.0
        kline_df.loc[20, "high"] = 16.0
        kline_df.loc[20, "low"] = 14.0
        capital_df = make_capital_flow_df_with_spike(n=30, spike_idx=10, spike_value=2e8)
        all_anomalies = detector.detect_all(kline_df, capital_df, code="SH.601138")
        types = {a["type"] for a in all_anomalies}
        assert "VOLUME" in types or "PRICE_CHANGE" in types or "CAPITAL_FLOW" in types

    def test_no_capital_df(self, detector):
        """不传资金流时只返回 K 线异常"""
        kline_df = make_kline_df_with_spike(n=60, spike_idx=40, spike_volume_ratio=5.0)
        all_anomalies = detector.detect_all(kline_df, capital_df=None)
        assert all(a["type"] != "CAPITAL_FLOW" for a in all_anomalies)
