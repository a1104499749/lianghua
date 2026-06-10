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

from config import STOCKS, FUTU_HOST, FUTU_PORT, WEB_HOST, WEB_PORT, DB_PATH, load_stocks
from core.futu_client import FutuClient
from core.data_cache import DataCache
from core.backtest_engine import BacktestEngine
from core.scheduler import scheduler
from strategies.ma_strategy import backtest_ma_strategy, multi_period_ma_backtest, add_ma_columns
from detectors.anomaly_detector import AnomalyDetector
from detectors.industry_analyzer import IndustryAnalyzer
from web.ws import init_websocket, broadcast_progress, broadcast_anomaly, broadcast_backtest_result, broadcast_alert, get_client_count

app = Flask(__name__, template_folder='templates', static_folder='static', static_url_path='/static')
logger = logging.getLogger(__name__)

# 注册 API 蓝图
from web.api.indicators import indicator_bp
from web.api.alerts import alert_bp, set_alert_engine
from web.api.stats import stats_bp, set_stats_deps
from web.api.data_ops import data_ops_bp, set_data_ops_deps
from web.api.risk import risk_bp
from web.api.factors import factors_bp, set_factors_cache
from web.api.trade_records import trade_records_bp, set_trade_cache
from web.api.finance import finance_bp, set_finance_deps
app.register_blueprint(indicator_bp)
app.register_blueprint(alert_bp)
app.register_blueprint(stats_bp)
app.register_blueprint(data_ops_bp)
app.register_blueprint(risk_bp)
app.register_blueprint(factors_bp)
app.register_blueprint(trade_records_bp)
app.register_blueprint(finance_bp)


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


# 使用标准JSON编码器处理numpy类型
import json
from flask.json.provider import DefaultJSONProvider

class NumpyJSONProvider(DefaultJSONProvider):
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)

app.json_provider_class = NumpyJSONProvider
app.json = NumpyJSONProvider(app)

# 使用自定义 JSON 编码器处理 numpy 类型
from flask import jsonify as flask_jsonify

def jsonify(*args, **kwargs):
    """自定义 jsonify，支持 numpy 类型"""
    return flask_jsonify(*[to_json_safe(arg) for arg in args], **{k: to_json_safe(v) for k, v in kwargs.items()})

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
        # 设置indicators模块的缓存
        from web.api.indicators import set_cache
        set_cache(data_cache)
        # 设置factors模块的缓存
        set_factors_cache(data_cache)
        # 设置trade_records模块的缓存
        set_trade_cache(data_cache)
    return data_cache


@app.route('/')
def index():
    """主页"""
    return app.send_static_file('index.html')


@app.route('/api/stocks')
def api_stocks():
    """获取股票列表（动态加载）"""
    stocks = load_stocks()
    return jsonify({"stocks": stocks})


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
    
    # 处理时间范围参数
    time_range = request.args.get('time_range', '1y')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    # 根据时间范围计算起始日期
    range_map = {
        '30d': 30,
        '90d': 90,
        '1y': 365,
        '3y': 1095,
        '5y': 1825,
        '10y': 3650
    }
    
    if start_date and end_date:
        start = start_date
        end = end_date
    else:
        days = range_map.get(time_range, 365)
        start = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        end = datetime.now().strftime('%Y-%m-%d')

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
    
    # Start progress
    broadcast_progress({
        "task_id": "backtest",
        "progress": 0,
        "detail": f"准备回测 {code}...",
        "status": "running"
    })
    
    df = cache.get_cached_kline(code, ktype, start, end)

    if df.empty:
        broadcast_progress({
            "task_id": "backtest",
            "progress": 0,
            "detail": "无数据，请先获取K线数据",
            "status": "error"
        })
        return jsonify({"error": "No data. Please fetch kline data first."})

    # Progress: 20% - data loaded
    broadcast_progress({
        "task_id": "backtest",
        "progress": 20,
        "detail": f"数据加载完成，共 {len(df)} 条K线",
        "status": "running"
    })

    if strategy == 'ma_cross':
        # Progress: 30% - starting strategy
        broadcast_progress({
            "task_id": "backtest",
            "progress": 30,
            "detail": "运行MA均线交叉策略...",
            "status": "running"
        })
        result = backtest_ma_strategy(df, fast, slow, ma_type)
        
        # Progress: 80% - strategy completed
        broadcast_progress({
            "task_id": "backtest",
            "progress": 80,
            "detail": "策略计算完成，正在保存结果...",
            "status": "running"
        })
    elif strategy == 'multi_ma':
        broadcast_progress({
            "task_id": "backtest",
            "progress": 30,
            "detail": "运行多周期MA策略...",
            "status": "running"
        })
        results = multi_period_ma_backtest(df, ma_type=ma_type)
        
        broadcast_progress({
            "task_id": "backtest",
            "progress": 100,
            "detail": "多周期MA回测完成",
            "status": "done"
        })
        return jsonify(to_json_safe({"strategy": "multi_ma", "code": code, "results": results}))
    else:
        broadcast_progress({
            "task_id": "backtest",
            "progress": 0,
            "detail": f"未知策略: {strategy}",
            "status": "error"
        })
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

    # Progress: 90% - saved
    broadcast_progress({
        "task_id": "backtest",
        "progress": 90,
        "detail": "结果已保存，正在推送...",
        "status": "running"
    })

    # 实时推送回测结果
    broadcast_backtest_result(code, result)

    # Progress: 100% - done
    broadcast_progress({
        "task_id": "backtest",
        "progress": 100,
        "detail": "回测完成",
        "status": "done"
    })

    return jsonify(to_json_safe(result))


