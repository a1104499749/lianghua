"""
因子分析 API 模块

提供因子计算、IC分析、分层回测、多因子选股等 RESTful API。

统一响应格式: {code, data, error}
"""

import json
import logging
import numpy as np
import pandas as pd
from flask import Blueprint, request, jsonify
from .api_utils import api_success, api_error, ApiErrorCode

logger = logging.getLogger(__name__)
factors_bp = Blueprint('factors', __name__)

# 延迟导入以避免循环引用 (data_cache 在 app.py 中初始化)
_data_cache = None


def set_factors_cache(cache):
    """设置数据缓存依赖 (由 app.py 调用)"""
    global _data_cache
    _data_cache = cache


def _get_cache():
    """获取数据缓存实例"""
    if _data_cache is None:
        from core.data_cache import DataCache
        from config import DB_PATH
        return DataCache(DB_PATH)
    return _data_cache


def _to_json_safe(obj):
    """递归转换 numpy/pandas 类型为 JSON 可序列化类型"""
    if isinstance(obj, dict):
        return {k: _to_json_safe(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [_to_json_safe(i) for i in obj]
    elif isinstance(obj, (np.bool_,)):
        return bool(obj)
    elif isinstance(obj, (np.integer,)):
        return int(obj)
    elif isinstance(obj, (np.floating,)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, pd.Timestamp):
        return str(obj)
    elif isinstance(obj, pd.Series):
        return _to_json_safe(obj.to_dict())
    elif isinstance(obj, pd.DataFrame):
        return _to_json_safe(obj.to_dict(orient='records'))
    elif pd.isna(obj):
        return None
    return obj


@factors_bp.route('/api/factors/list', methods=['GET'])
def list_factors():
    """返回所有可用因子列表

    Returns:
        JSON: {
            "factors": [
                {"name": "momentum_5", "display_name": "momentum_5", "category": "technical", "description": "..."},
                ...
            ]
        }
    """
    try:
        from factors import list_available_factors
        factors_list = list_available_factors()
        return jsonify(api_success(_to_json_safe(factors_list)))
    except Exception as e:
        logger.error(f"获取因子列表失败: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


@factors_bp.route('/api/factors/calculate', methods=['POST'])
def calculate_factor():
    """计算指定股票的因子值

    请求体:
        {
            "code": "SH.601138",
            "factor": "momentum_5",
            "start_date": "2024-01-01",
            "end_date": "2024-12-31"
        }

    Returns:
        JSON: {
            "success": true,
            "data": {
                "code": "SH.601138",
                "factor": "momentum_5",
                "values": [{"time_key": "...", "value": 0.05}, ...],
                "stats": {"mean": ..., "std": ..., "min": ..., "max": ...}
            }
        }
    """
    try:
        data = request.get_json() or {}
        code = data.get('code', '')
        factor_name = data.get('factor', '')
        start_date = data.get('start_date', '')
        end_date = data.get('end_date', '')

        if not code or not factor_name:
            return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code, factor")), 400

        # 获取数据
        cache = _get_cache()
        df = cache.get_cached_kline(code, "K_DAY", start=start_date, end=end_date)

        if df.empty:
            return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, f"无数据: {code}")), 404

        # 计算因子
        from factors import get_factor_by_name
        factor = get_factor_by_name(factor_name)
        factor_values = factor.calculate(df)

        # 组装结果
        values_list = []
        for idx, val in factor_values.items():
            time_key = str(df.loc[idx, 'time_key']) if 'time_key' in df.columns else str(idx)
            values_list.append({
                "time_key": time_key,
                "value": float(val) if not pd.isna(val) else None
            })

        # 统计信息
        valid_values = factor_values.dropna()
        stats = {
            "count": len(valid_values),
            "mean": float(valid_values.mean()) if len(valid_values) > 0 else None,
            "std": float(valid_values.std()) if len(valid_values) > 1 else None,
            "min": float(valid_values.min()) if len(valid_values) > 0 else None,
            "max": float(valid_values.max()) if len(valid_values) > 0 else None,
        }

        return jsonify(api_success({
            "code": code,
            "factor": factor_name,
            "values": values_list,
            "stats": _to_json_safe(stats),
        }))

    except ValueError as e:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 400
    except NotImplementedError as e:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 501
    except Exception as e:
        logger.error(f"计算因子失败: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


@factors_bp.route('/api/factors/ic_analysis', methods=['POST'])
def ic_analysis():
    """IC 分析

    请求体:
        {
            "code": "SH.601138",
            "factor": "momentum_5",
            "forward_days": 5
        }

    Returns:
        JSON: {
            "success": true,
            "data": {
                "ic_series": [{"time_key": "...", "ic": 0.05}, ...],
                "ic_mean": 0.03,
                "ic_std": 0.05,
                "ic_ir": 0.6,
                "ic_positive_pct": 0.65
            }
        }
    """
    try:
        data = request.get_json() or {}
        code = data.get('code', '')
        factor_name = data.get('factor', '')
        forward_days = data.get('forward_days', 5)
        force_refresh = data.get('force_refresh', False)

        if not code or not factor_name:
            return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code, factor")), 400

        cache = _get_cache()
        params = {"forward_days": forward_days}

        # 1. 先查缓存
        if not force_refresh:
            cached = cache.get_cached_factor_result(code, factor_name, 'ic', params)
            if cached:
                return jsonify(api_success({"data": cached, "source": "cache"}))

        # 2. 缓存未命中，计算
        df = cache.get_cached_kline(code, "K_DAY")

        if df.empty:
            return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, f"无数据: {code}")), 404

        from factors import get_factor_by_name, FactorAnalyzer
        factor = get_factor_by_name(factor_name)
        analyzer = FactorAnalyzer(factor)

        # 计算IC
        ic_series = analyzer.calculate_ic(df, forward_days=forward_days)
        ic_ir = analyzer.calculate_ic_ir(ic_series)

        # 组装IC时序数据
        ic_data = []
        for idx, ic_val in ic_series.items():
            if pd.isna(ic_val):
                continue
            time_key = str(df.loc[idx, 'time_key']) if 'time_key' in df.columns else str(idx)
            ic_data.append({
                "time_key": time_key,
                "ic": float(ic_val)
            })

        valid_ic = ic_series.dropna()
        result = {
            "code": code,
            "factor": factor_name,
            "forward_days": forward_days,
            "ic_series": ic_data,
            "ic_mean": float(valid_ic.mean()) if len(valid_ic) > 0 else 0.0,
            "ic_std": float(valid_ic.std()) if len(valid_ic) > 1 else 0.0,
            "ic_ir": float(ic_ir),
            "ic_positive_pct": float((valid_ic > 0).sum() / len(valid_ic)) if len(valid_ic) > 0 else 0.0,
        }

        # 3. 写入缓存
        cache.save_factor_result(code, factor_name, 'ic', params, result)

        return jsonify(api_success({"data": _to_json_safe(result), "source": "calculated"}))

    except ValueError as e:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 400
    except NotImplementedError as e:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 501
    except Exception as e:
        logger.error(f"IC分析失败: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


@factors_bp.route('/api/factors/layer_backtest', methods=['POST'])
def layer_backtest():
    """分层回测

    请求体:
        {
            "code": "SH.601138",
            "factor": "momentum_5",
            "n_groups": 5,
            "forward_days": 5
        }

    Returns:
        JSON: {
            "success": true,
            "data": {
                "layers": [
                    {"group": 1, "count": 100, "mean_return": 0.01, ...},
                    ...
                ]
            }
        }
    """
    try:
        data = request.get_json() or {}
        code = data.get('code', '')
        factor_name = data.get('factor', '')
        n_groups = data.get('n_groups', 5)
        forward_days = data.get('forward_days', 5)
        force_refresh = data.get('force_refresh', False)

        if not code or not factor_name:
            return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code, factor")), 400

        cache = _get_cache()
        params = {"n_groups": n_groups, "forward_days": forward_days}

        # 1. 先查缓存
        if not force_refresh:
            cached = cache.get_cached_factor_result(code, factor_name, 'layer', params)
            if cached:
                return jsonify(api_success({"data": cached, "source": "cache"}))

        # 2. 缓存未命中，计算
        df = cache.get_cached_kline(code, "K_DAY")

        if df.empty:
            return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, f"无数据: {code}")), 404

        from factors import get_factor_by_name, FactorAnalyzer
        factor = get_factor_by_name(factor_name)
        analyzer = FactorAnalyzer(factor)

        result_df = analyzer.layer_backtest(df, n_groups=n_groups, forward_days=forward_days)

        if result_df.empty:
            result = {
                "code": code,
                "factor": factor_name,
                "layers": [],
                "message": "数据不足，无法进行分层回测"
            }
            return jsonify(api_success(result))

        layers = result_df.to_dict('records')

        result = _to_json_safe({
            "code": code,
            "factor": factor_name,
            "n_groups": n_groups,
            "forward_days": forward_days,
            "layers": layers,
        })

        # 3. 写入缓存
        cache.save_factor_result(code, factor_name, 'layer', params, result)

        return jsonify(api_success({"data": result, "source": "calculated"}))

    except ValueError as e:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 400
    except NotImplementedError as e:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 501
    except Exception as e:
        logger.error(f"分层回测失败: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


@factors_bp.route('/api/factors/factor_decay', methods=['POST'])
def factor_decay():
    """因子衰减分析

    请求体:
        {
            "code": "SH.601138",
            "factor": "momentum_5",
            "max_days": 20
        }
    """
    try:
        data = request.get_json() or {}
        code = data.get('code', '')
        factor_name = data.get('factor', '')
        max_days = data.get('max_days', 20)
        force_refresh = data.get('force_refresh', False)

        if not code or not factor_name:
            return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code, factor")), 400

        cache = _get_cache()
        params = {"max_days": max_days}

        # 1. 先查缓存
        if not force_refresh:
            cached = cache.get_cached_factor_result(code, factor_name, 'decay', params)
            if cached:
                return jsonify(api_success({"data": cached, "source": "cache"}))

        # 2. 缓存未命中，计算
        df = cache.get_cached_kline(code, "K_DAY")

        if df.empty:
            return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, f"无数据: {code}")), 404

        from factors import get_factor_by_name, FactorAnalyzer
        factor = get_factor_by_name(factor_name)
        analyzer = FactorAnalyzer(factor)

        result_df = analyzer.factor_decay(df, max_days=max_days)

        result = _to_json_safe({
            "code": code,
            "factor": factor_name,
            "decay_data": result_df.to_dict('records') if not result_df.empty else [],
        })

        # 3. 写入缓存
        cache.save_factor_result(code, factor_name, 'decay', params, result)

        return jsonify(api_success({"data": result, "source": "calculated"}))

    except Exception as e:
        logger.error(f"因子衰减分析失败: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


@factors_bp.route('/api/factors/pick_stocks', methods=['POST'])
def pick_stocks():
    """多因子选股

    请求体:
        {
            "factors": [
                {"name": "momentum_5", "weight": 1.0},
                {"name": "volatility_20", "weight": -0.5}
            ],
            "n_stocks": 10,
            "weight_mode": "equal",
            "codes": ["SH.601138", "SZ.002594", ...]  // 可选，指定股票池
        }

    Returns:
        JSON: {
            "success": true,
            "data": {
                "picks": [
                    {"code": "SH.601138", "score": 1.5, "latest_close": 25.0},
                    ...
                ],
                "factor_exposures": {...}
            }
        }
    """
    try:
        data = request.get_json() or {}
        factors_config = data.get('factors', [])
        n_stocks = data.get('n_stocks', 10)
        weight_mode = data.get('weight_mode', 'equal')
        codes = data.get('codes', [])

        if not factors_config:
            return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "缺少因子配置")), 400

        # 构建选股器
        from factors import get_factor_by_name, MultiFactorPicker
        picker = MultiFactorPicker()

        for fc in factors_config:
            fname = fc.get('name', '')
            fweight = fc.get('weight', 1.0)
            if not fname:
                continue
            try:
                factor = get_factor_by_name(fname)
                picker.add_factor(factor, weight=fweight)
            except ValueError:
                logger.warning(f"未知因子: {fname}")

        if not picker.factors:
            return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "没有有效的因子")), 400

        # 获取股票数据
        cache = _get_cache()

        # 如果没有指定股票代码，使用默认列表
        if not codes:
            from config import STOCKS
            codes = [info.get('a_share', info.get('code', '')) for _, info in STOCKS.items()]

        stock_data = {}
        for code in codes:
            if not code:
                continue
            df = cache.get_cached_kline(code, "K_DAY")
            if not df.empty and len(df) >= 20:
                stock_data[code] = df

        if not stock_data:
            return jsonify(api_error(ApiErrorCode.DATA_NOT_FOUND, "没有可用的股票数据，请先获取K线数据")), 404

        # 执行选股
        picks = picker.pick_top_stocks(stock_data, n_stocks=n_stocks, weight_mode=weight_mode)

        # 计算因子暴露度（对第一只选中的股票）
        exposures = {}
        if picks:
            top_code = picks[0].get('code', '')
            if top_code in stock_data:
                exp = picker.calculate_factor_exposure(stock_data[top_code])
                for fname, series in exp.items():
                    latest_val = series.dropna().iloc[-1] if not series.dropna().empty else 0.0
                    exposures[fname] = float(latest_val)

        return jsonify(api_success(_to_json_safe({
            "picks": picks,
            "total_stocks": len(stock_data),
            "requested_n": n_stocks,
            "weight_mode": weight_mode,
            "factor_exposures": exposures,
        })))

    except Exception as e:
        logger.error(f"多因子选股失败: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500


@factors_bp.route('/api/factors/clear_cache', methods=['POST'])
def clear_factor_cache():
    """清除因子缓存

    请求体:
        {
            "code": "SH.601138",  // 可选，指定股票
            "factor": "momentum_5"  // 可选，指定因子
        }
    """
    try:
        data = request.get_json() or {}
        code = data.get('code')
        factor_name = data.get('factor')

        cache = _get_cache()
        cache.clear_factor_cache(code=code, factor_name=factor_name)

        return jsonify(api_success(None, f"已清除因子缓存 (code={code or 'all'}, factor={factor_name or 'all'})"))

    except Exception as e:
        logger.error(f"清除因子缓存失败: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e))), 500
