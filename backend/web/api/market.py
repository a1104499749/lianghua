"""
市场数据与回测 API（FastAPI 版）

- K线 (with/without MA)
- 回测 (ma_cross / multi_ma)
- 异常检测
- 异常详情
- 资金流
- 行业 (板块 / 龙头跟随 / 板块放量)
- 多周期联合分析
- 策略优化
- 市场快照

统一响应格式: {code, data, message}
"""
import json
import logging
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Query, Body, Request

from .api_utils import (
    api_success, api_error, ApiErrorCode,
    handle_api_exceptions, _to_json_safe,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["market"])

# 全局引用（由 main.py lifespan 注入）
_cache = None
_futu_client_getter = None
_broadcast_progress = None
_broadcast_backtest_result = None
_broadcast_anomaly = None


def set_market_deps(cache, futu_client_getter, broadcast_progress=None,
                    broadcast_backtest_result=None, broadcast_anomaly=None):
    """注入依赖"""
    global _cache, _futu_client_getter, _broadcast_progress
    global _broadcast_backtest_result, _broadcast_anomaly
    _cache = cache
    _futu_client_getter = futu_client_getter
    _broadcast_progress = broadcast_progress
    _broadcast_backtest_result = broadcast_backtest_result
    _broadcast_anomaly = broadcast_anomaly


def _get_cache():
    if _cache is None:
        from core.data_cache import DataCache
        from config import DB_PATH
        return DataCache(DB_PATH)
    return _cache


def _get_client():
    if _futu_client_getter is None:
        from web.main import get_client
        return get_client()
    return _futu_client_getter()


# ============================================================
# 工具函数
# ============================================================

_KL_TYPE_MAP = {
    "1m": "K_1M", "5m": "K_5M", "15m": "K_15M", "30m": "K_30M", "60m": "K_60M",
    "day": "K_DAY", "week": "K_WEEK", "month": "K_MON", "quarter": "K_QUARTER", "year": "K_YEAR",
}


def _normalize_kline_records(records, kline_type=None):
    """标准化 K 线记录的 time_key 格式"""
    daily_types = {'K_DAY', 'K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR'}
    is_daily = kline_type in daily_types or kline_type is None
    for r in records:
        tk = r.get('time_key', '')
        if isinstance(tk, str) and len(tk) > 10:
            if is_daily:
                r['time_key'] = tk[:10]
            else:
                r['time_key'] = tk.replace(' ', 'T')
    return records


# ============================================================
# /api/stocks
# ============================================================

@router.get("/stocks", summary="获取股票列表（动态加载）")
@handle_api_exceptions
async def api_stocks():
    """获取股票列表（动态加载）"""
    from config import load_stocks
    stocks = load_stocks()
    return api_success({"stocks": stocks})


# ============================================================
# /api/kline/{code}
# ============================================================

@router.get("/kline/{code}", summary="获取K线数据")
@handle_api_exceptions
async def api_kline(
    code: str,
    type: str = Query("day", description="K线类型: 1m/5m/15m/30m/60m/day/week/month"),
    start: Optional[str] = Query(None, description="开始日期 YYYY-MM-DD"),
    end: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD"),
    start_date: Optional[str] = Query(None, description="开始日期(兼容字段)"),
    end_date: Optional[str] = Query(None, description="结束日期(兼容字段)"),
):
    """获取K线数据 — 无日期参数时返回全部缓存数据"""
    ktype = _KL_TYPE_MAP.get(type, "K_DAY")
    # Accept both 'start'/'end' and 'start_date'/'end_date' for compatibility
    s = start or start_date
    e = end or end_date

    cache = _get_cache()
    cached = cache.get_cached_kline(code, ktype, s, e)

    if not cached.empty:
        data = _normalize_kline_records(cached.to_dict('records'), ktype)
        return api_success({"type": type, "data": data, "source": "cache"})

    # 从 Futu API 获取
    try:
        client = _get_client()
        ok, df = client.get_history_kline(code, start=s, end=e, ktype=ktype)
        if ok and not df.empty:
            cache.save_kline(code, ktype, df)
            data = _normalize_kline_records(df.to_dict('records'), ktype)
            return api_success({"type": type, "data": data, "source": "api"})
    except Exception as ex:
        logger.error(f"Fetch kline error: {ex}")

    return api_error(
        ApiErrorCode.DATA_NOT_FOUND,
        "无可用K线数据",
        {"code": code, "type": type, "data": []},
    )