@app.route('/api/backtest_all', methods=['POST'])
def api_backtest_all():
    """批量回测所有股票"""
    data = request.get_json() or {}
    strategy = data.get('strategy', 'ma_cross')
    kline_type = data.get('kline_type', 'K_DAY')
    params = data.get('params', {})
    
    kl_map = {
        "K_1M": "K_1M", "K_5M": "K_5M", "K_15M": "K_15M", "K_30M": "K_30M",
        "K_60M": "K_60M", "K_DAY": "K_DAY", "K_WEEK": "K_WEEK", "K_MON": "K_MON"
    }
    ktype = kl_map.get(kline_type, "K_DAY")
    
    cache = get_cache()
    total_stocks = len(STOCKS)
    current_count = 0
    
    # Start progress
    broadcast_progress({
        "task_id": "backtest_all",
        "progress": 0,
        "detail": f"开始批量回测，共 {total_stocks} 只股票...",
        "status": "running"
    })
    
    results = {}
    for name, info in STOCKS.items():
        code = info['code']
        current_count += 1
        progress = int(current_count / total_stocks * 100)
        
        broadcast_progress({
            "task_id": "backtest_all",
            "progress": progress,
            "detail": f"回测 {name} ({code}) [{current_count}/{total_stocks}]",
            "status": "running"
        })
        
        try:
            df = cache.get_cached_kline(code, ktype)
            if df.empty:
                results[code] = {"error": "无数据"}
                continue
            
            if strategy == 'ma_cross':
                short_window = params.get('short_window', 5)
                long_window = params.get('long_window', 20)
                result = backtest_ma_strategy(df, short_window, long_window, 'EMA')
                results[code] = result
                
                # 保存结果
                cache.save_backtest_result(
                    code=code,
                    strategy='ma_cross',
                    params={'short_window': short_window, 'long_window': long_window},
                    result=result
                )
                
                # 实时推送单个结果
                broadcast_backtest_result(code, result)
                
        except Exception as e:
            results[code] = {"error": str(e)}
    
    # Complete
    broadcast_progress({
        "task_id": "backtest_all",
        "progress": 100,
        "detail": f"批量回测完成，共处理 {total_stocks} 只股票",
        "status": "done"
    })
    
    return jsonify({
        "code": 0,
        "total": total_stocks,
        "results": to_json_safe(results)
    })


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

    # 实时推送异常事件
    for anomaly in anomalies:
        broadcast_anomaly(code, anomaly)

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


# ===== 行业联动分析 API =====

