"""
技术指标计算 API
- 叠加指标: MA, EMA, BOLL, SAR, VWAP
- 独立指标: MACD, RSI, KDJ, ATR, OBV, WR, CCI, DMI, BIAS, TRIX, DMA, ROC
- 统一接口 /api/indicator/<code>
"""
import numpy as np
import pandas as pd
import logging
from flask import Blueprint, request, jsonify
from alerts.alert_evaluator import AlertEvaluator
from .api_utils import api_success, api_error, ApiErrorCode

logger = logging.getLogger(__name__)
indicator_bp = Blueprint('indicators', __name__)

evaluator = AlertEvaluator()

# 全局缓存实例，由app.py初始化时设置
_cache = None


def set_cache(cache):
    """设置缓存实例，由app.py调用"""
    global _cache
    _cache = cache


def get_cache():
    """获取缓存实例"""
    return _cache


def _to_records(series: pd.Series, time_series: pd.Series) -> list:
    """将 Series 转换为前端需要的 [{time_key, value}] 格式"""
    records = []
    for i in range(len(series)):
        val = series.iloc[i]
        if pd.notna(val):
            records.append({
                'time_key': str(time_series.iloc[i]),
                'value': round(float(val), 4)
            })
    return records


@indicator_bp.route('/api/indicator/<code>')
def get_indicators(code):
    """
    获取技术指标数据

    Query params:
        type: K线周期 (day, week, 1m, 5m, etc.)
        indicators: 逗号分隔的指标名 (MA,EMA,BOLL,MACD,RSI,KDJ)
        params: 指标参数 (MA:10,20,30;MACD:12,26,9)

    Response:
        {
            "indicators": {
                "MA": {"10": [{time_key, value}], "20": [...]},
                "MACD": {"dif": [...], "dea": [...], "histogram": [...]},
                ...
            }
        }
    """
    kline_type = request.args.get('type', 'day')
    indicators_str = request.args.get('indicators', '')
    params_str = request.args.get('params', '')

    if not indicators_str:
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "No indicators specified"))

    # 使用模块级缓存
    cache = get_cache()
    if cache is None:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, "Cache not initialized"))

    kl_map = {
        "1m": "K_1M", "3m": "K_3M", "5m": "K_5M", "10m": "K_10M",
        "15m": "K_15M", "30m": "K_30M", "60m": "K_60M", "120m": "K_120M",
        "day": "K_DAY", "week": "K_WEEK", "month": "K_MON",
        "quarter": "K_QUARTER", "year": "K_YEAR",
    }
    ktype = kl_map.get(kline_type, "K_DAY")
    df = cache.get_cached_kline(code, ktype)

    if df.empty:
        return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, "No kline data"))

    # 解析指标列表
    indicator_list = [s.strip() for s in indicators_str.split(',') if s.strip()]

    # 解析参数
    params_map = {}
    if params_str:
        for item in params_str.split(';'):
            if ':' in item:
                key, vals = item.split(':', 1)
                params_map[key.strip()] = [v.strip() for v in vals.split(',')]

    result = {}
    close = df['close']
    time_key = df['time_key'] if 'time_key' in df.columns else pd.Series(range(len(df)))

    for ind in indicator_list:
        try:
            if ind == 'MA':
                periods = params_map.get('MA', ['5', '10', '20', '60'])
                ma_data = {}
                for p in periods:
                    period = int(p)
                    values = evaluator.calc_sma(close, period)
                    ma_data[str(period)] = _to_records(values, time_key)
                result['MA'] = ma_data

            elif ind == 'EMA':
                periods = params_map.get('EMA', ['10', '20', '30'])
                ema_data = {}
                for p in periods:
                    period = int(p)
                    values = evaluator.calc_ema(close, period)
                    ema_data[str(period)] = _to_records(values, time_key)
                result['EMA'] = ema_data

            elif ind == 'BOLL':
                p = int(params_map.get('BOLL', ['20'])[0])
                std_dev = float(params_map.get('BOLL_STD', ['2.0'])[0])
                boll = evaluator.calc_boll(close, p, std_dev)
                result['BOLL'] = {
                    'upper': _to_records(boll['upper'], time_key),
                    'middle': _to_records(boll['middle'], time_key),
                    'lower': _to_records(boll['lower'], time_key),
                }

            elif ind == 'MACD':
                fast = int(params_map.get('MACD', ['12', '26', '9'])[0])
                slow = int(params_map.get('MACD', ['12', '26', '9'])[1])
                signal = int(params_map.get('MACD', ['12', '26', '9'])[2])
                macd = evaluator.calc_macd(close, fast, slow, signal)
                result['MACD'] = {
                    'dif': _to_records(macd['dif'], time_key),
                    'dea': _to_records(macd['dea'], time_key),
                    'histogram': _to_records(macd['histogram'], time_key),
                }

            elif ind == 'RSI':
                period = int(params_map.get('RSI', ['14'])[0])
                rsi = evaluator.calc_rsi(close, period)
                result['RSI'] = {
                    str(period): _to_records(rsi, time_key)
                }

            elif ind == 'KDJ':
                kdj = evaluator.calc_kdj(df['high'], df['low'], close)
                result['KDJ'] = {
                    'k': _to_records(kdj['k'], time_key),
                    'd': _to_records(kdj['d'], time_key),
                    'j': _to_records(kdj['j'], time_key),
                }

            elif ind == 'ATR':
                period = int(params_map.get('ATR', ['14'])[0])
                atr = evaluator.calc_atr(df['high'], df['low'], close, period)
                result['ATR'] = {str(period): _to_records(atr, time_key)}

            elif ind == 'OBV':
                obv = evaluator.calc_obv(close, df['volume'])
                result['OBV'] = {'obv': _to_records(obv, time_key)}

            elif ind == 'WR':
                period = int(params_map.get('WR', ['14'])[0])
                wr = evaluator.calc_wr(df['high'], df['low'], close, period)
                result['WR'] = {str(period): _to_records(wr, time_key)}

            elif ind == 'CCI':
                period = int(params_map.get('CCI', ['14'])[0])
                cci = evaluator.calc_cci(df['high'], df['low'], close, period)
                result['CCI'] = {str(period): _to_records(cci, time_key)}

            elif ind == 'DMI':
                period = int(params_map.get('DMI', ['14'])[0])
                adx_period = int(params_map.get('DMI_ADX', ['14'])[0])
                dmi = evaluator.calc_dmi(df['high'], df['low'], close, period, adx_period)
                result['DMI'] = {
                    'plus_di': _to_records(dmi['plus_di'], time_key),
                    'minus_di': _to_records(dmi['minus_di'], time_key),
                    'adx': _to_records(dmi['adx'], time_key),
                }

            elif ind == 'SAR':
                af_start = float(params_map.get('SAR', ['0.02'])[0])
                sar = evaluator.calc_sar(df['high'], df['low'], close, af_start)
                result['SAR'] = {'sar': _to_records(sar, time_key)}

            elif ind == 'VWAP':
                vwap = evaluator.calc_vwap(df['high'], df['low'], close, df['volume'])
                result['VWAP'] = {'vwap': _to_records(vwap, time_key)}

            elif ind == 'BIAS':
                period = int(params_map.get('BIAS', ['20'])[0])
                bias = evaluator.calc_bias(close, period)
                result['BIAS'] = {str(period): _to_records(bias, time_key)}

            elif ind == 'TRIX':
                period = int(params_map.get('TRIX', ['12'])[0])
                signal = int(params_map.get('TRIX_SIGNAL', ['9'])[0])
                trix = evaluator.calc_trix(close, period, signal)
                result['TRIX'] = {
                    'trix': _to_records(trix['trix'], time_key),
                    'matrix': _to_records(trix['matrix'], time_key),
                }

            elif ind == 'DMA':
                short_p = int(params_map.get('DMA', ['10', '50', '10'])[0])
                long_p = int(params_map.get('DMA', ['10', '50', '10'])[1])
                signal = int(params_map.get('DMA', ['10', '50', '10'])[2])
                dma = evaluator.calc_dma(close, short_p, long_p, signal)
                result['DMA'] = {
                    'dma': _to_records(dma['dma'], time_key),
                    'ama': _to_records(dma['ama'], time_key),
                }

            elif ind == 'ROC':
                period = int(params_map.get('ROC', ['12'])[0])
                signal = int(params_map.get('ROC_SIGNAL', ['6'])[0])
                roc = evaluator.calc_roc(close, period, signal)
                result['ROC'] = {
                    'roc': _to_records(roc['roc'], time_key),
                    'maroc': _to_records(roc['maroc'], time_key),
                }

        except Exception as e:
            logger.error(f"Calc indicator {ind} error: {e}")
            result[ind] = {'error': str(e)}

    return jsonify(api_success({"stock_code": code, "indicators": result}))
