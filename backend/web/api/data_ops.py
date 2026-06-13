"""
数据操作 API 蓝图
- 一键获取所有股票数据
- 一键回测
- 单股票数据获取
- 股票数据统计
- 删除股票

统一响应格式: {code, data, error}
"""
import logging
import threading
from datetime import datetime, timedelta
import pandas as pd
from flask import Blueprint, request, jsonify
from config import STOCK_CODES, BACKTEST_CONFIG, COMMON_KLINE_TYPES, KL_TYPE_MAP, KLINE_TYPE_PRIORITY, LONG_PERIOD_TYPES, load_stocks, save_stocks
from .api_utils import api_success, api_error, ApiErrorCode

logger = logging.getLogger(__name__)
data_ops_bp = Blueprint('data_ops', __name__)

# 全局引用（由 app.py 注入）
_cache = None
_futu_client_getter = None
_broadcast_progress = None
_broadcast_backtest_result = None

# 取消事件（用于取消 fetch_all 任务）
_cancel_event = threading.Event()

# 全局任务状态
_task_status = {
    "fetch_all": {"running": False, "progress": 0, "total": 0, "current": "", "errors": [], "skipped": 0},
    "backtest_all": {"running": False, "progress": 0, "total": 0, "current": "", "errors": []},
}

def set_data_ops_deps(cache, futu_client_getter, broadcast_progress, broadcast_backtest_result):
    global _cache, _futu_client_getter, _broadcast_progress, _broadcast_backtest_result
    _cache = cache
    _futu_client_getter = futu_client_getter
    _broadcast_progress = broadcast_progress
    _broadcast_backtest_result = broadcast_backtest_result


def _was_recently_fetched(code, ktype, skip_hours):
    """Check if a (code, ktype) pair was successfully fetched within the last N hours."""
    if skip_hours <= 0:
        return False
    try:
        log_df = _cache.get_fetch_log(code=code, limit=50)
        if log_df.empty:
            return False
        cutoff = datetime.now() - timedelta(hours=skip_hours)
        for _, row in log_df.iterrows():
            if row['kline_type'] == ktype and row['status'] == 'success':
                fetch_time = row['fetch_time']
                if isinstance(fetch_time, str):
                    fetch_time = datetime.fromisoformat(fetch_time)
                if fetch_time >= cutoff:
                    return True
    except Exception as e:
        logger.warning(f"Recent fetch check error for {code}/{ktype}: {e}")
    return False


