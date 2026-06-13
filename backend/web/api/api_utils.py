"""
统一API响应处理模块

设计原则：
1. 所有API必须返回统一格式: {code, data, message}
2. code=0 表示成功，其他值表示失败
3. 成功和错误都用 message 字段传递信息
4. 前端apiClient自动解包data字段
5. 统一错误码便于问题定位和日志分析

使用方式：
    from api_utils import api_success, api_error, ApiErrorCode

    # 成功响应
    return api_success({"name": "test"})

    # 错误响应
    return api_error(ApiErrorCode.NOT_FOUND, "数据不存在")

标准响应格式：
    成功: {"code": 0, "data": ..., "message": "success"}
    错误: {"code": 3001, "message": "资源不存在", "data": null}
"""

from flask import jsonify
from typing import Any, Optional, Union
from functools import wraps


# ===== 统一错误码定义（前后端保持一致）=====

class ApiErrorCode:
    """
    统一业务错误码

    命名规则:
    - 0xxx: 系统级错误
    - 1xxx: 参数/验证错误
    - 2xxx: 数据不存在
    - 3xxx: 业务逻辑错误
    - 4xxx: 权限/认证错误
    - 5xxx: 外部服务错误
    """

    # ===== 成功 =====
    SUCCESS = 0

    # ===== 系统级错误 (0xxx) =====
    UNKNOWN = -1                    # 未知错误
    INTERNAL_ERROR = 1001           # 服务器内部错误
    SERVICE_UNAVAILABLE = 1002      # 服务暂不可用
    TIMEOUT = 1003                  # 请求超时
    DATABASE_ERROR = 1004           # 数据库操作失败
    CACHE_ERROR = 1005              # 缓存操作失败

    # ===== 参数/验证错误 (1xxx) =====
    INVALID_PARAMS = 2001           # 参数无效或缺失
    VALIDATION_ERROR = 2002         # 数据验证失败
    INVALID_STOCK_CODE = 2003       # 无效的股票代码
    INVALID_DATE_RANGE = 2004       # 无效的日期范围
    INVALID_KLINE_TYPE = 2005       # 无效的K线类型
    MISSING_REQUIRED_FIELD = 2006   # 缺少必填字段
    PARAM_TYPE_ERROR = 2007         # 参数类型错误

    # ===== 数据不存在 (2xxx) =====
    NOT_FOUND = 3001                # 资源不存在
    STOCK_NOT_FOUND = 3002          # 股票不存在
    DATA_NOT_FOUND = 3003           # 数据不存在
    KLINE_DATA_EMPTY = 3004         # K线数据为空
    STATS_NOT_COMPUTED = 3005       # 统计数据未计算
    RULE_NOT_FOUND = 3006           # 规则不存在
    ANNOTATION_NOT_FOUND = 3007     # 标注不存在

    # ===== 业务逻辑错误 (3xxx) =====
    BUSINESS_ERROR = 4001           # 通用业务错误
    TASK_ALREADY_RUNNING = 4002     # 任务已在运行
    TASK_NOT_RUNNING = 4003         # 任务未在运行
    CALCULATION_FAILED = 4004       # 计算失败
    INSUFFICIENT_DATA = 4005        # 数据量不足
    DUPLICATE_RESOURCE = 4006       # 重复资源
    OPERATION_FAILED = 4007         # 操作失败

    # ===== 权限/认证错误 (4xxx) =====
    UNAUTHORIZED = 5001             # 未授权
    FORBIDDEN = 5002                # 权限不足
    RATE_LIMITED = 5003             # 请求频率限制

    # ===== 外部服务错误 (6xxx) =====
    FUTU_API_ERROR = 6001           # 富途API错误
    NETWORK_ERROR = 6002            # 网络连接错误
    EXTERNAL_SERVICE_ERROR = 6003   # 外部服务错误


# ===== 错误码描述映射（用于日志和前端展示）=====

