"""
Flask Web 应用 - 富途量化分析系统
精美的曲线和外观
"""
import os
import sys
import time
import json
import logging
import numpy as np
from datetime import datetime, timedelta
from flask import Flask, render_template, jsonify, request

t_import_start = time.time()
# backend/ 目录由 start.py 加入 sys.path，此处做防御性兜底
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from config import STOCKS, FUTU_HOST, FUTU_PORT, WEB_HOST, WEB_PORT, DB_PATH, load_stocks
t_import_1 = time.time()
from core.futu_client import FutuClient
t_import_2 = time.time()
from core.data_cache import DataCache
t_import_3 = time.time()
from core.backtest_engine import BacktestEngine
t_import_4 = time.time()
from core.scheduler import scheduler
t_import_5 = time.time()
from strategies.ma_strategy import backtest_ma_strategy, multi_period_ma_backtest, add_ma_columns
t_import_6 = time.time()
from detectors.anomaly_detector import AnomalyDetector
t_import_7 = time.time()
from detectors.industry_analyzer import IndustryAnalyzer
t_import_8 = time.time()
from web.ws import init_websocket, broadcast_progress, broadcast_anomaly, broadcast_backtest_result, broadcast_alert, get_client_count
t_import_9 = time.time()

# 导入统一API响应处理模块
from web.api.api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

app = Flask(__name__, template_folder='templates', static_folder='static', static_url_path='/static')
logger = logging.getLogger(__name__)

# 静默 werkzeug 访问日志（开发期噪声过大；保留 WARNING+ 异常请求）
# 主流做法（Flask/Django/FastAPI）：开发期 setLevel(WARNING)，生产期走 gunicorn/access log
logging.getLogger("werkzeug").setLevel(logging.WARNING)

# 去掉 werkzeug 请求日志自带的时间戳和 IP（硬编码在 log_message → sys.stderr）
# 外层 Python logger 已提供毫秒级时间戳 + 完整格式
# 改为静默：直接 return，不再向 sys.stderr 写
# werkzeug>=3.0 是 Flask 3.x 的依赖，已包含在 requirements.txt 中
try:
    import werkzeug.serving

    def _clean_log(self, format_str, *args):
        # v1.1: 开发期彻底静默（生产期建议改成走 access.log 文件）
        return

    werkzeug.serving.WSGIRequestHandler.log_message = _clean_log
except ImportError:
    logger.warning("werkzeug 未安装，跳过日志格式优化（不影响功能）")

# 注册 API 蓝图
from web.api.indicators import indicator_bp
t_import_10 = time.time()
from web.api.alerts import alert_bp, set_alert_engine
t_import_11 = time.time()
from web.api.stats import stats_bp, set_stats_deps
t_import_12 = time.time()
from web.api.data_ops import data_ops_bp, set_data_ops_deps
t_import_13 = time.time()
from web.api.risk import risk_bp
t_import_14 = time.time()
from web.api.factors import factors_bp, set_factors_cache
t_import_15 = time.time()
from web.api.events import events_bp, set_events_deps as set_events_deps_func
from web.api.factors import factors_bp, set_factors_cache as set_factors_cache_func  # noqa
t_import_15b = time.time()
from web.api.trade_records import trade_records_bp, set_trade_cache
t_import_16 = time.time()
from web.api.finance import finance_bp, set_finance_deps
t_import_17 = time.time()

logger.info("[import] config: %.2fs, futu_client: %.2fs, data_cache: %.2fs, backtest: %.2fs, scheduler: %.2fs, strategy: %.2fs, anomaly: %.2fs, industry: %.2fs, ws: %.2fs",
            t_import_1 - t_import_start, t_import_2 - t_import_1, t_import_3 - t_import_2, t_import_4 - t_import_3, t_import_5 - t_import_4, t_import_6 - t_import_5, t_import_7 - t_import_6, t_import_8 - t_import_7, t_import_9 - t_import_8)
logger.info("[import] indicators: %.2fs, alerts: %.2fs, stats: %.2fs, data_ops: %.2fs, risk: %.2fs, factors: %.2fs, trade: %.2fs, finance: %.2fs",
            t_import_10 - t_import_9, t_import_11 - t_import_10, t_import_12 - t_import_11, t_import_13 - t_import_12, t_import_14 - t_import_13, t_import_15 - t_import_14, t_import_16 - t_import_15, t_import_17 - t_import_16)