@data_ops_bp.route('/api/fetch_stock', methods=['POST'])
def fetch_single_stock():
    """获取单只股票数据（智能拉取：检查数据库缺口，只拉取缺失数据）
    支持参数:
      - code: 股票代码（必填）
      - kline_types: K线类型列表（可选，默认 COMMON_KLINE_TYPES）
      - start / end: 日期范围（可选）
      - force: 为 true 时忽略数据库检查，强制重新获取（可选，默认 false）
    """
    data = request.get_json() or {}
    code = data.get('code')
    kline_types = data.get('kline_types', COMMON_KLINE_TYPES)
    start = data.get('start', (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d'))
    end = data.get('end', datetime.now().strftime('%Y-%m-%d'))
    force = bool(data.get('force', False))

    # Normalize kline_types: accept both frontend format ("day","1m") and backend format ("K_DAY","K_1M")
    kline_types = [KL_TYPE_MAP.get(t, t) for t in kline_types]

    if not code:
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "Missing code"))

    try:
        client = _futu_client_getter()
        
        # 检查 Futu API 额度
        try:
            ok, quota_info = client.get_history_kl_quota(get_detail=False)
            if ok:
                quota_used = quota_info.get('quota_used', 0)
                quota_total = quota_info.get('quota_total', 0)
                remaining = quota_total - quota_used
                if remaining < len(kline_types):
                    logger.warning(f"Insufficient Futu API quota: {remaining} remaining, {len(kline_types)} needed")
                    return jsonify(api_error(
                        ApiErrorCode.EXTERNAL_SERVICE_ERROR,
                        f"Futu API 额度不足（剩余 {remaining}，需要 {len(kline_types)}）",
                        {"used": quota_used, "total": quota_total, "remaining": remaining}
                    )), 400
        except Exception as qe:
            logger.warning(f"Quota check failed: {qe}")  # 额度检查失败不阻止拉取
        
        results = {}
        total_ktypes = len(kline_types)

        # Broadcast start
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "fetch_single",
                "progress": 0,
                "current": 0,
                "total": total_ktypes,
                "detail": f"开始智能获取 {code} 的数据...",
                "status": "running"
            })

        for idx, ktype in enumerate(kline_types, start=1):
            progress = int((idx / total_ktypes) * 100)
            type_name = {v: k for k, v in KL_TYPE_MAP.items()}.get(ktype, ktype)
            # Minute-level types produce large datasets → slow pagination
            is_minute = ktype in ('K_1M', 'K_3M', 'K_5M', 'K_10M', 'K_15M', 'K_30M', 'K_60M', 'K_120M')

            # Broadcast per-ktype progress
            if _broadcast_progress:
                _broadcast_progress({
                    "task_id": "fetch_single",
                    "progress": progress,
                    "current": idx,
                    "total": total_ktypes,
                    "detail": f"正在检查 {code} 的 {type_name} 数据缺口...",
                    "status": "running"
                })

            # 智能拉取：检查数据库缺口
            # 长周期K线（周/月/季/年）数据量小，直接全量拉取不做日期限制
            is_long_period = ktype in LONG_PERIOD_TYPES
            fetch_start = None if is_long_period else start
            fetch_end = None if is_long_period else end

            if not force:
                # 长周期类型跳过缺口检测，直接全量拉取（upsert 会自动去重）
                gaps = _cache.find_data_gaps(code, ktype, fetch_start, fetch_end) if not is_long_period else [(None, None)]
                db_min, db_max = _cache.get_kline_date_range(code, ktype)
                logger.debug(f"[SmartFetch] {code}/{ktype}: request={fetch_start}~{fetch_end}, db={db_min}~{db_max}, gaps={gaps}, long_period={is_long_period}")
                if not gaps and not is_long_period:
                    # 数据库已覆盖整个时间范围（仅对非长周期生效）
                    results[ktype] = {"count": 0, "status": "skipped", "reason": "data_exists"}
                    logger.info(f"Skipped {code}/{ktype} (data already exists in DB)")
                    continue
                
                # 拉取数据（长周期直接全量，短周期只拉缺失的时间范围）
                total_count = 0
                fetch_segments = gaps if gaps else [(None, None)]
                for gap_idx, (gap_start, gap_end) in enumerate(fetch_segments, start=1):
                    if _broadcast_progress:
                        if is_long_period:
                            hint = "（全量拉取历史数据）"
                        elif is_minute:
                            hint = "（分钟数据量大，请耐心等待）"
                        else:
                            hint = ""
                        detail = f"正在获取 {code} 的 {type_name} 数据"
                        if not is_long_period and gap_start and gap_end:
                            detail += f"（{gap_start} 至 {gap_end}，第{gap_idx}/{len(fetch_segments)}段）"
                        elif is_long_period:
                            detail += "（全量历史）"
                        _broadcast_progress({
                            "task_id": "fetch_single",
                            "progress": progress,
                            "current": idx,
                            "total": total_ktypes,
                            "detail": f"{detail}{hint}...",
                            "status": "running"
                        })
                    
                    ok, df = client.get_history_kline(code, start=gap_start, end=gap_end, ktype=ktype)
                    
                    # Supplement: 交易时段 request_history_kline 可能不包含今日数据
                    # 额外请求今日K线确保数据最新
                    if ok and not is_minute:
                        try:
                            ok2, today_df = client.get_latest_bar(code, ktype=ktype)
                            if ok2 and not today_df.empty:
                                if df.empty:
                                    df = today_df
                                else:
                                    # 检查今日数据是否已在历史数据中
                                    today_key = today_df.iloc[0].get('time_key', '')
                                    existing_keys = set(df['time_key'].astype(str)) if 'time_key' in df.columns else set()
                                    if str(today_key) not in existing_keys:
                                        df = pd.concat([df, today_df], ignore_index=True)
                                        logger.debug(f"[SmartFetch] {code}/{ktype}: supplemented today's bar")
                        except Exception as supp_err:
                            logger.debug(f"[SmartFetch] Today supplement failed for {code}/{ktype}: {supp_err}")
                    
                    if ok and not df.empty:
                        count = _cache.save_kline(code, ktype, df)
                        _cache.log_fetch(code, ktype, count)
                        total_count += count
                        if _broadcast_progress:
                            _broadcast_progress({
                                "task_id": "fetch_single",
                                "progress": progress,
                                "current": idx,
                                "total": total_ktypes,
                                "detail": f"{code} {type_name}: 已获取 {total_count} 条",
                                "status": "running"
                            })
                    else:
                        _cache.log_fetch(code, ktype, 0, "failed", "No data returned")
                
                results[ktype] = {"count": total_count, "status": "success", "gaps_filled": len(fetch_segments)}
            else:
                # force=True：忽略数据库，全量拉取
                if _broadcast_progress:
                    if is_long_period:
                        hint = "（全量拉取历史数据）"
                    elif is_minute:
                        hint = "（分钟数据量大，可能需要数分钟，请耐心等待）"
                    else:
                        hint = ""
                    _broadcast_progress({
                        "task_id": "fetch_single",
                        "progress": progress,
                        "current": idx,
                        "total": total_ktypes,
                        "detail": f"正在获取 {code} 的 {type_name} 数据（强制重新获取）{hint}...",
                        "status": "running"
                    })
                
                ok, df = client.get_history_kline(code, start=fetch_start, end=fetch_end, ktype=ktype)
                if ok and not df.empty:
                    count = _cache.save_kline(code, ktype, df)
                    _cache.log_fetch(code, ktype, count)
                    results[ktype] = {"count": count, "status": "success"}
                    if _broadcast_progress:
                        _broadcast_progress({
                            "task_id": "fetch_single",
                            "progress": progress,
                            "current": idx,
                            "total": total_ktypes,
                            "detail": f"{code} {type_name}: 已获取 {count} 条",
                            "status": "running"
                        })
                else:
                    _cache.log_fetch(code, ktype, 0, "failed", "No data returned")
                    results[ktype] = {"count": 0, "status": "failed"}

        # Broadcast completion
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "fetch_single",
                "progress": 100,
                "current": total_ktypes,
                "total": total_ktypes,
                "detail": f"{code} 数据获取完成",
                "status": "done"
            })

        return jsonify(api_success(results))
    except Exception as e:
        logger.error(f"Fetch stock error: {e}")
        _cache.log_fetch(code, "", 0, "error", str(e))
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "fetch_single",
                "progress": 0,
                "current": 0,
                "total": 0,
                "detail": f"获取 {code} 数据失败: {e}",
                "status": "error"
            })
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


