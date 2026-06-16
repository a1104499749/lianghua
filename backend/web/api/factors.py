"""
因子分析 API（FastAPI 版）

提供因子计算、IC 分析、分层回测、多因子选股等 RESTful API。

统一响应格式: {code, data, message}
"""
import logging
import numpy as np
import pandas as pd
from typing import Optional
from fastapi import APIRouter, Body

from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

logger = logging.getLogger(__name__)

router = APIRouter(tags=["factors"])

# 延迟导入以避免循环引用 (data_cache 在 main.py lifespan 中注入)
_data_cache = None


def set_factors_cache(cache):
    """由 main.py lifespan 注入 data_cache"""
    global _data_cache
    _data_cache = cache


def _get_cache():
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
        return _to_json_safe(obj.to_dict(orient="records"))
    elif pd.isna(obj):
        return None
    return obj


# ============================================================
# /api/factors/list
# ============================================================

@router.get("/factors/list", summary="返回所有可用因子列表")
@handle_api_exceptions
async def list_factors():
    try:
        from factors import list_available_factors
        factors_list = list_available_factors()
        return api_success(_to_json_safe(factors_list))
    except Exception as e:
        logger.error(f"获取因子列表失败: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/factors/calculate
# ============================================================

@router.post("/factors/calculate", summary="计算指定股票的因子值")
@handle_api_exceptions
async def calculate_factor(payload: dict = Body(default_factory=dict)):
    code = payload.get("code", "")
    factor_name = payload.get("factor", "")
    start_date = payload.get("start_date", "")
    end_date = payload.get("end_date", "")

    if not code or not factor_name:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code, factor")

    try:
        cache = _get_cache()
        df = cache.get_cached_kline(code, "K_DAY", start=start_date, end=end_date)
        if df.empty:
            return api_error(ApiErrorCode.DATA_NOT_FOUND, f"无数据: {code}")

        from factors import get_factor_by_name
        factor = get_factor_by_name(factor_name)
        factor_values = factor.calculate(df)

        values_list = []
        for idx, val in factor_values.items():
            time_key = str(df.loc[idx, "time_key"]) if "time_key" in df.columns else str(idx)
            values_list.append({
                "time_key": time_key,
                "value": float(val) if not pd.isna(val) else None,
            })

        valid_values = factor_values.dropna()
        stats = {
            "count": len(valid_values),
            "mean": float(valid_values.mean()) if len(valid_values) > 0 else None,
            "std": float(valid_values.std()) if len(valid_values) > 1 else None,
            "min": float(valid_values.min()) if len(valid_values) > 0 else None,
            "max": float(valid_values.max()) if len(valid_values) > 0 else None,
        }

        return api_success({
            "factor": factor_name,
            "values": values_list,
            "stats": _to_json_safe(stats),
        })

    except ValueError as e:
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))
    except NotImplementedError as e:
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))
    except Exception as e:
        logger.error(f"计算因子失败: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/factors/ic_analysis
# ============================================================

@router.post("/factors/ic_analysis", summary="IC 分析")
@handle_api_exceptions
async def ic_analysis(payload: dict = Body(default_factory=dict)):
    code = payload.get("code", "")
    factor_name = payload.get("factor", "")
    forward_days = payload.get("forward_days", 5)
    force_refresh = payload.get("force_refresh", False)

    if not code or not factor_name:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code, factor")

    cache = _get_cache()
    params = {"forward_days": forward_days}

    # 1. 先查缓存
    if not force_refresh:
        cached = cache.get_cached_factor_result(code, factor_name, "ic", params)
        if cached:
            return api_success({"data": cached, "source": "cache"})

    # 2. 缓存未命中，计算
    df = cache.get_cached_kline(code, "K_DAY")
    if df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"无数据: {code}")

    from factors import get_factor_by_name, FactorAnalyzer
    factor = get_factor_by_name(factor_name)
    analyzer = FactorAnalyzer(factor)

    ic_series = analyzer.calculate_ic(df, forward_days=forward_days)
    ic_ir = analyzer.calculate_ic_ir(ic_series)

    ic_data = []
    for idx, ic_val in ic_series.items():
        if pd.isna(ic_val):
            continue
        time_key = str(df.loc[idx, "time_key"]) if "time_key" in df.columns else str(idx)
        ic_data.append({"time_key": time_key, "ic": float(ic_val)})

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
    cache.save_factor_result(code, factor_name, "ic", params, result)
    return api_success({"data": _to_json_safe(result), "source": "calculated"})


# ============================================================
# /api/factors/layer_backtest
# ============================================================