@app.route('/api/industry/<code>')
def api_industry_analysis(code):
    """获取股票的行业板块信息和龙头/跟随分析"""
    cache = get_cache()

    # 1. 获取股票所属板块
    client = get_client()
    try:
        ok, plate_df = client.get_owner_plate([code])
        if ok and not plate_df.empty:
            cache.save_plate_info(code, plate_df)
    except Exception as e:
        logger.warning(f"Get owner plate error: {e}")
        plate_df = cache.get_stock_plates(code)
    else:
        plate_df = cache.get_stock_plates(code)

    if plate_df.empty:
        return jsonify({"code": code, "plates": [], "error": "未找到板块信息"})

    plates = plate_df.to_dict('records')

    # 2. 获取板块成分股（第一个板块）
    plate_code = plates[0].get('plate_code', '')
    plate_name = plates[0].get('plate_name', '')

    try:
        ok, stock_df = client.get_plate_stock(plate_code)
        if ok and not stock_df.empty:
            cache.save_plate_stock_list(plate_code, stock_df)
    except Exception as e:
        logger.warning(f"Get plate stock error: {e}")
        stock_df = cache.get_plate_stock_list(plate_code)
    else:
        stock_df = cache.get_plate_stock_list(plate_code)

    stock_list = stock_df.to_dict('records') if not stock_df.empty else []

    return jsonify(to_json_safe({
        "code": code,
        "plates": plates,
        "plate_code": plate_code,
        "plate_name": plate_name,
        "stock_count": len(stock_list),
        "stocks": stock_list[:20],  # 只返回前20只
    }))


@app.route('/api/industry/<code>/analysis')
def api_industry_leader_analysis(code):
    """运行龙头/跟随分析和板块放量对比"""
    cache = get_cache()

    # 获取板块信息
    plate_df = cache.get_stock_plates(code)
    if plate_df.empty:
        try:
            client = get_client()
            ok, plate_df = client.get_owner_plate([code])
            if ok and not plate_df.empty:
                cache.save_plate_info(code, plate_df)
        except Exception:
            pass
        plate_df = cache.get_stock_plates(code)

    if plate_df.empty:
        return jsonify({"error": "未找到板块信息，请先获取板块数据"})

    plate_code = plate_df.iloc[0]['plate_code']

    # 获取成分股列表
    stock_list_df = cache.get_plate_stock_list(plate_code)
    if stock_list_df.empty:
        try:
            client = get_client()
            ok, stock_list_df = client.get_plate_stock(plate_code)
            if ok and not stock_list_df.empty:
                cache.save_plate_stock_list(plate_code, stock_list_df)
        except Exception:
            pass
        stock_list_df = cache.get_plate_stock_list(plate_code)

    if stock_list_df.empty:
        return jsonify({"error": "无法获取板块成分股"})

    # 获取目标股票K线
    target_kline = cache.get_cached_kline(code, "K_DAY")
    if target_kline.empty:
        return jsonify({"error": "目标股票无K线数据，请先获取数据"})

    # 获取目标股票资金流
    target_capital = cache.get_cached_capital_flow(code, "DAY")

    # 获取成分股K线（取前5只）
    industry_klines = {}
    industry_capitals = {}
    stock_col = 'stock_code' if 'stock_code' in stock_list_df.columns else 'code'
    member_codes = stock_list_df[stock_col].head(5).tolist()

    for member_code in member_codes:
        if member_code == code:
            continue
        member_kline = cache.get_cached_kline(member_code, "K_DAY")
        if not member_kline.empty:
            industry_klines[member_code] = member_kline
        member_capital = cache.get_cached_capital_flow(member_code, "DAY")
        if not member_capital.empty:
            industry_capitals[member_code] = member_capital

    if not industry_klines:
        return jsonify({
            "code": code,
            "plate_code": plate_code,
            "error": "成分股无K线数据，请先批量获取数据",
            "member_codes": member_codes,
        })

    # 运行分析
    analyzer = IndustryAnalyzer()
    leader_result = analyzer.analyze_leader_follower(
        target_kline, industry_klines, target_capital, industry_capitals
    )
    volume_result = analyzer.get_industry_volume_comparison(target_kline, industry_klines)

    result = {
        "code": code,
        "plate_code": plate_code,
        "plate_name": plate_df.iloc[0].get('plate_name', ''),
        "leader_analysis": leader_result,
        "volume_comparison": volume_result,
        "analyzed_members": list(industry_klines.keys()),
    }

    # 缓存结果
    cache.save_industry_analysis(code, plate_code, json.dumps(result, default=str))

    return jsonify(to_json_safe(result))


