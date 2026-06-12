"""
数据操作 API 蓝图
- 一键获取所有股票数据
- 一键回测
- 单股票数据获取
- 股票数据统计
- 删除股票
"""
import logging
import threading
from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify
from config import STOCK_CODES, BACKTEST_CONFIG, COMMON_KLINE_TYPES, KL_TYPE_MAP, KLINE_TYPE_PRIORITY, load_stocks, save_stocks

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
        return jsonify({"code": -1, "error": "Missing code"})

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
                    return jsonify({
                        "code": -1,
                        "error": f"Futu API 额度不足（剩余 {remaining}，需要 {len(kline_types)}）",
                        "quota": {"used": quota_used, "total": quota_total, "remaining": remaining}
                    }), 400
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
            if not force:
                gaps = _cache.find_data_gaps(code, ktype, start, end)
                db_min, db_max = _cache.get_kline_date_range(code, ktype)
                logger.debug(f"[SmartFetch] {code}/{ktype}: request={start}~{end}, db={db_min}~{db_max}, gaps={gaps}")
                if not gaps:
                    # 数据库已覆盖整个时间范围
                    results[ktype] = {"count": 0, "status": "skipped", "reason": "data_exists"}
                    logger.info(f"Skipped {code}/{ktype} (data already exists in DB)")
                    continue
                
                # 只拉取缺失的时间范围
                total_count = 0
                for gap_idx, (gap_start, gap_end) in enumerate(gaps, start=1):
                    if _broadcast_progress:
                        hint = "（分钟数据量大，请耐心等待）" if is_minute else ""
                        _broadcast_progress({
                            "task_id": "fetch_single",
                            "progress": progress,
                            "current": idx,
                            "total": total_ktypes,
                            "detail": f"正在获取 {code} 的 {type_name} 数据（{gap_start} 至 {gap_end}，第{gap_idx}/{len(gaps)}段）{hint}...",
                            "status": "running"
                        })
                    
                    ok, df = client.get_history_kline(code, start=gap_start, end=gap_end, ktype=ktype)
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
                
                results[ktype] = {"count": total_count, "status": "success", "gaps_filled": len(gaps)}
            else:
                # force=True：忽略数据库，全量拉取
                if _broadcast_progress:
                    hint = "（分钟数据量大，可能需要数分钟，请耐心等待）" if is_minute else ""
                    _broadcast_progress({
                        "task_id": "fetch_single",
                        "progress": progress,
                        "current": idx,
                        "total": total_ktypes,
                        "detail": f"正在获取 {code} 的 {type_name} 数据（强制重新获取）{hint}...",
                        "status": "running"
                    })
                
                ok, df = client.get_history_kline(code, start=start, end=end, ktype=ktype)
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

        return jsonify({"code": 0, "data": results})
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
        return jsonify({"code": -1, "error": str(e)})


@data_ops_bp.route('/api/fetch_all', methods=['POST'])
def fetch_all_stocks():
    """一键获取所有预设股票数据（按优先级：日线→月线→年线→分钟从大到小）
    支持参数:
      - kline_types: K线类型列表（可选，默认 KLINE_TYPE_PRIORITY）
      - start / end: 日期范围（可选）
      - skip_recent_hours: 跳过近N小时内已成功获取的 (code, ktype)（可选，默认0=不跳过）
      - force: 为 true 时忽略 skip_recent_hours 缓存检查，强制重新获取（可选，默认 false）
    """
    if _task_status["fetch_all"]["running"]:
        return jsonify({"code": -1, "error": "Fetch task already running"})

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
                "detail": "开始获取数据（按优先级：日线→周期→分钟）...",
                "status": "running"
            })

        # 按K线类型优先级遍历（先获取所有股票的日线，再获取周线...）
        for ktype in sorted_types:
            type_name = {v: k for k, v in KL_TYPE_MAP.items()}.get(ktype, ktype)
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

                # Minute-level types produce large datasets
                is_minute = ktype in ('K_1M', 'K_3M', 'K_5M', 'K_10M', 'K_15M', 'K_30M', 'K_60M', 'K_120M')

                # Update progress
                if _broadcast_progress:
                    hint = "（分钟数据量大，请耐心等待）" if is_minute else ""
                    _broadcast_progress({
                        "task_id": "data_fetch",
                        "progress": progress,
                        "current": completed,
                        "total": total_tasks,
                        "skipped": skipped,
                        "detail": f"正在获取 {code} 的 {type_name} 数据{hint}...",
                        "status": "running"
                    })

                try:
                    ok, df = client.get_history_kline(code, start=start, end=end, ktype=ktype)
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
                "detail": f"数据获取完成（跳过 {skipped} 项近期已获取）" if skipped else "数据获取完成",
                "status": "done"
            })

    thread = threading.Thread(target=do_fetch, daemon=True)
    thread.start()

    return jsonify({
        "code": 0,
        "message": "Fetch started",
        "total": len(STOCK_CODES),
        "kline_types": sorted_types
    })


