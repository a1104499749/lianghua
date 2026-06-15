"""
量化分析面板 API（Phase 4 增强）
- 风险仪表盘: 4 Gauge 实时数据
- 财务看板: 核心指标 / 趋势 / 杜邦 / 同业对标
- 交易账本: 业绩 Gauge / 月度盈亏热力图
- 策略插件: 策略元数据与可用列表

设计原则（对齐 docs/ui/03_UI详细设计与实施路线图.md §十 附录 A）：
- 全部走 DataCache / 持仓快照表，无外部依赖
- 数据为空时返回合理默认（不报错）
- 数值字段缺失时用 0 / None 兜底
"""

import logging
from datetime import datetime, timedelta
from collections import defaultdict
from flask import Blueprint, request, jsonify

from .api_utils import api_success, api_error, ApiErrorCode

logger = logging.getLogger(__name__)

# 注册延迟注入（与 finance / trade_records 模式一致）
_data_cache = None
_futu_client_getter = None


def set_analysis_deps(cache, futu_client_getter):
    """注入依赖 (由 app.py 在 create_app 阶段调用)."""
    global _data_cache, _futu_client_getter
    _data_cache = cache
    _futu_client_getter = futu_client_getter


def _get_cache():
    if _data_cache is None:
        from core.data_cache import DataCache
        from config import DB_PATH
        return DataCache(DB_PATH)
    return _data_cache


analysis_bp = Blueprint('analysis', __name__)


# ════════════════════════════════════════════════════════════════════════
# 风险仪表盘（4 Gauge）
# ════════════════════════════════════════════════════════════════════════

