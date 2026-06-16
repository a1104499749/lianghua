"""
预警规则 CRUD API（FastAPI 版）

- GET  /api/alert/rules                 获取所有规则
- POST /api/alert/rule                  创建规则
- DELETE /api/alert/rule/{rule_id}      删除规则
- PUT  /api/alert/rule/{rule_id}/toggle 切换启用/禁用
- GET  /api/alert/history               获取触发历史

统一响应格式: {code, data, message}
"""
import json
import logging
from typing import Optional
from fastapi import APIRouter, Query
from .api_utils import api_success, api_error, ApiErrorCode

logger = logging.getLogger(__name__)

router = APIRouter(tags=["alerts"])

# 预警引擎实例（由 main.py lifespan 注入）
_alert_engine = None


def set_alert_engine(engine):
    """注入预警引擎实例"""
    global _alert_engine
    _alert_engine = engine


def _get_engine():
    global _alert_engine
    if _alert_engine is None:
        from web.main import get_cache, get_client
        from alerts.alert_engine import AlertEngine
        _alert_engine = AlertEngine(
            data_cache=get_cache(),
            futu_client_getter=get_client
        )
    return _alert_engine


@router.get("/alert/rules", summary="获取预警规则列表")
async def get_rules(code: Optional[str] = Query(None, description="按股票代码过滤")):
    """获取预警规则列表"""
    engine = _get_engine()
    rules = engine.get_rules(code)
    return api_success({"rules": rules})


@router.post("/alert/rule", summary="创建预警规则")
async def create_rule(payload: dict):
    """创建预警规则（body: 规则定义）"""
    engine = _get_engine()
    result = engine.create_rule(payload or {})

    if "error" in result:
        return api_error(ApiErrorCode.BUSINESS_ERROR, result["error"])
    return api_success(result)


@router.delete("/alert/rule/{rule_id}", summary="删除预警规则")
async def delete_rule(rule_id: str):
    """删除预警规则"""
    engine = _get_engine()
    result = engine.delete_rule(rule_id)

    if "error" in result:
        return api_error(ApiErrorCode.BUSINESS_ERROR, result["error"])
    return api_success(result)


@router.put("/alert/rule/{rule_id}/toggle", summary="切换预警规则启用/禁用")
async def toggle_rule(rule_id: str):
    """切换规则启用/禁用"""
    engine = _get_engine()
    result = engine.toggle_rule(rule_id)

    if "error" in result:
        return api_error(ApiErrorCode.BUSINESS_ERROR, result["error"])
    return api_success(result)


@router.get("/alert/history", summary="获取预警触发历史")
async def get_alert_history(
    code: Optional[str] = Query(None, description="按股票代码过滤"),
    limit: int = Query(100, description="返回条数限制"),
):
    """获取预警触发历史"""
    engine = _get_engine()
    history = engine.get_alert_history(code, limit)
    return api_success({"history": history})