ERROR_MESSAGES = {
    ApiErrorCode.SUCCESS: "成功",

    # 系统级错误
    ApiErrorCode.UNKNOWN: "未知错误",
    ApiErrorCode.INTERNAL_ERROR: "服务器内部错误",
    ApiErrorCode.SERVICE_UNAVAILABLE: "服务暂不可用",
    ApiErrorCode.TIMEOUT: "请求超时",
    ApiErrorCode.DATABASE_ERROR: "数据库操作失败",
    ApiErrorCode.CACHE_ERROR: "缓存操作失败",

    # 参数错误
    ApiErrorCode.INVALID_PARAMS: "参数无效",
    ApiErrorCode.VALIDATION_ERROR: "数据验证失败",
    ApiErrorCode.INVALID_STOCK_CODE: "无效的股票代码",
    ApiErrorCode.INVALID_DATE_RANGE: "无效的日期范围",
    ApiErrorCode.INVALID_KLINE_TYPE: "无效的K线类型",
    ApiErrorCode.MISSING_REQUIRED_FIELD: "缺少必填字段",
    ApiErrorCode.PARAM_TYPE_ERROR: "参数类型错误",

    # 数据不存在
    ApiErrorCode.NOT_FOUND: "资源不存在",
    ApiErrorCode.STOCK_NOT_FOUND: "股票不存在",
    ApiErrorCode.DATA_NOT_FOUND: "数据不存在",
    ApiErrorCode.KLINE_DATA_EMPTY: "K线数据为空",
    ApiErrorCode.STATS_NOT_COMPUTED: "统计数据未计算，请先执行统计",
    ApiErrorCode.RULE_NOT_FOUND: "规则不存在",
    ApiErrorCode.ANNOTATION_NOT_FOUND: "标注不存在",

    # 业务逻辑错误
    ApiErrorCode.BUSINESS_ERROR: "业务处理失败",
    ApiErrorCode.TASK_ALREADY_RUNNING: "任务正在运行中",
    ApiErrorCode.TASK_NOT_RUNNING: "任务未在运行",
    ApiErrorCode.CALCULATION_FAILED: "计算失败",
    ApiErrorCode.INSUFFICIENT_DATA: "数据量不足，无法完成计算",
    ApiErrorCode.DUPLICATE_RESOURCE: "资源已存在",
    ApiErrorCode.OPERATION_FAILED: "操作失败",

    # 权限错误
    ApiErrorCode.UNAUTHORIZED: "未授权访问",
    ApiErrorCode.FORBIDDEN: "权限不足",
    ApiErrorCode.RATE_LIMITED: "请求过于频繁，请稍后再试",

    # 外部服务错误
    ApiErrorCode.FUTU_API_ERROR: "富途接口异常",
    ApiErrorCode.NETWORK_ERROR: "网络连接失败",
    ApiErrorCode.EXTERNAL_SERVICE_ERROR: "外部服务异常",
}


def get_error_message(code: int, custom_message: Optional[str] = None) -> str:
    """获取错误信息，优先使用自定义消息"""
    if custom_message:
        return custom_message
    return ERROR_MESSAGES.get(code, f"未知错误 (code: {code})")


# ===== 统一响应函数 =====

def api_success(data: Any = None, message: str = "success") -> dict:
    """
    成功响应

    Args:
        data: 业务数据（可以是任意类型）
        message: 成功消息（可选）

    Returns:
        标准响应字典: {code: 0, data: ..., message: ...}

    Example:
        return api_success({"name": "test", "price": 100})
        # → {"code": 0, "data": {"name": "test", "price": 100}, "message": "success"}
    """
    return {
        "code": ApiErrorCode.SUCCESS,
        "data": data,
        "message": message,
    }


def api_error(code: int, message: Optional[str] = None, data: Any = None) -> dict:
    """
    错误响应

    Args:
        code: 错误码（使用ApiErrorCode常量）
        message: 错误信息（可选，会从ERROR_MESSAGES中获取默认值）
        data: 额外数据（可选）

    Returns:
        标准响应字典: {code: xxx, message: "...", data: ...}

    Example:
        return api_error(ApiErrorCode.STOCK_NOT_FOUND, "股票代码无效")
        # → {"code": 3002, "message": "股票代码无效"}
    """
    response = {
        "code": code,
        "message": get_error_message(code, message),
    }
    if data is not None:
        response["data"] = data
    return response


def json_success(data: Any = None, message: str = "success"):
    """
    成功响应（直接返回jsonify结果）

    使用方式与api_success相同，但直接调用jsonify
    """
    return jsonify(api_success(data, message))


def json_error(code: int, message: Optional[str] = None, data: Any = None):
    """
    错误响应（直接返回jsonify结果）

    使用方式与api_error相同，但直接调用jsonify
    """
    return jsonify(api_error(code, message, data))


# ===== 装饰器：统一异常处理 =====

def handle_api_exceptions(func):
    """
    API异常处理装饰器

    自动捕获常见异常并转换为标准错误响应

    Usage:
        @app.route('/api/example')
        @handle_api_exceptions
        def example_api():
            # 业务逻辑
            pass
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except ValueError as e:
            return json_error(ApiErrorCode.INVALID_PARAMS, str(e))
        except KeyError as e:
            return json_error(ApiErrorCode.MISSING_REQUIRED_FIELD, f"缺少必要参数: {e}")
        except Exception as e:
            import traceback
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"API Exception in {func.__name__}: {str(e)}", exc_info=True)
            return json_error(ApiErrorCode.INTERNAL_ERROR, f"服务器内部错误: {str(e)}")
    return wrapper


# ===== 分页响应辅助函数 =====

def paginated_response(items: list, total: int, page: int, page_size: int) -> dict:
    """
    生成分页响应

    Args:
        items: 当前页的数据列表
        total: 总记录数
        page: 当前页码（从1开始）
        page_size: 每页大小

    Returns:
        包含分页信息的标准响应
    """
    from math import ceil
    total_pages = ceil(total / page_size) if total > 0 else 1

    return api_success({
        "items": items,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_prev": page > 1,
        }
    })