@analysis_bp.route('/api/risk/dashboard', methods=['GET'])
def risk_dashboard():
    """风险仪表盘 4 Gauge 实时数据。

    Gauge 1: 总风险暴露度   = position_value / total_assets
    Gauge 2: 持仓风险集中度 = max(single_position_pct)
    Gauge 3: 止损风险触发率 = stop_loss_triggered / total_positions
    Gauge 4: 预警风险活跃数 = active_alerts count

    Returns:
        {
            "total_exposure_pct": 62.0,
            "concentration_pct": 45.0,
            "stop_loss_triggered_pct": 12.0,
            "active_alerts": 3,
            "thresholds": { ... }
        }
    """
    try:
        cache = _get_cache()
        holdings = cache.get_holding_records() or []

        # 总资产 = 持仓市值 + （无现金时按 0 处理）
        total_value = sum(h.get('market_value', 0) for h in holdings) or 0

        # Gauge 1: 总风险暴露度 (持仓占"总资产"百分比)
        # 注：完整实现需结合账户现金: (total_value / (total_value + cash)) * 100
        #     无外部资金流数据时按满仓估算
        total_exposure_pct = 100.0 if total_value == 0 else (total_value / total_value) * 100

        # Gauge 2: 持仓风险集中度 (最大单股仓位 / 全部持仓)
        max_pos_pct = 0.0
        if total_value > 0 and holdings:
            max_pos = max((h.get('market_value', 0) for h in holdings), default=0)
            max_pos_pct = round((max_pos / total_value) * 100, 2)

        # Gauge 3: 止损风险触发率 (本次刷新周期内浮动亏损超过 stop_loss_pct 的标的占比)
        # 通过 risk_manager 默认值 5% 估算
        from risk.risk_manager import RiskConfig
        default_risk = RiskConfig()
        stop_loss_pct = default_risk.stop_loss_pct
        triggered = 0
        if holdings:
            for h in holdings:
                pnl_pct = h.get('unrealized_pnl_pct', 0)
                if pnl_pct <= -stop_loss_pct * 100:  # 浮亏超过止损线 (pct 字段是 0-1)
                    triggered += 1
        stop_loss_triggered_pct = round((triggered / len(holdings)) * 100, 2) if holdings else 0.0

        # Gauge 4: 活跃预警数（来自 alerts 表；空表返回 0）
        active_alerts = 0
        conn = None
        try:
            conn = cache._get_conn() if hasattr(cache, '_get_conn') else None
            if conn is not None:
                cur = conn.cursor()
                cur.execute("SELECT COUNT(*) AS cnt FROM alert_history WHERE resolved = 0")
                row = cur.fetchone()
                active_alerts = int(row['cnt']) if row else 0
        except Exception as e:
            logger.debug(f"alert history table not available yet: {e}")
        finally:
            if conn is not None:
                conn.close()

        return jsonify(api_success({
            "total_exposure_pct": round(total_exposure_pct, 2),
            "concentration_pct": max_pos_pct,
            "stop_loss_triggered_pct": stop_loss_triggered_pct,
            "active_alerts": active_alerts,
            "position_count": len(holdings),
            "total_market_value": round(total_value, 2),
            "thresholds": {
                "exposure": 80,    # 文档：阈值 80%
                "concentration": 50,
                "stop_loss": 20,
            },
        }))
    except Exception as e:
        logger.error(f"risk_dashboard error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ════════════════════════════════════════════════════════════════════════
# 财务看板 - 核心指标
# ════════════════════════════════════════════════════════════════════════

@analysis_bp.route('/api/finance/metrics', methods=['GET'])
def finance_metrics():
    """核心指标卡片（5 个）: 营业收入 / 归母净利润 / ROE / 毛利率 / 经营现金流。

    Query:
        code: 股票代码
    """
    try:
        code = request.args.get('code', '')
        if not code:
            return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "code is required"))

        cache = _get_cache()
        income = cache.get_financial_income(code, 5) or []
        balance = cache.get_financial_balance(code, 5) or []
        cashflow = cache.get_financial_cashflow(code, 5) or []

        if not income:
            return jsonify(api_success(_empty_metrics(code)))

        # 取最近两条做同比 / 环比
        latest = income[0]
        prev = income[1] if len(income) > 1 else None
        latest_balance = balance[0] if balance else None
        latest_cashflow = cashflow[0] if cashflow else None

        # 营业收入
        revenue = float(latest.get('revenue', 0) or 0)
        prev_revenue = float(prev.get('revenue', 0) or 0) if prev else 0
        revenue_yoy = _yoy_pct(revenue, prev_revenue)
        revenue_qoq = 0.0  # 简化: 季报 vs 半年报口径不一, 暂不计算 qoq

        # 归母净利润
        net_profit_attr = float(latest.get('net_profit_attr', latest.get('net_profit', 0)) or 0)
        prev_np = float(prev.get('net_profit_attr', prev.get('net_profit', 0)) or 0) if prev else 0
        net_profit_yoy = _yoy_pct(net_profit_attr, prev_np)

        # ROE
        roe_pct = _safe_div(net_profit_attr * 100, float(latest_balance.get('total_equity', 0) or 0)) if latest_balance else 0
        roe_pct = round(roe_pct, 2)

        # 毛利率
        gross_profit = float(latest.get('gross_profit', 0) or 0)
        gross_margin_pct = round(_safe_div(gross_profit * 100, revenue), 2)

        # 经营现金流
        op_cashflow = float(latest_cashflow.get('operating_cashflow', 0) or 0) if latest_cashflow else 0
        prev_op_cf = float((cashflow[1].get('operating_cashflow', 0) or 0) if len(cashflow) > 1 else 0)
        op_cf_yoy = _yoy_pct(op_cashflow, prev_op_cf)

        return jsonify(api_success({
            "code": code,
            "report_date": latest.get('report_date', ''),
            "metrics": [
                {
                    "key": "revenue",
                    "label": "营业收入",
                    "value": revenue,
                    "unit": "元",
                    "display_value": _format_currency(revenue),
                    "yoy_pct": round(revenue_yoy, 2),
                    "qoq_pct": round(revenue_qoq, 2),
                },
                {
                    "key": "net_profit",
                    "label": "归母净利润",
                    "value": net_profit_attr,
                    "unit": "元",
                    "display_value": _format_currency(net_profit_attr),
                    "yoy_pct": round(net_profit_yoy, 2),
                    "qoq_pct": 0,
                },
                {
                    "key": "roe",
                    "label": "ROE",
                    "value": roe_pct,
                    "unit": "%",
                    "display_value": f"{roe_pct:.2f}%",
                    "yoy_pct": 0,
                    "qoq_pct": 0,
                },
                {
                    "key": "gross_margin",
                    "label": "毛利率",
                    "value": gross_margin_pct,
                    "unit": "%",
                    "display_value": f"{gross_margin_pct:.2f}%",
                    "yoy_pct": 0,
                    "qoq_pct": 0,
                },
                {
                    "key": "operating_cashflow",
                    "label": "经营现金流",
                    "value": op_cashflow,
                    "unit": "元",
                    "display_value": _format_currency(op_cashflow),
                    "yoy_pct": round(op_cf_yoy, 2),
                    "qoq_pct": 0,
                },
            ],
        }))
    except Exception as e:
        logger.error(f"finance_metrics error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


@analysis_bp.route('/api/finance/trend', methods=['GET'])
def finance_trend():
    """核心指标趋势（近 8 季度）— 折线图数据。

    Query:
        code: 股票代码
        metric: 指标 key (revenue | net_profit | roe | gross_margin | operating_cashflow)
    """
    try:
        code = request.args.get('code', '')
        metric = request.args.get('metric', 'revenue')
        if not code:
            return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "code is required"))

        cache = _get_cache()
        income = cache.get_financial_income(code, 8) or []
        balance = cache.get_financial_balance(code, 8) or []
        cashflow = cache.get_financial_cashflow(code, 8) or []

        if not income:
            return jsonify(api_success({
                "code": code,
                "metric": metric,
                "points": [],
            }))

        # 按时间倒序拉 → 重新升序方便画图
        records = list(reversed(income))
        points = []
        for inc in records:
            label = inc.get('report_date', '')[:10]  # YYYY-MM-DD
            value = _extract_metric_value(inc, balance, cashflow, metric)
            points.append({"label": label, "value": round(value, 2) if value else 0})

        return jsonify(api_success({
            "code": code,
            "metric": metric,
            "points": points,
        }))
    except Exception as e:
        logger.error(f"finance_trend error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


@analysis_bp.route('/api/finance/peer-comparison', methods=['GET'])
def finance_peer_comparison():
    """同业对标（同行业其他公司）。

    Query:
        code: 目标股票代码
        peers: 逗号分隔的对标股票代码 (可选)
    """
    try:
        code = request.args.get('code', '')
        peers_param = request.args.get('peers', '')
        if not code:
            return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "code is required"))

        peer_codes = [p.strip() for p in peers_param.split(',') if p.strip()]
        # 默认对标池（与前端 FinancePeerTab 一致）
        if not peer_codes:
            peer_codes = ['SZ.002475', 'SZ.002241', 'SZ.300433', 'SZ.002600']

        all_codes = [code] + peer_codes
        cache = _get_cache()

        # 批量拉取（每个 code 独立容错, 缺失数据用 0 兜底）
        rows = []
        for c in all_codes:
            income = cache.get_financial_income(c, 1) or []
            balance = cache.get_financial_balance(c, 1) or []
            profile = cache.get_company_profile_data(c) or {}

            latest = income[0] if income else {}
            latest_balance = balance[0] if balance else {}

            revenue = float(latest.get('revenue', 0) or 0)
            net_profit = float(latest.get('net_profit_attr', latest.get('net_profit', 0)) or 0)
            equity = float(latest_balance.get('total_equity', 0) or 0)
            total_assets = float(latest_balance.get('total_assets', 0) or 0)
            gross_profit = float(latest.get('gross_profit', 0) or 0)

            gross_margin = _safe_div(gross_profit * 100, revenue)
            roe = _safe_div(net_profit * 100, equity)
            roa = _safe_div(net_profit * 100, total_assets)

            # PE / PB 用 profile 字段 (cache 中已存)
            pe = float(profile.get('pe_ratio', 0) or 0)
            pb = float(profile.get('pb_ratio', 0) or 0)

            rows.append({
                "code": c,
                "name": profile.get('name', c),
                "is_target": c == code,
                "revenue": revenue,
                "net_profit": net_profit,
                "roe_pct": round(roe, 2),
                "roa_pct": round(roa, 2),
                "gross_margin_pct": round(gross_margin, 2),
                "pe": round(pe, 2),
                "pb": round(pb, 2),
            })

        # 行业分位（按 PE 升序排, 计算目标股票所处分位）
        pe_sorted = sorted([r for r in rows if r['pe'] > 0], key=lambda r: r['pe'])
        n = len(pe_sorted)
        for r in rows:
            if r['pe'] > 0 and n > 1:
                rank = next((i for i, x in enumerate(pe_sorted) if x['code'] == r['code']), 0)
                r['pe_percentile'] = round(rank / (n - 1) * 100, 2)
            else:
                r['pe_percentile'] = 50.0

        # 行业中位数
        pe_values = [r['pe'] for r in rows if r['pe'] > 0]
        industry_median_pe = sorted(pe_values)[len(pe_values) // 2] if pe_values else 0

        return jsonify(api_success({
            "code": code,
            "industry_median_pe": round(industry_median_pe, 2),
            "rows": rows,
        }))
    except Exception as e:
        logger.error(f"finance_peer_comparison error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ════════════════════════════════════════════════════════════════════════
# 交易账本 - 业绩 Gauge + 月度盈亏热力图
# ════════════════════════════════════════════════════════════════════════

@analysis_bp.route('/api/trades/performance', methods=['GET'])
def trades_performance():
    """业绩总览 4 Gauge: 总盈亏 / 胜率 / 最大回撤 / 年化收益。

    数据来源: trade_records 表。
    """
    try:
        cache = _get_cache()
        trades = cache.get_trade_records(limit=10000) or []

        if not trades:
            return jsonify(api_success(_empty_performance()))

        # 配对交易: 简单 FIFO 计算 realized PnL
        realized_pnl = 0.0
        wins = 0
        losses = 0
        total_closed = 0
        positions = defaultdict(list)  # code -> [(price, qty)]

        for t in trades:
            code = t.get('code', '')
            price = float(t.get('price', 0) or 0)
            qty = float(t.get('quantity', 0) or 0)
            amount = float(t.get('amount', 0) or 0)
            business_type = str(t.get('business_type', ''))
            is_buy = '买' in business_type and '卖' not in business_type
            is_sell = '卖' in business_type

            if is_buy and qty > 0:
                positions[code].append((price, qty))
            elif is_sell and qty > 0:
                # FIFO 配对
                remaining = qty
                while remaining > 0 and positions[code]:
                    buy_price, buy_qty = positions[code][0]
                    matched = min(remaining, buy_qty)
                    pnl = (price - buy_price) * matched
                    realized_pnl += pnl
                    total_closed += 1
                    if pnl >= 0:
                        wins += 1
                    else:
                        losses += 1
                    remaining -= matched
                    if matched >= buy_qty:
                        positions[code].pop(0)
                    else:
                        positions[code][0] = (buy_price, buy_qty - matched)

        win_rate = wins / total_closed if total_closed > 0 else 0

        # 总盈亏 + 胜率
        # 最大回撤: 用逐笔累计收益估算（简化: 不做时间序列, 仅返回总盈亏作为参考）
        max_drawdown_pct = 0.0  # 简化: 需要时序数据
        # 年化收益: 需要首末交易日期 + 总盈亏
        dates = sorted({t.get('settle_date', '') for t in trades if t.get('settle_date')})
        if len(dates) >= 2:
            first = _parse_yyyymmdd(dates[0])
            last = _parse_yyyymmdd(dates[-1])
            days = (last - first).days if first and last else 365
            days = max(days, 1)
            years = days / 365.0
            # 假设初始资金 100 万
            initial = 1_000_000
            annual_return_pct = ((initial + realized_pnl) / initial) ** (1 / max(years, 0.5)) - 1
            annual_return_pct = round(annual_return_pct * 100, 2)
        else:
            annual_return_pct = 0.0

        return jsonify(api_success({
            "total_pnl": round(realized_pnl, 2),
            "win_rate": round(win_rate * 100, 2),
            "max_drawdown_pct": round(max_drawdown_pct, 2),
            "annual_return_pct": annual_return_pct,
            "total_closed_trades": total_closed,
            "winning_trades": wins,
            "losing_trades": losses,
            "thresholds": {
                "win_rate": 50,
                "max_drawdown": 10,
            },
        }))
    except Exception as e:
        logger.error(f"trades_performance error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


@analysis_bp.route('/api/trades/monthly-pnl', methods=['GET'])
def trades_monthly_pnl():
    """月度盈亏热力图（近 12 个月）。

    Returns:
        [
            {"year_month": "2025-01", "pnl": 12345.67, "trade_count": 8},
            ...
        ]
    """
    try:
        cache = _get_cache()
        trades = cache.get_trade_records(limit=10000) or []

        if not trades:
            return jsonify(api_success({"months": [], "min_pnl": 0, "max_pnl": 0}))

        # 按月聚合 realized PnL
        positions = defaultdict(list)
        monthly_pnl = defaultdict(float)
        monthly_count = defaultdict(int)

        for t in trades:
            code = t.get('code', '')
            price = float(t.get('price', 0) or 0)
            qty = float(t.get('quantity', 0) or 0)
            business_type = str(t.get('business_type', ''))
            settle_date = t.get('settle_date', '')  # YYYYMMDD
            is_buy = '买' in business_type and '卖' not in business_type
            is_sell = '卖' in business_type

            if is_buy and qty > 0:
                positions[code].append((price, qty))
            elif is_sell and qty > 0 and len(settle_date) >= 6:
                month_key = f"{settle_date[:4]}-{settle_date[4:6]}"
                remaining = qty
                period_pnl = 0.0
                while remaining > 0 and positions[code]:
                    buy_price, buy_qty = positions[code][0]
                    matched = min(remaining, buy_qty)
                    period_pnl += (price - buy_price) * matched
                    remaining -= matched
                    if matched >= buy_qty:
                        positions[code].pop(0)
                    else:
                        positions[code][0] = (buy_price, buy_qty - matched)
                monthly_pnl[month_key] += period_pnl
                monthly_count[month_key] += 1

        # 只保留最近 12 个月
        now = datetime.now()
        cutoff = now - timedelta(days=365)
        months = []
        for ym, pnl in sorted(monthly_pnl.items()):
            try:
                y, m = ym.split('-')
                dt = datetime(int(y), int(m), 1)
                if dt < cutoff:
                    continue
            except (ValueError, TypeError):
                continue
            months.append({
                "year_month": ym,
                "pnl": round(pnl, 2),
                "trade_count": monthly_count[ym],
            })

        pnls = [m['pnl'] for m in months]
        return jsonify(api_success({
            "months": months,
            "min_pnl": round(min(pnls), 2) if pnls else 0,
            "max_pnl": round(max(pnls), 2) if pnls else 0,
        }))
    except Exception as e:
        logger.error(f"trades_monthly_pnl error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ════════════════════════════════════════════════════════════════════════
# 策略插件元数据
# ════════════════════════════════════════════════════════════════════════

@analysis_bp.route('/api/strategies/list', methods=['GET'])
def strategies_list():
    """策略列表（含技术指标 / 基本面 / 舆情分类）。

    Phase 4: 接入 strategies/registry.py 的策略元数据。
    """
    try:
        from strategies.registry import get_strategy_registry
        registry = get_strategy_registry()
        return jsonify(api_success({
            "strategies": registry.list_all() if hasattr(registry, 'list_all') else [],
        }))
    except ImportError:
        # 后备: 静态策略列表
        return jsonify(api_success({
            "strategies": [
                {"id": "ma_cross", "category": "technical", "name": "MA金叉策略", "status": "available"},
                {"id": "macd_cross", "category": "technical", "name": "MACD策略", "status": "available"},
                {"id": "rsi_strategy", "category": "technical", "name": "RSI策略", "status": "available"},
                {"id": "multi_ma", "category": "technical", "name": "多周期MA策略", "status": "available"},
                {"id": "pe_select", "category": "fundamental", "name": "PE选股策略", "status": "coming_soon"},
                {"id": "news_shock", "category": "sentiment", "name": "新闻冲击策略", "status": "coming_soon"},
            ],
        }))
    except Exception as e:
        logger.error(f"strategies_list error: {e}")
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))


# ════════════════════════════════════════════════════════════════════════
# 辅助函数
# ════════════════════════════════════════════════════════════════════════

def _yoy_pct(curr, prev):
    """YoY 百分比变化。"""
    if not prev or prev == 0:
        return 0.0
    return round((curr - prev) / abs(prev) * 100, 2)


def _safe_div(num, denom):
    """安全除法。"""
    if denom == 0 or denom is None:
        return 0.0
    return num / denom


def _format_currency(value):
    """格式化大数字为中文单位。"""
    if value is None:
        return '0'
    abs_v = abs(value)
    if abs_v >= 1e8:
        return f"{value / 1e8:.2f}亿"
    if abs_v >= 1e4:
        return f"{value / 1e4:.2f}万"
    return f"{value:.2f}"


def _parse_yyyymmdd(s):
    """YYYYMMDD → datetime。"""
    if not s or len(s) < 8:
        return None
    try:
        return datetime(int(s[:4]), int(s[4:6]), int(s[6:8]))
    except (ValueError, TypeError):
        return None


def _extract_metric_value(income_rec, balance_recs, cashflow_recs, metric):
    """按 metric key 提取数值。"""
    income_rec = income_rec or {}
    balance_map = {(b.get('report_date', '') or '')[:10]: b for b in (balance_recs or [])}
    cashflow_map = {(c.get('report_date', '') or '')[:10]: c for c in (cashflow_recs or [])}
    rdate = (income_rec.get('report_date', '') or '')[:10]
    balance = balance_map.get(rdate, {})
    cashflow = cashflow_map.get(rdate, {})

    if metric == 'revenue':
        return float(income_rec.get('revenue', 0) or 0)
    if metric == 'net_profit':
        return float(income_rec.get('net_profit_attr', income_rec.get('net_profit', 0)) or 0)
    if metric == 'roe':
        np_val = float(income_rec.get('net_profit_attr', income_rec.get('net_profit', 0)) or 0)
        equity = float(balance.get('total_equity', 0) or 0)
        return _safe_div(np_val * 100, equity)
    if metric == 'gross_margin':
        gp = float(income_rec.get('gross_profit', 0) or 0)
        rev = float(income_rec.get('revenue', 0) or 0)
        return _safe_div(gp * 100, rev)
    if metric == 'operating_cashflow':
        return float(cashflow.get('operating_cashflow', 0) or 0)
    return 0


def _empty_metrics(code):
    return {
        "code": code,
        "report_date": "",
        "metrics": [
            {"key": "revenue", "label": "营业收入", "value": 0, "unit": "元", "display_value": "—", "yoy_pct": 0, "qoq_pct": 0},
            {"key": "net_profit", "label": "归母净利润", "value": 0, "unit": "元", "display_value": "—", "yoy_pct": 0, "qoq_pct": 0},
            {"key": "roe", "label": "ROE", "value": 0, "unit": "%", "display_value": "—", "yoy_pct": 0, "qoq_pct": 0},
            {"key": "gross_margin", "label": "毛利率", "value": 0, "unit": "%", "display_value": "—", "yoy_pct": 0, "qoq_pct": 0},
            {"key": "operating_cashflow", "label": "经营现金流", "value": 0, "unit": "元", "display_value": "—", "yoy_pct": 0, "qoq_pct": 0},
        ],
    }


def _empty_performance():
    return {
        "total_pnl": 0,
        "win_rate": 0,
        "max_drawdown_pct": 0,
        "annual_return_pct": 0,
        "total_closed_trades": 0,
        "winning_trades": 0,
        "losing_trades": 0,
        "thresholds": {"win_rate": 50, "max_drawdown": 10},
    }