# ============================================================
# /api/kline/{code}/with_ma
# ============================================================

@router.get("/kline/{code}/with_ma", summary="获取带均线的K线数据")
@handle_api_exceptions
async def api_kline_with_ma(
    code: str,
    type: str = Query("day"),
    ma_type: str = Query("EMA", description="MA 类型: MA/EMA"),
    periods: str = Query("10,20,30,60", description="MA 周期列表 (逗号分隔)"),
    start: Optional[str] = Query(None),
    end: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    time_range: Optional[str] = Query(None, description="时间范围 (1y/3y/5y)"),
):
    """获取带均线的K线数据"""
    from strategies.ma_strategy import add_ma_columns

    period_list = [int(p) for p in periods.split(',')]
    s = start or start_date
    e = end or end_date

    # Fallback: time_range based date calculation
    if not s and not e:
        rng = time_range or '1y'
        range_map = {'30d': 30, '90d': 90, '1y': 365, '3y': 1095, '5y': 1825, '10y': 3650}
        days = range_map.get(rng, 365)
        s = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        e = datetime.now().strftime('%Y-%m-%d')

    ktype = _KL_TYPE_MAP.get(type, "K_DAY")
    cache = _get_cache()
    cached = cache.get_cached_kline(code, ktype, s, e)

    if cached.empty:
        try:
            client = _get_client()
            ok, df = client.get_history_kline(code, start=s, end=e, ktype=ktype)
            if ok and not df.empty:
                cache.save_kline(code, ktype, df)
                cached = cache.get_cached_kline(code, ktype, s, e)
        except Exception as ex:
            return api_error(ApiErrorCode.INTERNAL_ERROR, str(ex))

    if cached.empty:
        return api_success([])

    # 添加均线
    result = add_ma_columns(cached, period_list, ma_type)
    data = _normalize_kline_records(result.to_dict('records'), ktype)

    return api_success({
        "type": type,
        "ma_type": ma_type,
        "periods": period_list,
        "data": data,
    })


# ============================================================
# /api/backtest/{code}  (GET + POST 共享 handler)
# ============================================================

@router.get("/backtest/{code}", summary="运行回测 (GET)")
@handle_api_exceptions
async def api_backtest_get(
    code: str,
    strategy: str = Query("ma_cross"),
    type: str = Query("day"),
    fast: int = Query(10),
    slow: int = Query(30),
    ma_type: str = Query("EMA"),
    start: str = Query("2020-01-01"),
    end: Optional[str] = Query(None),
):
    return await _run_backtest(code, strategy, type, fast, slow, ma_type, start, end)


@router.post("/backtest/{code}", summary="运行回测 (POST)")
@handle_api_exceptions
async def api_backtest_post(code: str, payload: dict = Body(default_factory=dict)):
    return await _run_backtest(
        code,
        payload.get("strategy", "ma_cross"),
        payload.get("type", "day"),
        int(payload.get("fast", 10)),
        int(payload.get("slow", 30)),
        payload.get("ma_type", "EMA"),
        payload.get("start", "2020-01-01"),
        payload.get("end"),
    )


