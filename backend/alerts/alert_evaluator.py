"""
预警条件评估器
- 计算技术指标（MA, EMA, MACD, RSI, KDJ, BOLL）
- 评估条件表达式（>, <, >=, <=, ==, cross_above, cross_below）
"""
import numpy as np
import pandas as pd
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


class AlertEvaluator:
    """技术指标计算 + 预警条件评估"""

    # ===== 技术指标计算 =====

    @staticmethod
    def calc_sma(series: pd.Series, period: int) -> pd.Series:
        """简单移动平均"""
        return series.rolling(window=period, min_periods=1).mean()

    @staticmethod
    def calc_ema(series: pd.Series, period: int) -> pd.Series:
        """指数移动平均"""
        return series.ewm(span=period, adjust=False).mean()

    @staticmethod
    def calc_macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Dict[str, pd.Series]:
        """MACD指标"""
        ema_fast = close.ewm(span=fast, adjust=False).mean()
        ema_slow = close.ewm(span=slow, adjust=False).mean()
        dif = ema_fast - ema_slow
        dea = dif.ewm(span=signal, adjust=False).mean()
        histogram = (dif - dea) * 2
        return {'dif': dif, 'dea': dea, 'histogram': histogram}

    @staticmethod
    def calc_rsi(close: pd.Series, period: int = 14) -> pd.Series:
        """RSI指标"""
        delta = close.diff()
        gain = delta.where(delta > 0, 0.0)
        loss = -delta.where(delta < 0, 0.0)
        avg_gain = gain.rolling(window=period, min_periods=1).mean()
        avg_loss = loss.rolling(window=period, min_periods=1).mean()
        
        # 处理连续上涨或下跌的情况
        # 当avg_loss为0时（连续上涨），RSI应为100
        # 当avg_gain为0时（连续下跌），RSI应为0
        rs = avg_gain / avg_loss.replace(0, np.nan)
        rsi = 100 - (100 / (1 + rs))
        
        # 特殊情况处理
        rsi = rsi.fillna(50)  # 默认值
        rsi = rsi.mask(avg_loss == 0, 100)  # 连续上涨
        rsi = rsi.mask(avg_gain == 0, 0)    # 连续下跌
        
        return rsi

    @staticmethod
    def calc_kdj(high: pd.Series, low: pd.Series, close: pd.Series,
                 n: int = 9, m1: int = 3, m2: int = 3) -> Dict[str, pd.Series]:
        """KDJ指标"""
        lowest_low = low.rolling(window=n, min_periods=1).min()
        highest_high = high.rolling(window=n, min_periods=1).max()
        rsv = (close - lowest_low) / (highest_high - lowest_low).replace(0, np.nan) * 100
        rsv = rsv.fillna(50)
        k = rsv.ewm(com=m1 - 1, adjust=False).mean()
        d = k.ewm(com=m2 - 1, adjust=False).mean()
        j = 3 * k - 2 * d
        return {'k': k, 'd': d, 'j': j}

    @staticmethod
    def calc_boll(close: pd.Series, period: int = 20, std_dev: float = 2.0) -> Dict[str, pd.Series]:
        """布林带"""
        middle = close.rolling(window=period, min_periods=1).mean()
        std = close.rolling(window=period, min_periods=1).std()
        upper = middle + std_dev * std
        lower = middle - std_dev * std
        return {'upper': upper, 'middle': middle, 'lower': lower}

    @staticmethod
    def calc_atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
        """ATR - 平均真实波幅"""
        prev_close = close.shift(1)
        tr1 = high - low
        tr2 = (high - prev_close).abs()
        tr3 = (low - prev_close).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.ewm(span=period, adjust=False).mean()
        return atr

    @staticmethod
    def calc_obv(close: pd.Series, volume: pd.Series) -> pd.Series:
        """OBV - 能量潮"""
        direction = close.diff().apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))
        obv = (volume * direction).cumsum()
        return obv

    @staticmethod
    def calc_wr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
        """WR - 威廉指标"""
        highest = high.rolling(window=period, min_periods=1).max()
        lowest = low.rolling(window=period, min_periods=1).min()
        wr = (highest - close) / (highest - lowest).replace(0, np.nan) * (-100)
        return wr.fillna(-50)

    @staticmethod
    def calc_cci(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
        """CCI - 顺势指标"""
        tp = (high + low + close) / 3
        ma_tp = tp.rolling(window=period, min_periods=1).mean()
        md = tp.rolling(window=period, min_periods=1).apply(lambda x: np.mean(np.abs(x - np.mean(x))))
        cci = (tp - ma_tp) / (0.015 * md).replace(0, np.nan)
        return cci.fillna(0)

    @staticmethod
    def calc_dmi(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14, adx_period: int = 14) -> Dict[str, pd.Series]:
        """DMI/ADX - 趋向指标"""
        prev_high = high.shift(1)
        prev_low = low.shift(1)
        prev_close = close.shift(1)

        # +DM / -DM
        plus_dm = high - prev_high
        minus_dm = prev_low - low
        plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0)
        minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0)

        # TR
        tr1 = high - low
        tr2 = (high - prev_close).abs()
        tr3 = (low - prev_close).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

        # Smoothed averages
        atr = tr.ewm(span=period, adjust=False).mean()
        plus_di = (plus_dm.ewm(span=period, adjust=False).mean() / atr.replace(0, np.nan)) * 100
        minus_di = (minus_dm.ewm(span=period, adjust=False).mean() / atr.replace(0, np.nan)) * 100

        # ADX
        dx = ((plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)) * 100
        adx = dx.ewm(span=adx_period, adjust=False).mean()

        return {
            'plus_di': plus_di.fillna(0),
            'minus_di': minus_di.fillna(0),
            'adx': adx.fillna(0)
        }

    @staticmethod
    def calc_sar(high: pd.Series, low: pd.Series, close: pd.Series,
                 af_start: float = 0.02, af_step: float = 0.02, af_max: float = 0.2) -> pd.Series:
        """SAR - 抛物线指标"""
        length = len(close)
        sar = pd.Series(index=close.index, dtype=float)
        trend = 1  # 1=上涨, -1=下跌
        af = af_start
        ep = high.iloc[0]
        sar_val = low.iloc[0]

        for i in range(length):
            if i == 0:
                sar.iloc[i] = low.iloc[i]
                continue

            prev_sar = sar_val
            # 更新SAR
            sar_val = prev_sar + af * (ep - prev_sar)

            if trend == 1:
                sar_val = min(sar_val, low.iloc[i-1])
                if i >= 2:
                    sar_val = min(sar_val, low.iloc[i-2])
                if low.iloc[i] < sar_val:
                    trend = -1
                    sar_val = ep
                    ep = low.iloc[i]
                    af = af_start
                else:
                    if high.iloc[i] > ep:
                        ep = high.iloc[i]
                        af = min(af + af_step, af_max)
            else:
                sar_val = max(sar_val, high.iloc[i-1])
                if i >= 2:
                    sar_val = max(sar_val, high.iloc[i-2])
                if high.iloc[i] > sar_val:
                    trend = 1
                    sar_val = ep
                    ep = high.iloc[i]
                    af = af_start
                else:
                    if low.iloc[i] < ep:
                        ep = low.iloc[i]
                        af = min(af + af_step, af_max)

            sar.iloc[i] = sar_val

        return sar

    @staticmethod
    def calc_vwap(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series) -> pd.Series:
        """VWAP - 成交量加权平均价"""
        tp = (high + low + close) / 3
        cum_tp_vol = (tp * volume).cumsum()
        cum_vol = volume.cumsum()
        vwap = cum_tp_vol / cum_vol.replace(0, np.nan)
        return vwap.fillna(close)

    @staticmethod
    def calc_bias(close: pd.Series, period: int = 20) -> pd.Series:
        """BIAS - 乖离率"""
        ma = close.rolling(window=period, min_periods=1).mean()
        bias = (close - ma) / ma * 100
        return bias.fillna(0)

    @staticmethod
    def calc_trix(close: pd.Series, period: int = 12, signal: int = 9) -> Dict[str, pd.Series]:
        """TRIX - 三重指数平滑移动平均"""
        ema1 = close.ewm(span=period, adjust=False).mean()
        ema2 = ema1.ewm(span=period, adjust=False).mean()
        ema3 = ema2.ewm(span=period, adjust=False).mean()
        trix = ema3.pct_change() * 100
        matrix = trix.rolling(window=signal, min_periods=1).mean()
        return {'trix': trix.fillna(0), 'matrix': matrix.fillna(0)}

    @staticmethod
    def calc_dma(close: pd.Series, short_period: int = 10, long_period: int = 50, signal: int = 10) -> Dict[str, pd.Series]:
        """DMA - 平行线差指标"""
        short_ma = close.rolling(window=short_period, min_periods=1).mean()
        long_ma = close.rolling(window=long_period, min_periods=1).mean()
        dma = short_ma - long_ma
        ama = dma.rolling(window=signal, min_periods=1).mean()
        return {'dma': dma, 'ama': ama}

    @staticmethod
    def calc_roc(close: pd.Series, period: int = 12, signal: int = 6) -> Dict[str, pd.Series]:
        """ROC - 变动速率"""
        prev_close = close.shift(period)
        roc = ((close - prev_close) / prev_close.replace(0, np.nan)) * 100
        maroc = roc.rolling(window=signal, min_periods=1).mean()
        return {'roc': roc.fillna(0), 'maroc': maroc.fillna(0)}

    # ===== 指标值获取 =====

    @staticmethod
    def get_indicator_value(df: pd.DataFrame, indicator: str, params: Dict = None) -> Optional[float]:
        """
        获取最新一根K线的指标值

        Args:
            df: K线数据（需包含 open, high, low, close, volume）
            indicator: 指标名称 (MA, EMA, MACD, RSI, KDJ, BOLL, VOLUME, PRICE)
            params: 指标参数 (如 {'period': 20})

        Returns:
            最新指标值，无法计算返回 None
        """
        if df.empty:
            return None

        params = params or {}
        close = df['close']
        latest_idx = len(df) - 1

        try:
            if indicator == 'MA':
                period = int(params.get('period', 20))
                values = close.rolling(window=period, min_periods=1).mean()
                return float(values.iloc[latest_idx])

            elif indicator == 'EMA':
                period = int(params.get('period', 20))
                values = close.ewm(span=period, adjust=False).mean()
                return float(values.iloc[latest_idx])

            elif indicator == 'MACD':
                macd = AlertEvaluator.calc_macd(close)
                part = params.get('part', 'dif')  # dif, dea, histogram
                return float(macd[part].iloc[latest_idx])

            elif indicator == 'RSI':
                period = int(params.get('period', 14))
                values = AlertEvaluator.calc_rsi(close, period)
                return float(values.iloc[latest_idx])

            elif indicator == 'KDJ':
                kdj = AlertEvaluator.calc_kdj(df['high'], df['low'], close)
                part = params.get('part', 'k')  # k, d, j
                return float(kdj[part].iloc[latest_idx])

            elif indicator == 'BOLL':
                boll = AlertEvaluator.calc_boll(close)
                part = params.get('part', 'middle')  # upper, middle, lower
                return float(boll[part].iloc[latest_idx])

            elif indicator == 'VOLUME':
                return float(df['volume'].iloc[latest_idx])

            elif indicator.upper() == 'PRICE':
                return float(close.iloc[latest_idx])

            elif indicator.upper().startswith('MA'):
                # MA5, MA10, MA20, MA60 等
                period = int(params.get('period', 5))
                # 从indicator名称提取周期，如 "ma5" -> 5
                if len(indicator) > 2:
                    try:
                        period = int(indicator[2:])
                    except (ValueError, IndexError):
                        pass
                ma = close.rolling(window=period).mean()
                return float(ma.iloc[latest_idx])

            elif indicator == 'CHANGE_RATE':
                if 'change_rate' in df.columns:
                    return float(df['change_rate'].iloc[latest_idx])
                return float(close.pct_change().iloc[latest_idx] * 100)

            elif indicator == 'TURNOVER_RATE':
                if 'turnover_rate' in df.columns:
                    return float(df['turnover_rate'].iloc[latest_idx])
                return None

            elif indicator == 'ATR':
                period = int(params.get('period', 14))
                atr = AlertEvaluator.calc_atr(df['high'], df['low'], close, period)
                return float(atr.iloc[latest_idx])

            elif indicator == 'OBV':
                obv = AlertEvaluator.calc_obv(close, df['volume'])
                return float(obv.iloc[latest_idx])

            elif indicator == 'WR':
                period = int(params.get('period', 14))
                wr = AlertEvaluator.calc_wr(df['high'], df['low'], close, period)
                return float(wr.iloc[latest_idx])

            elif indicator == 'CCI':
                period = int(params.get('period', 14))
                cci = AlertEvaluator.calc_cci(df['high'], df['low'], close, period)
                return float(cci.iloc[latest_idx])

            elif indicator == 'DMI':
                period = int(params.get('period', 14))
                adx_period = int(params.get('adx_period', 14))
                dmi = AlertEvaluator.calc_dmi(df['high'], df['low'], close, period, adx_period)
                part = params.get('part', 'adx')  # plus_di, minus_di, adx
                return float(dmi[part].iloc[latest_idx])

            elif indicator == 'SAR':
                af_start = float(params.get('af_start', 0.02))
                sar = AlertEvaluator.calc_sar(df['high'], df['low'], close, af_start)
                return float(sar.iloc[latest_idx])

            elif indicator == 'VWAP':
                vwap = AlertEvaluator.calc_vwap(df['high'], df['low'], close, df['volume'])
                return float(vwap.iloc[latest_idx])

            elif indicator == 'BIAS':
                period = int(params.get('period', 20))
                bias = AlertEvaluator.calc_bias(close, period)
                return float(bias.iloc[latest_idx])

            elif indicator == 'TRIX':
                period = int(params.get('period', 12))
                signal = int(params.get('signal', 9))
                trix = AlertEvaluator.calc_trix(close, period, signal)
                part = params.get('part', 'trix')  # trix, matrix
                return float(trix[part].iloc[latest_idx])

            elif indicator == 'DMA':
                short_period = int(params.get('short_period', 10))
                long_period = int(params.get('long_period', 50))
                signal = int(params.get('signal', 10))
                dma = AlertEvaluator.calc_dma(close, short_period, long_period, signal)
                part = params.get('part', 'dma')  # dma, ama
                return float(dma[part].iloc[latest_idx])

            elif indicator == 'ROC':
                period = int(params.get('period', 12))
                signal = int(params.get('signal', 6))
                roc = AlertEvaluator.calc_roc(close, period, signal)
                part = params.get('part', 'roc')  # roc, maroc
                return float(roc[part].iloc[latest_idx])

            else:
                logger.warning(f"Unknown indicator: {indicator}")
                return None

        except Exception as e:
            logger.error(f"Calc indicator {indicator} error: {e}")
            return None

    # ===== 条件评估 =====

    @staticmethod
    def evaluate_condition(current_value: float, operator: str, threshold: float,
                           prev_value: float = None) -> bool:
        """
        评估单个条件

        Args:
            current_value: 当前指标值
            operator: 比较运算符 (>, <, >=, <=, ==, cross_above, cross_below)
            threshold: 阈值
            prev_value: 前一个值（用于 cross 判断）

        Returns:
            是否满足条件
        """
        if current_value is None:
            return False

        if operator == '>':
            return current_value > threshold
        elif operator == '<':
            return current_value < threshold
        elif operator == '>=':
            return current_value >= threshold
        elif operator == '<=':
            return current_value <= threshold
        elif operator == '==':
            return abs(current_value - threshold) < 1e-8
        elif operator == 'cross_above':
            if prev_value is None:
                return False
            return prev_value <= threshold and current_value > threshold
        elif operator == 'cross_below':
            if prev_value is None:
                return False
            return prev_value >= threshold and current_value < threshold
        else:
            logger.warning(f"Unknown operator: {operator}")
            return False

    @staticmethod
    def evaluate_rule(df: pd.DataFrame, conditions: List[Dict], logic: str = 'AND') -> Dict[str, Any]:
        """
        评估一条预警规则的所有条件

        Args:
            df: K线数据
            conditions: 条件列表 [{'indicator': 'MA', 'operator': '>', 'value': '20', 'params': {}}]
            logic: 'AND' 或 'OR'

        Returns:
            {'triggered': bool, 'details': [...]}
        """
        if df.empty or not conditions:
            return {'triggered': False, 'details': []}

        results = []
        for cond in conditions:
            indicator = cond.get('indicator', '')
            operator = cond.get('operator', '>')
            value_str = cond.get('value', '0')
            params = cond.get('params', {})

            # 解析参数字符串 "period:20" → {'period': '20'}
            if isinstance(params, str) and params:
                parsed = {}
                for item in params.split(';'):
                    if ':' in item:
                        k, v = item.split(':', 1)
                        parsed[k.strip()] = v.strip()
                params = parsed

            # 解析条件值
            try:
                threshold = float(value_str)
            except (ValueError, TypeError):
                threshold = 0.0

            # 获取当前值
            current_val = AlertEvaluator.get_indicator_value(df, indicator, params)

            # 获取前一个值（用于 cross 判断）
            prev_val = None
            if operator in ('cross_above', 'cross_below') and len(df) >= 2:
                prev_df = df.iloc[:-1]
                prev_val = AlertEvaluator.get_indicator_value(prev_df, indicator, params)

            # 评估
            met = AlertEvaluator.evaluate_condition(current_val, operator, threshold, prev_val)
            results.append({
                'indicator': indicator,
                'operator': operator,
                'threshold': threshold,
                'current_value': current_val,
                'prev_value': prev_val,
                'met': met
            })

        # 逻辑组合
        if logic == 'AND':
            triggered = all(r['met'] for r in results)
        else:  # OR
            triggered = any(r['met'] for r in results)

        return {'triggered': triggered, 'details': results}