@data_ops_bp.route('/api/fetch_all', methods=['POST'])
def fetch_all_stocks():
    """一键获取所有预设股票数据（增量更新：从数据库最后日期到当前）
    
    增量策略：
    - 检查每只股票在数据库中的最后日期
    - 只拉取 最后日期 → 当前 的缺失数据（不删除已有数据）
    - 长周期K线（周/月/季/年）始终全量拉取
    - 非分钟K线额外补充今日数据（request_history_kline 交易时段可能不含今日）
    
    支持参数:
      - kline_types: K线类型列表（可选，默认 KLINE_TYPE_PRIORITY）
      - start / end: 日期范围（可选，仅对无DB数据的股票生效）
      - skip_recent_hours: 跳过近N小时内已成功获取的 (code, ktype)（可选，默认0=不跳过）
      - force: 为 true 时忽略增量检查，全量重新获取（可选，默认 false）
    """
    if _task_status["fetch_all"]["running"]:
        return jsonify(api_error(ApiErrorCode.BUSINESS_ERROR, "Fetch task already running"))

    data = request.get_json() or {}
    # 使用优先级排序的K线类型列表
    kline_types = data.get('kline_types', KLINE_TYPE_PRIORITY)
    # Normalize: accept both frontend format ("day","1m") and backend format ("K_DAY","K_1M")
    kline_types = [KL_TYPE_MAP.get(t, t) for t in kline_types]
    # 按优先级排序，确保高优先级先获取
    sorted_types = sorted(kline_types, key=lambda x: KLINE_TYPE_PRIORITY.index(x) if x in KLINE_TYPE_PRIORITY else 999)
    start = data.get('start', (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d'))
    end = data.get('end', datetime.now().strftime('%Y-%m-%d'))
    skip_recent_hours = int(data.get('skip_recent_hours', 0))
    force = bool(data.get('force', False))

    def do_fetch():
        # Reset cancel event at the start of each run
        _cancel_event.clear()

        total_tasks = len(STOCK_CODES) * len(sorted_types)
        _task_status["fetch_all"] = {
            "running": True, "progress": 0, "total": total_tasks,
            "current": "", "errors": [], "skipped": 0
        }

        client = _futu_client_getter()
        completed = 0
        skipped = 0
        
        # Start progress
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "data_fetch",
                "progress": 0,
                "current": 0,
                "total": total_tasks,
                "skipped": 0,
                "detail": "开始获取数据（增量更新模式）...",
                "status": "running"
            })

        # 按K线类型优先级遍历（先获取所有股票的日线，再获取周线...）
        for ktype in sorted_types:
            type_name = {v: k for k, v in KL_TYPE_MAP.items()}.get(ktype, ktype)
            is_long_period = ktype in LONG_PERIOD_TYPES
            is_minute = ktype in ('K_1M', 'K_3M', 'K_5M', 'K_10M', 'K_15M', 'K_30M', 'K_60M', 'K_120M')
            
            for stock in STOCK_CODES:
                # Check cancel signal
                if _cancel_event.is_set():
                    logger.info("Fetch task cancelled by user")
                    _task_status["fetch_all"]["running"] = False
                    if _broadcast_progress:
                        _broadcast_progress({
                            "task_id": "data_fetch",
                            "progress": int((completed / total_tasks) * 100) if total_tasks else 0,
                            "current": completed,
                            "total": total_tasks,
                            "skipped": skipped,
                            "detail": "数据获取已取消",
                            "status": "cancelled"
                        })
                    return

                code = stock['code']
                completed += 1
                progress = int((completed / total_tasks) * 100)

                _task_status["fetch_all"]["current"] = f"{code} ({type_name})"
                _task_status["fetch_all"]["progress"] = completed

                # Skip if recently fetched and not forced
                if not force and _was_recently_fetched(code, ktype, skip_recent_hours):
                    skipped += 1
                    _task_status["fetch_all"]["skipped"] = skipped
                    logger.info(f"Skipped {code}/{ktype} (fetched within last {skip_recent_hours}h)")
                    if _broadcast_progress:
                        _broadcast_progress({
                            "task_id": "data_fetch",
                            "progress": progress,
                            "current": completed,
                            "total": total_tasks,
                            "skipped": skipped,
                            "detail": f"跳过 {code} 的 {type_name}（近期已获取）",
                            "status": "running"
                        })
                    continue

                try:
                    # ── 增量更新策略 ──
                    # 1. 长周期类型：全量拉取（数据量小，upsert自动去重）
                    # 2. 其他类型：检查DB最后日期，只拉取缺失数据
                    if is_long_period:
                        fetch_start = None
                        fetch_end = None
                        hint = "（全量历史）"
                    elif not force:
                        # 检查数据库中该股票/K线类型的最后日期
                        db_min, db_max = _cache.get_kline_date_range(code, ktype)
                        if db_max:
                            # DB有数据：从最后日期的下一天开始拉取
                            last_date = datetime.strptime(db_max, '%Y-%m-%d') if isinstance(db_max, str) else db_max
                            incremental_start = (last_date + timedelta(days=1)).strftime('%Y-%m-%d')
                            # 如果增量起始日期已经超过今天，跳过
                            today_str = datetime.now().strftime('%Y-%m-%d')
                            if incremental_start > today_str:
                                skipped += 1
                                _task_status["fetch_all"]["skipped"] = skipped
                                logger.info(f"Skipped {code}/{ktype}: DB up to {db_max}, no new data needed")
                                if _broadcast_progress:
                                    _broadcast_progress({
                                        "task_id": "data_fetch",
                                        "progress": progress,
                                        "current": completed,
                                        "total": total_tasks,
                                        "skipped": skipped,
                                        "detail": f"跳过 {code} 的 {type_name}（数据已最新到 {db_max}）",
                                        "status": "running"
                                    })
                                continue
                            fetch_start = incremental_start
                            fetch_end = end
                            hint = f"（增量：{incremental_start} 起）"
                        else:
                            # DB无数据：使用用户提供的完整日期范围
                            fetch_start = start
                            fetch_end = end
                            hint = "（首次拉取全量）"
                    else:
                        # force=True：全量拉取
                        fetch_start = None if is_long_period else start
                        fetch_end = None if is_long_period else end
                        hint = "（强制重新获取）"

                    # Update progress
                    if _broadcast_progress:
                        if is_minute:
                            hint += "（分钟数据量大，请耐心等待）"
                        _broadcast_progress({
                            "task_id": "data_fetch",
                            "progress": progress,
                            "current": completed,
                            "total": total_tasks,
                            "skipped": skipped,
                            "detail": f"正在获取 {code} 的 {type_name} 数据{hint}...",
                            "status": "running"
                        })

                    ok, df = client.get_history_kline(code, start=fetch_start, end=fetch_end, ktype=ktype)
                    
                    # Supplement: 交易时段 request_history_kline 可能不包含今日数据
                    if ok and not is_minute and not is_long_period:
                        try:
                            ok2, today_df = client.get_latest_bar(code, ktype=ktype)
                            if ok2 and not today_df.empty:
                                if df.empty:
                                    df = today_df
                                else:
                                    today_key = today_df.iloc[0].get('time_key', '')
                                    existing_keys = set(df['time_key'].astype(str)) if 'time_key' in df.columns else set()
                                    if str(today_key) not in existing_keys:
                                        df = pd.concat([df, today_df], ignore_index=True)
                                        logger.debug(f"[FetchAll] {code}/{ktype}: supplemented today's bar")
                        except Exception as supp_err:
                            logger.debug(f"[FetchAll] Today supplement failed for {code}/{ktype}: {supp_err}")
                    
                    if ok and not df.empty:
                        count = _cache.save_kline(code, ktype, df)
                        _cache.log_fetch(code, ktype, count)
                    else:
                        _cache.log_fetch(code, ktype, 0, "failed", "No data")
                except Exception as e:
                    _task_status["fetch_all"]["errors"].append(f"{code}/{ktype}: {str(e)}")
                    logger.error(f"Fetch {code}/{ktype} error: {e}")

        _task_status["fetch_all"]["running"] = False
        _task_status["fetch_all"]["progress"] = total_tasks
        
        # Complete progress
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "data_fetch",
                "progress": 100,
                "current": total_tasks,
                "total": total_tasks,
                "skipped": skipped,
                "detail": f"数据获取完成（跳过 {skipped} 项已最新）" if skipped else "数据获取完成",
                "status": "done"
            })

    thread = threading.Thread(target=do_fetch, daemon=True)
    thread.start()

    return jsonify(api_success({
        "message": "Fetch started",
        "total": len(STOCK_CODES),
        "kline_types": sorted_types
    }))


