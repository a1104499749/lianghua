"""
向后兼容层（保留 get_cache / get_client 接口供老代码引用）

注意：原 Flask app 已被 FastAPI 替代（见 web/main.py）。
本文件仅保留模块级辅助函数，新代码应直接使用 web.main 中的 app_state / get_cache / get_client。
"""
import logging
import os
import sys

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from config import STOCKS, FUTU_HOST, FUTU_PORT, WEB_HOST, WEB_PORT, DB_PATH, KL_TYPE_MAP, load_stocks

logger = logging.getLogger(__name__)


# 委托到 main.py 中的实现（避免重复初始化）
def get_cache():
    """获取 DataCache 实例（委托到 web.main.app_state）"""
    from web.main import get_cache as _get_cache
    return _get_cache()


def get_client():
    """获取 FutuClient 实例（委托到 web.main.app_state）"""
    from web.main import get_client as _get_client
    return _get_client()


# JSON 序列化辅助（保持向后兼容）
def to_json_safe(obj):
    """递归转换 numpy 类型为 Python 原生类型"""
    from web.api.api_utils import _to_json_safe
    return _to_json_safe(obj)


# 暴露 start.py 可能用到的配置
__all__ = [
    "STOCKS",
    "FUTU_HOST",
    "FUTU_PORT",
    "WEB_HOST",
    "WEB_PORT",
    "DB_PATH",
    "KL_TYPE_MAP",
    "load_stocks",
    "get_cache",
    "get_client",
    "to_json_safe",
]