app.register_blueprint(indicator_bp)
app.register_blueprint(alert_bp)
app.register_blueprint(stats_bp)
app.register_blueprint(data_ops_bp)
app.register_blueprint(risk_bp)
app.register_blueprint(factors_bp)
app.register_blueprint(events_bp)
app.register_blueprint(trade_records_bp)
app.register_blueprint(finance_bp)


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


def _normalize_kline_records(records, kline_type=None):
    """标准化 K 线记录的 time_key 格式。

    - 日线/周线/月线: 截断为 'YYYY-MM-DD'（去掉 HH:MM:SS）
    - 分钟线: 保留完整时间，转换为 ISO 格式 'YYYY-MM-DDTHH:MM:SS'
      （TradingView Lightweight Charts v5 需要 timeVisible:true 配合使用）
    """
    daily_types = {'K_DAY', 'K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR'}
    is_daily = kline_type in daily_types or kline_type is None
    for r in records:
        tk = r.get('time_key', '')
        if isinstance(tk, str) and len(tk) > 10:
            if is_daily:
                r['time_key'] = tk[:10]
            else:
                # Intraday: keep full datetime, use ISO 'T' separator
                r['time_key'] = tk.replace(' ', 'T')
    return records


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
    """主页（原版）"""
    return app.send_static_file('index.html')


@app.route('/react')
@app.route('/react/')
def react_app():
    """React 新版页面（渐进式迁移）"""
    return app.send_static_file('react/index.html')


@app.route('/react/<path:filename>')
def react_static(filename):
    """React 静态资源（JS/CSS/图片等）"""
    return app.send_static_file(f'react/{filename}')


@app.route('/api/stocks')
def api_stocks():
    """获取股票列表（动态加载）"""
    stocks = load_stocks()
    return jsonify(api_success({"stocks": stocks}))


@app.route('/api/kline/<code>')
def api_kline(code):
    """获取K线数据 — 无日期参数时返回全部缓存数据"""
    kline_type = request.args.get('type', 'day')
    # Accept both 'start'/'end' and 'start_date'/'end_date' for compatibility
    start = request.args.get('start') or request.args.get('start_date')
    end = request.args.get('end') or request.args.get('end_date')

    kl_map = {
        "1m": "K_1M", "3m": "K_3M", "5m": "K_5M", "10m": "K_10M",
        "15m": "K_15M", "30m": "K_30M", "60m": "K_60M", "120m": "K_120M",
        "day": "K_DAY", "week": "K_WEEK", "month": "K_MON",
        "quarter": "K_QUARTER", "year": "K_YEAR",
    }
    ktype = kl_map.get(kline_type, "K_DAY")

    # 先查缓存 — no date params = return ALL cached data
    cache = get_cache()
    cached = cache.get_cached_kline(code, ktype, start, end)

    if not cached.empty:
        data = _normalize_kline_records(cached.to_dict('records'), ktype)
        return jsonify(api_success({"type": kline_type, "data": data, "source": "cache"}))

    # 从 Futu API 获取
    try:
        client = get_client()
        ok, df = client.get_history_kline(code, start=start, end=end, ktype=ktype)
        if ok and not df.empty:
            cache.save_kline(code, ktype, df)
            data = _normalize_kline_records(df.to_dict('records'), ktype)
            return jsonify(api_success({"type": kline_type, "data": data, "source": "api"}))
    except Exception as e:
        logger.error(f"Fetch kline error: {e}")

    return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, "无可用K线数据", {"code": code, "type": kline_type, "data": []}))


@app.route('/api/kline/<code>/with_ma')
def api_kline_with_ma(code):
    """获取带均线的K线数据"""
    kline_type = request.args.get('type', 'day')
    ma_type = request.args.get('ma_type', 'EMA')
    periods = request.args.get('periods', '10,20,30,60')
    period_list = [int(p) for p in periods.split(',')]
    
    # Accept both param name styles for compatibility
    start = request.args.get('start') or request.args.get('start_date')
    end = request.args.get('end') or request.args.get('end_date')
    
    # Fallback: time_range based date calculation (only when no explicit dates)
    if not start and not end:
        time_range = request.args.get('time_range', '1y')
        range_map = {
            '30d': 30, '90d': 90, '1y': 365,
            '3y': 1095, '5y': 1825, '10y': 3650
        }
        days = range_map.get(time_range, 365)
        start = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        end = datetime.now().strftime('%Y-%m-%d')

    kl_map = {
        "1m": "K_1M", "3m": "K_3M", "5m": "K_5M", "10m": "K_10M",
        "15m": "K_15M", "30m": "K_30M", "60m": "K_60M", "120m": "K_120M",
        "day": "K_DAY", "week": "K_WEEK", "month": "K_MON",
        "quarter": "K_QUARTER", "year": "K_YEAR",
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
            return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))

    if cached.empty:
        return jsonify(api_success([]))

    # 添加均线
    result = add_ma_columns(cached, period_list, ma_type)
    data = _normalize_kline_records(result.to_dict('records'), ktype)

    return jsonify(api_success({
        "type": kline_type,
        "ma_type": ma_type,
        "periods": period_list,
        "data": data
    }))


