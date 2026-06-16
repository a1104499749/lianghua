"""
交易记录 API（FastAPI 版）

提供真实交易记录的查询、统计和可视化接口。

统一响应格式: {code, data, message}
"""

import json
import logging
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Query

from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

logger = logging.getLogger(__name__)

router = APIRouter(tags=["trade_records"])

# 延迟导入以避免循环引用
_data_cache = None


def set_trade_cache(cache):
    """设置数据缓存依赖 (由 main.py lifespan 调用)"""
    global _data_cache
    _data_cache = cache


def _get_cache():
    """获取数据缓存实例"""
    if _data_cache is None:
        from core.data_cache import DataCache
        from config import DB_PATH
        return DataCache(DB_PATH)
    return _data_cache


# ============================================================
# /api/trades
# ============================================================

@router.get("/trades", summary="获取交易记录列表")
@handle_api_exceptions
async def get_trades(
    code: Optional[str] = Query(None, description="股票代码"),
    start_date: Optional[str] = Query(None, description="开始日期 YYYYMMDD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYYMMDD"),
    limit: int = Query(1000, ge=1, le=10000, description="返回记录数限制"),
):
    """获取交易记录列表"""
    cache = _get_cache()
    trades = cache.get_trade_records(
        code=code,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )
    return api_success({
        "trades": trades,
        "total": len(trades),
        "filters": {
            "code": code,
            "start_date": start_date,
            "end_date": end_date,
        },
    })


# ============================================================
# /api/trades/summary
# ============================================================

@router.get("/trades/summary", summary="获取交易记录摘要统计")
@handle_api_exceptions
async def get_trade_summary():
    """获取交易记录摘要统计"""
    cache = _get_cache()
    summary = cache.get_trade_summary()
    return api_success(summary)


# ============================================================
# /api/trades/stock/{code}
# ============================================================

@router.get("/trades/stock/{code}", summary="获取指定股票的交易记录")
@handle_api_exceptions
async def get_stock_trades(
    code: str,
    limit: int = Query(100, ge=1, le=10000),
):
    """获取指定股票的交易记录"""
    cache = _get_cache()
    trades = cache.get_trade_records(code=code, limit=limit)

    # 计算统计信息
    buy_trades = [t for t in trades if '买' in str(t.get('business_type', ''))]
    sell_trades = [t for t in trades if '卖' in str(t.get('business_type', ''))]

    total_buy_amount = sum(t.get('amount', 0) for t in buy_trades)
    total_sell_amount = sum(t.get('amount', 0) for t in sell_trades)
    total_buy_qty = sum(abs(t.get('quantity', 0)) for t in buy_trades)
    total_sell_qty = sum(abs(t.get('quantity', 0)) for t in sell_trades)

    stats = {
        "buy_count": len(buy_trades),
        "sell_count": len(sell_trades),
        "total_buy_amount": total_buy_amount,
        "total_sell_amount": total_sell_amount,
        "total_buy_quantity": total_buy_qty,
        "total_sell_quantity": total_sell_qty,
        "avg_buy_price": total_buy_amount / total_buy_qty if total_buy_qty > 0 else 0,
        "avg_sell_price": total_sell_amount / total_sell_qty if total_sell_qty > 0 else 0,
        "net_amount": total_sell_amount - total_buy_amount,
    }

    return api_success({
        "code": code,
        "trades": trades,
        "stats": stats,
    })


# ============================================================
# /api/trades/holdings
# ============================================================

@router.get("/trades/holdings", summary="获取持仓记录")
@handle_api_exceptions
async def get_holdings(
    snapshot_date: Optional[str] = Query(None, description="快照日期 YYYYMMDD (可选，默认最新)"),
):
    """获取持仓记录"""
    cache = _get_cache()
    holdings = cache.get_holding_records(snapshot_date=snapshot_date)
    total_value = sum(h.get('market_value', 0) for h in holdings)

    return api_success({
        "holdings": holdings,
        "total_value": total_value,
        "count": len(holdings),
    })


# ============================================================
# /api/trades/kline_markers/{code}
# ============================================================

@router.get("/trades/kline_markers/{code}", summary="获取K线图上的交易标记数据")
@handle_api_exceptions
async def get_kline_markers(code: str):
    """获取K线图上的交易标记数据 (转换为 TradingView markers 格式)"""
    cache = _get_cache()
    trades = cache.get_trade_records(code=code, limit=500)

    markers = []
    for trade in trades:
        settle_date = trade.get('settle_date', '')
        if not settle_date or len(settle_date) != 8:
            continue

        # 转换日期格式 YYYYMMDD -> YYYY-MM-DD
        formatted_date = f"{settle_date[:4]}-{settle_date[4:6]}-{settle_date[6:8]}"

        business_type = str(trade.get('business_type', ''))
        price = trade.get('price', 0)
        quantity = trade.get('quantity', 0)

        # 判断买入还是卖出
        is_buy = '买' in business_type and '卖' not in business_type
        is_sell = '卖' in business_type

        if is_buy:
            markers.append({
                "time": formatted_date,
                "position": "belowBar",
                "color": "#ef4444",  # 红色买入
                "shape": "arrowUp",
                "text": f"买 {abs(quantity):.0f}股 @{price:.2f}",
                "type": "buy",
                "price": price,
                "quantity": abs(quantity),
            })
        elif is_sell:
            markers.append({
                "time": formatted_date,
                "position": "aboveBar",
                "color": "#22c55e",  # 绿色卖出
                "shape": "arrowDown",
                "text": f"卖 {abs(quantity):.0f}股 @{price:.2f}",
                "type": "sell",
                "price": price,
                "quantity": abs(quantity),
            })

    return api_success({
        "code": code,
        "markers": markers,
        "total": len(markers),
    })


# ============================================================
# /api/trades/sync
# ============================================================

@router.post("/trades/sync", summary="从JSON文件同步交易记录到SQLite")
@handle_api_exceptions
async def sync_trades():
    """从JSON文件同步交易记录到SQLite"""
    # 数据文件路径
    data_dir = Path(__file__).parent.parent.parent / "data" / "BalanceStatement"
    balance_file = data_dir / "03001204327438_SecuritiesBalanceStatement.json"
    proof_file = data_dir / "03001204327438_ProofOfStake.json"

    cache = _get_cache()
    result = {"transactions_synced": 0, "holdings_synced": 0}

    # 同步交易记录
    if balance_file.exists():
        with open(balance_file, 'r', encoding='utf-8') as f:
            transactions = json.load(f)
        if transactions:
            count = cache.save_trade_records(transactions)
            result["transactions_synced"] = count
            logger.info(f"同步交易记录: {count} 条")

    # 同步持仓记录
    if proof_file.exists():
        with open(proof_file, 'r', encoding='utf-8') as f:
            holdings = json.load(f)
        if holdings:
            count = cache.save_holding_records(holdings)
            result["holdings_synced"] = count
            logger.info(f"同步持仓记录: {count} 条")

    return api_success(
        result,
        f"同步完成: 交易记录 {result['transactions_synced']} 条, 持仓记录 {result['holdings_synced']} 条",
    )
