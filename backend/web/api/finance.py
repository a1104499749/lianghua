"""
财务数据 API（FastAPI 版）

- 利润表 / 资产负债表 / 现金流量表 / 公司概况
- 从富途 API 同步财务数据
- 综合财务概览

统一响应格式: {code, data, message}
"""
import json
import logging
from typing import Optional
from fastapi import APIRouter, Query

from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

logger = logging.getLogger(__name__)

router = APIRouter(tags=["finance"])

# 全局引用（由 main.py lifespan 注入）
_cache = None
_futu_client_getter = None


def set_finance_deps(cache, futu_client_getter):
    """注入依赖"""
    global _cache, _futu_client_getter
    _cache = cache
    _futu_client_getter = futu_client_getter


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
# /api/finance/{code}/income
# ============================================================

@router.get("/finance/{code}/income", summary="获取利润表")
@handle_api_exceptions
async def get_income(code: str, limit: int = Query(10, ge=1, le=100)):
    """获取利润表"""
    try:
        data = _get_cache().get_financial_income(code, limit)
        return api_success(data)
    except Exception as e:
        logger.error(f"get_income error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/finance/{code}/balance
# ============================================================

@router.get("/finance/{code}/balance", summary="获取资产负债表")
@handle_api_exceptions
async def get_balance(code: str, limit: int = Query(10, ge=1, le=100)):
    """获取资产负债表"""
    try:
        data = _get_cache().get_financial_balance(code, limit)
        return api_success(data)
    except Exception as e:
        logger.error(f"get_balance error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/finance/{code}/cashflow
# ============================================================

@router.get("/finance/{code}/cashflow", summary="获取现金流量表")
@handle_api_exceptions
async def get_cashflow(code: str, limit: int = Query(10, ge=1, le=100)):
    """获取现金流量表"""
    try:
        data = _get_cache().get_financial_cashflow(code, limit)
        return api_success(data)
    except Exception as e:
        logger.error(f"get_cashflow error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/finance/{code}/profile
# ============================================================

@router.get("/finance/{code}/profile", summary="获取公司概况")
@handle_api_exceptions
async def get_profile(code: str):
    """获取公司概况"""
    try:
        data = _get_cache().get_company_profile_data(code)
        return api_success(data)
    except Exception as e:
        logger.error(f"get_profile error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/finance/{code}/sync
# ============================================================

@router.post("/finance/{code}/sync", summary="从富途 API 同步财务数据")
@handle_api_exceptions
async def sync_financials(code: str):
    """从富途 API 同步财务数据"""
    try:
        client = _get_client()
        if not client:
            return api_error(ApiErrorCode.EXTERNAL_SERVICE_ERROR, "Futu client not available")

        cache = _get_cache()
        results = {}

        # 利润表 (statement_type=1)
        ok, data = client.get_financials_statements(code, statement_type=1)
        if ok and data:
            records = _parse_financial_records(data)
            if records:
                count = cache.save_financial_income(code, records)
                results['income'] = count

        # 资产负债表 (statement_type=2)
        ok, data = client.get_financials_statements(code, statement_type=2)
        if ok and data:
            records = _parse_financial_records(data)
            if records:
                count = cache.save_financial_balance(code, records)
                results['balance'] = count

        # 现金流量表 (statement_type=3)
        ok, data = client.get_financials_statements(code, statement_type=3)
        if ok and data:
            records = _parse_financial_records(data)
            if records:
                count = cache.save_financial_cashflow(code, records)
                results['cashflow'] = count

        # 公司概况
        ok, profile = client.get_company_profile_api(code)
        if ok and profile:
            cache.save_company_profile(code, profile)
            results['profile'] = True

        return api_success(results)
    except Exception as e:
        logger.error(f"sync_financials error: {e}")
        return api_error(ApiErrorCode.INTERNAL_ERROR, str(e))


# ============================================================
# /api/finance/{code}/overview
# ============================================================

@router.get("/finance/{code}/overview", summary="综合财务概览")
@handle_api_exceptions
async def get_overview(code: str):
    """综合财务概览"""
    cache = _get_cache()
    income = cache.get_financial_income(code, 5)
    balance = cache.get_financial_balance(code, 5)
    cashflow = cache.get_financial_cashflow(code, 5)
    profile = cache.get_company_profile_data(code)

    return api_success({
        "income": income,
        "balance": balance,
        "cashflow": cashflow,
        "profile": profile,
    })


# ============================================================
# 内部辅助函数
# ============================================================

def _parse_financial_records(data: dict) -> list:
    """解析富途财务报表返回数据为记录列表

    富途返回格式: {structure_list, report_list, next_key}
    每个 report 含 item_list: [{field_id, data, yoy, qoq}, ...]
    """
    if not isinstance(data, dict):
        return []

    structure_list = data.get('structure_list', [])
    report_list = data.get('report_list', [])

    if not report_list:
        return []

    # 构建 field_id -> display_name 映射
    field_map = {}
    for item in structure_list:
        fid = item.get('field_id', '')
        fname = item.get('display_name', '')
        if fid and fname:
            field_map[fid] = fname

    records = []
    for rpt in report_list:
        record = {
            'report_date': rpt.get('date_time_str', ''),
            'announce_date': '',
            'raw_json': json.dumps(rpt, ensure_ascii=False, default=str),
        }

        # 解析 item_list
        item_list = rpt.get('item_list', [])
        for item in item_list:
            fid = item.get('field_id', '')
            value = item.get('data')
            if fid and value is not None:
                try:
                    record[fid] = float(value) if not isinstance(value, (int, float)) else value
                except (TypeError, ValueError):
                    record[fid] = value

        # 尝试映射常见字段到标准字段名
        _map_standard_fields(record)
        records.append(record)

    return records


def _map_standard_fields(record: dict):
    """将富途 field_id 映射到标准字段名（尽力映射，不同市场字段名可能不同）"""
    # 收入相关
    for key in ['revenue', 'Revenue', 'REVENUE', 'total_revenue', 'TotalRevenue',
                 'RevenueFromContract', 'OperatingRevenue']:
        if key in record:
            record.setdefault('revenue', record[key])
            break

    # 成本
    for key in ['cost_of_revenue', 'CostOfRevenue', 'COGS', 'OperatingCost']:
        if key in record:
            record.setdefault('cost_of_revenue', record[key])
            break

    # 毛利
    for key in ['gross_profit', 'GrossProfit']:
        if key in record:
            record.setdefault('gross_profit', record[key])
            break

    # 营业利润
    for key in ['operating_profit', 'OperatingProfit', 'OperatingIncome']:
        if key in record:
            record.setdefault('operating_profit', record[key])
            break

    # 净利润
    for key in ['net_profit', 'NetProfit', 'NetIncome']:
        if key in record:
            record.setdefault('net_profit', record[key])
            break

    # 归母净利润
    for key in ['net_profit_attr', 'NetProfitAttrToParent', 'NetIncomeAttrToParent']:
        if key in record:
            record.setdefault('net_profit_attr', record[key])
            break

    # EPS
    for key in ['eps_basic', 'BasicEPS', 'EpsBasic']:
        if key in record:
            record.setdefault('eps_basic', record[key])
            break

    for key in ['eps_diluted', 'DilutedEPS', 'EpsDiluted']:
        if key in record:
            record.setdefault('eps_diluted', record[key])
            break

    # 资产负债表
    for key in ['total_assets', 'TotalAssets']:
        if key in record:
            record.setdefault('total_assets', record[key])
            break

    for key in ['total_liabilities', 'TotalLiabilities']:
        if key in record:
            record.setdefault('total_liabilities', record[key])
            break

    for key in ['total_equity', 'TotalEquity', 'ShareholdersEquity']:
        if key in record:
            record.setdefault('total_equity', record[key])
            break

    for key in ['current_assets', 'CurrentAssets']:
        if key in record:
            record.setdefault('current_assets', record[key])
            break

    for key in ['current_liabilities', 'CurrentLiabilities']:
        if key in record:
            record.setdefault('current_liabilities', record[key])
            break

    for key in ['cash_and_equivalents', 'CashAndCashEquivalents', 'CashEquivalents']:
        if key in record:
            record.setdefault('cash_and_equivalents', record[key])
            break

    for key in ['inventory', 'Inventories', 'Inventory']:
        if key in record:
            record.setdefault('inventory', record[key])
            break

    for key in ['accounts_receivable', 'AccountsReceivable']:
        if key in record:
            record.setdefault('accounts_receivable', record[key])
            break

    # 现金流
    for key in ['operating_cashflow', 'OperatingCashFlow', 'CashFlowFromOperating']:
        if key in record:
            record.setdefault('operating_cashflow', record[key])
            break

    for key in ['investing_cashflow', 'InvestingCashFlow', 'CashFlowFromInvesting']:
        if key in record:
            record.setdefault('investing_cashflow', record[key])
            break

    for key in ['financing_cashflow', 'FinancingCashFlow', 'CashFlowFromFinancing']:
        if key in record:
            record.setdefault('financing_cashflow', record[key])
            break

    for key in ['capex', 'CAPEX', 'CapEx', 'PurchaseOfFixedAssets']:
        if key in record:
            record.setdefault('capex', record[key])
            break