async def _run_backtest(code, strategy, kline_type, fast, slow, ma_type, start, end):
    """共用回测核心逻辑"""
    from strategies.ma_strategy import (
        backtest_ma_strategy, multi_period_ma_backtest,
    )

    ktype = _KL_TYPE_MAP.get(kline_type, "K_DAY")
    if not end:
        end = datetime.now().strftime('%Y-%m-%d')

    cache = _get_cache()

    if _broadcast_progress:
        _broadcast_progress({
            "task_id": "backtest",
            "progress": 0,
            "detail": f"准备回测 {code}...",
            "status": "running",
        })

    df = cache.get_cached_kline(code, ktype, start, end)
    if df.empty:
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "backtest",
                "progress": 0,
                "detail": "无数据，请先获取K线数据",
                "status": "error",
            })
        return api_error(ApiErrorCode.KLINE_DATA_EMPTY, "无K线数据，请先获取数据")

    if _broadcast_progress:
        _broadcast_progress({
            "task_id": "backtest",
            "progress": 20,
            "detail": f"数据加载完成，共 {len(df)} 条K线",
            "status": "running",
        })

    if strategy == 'ma_cross':
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "backtest",
                "progress": 30,
                "detail": "运行MA均线交叉策略...",
                "status": "running",
            })
        result = backtest_ma_strategy(df, fast, slow, ma_type)

        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "backtest",
                "progress": 80,
                "detail": "策略计算完成，正在保存结果...",
                "status": "running",
            })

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
            params=json.dumps({"fast": fast, "slow": slow, "ma_type": ma_type}),
        )

        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "backtest",
                "progress": 90,
                "detail": "结果已保存，正在推送...",
                "status": "running",
            })

        if _broadcast_backtest_result:
            _broadcast_backtest_result(code, result)

        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "backtest",
                "progress": 100,
                "detail": "回测完成",
                "status": "done",
            })

        return api_success(_to_json_safe(result))

    elif strategy == 'multi_ma':
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "backtest",
                "progress": 30,
                "detail": "运行多周期MA策略...",
                "status": "running",
            })
        results = multi_period_ma_backtest(df, ma_type=ma_type)

        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "backtest",
                "progress": 100,
                "detail": "多周期MA回测完成",
                "status": "done",
            })

        return api_success({"strategy": "multi_ma", "results": results})

    else:
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "backtest",
                "progress": 0,
                "detail": f"未知策略: {strategy}",
                "status": "error",
            })
        return api_error(ApiErrorCode.VALIDATION_ERROR, f"未知策略: {strategy}")


# ============================================================
# /api/anomaly/{code}
# ============================================================

@router.get("/anomaly/{code}", summary="异常检测")
@handle_api_exceptions
async def api_anomaly(
    code: str,
    type: str = Query("day"),
    vol_mult: float = Query(3.0, description="成交量倍数阈值"),
    price_thresh: float = Query(0.05, description="价格变动阈值"),
):
    """异常检测"""
    from detectors.anomaly_detector import AnomalyDetector

    ktype = _KL_TYPE_MAP.get(type, "K_DAY")
    cache = _get_cache()
    s = (datetime.now() - timedelta(days=180)).strftime('%Y-%m-%d')
    e = datetime.now().strftime('%Y-%m-%d')
    df = cache.get_cached_kline(code, ktype, s, e)

    if df.empty:
        return api_error(ApiErrorCode.KLINE_DATA_EMPTY, "无可用数据")

    detector = AnomalyDetector(
        volume_multiplier=vol_mult,
        price_change_threshold=price_thresh,
    )
    anomalies = detector.detect_all(df, kline_type=ktype, code=code)

    # 实时推送异常事件
    if _broadcast_anomaly:
        for anomaly in anomalies:
            _broadcast_anomaly(code, anomaly)

    return api_success({
        "type": type,
        "anomalies": anomalies,
        "count": len(anomalies),
    })


# ============================================================
# /api/anomaly_detail/{code}
# ============================================================

