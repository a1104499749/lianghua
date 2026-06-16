"""
风控管理 API（FastAPI 版）

- GET  /api/risk/config           获取风控配置
- POST /api/risk/config           更新风控配置
- POST /api/risk/reset            重置风控配置
- GET  /api/risk/presets          获取预设风控方案
- POST /api/risk/apply_preset     应用预设方案

统一响应格式: {code, data, message}
"""
import json
import logging
from typing import Optional
from fastapi import APIRouter, Body
from risk.risk_manager import RiskConfig
from .api_utils import api_success, api_error, ApiErrorCode

logger = logging.getLogger(__name__)

router = APIRouter(tags=["risk"])

# 默认风控配置
_default_config = RiskConfig()

# 当前风控配置（可热更新）
_current_config = RiskConfig()


def get_risk_config() -> RiskConfig:
    """获取当前风控配置"""
    return _current_config


def _build_config_dict(cfg: RiskConfig) -> dict:
    """从 RiskConfig dataclass 构建响应 dict"""
    return {
        # 止损配置
        "stop_loss_enabled": cfg.stop_loss_enabled,
        "stop_loss_type": cfg.stop_loss_type,
        "stop_loss_pct": cfg.stop_loss_pct,
        "trailing_pct": cfg.trailing_pct,
        "atr_multiplier": cfg.atr_multiplier,
        "time_stop_days": cfg.time_stop_days,
        # 止盈配置
        "take_profit_enabled": cfg.take_profit_enabled,
        "take_profit_type": cfg.take_profit_type,
        "take_profit_pct": cfg.take_profit_pct,
        "trailing_profit_pct": cfg.trailing_profit_pct,
        "partial_levels": cfg.partial_levels,
        "partial_pcts": cfg.partial_pcts,
        # 仓位管理配置
        "position_sizer_type": cfg.position_sizer_type,
        "fixed_position_pct": cfg.fixed_position_pct,
        "kelly_fraction": cfg.kelly_fraction,
        "volatility_target": cfg.volatility_target,
        # 回撤控制配置
        "max_drawdown_pct": cfg.max_drawdown_pct,
        "consecutive_loss_limit": cfg.consecutive_loss_limit,
        "cooldown_days": cfg.cooldown_days,
        # 集中度控制配置
        "max_single_position": cfg.max_single_position,
        "max_sector_exposure": cfg.max_sector_exposure,
        "max_correlation": cfg.max_correlation,
        # 交易成本配置
        "include_slippage": cfg.include_slippage,
        "slippage_pct": cfg.slippage_pct,
    }


def _get_presets_dict() -> dict:
    """获取预设风控方案（内部辅助）"""
    return {
        "conservative": {
            "name": "保守型",
            "description": "严格风控，低风险低收益",
            "config": {
                "stop_loss_enabled": True,
                "stop_loss_type": "fixed",
                "stop_loss_pct": 0.03,
                "take_profit_enabled": True,
                "take_profit_type": "fixed",
                "take_profit_pct": 0.06,
                "position_sizer_type": "fixed",
                "fixed_position_pct": 0.05,
                "max_drawdown_pct": 0.10,
                "max_single_position": 0.20,
            }
        },
        "balanced": {
            "name": "均衡型",
            "description": "平衡风险与收益",
            "config": {
                "stop_loss_enabled": True,
                "stop_loss_type": "fixed",
                "stop_loss_pct": 0.05,
                "take_profit_enabled": True,
                "take_profit_type": "fixed",
                "take_profit_pct": 0.10,
                "position_sizer_type": "fixed",
                "fixed_position_pct": 0.10,
                "max_drawdown_pct": 0.15,
                "max_single_position": 0.30,
            }
        },
        "aggressive": {
            "name": "激进型",
            "description": "高风险高收益",
            "config": {
                "stop_loss_enabled": True,
                "stop_loss_type": "trailing",
                "stop_loss_pct": 0.08,
                "trailing_pct": 0.05,
                "take_profit_enabled": True,
                "take_profit_type": "trailing",
                "take_profit_pct": 0.15,
                "trailing_profit_pct": 0.08,
                "position_sizer_type": "fixed",
                "fixed_position_pct": 0.20,
                "max_drawdown_pct": 0.25,
                "max_single_position": 0.50,
            }
        },
        "atr_based": {
            "name": "ATR自适应",
            "description": "基于波动率的动态风控",
            "config": {
                "stop_loss_enabled": True,
                "stop_loss_type": "atr",
                "atr_multiplier": 2.0,
                "take_profit_enabled": True,
                "take_profit_type": "fixed",
                "take_profit_pct": 0.15,
                "position_sizer_type": "volatility",
                "volatility_target": 0.02,
                "max_drawdown_pct": 0.20,
                "max_single_position": 0.30,
            }
        },
    }


@router.get("/risk/config", summary="获取风控配置")
async def get_config():
    """获取当前风控配置"""
    return api_success(_build_config_dict(_current_config))


@router.post("/risk/config", summary="更新风控配置（部分字段更新）")
async def update_config(payload: Optional[dict] = Body(default=None)):
    """更新风控配置（部分字段更新）"""
    global _current_config
    if not payload:
        return api_error(ApiErrorCode.INVALID_PARAMS, "无效的请求数据")

    unknown_keys = []
    for key, value in payload.items():
        if hasattr(_current_config, key):
            setattr(_current_config, key, value)
        else:
            unknown_keys.append(key)
            logger.warning(f"未知的风控配置项: {key}")

    if unknown_keys and len(unknown_keys) == len(payload):
        return api_error(
            ApiErrorCode.INVALID_PARAMS,
            f"所有字段均无效: {unknown_keys}",
        )

    return api_success(None, "风控配置已更新")


@router.post("/risk/reset", summary="重置风控配置为默认值")
async def reset_config():
    """重置风控配置为默认值"""
    global _current_config
    _current_config = RiskConfig()
    return api_success(None, "风控配置已重置为默认值")


@router.get("/risk/presets", summary="获取预设风控方案")
async def get_presets():
    """获取预设风控方案"""
    return api_success(_get_presets_dict())


@router.post("/risk/apply_preset", summary="应用预设方案")
async def apply_preset(payload: dict = Body(default_factory=dict)):
    """应用预设方案（body: {preset: 'balanced'}）"""
    global _current_config
    if not payload:
        return api_error(ApiErrorCode.INVALID_PARAMS, "无效的请求数据")

    preset_name = payload.get("preset")
    presets = _get_presets_dict()

    if preset_name not in presets:
        return api_error(ApiErrorCode.INVALID_PARAMS, f"未知的预设方案: {preset_name}")

    preset_config = presets[preset_name]["config"]
    for key, value in preset_config.items():
        if hasattr(_current_config, key):
            setattr(_current_config, key, value)

    return api_success(None, f'已应用预设方案: {presets[preset_name]["name"]}')