@router.post("/factors/layer_backtest", summary="分层回测")
@handle_api_exceptions
async def layer_backtest(payload: dict = Body(default_factory=dict)):
    code = payload.get("code", "")
    factor_name = payload.get("factor", "")
    n_groups = payload.get("n_groups", 5)
    forward_days = payload.get("forward_days", 5)
    force_refresh = payload.get("force_refresh", False)

    if not code or not factor_name:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code, factor")

    cache = _get_cache()
    params = {"n_groups": n_groups, "forward_days": forward_days}

    if not force_refresh:
        cached = cache.get_cached_factor_result(code, factor_name, "layer", params)
        if cached:
            return api_success({"data": cached, "source": "cache"})

    df = cache.get_cached_kline(code, "K_DAY")
    if df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"无数据: {code}")

    from factors import get_factor_by_name, FactorAnalyzer
    factor = get_factor_by_name(factor_name)
    analyzer = FactorAnalyzer(factor)

    result_df = analyzer.layer_backtest(df, n_groups=n_groups, forward_days=forward_days)
    if result_df.empty:
        result = {
            "code": code,
            "factor": factor_name,
            "layers": [],
            "message": "数据不足，无法进行分层回测",
        }
        return api_success(result)

    layers = result_df.to_dict("records")
    result = _to_json_safe({
        "code": code,
        "factor": factor_name,
        "n_groups": n_groups,
        "forward_days": forward_days,
        "layers": layers,
    })

    cache.save_factor_result(code, factor_name, "layer", params, result)
    return api_success({"data": result, "source": "calculated"})


# ============================================================
# /api/factors/factor_decay
# ============================================================

@router.post("/factors/factor_decay", summary="因子衰减分析")
@handle_api_exceptions
async def factor_decay(payload: dict = Body(default_factory=dict)):
    code = payload.get("code", "")
    factor_name = payload.get("factor", "")
    max_days = payload.get("max_days", 20)
    force_refresh = payload.get("force_refresh", False)

    if not code or not factor_name:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少必要参数: code, factor")

    cache = _get_cache()
    params = {"max_days": max_days}

    if not force_refresh:
        cached = cache.get_cached_factor_result(code, factor_name, "decay", params)
        if cached:
            return api_success({"data": cached, "source": "cache"})

    df = cache.get_cached_kline(code, "K_DAY")
    if df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, f"无数据: {code}")

    from factors import get_factor_by_name, FactorAnalyzer
    factor = get_factor_by_name(factor_name)
    analyzer = FactorAnalyzer(factor)

    result_df = analyzer.factor_decay(df, max_days=max_days)
    result = _to_json_safe({
        "code": code,
        "factor": factor_name,
        "decay_data": result_df.to_dict("records") if not result_df.empty else [],
    })

    cache.save_factor_result(code, factor_name, "decay", params, result)
    return api_success({"data": result, "source": "calculated"})


# ============================================================
# /api/factors/pick_stocks
# ============================================================

@router.post("/factors/pick_stocks", summary="多因子选股")
@handle_api_exceptions
async def pick_stocks(payload: dict = Body(default_factory=dict)):
    factors_config = payload.get("factors", [])
    n_stocks = payload.get("n_stocks", 10)
    weight_mode = payload.get("weight_mode", "equal")
    codes = payload.get("codes", [])

    if not factors_config:
        return api_error(ApiErrorCode.INVALID_PARAMS, "缺少因子配置")

    from factors import get_factor_by_name, MultiFactorPicker
    picker = MultiFactorPicker()

    for fc in factors_config:
        fname = fc.get("name", "")
        fweight = fc.get("weight", 1.0)
        if not fname:
            continue
        try:
            factor = get_factor_by_name(fname)
            picker.add_factor(factor, weight=fweight)
        except ValueError:
            logger.warning(f"未知因子: {fname}")

    if not picker.factors:
        return api_error(ApiErrorCode.INVALID_PARAMS, "没有有效的因子")

    cache = _get_cache()

    if not codes:
        from config import STOCKS
        codes = [info.get("a_share", info.get("code", "")) for _, info in STOCKS.items()]

    stock_data = {}
    for code in codes:
        if not code:
            continue
        df = cache.get_cached_kline(code, "K_DAY")
        if not df.empty and len(df) >= 20:
            stock_data[code] = df

    if not stock_data:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, "没有可用的股票数据，请先获取K线数据")

    picks = picker.pick_top_stocks(stock_data, n_stocks=n_stocks, weight_mode=weight_mode)

    exposures = {}
    if picks:
        top_code = picks[0].get("code", "")
        if top_code in stock_data:
            exp = picker.calculate_factor_exposure(stock_data[top_code])
            for fname, series in exp.items():
                latest_val = series.dropna().iloc[-1] if not series.dropna().empty else 0.0
                exposures[fname] = float(latest_val)

    return api_success(_to_json_safe({
        "picks": picks,
        "total_stocks": len(stock_data),
        "requested_n": n_stocks,
        "weight_mode": weight_mode,
        "factor_exposures": exposures,
    }))


# ============================================================
# /api/factors/clear_cache
# ============================================================

@router.post("/factors/clear_cache", summary="清除因子缓存")
@handle_api_exceptions
async def clear_factor_cache(payload: dict = Body(default_factory=dict)):
    code = payload.get("code")
    factor_name = payload.get("factor")

    cache = _get_cache()
    cache.clear_factor_cache(code=code, factor_name=factor_name)
    return api_success(None, f"已清除因子缓存 (code={code or 'all'}, factor={factor_name or 'all'})")