@app.route('/api/backtest/<code>', methods=['GET', 'POST'])
def api_backtest(code):
    """运行回测"""
    if request.method == 'POST':
        body = request.get_json(silent=True) or {}
        strategy = body.get('strategy', request.args.get('strategy', 'ma_cross'))
        kline_type = body.get('type', request.args.get('type', 'day'))
        fast = int(body.get('fast', request.args.get('fast', 10)))
        slow = int(body.get('slow', request.args.get('slow', 30)))
        ma_type = body.get('ma_type', request.args.get('ma_type', 'EMA'))
        start = body.get('start', request.args.get('start', '2020-01-01'))
        end = body.get('end', request.args.get('end', datetime.now().strftime('%Y-%m-%d')))
    else:
        strategy = request.args.get('strategy', 'ma_cross')
        kline_type = request.args.get('type', 'day')
        fast = int(request.args.get('fast', 10))
        slow = int(request.args.get('slow', 30))
        ma_type = request.args.get('ma_type', 'EMA')
        start = request.args.get('start', '2020-01-01')
        end = request.args.get('end', datetime.now().strftime('%Y-%m-%d'))

    kl_map = {
        "1m": "K_1M", "3m": "K_3M", "5m": "K_5M", "10m": "K_10M",
        "15m": "K_15M", "30m": "K_30M", "60m": "K_60M", "120m": "K_120M",
        "day": "K_DAY", "week": "K_WEEK", "month": "K_MON",
        "quarter": "K_QUARTER", "year": "K_YEAR",
    }
    ktype = kl_map.get(kline_type, "K_DAY")

    cache = get_cache()
    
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
        return jsonify(api_error(ApiErrorCode.KLINE_DATA_EMPTY, "无K线数据，请先获取数据"))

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
        return jsonify(api_success({"strategy": "multi_ma", "results": results}))
    else:
        broadcast_progress({
            "task_id": "backtest",
            "progress": 0,
            "detail": f"未知策略: {strategy}",
            "status": "error"
        })
        return jsonify(api_error(ApiErrorCode.VALIDATION_ERROR, f"未知策略: {strategy}"))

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

    return jsonify(api_success(to_json_safe(result)))


@app.route('/api/anomaly/<code>')
def api_anomaly(code):
    """异常检测"""
    kline_type = request.args.get('type', 'day')
    vol_mult = float(request.args.get('vol_mult', 3.0))
    price_thresh = float(request.args.get('price_thresh', 0.05))

    kl_map = {
        "1m": "K_1M", "3m": "K_3M", "5m": "K_5M", "10m": "K_10M",
        "15m": "K_15M", "30m": "K_30M", "60m": "K_60M", "120m": "K_120M",
        "day": "K_DAY", "week": "K_WEEK", "month": "K_MON",
        "quarter": "K_QUARTER", "year": "K_YEAR",
    }
    ktype = kl_map.get(kline_type, "K_DAY")

    cache = get_cache()
    start = (datetime.now() - timedelta(days=180)).strftime('%Y-%m-%d')
    end = datetime.now().strftime('%Y-%m-%d')
    df = cache.get_cached_kline(code, ktype, start, end)

    if df.empty:
        return jsonify(api_error(ApiErrorCode.KLINE_DATA_EMPTY, "无可用数据"))

    detector = AnomalyDetector(
        volume_multiplier=vol_mult,
        price_change_threshold=price_thresh
    )
    anomalies = detector.detect_all(df, kline_type=ktype, code=code)

    # 实时推送异常事件
    for anomaly in anomalies:
        broadcast_anomaly(code, anomaly)

    return jsonify(api_success({
        "type": kline_type,
        "anomalies": anomalies,
        "count": len(anomalies)
    }))