@router.get("/anomaly_detail/{code}", summary="获取异常事件详情（含上下文数据）")
@handle_api_exceptions
async def api_anomaly_detail(
    code: str,
    time: str = Query("", description="异常时间 (YYYY-MM-DD HH:MM)"),
    type: str = Query("day"),
):
    """获取异常事件详情（含上下文数据）"""
    from detectors.anomaly_detector import AnomalyDetector

    ktype = _KL_TYPE_MAP.get(type, "K_DAY")
    cache = _get_cache()
    s = (datetime.now() - timedelta(days=180)).strftime('%Y-%m-%d')
    e = datetime.now().strftime('%Y-%m-%d')

    kline_df = cache.get_cached_kline(code, ktype, s, e)
    capital_df = cache.get_cached_capital_flow(code, "DAY", s, e)

    if kline_df.empty:
        return api_error(ApiErrorCode.KLINE_DATA_EMPTY, "无数据")

    detector = AnomalyDetector()
    anomalies = detector.detect_all(kline_df, capital_df, ktype, code)

    # 找到指定时间的异常
    target_anomaly = None
    for a in anomalies:
        if a.get('time', '')[:16] == time[:16]:
            target_anomaly = a
            break

    if not target_anomaly:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, "未找到该异常记录")

    context = detector.find_anomaly_context(target_anomaly, kline_df, capital_df)
    return api_success(context)


# ============================================================
# /api/capital_flow/{code}
# ============================================================

@router.get("/capital_flow/{code}", summary="获取资金流数据")
@handle_api_exceptions
async def api_capital_flow(
    code: str,
    period: str = Query("DAY"),
    start: Optional[str] = Query(None),
    end: Optional[str] = Query(None),
):
    """获取资金流数据"""
    if not start:
        start = (datetime.now() - timedelta(days=90)).strftime('%Y-%m-%d')
    if not end:
        end = datetime.now().strftime('%Y-%m-%d')

    cache = _get_cache()
    cached = cache.get_cached_capital_flow(code, period, start, end)

    if not cached.empty:
        return api_success({"data": cached.to_dict('records'), "source": "cache"})

    try:
        client = _get_client()
        ok, df = client.get_capital_flow(code, period_type=period, start=start, end=end)
        if ok and not df.empty:
            cache.save_capital_flow(code, period, df)
            return api_success({"data": df.to_dict('records'), "source": "api"})
    except Exception as ex:
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(ex))

    return api_success([])


# ============================================================
# /api/industry/{code}
# ============================================================

@router.get("/industry/{code}", summary="获取股票的行业板块信息和龙头/跟随分析")
@handle_api_exceptions
async def api_industry_analysis(code: str):
    """获取股票的行业板块信息和龙头/跟随分析"""
    cache = _get_cache()
    client = _get_client()

    # 1. 获取股票所属板块
    try:
        ok, plate_df = client.get_owner_plate([code])
        if ok and not plate_df.empty:
            cache.save_plate_info(code, plate_df)
    except Exception as ex:
        logger.warning(f"Get owner plate error: {ex}")
        plate_df = cache.get_stock_plates(code)
    else:
        plate_df = cache.get_stock_plates(code)

    if plate_df.empty:
        return api_error(
            ApiErrorCode.DATA_NOT_FOUND,
            "未找到板块信息",
            {"code": code, "plates": []},
        )

    plates = plate_df.to_dict('records')
    plate_code = plates[0].get('plate_code', '')
    plate_name = plates[0].get('plate_name', '')

    # 2. 获取板块成分股（第一个板块）
    try:
        ok, stock_df = client.get_plate_stock(plate_code)
        if ok and not stock_df.empty:
            cache.save_plate_stock_list(plate_code, stock_df)
    except Exception as ex:
        logger.warning(f"Get plate stock error: {ex}")
        stock_df = cache.get_plate_stock_list(plate_code)
    else:
        stock_df = cache.get_plate_stock_list(plate_code)

    stock_list = stock_df.to_dict('records') if not stock_df.empty else []

    return api_success(_to_json_safe({
        "plates": plates,
        "plate_code": plate_code,
        "plate_name": plate_name,
        "stock_count": len(stock_list),
        "stocks": stock_list[:20],
    }))


# ============================================================
# /api/industry/{code}/analysis
# ============================================================