@data_ops_bp.route('/api/fetch_status')
def get_fetch_status():
    """获取数据获取任务状态"""
    return jsonify(api_success(_task_status["fetch_all"]))


@data_ops_bp.route('/api/fetch_cancel', methods=['POST'])
def cancel_fetch():
    """Cancel running fetch_all task"""
    if not _task_status["fetch_all"]["running"]:
        return jsonify(api_error(ApiErrorCode.BUSINESS_ERROR, "No fetch task running"))
    _cancel_event.set()
    return jsonify(api_success(None, "Cancel signal sent"))


@data_ops_bp.route('/api/data_coverage')
def get_data_coverage():
    """Get data coverage status for all stocks and K-line types
    
    可选参数:
      - code: 筛选单只股票代码（可选，不传则返回全部）
    
    返回:
      - data: 覆盖记录列表，每条包含 code, kline_type, last_fetch, record_count, status
      - total: 覆盖记录总数
    """
    code = request.args.get('code')  # Optional: filter by single stock
    try:
        # Get fetch log for recent fetches
        fetch_log = _cache.get_fetch_log(code=code, limit=200)

        # Build coverage map: keep the most recent entry per (code, kline_type)
        coverage = {}
        if not fetch_log.empty:
            for _, row in fetch_log.iterrows():
                key = f"{row['code']}_{row['kline_type']}"
                existing = coverage.get(key)
                if existing is None or row['fetch_time'] > existing['last_fetch']:
                    coverage[key] = {
                        'code': row['code'],
                        'kline_type': row['kline_type'],
                        'last_fetch': row['fetch_time'],
                        'record_count': row['record_count'],
                        'status': row['status'],
                    }

        return jsonify(api_success({
            "data": list(coverage.values()),
            "total": len(coverage)
        }))
    except Exception as e:
        logger.error(f"Data coverage error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ===== 一键回测 =====

@data_ops_bp.route('/api/backtest_all', methods=['POST'])
def backtest_all_stocks():
    """一键回测所有股票"""
    if _task_status["backtest_all"]["running"]:
        return jsonify(api_error(ApiErrorCode.BUSINESS_ERROR, "Backtest task already running"))

    data = request.get_json() or {}
    strategy = data.get('strategy', 'ma_cross')
    kline_type = data.get('kline_type', 'K_DAY')

    def do_backtest():
        from strategies.ma_strategy import MaCrossStrategy

        _task_status["backtest_all"] = {
            "running": True, "progress": 0, "total": len(STOCK_CODES),
            "current": "", "errors": []
        }

        strategy_cls = MaCrossStrategy
        strategy_params = data.get('params', {"short_window": 5, "long_window": 20})
        total_stocks = len(STOCK_CODES)

        # Start progress
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "backtest_all",
                "progress": 0,
                "current": 0,
                "total": total_stocks,
                "detail": "开始一键回测...",
                "status": "running"
            })

        for i, stock in enumerate(STOCK_CODES):
            code = stock['code']
            _task_status["backtest_all"]["current"] = code
            _task_status["backtest_all"]["progress"] = i
            progress = int(((i + 1) / total_stocks) * 100)

            # Update progress
            if _broadcast_progress:
                _broadcast_progress({
                    "task_id": "backtest_all",
                    "progress": progress,
                    "current": i + 1,
                    "total": total_stocks,
                    "detail": f"正在回测 {code}...",
                    "status": "running"
                })

            try:
                df = _cache.get_cached_kline(code, kline_type)
                if df.empty:
                    _task_status["backtest_all"]["errors"].append(f"{code}: No data")
                    continue

                # 运行回测
                engine = strategy_cls(**strategy_params)
                result = engine.run_backtest(df, BACKTEST_CONFIG)

                # 保存结果
                _cache.save_backtest_result(
                    strategy=strategy, code=code, kline_type=kline_type,
                    total_trades=result.get('total_trades', 0),
                    win_trades=result.get('win_trades', 0),
                    win_rate=result.get('win_rate', 0),
                    total_return=result.get('total_return', 0),
                    max_drawdown=result.get('max_drawdown', 0),
                    sharpe_ratio=result.get('sharpe_ratio', 0),
                    params=str(strategy_params)
                )

                # WebSocket 推送
                if _broadcast_backtest_result:
                    _broadcast_backtest_result(code, result)

            except Exception as e:
                _task_status["backtest_all"]["errors"].append(f"{code}: {str(e)}")
                logger.error(f"Backtest {code} error: {e}")

        _task_status["backtest_all"]["running"] = False
        _task_status["backtest_all"]["progress"] = len(STOCK_CODES)

        # Complete progress
        if _broadcast_progress:
            _broadcast_progress({
                "task_id": "backtest_all",
                "progress": 100,
                "current": total_stocks,
                "total": total_stocks,
                "detail": "一键回测完成",
                "status": "done"
            })

    thread = threading.Thread(target=do_backtest, daemon=True)
    thread.start()

    return jsonify(api_success({
        "message": "Backtest started",
        "total": len(STOCK_CODES),
        "strategy": strategy
    }))


