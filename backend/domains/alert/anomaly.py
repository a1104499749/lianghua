"""
异常检测（v2.7 DDD domains/alert/anomaly.py）

v2 plan §2.3: alert 边界上下文的异常检测器。
- 成交量异常
- 资金流异常
- 价格异常
- 多维联合异常
"""
import numpy as np
import pandas as pd
from typing import List, Optional
from datetime import datetime


class AnomalyDetector:
    """异常检测器"""

    def __init__(
        self,
        volume_multiplier: float = 3.0,
        price_change_threshold: float = 0.05,
        amplitude_threshold: float = 0.08,
        capital_flow_threshold: float = 1e8,
        lookback_days: int = 60
    ):
        self.volume_multiplier = volume_multiplier
        self.price_change_threshold = price_change_threshold
        self.amplitude_threshold = amplitude_threshold
        self.capital_flow_threshold = capital_flow_threshold
        self.lookback_days = lookback_days

    def detect_volume_anomaly(
        self,
        df: pd.DataFrame,
        kline_type: str = "K_DAY"
    ) -> List[dict]:
        """
        检测成交量异常

        判定标准:
        - 成交量超过近N日均量的M倍
        - 连续放量/缩量
        """
        if df.empty or 'volume' not in df.columns:
            return []

        df = df.copy()
        df['vol_ma'] = df['volume'].rolling(window=self.lookback_days, min_periods=5).mean()
        df['vol_std'] = df['volume'].rolling(window=self.lookback_days, min_periods=5).std()
        df['vol_ratio'] = df['volume'] / df['vol_ma']
        df['vol_zscore'] = (df['volume'] - df['vol_ma']) / df['vol_std'].replace(0, np.nan)

        anomalies = []
        for i in range(len(df)):
            vol_ratio = df['vol_ratio'].iloc[i]
            if pd.isna(vol_ratio):
                continue

            if vol_ratio >= self.volume_multiplier:
                time_val = df.iloc[i].get('time_key', df.iloc[i].get('time', ''))

                # 判断放量方向
                change = df.iloc[i].get('change_rate', 0)
                if change > 0:
                    direction = "放量上涨"
                    severity = "HIGH" if vol_ratio >= 5 else "MEDIUM"
                elif change < 0:
                    direction = "放量下跌"
                    severity = "HIGH" if vol_ratio >= 5 else "MEDIUM"
                else:
                    direction = "放量震荡"
                    severity = "MEDIUM"

                anomalies.append({
                    "time": str(time_val),
                    "type": "VOLUME",
                    "severity": severity,
                    "value": float(df['volume'].iloc[i]),
                    "threshold": float(df['vol_ma'].iloc[i] * self.volume_multiplier),
                    "vol_ratio": float(vol_ratio),
                    "z_score": float(df['vol_zscore'].iloc[i]) if not pd.isna(df['vol_zscore'].iloc[i]) else 0,
                    "description": f"{direction} | 量比{vol_ratio:.1f}倍 | 成交量{df['volume'].iloc[i]/1e4:.0f}万",
                    "change_rate": float(change) if not pd.isna(change) else 0,
                    "close": float(df['close'].iloc[i]),
                })

        return anomalies

    def detect_price_anomaly(
        self,
        df: pd.DataFrame,
        kline_type: str = "K_DAY"
    ) -> List[dict]:
        """
        检测价格异常

        判定标准:
        - 单日涨跌幅超过阈值
        - 振幅超过阈值
        - 连续涨停/跌停
        """
        if df.empty:
            return []

        df = df.copy()
        anomalies = []

        for i in range(len(df)):
            change_rate = df.iloc[i].get('change_rate', 0)
            if pd.isna(change_rate):
                change_rate = 0

            high = df.iloc[i].get('high', 0)
            low = df.iloc[i].get('low', 0)
            close = df.iloc[i].get('close', 0)
            time_val = df.iloc[i].get('time_key', df.iloc[i].get('time', ''))

            # 涨跌幅异常 (Futu返回百分比值，如5.0表示5%)
            change_rate_dec = change_rate / 100.0  # 转为小数
            if abs(change_rate_dec) >= self.price_change_threshold:
                direction = "大涨" if change_rate_dec > 0 else "大跌"
                severity = "HIGH" if abs(change_rate_dec) >= 0.095 else "MEDIUM"
                anomalies.append({
                    "time": str(time_val),
                    "type": "PRICE_CHANGE",
                    "severity": severity,
                    "value": float(change_rate_dec),
                    "threshold": self.price_change_threshold,
                    "description": f"{direction} {change_rate:.2f}% | 收盘{close:.2f}",
                    "close": float(close),
                })

            # 振幅异常
            if close > 0 and low > 0:
                amplitude = (high - low) / low
                if amplitude >= self.amplitude_threshold:
                    anomalies.append({
                        "time": str(time_val),
                        "type": "AMPLITUDE",
                        "severity": "HIGH" if amplitude >= 0.15 else "MEDIUM",
                        "value": float(amplitude),
                        "threshold": self.amplitude_threshold,
                        "description": f"振幅{amplitude*100:.2f}% | 最高{high:.2f} 最低{low:.2f}",
                        "close": float(close),
                    })

        return anomalies

    def detect_capital_flow_anomaly(
        self,
        df: pd.DataFrame
    ) -> List[dict]:
        """
        检测资金流异常

        判定标准:
        - 主力资金大幅净流入/流出
        - 大单资金异常
        """
        if df.empty:
            return []

        anomalies = []
        for i in range(len(df)):
            main_flow = df.iloc[i].get('main_in_flow', 0)
            in_flow = df.iloc[i].get('in_flow', 0)
            time_val = df.iloc[i].get('capital_flow_item_time', df.iloc[i].get('time', ''))

            if pd.isna(main_flow):
                continue

            # 主力资金异常
            if abs(main_flow) >= self.capital_flow_threshold:
                direction = "主力大幅净流入" if main_flow > 0 else "主力大幅净流出"
                severity = "HIGH" if abs(main_flow) >= self.capital_flow_threshold * 3 else "MEDIUM"
                anomalies.append({
                    "time": str(time_val),
                    "type": "CAPITAL_FLOW",
                    "severity": severity,
                    "value": float(main_flow),
                    "threshold": self.capital_flow_threshold,
                    "description": f"{direction} | 主力净流入{main_flow/1e8:.2f}亿 | 总净流入{in_flow/1e8:.2f}亿",
                    "main_in_flow": float(main_flow),
                    "in_flow": float(in_flow) if not pd.isna(in_flow) else 0,
                    "super_in_flow": float(df.iloc[i].get('super_in_flow', 0) or 0),
                    "big_in_flow": float(df.iloc[i].get('big_in_flow', 0) or 0),
                })

        return anomalies

    def detect_all(
        self,
        kline_df: pd.DataFrame,
        capital_df: pd.DataFrame = None,
        kline_type: str = "K_DAY",
        code: str = ""
    ) -> List[dict]:
        """
        综合异常检测

        Returns:
            异常事件列表，按时间排序
        """
        all_anomalies = []

        # K线异常
        volume_anomalies = self.detect_volume_anomaly(kline_df, kline_type)
        price_anomalies = self.detect_price_anomaly(kline_df, kline_type)

        for a in volume_anomalies:
            a['code'] = code
            a['kline_type'] = kline_type
            all_anomalies.append(a)

        for a in price_anomalies:
            a['code'] = code
            a['kline_type'] = kline_type
            all_anomalies.append(a)

        # 资金流异常
        if capital_df is not None and not capital_df.empty:
            capital_anomalies = self.detect_capital_flow_anomaly(capital_df)
            for a in capital_anomalies:
                a['code'] = code
                a['kline_type'] = kline_type
                all_anomalies.append(a)

        # 按时间排序
        all_anomalies.sort(key=lambda x: x.get('time', ''))

        return all_anomalies

    def find_anomaly_context(
        self,
        anomaly: dict,
        kline_df: pd.DataFrame,
        capital_df: pd.DataFrame = None,
        context_bars: int = 5
    ) -> dict:
        """
        查找异常事件的上下文数据

        用于回答 "什么时间发生了什么异常，当时的数据是什么"
        """
        anomaly_time = anomaly.get('time', '')
        if not anomaly_time:
            return {"error": "No time in anomaly"}

        # 找到异常对应的K线索引
        time_col = 'time_key' if 'time_key' in kline_df.columns else 'time'
        kline_df[time_col] = kline_df[time_col].astype(str)
        idx = kline_df[kline_df[time_col] >= anomaly_time].index

        if len(idx) == 0:
            return {"error": "Time not found in kline data"}

        idx = idx[0]
        start_idx = max(0, idx - context_bars)
        end_idx = min(len(kline_df), idx + context_bars + 1)

        context = {
            "anomaly": anomaly,
            "kline_context": kline_df.iloc[start_idx:end_idx].to_dict('records'),
        }

        # 如果有资金流数据，也添加上下文
        if capital_df is not None and not capital_df.empty:
            cap_time_col = 'capital_flow_item_time' if 'capital_flow_item_time' in capital_df.columns else 'time'
            capital_df[cap_time_col] = capital_df[cap_time_col].astype(str)
            cap_idx = capital_df[capital_df[cap_time_col] >= anomaly_time].index
            if len(cap_idx) > 0:
                cap_idx = cap_idx[0]
                cap_start = max(0, cap_idx - context_bars)
                cap_end = min(len(capital_df), cap_idx + context_bars + 1)
                context["capital_flow_context"] = capital_df.iloc[cap_start:cap_end].to_dict('records')

        return context