@app.route('/api/capital_flow/<code>')
def api_capital_flow(code):
    """获取资金流数据"""
    period = request.args.get('period', 'DAY')
    start = request.args.get('start', (datetime.now() - timedelta(days=90)).strftime('%Y-%m-%d'))
    end = request.args.get('end', datetime.now().strftime('%Y-%m-%d'))

    cache = get_cache()
    cached = cache.get_cached_capital_flow(code, period, start, end)

    if not cached.empty:
        return jsonify(api_success({"data": cached.to_dict('records'), "source": "cache"}))

    try:
        client = get_client()
        ok, df = client.get_capital_flow(code, period_type=period, start=start, end=end)
        if ok and not df.empty:
            cache.save_capital_flow(code, period, df)
            return jsonify(api_success({"data": df.to_dict('records'), "source": "api"}))
    except Exception as e:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))

    return jsonify(api_success([]))


@app.route('/api/anomaly_detail/<code>')
def api_anomaly_detail(code):
    """获取异常事件详情（含上下文数据）"""
    anomaly_time = request.args.get('time', '')
    kline_type = request.args.get('type', 'day')

    kl_map = {
        "1m": "K_1M", "3m": "K_3M", "5m": "K_5M", "10m": "K_10M",
        "15m": "K_15M", "30m": "K_30M", "60m": "K_60M", "120m": "K_120M",
        "day": "K_DAY", "week": "K_WEEK", "month": "K_MON",
        "quarter": "K_QUARTER", "year": "K_YEAR",
    }
    ktype = kl_map.get(kline_type, "K_DAY")

    cache = get_cache()
    start = (datetime.now() - timedelta(days=180)).strftime('%Y-%m-%d')
    end = datetime.now().strftime('%Y-%m-%d')

    kline_df = cache.get_cached_kline(code, ktype, start, end)
    capital_df = cache.get_cached_capital_flow(code, "DAY", start, end)

    if kline_df.empty:
        return jsonify(api_error(ApiErrorCode.KLINE_DATA_EMPTY, "无数据"))

    detector = AnomalyDetector()
    anomalies = detector.detect_all(kline_df, capital_df, ktype, code)

    # 找到指定时间的异常
    target_anomaly = None
    for a in anomalies:
        if a.get('time', '')[:16] == anomaly_time[:16]:
            target_anomaly = a
            break

    if not target_anomaly:
        return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, "未找到该异常记录"))

    context = detector.find_anomaly_context(target_anomaly, kline_df, capital_df)
    return jsonify(api_success(context))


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
        return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, "未找到板块信息", {"code": code, "plates": []}))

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

    return jsonify(api_success(to_json_safe({
        "plates": plates,
        "plate_code": plate_code,
        "plate_name": plate_name,
        "stock_count": len(stock_list),
        "stocks": stock_list[:20],  # 只返回前20只
    })))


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
        return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, "未找到板块信息，请先获取板块数据"))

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
        return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, "无法获取板块成分股"))

    # 获取目标股票K线
    target_kline = cache.get_cached_kline(code, "K_DAY")
    if target_kline.empty:
        return jsonify(api_error(ApiErrorCode.KLINE_DATA_EMPTY, "目标股票无K线数据，请先获取数据"))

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
        return jsonify(api_error(ApiErrorCode.KLINE_DATA_EMPTY, "成分股无K线数据", {
            "code": code,
            "plate_code": plate_code,
            "member_codes": member_codes,
        }))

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

    return jsonify(api_success(to_json_safe(result)))


@app.route('/api/industry/<code>/volume')
def api_industry_volume(code):
    """板块放量对比（快速接口）"""
    cache = get_cache()

    plate_df = cache.get_stock_plates(code)
    if plate_df.empty:
        return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, "无板块数据"))

    plate_code = plate_df.iloc[0]['plate_code']
    stock_list_df = cache.get_plate_stock_list(plate_code)

    target_kline = cache.get_cached_kline(code, "K_DAY")
    if target_kline.empty:
        return jsonify(api_error(ApiErrorCode.KLINE_DATA_EMPTY, "无K线数据"))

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
    return jsonify(api_success(to_json_safe(result)))


# ===== 多周期联合分析 API =====

