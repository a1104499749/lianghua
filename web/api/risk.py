"""
风控管理 API
- 获取风控配置
- 更新风控配置
- 获取风控状态
"""
import json
import logging
from flask import Blueprint, request, jsonify
from risk.risk_manager import RiskConfig

logger = logging.getLogger(__name__)
risk_bp = Blueprint('risk', __name__)

# 默认风控配置
_default_config = RiskConfig()

# 当前风控配置（可热更新）
_current_config = RiskConfig()


def get_risk_config() -> RiskConfig:
    """获取当前风控配置"""
    return _current_config


@risk_bp.route('/api/risk/config', methods=['GET'])
def get_config():
    """获取风控配置"""
    cfg = _current_config
    return jsonify({
        'success': True,
        'data': {
            # 止损配置
            'stop_loss_enabled': cfg.stop_loss_enabled,
            'stop_loss_type': cfg.stop_loss_type,
            'stop_loss_pct': cfg.stop_loss_pct,
            'trailing_pct': cfg.trailing_pct,
            'atr_multiplier': cfg.atr_multiplier,
            'time_stop_days': cfg.time_stop_days,

            # 止盈配置
            'take_profit_enabled': cfg.take_profit_enabled,
            'take_profit_type': cfg.take_profit_type,
            'take_profit_pct': cfg.take_profit_pct,
            'trailing_profit_pct': cfg.trailing_profit_pct,
            'partial_levels': cfg.partial_levels,
            'partial_pcts': cfg.partial_pcts,

            # 仓位管理配置
            'position_sizer_type': cfg.position_sizer_type,
            'fixed_position_pct': cfg.fixed_position_pct,
            'kelly_fraction': cfg.kelly_fraction,
            'volatility_target': cfg.volatility_target,

            # 回撤控制配置
            'max_drawdown_pct': cfg.max_drawdown_pct,
            'consecutive_loss_limit': cfg.consecutive_loss_limit,
            'cooldown_days': cfg.cooldown_days,

            # 集中度控制配置
            'max_single_position': cfg.max_single_position,
            'max_sector_exposure': cfg.max_sector_exposure,
            'max_correlation': cfg.max_correlation,

            # 交易成本配置
            'include_slippage': cfg.include_slippage,
            'slippage_pct': cfg.slippage_pct,
        }
    })


@risk_bp.route('/api/risk/config', methods=['POST'])
def update_config():
    """更新风控配置"""
    global _current_config

    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': '无效的请求数据'}), 400

        # 更新配置
        for key, value in data.items():
            if hasattr(_current_config, key):
                setattr(_current_config, key, value)
            else:
                logger.warning(f"未知的风控配置项: {key}")

        return jsonify({
            'success': True,
            'message': '风控配置已更新'
        })

    except Exception as e:
        logger.error(f"更新风控配置失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@risk_bp.route('/api/risk/reset', methods=['POST'])
def reset_config():
    """重置风控配置为默认值"""
    global _current_config

    _current_config = RiskConfig()

    return jsonify({
        'success': True,
        'message': '风控配置已重置为默认值'
    })


@risk_bp.route('/api/risk/presets', methods=['GET'])
def get_presets():
    """获取预设风控方案"""
    presets = {
        'conservative': {
            'name': '保守型',
            'description': '严格风控，低风险低收益',
            'config': {
                'stop_loss_enabled': True,
                'stop_loss_type': 'fixed',
                'stop_loss_pct': 0.03,
                'take_profit_enabled': True,
                'take_profit_type': 'fixed',
                'take_profit_pct': 0.06,
                'position_sizer_type': 'fixed',
                'fixed_position_pct': 0.05,
                'max_drawdown_pct': 0.10,
                'max_single_position': 0.20,
            }
        },
        'balanced': {
            'name': '均衡型',
            'description': '平衡风险与收益',
            'config': {
                'stop_loss_enabled': True,
                'stop_loss_type': 'fixed',
                'stop_loss_pct': 0.05,
                'take_profit_enabled': True,
                'take_profit_type': 'fixed',
                'take_profit_pct': 0.10,
                'position_sizer_type': 'fixed',
                'fixed_position_pct': 0.10,
                'max_drawdown_pct': 0.15,
                'max_single_position': 0.30,
            }
        },
        'aggressive': {
            'name': '激进型',
            'description': '高风险高收益',
            'config': {
                'stop_loss_enabled': True,
                'stop_loss_type': 'trailing',
                'stop_loss_pct': 0.08,
                'trailing_pct': 0.05,
                'take_profit_enabled': True,
                'take_profit_type': 'trailing',
                'take_profit_pct': 0.15,
                'trailing_profit_pct': 0.08,
                'position_sizer_type': 'fixed',
                'fixed_position_pct': 0.20,
                'max_drawdown_pct': 0.25,
                'max_single_position': 0.50,
            }
        },
        'atr_based': {
            'name': 'ATR自适应',
            'description': '基于波动率的动态风控',
            'config': {
                'stop_loss_enabled': True,
                'stop_loss_type': 'atr',
                'atr_multiplier': 2.0,
                'take_profit_enabled': True,
                'take_profit_type': 'fixed',
                'take_profit_pct': 0.15,
                'position_sizer_type': 'volatility',
                'volatility_target': 0.02,
                'max_drawdown_pct': 0.20,
                'max_single_position': 0.30,
            }
        },
    }

    return jsonify({
        'success': True,
        'data': presets
    })


@risk_bp.route('/api/risk/apply_preset', methods=['POST'])
def apply_preset():
    """应用预设方案"""
    global _current_config

    try:
        data = request.get_json()
        preset_name = data.get('preset')

        # 获取预设
        presets_response = get_presets()
        presets = presets_response.get_json()['data']

        if preset_name not in presets:
            return jsonify({'success': False, 'error': f'未知的预设方案: {preset_name}'}), 400

        # 应用预设配置
        preset_config = presets[preset_name]['config']
        for key, value in preset_config.items():
            if hasattr(_current_config, key):
                setattr(_current_config, key, value)

        return jsonify({
            'success': True,
            'message': f'已应用预设方案: {presets[preset_name]["name"]}'
        })

    except Exception as e:
        logger.error(f"应用预设方案失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
