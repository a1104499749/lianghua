"""
统计分析 API 蓝图
- 量价统计（按量/按价）
- 分时统计（分钟/5分钟/半小时/日/月/年）
- 自定义时段统计
- 统计标注
- 数据概览

统一响应格式: {code, data, error}
"""
import json
import logging
from flask import Blueprint, request, jsonify
from config import STOCK_CODES
from .api_utils import api_success, api_error, ApiErrorCode

logger = logging.getLogger(__name__)
stats_bp = Blueprint('stats', __name__)

# 全局引用（由 app.py 注入）
_cache = None
_futu_client_getter = None

def set_stats_deps(cache, futu_client_getter):
    global _cache, _futu_client_getter
    _cache = cache
    _futu_client_getter = futu_client_getter


@stats_bp.route('/api/stats/<code>')
def get_stock_stats(code):
    """获取股票量价统计

    V2 §2.11.1 改造：
    1. 先查 stat_results 缓存
    2. 未命中再计算（默认入库）
    """
    from core.cache_monitor import get_cache_monitor
    kline_type = request.args.get('granularity', request.args.get('kline_type', 'K_DAY'))
    start = request.args.get('start')
    end = request.args.get('end')
    time_key = f"{start or 'start'}_{end or 'end'}"
    cache_mon = get_cache_monitor()

    try:
        # 第 1 步：先查 stat_results 缓存
        cached_df = _cache.get_stat_results(code, "price_volume", kline_type, start, end)
        if cached_df is not None and not cached_df.empty:
            for _, row in cached_df.iterrows():
                if row.get("time_key", "").endswith(time_key) or row.get("time_key", "") == time_key:
                    try:
                        cached_data = json.loads(row.get("data_json", "{}"))
                        cached_data["source"] = "cache"
                        cache_mon.record_hit("stat_results")
                        return jsonify(api_success(cached_data))
                    except Exception:
                        break
        cache_mon.record_miss("stat_results")

        # 第 2 步：未命中再计算（默认 save_result=True 自动入库）
        result = _cache.compute_price_volume_stats(code, kline_type, start, end)
        result["source"] = "computed"
        return jsonify(api_success(result))
    except Exception as e:
        logger.error(f"Stats error for {code}: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


@stats_bp.route('/api/stats/<code>/intraday')
def get_intraday_stats(code):
    """获取分时统计"""
    granularity = request.args.get('granularity', 'K_1M')
    date = request.args.get('date')

    try:
        result = _cache.compute_intraday_stats(code, granularity, date)
        return jsonify(api_success(result))
    except Exception as e:
        logger.error(f"Intraday stats error for {code}: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


@stats_bp.route('/api/stats/<code>/custom', methods=['POST'])
def get_custom_stats(code):
    """自定义时段统计"""
    data = request.get_json() or {}
    kline_type = data.get('kline_type', 'K_DAY')
    start = data.get('start')
    end = data.get('end')
    stat_dimension = data.get('dimension', 'both')  # price, volume, both

    try:
        result = _cache.compute_price_volume_stats(code, kline_type, start, end)

        # 按需过滤
        if stat_dimension == 'price':
            result.pop('volume_stats', None)
        elif stat_dimension == 'volume':
            result.pop('price_stats', None)

        return jsonify(api_success(result))
    except Exception as e:
        logger.error(f"Custom stats error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


@stats_bp.route('/api/stats/<code>/granularity')
def get_granularity_stats(code):
    """按粒度获取统计数据（支持多粒度切换）"""
    granularity = request.args.get('granularity', 'K_DAY')
    start = request.args.get('start')
    end = request.args.get('end')

    # 粒度映射
    valid_granularities = ['K_1M', 'K_5M', 'K_30M', 'K_60M', 'K_DAY', 'K_WEEK', 'K_MON']
    if granularity not in valid_granularities:
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, f"Invalid granularity. Valid: {valid_granularities}"))

    try:
        # 从缓存获取数据
        df = _cache.get_cached_kline(code, granularity, start, end)
        if df.empty:
            return jsonify(api_success({"records": [], "count": 0}))

        records = []
        for _, row in df.iterrows():
            records.append({
                "time_key": str(row.get('time_key', '')),
                "open": float(row.get('open', 0)),
                "high": float(row.get('high', 0)),
                "low": float(row.get('low', 0)),
                "close": float(row.get('close', 0)),
                "volume": int(row.get('volume', 0)),
                "turnover": float(row.get('turnover', 0)),
                "change_rate": float(row.get('change_rate', 0)),
                "turnover_rate": float(row.get('turnover_rate', 0)),
            })

        return jsonify(api_success({
            "granularity": granularity,
            "records": records,
            "count": len(records)
        }))
    except Exception as e:
        logger.error(f"Granularity stats error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ===== 统计标注 API =====

@stats_bp.route('/api/annotations/<code>')
def get_annotations(code):
    """获取股票的统计标注"""
    try:
        ann_type = request.args.get('type')
        df = _cache.get_annotations(code, ann_type)
        records = df.to_dict('records') if not df.empty else []
        return jsonify(api_success({"annotations": records}))
    except Exception as e:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


@stats_bp.route('/api/annotations/<code>', methods=['POST'])
def add_annotation(code):
    """添加统计标注"""
    data = request.get_json() or {}
    try:
        ann_id = _cache.save_annotation(
            code=code,
            annotation_type=data.get('type', 'marker'),
            time_key=data.get('date', data.get('time_key', '')),
            label=data.get('label', ''),
            description=data.get('note', data.get('description', '')),
            color=data.get('color', '#f59e0b'),
            data_json=json.dumps(data.get('data', {}))
        )
        return jsonify(api_success({"id": ann_id}))
    except Exception as e:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


@stats_bp.route('/api/annotations/<code>/<int:ann_id>', methods=['DELETE'])
def delete_annotation(code, ann_id):
    """删除标注"""
    try:
        _cache.delete_annotation(ann_id)
        return jsonify(api_success(None))
    except Exception as e:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ===== 数据概览 API =====

@stats_bp.route('/api/data_summary')
def get_data_summary():
    """获取数据概览"""
    try:
        summary = _cache.get_data_summary()
        return jsonify(api_success(summary))
    except Exception as e:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


@stats_bp.route('/api/fetch_log')
def get_fetch_log():
    """获取数据获取记录"""
    code = request.args.get('code')
    limit = int(request.args.get('limit', 50))
    try:
        df = _cache.get_fetch_log(code, limit)
        records = df.to_dict('records') if not df.empty else []
        return jsonify(api_success(records))
    except Exception as e:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ===== P2: 支撑压力位 API =====
@stats_bp.route('/api/stats/<code>/support_resistance')
def get_support_resistance(code):
    """获取支撑压力位统计"""
    kline_type = request.args.get('granularity', request.args.get('kline_type', 'K_DAY'))
    start = request.args.get('start')
    end = request.args.get('end')
    lookback = int(request.args.get('lookback', 60))
    try:
        result = _cache.compute_support_resistance_levels(code, kline_type, start, end, lookback)
        return jsonify(api_success(result))
    except Exception as e:
        logger.error(f"Support resistance error for {code}: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ===== P2: 放量回测 API =====
@stats_bp.route('/api/stats/<code>/volume_spike_backtest')
def get_volume_spike_backtest(code):
    """放量回测统计 - 统计放量信号后持有N周期的胜率"""
    kline_type = request.args.get('granularity', request.args.get('kline_type', 'K_DAY'))
    start = request.args.get('start')
    end = request.args.get('end')
    try:
        result = _cache.compute_volume_spike_backtest(code, kline_type, start, end)
        return jsonify(api_success(result))
    except Exception as e:
        logger.error(f"Volume spike backtest error for {code}: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ===== P3: 分钟线分层统计 API =====
@stats_bp.route('/api/stats/<code>/intraday_layered')
def get_intraday_layered_stats(code):
    """分钟线分层统计 - 解决1年1分钟线性能问题"""
    granularity = request.args.get('granularity', 'K_1M')
    start = request.args.get('start')
    end = request.args.get('end')
    try:
        result = _cache.compute_intraday_layered_stats(code, granularity, start, end)
        return jsonify(api_success(result))
    except Exception as e:
        logger.error(f"Intraday layered stats error for {code}: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ===== 统计结果持久化管理 API =====

@stats_bp.route('/api/stats/<code>/clear', methods=['DELETE'])
def clear_stats(code):
    """
    清理指定股票的所有统计结果
    DELETE /api/stats/<code>/clear
    """
    try:
        deleted_count = _cache.clear_stat_results(code)
        return jsonify(api_success({
            "deleted_count": deleted_count,
            "message": f"成功清理 {deleted_count} 条统计结果"
        }))
    except Exception as e:
        logger.error(f"Clear stats error for {code}: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


@stats_bp.route('/api/stats/<code>/recalculate', methods=['POST'])
def recalculate_stats(code):
    """
    重新计算并保存指定股票的所有P0-P3统计结果
    POST /api/stats/<code>/recalculate
    Body: {
        "kline_type": "K_DAY",  // 可选，默认K_DAY
        "start": "2023-01-01",  // 可选
        "end": "2024-01-01"     // 可选
    }
    """
    data = request.get_json() or {}
    kline_type = data.get('kline_type', data.get('granularity', 'K_DAY'))
    start = data.get('start')
    end = data.get('end')

    try:
        # 1. 先清理旧数据
        deleted_count = _cache.clear_stat_results(code)
        logger.info(f"Cleared {deleted_count} old stats for {code}")

        # 2. 重新计算并保存所有统计（save_result=True）
        results = {}

        # P0+P1: 量价统计
        pv_result = _cache.compute_price_volume_stats(code, kline_type, start, end, save_result=True)
        results["price_volume"] = "success" if "error" not in pv_result else "failed"

        # P2: 放量回测
        vs_result = _cache.compute_volume_spike_backtest(code, kline_type, start, end, save_result=True)
        results["volume_spike_backtest"] = "success" if "error" not in vs_result else "failed"

        # P2: 支撑压力位
        sr_result = _cache.compute_support_resistance_levels(code, kline_type, start, end, save_result=True)
        results["support_resistance"] = "success" if "error" not in sr_result else "failed"

        # P3: 分钟线分层统计（仅对分钟线粒度有效）
        if kline_type in ['K_1M', 'K_5M', 'K_30M', 'K_60M']:
            il_result = _cache.compute_intraday_layered_stats(code, kline_type, start, end, save_result=True)
            results["intraday_layered"] = "success" if "error" not in il_result else "failed"
        else:
            results["intraday_layered"] = "skipped (not intraday granularity)"

        return jsonify(api_success({
            "kline_type": kline_type,
            "cleared_count": deleted_count,
            "results": results,
            "message": "统计结果重新计算完成"
        }))
    except Exception as e:
        logger.error(f"Recalculate stats error for {code}: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))