@app.route('/api/multi_period/<code>')
def api_multi_period(code):
    """多周期联合分析"""
    cache = get_cache()

    try:
        from core.multi_period import MultiPeriodAnalyzer
        analyzer = MultiPeriodAnalyzer(cache)
        result = analyzer.analyze(code)
        return jsonify(api_success(to_json_safe(result)))
    except ImportError:
        return jsonify(api_error(ApiErrorCode.FEATURE_NOT_AVAILABLE, "多周期分析模块暂未开放"))
    except Exception as e:
        logger.error(f"Multi period analysis error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ===== 市场快照 API =====

@app.route('/api/market_snapshot', methods=['POST'])
def api_market_snapshot():
    """获取市场快照（实时行情）"""
    body = request.get_json(silent=True) or {}
    code_list = body.get('code_list', [])

    if not code_list:
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "code_list is required"))

    # 格式化股票代码（确保有市场前缀）
    formatted_codes = []
    for code in code_list:
        code_str = str(code).strip()
        # 如果代码没有市场前缀，尝试推断
        if '.' not in code_str:
            # 6位数字：上海或深圳
            if len(code_str) == 6 and code_str.isdigit():
                if code_str.startswith('6'):
                    code_str = f'SH.{code_str}'
                elif code_str.startswith('0') or code_str.startswith('3'):
                    code_str = f'SZ.{code_str}'
                else:
                    code_str = f'SZ.{code_str}'  # 默认深圳
            # 5位数字：港股
            elif len(code_str) == 5 and code_str.isdigit():
                code_str = f'HK.{code_str}'
            # 其他：美股
            else:
                code_str = f'US.{code_str.upper()}'
        formatted_codes.append(code_str)

    try:
        client = get_client()
        ok, df = client.get_market_snapshot(formatted_codes)
        if ok and not df.empty:
            data = df.to_dict('records')
            return jsonify(api_success(to_json_safe({
                "code_list": formatted_codes,
                "data": data,
                "count": len(data)
            })))
        else:
            return jsonify(api_error(ApiErrorCode.EXTERNAL_SERVICE_ERROR, "获取市场快照失败", {"code_list": formatted_codes}))
    except Exception as e:
        logger.error(f"Market snapshot error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ===== 策略优化 API =====

@app.route('/api/optimize/<code>', methods=['GET', 'POST'])
def api_optimize(code):
    """策略参数优化"""
    if request.method == 'POST':
        body = request.get_json(silent=True) or {}
        strategy = body.get('strategy', request.args.get('strategy', 'ma_cross'))
        kline_type = body.get('type', request.args.get('type', 'day'))
        metric = body.get('metric', request.args.get('metric', 'custom'))
        start = body.get('start', request.args.get('start', '2020-01-01'))
        end = body.get('end', request.args.get('end', datetime.now().strftime('%Y-%m-%d')))
    else:
        strategy = request.args.get('strategy', 'ma_cross')
        kline_type = request.args.get('type', 'day')
        metric = request.args.get('metric', 'custom')
        start = request.args.get('start', '2020-01-01')
        end = request.args.get('end', datetime.now().strftime('%Y-%m-%d'))

    kl_map = {
        "1m": "K_1M", "3m": "K_3M", "5m": "K_5M", "10m": "K_10M",
        "15m": "K_15M", "30m": "K_30M", "60m": "K_60M", "120m": "K_120M",
        "day": "K_DAY", "week": "K_WEEK", "month": "K_MON",
        "quarter": "K_QUARTER", "year": "K_YEAR",
    }
    ktype = kl_map.get(kline_type, "K_DAY")

    cache = get_cache()
    df = cache.get_cached_kline(code, ktype, start, end)

    if df.empty:
        return jsonify(api_error(ApiErrorCode.KLINE_DATA_EMPTY, "无K线数据，请先获取数据"))

    try:
        from strategies.strategy_optimizer import StrategyOptimizer
        optimizer = StrategyOptimizer(BacktestEngine())

        if strategy == 'ma_cross':
            result = optimizer.optimize_ma_cross(df, metric=metric)
        elif strategy == 'volume':
            result = optimizer.optimize_volume_strategy(df, metric=metric)
        else:
            return jsonify(api_error(ApiErrorCode.VALIDATION_ERROR, f"未知策略: {strategy}"))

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

        return jsonify(api_success(to_json_safe(result)))
    except ImportError:
        return jsonify(api_error(ApiErrorCode.FEATURE_NOT_AVAILABLE, "策略优化模块暂未开放"))
    except Exception as e:
        logger.error(f"Optimization error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ===== WebSocket & 调度器 API =====

@app.route('/api/ws/status')
def api_ws_status():
    """WebSocket 连接状态"""
    return jsonify(api_success({"connected_clients": get_client_count()}))


@app.route('/api/scheduler/tasks')
def api_scheduler_tasks():
    """列出所有调度任务"""
    return jsonify(api_success({"tasks": scheduler.list_tasks()}))


@app.route('/api/scheduler/start', methods=['POST'])
def api_scheduler_start():
    """启动调度器"""
    scheduler.start()
    return jsonify(api_success({"status": "started"}))


@app.route('/api/scheduler/stop', methods=['POST'])
def api_scheduler_stop():
    """停止调度器"""
    scheduler.stop()
    return jsonify(api_success({"status": "stopped"}))


@app.route('/api/scheduler/task', methods=['POST'])
def api_scheduler_add_task():
    """添加定时任务"""
    data = request.get_json(silent=True) or {}
    task_id = data.get('task_id')
    task_type = data.get('task_type', 'interval')

    if not task_id:
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "task_id is required"))

    # 根据任务类型映射执行函数
    task_func_map = {
        'data_sync': _task_data_sync,
        'anomaly_detect': _task_anomaly_detect,
        'backtest': _task_backtest,
    }

    func_name = data.get('func', task_id)
    func = task_func_map.get(func_name)
    if not func:
        return jsonify(api_error(ApiErrorCode.VALIDATION_ERROR, f"未知任务函数: {func_name}"))

    if task_type == 'interval':
        interval = data.get('interval_seconds', 3600)
        scheduler.add_interval_task(task_id, func, interval)
    elif task_type == 'daily':
        hour = data.get('hour', 9)
        minute = data.get('minute', 30)
        scheduler.add_daily_task(task_id, func, hour, minute)
    else:
        return jsonify(api_error(ApiErrorCode.VALIDATION_ERROR, f"未知任务类型: {task_type}"))

    return jsonify(api_success({"status": "added", "task_id": task_id}))


