"""
行业分析模块测试
- analyze_leader_follower
- get_industry_volume_comparison
"""
import sys
import os
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from detectors.industry_analyzer import IndustryAnalyzer
from conftest import make_kline_df


@pytest.fixture
def analyzer():
    return IndustryAnalyzer(futu_client=None, data_cache=None)


# ===== analyze_leader_follower =====

class TestAnalyzeLeaderFollower:
    def test_returns_expected_keys(self, analyzer):
        """应返回完整分析结果"""
        target = make_kline_df(n=60, trend="up", start_price=20.0)
        industry = {
            "SZ.002594": make_kline_df(n=60, trend="up", start_price=30.0),
            "SH.600905": make_kline_df(n=60, trend="flat", start_price=15.0),
        }
        result = analyzer.analyze_leader_follower(target, industry)
        assert "leader_or_follower" in result
        assert "correlation_scores" in result
        assert "volume_sync_scores" in result
        assert "lead_lag_analysis" in result
        assert "summary" in result

    def test_empty_target(self, analyzer):
        """空目标 DataFrame 应返回默认结果"""
        industry = {"SZ.002594": make_kline_df(n=60)}
        result = analyzer.analyze_leader_follower(pd.DataFrame(), industry)
        assert result["leader_or_follower"] == "INDEPENDENT"

    def test_empty_industry(self, analyzer):
        """空行业字典应返回 INDEPENDENT"""
        target = make_kline_df(n=60)
        result = analyzer.analyze_leader_follower(target, {})
        assert result["leader_or_follower"] == "INDEPENDENT"

    def test_high_correlation(self, analyzer):
        """高度同步的股票应有高相关性"""
        # 构造完全同步的数据
        n = 100
        base = make_kline_df(n=n, trend="up", start_price=20.0)
        target = base.copy()
        follower = base.copy()
        follower["close"] = follower["close"] * 1.01  # 微小差异

        result = analyzer.analyze_leader_follower(
            target, {"TEST.001": follower}
        )
        corr = result["correlation_scores"].get("TEST.001", 0)
        assert corr > 0.8, f"同步数据相关性应 > 0.8，实际 {corr}"

    def test_role_determination(self, analyzer):
        """_determine_role 应正确分类"""
        # 模拟领先结果
        result = {
            "lead_lag_analysis": {
                "A": {"best_lag": 2, "best_corr": 0.7},
                "B": {"best_lag": 3, "best_corr": 0.6},
                "C": {"best_lag": 1, "best_corr": 0.5},
            }
        }
        role = analyzer._determine_role(result)
        assert role == "LEADER"

    def test_follower_role(self, analyzer):
        """滞后于多数股票应判定为 FOLLOWER"""
        result = {
            "lead_lag_analysis": {
                "A": {"best_lag": -2, "best_corr": 0.7},
                "B": {"best_lag": -3, "best_corr": 0.6},
                "C": {"best_lag": -1, "best_corr": 0.5},
            }
        }
        role = analyzer._determine_role(result)
        assert role == "FOLLOWER"

    def test_summary_not_empty(self, analyzer):
        """摘要不应为空"""
        target = make_kline_df(n=60, trend="up")
        industry = {"TEST.001": make_kline_df(n=60, trend="up")}
        result = analyzer.analyze_leader_follower(target, industry)
        assert len(result["summary"]) > 0

    def test_with_capital_flow(self, analyzer):
        """传入资金流数据应计算资金同步性"""
        from conftest import make_capital_flow_df
        target = make_kline_df(n=60, trend="up")
        industry = {"TEST.001": make_kline_df(n=60, trend="up")}
        target_cap = make_capital_flow_df(n=60)
        industry_caps = {"TEST.001": make_capital_flow_df(n=60)}

        result = analyzer.analyze_leader_follower(
            target, industry, target_cap, industry_caps
        )
        assert "capital_sync_scores" in result


# ===== get_industry_volume_comparison =====

class TestIndustryVolumeComparison:
    def test_returns_expected_keys(self, analyzer):
        target = make_kline_df(n=30)
        industry = {
            "A": make_kline_df(n=30),
            "B": make_kline_df(n=30),
        }
        result = analyzer.get_industry_volume_comparison(target, industry, lookback=20)
        assert "target_vol_ratio" in result
        assert "industry_vol_ratios" in result
        assert "avg_industry_vol_ratio" in result
        assert "judgment" in result

    def test_empty_target(self, analyzer):
        result = analyzer.get_industry_volume_comparison(pd.DataFrame(), {})
        assert result == {}

    def test_industry_ratios_count(self, analyzer):
        """行业量比字典应与输入股票数一致"""
        target = make_kline_df(n=30)
        industry = {
            "A": make_kline_df(n=30),
            "B": make_kline_df(n=30),
            "C": make_kline_df(n=30),
        }
        result = analyzer.get_industry_volume_comparison(target, industry, lookback=20)
        assert len(result["industry_vol_ratios"]) == 3

    def test_judgment_string(self, analyzer):
        """judgment 应为非空字符串"""
        target = make_kline_df(n=30)
        industry = {"A": make_kline_df(n=30)}
        result = analyzer.get_industry_volume_comparison(target, industry)
        assert isinstance(result["judgment"], str)
        assert len(result["judgment"]) > 0

    def test_vol_ratio_positive(self, analyzer):
        """量比应为非负数"""
        target = make_kline_df(n=30)
        industry = {"A": make_kline_df(n=30)}
        result = analyzer.get_industry_volume_comparison(target, industry, lookback=20)
        assert result["target_vol_ratio"] >= 0
        assert result["avg_industry_vol_ratio"] >= 0