@app.route('/api/industry/<code>/volume')
def api_industry_volume(code):
    """板块放量对比（快速接口）"""
    cache = get_cache()

    plate_df = cache.get_stock_plates(code)
    if plate_df.empty:
        return jsonify({"error": "无板块数据"})

    plate_code = plate_df.iloc[0]['plate_code']
    stock_list_df = cache.get_plate_stock_list(plate_code)

    target_kline = cache.get_cached_kline(code, "K_DAY")
    if target_kline.empty:
        return jsonify({"error": "无K线数据"})

    industry_klines = {}
    stock_col = 'stock_code' if 'stock_code' in stock_list_df.columns else 'code'
    for member_code in stock_list_df[stock_col].head(10).tolist():
        if member_code == code:
            continue
        kline = cache.get_cached_kline(member_code, "K_DAY")
        if not kline.empty:
            industry_klines[member_code] = kline

    analyzer = IndustryAnalyzer()
    result = analyzer.get_industry_volume_comparison(target_kline, industry_klines)
    return jsonify(to_json_safe(result))


# ===== 多周期联合分析 API =====

@app.route('/api/multi_period/<code>')
def api_multi_period(code):
    """多周期联合分析"""
    cache = get_cache()

    try:
        from core.multi_period import MultiPeriodAnalyzer
        analyzer = MultiPeriodAnalyzer(cache)
        result = analyzer.analyze(code)
        return jsonify(to_json_safe(result))
    except ImportError:
        return jsonify({"error": "multi_period module not available yet"})
    except Exception as e:
        logger.error(f"Multi period analysis error: {e}")
        return jsonify({"error": str(e)})


# ===== 策略优化 API =====

@app.route('/api/optimize/<code>')
def api_optimize(code):
    """策略参数优化"""
    strategy = request.args.get('strategy', 'ma_cross')
    kline_type = request.args.get('type', 'day')
    metric = request.args.get('metric', 'custom')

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
        return jsonify({"error": "No data available. Please fetch kline data first."})

    try:
        from strategies.strategy_optimizer import StrategyOptimizer
        optimizer = StrategyOptimizer(BacktestEngine())

        if strategy == 'ma_cross':
            result = optimizer.optimize_ma_cross(df, metric=metric)
        elif strategy == 'volume':
            result = optimizer.optimize_volume_strategy(df, metric=metric)
        else:
            return jsonify({"error": f"Unknown strategy: {strategy}"})

        # 保存最优结果
        best = result.get('best_result', {})
        if best:
            cache.save_backtest_result(
                strategy=f"OPT_{strategy}",
                code=code, kline_type=kline_type,
                total_trades=best.get('total_trades', 0),
                win_trades=best.get('win_trades', 0),
                win_rate=best.get('win_rate', 0),
                total_return=best.get('total_return', 0),
                max_drawdown=best.get('max_drawdown', 0),
                sharpe_ratio=best.get('sharpe_ratio', 0),
                params=json.dumps(result.get('best_params', {}))
            )

        return jsonify(to_json_safe(result))
    except ImportError:
        return jsonify({"error": "strategy_optimizer module not available yet"})
    except Exception as e:
        logger.error(f"Optimization error: {e}")
        return jsonify({"error": str(e)})


# ===== 批量数据获取 API =====