@data_ops_bp.route('/api/fetch_status')
def get_fetch_status():
    """获取数据获取任务状态"""
    return jsonify({"code": 0, "data": _task_status["fetch_all"]})


@data_ops_bp.route('/api/fetch_cancel', methods=['POST'])
def cancel_fetch():
    """Cancel running fetch_all task"""
    if not _task_status["fetch_all"]["running"]:
        return jsonify({"code": -1, "error": "No fetch task running"})
    _cancel_event.set()
    return jsonify({"code": 0, "message": "Cancel signal sent"})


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

        return jsonify({
            "code": 0,
            "data": list(coverage.values()),
            "total": len(coverage)
        })
    except Exception as e:
        logger.error(f"Data coverage error: {e}")
        return jsonify({"code": -1, "error": str(e)})


# ===== 一键回测 =====

@data_ops_bp.route('/api/backtest_all', methods=['POST'])
def backtest_all_stocks():
    """一键回测所有股票"""
    if _task_status["backtest_all"]["running"]:
        return jsonify({"code": -1, "error": "Backtest task already running"})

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

    return jsonify({
        "code": 0,
        "message": "Backtest started",
        "total": len(STOCK_CODES),
        "strategy": strategy
    })


@data_ops_bp.route('/api/backtest_status')
def get_backtest_status():
    """获取回测任务状态"""
    return jsonify({"code": 0, "data": _task_status["backtest_all"]})


@data_ops_bp.route('/api/backtest_results')
def get_backtest_results():
    """获取回测结果"""
    code = request.args.get('code')
    strategy = request.args.get('strategy')
    try:
        df = _cache.get_backtest_results(strategy, code)
        records = df.to_dict('records') if not df.empty else []
        return jsonify({"code": 0, "data": records})
    except Exception as e:
        return jsonify({"code": -1, "error": str(e)})


@data_ops_bp.route('/api/kline_types')
def get_kline_types():
    """获取支持的K线类型列表"""
    return jsonify({
        "code": 0,
        "data": {
            "all_types": list(KL_TYPE_MAP.values()),
            "common_types": KLINE_TYPE_PRIORITY,
            "priority_types": KLINE_TYPE_PRIORITY,
            "type_map": KL_TYPE_MAP
        }
    })


@data_ops_bp.route('/api/search_stocks')
def search_stocks():
    """
    搜索股票 - 完全通过富途 API 搜索
    流程: 生成可能的代码 → 查询 get_market_snapshot → 过滤 → 市场优先级排序
    """
    keyword = request.args.get('q', '').strip()
    if not keyword:
        return jsonify({"code": 0, "data": []})

    try:
        client = _futu_client_getter()
        if not client:
            return jsonify({"code": -1, "error": "Futu client not available", "data": []})

        ok, df = client.search_stock(keyword)
        if not ok or df.empty:
            return jsonify({"code": 0, "data": []})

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

        return jsonify({"code": 0, "data": results[:20]})

    except ImportError:
        logger.warning("futu module not installed, search unavailable")
        return jsonify({"code": -1, "error": "futu module not installed", "data": []})
    except Exception as e:
        logger.error(f"Search error: {e}")
        return jsonify({"code": -1, "error": str(e), "data": []})


# ===== 股票数据统计 =====

@data_ops_bp.route('/api/data_stats/<code>')
def get_data_stats(code):
    """
    获取股票数据统计信息
    返回各K线类型的数据条数、最新/最早日期等
    """
    try:
        stats = _cache.get_stock_data_stats(code)
        return jsonify({"code": 0, "data": stats})
    except Exception as e:
        logger.error(f"Get data stats error for {code}: {e}")
        return jsonify({"code": -1, "error": str(e)})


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
        
        return jsonify({
            "code": 0,
            "message": f"股票 {code} 及其所有数据已删除",
            "deleted": deleted
        })
    except Exception as e:
        logger.error(f"Delete stock error for {code}: {e}")
        return jsonify({"code": -1, "error": str(e)})