@app.route('/api/scheduler/task/<task_id>', methods=['DELETE'])
def api_scheduler_remove_task(task_id):
    """删除调度任务"""
    ok = scheduler.remove_task(task_id)
    if ok:
        return jsonify(api_success({"status": "removed", "task_id": task_id}))
    return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, "任务不存在"))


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
    import time
    t0 = time.time()
    
    init_websocket(app)
    t1 = time.time()
    logger.info("[create_app] init_websocket: %.2fs", t1 - t0)

    # 初始化统计、数据操作和财务依赖
    set_stats_deps(get_cache(), get_client)
    t2 = time.time()
    logger.info("[create_app] set_stats_deps: %.2fs", t2 - t1)
    
    set_data_ops_deps(get_cache(), get_client, broadcast_progress, broadcast_backtest_result)
    t3 = time.time()
    logger.info("[create_app] set_data_ops_deps: %.2fs", t3 - t2)
    
    set_finance_deps(get_cache(), get_client)
    t4 = time.time()
    logger.info("[create_app] set_finance_deps: %.2fs", t4 - t3)

    # 注入 events_bp 依赖 (data_cache + WebSocket 广播)
    from web.api.events import set_events_deps
    set_events_deps(get_cache(), broadcast_progress)
    t4b = time.time()
    logger.info("[create_app] set_events_deps: %.2fs", t4b - t4)

    # 初始化预警引擎
    from alerts.alert_engine import AlertEngine
    from config import ALERT_CONFIG
    alert_engine = AlertEngine(
        data_cache=get_cache(),
        futu_client_getter=get_client,
        poll_interval=ALERT_CONFIG.get('poll_interval', 60)
    )
    set_alert_engine(alert_engine)
    t5 = time.time()
    logger.info("[create_app] AlertEngine init: %.2fs", t5 - t4)

    # 启动预警轮询
    if ALERT_CONFIG.get('enabled', True):
        alert_engine.start_polling()
        logger.info("Alert engine started")
    t6 = time.time()
    logger.info("[create_app] alert_engine.start_polling(): %.2fs", t6 - t5)

    # 启动调度器
    scheduler.start()
    t7 = time.time()
    logger.info("[create_app] scheduler.start(): %.2fs", t7 - t6)
    logger.info("[create_app] TOTAL: %.2fs", t7 - t0)

    return app


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    create_app()
    scheduler.start()
    app.run(host=WEB_HOST, port=WEB_PORT, debug=True)
