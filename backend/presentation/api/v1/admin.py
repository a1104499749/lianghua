"""
管理端点（v2.2: handler 热更触发）

路径: /api/v1/admin/reload-handlers
方法: POST
权限: 本地化工具，无 RBAC，直接可用
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from .api_utils import api_success, api_error, ApiErrorCode

router = APIRouter(prefix="/admin", tags=["admin"])


def get_reload_service():
    """ReloadService 依赖注入工厂"""
    from presentation.deps import get_subscription_reload_service
    return get_subscription_reload_service()


@router.post("/reload-handlers")
async def reload_handlers(
    reload_service = Depends(get_reload_service),
):
    """热更所有 handler（不断开 OpenD 连接）

    用途: 修改 handlers.py 中的解析逻辑后，无需重启后端即可生效。
    效果: importlib.reload → 新 handler 实例 → 替换 OpenD 回调。
    """
    if reload_service is None:
        return api_error(
            ApiErrorCode.BUSINESS_ERROR,
            "Realtime subscriber not enabled (REALTIME_ENABLED=False)",
        )

    record = reload_service.reload_handlers()
    if record.success:
        return api_success({
            "version": record.version,
            "duration_ms": round(record.duration_ms, 1),
            "message": "Handlers reloaded successfully",
        })
    else:
        return api_error(
            ApiErrorCode.BUSINESS_ERROR,
            "Handler reload failed: %s" % record.error,
            data={"version": record.version},
        )


@router.post("/reload-handler/{subtype}")
async def reload_single_handler(
    subtype: str,
    reload_service = Depends(get_reload_service),
):
    """热更单个 subtype 的 handler"""
    if reload_service is None:
        return api_error(
            ApiErrorCode.BUSINESS_ERROR,
            "Realtime subscriber not enabled",
        )

    record = reload_service.reload_single_handler(subtype.upper())
    if record.success:
        return api_success({
            "subtype": subtype.upper(),
            "version": record.version,
            "duration_ms": round(record.duration_ms, 1),
        })
    else:
        return api_error(
            ApiErrorCode.BUSINESS_ERROR,
            "Handler reload failed for %s: %s" % (subtype, record.error),
        )


@router.get("/reload-status")
async def get_reload_status(
    reload_service = Depends(get_reload_service),
):
    """查询 handler reload 状态和历史"""
    if reload_service is None:
        return api_success({
            "enabled": False,
            "message": "Realtime subscriber not enabled",
        })
    return api_success(reload_service.get_reload_status())