@app.route('/api/fetch_all', methods=['GET', 'POST'])
def api_fetch_all():
    """批量获取所有股票的K线和资金流数据"""
    if request.method == 'POST':
        data = request.get_json() or {}
        kline_type = data.get('kline_types', ['K_DAY'])[0].lower().replace('k_', '')
        start = data.get('start', (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d'))
        end = data.get('end', datetime.now().strftime('%Y-%m-%d'))
    else:
        kline_type = request.args.get('type', 'day')
        start = request.args.get('start', (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d'))
        end = request.args.get('end', datetime.now().strftime('%Y-%m-%d'))

    kl_map = {
        "day": "K_DAY", "week": "K_WEEK", "month": "K_MON"
    }
    ktype = kl_map.get(kline_type, "K_DAY")

    cache = get_cache()
    results = {}
    total_stocks = len(STOCKS)
    current_count = 0

    # Start progress
    broadcast_progress({
        "task_id": "data_fetch",
        "progress": 0,
        "current": 0,
        "total": total_stocks,
        "detail": "开始获取数据...",
        "status": "running"
    })

    for name, info in STOCKS.items():
        code = info['a_share']
        current_count += 1
        progress = int((current_count / total_stocks) * 100)
        
        # Update progress
        broadcast_progress({
            "task_id": "data_fetch",
            "progress": progress,
            "current": current_count,
            "total": total_stocks,
            "detail": f"正在获取 {name} ({code})...",
            "status": "running"
        })
        
        try:
            # K线
            cached = cache.get_cached_kline(code, ktype, start, end)
            if cached.empty:
                client = get_client()
                ok, df = client.get_history_kline(code, start=start, end=end, ktype=ktype)
                if ok and not df.empty:
                    cache.save_kline(code, ktype, df)
                    results[code] = {"kline": len(df), "source": "api"}
                else:
                    results[code] = {"kline": 0, "error": "api failed"}
            else:
                results[code] = {"kline": len(cached), "source": "cache"}

            # 资金流
            cap_cached = cache.get_cached_capital_flow(code, "DAY", start, end)
            if cap_cached.empty:
                try:
                    client = get_client()
                    ok, cap_df = client.get_capital_flow(code, period_type="DAY", start=start, end=end)
                    if ok and not cap_df.empty:
                        cache.save_capital_flow(code, "DAY", cap_df)
                        results[code]["capital_flow"] = len(cap_df)
                except Exception:
                    results[code]["capital_flow"] = 0
            else:
                results[code]["capital_flow"] = len(cap_cached)
        except Exception as e:
            results[code] = {"error": str(e)}

    # Complete progress
    broadcast_progress({
        "task_id": "data_fetch",
        "progress": 100,
        "current": total_stocks,
        "total": total_stocks,
        "detail": "数据获取完成",
        "status": "done"
    })

    return jsonify(to_json_safe({"results": results}))


# ===== WebSocket & 调度器 API =====

@app.route('/api/ws/status')
def api_ws_status():
    """WebSocket 连接状态"""
    return jsonify({"connected_clients": get_client_count()})


@app.route('/api/scheduler/tasks')
def api_scheduler_tasks():
    """列出所有调度任务"""
    return jsonify({"tasks": scheduler.list_tasks()})


@app.route('/api/scheduler/start', methods=['POST'])
def api_scheduler_start():
    """启动调度器"""
    scheduler.start()
    return jsonify({"status": "started"})


@app.route('/api/scheduler/stop', methods=['POST'])
def api_scheduler_stop():
    """停止调度器"""
    scheduler.stop()
    return jsonify({"status": "stopped"})


@app.route('/api/scheduler/task', methods=['POST'])
def api_scheduler_add_task():
    """添加定时任务"""
    data = request.get_json(silent=True) or {}
    task_id = data.get('task_id')
    task_type = data.get('task_type', 'interval')

    if not task_id:
        return jsonify({"error": "task_id is required"}), 400

    # 根据任务类型映射执行函数
    task_func_map = {
        'data_sync': _task_data_sync,
        'anomaly_detect': _task_anomaly_detect,
        'backtest': _task_backtest,
    }

    func_name = data.get('func', task_id)
    func = task_func_map.get(func_name)
    if not func:
        return jsonify({"error": f"Unknown task function: {func_name}"}), 400

    if task_type == 'interval':
        interval = data.get('interval_seconds', 3600)
        scheduler.add_interval_task(task_id, func, interval)
    elif task_type == 'daily':
        hour = data.get('hour', 9)
        minute = data.get('minute', 30)
        scheduler.add_daily_task(task_id, func, hour, minute)
    else:
        return jsonify({"error": f"Unknown task_type: {task_type}"}), 400

    return jsonify({"status": "added", "task_id": task_id})


@app.route('/api/scheduler/task/<task_id>', methods=['DELETE'])
def api_scheduler_remove_task(task_id):
    """删除调度任务"""
    ok = scheduler.remove_task(task_id)
    if ok:
        return jsonify({"status": "removed", "task_id": task_id})
    return jsonify({"error": "task not found"}), 404


# ===== 内置调度任务函数 =====

def _task_data_sync():
    """定时数据同步任务"""
    from config import STOCKS
    cache = get_cache()
    now = datetime.now()
    start = (now - timedelta(days=90)).strftime('%Y-%m-%d')
    end = now.strftime('%Y-%m-%d')
    total_stocks = len(STOCKS)
    current_count = 0

    for name, info in STOCKS.items():
        code = info['a_share']
        current_count += 1
        progress = int((current_count / total_stocks) * 100)
        
        # Update progress
        broadcast_progress({
            "task_id": "data_sync",
            "progress": progress,
            "current": current_count,
            "total": total_stocks,
            "detail": f"正在同步 {code}...",
            "status": "running"
        })
        
        try:
            client = get_client()
            ok, df = client.get_history_kline(code, start=start, end=end, ktype="K_DAY")
            if ok and not df.empty:
                cache.save_kline(code, "K_DAY", df)
        except Exception as e:
            logger.error(f"Data sync error for {code}: {e}")
            broadcast_progress({
                "task_id": "data_sync",
                "progress": progress,
                "current": current_count,
                "total": total_stocks,
                "detail": f"同步失败 {code}: {e}",
                "status": "error"
            })

    broadcast_progress({
        "task_id": "data_sync",
        "progress": 100,
        "current": total_stocks,
        "total": total_stocks,
        "detail": "数据同步完成",
        "status": "done"
    })


def _task_anomaly_detect():
    """定时异常检测任务"""
    from config import STOCKS
    from detectors.anomaly_detector import AnomalyDetector
    cache = get_cache()
    now = datetime.now()
    start = (now - timedelta(days=30)).strftime('%Y-%m-%d')
    end = now.strftime('%Y-%m-%d')
    total_stocks = len(STOCKS)
    current_count = 0

    detector = AnomalyDetector()
    for name, info in STOCKS.items():
        code = info['a_share']
        current_count += 1
        progress = int((current_count / total_stocks) * 100)
        
        # Update progress
        broadcast_progress({
            "task_id": "anomaly_detect",
            "progress": progress,
            "current": current_count,
            "total": total_stocks,
            "detail": f"正在检测 {code}...",
            "status": "running"
        })
        
        df = cache.get_cached_kline(code, "K_DAY", start, end)
        if df.empty:
            continue
        anomalies = detector.detect_all(df, kline_type="K_DAY", code=code)
        for a in anomalies:
            broadcast_anomaly(code, a)

    broadcast_progress({
        "task_id": "anomaly_detect",
        "progress": 100,
        "current": total_stocks,
        "total": total_stocks,
        "detail": "异常检测完成",
        "status": "done"
    })


def _task_backtest():
    """定时策略回测任务"""
    from config import STOCKS
    from strategies.ma_strategy import backtest_ma_strategy
    cache = get_cache()

    for name, info in STOCKS.items():
        code = info['a_share']
        df = cache.get_cached_kline(code, "K_DAY")
        if df.empty:
            continue
        try:
            result = backtest_ma_strategy(df, 10, 30, 'EMA')
            broadcast_backtest_result(code, result)
            cache.save_backtest_result(
                strategy=result.get('strategy', ''),
                code=code, kline_type='K_DAY',
                total_trades=result.get('total_trades', 0),
                win_trades=result.get('win_trades', 0),
                win_rate=result.get('win_rate', 0),
                total_return=result.get('total_return', 0),
                max_drawdown=result.get('max_drawdown', 0),
                sharpe_ratio=result.get('sharpe_ratio', 0),
                params='{"fast":10,"slow":30,"ma_type":"EMA"}'
            )
        except Exception as e:
            logger.error(f"Backtest error for {code}: {e}")


def create_app():
    """创建 Flask 应用（初始化 WebSocket、调度器、预警引擎）"""
    init_websocket(app)

    # 初始化统计、数据操作和财务依赖
    set_stats_deps(get_cache(), get_client)
    set_data_ops_deps(get_cache(), get_client, broadcast_progress, broadcast_backtest_result)
    set_finance_deps(get_cache(), get_client)

    # 初始化预警引擎
    from alerts.alert_engine import AlertEngine
    from config import ALERT_CONFIG
    alert_engine = AlertEngine(
        data_cache=get_cache(),
        futu_client_getter=get_client,
        poll_interval=ALERT_CONFIG.get('poll_interval', 60)
    )
    set_alert_engine(alert_engine)

    # 启动预警轮询
    if ALERT_CONFIG.get('enabled', True):
        alert_engine.start_polling()
        logger.info("Alert engine started")

    return app


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    create_app()
    scheduler.start()
    app.run(host=WEB_HOST, port=WEB_PORT, debug=True)
