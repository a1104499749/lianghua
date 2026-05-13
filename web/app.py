"""
Flask Web 应用 - 富途量化分析系统
精美的曲线和外观
"""
import os
import sys
import json
import logging
import numpy as np
from datetime import datetime, timedelta
from flask import Flask, render_template, jsonify, request

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from config import STOCKS, FUTU_HOST, FUTU_PORT, WEB_HOST, WEB_PORT, DB_PATH
from core.futu_client import FutuClient
from core.data_cache import DataCache
from core.backtest_engine import BacktestEngine
from strategies.ma_strategy import backtest_ma_strategy, multi_period_ma_backtest, add_ma_columns
from detectors.anomaly_detector import AnomalyDetector

app = Flask(__name__, template_folder='templates', static_folder='static')
logger = logging.getLogger(__name__)


class NumpyEncoder(json.JSONEncoder):
    """处理 numpy 类型的 JSON 编码器"""
    def default(self, obj):
        if isinstance(obj, np.bool_):
            return bool(obj)
        elif isinstance(obj, (np.integer,)):
            return int(obj)
        elif isinstance(obj, (np.floating,)):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)


def to_json_safe(obj):
    """递归转换 numpy 类型为 Python 原生类型"""
    if isinstance(obj, dict):
        return {k: to_json_safe(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [to_json_safe(i) for i in obj]
    elif isinstance(obj, (np.bool_,)):
        return bool(obj)
    elif isinstance(obj, (np.integer,)):
        return int(obj)
    elif isinstance(obj, (np.floating,)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj


app.json_provider_class = type('NumpyJSONProvider', (app.json_provider_class,), {
    'default': staticmethod(lambda obj: int(obj) if isinstance(obj, np.integer) else float(obj) if isinstance(obj, np.floating) else obj.tolist() if isinstance(obj, np.ndarray) else None)
})

# 覆盖 jsonify 以支持 numpy 类型 - 使用自定义 encoder
import flask.json.provider as _jp
_jp.DefaultJSONProvider.dumps = lambda self, obj, **kwargs: json.dumps(obj, cls=NumpyEncoder, **kwargs)

# 全局实例
futu_client = None
data_cache = None
backtest_engine = BacktestEngine()


def get_client():
    global futu_client
    if futu_client is None:
        futu_client = FutuClient(host=FUTU_HOST, port=FUTU_PORT)
    return futu_client


def get_cache():
    global data_cache
    if data_cache is None:
        data_cache = DataCache(DB_PATH)
    return data_cache


@app.route('/')
def index():
    """主页"""
    return render_template('index.html', stocks=STOCKS)


@app.route('/api/stocks')
def api_stocks():
    """获取股票列表"""
    return jsonify({"stocks": STOCKS})


@app.route('/api/kline/<code>')
def api_kline(code):
    """获取K线数据"""
    kline_type = request.args.get('type', 'day')
    start = request.args.get('start', (datetime.now() - timedelta(days=180)).strftime('%Y-%m-%d'))
    end = request.args.get('end', datetime.now().strftime('%Y-%m-%d'))

    kl_map = {
        "1m": "K_1M", "5m": "K_5M", "15m": "K_15M", "30m": "K_30M",
        "60m": "K_60M", "day": "K_DAY", "week": "K_WEEK", "month": "K_MON"
    }
    ktype = kl_map.get(kline_type, "K_DAY")

    # 先查缓存
    cache = get_cache()
    cached = cache.get_cached_kline(code, ktype, start, end)

    if not cached.empty:
        data = cached.to_dict('records')
        return jsonify({"code": code, "type": kline_type, "data": data, "source": "cache"})

    # 从 Futu API 获取
    try:
        client = get_client()
        ok, df = client.get_history_kline(code, start=start, end=end, ktype=ktype)
        if ok and not df.empty:
            cache.save_kline(code, ktype, df)
            data = df.to_dict('records')
            return jsonify({"code": code, "type": kline_type, "data": data, "source": "api"})
    except Exception as e:
        logger.error(f"Fetch kline error: {e}")

    return jsonify({"code": code, "type": kline_type, "data": [], "error": "No data available"})


@app.route('/api/kline/<code>/with_ma')
def api_kline_with_ma(code):
    """获取带均线的K线数据"""
    kline_type = request.args.get('type', 'day')
    ma_type = request.args.get('ma_type', 'EMA')
    periods = request.args.get('periods', '10,20,30,60')
    period_list = [int(p) for p in periods.split(',')]

    start = request.args.get('start', (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d'))
    end = request.args.get('end', datetime.now().strftime('%Y-%m-%d'))

    kl_map = {
        "1m": "K_1M", "5m": "K_5M", "15m": "K_15M", "30m": "K_30M",
        "60m": "K_60M", "day": "K_DAY", "week": "K_WEEK", "month": "K_MON"
    }
    ktype = kl_map.get(kline_type, "K_DAY")

    cache = get_cache()
    cached = cache.get_cached_kline(code, ktype, start, end)

    if cached.empty:
        try:
            client = get_client()
            ok, df = client.get_history_kline(code, start=start, end=end, ktype=ktype)
            if ok and not df.empty:
                cache.save_kline(code, ktype, df)
                cached = cache.get_cached_kline(code, ktype, start, end)
        except Exception as e:
            return jsonify({"error": str(e)})

    if cached.empty:
        return jsonify({"code": code, "data": []})

    # 添加均线
    result = add_ma_columns(cached, period_list, ma_type)
    data = result.to_dict('records')

    return jsonify({
        "code": code,
        "type": kline_type,
        "ma_type": ma_type,
        "periods": period_list,
        "data": data
    })


@app.route('/api/backtest/<code>')
def api_backtest(code):
    """运行回测"""
    strategy = request.args.get('strategy', 'ma_cross')
    kline_type = request.args.get('type', 'day')
    fast = int(request.args.get('fast', 10))
    slow = int(request.args.get('slow', 30))
    ma_type = request.args.get('ma_type', 'EMA')

    kl_map = {
        "1m": "K_1M", "5m": "K_5M", "15m": "K_15M", "30m": "K_30M",
        "60m": "K_60M", "day": "K_DAY", "week": "K_WEEK", "month": "K_MON"
    }
    ktype = kl_map.get(kline_type, "K_DAY")

    cache = get_cache()
    start = request.args.get('start', '2020-01-01')
    end = request.args.get('end', datetime.now().strftime('%Y-%m-%d'))
    df = cache.get_cached_kline(code, ktype, start, end)

    if df.empty:
        return jsonify({"error": "No data. Please fetch kline data first."})

    if strategy == 'ma_cross':
        result = backtest_ma_strategy(df, fast, slow, ma_type)
    elif strategy == 'multi_ma':
        results = multi_period_ma_backtest(df, ma_type=ma_type)
        return jsonify(to_json_safe({"strategy": "multi_ma", "code": code, "results": results}))
    else:
        return jsonify({"error": f"Unknown strategy: {strategy}"})

    # 保存结果
    cache.save_backtest_result(
        strategy=result.get('strategy', ''),
        code=code, kline_type=kline_type,
        total_trades=result.get('total_trades', 0),
        win_trades=result.get('win_trades', 0),
        win_rate=result.get('win_rate', 0),
        total_return=result.get('total_return', 0),
        max_drawdown=result.get('max_drawdown', 0),
        sharpe_ratio=result.get('sharpe_ratio', 0),
        params=json.dumps({"fast": fast, "slow": slow, "ma_type": ma_type})
    )

    return jsonify(to_json_safe(result))


@app.route('/api/anomaly/<code>')
def api_anomaly(code):
    """异常检测"""
    kline_type = request.args.get('type', 'day')
    vol_mult = float(request.args.get('vol_mult', 3.0))
    price_thresh = float(request.args.get('price_thresh', 0.05))

    kl_map = {
        "1m": "K_1M", "5m": "K_5M", "15m": "K_15M", "30m": "K_30M",
        "60m": "K_60M", "day": "K_DAY", "week": "K_WEEK", "month": "K_MON"
    }
    ktype = kl_map.get(kline_type, "K_DAY")

    cache = get_cache()
    start = (datetime.now() - timedelta(days=180)).strftime('%Y-%m-%d')
    end = datetime.now().strftime('%Y-%m-%d')
    df = cache.get_cached_kline(code, ktype, start, end)

    if df.empty:
        return jsonify({"error": "No data available"})

    detector = AnomalyDetector(
        volume_multiplier=vol_mult,
        price_change_threshold=price_thresh
    )
    anomalies = detector.detect_all(df, kline_type=ktype, code=code)

    return jsonify({
        "code": code,
        "type": kline_type,
        "anomalies": anomalies,
        "count": len(anomalies)
    })


@app.route('/api/capital_flow/<code>')
def api_capital_flow(code):
    """获取资金流数据"""
    period = request.args.get('period', 'DAY')
    start = request.args.get('start', (datetime.now() - timedelta(days=90)).strftime('%Y-%m-%d'))
    end = request.args.get('end', datetime.now().strftime('%Y-%m-%d'))

    cache = get_cache()
    cached = cache.get_cached_capital_flow(code, period, start, end)

    if not cached.empty:
        return jsonify({"code": code, "data": cached.to_dict('records'), "source": "cache"})

    try:
        client = get_client()
        ok, df = client.get_capital_flow(code, period_type=period, start=start, end=end)
        if ok and not df.empty:
            cache.save_capital_flow(code, period, df)
            return jsonify({"code": code, "data": df.to_dict('records'), "source": "api"})
    except Exception as e:
        return jsonify({"error": str(e)})

    return jsonify({"code": code, "data": []})


@app.route('/api/anomaly_detail/<code>')
def api_anomaly_detail(code):
    """获取异常事件详情（含上下文数据）"""
    anomaly_time = request.args.get('time', '')
    kline_type = request.args.get('type', 'day')

    kl_map = {
        "1m": "K_1M", "5m": "K_5M", "15m": "K_15M", "30m": "K_30M",
        "60m": "K_60M", "day": "K_DAY", "week": "K_WEEK", "month": "K_MON"
    }
    ktype = kl_map.get(kline_type, "K_DAY")

    cache = get_cache()
    start = (datetime.now() - timedelta(days=180)).strftime('%Y-%m-%d')
    end = datetime.now().strftime('%Y-%m-%d')

    kline_df = cache.get_cached_kline(code, ktype, start, end)
    capital_df = cache.get_cached_capital_flow(code, "DAY", start, end)

    if kline_df.empty:
        return jsonify({"error": "No data"})

    detector = AnomalyDetector()
    anomalies = detector.detect_all(kline_df, capital_df, ktype, code)

    # 找到指定时间的异常
    target_anomaly = None
    for a in anomalies:
        if a.get('time', '')[:16] == anomaly_time[:16]:
            target_anomaly = a
            break

    if not target_anomaly:
        return jsonify({"error": "Anomaly not found"})

    context = detector.find_anomaly_context(target_anomaly, kline_df, capital_df)
    return jsonify(context)


@app.route('/api/backtest_results')
def api_backtest_results():
    """查询历史回测结果"""
    strategy = request.args.get('strategy', None)
    code = request.args.get('code', None)
    cache = get_cache()
    df = cache.get_backtest_results(strategy, code)
    return jsonify({"results": df.to_dict('records') if not df.empty else []})


def create_app():
    """创建 Flask 应用"""
    return app


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    app.run(host=WEB_HOST, port=WEB_PORT, debug=True)
