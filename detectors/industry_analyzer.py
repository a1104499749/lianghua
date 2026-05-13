"""
行业联动分析模块
- 龙头识别
- 跟随识别
- 板块资金流向对比
"""
import numpy as np
import pandas as pd
from typing import List, Optional, Tuple


class IndustryAnalyzer:
    """行业联动分析器"""

    def __init__(self, futu_client=None, data_cache=None):
        self.client = futu_client
        self.cache = data_cache

    def analyze_leader_follower(
        self,
        target_kline: pd.DataFrame,
        industry_klines: dict,
        target_capital: pd.DataFrame = None,
        industry_capitals: dict = None
    ) -> dict:
        """
        分析目标股票在行业中的龙头/跟随地位

        Args:
            target_kline: 目标股票K线数据
            industry_klines: {股票代码: K线DataFrame} 行业其他股票
            target_capital: 目标股票资金流
            industry_capitals: {股票代码: 资金流DataFrame}

        Returns:
            分析结果
        """
        result = {
            "target_stock": "",
            "leader_or_follower": "INDEPENDENT",
            "correlation_scores": {},
            "volume_sync_scores": {},
            "lead_lag_analysis": {},
            "capital_sync_scores": {},
            "summary": ""
        }

        if target_kline.empty:
            return result

        # 1. 计算价格相关性
        target_returns = target_kline['close'].pct_change().dropna()

        for code, ind_kline in industry_klines.items():
            if ind_kline.empty or len(ind_kline) < 10:
                continue

            # 对齐时间序列
            ind_returns = ind_kline['close'].pct_change().dropna()
            min_len = min(len(target_returns), len(ind_returns))
            if min_len < 10:
                continue

            t_ret = target_returns.iloc[-min_len:].values
            i_ret = ind_returns.iloc[-min_len:].values

            # 价格相关性
            corr = np.corrcoef(t_ret, i_ret)[0, 1] if len(t_ret) > 1 else 0
            result["correlation_scores"][code] = float(corr)

            # 2. 成交量同步性
            target_vol = target_kline['volume'].iloc[-min_len:].values
            ind_vol = ind_kline['volume'].iloc[-min_len:].values
            vol_corr = np.corrcoef(target_vol, ind_vol)[0, 1] if len(target_vol) > 1 else 0
            result["volume_sync_scores"][code] = float(vol_corr)

            # 3. 领先/滞后分析 (通过交叉相关)
            lead_lag = self._calc_lead_lag(t_ret, i_ret, max_lag=5)
            result["lead_lag_analysis"][code] = lead_lag

        # 4. 资金流同步性
        if target_capital is not None and not target_capital.empty and industry_capitals:
            target_flow = target_capital['in_flow'].values if 'in_flow' in target_capital.columns else np.array([])
            for code, ind_cap in industry_capitals.items():
                if ind_cap.empty or 'in_flow' not in ind_cap.columns:
                    continue
                ind_flow = ind_cap['in_flow'].values
                min_len = min(len(target_flow), len(ind_flow))
                if min_len < 5:
                    continue
                cap_corr = np.corrcoef(target_flow[-min_len:], ind_flow[-min_len:])[0, 1]
                result["capital_sync_scores"][code] = float(cap_corr)

        # 5. 综合判断
        result["leader_or_follower"] = self._determine_role(result)
        result["summary"] = self._generate_summary(result)

        return result

    def _calc_lead_lag(self, series_a: np.ndarray, series_b: np.ndarray, max_lag: int = 5) -> dict:
        """
        计算两个时间序列的领先/滞后关系

        正 lag = A 领先 B
        负 lag = A 滞后 B
        """
        if len(series_a) < 10 or len(series_b) < 10:
            return {"best_lag": 0, "best_corr": 0, "interpretation": "数据不足"}

        best_lag = 0
        best_corr = 0

        for lag in range(-max_lag, max_lag + 1):
            if lag == 0:
                corr = np.corrcoef(series_a, series_b)[0, 1]
            elif lag > 0:
                if len(series_a) <= lag:
                    continue
                corr = np.corrcoef(series_a[lag:], series_b[:-lag])[0, 1]
            else:
                abs_lag = abs(lag)
                if len(series_b) <= abs_lag:
                    continue
                corr = np.corrcoef(series_a[:-abs_lag], series_b[abs_lag:])[0, 1]

            if abs(corr) > abs(best_corr):
                best_corr = corr
                best_lag = lag

        if best_lag > 0:
            interpretation = f"目标股票领先{best_lag}根K线"
        elif best_lag < 0:
            interpretation = f"目标股票滞后{abs(best_lag)}根K线"
        else:
            interpretation = "同步波动"

        return {
            "best_lag": int(best_lag),
            "best_corr": float(best_corr),
            "interpretation": interpretation
        }

    def _determine_role(self, result: dict) -> str:
        """判断龙头/跟随/独立"""
        lead_lag = result.get("lead_lag_analysis", {})
        if not lead_lag:
            return "INDEPENDENT"

        lead_count = 0
        follow_count = 0
        total = 0

        for code, analysis in lead_lag.items():
            lag = analysis.get("best_lag", 0)
            corr = abs(analysis.get("best_corr", 0))
            if corr < 0.3:  # 相关性太低，忽略
                continue
            total += 1
            if lag > 0:
                lead_count += 1
            elif lag < 0:
                follow_count += 1

        if total == 0:
            return "INDEPENDENT"

        lead_ratio = lead_count / total
        if lead_ratio >= 0.6:
            return "LEADER"
        elif lead_ratio <= 0.4:
            return "FOLLOWER"
        else:
            return "INDEPENDENT"

    def _generate_summary(self, result: dict) -> str:
        """生成分析摘要"""
        role = result["leader_or_follower"]
        role_map = {"LEADER": "龙头", "FOLLOWER": "跟随", "INDEPENDENT": "独立"}
        role_cn = role_map.get(role, "未知")

        summary_parts = [f"该股票在行业中表现为【{role_cn}】角色"]

        # 高相关性股票
        high_corr = {k: v for k, v in result.get("correlation_scores", {}).items() if abs(v) > 0.7}
        if high_corr:
            most_corr = max(high_corr, key=lambda k: abs(high_corr[k]))
            summary_parts.append(f"与{most_corr}相关性最高({high_corr[most_corr]:.2f})")

        # 领先滞后
        lead_lag = result.get("lead_lag_analysis", {})
        leaders = [k for k, v in lead_lag.items() if v.get("best_lag", 0) > 0 and abs(v.get("best_corr", 0)) > 0.5]
        followers = [k for k, v in lead_lag.items() if v.get("best_lag", 0) < 0 and abs(v.get("best_corr", 0)) > 0.5]

        if leaders:
            summary_parts.append(f"领先于{len(leaders)}只股票")
        if followers:
            summary_parts.append(f"滞后于{len(followers)}只股票")

        return " | ".join(summary_parts)

    def get_industry_volume_comparison(
        self,
        target_kline: pd.DataFrame,
        industry_klines: dict,
        lookback: int = 20
    ) -> dict:
        """
        行业成交量对比分析

        检测目标股票异常放量时，行业整体是否也在放量
        用于判断是龙头带动还是跟随
        """
        if target_kline.empty:
            return {}

        target_vol = target_kline['volume'].iloc[-lookback:]
        target_vol_ma = target_vol.mean()
        target_vol_ratio = target_vol.iloc[-1] / target_vol_ma if target_vol_ma > 0 else 0

        industry_vol_ratios = {}
        for code, ind_kline in industry_klines.items():
            if ind_kline.empty or 'volume' not in ind_kline.columns:
                continue
            ind_vol = ind_kline['volume'].iloc[-lookback:]
            ind_vol_ma = ind_vol.mean()
            ind_vol_ratio = ind_vol.iloc[-1] / ind_vol_ma if ind_vol_ma > 0 else 0
            industry_vol_ratios[code] = float(ind_vol_ratio)

        # 计算行业平均量比
        avg_industry_ratio = np.mean(list(industry_vol_ratios.values())) if industry_vol_ratios else 0

        # 判断
        if target_vol_ratio > avg_industry_ratio * 1.5:
            judgment = "目标股票放量明显强于行业，可能是主动放量（龙头特征）"
        elif target_vol_ratio > avg_industry_ratio * 0.8:
            judgment = "目标股票放量与行业基本同步，可能是跟随放量"
        else:
            judgment = "目标股票缩量，但行业放量，资金可能在流出"

        return {
            "target_vol_ratio": float(target_vol_ratio),
            "industry_vol_ratios": industry_vol_ratios,
            "avg_industry_vol_ratio": float(avg_industry_ratio),
            "judgment": judgment,
            "target_vol": float(target_vol.iloc[-1]) if len(target_vol) > 0 else 0,
            "target_vol_ma": float(target_vol_ma),
        }