@data_ops_bp.route('/api/backtest_status')
def get_backtest_status():
    """获取回测任务状态"""
    return jsonify(api_success(_task_status["backtest_all"]))


@data_ops_bp.route('/api/backtest_results')
def get_backtest_results():
    """获取回测结果"""
    code = request.args.get('code')
    strategy = request.args.get('strategy')
    try:
        df = _cache.get_backtest_results(strategy, code)
        records = df.to_dict('records') if not df.empty else []
        return jsonify(api_success(records))
    except Exception as e:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


@data_ops_bp.route('/api/kline_types')
def get_kline_types():
    """获取支持的K线类型列表"""
    return jsonify(api_success({
        "all_types": list(KL_TYPE_MAP.values()),
        "common_types": KLINE_TYPE_PRIORITY,
        "priority_types": KLINE_TYPE_PRIORITY,
        "type_map": KL_TYPE_MAP
    }))


@data_ops_bp.route('/api/search_stocks')
def search_stocks():
    """
    搜索股票 - 完全通过富途 API 搜索
    流程: 生成可能的代码 → 查询 get_market_snapshot → 过滤 → 市场优先级排序
    """
    keyword = request.args.get('q', '').strip()
    if not keyword:
        return jsonify(api_success([]))

    try:
        client = _futu_client_getter()
        if not client:
            return jsonify(api_error(ApiErrorCode.EXTERNAL_SERVICE_ERROR, "Futu client not available", []))

        ok, df = client.search_stock(keyword)
        if not ok or df.empty:
            return jsonify(api_success([]))

        results = []
        seen_codes = set()
        for _, row in df.iterrows():
            code = str(row.get('code', ''))
            name = str(row.get('name', ''))
            if code and code not in seen_codes:
                seen_codes.add(code)
                results.append({
                    'code': code,
                    'name': name,
                    'market': row.get('market', code.split('.')[0] if '.' in code else ''),
                    'last_price': float(row.get('last_price', 0)),
                    'source': 'futu'
                })

        # 市场优先级排序: SH > SZ > HK > US
        market_priority = {'SH': 0, 'SZ': 1, 'HK': 2, 'US': 3}
        results.sort(key=lambda x: market_priority.get(x.get('market', ''), 99))

        return jsonify(api_success(results[:20]))

    except ImportError:
        logger.warning("futu module not installed, search unavailable")
        return jsonify(api_error(ApiErrorCode.EXTERNAL_SERVICE_ERROR, "futu module not installed", []))
    except Exception as e:
        logger.error(f"Search error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e), []))


# ===== 股票数据统计 =====

@data_ops_bp.route('/api/data_stats/<code>')
def get_data_stats(code):
    """
    获取股票数据统计信息
    返回各K线类型的数据条数、最新/最早日期等
    """
    try:
        stats = _cache.get_stock_data_stats(code)
        return jsonify(api_success(stats))
    except Exception as e:
        logger.error(f"Get data stats error for {code}: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ===== 删除股票 =====

@data_ops_bp.route('/api/stocks/<code>', methods=['DELETE'])
def delete_stock(code):
    """
    删除股票及其所有相关数据
    1. 调用 _cache.delete_stock_cascade 删除数据库数据
    2. 从 stocks.json 配置中移除
    """
    try:
        # 1. 删除数据库中的所有相关数据
        deleted = _cache.delete_stock_cascade(code)
        
        # 2. 从 stocks.json 配置中移除
        try:
            stocks = load_stocks()
            # 根据 code 查找对应的 stock name
            stock_name = None
            for name, info in stocks.items():
                if info.get('code') == code:
                    stock_name = name
                    break
            
            if stock_name:
                del stocks[stock_name]
                save_stocks(stocks)
                logger.info(f"Removed {stock_name} ({code}) from stocks.json")
        except Exception as config_err:
            logger.warning(f"Failed to remove {code} from stocks.json: {config_err}")
            # 不影响数据库删除的成功
        
        return jsonify(api_success({
            "message": f"股票 {code} 及其所有数据已删除",
            "deleted": deleted
        }))
    except Exception as e:
        logger.error(f"Delete stock error for {code}: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ===== 市场快照（实时行情） =====

@data_ops_bp.route('/api/market_snapshot', methods=['GET', 'POST'])
def market_snapshot():
    """
    获取股票实时行情快照
    
    GET: ?codes=SH.601138,SZ.002594
    POST: { "codes": ["SH.601138", "SZ.002594"] }
    
    返回每只股票的: 最新价, 涨跌幅, 涨跌额, 成交量, 成交额, 开盘价, 昨收价, 最高, 最低
    
    限制: 最多400只股票/次, 60次/30秒
    """
    try:
        codes = []
        if request.method == 'POST':
            body = request.get_json() or {}
            codes = body.get('codes', [])
        else:
            codes_str = request.args.get('codes', '')
            if codes_str:
                codes = [c.strip() for c in codes_str.split(',') if c.strip()]
        
        if not codes:
            return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "No stock codes provided"))
        
        # Futu API 限制: 最多400只/次
        codes = codes[:400]
        
        client = _futu_client_getter()
        ok, df = client.get_market_snapshot(codes)
        
        if not ok or df.empty:
            return jsonify(api_error(ApiErrorCode.EXTERNAL_SERVICE_ERROR, "Failed to get market snapshot", []))
        
        results = []
        for _, row in df.iterrows():
            code = str(row.get('code', ''))
            name = str(row.get('name', ''))
            last_price = float(row.get('last_price', 0))
            prev_close = float(row.get('last_close', row.get('prev_close_price', 0)))
            open_price = float(row.get('open_price', row.get('open', 0)))
            high_price = float(row.get('high_price', row.get('high', 0)))
            low_price = float(row.get('low_price', row.get('low', 0)))
            volume = float(row.get('volume', 0))
            turnover = float(row.get('turnover', 0))
            
            change = last_price - prev_close if prev_close > 0 else 0
            change_percent = (change / prev_close * 100) if prev_close > 0 else 0
            
            results.append({
                'code': code,
                'name': name,
                'price': last_price,
                'open': open_price,
                'high': high_price,
                'low': low_price,
                'prevClose': prev_close,
                'change': round(change, 4),
                'changePercent': round(change_percent, 2),
                'volume': volume,
                'turnover': turnover,
            })
        
        return jsonify(api_success(results))
    
    except Exception as e:
        logger.error(f"Market snapshot error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e), []))