@router.get("/industry/{code}/analysis", summary="运行龙头/跟随分析和板块放量对比")
@handle_api_exceptions
async def api_industry_leader_analysis(code: str):
    """运行龙头/跟随分析和板块放量对比"""
    from detectors.industry_analyzer import IndustryAnalyzer

    cache = _get_cache()
    client = _get_client()

    # 获取板块信息
    plate_df = cache.get_stock_plates(code)
    if plate_df.empty:
        try:
            ok, plate_df = client.get_owner_plate([code])
            if ok and not plate_df.empty:
                cache.save_plate_info(code, plate_df)
        except Exception:
            pass
        plate_df = cache.get_stock_plates(code)

    if plate_df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, "未找到板块信息，请先获取板块数据")

    plate_code = plate_df.iloc[0]['plate_code']

    # 获取成分股列表
    stock_list_df = cache.get_plate_stock_list(plate_code)
    if stock_list_df.empty:
        try:
            ok, stock_list_df = client.get_plate_stock(plate_code)
            if ok and not stock_list_df.empty:
                cache.save_plate_stock_list(plate_code, stock_list_df)
        except Exception:
            pass
        stock_list_df = cache.get_plate_stock_list(plate_code)

    if stock_list_df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, "无法获取板块成分股")

    # 获取目标股票K线
    target_kline = cache.get_cached_kline(code, "K_DAY")
    if target_kline.empty:
        return api_error(ApiErrorCode.KLINE_DATA_EMPTY, "目标股票无K线数据，请先获取数据")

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
        return api_error(
            ApiErrorCode.KLINE_DATA_EMPTY,
            "成分股无K线数据",
            {"code": code, "plate_code": plate_code, "member_codes": member_codes},
        )

    # 运行分析
    analyzer = IndustryAnalyzer()
    leader_result = analyzer.analyze_leader_follower(
        target_kline, industry_klines, target_capital, industry_capitals,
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

    cache.save_industry_analysis(code, plate_code, json.dumps(result, default=str))

    return api_success(_to_json_safe(result))


# ============================================================
# /api/industry/{code}/volume
# ============================================================

@router.get("/industry/{code}/volume", summary="板块放量对比（快速接口）")
@handle_api_exceptions
async def api_industry_volume(code: str):
    """板块放量对比（快速接口）"""
    from detectors.industry_analyzer import IndustryAnalyzer

    cache = _get_cache()
    plate_df = cache.get_stock_plates(code)
    if plate_df.empty:
        return api_error(ApiErrorCode.DATA_NOT_FOUND, "无板块数据")

    plate_code = plate_df.iloc[0]['plate_code']
    stock_list_df = cache.get_plate_stock_list(plate_code)

    target_kline = cache.get_cached_kline(code, "K_DAY")
    if target_kline.empty:
        return api_error(ApiErrorCode.KLINE_DATA_EMPTY, "无K线数据")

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
    return api_success(_to_json_safe(result))


# ============================================================
# /api/multi_period/{code}
# ============================================================

@router.get("/multi_period/{code}", summary="多周期联合分析")
@handle_api_exceptions
async def api_multi_period(code: str):
    """多周期联合分析"""
    cache = _get_cache()
    try:
        from core.multi_period import MultiPeriodAnalyzer
        analyzer = MultiPeriodAnalyzer(cache)
        result = analyzer.analyze(code)
        return api_success(_to_json_safe(result))
    except ImportError:
        return api_error(ApiErrorCode.FEATURE_NOT_AVAILABLE, "多周期分析模块暂未开放") \
            if hasattr(ApiErrorCode, 'FEATURE_NOT_AVAILABLE') else \
            api_error(ApiErrorCode.INTERNAL_ERROR, "多周期分析模块暂未开放")
    except Exception as ex:
        logger.error(f"Multi period analysis error: {ex}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(ex))


# ============================================================
# /api/optimize/{code}  (GET + POST 共享 handler)
# ============================================================

@router.get("/optimize/{code}", summary="策略参数优化 (GET)")
@handle_api_exceptions
async def api_optimize_get(
    code: str,
    strategy: str = Query("ma_cross"),
    type: str = Query("day"),
    metric: str = Query("custom"),
    start: str = Query("2020-01-01"),
    end: Optional[str] = Query(None),
):
    return await _run_optimize(code, strategy, type, metric, start, end)


@router.post("/optimize/{code}", summary="策略参数优化 (POST)")
@handle_api_exceptions
async def api_optimize_post(code: str, payload: dict = Body(default_factory=dict)):
    return await _run_optimize(
        code,
        payload.get("strategy", "ma_cross"),
        payload.get("type", "day"),
        payload.get("metric", "custom"),
        payload.get("start", "2020-01-01"),
        payload.get("end"),
    )


async def _run_optimize(code, strategy, kline_type, metric, start, end):
    """共用策略参数优化逻辑"""
    ktype = _KL_TYPE_MAP.get(kline_type, "K_DAY")
    if not end:
        end = datetime.now().strftime('%Y-%m-%d')

    cache = _get_cache()
    df = cache.get_cached_kline(code, ktype, start, end)
    if df.empty:
        return api_error(ApiErrorCode.KLINE_DATA_EMPTY, "无K线数据，请先获取数据")

    try:
        from strategies.strategy_optimizer import StrategyOptimizer
        from core.backtest_engine import BacktestEngine
        optimizer = StrategyOptimizer(BacktestEngine())

        if strategy == 'ma_cross':
            result = optimizer.optimize_ma_cross(df, metric=metric)
        elif strategy == 'volume':
            result = optimizer.optimize_volume_strategy(df, metric=metric)
        else:
            return api_error(ApiErrorCode.VALIDATION_ERROR, f"未知策略: {strategy}")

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
                params=json.dumps(result.get('best_params', {})),
            )

        return api_success(_to_json_safe(result))
    except ImportError:
        return api_error(ApiErrorCode.INTERNAL_ERROR, "策略优化模块暂未开放")
    except Exception as ex:
        logger.error(f"Optimization error: {ex}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(ex))


# ============================================================
# /api/market_snapshot  (POST + GET 兼容)
# ============================================================

async def _do_market_snapshot(code_list):
    """共用市场快照处理逻辑"""
    if not code_list:
        return api_error(ApiErrorCode.INVALID_PARAMS, "code_list is required")
    if len(code_list) > 400:
        code_list = code_list[:400]

    # 格式化股票代码
    formatted_codes = []
    for code in code_list:
        code_str = str(code).strip()
        if '.' not in code_str:
            if len(code_str) == 6 and code_str.isdigit():
                if code_str.startswith('6'):
                    code_str = f'SH.{code_str}'
                elif code_str.startswith('0') or code_str.startswith('3'):
                    code_str = f'SZ.{code_str}'
                else:
                    code_str = f'SZ.{code_str}'
            elif len(code_str) == 5 and code_str.isdigit():
                code_str = f'HK.{code_str}'
            else:
                code_str = f'US.{code_str.upper()}'
        formatted_codes.append(code_str)

    try:
        client = _get_client()
        ok, df = client.get_market_snapshot(formatted_codes)
        if ok and not df.empty:
            data = df.to_dict('records')
            return api_success(_to_json_safe({
                "code_list": formatted_codes,
                "data": data,
                "count": len(data),
            }))
        return api_error(
            ApiErrorCode.EXTERNAL_SERVICE_ERROR,
            "获取市场快照失败",
            {"code_list": formatted_codes},
        )
    except Exception as ex:
        logger.error(f"Market snapshot error: {ex}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(ex))


@router.get("/market_snapshot", summary="获取市场快照（GET 方式，query string）")
@handle_api_exceptions
async def api_market_snapshot_get(
    codes: str = Query("", description="逗号分隔的股票代码"),
):
    """GET 方式获取市场快照（与 POST 兼容）"""
    code_list = [c.strip() for c in codes.split(",") if c.strip()]
    return await _do_market_snapshot(code_list)


@router.post("/market_snapshot", summary="获取市场快照（POST 方式，body JSON）")
@handle_api_exceptions
async def api_market_snapshot_post(payload: dict = Body(default_factory=dict)):
    """POST 方式获取市场快照（与 GET 兼容）"""
    code_list = payload.get("code_list", []) or payload.get("codes", [])
    return await _do_market_snapshot(code_list)
