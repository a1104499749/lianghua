"""
预警规则 CRUD API
- GET  /api/alert/rules          获取所有规则
- POST /api/alert/rule           创建规则
- DELETE /api/alert/rule/<id>     删除规则
- PUT  /api/alert/rule/<id>/toggle  切换启用/禁用
- GET  /api/alert/history        获取触发历史

统一响应格式: {code, data, error}
"""
import json
import logging
from flask import Blueprint, request, jsonify
from .api_utils import api_success, api_error, ApiErrorCode

logger = logging.getLogger(__name__)
alert_bp = Blueprint('alerts', __name__)

# 预警引擎实例（由 app 初始化时注入）
_alert_engine = None


def set_alert_engine(engine):
    """注入预警引擎实例"""
    global _alert_engine
    _alert_engine = engine


def _get_engine():
    global _alert_engine
    if _alert_engine is None:
        from web.app import get_cache, get_client
        from alerts.alert_engine import AlertEngine
        _alert_engine = AlertEngine(
            data_cache=get_cache(),
            futu_client_getter=get_client
        )
    return _alert_engine


@alert_bp.route('/api/alert/rules')
def get_rules():
    """获取预警规则列表"""
    code = request.args.get('code')
    engine = _get_engine()
    rules = engine.get_rules(code)
    return jsonify(api_success({"rules": rules}))


@alert_bp.route('/api/alert/rule', methods=['POST'])
def create_rule():
    """创建预警规则"""
    data = request.get_json(silent=True) or {}
    engine = _get_engine()
    result = engine.create_rule(data)

    if 'error' in result:
        return jsonify(api_error(ApiErrorCode.BUSINESS_ERROR, result['error']))
    return jsonify(api_success(result))


@alert_bp.route('/api/alert/rule/<rule_id>', methods=['DELETE'])
def delete_rule(rule_id):
    """删除预警规则"""
    engine = _get_engine()
    result = engine.delete_rule(rule_id)

    if 'error' in result:
        return jsonify(api_error(ApiErrorCode.BUSINESS_ERROR, result['error']))
    return jsonify(api_success(result))


@alert_bp.route('/api/alert/rule/<rule_id>/toggle', methods=['PUT'])
def toggle_rule(rule_id):
    """切换规则启用/禁用"""
    engine = _get_engine()
    result = engine.toggle_rule(rule_id)

    if 'error' in result:
        return jsonify(api_error(ApiErrorCode.BUSINESS_ERROR, result['error']))
    return jsonify(api_success(result))


@alert_bp.route('/api/alert/history')
def get_alert_history():
    """获取预警触发历史"""
    code = request.args.get('code')
    limit = int(request.args.get('limit', 100))
    engine = _get_engine()
    history = engine.get_alert_history(code, limit)
    return jsonify(api_success({"history": history}))
