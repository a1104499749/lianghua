"""
交易记录 API 模块

提供真实交易记录的查询、统计和可视化接口。
"""

import logging
from flask import Blueprint, request, jsonify

logger = logging.getLogger(__name__)
trade_records_bp = Blueprint('trade_records', __name__)

# 延迟导入以避免循环引用
_data_cache = None


def set_trade_cache(cache):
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


@trade_records_bp.route('/api/trades', methods=['GET'])
def get_trades():
    """获取交易记录列表

    Query参数:
        code: 股票代码 (可选)
        start_date: 开始日期 YYYYMMDD (可选)
        end_date: 结束日期 YYYYMMDD (可选)
        limit: 返回记录数限制，默认1000

    Returns:
        JSON: {
            "success": true,
            "data": {
                "trades": [...],
                "total": 100
            }
        }
    """
    try:
        code = request.args.get('code')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        limit = request.args.get('limit', 1000, type=int)

        cache = _get_cache()
        trades = cache.get_trade_records(
            code=code,
            start_date=start_date,
            end_date=end_date,
            limit=limit
        )

        return jsonify({
            "success": True,
            "data": {
                "trades": trades,
                "total": len(trades),
                "filters": {
                    "code": code,
                    "start_date": start_date,
                    "end_date": end_date,
                }
            }
        })

    except Exception as e:
        logger.error(f"获取交易记录失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@trade_records_bp.route('/api/trades/summary', methods=['GET'])
def get_trade_summary():
    """获取交易记录摘要统计

    Returns:
        JSON: {
            "success": true,
            "data": {
                "total_count": 500,
                "by_type": [...],
                "by_stock": [...],
                "date_range": {...}
            }
        }
    """
    try:
        cache = _get_cache()
        summary = cache.get_trade_summary()

        return jsonify({
            "success": True,
            "data": summary
        })

    except Exception as e:
        logger.error(f"获取交易摘要失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@trade_records_bp.route('/api/trades/stock/<code>', methods=['GET'])
def get_stock_trades(code):
    """获取指定股票的交易记录

    Path参数:
        code: 股票代码

    Query参数:
        limit: 返回记录数限制，默认100

    Returns:
        JSON: {
            "success": true,
            "data": {
                "code": "601138",
                "trades": [...],
                "stats": {
                    "buy_count": 10,
                    "sell_count": 8,
                    "total_buy_amount": 100000,
                    "total_sell_amount": 90000,
                    "avg_buy_price": 25.5,
                    "avg_sell_price": 26.2
                }
            }
        }
    """
    try:
        limit = request.args.get('limit', 100, type=int)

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

        return jsonify({
            "success": True,
            "data": {
                "code": code,
                "trades": trades,
                "stats": stats,
            }
        })

    except Exception as e:
        logger.error(f"获取股票交易记录失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@trade_records_bp.route('/api/trades/holdings', methods=['GET'])
def get_holdings():
    """获取持仓记录

    Query参数:
        snapshot_date: 快照日期 YYYYMMDD (可选，默认最新)

    Returns:
        JSON: {
            "success": true,
            "data": {
                "holdings": [...],
                "total_value": 1000000
            }
        }
    """
    try:
        snapshot_date = request.args.get('snapshot_date')

        cache = _get_cache()
        holdings = cache.get_holding_records(snapshot_date=snapshot_date)

        total_value = sum(h.get('market_value', 0) for h in holdings)

        return jsonify({
            "success": True,
            "data": {
                "holdings": holdings,
                "total_value": total_value,
                "count": len(holdings),
            }
        })

    except Exception as e:
        logger.error(f"获取持仓记录失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@trade_records_bp.route('/api/trades/kline_markers/<code>', methods=['GET'])
def get_kline_markers(code):
    """获取K线图上的交易标记数据

    将交易记录转换为K线图可用的标记格式。

    Path参数:
        code: 股票代码

    Returns:
        JSON: {
            "success": true,
            "data": {
                "markers": [
                    {
                        "time": "2024-01-15",
                        "position": "aboveBar",
                        "color": "#ff4444",
                        "shape": "arrowDown",
                        "text": "卖出 200股 @25.50"
                    },
                    ...
                ]
            }
        }
    """
    try:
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
            name = trade.get('name', '')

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

        return jsonify({
            "success": True,
            "data": {
                "code": code,
                "markers": markers,
                "total": len(markers),
            }
        })

    except Exception as e:
        logger.error(f"获取K线标记数据失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@trade_records_bp.route('/api/trades/sync', methods=['POST'])
def sync_trades():
    """从JSON文件同步交易记录到SQLite

    Returns:
        JSON: {
            "success": true,
            "data": {
                "transactions_synced": 500,
                "holdings_synced": 10
            }
        }
    """
    try:
        import json
        from pathlib import Path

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

        return jsonify({
            "success": True,
            "data": result,
            "message": f"同步完成: 交易记录 {result['transactions_synced']} 条, 持仓记录 {result['holdings_synced']} 条"
        })

    except Exception as e:
        logger.error(f"同步交易记录失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
